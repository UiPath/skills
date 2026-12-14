// uipath-planner's entity-fields-check.mjs copies a project SDD's entity names and fields from two files of the
// data-model pack: the manifest uipath-ontology's Data-model mode writes (data-model-output-shapes-guide.md § Shape —
// the manifest) and the result uipath-platform's compiler writes (entities-from-schema-guide.md § Responses). The
// skills never read each other's files, so this test keeps the planner's reading in step with both: the manifest is
// the ontology guide's own example, and the result is built with the compiler's own columnsOf and fillTrace.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { mkdtempSync, readFileSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));
const root = resolve(here, '../..');
const { plan, columnsOf, fillTrace, derivedColumn } = await import(pathToFileURL(join(root, 'skills/uipath-platform/scripts/entities-compile.mjs')).href);
const { checkSddEntities, PENDING_LINE, COPIED_LINE } = await import(pathToFileURL(join(root, 'skills/uipath-planner/scripts/entity-fields-check.mjs')).href);
const guide = readFileSync(join(root, 'skills/uipath-ontology/references/data-model/data-model-output-shapes-guide.md'), 'utf8');
const section = guide.slice(guide.indexOf('## Shape — the manifest'), guide.indexOf('## Shape — the check report'));
const manifest = section.match(/```json\r?\n([\s\S]*?)\r?\n```/)[1].replace(/<[A-Z_]+_CONNECTION_ID>/g, '00000000-0000-4000-8000-000000000001');

const SCHEMA = `Prefix(:=<https://acme.example/ontology/invoice-approval#>)
Ontology(<https://acme.example/ontology/invoice-approval>
  Declaration(Class(:Invoice))
  Declaration(Class(:Supplier))
  Declaration(Class(:PaymentRun))
)
`;
const sdd = (tail) => `# Invoice approval

### Data model

Ontology: schema.ofn

| Object | Source of record | Written by | Read by | Existing |
|---|---|---|---|---|
| Invoice | UiPath | InvoiceApproval | InvoiceApproval | — |

Fields and links: see the model.

### Data Fabric entities

| Object | Access |
|---|---|
| Invoice | reads, writes |
| Supplier | reads |
| PaymentRun | reads |

${tail}
`;

// What the platform stores for a plan step, as the compiler reads it back: a native's fields under their names, a
// connector field under the column name the CLI derives, mapped to its external name and source.
function storedOf(step) {
  if (step.body.fields) return [{ Name: 'Id', Id: `id-${step.name}` }, ...step.body.fields.map((f) => ({ Name: f.name, Id: `f-${f.name}` }))];
  return step.body.externalFields.flatMap((x) => (x.object === undefined
    ? x.fields.map((f) => ({ Name: typeof f === 'string' ? f : f.name, Id: `f-${typeof f === 'string' ? f : f.name}` }))
    : x.fields.map((f) => ({
      Name: derivedColumn(f), Id: `f-${f}`,
      ExternalFieldMappingDetail: { ExternalFieldName: f, ExternalObjectId: `obj-${x.object}` },
      ExternalSource: { object: x.object, connectionId: x.connectionId },
    }))));
}

function pack({ created = () => true } = {}) {
  const dir = mkdtempSync(join(tmpdir(), 'planner-entity-set-'));
  writeFileSync(join(dir, 'schema.ofn'), SCHEMA);
  writeFileSync(join(dir, 'invoice-approval-entities.json'), manifest);
  const compiled = plan(manifest);
  assert.deepEqual(compiled.refused, []);
  const result = { created: {}, readBack: {}, trace: [], failed: null };
  const columnsByEntity = {};
  for (const step of compiled.steps.filter((s) => s.kind === 'entity' && created(s.name))) {
    const columns = columnsOf(storedOf(step));
    result.created[step.id] = { id: `guid-${step.name}`, idField: null, fields: {} };
    result.readBack[step.id] = { fields: columns.length, differences: [], columns };
    columnsByEntity[step.name] = columns;
  }
  result.trace = fillTrace(compiled.trace, columnsByEntity);
  return { dir, result };
}

const check = (dir, tail) => {
  writeFileSync(join(dir, 'invoice-approval-sdd.md'), sdd(tail));
  return checkSddEntities(join(dir, 'invoice-approval-sdd.md'));
};

test('with no result beside the schema the section names no entity', () => {
  const { dir } = pack();
  const { fails, lines } = check(dir, PENDING_LINE);
  assert.deepEqual(fails, []);
  assert.deepEqual(lines, [PENDING_LINE]);
});

test("the guide's manifest and the compiler's read-back give the entity rows", () => {
  const { dir, result } = pack();
  writeFileSync(join(dir, 'invoice-approval-result.json'), JSON.stringify(result));
  const { lines } = check(dir, PENDING_LINE);
  assert.deepEqual(lines, [
    COPIED_LINE,
    '',
    '| Entity | Kind | Objects | Fields |',
    '|---|---|---|---|',
    '| Invoice | native | Invoice | InvoiceNumber: STRING(40) (required) = Invoice.Number, Total: DECIMAL(2) (required) = Invoice.Total, Status: CHOICE_SET_SINGLE InvoiceStatus = Invoice.Status, SupplierId: STRING(10) = Invoice.Supplier |',
    '| SupplierRating | native | Supplier (extension) | VendorId: STRING(10) (required; unique), Rating: DECIMAL(0) = Supplier.Rating |',
    '| Supplier | federated (read-only) | Supplier | VendorId ← Vendor.VendorId, Name ← Vendor.Name = Supplier.Name, Country ← Vendor.Country = Supplier.Country, RatingVendorId ← SupplierRating.VendorId, Rating ← SupplierRating.Rating = Supplier.Rating |',
    '',
    'No entity yet: PaymentRun.',
  ]);
  assert.deepEqual(check(dir, lines.join('\n')).fails, []);
});

test('an entity the compiler did not create is no row', () => {
  const { dir, result } = pack({ created: (name) => name !== 'Supplier' });
  writeFileSync(join(dir, 'invoice-approval-result.json'), JSON.stringify(result));
  const { lines } = check(dir, PENDING_LINE);
  assert.ok(lines.some((l) => l.startsWith('| SupplierRating |')));
  assert.ok(!lines.some((l) => l.startsWith('| Supplier |')));
});
