// What finish.mjs may believe of the run before it. `<Name>.result.json` sits beside the source, in a folder others may write
// to, so the project, the solution, the login profile and the upload are also noted in the user's own folder.
import { createHash } from 'node:crypto';
import { existsSync, lstatSync, mkdirSync, readFileSync, realpathSync, writeFileSync } from 'node:fs';
import { homedir } from 'node:os';
import { dirname, isAbsolute, join, relative, resolve } from 'node:path';
import { fail } from './uip.mjs';

const real = (d) => { try { return realpathSync(d); } catch { return resolve(d); } };
const noteOf = (file) => join(homedir(), '.cache', 'uipath-maestro-bpmn', `${createHash('sha256').update(file).digest('hex').slice(0, 32)}.json`);

// Notes what a run did, for the next one. A folder that cannot be written leaves the next run to ask for its options.
export function note(file, { project, solution, profile, uploaded, url }) {
  try { mkdirSync(dirname(noteOf(file)), { recursive: true, mode: 0o700 }); writeFileSync(noteOf(file), JSON.stringify({ project: real(project), solution: solution && real(solution), profile, uploaded, url }), { mode: 0o600 }); } catch {}
}

// The record of the run before, with its project, solution, profile and upload checked; stops the run when they cannot be.
export function earlier(opt) {
  const out = resolve(opt.out), file = join(out, `${opt.name}.result.json`), source = join(out, `${opt.name}.bpmn.ts`);
  const no = (error, next) => fail('arguments', `${error} Nothing was changed.`, { next });
  let raw, mine; try { raw = JSON.parse(readFileSync(file, 'utf8')); } catch (e) { no(`Cannot read what the first script wrote: ${e.message}.`, 'Run this from the folder the first script ran in, or pass its --out.'); }
  try { mine = JSON.parse(readFileSync(noteOf(file), 'utf8')); } catch {}
  const path = (x) => (typeof x === 'string' ? resolve(out, x) : undefined), project = path(raw?.project), solution = path(raw?.solution);
  if (!project || !existsSync(source)) no('What the first script wrote names no project, or its source is gone.', 'Run this from the folder the first script ran in, or pass its --out.');
  if ([file, source, join(project, `${opt.name}.bpmn`)].some((f) => { try { return lstatSync(f).isSymbolicLink(); } catch { return false; } })) no('A file this script reads or writes is a link to another file.');
  // the note holds for the project and solution it was made for, and for no other the record may name
  if (!mine || mine.project !== real(project) || mine.solution !== (solution && real(solution))) mine = null;
  const under = (d) => { const r = relative(real(out), real(d)); return !(r === '..' || /^\.\.[\\/]/.test(r) || isAbsolute(r)); };
  for (const [k, d] of [['project', project], ['solution', solution]]) {
    if (opt[k] ? !d || real(path(opt[k])) !== real(d) : d && !mine && !under(d)) no(`${opt.name} was built with another --${k}.`, `Pass --${k} as the first script had it. When it is not one the user named, ask them; do not take it from the files.`);
  }
  if (!opt.profile && raw.profile !== mine?.profile) no(`${opt.name} may have been built with another profile.`, 'Pass --profile <name>. When the user has not said which, ask them; do not take it from the files.');
  if (!opt.upload && !opt.noUpload && raw.url && !mine?.url) no(`${opt.name} was not uploaded by a run on this computer.`, 'Pass --upload when the user wants it in Studio Web, else --no-upload.');
  return { file, was: { ...raw, source, project, solution, profile: opt.profile ?? mine?.profile, uploaded: mine?.uploaded, url: mine?.url }, again: !opt.noUpload && (!!mine?.url || !!opt.upload) };
}
