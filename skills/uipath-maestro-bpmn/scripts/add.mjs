#!/usr/bin/env node
// Adds steps to a process that exists: an outline of the new steps alone, and the step they come after. Every other element,
// its layout included, stays as it is. The grammar and the element ids are those of model.mjs (../SKILL.md, step 1 and "Elements").
// Usage: node add.mjs --bpmn <Project>/<Name>.bpmn --after <id or name> [--before <id or name>] --outline <file|-> [--profile <name>]
// `--before` names the step the new ones lead to, for a place more than one path leaves. Prints one JSON answer for the agent.
// Exits 1 with { ok: false, stage, ... } when it stops, and the process is then as it was. Uploads nothing.
import { copyFileSync, existsSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { basename, dirname, join, resolve } from 'node:path';
import { binder, solutionOf } from './bind.mjs';
import { note } from './cloud.mjs';
import { all, checkOutline, ended } from './elements.mjs';
import { emit } from './emit.mjs';
import { elementList } from './list.mjs';
import { parse, short, tree } from './outline.mjs';
import { kindOf } from './lookup.mjs';
import { messages } from './messages.mjs';
import { done, misread, placeholders, plan, toAssign } from './plan.mjs';
import { blank } from './recipes.mjs';
import { insert, scan } from './splice.mjs';
import { fail, options, runner } from './uip.mjs';

const user = messages(new URL('../SKILL.md', import.meta.url));
if (user.errors.length)
  fail('messages', 'The message blocks of SKILL.md cannot be read. Nothing was changed.', {
    lines: user.errors,
    next: 'Tell the user which lines to correct.',
  });
const opt = options(
  process.argv.slice(2),
  {
    value: {
      '--bpmn': 'bpmn',
      '--after': 'after',
      '--before': 'before',
      '--outline': 'outline',
      '--profile': 'profile',
    },
  },
  { name: 'Added' },
);
if (!opt.bpmn || !opt.after || !opt.outline)
  fail('arguments', 'Pass --bpmn <file>, --after <id or name> and --outline <file|->.');
const bpmn = resolve(opt.bpmn),
  name = basename(bpmn, '.bpmn'),
  cwd = process.cwd(),
  run = runner(opt.profile);
if (!existsSync(bpmn)) fail('arguments', `${bpmn} does not exist.`);
const temp = mkdtempSync(join(tmpdir(), 'bpmn-add-'));
process.on('exit', () => rmSync(temp, { recursive: true, force: true }));
const FIX = 'Fix each line below, then run the same command once more. Nothing was changed.';
const cli = async (label, args) => {
  const r = await run(['maestro', 'bpmn', ...args], cwd);
  if (!r.ok)
    fail(label, `${label} failed. Nothing was changed.`, {
      detail: r.data?.Diagnostics?.filter((d) => d.Level === 'error' && d.Origin !== 'pre-existing') ?? r.detail,
    });
  return r;
};

let raw;
try {
  raw = readFileSync(opt.outline === '-' ? 0 : opt.outline, 'utf8');
} catch (e) {
  fail('arguments', `Cannot read the outline: ${e.message}`);
}
// the steps stand alone, so the line that starts a process is put in front of them; line numbers still count from the first step
if (/^\s*when\b/i.test(raw)) fail('outline', 'Write only the new steps, without a "when" line.');
const o = parse(
  `when added [bpmn:StartEvent]:\n${raw
    .split('\n')
    .map((l) => `  ${l}`)
    .join('\n')}`,
);
const shift = (l) => l.replace(/^line (\d+)/, (_, n) => `line ${n - 1}`);
const edited = join(temp, `${name}.bpmn.ts`);
const [list] = await Promise.all([
  elementList(run),
  cli('Decompile', ['decompile', bpmn, '-o', edited, '--output', 'json']),
]);
const ir = tree(o, 'Added', 'Added end');
const unknown = {},
  errors = [
    ...o.errors,
    ...checkOutline(ir, list, unknown),
    ...(o.anywhere.length ? ['an "anywhere" handler covers the whole process and cannot be added after a step'] : []),
    ...all(ir)
      .filter((s) => s.returns)
      .map((s) => `line ${s.n} "${s.src}": what the process returns is changed in its .bpmn.ts, not here`),
  ];
if (errors.length)
  fail('outline', FIX, { lines: errors.map(shift), ...(Object.keys(unknown).length ? { available: unknown } : {}) });
if (ended(ir.paths[0].steps))
  fail('outline', 'Every path of the new steps ends, so nothing would reach the step after them. Let one path go on.');

const source = readFileSync(edited, 'utf8'),
  was = scan(source),
  at = was.place(opt.after, opt.before);
if (at.error) fail('place', at.error, at.choices ? { choices: at.choices } : {});
const misreads = [...misread(ir, was.held), ...placeholders(ir)];
if (misreads.length) fail('outline', FIX, { lines: misreads.map(shift) });
Object.assign(ir, { held: was.held, ids: was.ids, around: at.around.map((l) => l.n), inner: at.inner });
const binds = binder(run, cwd, { solution: solutionOf(dirname(bpmn)), self: name }),
  wrong = all(ir).some((s) => s.bind) ? await binds.bind(ir) : [];
wrong.push(...(wrong.length ? [] : plan(ir)));
if (!wrong.length)
  wrong.push(
    ...(await binds.prepare(ir)),
    ...all(ir)
      .filter((s) => s.refused)
      .map(
        (s) =>
          `line ${s.n} "${s.src}": this version of uip refuses to read connections. Take the "->" part off, keep the values under it, and tell the user to pick ${s.refused} for it in Studio Web`,
      ),
  );
if (wrong.length) fail('outline', FIX, { lines: wrong.map(shift) });

// The new steps are compiled on their own, and what they come to is put between the two steps.
const part = join(temp, 'Added.bpmn.ts'),
  flat = join(temp, 'Flat.bpmn.ts'),
  built = join(temp, 'Added.bpmn');
writeFileSync(part, emit(ir, {}, new Set(was.reserved)));
await cli('Compile', ['compile', part, '-o', built]);
await cli('Decompile', ['decompile', built, '-o', flat, '--output', 'json']);
const spliced = insert(source, readFileSync(flat, 'utf8'), at);
if (spliced.error) fail('place', spliced.error);
writeFileSync(edited, spliced.source);
const recorded = join('.flow-sdk', 'bindings.json');
const checked = await run(
  [
    'maestro',
    'bpmn',
    'check',
    edited,
    '--source',
    '--baseline',
    bpmn,
    ...(existsSync(join(cwd, recorded)) ? ['--bindings', recorded] : []),
    '--output',
    'json',
  ],
  cwd,
);
const open = [
    ...ir.unbound.map((n) => n.id),
    ...all(ir)
      .filter((s) => s.el && blank(s.el, s.target) && !done(s))
      .map((s) => s._id),
    ...all(ir)
      .filter((s) => s.missing)
      .map((s) => s._id),
  ],
  left = (d) => open.some((x) => d.NodeId === x || (!d.NodeId && d.Message?.includes(`"${x}"`)));
// the flow the new steps are put on counts as edited, but only its end moved: no condition now was no condition then
const bad = (checked.data?.Diagnostics ?? []).filter(
  (d) =>
    d.Level === 'error' &&
    d.Origin !== 'pre-existing' &&
    !(d.Code === 'MISSING_CONDITION_EXPRESSION' && d.NodeId === at.id) &&
    !left(d),
);
if (!checked.ok && (bad.length || !checked.data?.Diagnostics))
  fail('Check', 'Check failed. Nothing was changed.', { detail: bad.length ? bad : checked.detail });

const last = join(temp, 'last.bpmn'),
  next = join(temp, 'next.bpmn');
copyFileSync(bpmn, last);
note(bpmn);
const act = (args) => run(['maestro', 'bpmn', ...args, '--output', 'json'], cwd);
const findings = (r) =>
  (r.instructions ?? r.data?.Errors ?? '')
    .toString()
    .split('\n')
    .map((l) => l.trim());
// Brings the project's other files in line with the process, and checks it all. What is wrong comes back one per line.
const settle = async () => {
  const f = await act(['refresh', dirname(bpmn)]),
    v = await act(['validate', bpmn]);
  return {
    errors: [
      ...(f.ok ? [] : [f.instructions ?? f.detail]),
      ...(v.ok && v.data.Status === 'Valid'
        ? []
        : findings(v)
            .filter((l) => /^- \[error\]/.test(l))
            .concat(v.instructions || v.data.Errors ? [] : [v.detail])),
    ],
    warnings: v.ok ? String(v.data.Warnings ?? '').split('\n') : findings(v),
  };
};
const back = async (label, detail) => {
  copyFileSync(last, bpmn);
  await act(['refresh', dirname(bpmn)]);
  fail(label, `${label} failed. The process is as it was.`, { detail });
};
const merged = await act([
  'merge',
  edited,
  '--original',
  bpmn,
  ...(existsSync(join(cwd, recorded)) ? ['--bindings', recorded] : []),
]);
if (!merged.ok) await back('Merge', merged.detail);
// adding steps takes no shape away; a merge that did has lost the user's layout, which a new one would only cover up
const shapes = (f) => (readFileSync(f, 'utf8').match(/<bpmndi:BPMNShape\b/g) ?? []).length;
if (shapes(bpmn) < shapes(last)) await back('Merge', 'The merge removed shapes from the diagram.');
// Merge puts what was added below the rest, since the user may have moved things. When nobody did, and the diagram is still the
// one `format` draws, the whole process is drawn again with the new steps in their place.
const DIAGRAM = /<bpmndi:BPMNDiagram\b[^]*<\/bpmndi:BPMNDiagram>/,
  diagram = (xml) => (DIAGRAM.exec(xml)?.[0] ?? '').replace(/\s+/g, ' '),
  bare = join(temp, 'bare.bpmn');
const redrawn = async (xml) => {
  writeFileSync(bare, xml.replace(DIAGRAM, ''));
  return (await act(['format', bare])).ok ? readFileSync(bare, 'utf8') : '';
};
const old = readFileSync(last, 'utf8');
if (diagram(old) && diagram(await redrawn(old)) === diagram(old)) {
  const now = readFileSync(bpmn, 'utf8'),
    whole = await redrawn(now),
    drawn = (xml) =>
      [...diagram(xml).matchAll(/\sbpmnElement="([^"]+)"/g)]
        .map((m) => m[1])
        .sort()
        .join();
  if (whole && drawn(whole) === drawn(now)) writeFileSync(bpmn, whole);
}
// merge draws what was added and keeps the rest; only a file that had no diagram, or a gap in it, needs a layout. Without a
// diagram nothing else is checked, so the process as it was is laid out too before the two are compared.
const drawn = async (stop) => {
  const s = await settle();
  if (!s.errors.some((e) => /No diagrams found|MISSING_DI_(SHAPE|EDGE)/.test(e))) return s;
  const r = await act(['format', bpmn]);
  if (!r.ok && stop) await back('Format', r.detail);
  return r.ok ? settle() : s;
};
const state = await drawn(true);
// a process may have had something wrong before: that is not this change's to fix, and does not stop it
let before = [];
if (state.errors.length) {
  copyFileSync(bpmn, next);
  copyFileSync(last, bpmn);
  before = (await drawn(false)).errors;
  const fresh = state.errors.filter((e) => !before.includes(e));
  if (fresh.length) await back('Validate', fresh);
  copyFileSync(next, bpmn);
  await act(['refresh', dirname(bpmn)]);
}
const added = all(ir)
    .filter((s) => s._id)
    .map((s) => s._id),
  mine = state.warnings
    .filter((l) => /^\s*- /.test(l) && added.some((x) => l.includes(`#${x} `) || l.includes(`[${x}]`)))
    .map((l) => l.trim().slice(2));
// The reply: what was added, and under it what is still open or to assign.
const names = all(ir)
    .filter((s) => s._id && s.t === 'task')
    .map((s) => `"${s.label}"`),
  what = `added ${names.length > 3 ? `${names.length} steps` : names.join(', ').replace(/, ([^,]*)$/, ' and $1')} after "${was.called(at.from)}"`;
const ask =
  [
    ...ir.timeless.map((x) => user.say('no time yet', x)),
    user.ask([
      ...ir.unbound.map((n) => ({ step: n.step, lacks: [kindOf(n.type).noun] })),
      ...ir.blanks.map((b) => ({ step: b.step, lacks: [b.lacks] })),
      ...ir.conditions.map((c) => ({ step: short(c.text), lacks: ['how to tell'] })),
    ]),
    ...toAssign(ir).map((a) => user.say('a task to assign', a)),
  ]
    .filter(Boolean)
    .join('\n\n') || null;
console.log(
  JSON.stringify(
    {
      ok: true,
      bpmn,
      added,
      between: [at.from, at.to],
      say: user.say('changed', { file: bpmn, what }),
      ...(ask ? { ask } : {}),
      ...(ir.unbound.length ? { needs: ir.unbound.map((n) => `${n.step} (${n.id})`) } : {}),
      ...(ir.openValues.length ? { openValues: [...new Set(ir.openValues)] } : {}),
      ...(ir.notes ? { notes: [...new Set(ir.notes)] } : {}),
      ...(ir.onlyEnds.length ? { onlyEnds: ir.onlyEnds } : {}),
      ...(ir.times.length ? { checkTimes: ir.times } : {}),
      ...(mine.length ? { warnings: mine } : {}),
      ...(before.length ? { wrongBefore: before } : {}),
      next: `Your whole reply is the text in ${ask ? '`say`, an empty line, then the text in `ask`' : '`say`'}, copied exactly${ir.notes ? ', and then, in one line, what `notes` has you tell the user, if anything' : ''}. Nothing was uploaded: do that only when the user asks, as references/operate.md, "Studio Web upload", says.`,
    },
    null,
    1,
  ),
);
