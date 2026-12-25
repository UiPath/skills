#!/usr/bin/env node
// Builds a new process: an outline, each step tagged with its element -> `<Name>.bpmn.ts` -> a validated `<Name>.bpmn`
// in a new project, uploaded to Studio Web. The grammar and the element ids are in ../SKILL.md, "Model".
// Run again with the same --name and a fuller outline, it rebuilds its own project: that is how a step gets its resource.
// Usage: node model.mjs --name <PascalCaseName> --outline <file|->  [--out <dir>] [--project <dir>]
//        [--solution <dir> [--upload] | --no-solution] [--no-upload] [--profile <name>]
// Prints one JSON answer, for the agent and not the user, and writes it with the step times to `<Name>.result.json` beside
// the source. Exits 1 with { ok: false, stage, error, ... } when it stops; before the project exists nothing is written,
// and after that the project and the source stay, for the caller to carry on from.
import { createHash, randomUUID } from 'node:crypto';
import { copyFileSync, existsSync, lstatSync, mkdirSync, mkdtempSync, readdirSync, readFileSync, realpathSync, rmSync, writeFileSync } from 'node:fs';
import { homedir, tmpdir } from 'node:os';
import { dirname, isAbsolute, join, relative, resolve } from 'node:path';
import { all, checkOutline } from './elements.mjs';
import { binder, place as placed } from './bind.mjs';
import { cloud, editedStop } from './cloud.mjs';
import { cycle, emit } from './emit.mjs';
import { blank } from './recipes.mjs';
import { elementList } from './list.mjs';
import { kindOf, lookup, need } from './lookup.mjs';
import { messages } from './messages.mjs';
import { parse, schedule, short } from './outline.mjs';
import { done, misread, plan } from './plan.mjs';
import { fail, fingerprint, now, options, PATH_DIRS, runner, step, timing } from './uip.mjs';

const temp = mkdtempSync(join(tmpdir(), 'bpmn-model-'));
process.on('exit', () => rmSync(temp, { recursive: true, force: true }));
const opt = options(process.argv.slice(2), {
  value: { '--name': 'name', '--outline': 'outline', '--out': 'out', '--project': 'project', '--solution': 'solution', '--profile': 'profile' },
  flag: { '--no-solution': 'noSolution', '--upload': 'upload', '--no-upload': 'noUpload' },
}, { out: '.' });
if (!opt.outline) fail('arguments', 'Pass --outline <file>, or --outline - to read it from standard input.');
if (opt.solution && opt.noSolution) fail('arguments', 'Pass --solution or --no-solution, not both.');
const user = messages(new URL('../SKILL.md', import.meta.url));
if (user.errors.length) fail('messages', 'The message blocks of SKILL.md cannot be read. Nothing was changed.', { lines: user.errors, next: 'Tell the user which lines to correct.' });
const out = resolve(opt.out), source = join(out, `${opt.name}.bpmn.ts`), resultFile = join(out, `${opt.name}.result.json`);
const copy = join(out, `${opt.name}.studio-web.bpmn`), link = (f) => { try { return lstatSync(f).isSymbolicLink(); } catch { return false; } };
if ([source, resultFile, copy].some(link)) fail('arguments', 'A file this script writes is a link to another file. Nothing was changed.');
// What decides where a run signs in and whether it uploads is kept in the user's own folder, not beside the source: others
// may write to a project. So are the tenant's answers, which decide the connection a step uses.
const cache = join(homedir(), '.cache', 'uipath-maestro-bpmn', `${createHash('sha256').update(resultFile).digest('hex').slice(0, 32)}.json`);
const kept = (() => { try { const k = JSON.parse(readFileSync(cache, 'utf8')); return Array.isArray(k.seen) ? k : null; } catch { return null; } })();
// A run after the first rebuilds what the first one made, so it needs that run's own record of it.
let was = null;
try {
  const r = JSON.parse(readFileSync(resultFile, 'utf8')), text = (x) => (typeof x === 'string' ? x : undefined), { processId, migrationVersion, entryPointId } = r.seed;
  if (text(r.project) && [processId, entryPointId].every(text)) was = { project: resolve(out, r.project), solution: text(r.solution) && resolve(out, r.solution), profile: kept?.profile, uploads: kept?.uploads === true, uploaded: kept?.uploaded, url: kept?.url, says: { profile: text(r.profile), uploads: r.uploads === true }, written: r.written ?? {}, seed: { processId, migrationVersion: text(migrationVersion) ?? null, entryPointId } };
} catch {}
if (!was || !existsSync(source) || !existsSync(join(was.project, `${opt.name}.bpmn`))) was = null;
else if (fingerprint(source) !== was.written.source || fingerprint(join(was.project, `${opt.name}.bpmn`)) !== was.written.bpmn) fail('edited', 'The process was changed by hand since this script wrote it, and a rebuild would lose that. Nothing was changed.', { source, next: 'Carry on in the source, then run finish.mjs --name <Name>.' });
// The record sits in a folder others may write to, so it only leads to where this run would work anyway: inside --out, or a
// folder the command names. What the command says has to agree with it.
if (was) {
  const named = { project: opt.project && resolve(out, opt.project), solution: opt.solution && resolve(out, opt.solution) }, real = (d) => { try { return realpathSync(d); } catch { return resolve(d); } }, under = (d, root) => { const r = relative(real(root), real(d)); return r === '' || !(r.startsWith('..') || isAbsolute(r)); };
  const here = (d, own) => !d || under(d, out) || (own && d === own) || (named.solution && under(d, named.solution));
  if (link(join(was.project, `${opt.name}.bpmn`))) fail('arguments', 'The process is a link to another file. Nothing was changed.');
  if (!here(was.project, named.project) || !here(was.solution, named.solution) || (named.project && was.project !== named.project) || (named.solution && was.solution !== named.solution) || (opt.noSolution && was.solution))
    fail('arguments', `${opt.name} was built with another --project, --solution or --no-solution. Nothing was changed.`, { project: was.project, solution: was.solution, next: 'Pass the options of the first run again, or another --name.' });
  if (!opt.profile && was.says.profile !== was.profile) fail('arguments', `${opt.name} may have been built with another profile. Nothing was changed.`, { next: 'Pass --profile <name>. When the user has not said which, ask them; do not take it from the files.' });
  if (!opt.upload && !opt.noUpload && was.says.uploads && !was.uploads) fail('arguments', `${opt.name} was not uploaded by a run on this computer. Nothing was changed.`, { next: 'Pass --upload when the user wants it in Studio Web, else --no-upload.' });
}
const run = runner(opt.profile ?? was?.profile);

