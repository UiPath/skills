// uipath-planner's entity-fields-check.mjs copies an SDD's entity names and fields, and counts the fields of each
// object the entities carry by the `property` a field is traced to, from two files of the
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
const { checkSddEntities, PENDING_LINE } = await import(pathToFileURL(join(root, 'skills/uipath-planner/scripts/entity-fields-check.mjs')).href);
const guide = readFileSync(join(root, 'skills/uipath-ontology/references/data-model/data-model-output-shapes-guide.md'), 'utf8');
const section = guide.slice(guide.indexOf('## Shape — the manifest'), guide.indexOf('## Shape — the check report'));
const manifest = section.match(/```json\r?\n([\s\S]*?)\r?\n```/)[1].replace(/<[A-Z_]+_CONNECTION_ID>/g, '00000000-0000-4000-8000-000000000001');

const SCHEMA = `Prefix(:=<https://acme.example/ontology/invoice-approval#>)
Ontology(<https://acme.example/ontology/invoice-approval>
  Declaration(Class(:Invoice))
  Declaration(DataProperty(:Invoice.Number))
  Declaration(DataProperty(:Invoice.Total))
  Declaration(DataProperty(:Invoice.Status))
  Declaration(ObjectProperty(:Invoice.Supplier))
  Declaration(Class(:Supplier))
  Declaration(DataProperty(:Supplier.Name))
  Declaration(DataProperty(:Supplier.Country))
  Declaration(DataProperty(:Supplier.Rating))
  Declaration(Class(:PaymentRun))
  Declaration(DataProperty(:PaymentRun.Date))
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

test("the guide's manifest and the compiler's read-back give each object's entities and its covered fields", () => {
  const { dir, result } = pack();
  writeFileSync(join(dir, 'invoice-approval-result.json'), JSON.stringify(result));
  const { lines } = check(dir, PENDING_LINE);
  // `SupplierId` carries a link and the two vendor ids are join keys: neither is a field of an object. `Rating` is
  // stored in the native extension and read through the federated entity: one field of Supplier, counted once.
  assert.deepEqual(lines, [
    '| Object | Entities | Fields covered |',
    '|---|---|---|',
    '| Invoice | Invoice (native): InvoiceNumber, Total, Status | 3 of 3 |',
    '| Supplier | Supplier (federated, read-only): Name, Country, Rating; SupplierRating (native, extension): Rating | 3 of 3 |',
    '| PaymentRun | — | 0 of 1 |',
  ]);
  assert.deepEqual(check(dir, lines.join('\n')).fails, []);
});

test('an entity the compiler did not create holds no object, and its fields are not covered', () => {
  const { dir, result } = pack({ created: (name) => name !== 'Supplier' });
  writeFileSync(join(dir, 'invoice-approval-result.json'), JSON.stringify(result));
  const { lines } = check(dir, PENDING_LINE);
  assert.ok(lines.includes('| Supplier | SupplierRating (native, extension): Rating | 1 of 3 (not covered: Name, Country) |'));
});
