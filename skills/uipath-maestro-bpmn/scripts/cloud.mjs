// Has the process been edited in Studio Web since it was uploaded? Another upload would replace that edit.
import { createHash } from 'node:crypto';
import { mkdirSync, readdirSync, readFileSync, realpathSync, writeFileSync } from 'node:fs';
import { homedir } from 'node:os';
import { dirname, join } from 'node:path';
import { fingerprint } from './uip.mjs';

const find = (d, name) =>
  readdirSync(d, { withFileTypes: true }).flatMap((e) =>
    e.isDirectory() ? find(join(d, e.name), name) : e.name === `${name}.bpmn` ? [join(d, e.name)] : [],
  );
// Downloads the solution's copy: { dir }, {} when there is none, or { unchecked: <why> }.
export async function copyOf(run, solution, dir) {
  let id;
  try {
    const f = readdirSync(solution).find((n) => n.endsWith('.uipx'));
    id = JSON.parse(readFileSync(join(solution, f), 'utf8')).SolutionId;
  } catch {}
  if (!id) return { unchecked: 'its solution id is not in the .uipx' };
  const r = await run(['solution', 'download', id, '--extract', '-d', dir, '--output', 'json']);
  if (!r.ok)
    return /\b404\b/.test(`${r.message} ${r.instructions}`) ? {} : { unchecked: r.message ?? r.detail.slice(-300) };
  return { dir };
}
// {} when the copy there is the one uploaded, or there is none; { edited: <file> }, or { unchecked: <why> }.
export async function cloud(run, { solution, uploaded, bpmn }, name, temp) {
  const { dir, ...none } = await copyOf(run, solution, join(temp, 'cloud'));
  if (!dir) return none;
  const copy = find(dir, name)[0];
  if (!copy) return { unchecked: 'the download holds no such process' };
  return [uploaded, ...noted(bpmn)].includes(fingerprint(copy)) ? {} : { edited: copy };
}
// Which versions of a process a change here started from, kept in the user's own folder: a copy in Studio Web that is still one
// of them holds nothing the local one was not made from. `only` forgets the others, as an upload replaced them.
const book = (bpmn) =>
  join(
    homedir(),
    '.cache',
    'uipath-maestro-bpmn',
    `${createHash('sha256').update(realpathSync(bpmn)).digest('hex').slice(0, 32)}.versions.json`,
  );
export const noted = (bpmn) => {
  try {
    const v = JSON.parse(readFileSync(book(bpmn), 'utf8'));
    return Array.isArray(v) ? v : [];
  } catch {
    return [];
  }
};
export const note = (bpmn, only = false) => {
  try {
    const f = book(bpmn),
      v = [...new Set([...(only ? [] : noted(bpmn)), fingerprint(bpmn)])];
    mkdirSync(dirname(f), { recursive: true, mode: 0o700 });
    writeFileSync(f, JSON.stringify(v), { mode: 0o600 });
  } catch {}
};
export const editedStop = (edited, source) => [
  'cloud',
  'The process was edited in Studio Web since the upload. Nothing was replaced there or here.',
  { edited, source, next: 'Build on that copy, as references/operate.md, "When the copies differ", says.' },
];