// ---------- the outline ----------
let raw;
try { raw = readFileSync(opt.outline === '-' ? 0 : opt.outline, 'utf8'); } catch (e) { fail('arguments', `Cannot read the outline: ${e.message}`); }
// the outline starts at its "when" line; anything before it is not read
raw = raw.slice(Math.max(0, raw.search(/^when\b/m)));
const o = parse(raw);
const ir = { name: opt.name, start: short(o.trigger), when: { n: o.n, src: o.src, pin: o.pin, at: 'start' }, steps: o.steps, anywhere: o.anywhere, end: 'Done', startTimes: [] };
// Signs the user in when they are not, while the process is modelled: `uip login` opens the browser and waits for them, and
// fails at once where no browser can open. Resolves to null when signed in, else to why not.
async function signIn() {
  const t = now(), s = await run(['login', 'status', '--output', 'json']);
  if (s.data.Status === 'Logged in') return null;
  const r = await run(['login', '--output', 'json']);
  step('Sign in', t);
  return r.ok ? null : r.message ?? 'the sign-in did not finish';
}
const keep = async (record) => { try { const seen = binds.seen(); mkdirSync(dirname(cache), { recursive: true, mode: 0o700 }); writeFileSync(cache, JSON.stringify({ profile: record.profile, uploads: record.uploads, uploaded: record.uploaded, url: record.url, ...(seen.length ? { account: await account(), seen } : { seen: [] }) }), { mode: 0o600 }); } catch {} };
// Who the tenant's answers were read as, so a later run under another account or tenant asks again.
let who;
const account = () => (who ??= run(['login', 'status', '--output', 'json']).then(({ data: d }) => (d.Status === 'Logged in' ? createHash('sha256').update(JSON.stringify([opt.profile ?? was?.profile, d.BaseUrl, d.Organization, d.OrganizationName, d.Tenant, d.TenantName, d.UserId, d.UserEmail])).digest('hex').slice(0, 16) : null)));
const t0 = now(), list = await elementList(run);
// tags are checked even when a line could not be read, so one rerun fixes everything
const unknown = {}, errors = [...o.errors, ...checkOutline(ir, list, unknown), ...misread(ir)];
if (errors.length) {
  const at = (e) => Number(/^line (\d+)/.exec(e)?.[1]) || 0;
  fail('outline', 'Fix each line below, then run the same command once more. Lines count from the "when" line.', { lines: errors.sort((a, b) => at(a) - at(b)), ...(Object.keys(unknown).length ? { available: unknown } : {}) });
}
ir.startEl = ir.when.el; ir.startTarget = ir.when.target;
if (ir.startTarget.def === 'bpmn:TimerEventDefinition') ir.cycle = cycle(schedule(o.trigger), ir.start, ir.startTimes);
step('Check the outline', t0);


