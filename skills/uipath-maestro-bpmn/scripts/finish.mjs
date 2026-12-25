#!/usr/bin/env node
// Finishes wiring: the edited `<Name>.bpmn.ts` that model.mjs wrote -> checked, compiled and validated `<Name>.bpmn`, uploaded
// again when model.mjs uploaded it, with what is still missing in `<Name>.result.json`. See ../SKILL.md, "Wire".
// Usage: node finish.mjs --name <Name> [--out <dir>] [--needs <text>]... [--assumed <text>]... [--unverified <text>]...
//        [--project <dir>] [--solution <dir>] [--profile <name>] [--upload | --no-upload]
// Run it from the directory `uip maestro registry prepare` ran in. Prints one JSON answer, for the agent and not the user.
// Exits 1 with { ok: false, stage, ... } when it stops; the project keeps its last good file, and the command can be run again.
import { copyFileSync, existsSync, mkdtempSync, readdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { lookup, need } from './lookup.mjs';
import { earlier, note } from './record.mjs';
import { fail, fingerprint, now, options, runner, step, timing } from './uip.mjs';
import { jobOutputs, stillUnbound, unfilled } from './unbound.mjs';

const opt = options(process.argv.slice(2), { value: { '--name': 'name', '--out': 'out', '--project': 'project', '--solution': 'solution', '--profile': 'profile' }, flag: { '--upload': 'upload', '--no-upload': 'noUpload' }, list: { '--needs': 'needs', '--assumed': 'assumed', '--unverified': 'unverified' } }, { out: '.' });
const { file, was, again } = earlier(opt);
const run = runner(was.profile), bpmn = join(was.project, `${opt.name}.bpmn`);
const temp = mkdtempSync(join(tmpdir(), 'bpmn-finish-'));
let keep = false;
process.on('exit', () => { if (!keep) rmSync(temp, { recursive: true, force: true }); });
const timed = (label, p) => { const t = now(); return p.then((r) => { step(label, t); return r; }); };
const stop = (stage, r) => fail(stage, `${stage} failed.`, { detail: r.data?.Diagnostics?.filter((d) => d.Level === 'error') ?? (Array.isArray(r.data?.Errors) ? r.data.Errors : r.detail), source: was.source, next: 'Fix the source, then run this command once more.' });

// The user may have edited the canvas since the last upload, which another upload would replace. Read while the source builds.
const find = (d) => readdirSync(d, { withFileTypes: true }).flatMap((e) => (e.isDirectory() ? find(join(d, e.name)) : e.name === `${opt.name}.bpmn` ? [join(d, e.name)] : []));
// with no note of the upload, the copy there may only be replaced when it is the one here
const here = again ? was.uploaded ?? fingerprint(bpmn) : null;
async function cloud() {
  let id; try { const f = readdirSync(was.solution).find((n) => n.endsWith('.uipx')); id = JSON.parse(readFileSync(join(was.solution, f), 'utf8')).SolutionId; } catch {}
  if (!id) return { unchecked: 'its solution id is not in the .uipx' };
  const dir = join(temp, 'cloud'), r = await run(['solution', 'download', id, '--extract', '-d', dir, '--output', 'json']);
  if (!r.ok) return /\b404\b/.test(`${r.message} ${r.instructions}`) ? {} : { unchecked: r.message ?? r.detail.slice(-300) };
  const copy = find(dir)[0];
  if (!copy) return { unchecked: 'the download holds no such process' };
  return fingerprint(copy) === here ? {} : { edited: copy };
}
const checkingCloud = again ? timed('Compare with Studio Web', cloud()) : null;

// A lookup that did not answer in time for Model is asked once more, while the source builds.
const late = (was.needs ?? []).filter((n) => n.id && /^not checked/.test(n.why ?? '')), asking = late.length && again ? lookup(run, late) : null;

const built = join(temp, `${opt.name}.bpmn`);
// compile reads what `prepare` recorded by itself; check has to be told
const recorded = join('.flow-sdk', 'bindings.json');
const checking = timed('Check', run(['maestro', 'bpmn', 'check', was.source, '--source', ...(existsSync(recorded) ? ['--bindings', recorded] : [])])), compiled = await timed('Compile', run(['maestro', 'bpmn', 'compile', was.source, '-o', built]));
const checked = await checking;
if (!checked.ok) stop('Check', checked);
if (!compiled.ok) stop('Compile', compiled);
const formatted = await timed('Format', run(['maestro', 'bpmn', 'format', built]));
if (!formatted.ok) stop('Format', formatted);
// The steps Model left unbound, kept over every run. One that is bound now should fill the variables Model named for it.
const flat = (t) => String(t).toLowerCase().replace(/[^\p{L}\p{N}]+/gu, ' ').trim(), tells = (t, x) => ` ${flat(t)} `.includes(` ${flat(x)} `);
const modelled = was.modelled ?? (was.needs ?? []).filter((n) => n.id).map(({ step, id, type, sets }) => ({ step, id, type, sets }));
const made = readFileSync(built, 'utf8'), bound = modelled.filter((n) => !stillUnbound(made, n.id));
const told = [...(opt.needs ?? []), ...(was.needs ?? []).map((n) => n.note ?? (n.id ? '' : n.missing))];
const empty = bound.flatMap((n) => unfilled(made, n.sets ?? []).filter((x) => !told.some((t) => tells(t, x))).map((x) => `"${n.step}" (${n.id}) is bound, but nothing fills "${x}"`));
if (empty.length) fail('Fill', 'A variable Model declared is never filled. Nothing was uploaded.', { detail: empty, source: was.source, next: "Map the step's result to the variable in its `outputs`, or drop the variable when nothing reads it. When the resource does not return the value, pass --needs \"<variable>: <what is missing>\". Then run this command once more." });
const seen = await checkingCloud;
if (seen?.edited) { keep = true; fail('cloud', 'The process was edited in Studio Web since the upload. Nothing was replaced there or here.', { edited: seen.edited, source: was.source, next: 'Build on that copy, as references/operate.md, "Check the cloud copy before editing", says.' }); }
// refresh reads the project's own file, so the last good one is put back when it or validate refuses the new one
const last = join(temp, 'last.bpmn');
copyFileSync(bpmn, last); copyFileSync(built, bpmn);
let warned = '';
for (const [label, args] of [['Refresh', ['refresh', was.project]], ['Validate', ['validate', bpmn]]]) {
  const r = await timed(label, run(['maestro', 'bpmn', ...args, '--output', 'json']));
  if (!r.ok || (label === 'Validate' && r.data.Status !== 'Valid')) { copyFileSync(last, bpmn); stop(label, r); }
  if (label === 'Validate') warned = String(r.data.Warnings ?? '');
}

const xml = readFileSync(bpmn, 'utf8'), { needResource, notWired, timing: first, uploadError, ...kept } = was;
const answer = { ...kept, modelled, ok: true, needs: [] };
if (uploadError && !again) answer.uploadError = uploadError;
if (again && seen.unchecked) answer.uploadError = `could not check the copy in Studio Web first: ${seen.unchecked}`;
else if (again) {
  const r = await timed('Upload', run(['solution', 'upload', was.solution, '--output', 'json']));
  if (r.ok) { answer.url = r.data.DesignerUrl ?? was.url; answer.uploaded = fingerprint(bpmn); } else answer.uploadError = r.message ?? r.detail.slice(-400);
}

// ---------- what is still missing ----------
answer.needs = (was.needs ?? []).filter((n) => !n.condition && (!n.id || stillUnbound(xml, n.id)));
// Rows that were not looked up in time, with what the second lookup found.
const news = new Map(asking ? asking.read().map((r, i) => [late[i].id, need(late[i], r)]).filter(([, n]) => !/^not checked/.test(n.why)) : []);
answer.needs = answer.needs.map((n) => (news.has(n.id) ? { ...news.get(n.id), ...(n.note ? { note: n.note } : {}) } : n));
// A condition Model could not read, which nothing decides yet.
for (const c of was.conditions ?? []) if (xml.includes(`vars.${c.var}`) && unfilled(xml, [c.var]).length) answer.needs.push({ missing: `what decides "${c.text}"`, condition: c.var });
// A gap told again, by this run or an earlier one, is written once; one about a step already listed goes on that step's line.
for (const t of opt.needs ?? []) {
  const row = answer.needs.find((n) => n.id && [n.step, n.id].some((x) => tells(t, x)));
  if (row) row.note = t; else if (!answer.needs.some((n) => !n.id && flat(n.missing) === flat(t))) answer.needs.push({ missing: t });
}
// what validate still warns about, without what `needs` already says: a step with no resource, and what it would have set
const about = (n, l) => {
  if (n.id && (l.includes(`#${n.id} `) || l.includes(`[${n.id}]`))) return true;
  if (n.type === 'Orchestrator.StartJob' && l.includes('is a literal, not a binding')) return true;
  const empty = /"vars\.(\w+)" is read but never/.exec(l)?.[1]; // a variable the step sets once it is bound
  return !!empty && ([...(n.sets ?? []), n.condition].includes(empty) || tells(n.note ?? n.missing, empty));
};
answer.warnings = warned.split('\n').filter((l) => /^\s*- /.test(l)).map((l) => l.trim().slice(2)).filter((l) => !answer.needs.some((n) => about(n, l)));
// a job's result names come from its declaration, or a guess: only a run shows them, and this script runs nothing
const UNSEEN = ': no run has shown what it returns as ';
const unseen = bound.filter((n) => jobOutputs(xml, n.id).length).map((n) => `${n.step}${UNSEEN}${jobOutputs(xml, n.id).join(', ')}`);
was.unverified = [...(was.unverified ?? []).filter((l) => !l.includes(UNSEEN)), ...unseen];
if (!was.unverified.length) delete was.unverified;
delete answer.unverified;
for (const k of ['assumed', 'unverified']) if (opt[k] || was[k]) answer[k] = [...new Set([...(was[k] ?? []), ...(opt[k] ?? [])])];
// an upload that was turned off stays off
if (opt.noUpload) { delete answer.url; delete answer.uploaded; }
if (!again || !answer.uploadError) note(file, answer);
writeFileSync(file, JSON.stringify({ ...answer, timing: first, finishTiming: timing() }, null, 1) + '\n');
console.log(JSON.stringify({ ok: true, project: answer.project, result: file, ...(answer.uploadError ? { uploadError: answer.uploadError } : answer.signInError ? { signInError: answer.signInError } : again ? { url: answer.url } : {}), needs: answer.needs.map((n) => (n.step ? `${n.step}: ${n.missing}${news.get(n.id)?.found ? `, ${n.why}` : ''}` : n.missing)), warnings: answer.warnings }, null, 1));
