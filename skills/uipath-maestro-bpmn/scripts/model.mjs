#!/usr/bin/env node
// Builds a new process: an outline, each step tagged with its element -> `<Name>.bpmn.ts` -> a validated `<Name>.bpmn`
// in a new project, uploaded to Studio Web. The grammar and the element ids are in ../SKILL.md, step 1 and "Elements".
// Run again with the same --name and a fuller outline, it rebuilds its own project: that is how a step gets its resource.
// Usage: node model.mjs --name <PascalCaseName> --outline <file|->  [--out <dir>] [--project <dir>]
//        --studio-web | --no-upload "<the user's words>"  [--english] [--model-only] [--solution <dir> [--upload] | --new-solution [<name>]] [--profile <name>]
// An option is added only when SKILL.md, step 2, says so.
// Prints one JSON answer, for the agent and not the user, and writes it with the step times to `<Name>.result.json` beside
// the source. Exits 1 with { ok: false, stage, error, ... } when it stops; before the project exists nothing is written,
// and after that the project and the source stay, for the caller to carry on from.
import { createHash, randomUUID } from 'node:crypto';
import {
  copyFileSync,
  existsSync,
  mkdirSync,
  mkdtempSync,
  readdirSync,
  readFileSync,
  rmSync,
  writeFileSync,
} from 'node:fs';
import { tmpdir } from 'node:os';
import { basename, dirname, join, resolve } from 'node:path';
import { all, checkOutline } from './elements.mjs';
import { binder, byHand, place as placed } from './bind.mjs';
import { cloud, editedStop, note as noteCopy } from './cloud.mjs';
import { emit } from './emit.mjs';
import { blank } from './recipes.mjs';
import { elementList } from './list.mjs';
import { kindOf, lookup, need } from './lookup.mjs';
import { unlike } from './language.mjs';
import { messages } from './messages.mjs';
import { parse, short, tree } from './outline.mjs';
import { done, misread, placeholders, plan, returning, toAssign, uncaught } from './plan.mjs';
import { earlier } from './record.mjs';
import { cycle, schedule, unreadable, untimed } from './times.mjs';
import { fail, fingerprint, now, options, runner, signIn, step, timing } from './uip.mjs';

const temp = mkdtempSync(join(tmpdir(), 'bpmn-model-'));
process.on('exit', () => rmSync(temp, { recursive: true, force: true }));
const opt = options(
  process.argv.slice(2),
  {
    value: {
      '--name': 'name',
      '--outline': 'outline',
      '--out': 'out',
      '--project': 'project',
      '--solution': 'solution',
      '--profile': 'profile',
    },
    flag: { '--english': 'english', '--model-only': 'modelOnly', '--studio-web': 'studioWeb', '--upload': 'upload' },
    maybe: { '--new-solution': 'newSolution', '--no-upload': 'noUpload' },
  },
  { out: '.' },
);
opt.noUpload = opt.noUpload === '' ? true : opt.noUpload;
if (!opt.outline) fail('arguments', 'Pass --outline <file>, or --outline - to read it from standard input.');
if (opt.solution && opt.newSolution) fail('arguments', 'Pass one of --solution and --new-solution.');
if (typeof opt.newSolution === 'string' && !/^[^\s.\\/:*?"<>|-][^\\/:*?"<>|]*$/.test(opt.newSolution))
  fail('arguments', 'Pass --new-solution with a plain name, not a path.');
const user = messages(new URL('../SKILL.md', import.meta.url));
if (user.errors.length)
  fail('messages', 'The message blocks of SKILL.md cannot be read. Nothing was changed.', {
    lines: user.errors,
    next: 'Tell the user which lines to correct.',
  });
// A run after the first rebuilds what the first one made, so it needs that run's own record of it.
const before = earlier(opt),
  { out, source, file: resultFile, copy, kept, was } = before;
if (
  was &&
  (fingerprint(source) !== was.written.source ||
    fingerprint(join(was.project, `${opt.name}.bpmn`)) !== was.written.bpmn)
)
  fail(
    'edited',
    'The process was changed by hand since this script wrote it, and a rebuild would lose that. Nothing was changed.',
    { source, next: 'Carry on in the source, then run finish.mjs --name <Name>.' },
  );