// ---------- where the project goes ----------
const project = opt.project && resolve(out, opt.project), solution = opt.solution && resolve(out, opt.solution);
const uipx = (d) => { try { return readdirSync(d).filter((f) => f.endsWith('.uipx')).map((f) => join(d, f)); } catch { return []; } };
if (solution && !uipx(solution).length) fail('solution', `${solution} holds no .uipx.`);
if (!was && !solution && !opt.noSolution) {
  // a new project joins any solution above it, and one beside it is probably where the user wants it: theirs to choose
  const found = [];
  for (let d = project ?? out; ; d = dirname(d)) { found.push(...uipx(d)); if (d === dirname(d)) break; }
  if (!project && existsSync(out)) for (const e of readdirSync(out, { withFileTypes: true })) if (e.isDirectory()) found.push(...uipx(join(out, e.name)));
  if (found.length) fail('solution', 'A solution already exists here. Nothing was created.', { solutions: found, next: 'Settle which solution as references/workflow-guide.md step 1 says, then run the same command with --solution <dir> or --no-solution.' });
}
const home = project ?? join(solution ?? out, ir.name);
if (!was) for (const f of [source, join(home, 'project.uiproj'), ...(solution || project || opt.noSolution ? [] : [join(out, `${ir.name}Solution`)])]) if (existsSync(f)) fail('scaffold', `${f} already exists. Nothing was changed.`, { next: 'Edit it when it is the process asked for (Workflow step 8), else pass another --name.' });
mkdirSync(out, { recursive: true });

