// uipath-genome describes the manifest it writes (data-model-output-shapes-guide.md § Shape — the manifest);
// uipath-platform's compiler reads it. The skills never read each other's files, so this test keeps the two in step.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));
const root = resolve(here, '../..');
const { plan, FIELD_TYPES, KINDS, ROLES } = await import(join(root, 'skills/uipath-platform/scripts/entities-compile.mjs'));
const guide = readFileSync(join(root, 'skills/uipath-genome/references/data-model/data-model-output-shapes-guide.md'), 'utf8');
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

test("the guide's manifest example compiles for a solution", () => {
  const example = section.match(/```json\n([\s\S]*?)\n```/)[1];
  const response = plan(example, { local: true });
  assert.deepEqual(response.refused, []);
  assert.deepEqual(response.order[0], 'choiceSet InvoiceStatus');
  assert.ok(response.order.indexOf('entity SupplierRating') < response.order.indexOf('entity Supplier'));
  assert.deepEqual(response.connections, ['<SAP_CONNECTION>']);
});