// Where a new process goes is said each time, so an upload the user ruled out never happens because an option was forgotten.
if (opt.noUpload && (opt.studioWeb || opt.upload))
  fail(
    'arguments',
    'Pass --studio-web to upload the model, or --no-upload to keep it on this computer, not both. Nothing was built.',
  );
const where =
  'Run the same command again. When the user says not to upload, publish or run anything, for now or at all, pass --no-upload with a few of their own words that say so, in double quotes. Asking to see the process first says no such thing: then pass --studio-web.';
const isNew = !was && !opt.project && !opt.solution;
if (isNew && !opt.studioWeb && !opt.noUpload && !opt.upload)
  fail('arguments', 'Say where the model goes. Nothing was built.', { next: where });
if (
  isNew &&
  opt.noUpload &&
  !/\p{L}{2}/u.test(opt.noUpload === true || /^<.*>$/.test(opt.noUpload) ? '' : opt.noUpload)
)
  fail('arguments', "--no-upload takes the user's own words that rule an upload out. Nothing was built or uploaded.", {
    next: where,
  });
// Only a solution an earlier run made for this process: uploading one the user named replaces their copy, and takes `--upload`.
if (was?.own && !was.says.uploads && opt.studioWeb) opt.upload = true;
if (was) before.check();
const run = runner(opt.profile ?? was?.profile);

// ---------- the outline ----------
let raw;
try {
  raw = readFileSync(opt.outline === '-' ? 0 : opt.outline, 'utf8');
} catch (e) {
  fail('arguments', `Cannot read the outline: ${e.message}`);
}
// the outline starts at its "when" line; anything before it is not read
raw = raw.slice(Math.max(0, raw.search(/^when\b/m)));
const o = parse(raw);
const ir = tree(o, opt.name);
const keep = async (made) => {
  try {
    const seen = binds.seen();
    before.keep(
      { ...made, own: was ? was.own : !solution && !project },
      seen.length ? { account: await account(), seen } : { seen: [] },
    );
  } catch {}
};
// Who the tenant's answers were read as, so a later run under another account or tenant asks again.
let who;
const account = () =>
  (who ??= run(['login', 'status', '--output', 'json']).then(({ data: d }) =>
    d.Status === 'Logged in'
      ? createHash('sha256')
          .update(
            JSON.stringify([
              opt.profile ?? was?.profile,
              d.BaseUrl,
              d.Organization,
              d.OrganizationName,
              d.Tenant,
              d.TenantName,
              d.UserId,
              d.UserEmail,
            ]),
          )
          .digest('hex')
          .slice(0, 16)
      : null,
  ));
const t0 = now(),
  list = await elementList(run);
// tags are checked even when a line could not be read, so one rerun fixes everything
const unknown = {},
  errors = [
    ...o.errors,
    ...checkOutline(ir, list, unknown),
    ...ir.starts
      .filter((s) => s.target?.def === 'bpmn:TimerEventDefinition')
      .map(unreadable)
      .filter(Boolean),
    ...misread(ir),
    ...uncaught(ir),
    ...returning(ir),
    ...placeholders(ir),
  ];
// the user's own words are the one thing here that shows what language they wrote in
const theirs =
  !was && !opt.english && typeof opt.noUpload === 'string'
    ? unlike(
        opt.noUpload,
        all(ir)
          .filter((s) => s.t === 'task')
          .map((s) => s.label),
      )
    : null;
if (theirs)
  errors.push(
    `the user writes in ${theirs} and these steps are in English: write what follows the keywords, such as steps, names, values and buttons, in ${theirs}. Only when the user asked for English, add --english`,
  );
if (errors.length) {
  const at = (e) => Number(/^line (\d+)/.exec(e)?.[1]) || 0;
  fail('outline', 'Fix each line below, then run the same command once more. Lines count from the "when" line.', {
    lines: errors.sort((a, b) => at(a) - at(b)),
    ...(Object.keys(unknown).length ? { available: unknown } : {}),
  });
}
for (const s of ir.starts)
  if (s.target.def === 'bpmn:TimerEventDefinition') {
    if (untimed(s)) {
      s.untimed = true;
      continue;
    }
    const at = schedule(s.trigger);
    s.cycle = cycle(at, s.label, ir.startTimes);
    s.days = at.days;
    s.only = at.only;
  }
step('Check the outline', t0);

