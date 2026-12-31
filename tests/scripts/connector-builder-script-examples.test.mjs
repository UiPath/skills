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
const download = example('Download');

// As the runtime has it.
const path = (...segments) => {
  const blank = /^[\s\x00-\x1f\x7f]*(?:;|$)/;
  const dotStep = /(?:^|[/\\])\s*\.{1,2}(?:$|[/\\;?#\s\x00-\x1f\x7f])/;
  const isSegment = (s) => Number.isFinite(s) || (typeof s === 'string' && !blank.test(s) && !dotStep.test(s) && s.isWellFormed());
  return segments.every(isSegment) ? segments.map((s) => `/${encodeURIComponent(s)}`).join('') : undefined;
};

const run = async (code, param, value) => {
  const urls = [];
  const intsvc = { url: { path }, http: async ({ url }) => (urls.push(url), { ok: true, status: 200 }) };
  const execute = new Function('intsvc', `${code}\nreturn execute;`)(intsvc);
  const { ok, status } = await execute({ request: { query: { [param]: value } } });
  return { ok, status, urls };
};

for (const [title, code, param, urlOf] of [
  ['By id', byId, 'contactId', (id) => `/v1/contacts/${id}`],
  ['Download', download, 'id', (id) => `/v1/files/${id}/content`],
]) {
  test(`${title}: a value that cannot be one path segment gets a 400 and no vendor call`, async () => {
    for (const value of [undefined, null, '', '  ', '.', '..', '../Contact/1', '\ud800', {}, { toString: null }])
      assert.deepEqual(await run(code, param, value), { ok: false, status: 400, urls: [] }, JSON.stringify(value));
  });

  test(`${title}: any other value is encoded into one segment`, async () => {
    for (const [value, segment] of [['42', '42'], [0, '0'], ['a/b', 'a%2Fb'], ['a?b#c', 'a%3Fb%23c']])
      assert.deepEqual(await run(code, param, value), { ok: true, status: 200, urls: [urlOf(segment)] });
  });
}
