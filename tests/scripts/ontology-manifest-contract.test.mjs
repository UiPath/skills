// uipath-ontology's Data-model mode describes the manifest it writes (data-model-output-shapes-guide.md § Shape — the manifest);
// uipath-platform's compiler reads it. The skills never read each other's files, so this test keeps the two in step.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));
const root = resolve(here, '../..');
const {
  plan, FIELD_TYPES, KINDS, ROLES, TOP_KEYS, CHOICE_SET_KEYS, ENTITY_KEYS, FIELD_KEYS, NATIVE_SOURCE_KEYS, CONNECTOR_SOURCE_KEYS,
} = await import(pathToFileURL(join(root, 'skills/uipath-platform/scripts/entities-compile.mjs')).href);
const guide = readFileSync(join(root, 'skills/uipath-ontology/references/data-model/data-model-output-shapes-guide.md'), 'utf8');
const section = guide.slice(guide.indexOf('## Shape — the manifest'), guide.indexOf('## Shape — the check report'));
const backticked = (row) => [...row.matchAll(/`([A-Z_a-z]+)`/g)].map((m) => m[1]);
const rowOf = (key) => section.split('\n').find((line) => line.startsWith(`| \`${key}\``)) ?? '';

test('the guide lists exactly the compiler field types', () => {
  const listed = backticked(rowOf('fields')).filter((t) => /^[A-Z_]+$/.test(t));
  assert.deepEqual([...listed].sort(), [...FIELD_TYPES].sort());
});

test('the guide lists exactly the compiler roles', () => {
  const listed = backticked(rowOf('realizes')).filter((t) => !['realizes', 'class', 'role', 'key'].includes(t));
  assert.deepEqual([...new Set(listed)].sort(), [...ROLES].sort());
});

test('the guide names the kinds the compiler accepts, and review as refused', () => {
  const row = rowOf('kind');
  for (const kind of KINDS) assert.ok(row.includes(`\`${kind}\``), `kind ${kind} missing from the guide`);
  assert.match(row, /`review` is refused/);
});

test("the guide's manifest example compiles for a folder", () => {
  // The guide writes each connection id as a placeholder; discovery puts the tenant's GUID there.
  const example = section.match(/```json\r?\n([\s\S]*?)\r?\n```/)[1]
    .replace(/<[A-Z_]+_CONNECTION_ID>/g, '00000000-0000-4000-8000-000000000001');
  const response = plan(example);
  assert.deepEqual(response.refused, []);
  assert.deepEqual(response.order[0], 'choiceSet InvoiceStatus');
  assert.ok(response.order.indexOf('entity SupplierRating') < response.order.indexOf('entity Supplier'));
  assert.deepEqual(response.connections, ['<SAP_CONNECTION>']);
});

// The keys each table's first column names, by table: the top level, then the entity.
const tables = section.split(/\n(?=\| [A-Z][a-z]* ?[a-z]* \| Type \|)/).slice(1);
const firstColumn = (table) => table.split('\n').filter((l) => /^\| `/.test(l)).flatMap((l) => backticked(l.split('|')[1]));
const sorted = (xs) => [...new Set(xs)].sort();
// The keys at the top level of a `{...}` span: `{entity, fields: {from: as}}` gives entity, fields.
const braceKeys = (span) => {
  const keys = [];
  let depth = 0;
  for (const m of span.matchAll(/[{}[\]]|[A-Za-z]+(?=\s*[,:}])/g)) {
    if (m[0] === '{' || m[0] === '[') depth += 1;
    else if (m[0] === '}' || m[0] === ']') depth -= 1;
    else if (depth === 1) keys.push(m[0]);
  }
  return keys;
};

test('the guide names exactly the top-level and entity keys the compiler accepts', () => {
  assert.deepEqual(sorted(firstColumn(tables[0])), sorted(TOP_KEYS));
  assert.deepEqual(sorted(firstColumn(tables[1])), sorted(ENTITY_KEYS));
});

test('the guide names exactly the choice-set and field keys the compiler accepts', () => {
  const choiceSets = rowOf('choiceSets').split('|')[4];
  assert.deepEqual(sorted(backticked(choiceSets.slice(0, choiceSets.indexOf('(')))), sorted(CHOICE_SET_KEYS));
  const fields = backticked(rowOf('fields').split('|')[4]).filter((k) => !/^[A-Z_]+$/.test(k));
  assert.deepEqual(sorted(fields), sorted(FIELD_KEYS));
});

test('the guide names exactly the native and connector source keys the compiler accepts', () => {
  const row = rowOf('primary');
  const spans = [...row.matchAll(/`(\{[^`]*\})`/g)].map((m) => m[1]);
  const native = spans.find((x) => x.startsWith('{entity'));
  const connector = spans.find((x) => x.startsWith('{connection'));
  assert.ok(native && connector, 'the sources row shows a native and a connector source');
  assert.match(row, /each of `sources` has `join`/);
  assert.deepEqual(sorted([...braceKeys(native), 'join']), sorted(NATIVE_SOURCE_KEYS));
  assert.deepEqual(sorted([...braceKeys(connector), 'join']), sorted(CONNECTOR_SOURCE_KEYS));
});