// ---------- build ----------
const uploads = !opt.noUpload && (was ? was.uploads || !!opt.upload : !opt.noSolution && !project && (!solution || opt.upload));
const signedIn = uploads ? signIn() : null;
// With no record of the upload in the user's own folder, the copy there may only be replaced when it is the one here.
const checkingCloud = was && uploads ? cloud(run, { solution: was.solution, uploaded: was.uploaded ?? was.written.bpmn }, ir.name, temp) : null;
// The resources the outline names. On the first run one that cannot be bound leaves its step for the next run, so the user
// gets the model all the same; after that the outline is what has to be put right.
const binds = binder(run, out);
const unbindable = [];
if (all(ir).some((s) => s.bind)) {
  const t = now(), why = uploads ? await signedIn : null;
  if (!why && was) if (kept?.seen.length) binds.trust(kept.seen, await account(), kept.account);
  const wrong = why ? [] : await binds.bind(ir);
  step('Find the named resources', t);
  if (was && wrong.length) fail('outline', 'Fix each line below, then run the same command once more. Nothing was changed.', { lines: wrong });
  unbindable.push(...wrong);
}
{
  const wrong = plan(ir), bound = all(ir).filter((s) => s.wire);
  if (wrong.length && (was || !bound.length)) fail('outline', 'Fix each line below, then run the same command once more. Nothing was changed.', { lines: wrong });
  if (wrong.length) { unbindable.push(...wrong); bound.forEach((s) => { delete s.wire; delete s.keep; }); }
  const t = now(), refused = await binds.prepare(ir);
  if (all(ir).some((s) => s.wire?.kind === 'connector')) step('Prepare the connectors', t);
  if (refused.length) { if (was) fail('outline', 'Fix each line below, then run the same command once more. Nothing was changed.', { lines: refused }); unbindable.push(...refused); all(ir).forEach((s) => { if (s.wire?.kind === 'connector') delete s.wire; }); }
}
// What the tenant has for the steps that need a resource, looked up while the process is built and uploaded, so it adds no
// time. With no upload the user is not signed in for it: a signed-out run looks nothing up.
let looking;
async function look() {
  const needs = needed();
  if (!needs.length) return null;
  const why = uploads ? await signedIn : (await run(['login', 'status', '--output', 'json'])).data.Status === 'Logged in' ? null : 'not signed in';
  if (why) return { off: why };
  account();
  const t = now(), l = lookup(run, needs, solution);
  // what each row takes and gives is read as soon as the rows are there, so the next outline can name it in one go
  const rows = () => l.read().map((r, i) => need(needs[i], r)), described = l.done.then(async () => { step('Look up resources', t); const n = rows(); await binds.describe(n); step('Read what they take', t); return n; });
  return { done: described, rows };
}
// The steps wiring has to give a resource, with the action asked for where this uip's list did not offer it.
const asked = () => new Map([ir.when, ...all(ir)].filter((n) => n.asked).map((n) => [short(n.label ?? n.event ?? ir.start), n.asked]));
const needed = () => { const a = asked(); return ir.unbound.map((n) => ({ ...n, ...(a.has(n.step) ? { asked: a.get(n.step) } : {}) })); };
// The engine's reserved expression names, from the builder SDK the CLI compiles with (workspace copy first, then the
// global one beside a PATH directory). Read as text: a workspace's code is never run for a list of names.
// Not found: a RESERVED_VARIABLE_NAME from validate renames the variable and builds once more.
const reserved = new Set();
{
  const file = 'node_modules/@uipath/maestro-builder-sdk/dist/bpmn/expression-namespaces.js';
  const f = [out, ...PATH_DIRS.flatMap((d) => [d, join(d, '..', 'lib')])].map((d) => join(d, file)).find((x) => existsSync(x));
  const list = f && /EXPRESSION_NAMESPACES\s*=[^[]*\[([^\]]*)\]/.exec(readFileSync(f, 'utf8'))?.[1];
  for (const m of (list ?? '').matchAll(/['"]([A-Za-z_$][\w$]*)['"]/g)) reserved.add(m[1].toLowerCase());
}

// The source is built while `init` runs, on the ids its template is known to carry; they are checked when it lands.
const tInit = now();
const scaffold = was ? Promise.resolve({ ...was.seed, dir: was.project, solution: was.solution }) : run(['maestro', 'bpmn', 'init', ir.name, ...(project ? ['--path', project] : []), ...(opt.noSolution ? ['--skip-solution-registration'] : []), '--output', 'json'], project ? out : solution ?? out)
  .then((r) => {
    if (!r.ok || !r.data.Path) return { failed: r.detail };
    const dir = resolve(out, r.data.Path), stub = readFileSync(join(dir, `${ir.name}.bpmn`), 'utf8');
    step('Create the project', tInit);
    return { dir, solution: solution ?? r.data.AutoCreatedSolution?.Path, processId: stub.match(/<bpmn:process id="([^"]+)"/)?.[1], migrationVersion: stub.match(/migrationVersion version="([^"]+)"/)?.[1] ?? null };
  });
const seed = was?.seed ?? { processId: 'Process_1', migrationVersion: '21', entryPointId: randomUUID() };
const built = join(temp, `${ir.name}.bpmn`);
const last = was && { source: readFileSync(source), bpmn: readFileSync(join(was.project, `${ir.name}.bpmn`)) };
// Once the project is there it stays, with the source: the caller fixes the source and carries on by hand.
async function stop(stage, detail) {
  const p = await scaffold;
  if (p.failed) fail('scaffold', 'Creating the project failed.', { detail: p.failed });
  if (was) { writeFileSync(source, last.source); writeFileSync(join(p.dir, `${ir.name}.bpmn`), last.bpmn); await run(['maestro', 'bpmn', 'refresh', p.dir, '--output', 'json']); fail(stage, `${stage} failed. The project is as it was.`, { detail, next: 'Fix the outline, then run the same command once more.' }); }
  const made = { project: p.dir, source, solution: p.solution, profile: opt.profile, uploads, seed, needs: [], written: { source: fingerprint(source), bpmn: fingerprint(join(p.dir, `${ir.name}.bpmn`)) } };
  writeFileSync(resultFile, JSON.stringify(made, null, 1) + '\n'); await keep(made);
  fail(stage, `${stage} failed.`, { detail, project: p.dir, source, next: 'When the detail is about something the outline says, fix the outline and run the same command once more. Else fix the source, then references/workflow-guide.md, from step 5.' });
}
async function build() {
  writeFileSync(source, emit(ir, seed, reserved));
  looking ??= look();
  for (const [label, args] of [['Compile', ['compile', source, '-o', built]], ['Format', ['format', built]]]) {
    const t = now(), r = await run(['maestro', 'bpmn', ...args], out);
    if (!r.ok) await stop(label, r.detail);
    step(label, t);
  }
}
// what compile lets through and `check` does not, once a step has values to be wrong about; compile reads what `prepare`
// recorded by itself, and check has to be told
const recorded = join('.flow-sdk', 'bindings.json');
async function check() {
  if (!all(ir).some((s) => s.wire || s.values || s.script)) return;
  const t = now(), r = await run(['maestro', 'bpmn', 'check', source, '--source', ...(existsSync(join(out, recorded)) ? ['--bindings', recorded] : [])], out);
  step('Check', t);
  // a blank the outline still has is under `notWired`, not a mistake in what was written
  const wrong = (r.data.Diagnostics ?? []).filter((d) => d.Level === 'error' && !open(d));
  if (!r.ok && (wrong.length || !r.data.Diagnostics)) await stop('Check', wrong.length ? wrong : r.detail);
}
const open = (d) => [...ir.unbound.map((n) => n.id), ...all(ir).filter((s) => s.el && blank(s.el, s.target) && !done(s)).map((s) => s._id), ...all(ir).filter((s) => s.missing).map((s) => s._id)].some((x) => d.NodeId === x || (!d.NodeId && d.Message?.includes(`"${x}"`)));
// true when validate found a reserved name that was not known, so the source has to be written again
async function validate() {
  const t = now(), r = await run(['maestro', 'bpmn', 'validate', built, '--output', 'json']);
  const names = [...r.detail.matchAll(/RESERVED_VARIABLE_NAME[^\n]*?['"`]([A-Za-z_$][\w$]*)['"`]/g)].map((m) => m[1].toLowerCase()).filter((n) => !reserved.has(n));
  names.forEach((n) => reserved.add(n));
  if (!names.length && r.data.Status !== 'Valid') await stop('Validate', r.data.Errors ?? r.detail);
  if (!names.length) step('Validate', t);
  return names.length > 0;
}
await build();
let checking = Promise.all([validate(), check()]).then(([again]) => again);
const p = await scaffold;
if (p.failed) fail('scaffold', 'Creating the project failed.', { detail: p.failed, source });
if (p.processId !== seed.processId || p.migrationVersion !== seed.migrationVersion) { await checking; Object.assign(seed, { processId: p.processId, migrationVersion: p.migrationVersion }); await build(); checking = validate(); }
const bpmn = join(p.dir, `${ir.name}.bpmn`);
const place = () => { copyFileSync(built, bpmn); return run(['maestro', 'bpmn', 'refresh', p.dir, '--output', 'json']); };
let t = now(), refreshing = place();
if (await checking) { await refreshing; await build(); if (await validate()) await stop('Validate', 'A variable still has a reserved name.'); t = now(); refreshing = place(); }
const refreshed = await refreshing;
if (!refreshed.ok) await stop('Refresh', refreshed.detail);
step('Refresh', t);

// ---------- upload ----------
const answer = { ok: true };
const record = { project: p.dir, source, solution: p.solution, profile: opt.profile ?? was?.profile, uploads, conditions: ir.conditions, seed, ...(was?.uploaded ? { uploaded: was.uploaded, url: was.url } : {}) };
if (uploads && p.solution) {
  const why = await signedIn, there = why ? null : await checkingCloud;
  if (there?.edited) {
    copyFileSync(there.edited, copy);
    writeFileSync(source, last.source); writeFileSync(bpmn, last.bpmn); await run(['maestro', 'bpmn', 'refresh', p.dir, '--output', 'json']);
    fail(...editedStop(copy, source));
  }
  if (why) answer.signInError = why;
  else if (there?.unchecked) answer.uploadError = `could not check the copy in Studio Web first: ${there.unchecked}`;
  else {
    const tUp = now(), r = await run(['solution', 'upload', p.solution, '--output', 'json']);
    step('Upload', tUp);
    if (r.ok) { answer.url = r.data.DesignerUrl ?? '<not returned by CLI>'; record.uploaded = fingerprint(bpmn); } else answer.uploadError = r.message ?? r.detail.slice(-400);
  }
}

// ---------- what is left ----------
const notOffered = [ir.when, ...all(ir)].filter((n) => n.asked).map((n) => ({ step: short(n.label ?? n.event ?? ir.start), id: n._id, asked: n.asked, writtenAs: n.el.id }));
const looked = await looking;
// the link does not wait for a slow lookup
const described = looked?.done ? await Promise.race([looked.done, new Promise((r) => setTimeout(() => r(null), 2500))]) : null;
const needs = described ?? looked?.rows?.() ?? needed().map((n) => need(n, { rows: [], why: `not checked: ${looked?.off}` }));
for (const n of notOffered) if (!needs.some((k) => k.step === n.step)) needs.push({ step: n.step, type: n.asked, missing: 'its action', why: `this version of uip does not offer ${n.asked}` });
const notWired = [...new Set(ir.unwired)];
Object.assign(record, { needs, notWired, checkTimes: ir.times, notOffered, written: { source: fingerprint(source), bpmn: fingerprint(bpmn) } });
// ---------- what the agent does with it ----------

const good = !answer.signInError && !answer.uploadError, lacking = all(ir).filter((s) => s.missing);
// Connecting ends with the user: what is open is asked, unless nothing was looked up, as for a signed-out run.
const ask = good && !looked?.off ? user.ask([...needs.map((n) => ({ step: n.step, lacks: [n.missing], found: (n.found ?? []).map(placed) })), ...lacking.map((s) => ({ step: s.label, lacks: s.missing.map((x) => x.name.replace(/([a-z])([A-Z])/g, '$1 $2').replace(/_/g, ' ').toLowerCase()) }))]) : null;
const rows = needs.map((n) => ({ step: n.step, missing: n.missing, why: n.found ? undefined : n.why, ...(ask && kindOf(n.type).maker ? { newOneFrom: kindOf(n.type).maker } : {}), ...(n.found ? { found: binds.offer(n) } : {}), ...(n.operations?.length ? { operations: binds.offerOperations(n) } : {}) }));
const more = good && (rows.some((n) => n.found) || unbindable.length || notWired.length), close = ask ? 'send `say` and `ask` in one message and end the turn' : 'send `say` and end the turn';
const fill = 'complete the same outline and run the same command again: name each `found` resource whose name and folder show it does the step\'s work ("-> …"), and add what `notWired` lists, from the request and from what earlier steps give. Any other plain name stands for what the start brings. Leave the rest';
const next = !more ? `${close[0].toUpperCase()}${close.slice(1)}.`
  : was ? `When the request settles something still open, ${fill}. Otherwise ${close}.`
  : `Send \`say\`. Then ${fill}. When there is nothing to complete, ${ask ? 'send `ask`' : 'end here'}.`;
const reason = (x) => x.replace(/\.$/, ''), allSet = was && !needs.length && !notWired.length && !unbindable.length;
const say = answer.signInError ? user.say('sign-in failed', { reason: reason(answer.signInError) }) : answer.uploadError ? user.say('upload failed', { reason: reason(answer.uploadError), folder: p.dir }) : answer.url ? user.say(allSet ? 'everything connected' : 'uploaded', { link: answer.url }) : user.say('not uploaded', { file: bpmn });
const told = { ...answer, say, ...(ask ? { ask } : {}), next, ...(unbindable.length ? { lines: unbindable } : {}), ...(rows.length ? { needs: rows } : {}), ...(notWired.length ? { notWired } : {}), ...(ir.times.length ? { checkTimes: ir.times } : {}), ...(ir.justText ? { justText: ir.justText } : {}), ...(notOffered.length ? { notOffered } : {}), result: resultFile };
writeFileSync(resultFile, JSON.stringify({ ...record, ...answer, timing: timing() }, null, 1) + '\n');
await keep({ ...record, ...answer });
console.log(JSON.stringify(told, null, 1));
process.exit(0);
