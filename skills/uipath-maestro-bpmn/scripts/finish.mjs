#!/usr/bin/env node
// After a change by hand to the `<Name>.bpmn.ts` that model.mjs wrote: checked, compiled and validated `<Name>.bpmn`, uploaded
// again when model.mjs uploaded it. See ../references/by-hand-guide.md, "Check and compile".
// Usage: node finish.mjs --name <Name> [--out <dir>] [--project <dir>] [--solution <dir>] [--profile <name>] [--upload | --no-upload]
// Run it from the directory `uip maestro registry prepare` ran in. Prints one JSON answer, for the agent and not the user.
// Exits 1 with { ok: false, stage, ... } when it stops; the project keeps its last good file, and the command can be run again.
import { copyFileSync, existsSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { cloud, editedStop, note } from './cloud.mjs';
import { place as placed } from './bind.mjs';
import { messages } from './messages.mjs';
import { short } from './outline.mjs';
import { earlier } from './record.mjs';
import { fail, fingerprint, now, options, runner, step, timing } from './uip.mjs';
import { notFilledBy, stillUnbound, unfilled } from './unbound.mjs';

const opt = options(
  process.argv.slice(2),
  {
    value: {
      '--name': 'name',
      '--out': 'out',
      '--project': 'project',
      '--solution': 'solution',
      '--profile': 'profile',
    },
    flag: { '--upload': 'upload', '--no-upload': 'noUpload' },
  },
  { out: '.' },
);
const user = messages(new URL('../SKILL.md', import.meta.url));
if (user.errors.length)
  fail('messages', 'The message blocks of SKILL.md cannot be read. Nothing was changed.', {
    lines: user.errors,
    next: 'Tell the user which lines to correct.',
  });
const before = earlier(opt),
  { file, source } = before;
if (!before.was)
  fail('arguments', 'Cannot read what the first script wrote, or its project is gone. Nothing was changed.', {
    next: 'Run this from the folder the first script ran in, or pass its --out.',
  });
before.check();
// what this run may do comes from the checked record; the rest is what the first script noted about the process
const was = { ...before.raw, ...before.was, source, profile: opt.profile ?? before.was.profile };
delete was.says;
const run = runner(was.profile),
  bpmn = join(was.project, `${opt.name}.bpmn`);
const temp = mkdtempSync(join(tmpdir(), 'bpmn-finish-'));
let keep = false;
process.on('exit', () => {
  if (!keep) rmSync(temp, { recursive: true, force: true });
});
const timed = (label, p) => {
  const t = now();
  return p.then((r) => {
    step(label, t);
    return r;
  });
};
const stop = (stage, r) =>
  fail(stage, `${stage} failed.`, {
    detail:
      r.data?.Diagnostics?.filter((d) => d.Level === 'error') ??
      (Array.isArray(r.data?.Errors) ? r.data.Errors : r.detail),
    source,
    next: 'Fix the source, then run this command once more.',
  });

// The user may have edited the canvas since the last upload, which another upload would replace. Read while the source builds.
const again = !opt.noUpload && ((was.uploads && !!was.url) || !!opt.upload);
// With no note of the upload, the copy there may only be replaced when it is the one here.
const checkingCloud = again
  ? timed(
      'Compare with Studio Web',
      cloud(run, { solution: was.solution, uploaded: was.uploaded ?? fingerprint(bpmn), bpmn }, opt.name, temp),
    )
  : null;

const built = join(temp, `${opt.name}.bpmn`);
// compile reads what `prepare` recorded by itself; check has to be told
const recorded = join('.flow-sdk', 'bindings.json');
const checking = timed(
    'Check',
    run(['maestro', 'bpmn', 'check', source, '--source', ...(existsSync(recorded) ? ['--bindings', recorded] : [])]),
  ),
  compiled = await timed('Compile', run(['maestro', 'bpmn', 'compile', source, '-o', built]));
const checked = await checking;
if (!checked.ok) stop('Check', checked);
if (!compiled.ok) stop('Compile', compiled);
const formatted = await timed('Format', run(['maestro', 'bpmn', 'format', built]));
if (!formatted.ok) stop('Format', formatted);
const seen = await checkingCloud;
if (seen?.edited) {
  keep = true;
  fail(...editedStop(seen.edited, source));
}
// refresh reads the project's own file, so the last good one is put back when it or validate refuses the new one
const last = join(temp, 'last.bpmn');
copyFileSync(bpmn, last);
copyFileSync(built, bpmn);
let warned = '';
for (const [label, args] of [
  ['Refresh', ['refresh', was.project]],
  ['Validate', ['validate', bpmn]],
]) {
  const r = await timed(label, run(['maestro', 'bpmn', ...args, '--output', 'json']));
  if (!r.ok || (label === 'Validate' && r.data.Status !== 'Valid')) {
    copyFileSync(last, bpmn);
    stop(label, r);
  }
  if (label === 'Validate') warned = String(r.data.Warnings ?? '');
}

const xml = readFileSync(bpmn, 'utf8'),
  { needResource, openValues, timing: first, uploadError, signInError, warnings: _, stopped, ...kept } = was;
const answer = { ...kept, ok: true };
if (again && seen.unchecked) answer.uploadError = `could not check the copy in Studio Web first: ${seen.unchecked}`;
else if (again) {
  const r = await timed('Upload', run(['solution', 'upload', was.solution, '--output', 'json']));
  if (r.ok) {
    answer.url = r.data.DesignerUrl ?? was.url;
    answer.uploaded = fingerprint(bpmn);
    note(bpmn, true);
  } else answer.uploadError = r.message ?? r.detail.slice(-400);
}

// ---------- what is still open ----------
answer.needs = (was.needs ?? []).filter((n) => !n.id || stillUnbound(xml, n.id));
// a condition the pseudocode gave only in words, which no step decides yet
const undecided = (was.conditions ?? []).filter((c) => xml.includes(`vars.${c.var}`) && unfilled(xml, [c.var]).length);
// a start or wait that still has the day it was given in place of a time
const xmlText = (x) => x.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
const timeless = (was.timeless ?? []).filter((x) =>
  xml
    .split(/(?=<bpmn:(?:startEvent|intermediateCatchEvent|boundaryEvent)\b)/)
    .some(
      (e) =>
        /^<bpmn:\w+Event\b[^>]*>/.exec(e)?.[0].includes(`name="${xmlText(x.step)}"`) &&
        /<bpmn:time(?:Cycle|Duration)\b[^>]*>(?:R\/)?P\d+D</.test(
          e.split(/<\/bpmn:(?:startEvent|intermediateCatchEvent|boundaryEvent)>/)[0],
        ),
    ),
);
// what validate still warns about, without what `needs` already says: a step with no resource, and what it would have set
const about = (n, l) =>
  (n.id && (l.includes(`#${n.id} `) || l.includes(`[${n.id}]`))) ||
  (n.type === 'Orchestrator.StartJob' && l.includes('is a literal, not a binding')) ||
  (n.sets ?? []).includes(/"vars\.(\w+)" is read but never/.exec(l)?.[1]);
answer.warnings = warned
  .split('\n')
  .filter((l) => /^\s*- /.test(l))
  .map((l) => l.trim().slice(2))
  .filter((l) => !answer.needs.some((n) => about(n, l)) && !undecided.some((c) => l.includes(`vars.${c.var}`)));
// a step or start connected by hand still has to hand on what the steps after it read
for (const n of was.needs ?? [])
  if (n.id && n.sets?.length && !stillUnbound(xml, n.id)) {
    const none = notFilledBy(xml, n.id, n.sets).filter((x) => xml.includes(`vars.${x}`));
    if (none.length)
      answer.warnings.push(
        `"${n.step}" (${n.id}) is connected but fills nothing into ${none.join(', ')}, which later steps read. Add them to its "outputs", such as { ${none[0]}: '=response.<field>' } for a connector`,
      );
  }
answer.uploads = again || (!opt.noUpload && was.uploads);
if (!answer.uploadError || !again)
  before.keep(answer, { account: before.kept?.account, seen: before.kept?.seen ?? [] });
writeFileSync(file, JSON.stringify({ ...answer, timing: first, finishTiming: timing() }, null, 1) + '\n');
const ask = answer.uploadError
  ? null
  : [
      ...timeless.map((x) => user.say('no time yet', x)),
      user.ask([
        ...answer.needs.map((n) => ({ step: n.step, lacks: [n.missing], found: (n.found ?? []).map(placed) })),
        ...undecided.map((c) => ({ step: short(c.text), lacks: ['how to tell'] })),
      ]),
    ]
      .filter(Boolean)
      .join('\n\n') || null;
const reason = (x) => String(x).replace(/\.$/, ''),
  say = answer.uploadError
    ? user.say('upload failed', { reason: reason(answer.uploadError), folder: was.project })
    : again
      ? user.say(ask ? 'uploaded' : 'everything connected', { link: answer.url })
      : user.say('not uploaded', { file: bpmn });
console.log(
  JSON.stringify(
    {
      ok: true,
      project: answer.project,
      ...(answer.uploadError ? { uploadError: answer.uploadError } : again ? { url: answer.url } : {}),
      say,
      ...(ask ? { ask } : {}),
      ...(answer.warnings.length ? { warnings: answer.warnings } : {}),
      result: file,
      next: `${answer.warnings.length ? 'Fix each warning the process causes, once, and run this command again. Then your' : 'Your'} whole reply is the text in ${ask ? '`say`, an empty line, then the text in `ask`' : '`say`'}, copied exactly.`,
    },
    null,
    1,
  ),
);