// ---------- where the project goes ----------
const project = opt.project && resolve(out, opt.project),
  solution = opt.solution && resolve(out, opt.solution);
const uipx = (d) => {
  try {
    return readdirSync(d)
      .filter((f) => f.endsWith('.uipx'))
      .map((f) => join(d, f));
  } catch {
    return [];
  }
};
if (solution && !uipx(solution).length) fail('solution', `${solution} holds no .uipx.`);
// a solution called after the process may be a guess, so it is asked about as well
const alike = (n) => [ir.name, `${ir.name}Solution`].some((x) => x.toLowerCase() === n.toLowerCase());
let inside = false; // this folder is in a solution, which a new project would join by itself
if (!was && (!solution || (alike(basename(solution)) && !before.asked()))) {
  // a new project joins any solution above it, and one beside it is probably where the user wants it: theirs to choose
  const found = [],
    names = () => [...new Set(found.map((f) => basename(dirname(f))))];
  for (let d = project ?? out; ; d = dirname(d)) {
    found.push(...uipx(d));
    if (d === dirname(d)) break;
  }
  inside = found.length > 0;
  if (opt.newSolution && inside && project)
    fail('solution', 'That path is inside a solution, which a project there joins. Nothing was created.', {
      solutions: found,
      next: 'Leave out --project to make the new solution in this folder, or --new-solution to use the one that is there.',
    });
  // the user is asked once, whatever this run was told: an option only stands for their answer after the question
  const answered = typeof opt.newSolution === 'string' || ((opt.newSolution || project) && before.asked());
  if (!answered && existsSync(out))
    for (const e of readdirSync(out, { withFileTypes: true }))
      if (e.isDirectory()) found.push(...uipx(join(out, e.name)));
  if (!answered && found.length && (before.ask() || !(opt.newSolution || project || solution)))
    fail('solution', 'A solution already exists here. Nothing was created.', {
      solutions: found,
      say: user.say('which solution', { solutions: names().join(', ') }),
      next:
        `When the request itself names one of these solutions, use it.${names()
          .filter(alike)
          .map((n) => ` ${n} only shares the process's name: use it only when the request writes "${n}" itself.`)
          .join('')}` +
        ' When it asks for a new one or says nobody will answer, run the same command with --new-solution, never with one that exists. Otherwise your whole reply is the text in `say`, copied exactly; write nothing before or after it, and end the turn. Then run the same command with --new-solution, plus the name when the user gave one, with the same --project when the request names that path, or with --solution <dir>, and --upload too when the user picked that one after this question and has not ruled an upload out.',
    });
}
// A new solution gets the name the user gave, else the process's own; `init` makes the latter by itself unless it is taken.
const plain = `${ir.name}Solution`,
  named = typeof opt.newSolution === 'string' ? opt.newSolution : null,
  taken = (n) => existsSync(join(out, n));
if (!was && named && taken(named))
  fail('solution', `${join(out, named)} already exists. Nothing was created.`, {
    next: 'Pass --solution <dir> when the user meant that one, else ask them for another name.',
  });
if (named && project)
  fail('arguments', 'Pass --new-solution without --project: the project goes inside the new solution.');
let fresh = null;
if (!was && !solution && !project) {
  if (named) fresh = named;
  else if (inside && !taken(plain)) fresh = plain;
  else if (taken(plain)) for (let n = 2; !fresh; n++) if (!taken(plain + n)) fresh = plain + n;
}
const home = project ?? join(solution ?? out, ir.name);
if (!was)
  for (const f of [source, join(home, 'project.uiproj')])
    if (existsSync(f))
      fail('scaffold', `${f} already exists. Nothing was changed.`, {
        next: 'Edit it when it is the process asked for (references/by-hand-guide.md), else pass another --name.',
      });
mkdirSync(out, { recursive: true });

// ---------- build ----------
const uploads = !opt.noUpload && (was ? was.uploads || !!opt.upload : !project && (!solution || opt.upload));
const signedIn = uploads ? signIn(run) : null;
// With no record of the upload in the user's own folder, the copy there may only be replaced when it is the one here.
const checkingCloud =
  was && uploads
    ? cloud(
        run,
        {
          solution: was.solution,
          uploaded: was.uploaded ?? was.written.bpmn,
          bpmn: join(was.project, `${ir.name}.bpmn`),
        },
        ir.name,
        temp,
      )
    : null;
// The resources the outline names. On the first run one that cannot be bound leaves its step for the next run, so the user
// gets the model all the same; after that the outline is what has to be put right.
const own = solution ?? was?.solution,
  binds = binder(run, out, { solution: own, self: ir.name });
const unbindable = [];
if (all(ir).some((s) => s.bind)) {
  const t = now(),
    why = uploads ? await signedIn : null;
  if (!why && was) if (kept?.seen.length) binds.trust(kept.seen, await account(), kept.account);
  const wrong = why ? [] : await binds.bind(ir);
  step('Find the named resources', t);
  if (was && wrong.length)
    fail('outline', 'Fix each line below, then run the same command once more. Nothing was changed.', { lines: wrong });
  unbindable.push(...wrong);
}
{
  const wrong = plan(ir),
    bound = all(ir).filter((s) => s.uses);
  if (wrong.length && (was || !bound.length))
    fail('outline', 'Fix each line below, then run the same command once more. Nothing was changed.', { lines: wrong });
  if (wrong.length) {
    unbindable.push(...wrong);
    bound.forEach((s) => {
      delete s.uses;
      delete s.keep;
    });
  }
  const t = now(),
    refused = await binds.prepare(ir);
  if (all(ir).some((s) => s.uses?.kind === 'connector')) step('Prepare the connectors', t);
  all(ir).forEach((s) => {
    if (s.refused) {
      delete s.uses;
      s.keep = null;
    }
  });
  if (refused.length) {
    if (was)
      fail('outline', 'Fix each line below, then run the same command once more. Nothing was changed.', {
        lines: refused,
      });
    unbindable.push(...refused);
    all(ir).forEach((s) => {
      if (s.uses?.kind === 'connector') delete s.uses;
    });
  }
}
// What the tenant has for the steps that need a resource, looked up while the process is built and uploaded, so it adds no
// time. With no upload the user is not signed in for it: a signed-out run looks nothing up.
let looking;
async function look() {
  const needs = needed();
  if (!needs.length) return null;
  if (opt.modelOnly) return { off: 'only the model was asked for' };
  const why = uploads
    ? await signedIn
    : (await run(['login', 'status', '--output', 'json'])).data.Status === 'Logged in'
      ? null
      : 'not signed in';
  if (why) return { off: why };
  account();
  const t = now(),
    l = lookup(run, needs, own, ir.name);
  // what each row takes and gives is read as soon as the rows are there, so the next outline can name it in one go
  const rows = () => l.read().map((r, i) => need(needs[i], r)),
    described = l.done.then(async () => {
      step('Look up resources', t);
      const n = rows();
      await binds.describe(n);
      step('Read what they take', t);
      return n;
    });
  return { done: described, rows };
}
// The steps connecting has to give a resource, with the action asked for where this uip's list did not offer it.
const asked = () =>
  new Map([...ir.starts, ...all(ir)].filter((n) => n.asked).map((n) => [short(n.label ?? n.event), n.asked]));
const needed = () => {
  const a = asked();
  return ir.unbound.map((n) => ({ ...n, ...(a.has(n.step) ? { asked: a.get(n.step) } : {}) }));
};
// The names the engine keeps for itself. One that is not here yet comes back from validate as RESERVED_VARIABLE_NAME: the
// variable gets another name and the process is built once more.
const reserved = new Set(
  'bindings datafabric outputs result this vars iterator metadata orchestrator instanceglobals runtime senderinfo'.split(
    ' ',
  ),
);

// The source is built while `init` runs, on the ids its template is known to carry; they are checked when it lands.
const tInit = now();
const scaffold = was
  ? Promise.resolve({ ...was.seed, dir: was.project, solution: was.solution })
  : (fresh ? run(['solution', 'init', fresh, '--output', 'json'], out) : Promise.resolve({ ok: true }))
      .then((s) =>
        !s.ok
          ? s
          : run(
              ['maestro', 'bpmn', 'init', ir.name, ...(project ? ['--path', project] : []), '--output', 'json'],
              project ? out : (solution ?? (fresh ? join(out, fresh) : out)),
            ),
      )
      .then(async (r) => {
        if (!r.ok || !r.data.Path) return { failed: r.detail };
        const dir = resolve(out, r.data.Path),
          stub = readFileSync(join(dir, `${ir.name}.bpmn`), 'utf8');
        step('Create the project', tInit);
        const p = {
          dir,
          solution: solution ?? (fresh ? join(out, fresh) : r.data.AutoCreatedSolution?.Path),
          processId: stub.match(/<bpmn:process id="([^"]+)"/)?.[1],
          migrationVersion: stub.match(/migrationVersion version="([^"]+)"/)?.[1] ?? null,
        };
        await note(p);
        return p;
      });
const seed = was?.seed ?? { processId: 'Process_1', migrationVersion: '21', entryPointId: randomUUID() };
const built = join(temp, `${ir.name}.bpmn`);
const last = was && { source: readFileSync(source), bpmn: readFileSync(join(was.project, `${ir.name}.bpmn`)) };
// A first run notes the project as soon as there is one, so a run that is cut short can be run again.
async function note(p, stopped) {
  const made = {
    ...(stopped ? { stopped } : {}),
    project: p.dir,
    source,
    solution: p.solution,
    profile: opt.profile,
    uploads,
    seed: { ...seed, processId: p.processId, migrationVersion: p.migrationVersion },
    needs: [],
    written: { source: fingerprint(source), bpmn: fingerprint(join(p.dir, `${ir.name}.bpmn`)) },
  };
  writeFileSync(resultFile, JSON.stringify(made, null, 1) + '\n');
  await keep(made);
}
// Once the project is there it stays, with the source: the caller fixes the source and carries on by hand.
async function stop(stage, detail) {
  const p = await scaffold;
  if (p.failed) fail('scaffold', 'Creating the project failed.', { detail: p.failed });
  const stopped = { stage, detail };
  if (was) {
    writeFileSync(source, last.source);
    writeFileSync(join(p.dir, `${ir.name}.bpmn`), last.bpmn);
    await run(['maestro', 'bpmn', 'refresh', p.dir, '--output', 'json']);
    writeFileSync(resultFile, JSON.stringify({ ...before.raw, stopped }, null, 1) + '\n');
    fail(stage, `${stage} failed. The project is as it was.`, {
      detail,
      next: 'Fix the outline, then run the same command once more.',
    });
  }
  // what was drawn is there to look at and carry on from, and not the empty process the project began with
  const drew = stage !== 'Compile' && stage !== 'Format' && existsSync(built);
  if (drew) {
    copyFileSync(built, join(p.dir, `${ir.name}.bpmn`));
    await run(['maestro', 'bpmn', 'refresh', p.dir, '--output', 'json']);
  }
  await note(p, stopped);
  fail(stage, `${stage} failed.`, {
    detail,
    project: p.dir,
    source,
    result: resultFile,
    next:
      `The process ${drew ? 'has a mistake in it' : 'is still empty'}, so never end here. ` +
      'When the detail is about something the outline says, fix the outline and run the same command once more. Else fix the source, then run finish.mjs --name <Name>, and no compile of your own: without its layout the file cannot be opened.',
  });
}
let checkingSource;
async function build() {
  writeFileSync(source, emit(ir, seed, reserved));
  checkingSource ??= check(); // it needs only the source, and a second build changes only names and ids
  looking ??= look();
  for (const [label, args] of [
    ['Compile', ['compile', source, '-o', built]],
    ['Format', ['format', built]],
  ]) {
    const t = now(),
      r = await run(['maestro', 'bpmn', ...args], out);
    if (!r.ok) await stop(label, r.detail);
    step(label, t);
  }
  if (/<bpmn2?:process\b/.test(readFileSync(built, 'utf8')) && !/<bpmndi:BPMNShape\b/.test(readFileSync(built, 'utf8')))
    await stop('Format', 'The file came out without its layout, so nobody can open it.');
}
// what compile lets through and `check` does not, once a step has values to be wrong about; compile reads what `prepare`
// recorded by itself, and check has to be told
const recorded = join('.flow-sdk', 'bindings.json');
async function check() {
  if (!all(ir).some((s) => s.uses || s.values || s.script)) return;
  const t = now(),
    r = await run(
      [
        'maestro',
        'bpmn',
        'check',
        source,
        '--source',
        ...(existsSync(join(out, recorded)) ? ['--bindings', recorded] : []),
      ],
      out,
    );
  step('Check', t);
  return r;
}
// What it said counts once the process compiles: a source that doesn't is reported by compile.
async function settle() {
  const r = await checkingSource;
  if (!r) return;
  // a blank the outline still has is under `openValues`, not a mistake in what was written
  const wrong = (r.data.Diagnostics ?? []).filter((d) => d.Level === 'error' && !open(d));
  if (!r.ok && (wrong.length || !r.data.Diagnostics)) await stop('Check', wrong.length ? wrong : r.detail);
}
const open = (d) =>
  [
    ...ir.unbound.map((n) => n.id),
    ...all(ir)
      .filter((s) => s.el && blank(s.el, s.target) && !done(s))
      .map((s) => s._id),
    ...all(ir)
      .filter((s) => s.missing)
      .map((s) => s._id),
  ].some((x) => d.NodeId === x || (!d.NodeId && d.Message?.includes(`"${x}"`)));
// true when validate found a reserved name that was not known, so the source has to be written again
async function validate() {
  const t = now(),
    r = await run(['maestro', 'bpmn', 'validate', built, '--output', 'json']);
  const names = [...r.detail.matchAll(/RESERVED_VARIABLE_NAME[^\n]*?['"`]([A-Za-z_$][\w$]*)['"`]/g)]
    .map((m) => m[1].toLowerCase())
    .filter((n) => !reserved.has(n));
  names.forEach((n) => reserved.add(n));
  if (!names.length && r.data.Status !== 'Valid') await stop('Validate', r.data.Errors ?? r.detail);
  if (!names.length) step('Validate', t);
  return names.length > 0;
}
await build();
let checking = Promise.all([validate(), settle()]).then(([again]) => again);
const p = await scaffold;
if (p.failed) fail('scaffold', 'Creating the project failed.', { detail: p.failed, source });
if (p.processId !== seed.processId || p.migrationVersion !== seed.migrationVersion) {
  await checking;
  Object.assign(seed, { processId: p.processId, migrationVersion: p.migrationVersion });
  await build();
  checking = validate();
}
const bpmn = join(p.dir, `${ir.name}.bpmn`);
const place = () => {
  copyFileSync(built, bpmn);
  return run(['maestro', 'bpmn', 'refresh', p.dir, '--output', 'json']);
};
let t = now(),
  refreshing = place();
if (await checking) {
  await refreshing;
  await build();
  if (await validate()) await stop('Validate', 'A variable still has a reserved name.');
  t = now();
  refreshing = place();
}
const refreshed = await refreshing;
if (!was) await note(p);
if (!refreshed.ok) await stop('Refresh', refreshed.detail);
step('Refresh', t);

// ---------- upload ----------
const answer = { ok: true };
const record = {
  project: p.dir,
  source,
  solution: p.solution,
  profile: opt.profile ?? was?.profile,
  uploads,
  conditions: ir.conditions,
  timeless: ir.timeless,
  shown: ir.shown,
  seed,
  ...(was?.uploaded ? { uploaded: was.uploaded, url: was.url } : {}),
};
if (uploads && p.solution) {
  const why = await signedIn,
    there = why ? null : await checkingCloud;
  if (there?.edited) {
    copyFileSync(there.edited, copy);
    writeFileSync(source, last.source);
    writeFileSync(bpmn, last.bpmn);
    await run(['maestro', 'bpmn', 'refresh', p.dir, '--output', 'json']);
    fail(...editedStop(copy, source));
  }
  if (why) answer.signInError = why;
  else if (there?.unchecked) answer.uploadError = `could not check the copy in Studio Web first: ${there.unchecked}`;
  else {
    const tUp = now(),
      r = await run(['solution', 'upload', p.solution, '--output', 'json']);
    step('Upload', tUp);
    if (r.ok) {
      answer.url = r.data.DesignerUrl ?? '<not returned by CLI>';
      record.uploaded = fingerprint(bpmn);
      noteCopy(bpmn, true);
    } else answer.uploadError = r.message ?? r.detail.slice(-400);
  }
}

// ---------- what is left ----------
const notOffered = [...ir.starts, ...all(ir)]
  .filter((n) => n.asked)
  .map((n) => ({ step: short(n.label ?? n.event), id: n._id, asked: n.asked, writtenAs: n.el.id }));
const looked = await looking;
// the link does not wait for a slow lookup
const described = looked?.done
  ? await Promise.race([looked.done, new Promise((r) => setTimeout(() => r(null), 2500))])
  : null;
const needs =
  described ?? looked?.rows?.() ?? needed().map((n) => need(n, { rows: [], why: `not checked: ${looked?.off}` }));
for (const n of notOffered)
  if (!needs.some((k) => k.step === n.step))
    needs.push({
      step: n.step,
      type: n.asked,
      missing: 'its action',
      why: `this version of uip does not offer ${n.asked}`,
    });
// a condition nobody has said how to tell is easily taken for one to ask about again, also once the user left it to the agent
const openValues = [...new Set(ir.openValues)].map((x) =>
  ir.conditions.some((c) => c.text === x)
    ? `${x} (nothing says how to tell: when the request or the user says how, or leaves it to you, write the rule, as an "if" on a value or as code in a [BPMN.ScriptTask] step before it)`
    : x,
);
Object.assign(record, {
  needs,
  openValues,
  onlyEnds: ir.onlyEnds,
  checkTimes: ir.times,
  notOffered,
  written: { source: fingerprint(source), bpmn: fingerprint(bpmn) },
});
// ---------- what the agent does with it ----------

const good = !answer.signInError && !answer.uploadError,
  lacking = all(ir).filter((s) => s.missing);
// a fixed value for a step that has no place for it yet is said, since the process can't hold it
const fixedOf = (given) => {
  const own = Object.entries(given ?? {})
    .filter(
      ([, v]) =>
        ['string', 'number', 'boolean'].includes(typeof v) && !String(v).startsWith('=') && String(v).length < 60,
    )
    .map(
      ([k, v]) =>
        `${k
          .replace(/([a-z])([A-Z])/g, '$1 $2')
          .replace(/_/g, ' ')
          .toLowerCase()} ${v}`,
    );
  return own.length ? ` (${own.join(', ')})` : '';
};
// Connecting ends with the user: what is open is asked, unless the user only wants to see the model or nothing was looked up, as for a signed-out run.
const asks = good && !opt.modelOnly,
  off = new Map(
    all(ir)
      .filter((s) => s.refused)
      .map((s) => [s._id, s.refused]),
  ),
  pending =
    asks && !looked?.off
      ? user.ask([
          ...needs
            .filter((n) => !off.has(n.id))
            .map((n) => ({
              step: n.step,
              lacks: [
                `${n.found || !/^a connection$/.test(n.missing) ? n.missing : 'a connection, and which app it is for'}${fixedOf(n.given)}`,
              ],
              found: (n.found ?? []).map(placed),
            })),
          ...lacking.map((s) => ({
            step: s.label,
            lacks: s.missing.map((x) =>
              x.name
                .replace(/([a-z])([A-Z])/g, '$1 $2')
                .replace(/_/g, ' ')
                .toLowerCase(),
            ),
          })),
          ...ir.blanks.map((b) => ({ step: b.step, lacks: [b.lacks] })),
          ...ir.conditions.map((c) => ({ step: short(c.text), lacks: ['how to tell'] })),
        ])
      : null,
  assign = asks ? toAssign(ir).map((a) => user.say('a task to assign', a)) : [];
// what the process does in place of a time nobody gave is always told, also when nothing else is asked
const cannot = asks
  ? all(ir)
      .filter((s) => s.refused)
      .map((s) => user.say('cannot be connected here', { step: short(s.label), name: s.refused }))
  : [];
const timeless = (good ? ir.timeless : []).map((x) => user.say('no time yet', x)),
  ask = [...timeless, ...cannot, pending, ...assign].filter(Boolean).join('\n\n') || null;
const rows = needs.map((n) =>
  off.has(n.id)
    ? {
        step: n.step,
        missing: n.missing,
        why: 'this version of uip refuses to read connections, so the user picks it in Studio Web; naming it again changes nothing',
      }
    : {
        step: n.step,
        missing: n.missing,
        why: n.found ? undefined : n.why,
        ...(ask && kindOf(n.type).maker
          ? {
              newOneFrom: `${kindOf(n.type).maker}, only after the user has seen its name and folder and said yes, also when they asked for a new one`,
            }
          : {}),
        ...(byHand(n.type)
          ? {
              byHand: `once the rest is connected, as references/connectors.md#6-connector-events says${n.found ? `, on ${n.found.map(placed).join(' or ')}` : ''}; leave its line as it is`,
            }
          : n.found
            ? { found: binds.offer(n) }
            : {}),
        ...(n.own ? { onlyWhenTheRequestNamesIt: n.own } : {}),
        ...(n.operations?.length ? { operations: binds.offerOperations(n) } : {}),
      },
);
const more =
    good &&
    ((was && rows.length && !opt.modelOnly) || rows.some((n) => n.found) || unbindable.length || openValues.length),
  only = (what) =>
    `your whole reply is the text in ${what}, copied exactly${ir.notes ? ', and then, in one line, what `notes` has you tell the user, if anything' : ''}. Write nothing ${ir.notes ? 'else' : 'before or after it'}, and end the turn`,
  close = only(ask ? '`say`, an empty line, then the text in `ask`' : '`say`');
const ends = ir.onlyEnds.length
  ? 'the step for what the request says happens at a line in `onlyEnds`, such as telling someone or sending it back; when it says nothing, that line is right'
  : '';
const fill = `complete the same outline and run the same command again: name each \`found\` resource whose name and folder show it does the step's work ("-> …"), and add what \`openValues\` lists, from the request and from what earlier steps give${ends ? `, and ${ends}` : ''}. Any other plain name stands for what the start brings. Leave the rest`;
const next =
  !more && ends
    ? `When the request says something happens at a line in \`onlyEnds\`, such as telling someone, keeping the answer or sending it back, add that as a step there and run the same command again. Otherwise change nothing: ${close}.`
    : !more
      ? `${close[0].toUpperCase()}${close.slice(1)}.`
      : was
        ? `When the request settles something still open, or the user left it to you, ${fill}. What was left to you becomes a rule of the process: an "if", or code in a [BPMN.ScriptTask] step, also when it is a step under \`needs\`: one the user told you to decide is never left open. Otherwise ${close}.`
        : `Send the text in \`say\`, copied exactly, with nothing before or after it, as a progress update and not as your last message. Then, in the same turn, ${fill}. When there is nothing to complete, ${ask ? only('`ask`') : ir.notes ? 'say in one line what `notes` has you tell the user, if anything, and end the turn' : 'end the turn with no further text'}.`;
const reason = (x) => x.replace(/\.$/, ''),
  allSet = was && !needs.length && !openValues.length && !unbindable.length;
const say = answer.signInError
  ? user.say('sign-in failed', { reason: reason(answer.signInError) })
  : answer.uploadError
    ? user.say('upload failed', { reason: reason(answer.uploadError), folder: p.dir })
    : answer.url
      ? user.say(allSet ? 'everything connected' : 'uploaded', { link: answer.url })
      : user.say('not uploaded', { file: bpmn });
// `next` comes last, as what to do after all the rest is read
const told =
  opt.modelOnly && good
    ? {
        ...answer,
        say,
        ...(ask ? { ask } : {}),
        ...(unbindable.length ? { lines: unbindable } : {}),
        ...(ir.notes ? { notes: [...new Set(ir.notes)] } : {}),
        result: resultFile,
        next: `The file is what the user asked to see, so describe nothing: ${close}.`,
      }
    : {
        ...answer,
        say,
        ...(ask ? { ask } : {}),
        ...(unbindable.length ? { lines: unbindable } : {}),
        ...(ir.shown?.length ? { shown: ir.shown } : {}),
        ...(rows.length ? { needs: rows } : {}),
        ...(openValues.length ? { openValues } : {}),
        ...(ir.notes ? { notes: [...new Set(ir.notes)] } : {}),
        ...(ir.onlyEnds.length ? { onlyEnds: ir.onlyEnds } : {}),
        ...(ir.times.length ? { checkTimes: ir.times } : {}),
        ...(ir.justText ? { justText: ir.justText } : {}),
        ...(ir.fromTheStart ? { fromTheStart: ir.fromTheStart } : {}),
        ...(notOffered.length ? { notOffered } : {}),
        result: resultFile,
        next,
      };
writeFileSync(resultFile, JSON.stringify({ ...record, ...answer, timing: timing() }, null, 1) + '\n');
await keep({ ...record, ...answer });
console.log(JSON.stringify(told, null, 1));
process.exit(0);
