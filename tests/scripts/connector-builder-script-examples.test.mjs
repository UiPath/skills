import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));
const doc = readFileSync(resolve(here, '../../skills/uipath-connector-builder/references/scripts.md'), 'utf8');

const example = (title) => {
  const code = doc.split(`\n**${title}**`)[1]?.match(/```javascript\n([\s\S]*?)```/)?.[1];
  assert.ok(code, `scripts.md has no "${title}" example`);
  return code;
};

const byId = example('By id');
const helper = byId.slice(byId.indexOf('function pathSegment'));
// The Download example leaves its answer and `pathSegment` to the "By id" example.
const download = `${example('Download').replace(/\{ \/\* the same 400.*?\*\/ \}/, 'return { ok: false, status: 400 };')}\n${helper}`;

const run = async (code, param, value) => {
  const urls = [];
  const intsvc = { http: async ({ url }) => (urls.push(url), { ok: true, status: 200 }) };
  const execute = new Function('intsvc', `${code}\nreturn execute;`)(intsvc);
  const { ok, status } = await execute({ request: { query: { [param]: value } } });
  return { ok, status, urls };
};

for (const [title, code, param, urlOf] of [
  ['By id', byId, 'contactId', (id) => `/v1/contacts/${id}`],
  ['Download', download, 'id', (id) => `/v1/files/${id}/content`],
]) {
  test(`${title}: a value that cannot be one path segment gets a 400 and no vendor call`, async () => {
    for (const value of [undefined, null, '', '  ', '.', '..', '\ud800'])
      assert.deepEqual(await run(code, param, value), { ok: false, status: 400, urls: [] }, JSON.stringify(value));
  });

  test(`${title}: any other value is encoded into one segment`, async () => {
    for (const [value, segment] of [['42', '42'], [0, '0'], ['../Contact/1', '..%2FContact%2F1'], ['a?b#c', 'a%3Fb%23c']])
      assert.deepEqual(await run(code, param, value), { ok: true, status: 200, urls: [urlOf(segment)] });
  });
}
