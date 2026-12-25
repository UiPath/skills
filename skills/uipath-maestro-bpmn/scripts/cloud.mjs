// Has the process been edited in Studio Web since it was uploaded? Another upload would replace that edit.
import { readdirSync, readFileSync } from 'node:fs';
import { join } from 'node:path';
import { fingerprint } from './uip.mjs';

const find = (d, name) => readdirSync(d, { withFileTypes: true }).flatMap((e) => (e.isDirectory() ? find(join(d, e.name), name) : e.name === `${name}.bpmn` ? [join(d, e.name)] : []));
// {} when the copy there is the one uploaded, or there is none; { edited: <file> }, or { unchecked: <why> }.
export async function cloud(run, { solution, uploaded }, name, temp) {
  let id; try { const f = readdirSync(solution).find((n) => n.endsWith('.uipx')); id = JSON.parse(readFileSync(join(solution, f), 'utf8')).SolutionId; } catch {}
  if (!id) return { unchecked: 'its solution id is not in the .uipx' };
  const dir = join(temp, 'cloud'), r = await run(['solution', 'download', id, '--extract', '-d', dir, '--output', 'json']);
  if (!r.ok) return /\b404\b/.test(`${r.message} ${r.instructions}`) ? {} : { unchecked: r.message ?? r.detail.slice(-300) };
  const copy = find(dir, name)[0];
  if (!copy) return { unchecked: 'the download holds no such process' };
  return fingerprint(copy) === uploaded ? {} : { edited: copy };
}
export const editedStop = (edited, source) => ['cloud', 'The process was edited in Studio Web since the upload. Nothing was replaced there or here.', { edited, source, next: 'Build on that copy, as references/operate.md, "Check the cloud copy before editing", says.' }];
