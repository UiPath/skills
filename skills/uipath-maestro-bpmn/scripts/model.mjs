#!/usr/bin/env node
// Models a new process: an outline, each step tagged with its element -> `<Name>.bpmn.ts` -> a validated `<Name>.bpmn`
// in a new project, uploaded to Studio Web. The grammar and the element ids are in ../SKILL.md, "Model".
// Usage: node model.mjs --name <PascalCaseName> --outline <file|->  [--out <dir>] [--project <dir>]
//        [--solution <dir> [--upload] | --no-solution] [--no-upload] [--profile <name>]
// Prints one JSON answer, for the agent and not the user, and writes it with the step times to `<Name>.result.json` beside
// the source. Exits 1 with { ok: false, stage, error, ... } when it stops; before the project exists nothing is written,
// and after that the project and the source stay, for the caller to carry on from.
import { spawn } from 'node:child_process';
import { randomUUID } from 'node:crypto';
import { copyFileSync, existsSync, mkdirSync, mkdtempSync, readdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { delimiter, dirname, isAbsolute, join, resolve } from 'node:path';
import { all, checkOutline, normalize } from './elements.mjs';
import { cycle, emit } from './emit.mjs';
import { parse, schedule, short } from './outline.mjs';

// The one place that names the command serving the element list. ELEMENT_LIST_FILE=<file> reads a saved copy of its
// JSON output instead (tests).
const ELEMENT_LIST = ['maestro', 'bpmn', 'registry', 'catalog', '--output', 'json'];

const now = () => performance.now();
const temp = mkdtempSync(join(tmpdir(), 'bpmn-model-'));
process.on('exit', () => rmSync(temp, { recursive: true, force: true }));
function fail(stage, error, extra = {}) { console.log(JSON.stringify({ ok: false, stage, error, ...extra }, null, 1)); process.exit(1); }
const STEPS = [];
const step = (label, t) => STEPS.push({ step: label, startMs: Math.round(t), ms: Math.round(now() - t) });

// ---------- args ----------
const VALUE = { '--name': 'name', '--outline': 'outline', '--out': 'out', '--project': 'project', '--solution': 'solution', '--profile': 'profile' };
const FLAG = { '--no-solution': 'noSolution', '--upload': 'upload', '--no-upload': 'noUpload' };
const opt = { out: '.' };
for (let argv = process.argv.slice(2), i = 0; i < argv.length; i++) {
  if (FLAG[argv[i]]) opt[FLAG[argv[i]]] = true;
  else if (VALUE[argv[i]] && argv[i + 1] !== undefined) opt[VALUE[argv[i]]] = argv[++i];
  else fail('arguments', `Unknown argument, or one with no value: ${argv[i]}`);
}
if (!/^[A-Za-z][A-Za-z0-9_-]*$/.test(opt.name ?? '')) fail('arguments', 'Pass --name <PascalCaseName>: a letter, then letters, digits, "_" or "-".');
if (!opt.outline) fail('arguments', 'Pass --outline <file>, or --outline - to read it from standard input.');
if (opt.solution && opt.noSolution) fail('arguments', 'Pass --solution or --no-solution, not both.');

// ---------- uip ----------
// On Windows npm installs uip as a uip.cmd shim, which spawn cannot start without a shell; its entry script is run with
// this node instead, so no argument is ever read by cmd.exe.
const PATH_DIRS = (process.env.PATH ?? process.env.Path ?? '').split(delimiter).filter((d) => isAbsolute(d));
function uipCommand() {
  if (process.platform !== 'win32') return ['uip'];
  for (const dir of PATH_DIRS) {
    const shim = join(dir, 'uip.cmd'), m = existsSync(shim) && /"%dp0%\\([^"]+)"\s+%\*/.exec(readFileSync(shim, 'utf8'));
    if (m) return [process.execPath, resolve(dir, m[1].replace(/\\/g, '/'))];
  }
  return fail('arguments', 'No uip.cmd on PATH names its entry script; install uip through npm.');
}
const UIP = uipCommand();
// the run's uip must not update itself between two steps
const ENV = { ...process.env, UIPATH_CLI_DISABLE_VERSION_SYNC: '1', UIPATH_CLI_DISABLE_TOOL_LINE_CHECK: '1' };
// The JSON answer is on stdout; stderr carries log lines, which may hold braces of their own.
function run(args, cwd) {
  return new Promise((res) => {
    const c = spawn(UIP[0], [...UIP.slice(1), ...args, ...(opt.profile ? ['--profile', opt.profile] : [])], { cwd, env: ENV, stdio: ['ignore', 'pipe', 'pipe'] });
    let out = '', err = '';
    c.stdout.on('data', (d) => (out += d)); c.stderr.on('data', (d) => (err += d));
    c.on('error', (e) => res({ ok: false, data: {}, detail: String(e) }));
    c.on('close', (code) => {
      let j = {}; try { j = JSON.parse(out.slice(out.indexOf('{'))); } catch {}
      res({ ok: code === 0 && j.Result !== 'Failure', data: j.Data ?? {}, message: j.Message?.split('\n')[0], detail: `${out}\n${err}`.trim().slice(-1500) });
    });
  });
}

