#!/usr/bin/env node
// Changes a process that exists through its pseudocode. Without --outline it prints the process that way, each line with its
// element's id after "# @"; with it, it takes the lines that change and builds only those. Everything else stays as it is.
// Usage: node change.mjs --bpmn <Project>/<Name>.bpmn [--outline <file|->] [--profile <name>]
// Prints one JSON answer for the agent. Exits 1 with { ok: false, stage, ... } when it stops, and the process is then as it was.
// Uploads nothing.
import { copyFileSync, existsSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { basename, dirname, join, resolve } from 'node:path';
import { binder, solutionOf } from './bind.mjs';
import { note } from './cloud.mjs';
import { change, fill, mine } from './edits.mjs';
import { all } from './elements.mjs';
import { read } from './existing.mjs';
import { elementList } from './list.mjs';
import { kindOf } from './lookup.mjs';
import { messages } from './messages.mjs';
import { short } from './outline.mjs';
import { done, toAssign } from './plan.mjs';
import { blank } from './recipes.mjs';
import { scan } from './source.mjs';
import { fail, options, runner } from './uip.mjs';

const user = messages(new URL('../SKILL.md', import.meta.url));
if (user.errors.length) fail('messages', 'The message blocks of SKILL.md cannot be read. Nothing was changed.', { lines: user.errors, next: 'Tell the user which lines to correct.' });
const opt = options(process.argv.slice(2), { value: { '--bpmn': 'bpmn', '--outline': 'outline', '--profile': 'profile' } }, { name: 'Changed' });
if (!opt.bpmn) fail('arguments', 'Pass --bpmn <file>.');
const bpmn = resolve(opt.bpmn), name = basename(bpmn, '.bpmn'), cwd = process.cwd(), run = runner(opt.profile);
if (!existsSync(bpmn)) fail('arguments', `${bpmn} does not exist.`);
const temp = mkdtempSync(join(tmpdir(), 'bpmn-change-'));
process.on('exit', () => rmSync(temp, { recursive: true, force: true }));
const FIX = 'Fix each line below, then run the same command once more. Nothing was changed.';
const cli = async (label, args) => { const r = await run(['maestro', 'bpmn', ...args], cwd); if (!r.ok) fail(label, `${label} failed. Nothing was changed.`, { detail: r.data?.Diagnostics?.filter((d) => d.Level === 'error' && d.Origin !== 'pre-existing') ?? r.detail }); return r; };

let sent = null; if (opt.outline) try { sent = readFileSync(opt.outline === '-' ? 0 : opt.outline, 'utf8'); } catch (e) { fail('arguments', `Cannot read the outline: ${e.message}`); }
const edited = join(temp, `${name}.bpmn.ts`), xml = readFileSync(bpmn, 'utf8');
const [list] = await Promise.all([sent === null ? null : elementList(run), cli('Decompile', ['decompile', bpmn, '-o', edited, '--output', 'json'])]);
const source = readFileSync(edited, 'utf8'), was = read(mine(source, xml));
if (sent === null) {
  const held = [...new Map([...scan(source).held].map(([k, h]) => [h.id, `${k} (${h.type})`])).values()];
  const lost = was.breaks.includes('steps nothing leads to');
  console.log(`${was.text}\n${held.length ? `values it holds: ${held.join(', ')}\n` : ''}${lost ? 'It also has steps nothing leads to. They are not shown, and stay.\n' : ''}next: run the same command with --outline - and the lines that change, as SKILL.md, "Change an existing process", says.`);
  process.exit(0);
}
const whole = fill(was.text, sent);
if (whole.errors) fail('outline', FIX, { lines: whole.errors });
const binds = binder(run, cwd, { solution: solutionOf(dirname(bpmn)), self: name });
let k = 0;
// The new steps are compiled on their own, and what they come to is put among the others.
const build = async (code) => {
  const part = join(temp, `Added${k}.bpmn.ts`), built = join(temp, `Added${k}.bpmn`), flat = join(temp, `Flat${k++}.bpmn.ts`); writeFileSync(part, code);
  await cli('Compile', ['compile', part, '-o', built]); await cli('Decompile', ['decompile', built, '-o', flat, '--output', 'json']);
  return { source: readFileSync(flat, 'utf8') };
};
const bind = async (ir) => (all(ir).some((s) => s.bind) ? binds.bind(ir) : []);
const prepare = async (ir) => [...await binds.prepare(ir), ...all(ir).filter((s) => s.refused).map((s) => `line ${s.n} "${s.src}": this version of uip refuses to read connections. Take the "->" part off, keep the values under it, and tell the user to pick ${s.refused} for it in Studio Web`)];
const r = await change({ source, bpmn: xml, text: whole.text, list, build, bind, prepare });
// the lines are named by what they say, since only some of them were sent
if (r.errors) fail('outline', FIX, { lines: r.errors.map((l) => l.replace(/^line \d+ (?=")/, '')), ...(r.available ? { available: r.available } : {}) });
if (r.source === source || !r.differs) fail('outline', 'These lines are what the process says already, so nothing was changed.');
writeFileSync(edited, r.source);
const ir = r.ir ?? { unbound: [], blanks: [], conditions: [], timeless: [], openValues: [], onlyEnds: [], times: [], paths: [], anywhere: [] }, steps = r.ir ? all(ir) : [];
const recorded = join('.flow-sdk', 'bindings.json');
const checked = await run(['maestro', 'bpmn', 'check', edited, '--source', '--baseline', bpmn, ...(existsSync(join(cwd, recorded)) ? ['--bindings', recorded] : []), '--output', 'json'], cwd);
const open = [...ir.unbound.map((n) => n.id), ...steps.filter((s) => s.el && blank(s.el, s.target) && !done(s)).map((s) => s._id), ...steps.filter((s) => s.missing).map((s) => s._id)], left = (d) => open.some((x) => d.NodeId === x || (!d.NodeId && d.Message?.includes(`"${x}"`)));
// a way whose end moved counts as edited: no condition now was no condition then
const bad = (checked.data?.Diagnostics ?? []).filter((d) => d.Level === 'error' && d.Origin !== 'pre-existing' && !(d.Code === 'MISSING_CONDITION_EXPRESSION' && r.led.includes(d.NodeId)) && !left(d));
if (!checked.ok && (bad.length || !checked.data?.Diagnostics)) fail('Check', 'Check failed. Nothing was changed.', { detail: bad.length ? bad.map((d) => { const l = d.NodeId && whole.text.split('\n').find((x) => x.includes(`# @${d.NodeId}`)); return l ? { ...d, Line: l.trim() } : d; }) : checked.detail });

const last = join(temp, 'last.bpmn'), next = join(temp, 'next.bpmn'); copyFileSync(bpmn, last); note(bpmn);
const act = (args) => run(['maestro', 'bpmn', ...args, '--output', 'json'], cwd);
const findings = (r) => (r.instructions ?? r.data?.Errors ?? '').toString().split('\n').map((l) => l.trim());
// Brings the project's other files in line with the process, and checks it all. What is wrong comes back one per line.
const settle = async () => {
  const f = await act(['refresh', dirname(bpmn)]), v = await act(['validate', bpmn]);
  return { errors: [...(f.ok ? [] : [f.instructions ?? f.detail]), ...(v.ok && v.data.Status === 'Valid' ? [] : findings(v).filter((l) => /^- \[error\]/.test(l)).concat(v.instructions || v.data.Errors ? [] : [v.detail]))], warnings: v.ok ? String(v.data.Warnings ?? '').split('\n') : findings(v) };
};
const back = async (label, detail) => { copyFileSync(last, bpmn); await act(['refresh', dirname(bpmn)]); fail(label, `${label} failed. The process is as it was.`, { detail }); };
const merged = await act(['merge', edited, '--original', bpmn, ...(existsSync(join(cwd, recorded)) ? ['--bindings', recorded] : [])]);
if (!merged.ok) await back('Merge', merged.detail);
// a step that stays keeps its shape; a merge that took one has lost the user's layout, which a new one would only cover up
const shapes = (f) => new Set([...readFileSync(f, 'utf8').matchAll(/<(?:\w+:)?BPMNShape\b[^>]*\sbpmnElement="([^"]+)"/g)].map((m) => m[1])), kept = shapes(bpmn);
if ([...shapes(last)].some((x) => !kept.has(x) && !r.gone.includes(x))) await back('Merge', 'The merge removed shapes from the diagram.');
const POOL = /(<(\w+:)?collaboration\b[^>]*?\sid="([^"]+)"[^>]*>)(\s*<(?:\w+:)?extensionElements>)?/, VARS = /\n[ \t]*<uipath:variables\b[^]*?<\/uipath:variables>/;
// a process drawn in a pool has its variables with the pool, where Studio Web looks for them; merge puts the first ones elsewhere
const pooled = (now, then) => {
  const v = VARS.exec(now)?.[0], c = POOL.exec(now); if (!v || !c || VARS.test(then) || now.indexOf(v) < c.index + c[0].length) return now;
  const p = c[2] ?? '', id = mine(source, now).id, rows = v.replaceAll(`elementId="${id}"`, `elementId="${c[3]}"`), rest = now.replace(v, '').replace(/\n[ \t]*<(\w+:)?extensionElements>\s*<\/\1extensionElements>/, '');
  return rest.replace(POOL, (m, tag, _, __, ext) => (ext ? `${m}${rows}` : `${tag}\n    <${p}extensionElements>${rows}\n    </${p}extensionElements>`));
};
{ const now = readFileSync(bpmn, 'utf8'), to = pooled(now, xml); if (to !== now) writeFileSync(bpmn, to); }
// Merge puts what was added below the rest, since the user may have moved things. When nobody did, and the diagram is still the
// one `format` draws, the whole process is drawn again with the new steps in their place.
const DIAGRAM = /<bpmndi:BPMNDiagram\b[^]*<\/bpmndi:BPMNDiagram>/, diagram = (xml) => (DIAGRAM.exec(xml)?.[0] ?? '').replace(/\s+/g, ' '), bare = join(temp, 'bare.bpmn');
const redrawn = async (xml) => { writeFileSync(bare, xml.replace(DIAGRAM, '')); return (await act(['format', bare])).ok ? readFileSync(bare, 'utf8') : ''; };
if (diagram(xml) && diagram(await redrawn(xml)) === diagram(xml)) {
  const now = readFileSync(bpmn, 'utf8'), whole = await redrawn(now), drawn = (xml) => [...diagram(xml).matchAll(/\sbpmnElement="([^"]+)"/g)].map((m) => m[1]).sort().join();
  if (whole && drawn(whole) === drawn(now)) writeFileSync(bpmn, whole);
}
// merge draws what was added and keeps the rest; only a file that had no diagram, or a gap in it, needs a layout. Without a
// diagram nothing else is checked, so the process as it was is laid out too before the two are compared.
const drawn = async (stop) => {
  const s = await settle();
  if (!s.errors.some((e) => /No diagrams found|MISSING_DI_(SHAPE|EDGE)/.test(e))) return s;
  const r = await act(['format', bpmn]); if (!r.ok && stop) await back('Format', r.detail);
  return r.ok ? settle() : s;
};
const state = await drawn(true);
// a process may have had something wrong before: that is not this change's to fix, and does not stop it
let before = [];
if (state.errors.length) {
  copyFileSync(bpmn, next); copyFileSync(last, bpmn);
  before = (await drawn(false)).errors;
  const fresh = state.errors.filter((e) => !before.includes(e));
  if (fresh.length) await back('Validate', fresh);
  copyFileSync(next, bpmn); await act(['refresh', dirname(bpmn)]);
}
const heed = state.warnings.filter((l) => /^\s*- /.test(l) && r.added.some((x) => l.includes(`#${x} `) || l.includes(`[${x}]`))).map((l) => l.trim().slice(2));
// The reply: what is different now, and under it what is still open or to assign.
const listed = (names) => (names.length > 3 ? `${names.length} steps` : names.join(', ').replace(/, ([^,]*)$/, ' and $1'));
const what = [['added', r.says.added], ['took out', r.says.removed], ['changed', r.says.changed], ['moved', r.says.moved], ['renamed', r.says.renamed]].filter(([, x]) => x.length).map(([verb, x]) => `${verb} ${listed(x)}`).join(', ') || 'changed where its paths lead';
const ask = [...ir.timeless.map((x) => user.say('no time yet', x)), user.ask([...ir.unbound.map((n) => ({ step: n.step, lacks: [kindOf(n.type).noun] })), ...ir.blanks.map((b) => ({ step: b.step, lacks: [b.lacks] })), ...ir.conditions.map((c) => ({ step: short(c.text), lacks: ['how to tell'] }))]), ...(r.ir ? toAssign(ir) : []).map((a) => user.say('a task to assign', a))].filter(Boolean).join('\n\n') || null;
console.log(JSON.stringify({ ok: true, bpmn, added: r.added, removed: r.says.removed, say: user.say('changed', { file: bpmn, what }), ...(ask ? { ask } : {}), ...(ir.unbound.length ? { needs: ir.unbound.map((n) => `${n.step} (${n.id})`) } : {}), ...(ir.openValues.length ? { openValues: [...new Set(ir.openValues)] } : {}), ...(ir.onlyEnds.length ? { onlyEnds: ir.onlyEnds } : {}), ...(ir.times.length ? { checkTimes: ir.times } : {}), ...(heed.length ? { warnings: heed } : {}), ...(before.length ? { wrongBefore: before } : {}), next: `${r.says.removed.length ? 'If `removed` names a step the user wants to keep, put it back first. ' : ''}Your whole reply is the text in ${ask ? '`say`, an empty line, then the text in `ask`' : '`say`'}, copied exactly. Nothing was uploaded: do that only when the user asks, as references/operate.md, "Studio Web upload", says.` }, null, 1));