// ---------- the element list ----------
async function elementList() {
  let r;
  if (process.env.ELEMENT_LIST_FILE) try { r = { ok: true, data: JSON.parse(readFileSync(process.env.ELEMENT_LIST_FILE, 'utf8')).Data }; } catch (e) { r = { ok: false, detail: String(e) }; }
  else r = await run(ELEMENT_LIST);
  const list = r.ok ? normalize(r.data) : null;
  if (!list) fail('elements', `\`uip ${ELEMENT_LIST.slice(0, 4).join(' ')}\` gave no element list.`, { detail: r.detail, next: 'Nothing was created. Build by hand: SKILL.md, Workflow, from step 1.' });
  return list;
}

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
const t0 = now(), list = await elementList();
// tags are checked even when a line could not be read, so one rerun fixes everything
const unknown = {}, errors = [...o.errors, ...checkOutline(ir, list, unknown)];
if (errors.length) {
  const at = (e) => Number(/^line (\d+)/.exec(e)?.[1]) || 0;
  fail('outline', 'Fix each line below, then run the same command once more. Lines count from the "when" line.', { lines: errors.sort((a, b) => at(a) - at(b)), ...(Object.keys(unknown).length ? { available: unknown } : {}) });
}
ir.startEl = ir.when.el; ir.startTarget = ir.when.target;
if (ir.startTarget.def === 'bpmn:TimerEventDefinition') ir.cycle = cycle(schedule(o.trigger), ir.start, ir.startTimes);
step('Check the outline', t0);

// ---------- where the project goes ----------
const out = resolve(opt.out), project = opt.project && resolve(out, opt.project), solution = opt.solution && resolve(out, opt.solution);
const source = join(out, `${ir.name}.bpmn.ts`);
const uipx = (d) => { try { return readdirSync(d).filter((f) => f.endsWith('.uipx')).map((f) => join(d, f)); } catch { return []; } };
if (solution && !uipx(solution).length) fail('solution', `${solution} holds no .uipx.`);
if (!solution && !opt.noSolution) {
  // a new project joins any solution above it, and one beside it is probably where the user wants it: theirs to choose
  const found = [];
  for (let d = project ?? out; ; d = dirname(d)) { found.push(...uipx(d)); if (d === dirname(d)) break; }
  if (!project && existsSync(out)) for (const e of readdirSync(out, { withFileTypes: true })) if (e.isDirectory()) found.push(...uipx(join(out, e.name)));
  if (found.length) fail('solution', 'A solution already exists here. Nothing was created.', { solutions: found, next: 'Settle which solution as SKILL.md, Workflow step 1 says, then run the same command with --solution <dir> or --no-solution.' });
}
const home = project ?? join(solution ?? out, ir.name);
for (const f of [source, join(home, 'project.uiproj'), ...(solution || project || opt.noSolution ? [] : [join(out, `${ir.name}Solution`)])]) if (existsSync(f)) fail('scaffold', `${f} already exists. Nothing was changed.`, { next: 'Edit it when it is the process asked for (Workflow step 8), else pass another --name.' });
mkdirSync(out, { recursive: true });

// ---------- build ----------
const uploads = !opt.noUpload && !opt.noSolution && !project && (!solution || opt.upload);
const signedIn = uploads ? signIn() : null;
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
const scaffold = run(['maestro', 'bpmn', 'init', ir.name, ...(project ? ['--path', project] : []), ...(opt.noSolution ? ['--skip-solution-registration'] : []), '--output', 'json'], project ? out : solution ?? out)
  .then((r) => {
    if (!r.ok || !r.data.Path) return { failed: r.detail };
    const dir = resolve(out, r.data.Path), stub = readFileSync(join(dir, `${ir.name}.bpmn`), 'utf8');
    step('Create the project', tInit);
    return { dir, solution: solution ?? r.data.AutoCreatedSolution?.Path, processId: stub.match(/<bpmn:process id="([^"]+)"/)?.[1], migrationVersion: stub.match(/migrationVersion version="([^"]+)"/)?.[1] ?? null };
  });
const seed = { processId: 'Process_1', migrationVersion: '21', entryPointId: randomUUID() };
const built = join(temp, `${ir.name}.bpmn`);
// Once the project is there it stays, with the source: the caller fixes the source and carries on by hand.
async function stop(stage, detail) {
  const p = await scaffold;
  if (p.failed) fail('scaffold', 'Creating the project failed.', { detail: p.failed });
  fail(stage, `${stage} failed.`, { detail, project: p.dir, source, next: 'Fix the source, then SKILL.md, Workflow, from step 5.' });
}
async function build() {
  writeFileSync(source, emit(ir, seed, reserved));
  for (const [label, args] of [['Compile', ['compile', source, '-o', built]], ['Format', ['format', built]]]) {
    const t = now(), r = await run(['maestro', 'bpmn', ...args]);
    if (!r.ok) await stop(label, r.detail);
    step(label, t);
  }
}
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
let checking = validate();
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
const answer = { ok: true, project: p.dir, source, result: join(out, `${ir.name}.result.json`) };
if (uploads && p.solution) {
  const why = await signedIn;
  if (why) answer.signInError = why;
  else {
    const tUp = now(), r = await run(['solution', 'upload', p.solution, '--output', 'json']);
    step('Upload', tUp);
    if (r.ok) answer.url = r.data.DesignerUrl ?? '<not returned by CLI>'; else answer.uploadError = r.message ?? r.detail.slice(-400);
  }
}

// What is left for wiring.
Object.assign(answer, {
  needResource: ir.unbound, notWired: [...new Set(ir.unwired)], checkTimes: ir.times,
  notOffered: [ir.when, ...all(ir)].filter((n) => n.asked).map((n) => ({ step: short(n.label ?? n.event ?? ir.start), asked: n.asked, writtenAs: n.el.id })),
});
writeFileSync(answer.result, JSON.stringify({ ...answer, timing: { startedAt: Math.round(performance.timeOrigin), totalMs: Math.round(now()), steps: STEPS } }, null, 1) + '\n');
console.log(JSON.stringify(answer, null, 1));
