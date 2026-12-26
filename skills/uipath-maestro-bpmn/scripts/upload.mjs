#!/usr/bin/env node
// Uploads a solution that exists to Studio Web, unless that would erase a change made there: the upload replaces the whole copy.
// Usage: node upload.mjs --solution <dir> [--check | --replace] [--profile <name>]
// `--check` only compares, for before a change or a debug run. `--replace` uploads over a copy that differs.
// Prints one JSON answer, for the agent and not the user. Exits 1 with { ok: false, stage, ... } when it stops; then nothing was uploaded.
import { createHash } from 'node:crypto';
import { copyFileSync, lstatSync, mkdtempSync, readdirSync, readFileSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { basename, join, resolve } from 'node:path';
import { copyOf, note, noted } from './cloud.mjs';
import { messages } from './messages.mjs';
import { fail, fingerprint, options, runner } from './uip.mjs';

const user = messages(new URL('../SKILL.md', import.meta.url));
if (user.errors.length) fail('messages', 'The message blocks of SKILL.md cannot be read. Nothing was uploaded.', { lines: user.errors, next: 'Tell the user which lines to correct.' });
const opt = options(process.argv.slice(2), { value: { '--solution': 'solution', '--profile': 'profile' }, flag: { '--check': 'check', '--replace': 'replace' } }, { name: 'Upload' });
if (!opt.solution) fail('arguments', 'Pass --solution <the folder with the .uipx>.');
if (opt.check && opt.replace) fail('arguments', 'Pass one of --check and --replace.');
const solution = resolve(opt.solution), run = runner(opt.profile), temp = mkdtempSync(join(tmpdir(), 'bpmn-upload-'));
process.on('exit', () => rmSync(temp, { recursive: true, force: true }));
const stopped = (reason) => fail('upload', String(reason), { say: user.say('upload failed', { reason: String(reason).replace(/\.$/, ''), folder: solution }), next: 'Nothing was uploaded. Correct what the error names and run this command once more. When that is not yours to correct, your whole reply is the text in `say`, copied exactly.' });

const list = (d) => { try { return readdirSync(d, { withFileTypes: true }); } catch { return []; } };
// every process of a solution, by its name; the script's own copies and what is installed are none
const processes = (d) => list(d).flatMap((e) => (e.isDirectory() ? (/^(node_modules|\..*)$/.test(e.name) ? [] : processes(join(d, e.name))) : e.name.endsWith('.bpmn') && !e.name.endsWith('.studio-web.bpmn') ? [join(d, e.name)] : []));
if (!list(solution).some((e) => e.name.endsWith('.uipx'))) fail('arguments', `${solution} holds no .uipx. Nothing was uploaded.`);

const here = new Map(processes(solution).map((f) => [basename(f, '.bpmn'), f])), there = await copyOf(run, solution, join(temp, 'cloud'));
if (there.unchecked) stopped(`could not check the copy in Studio Web first: ${there.unchecked}`);
// The version a change made here started from: one noted earlier, or the one a decompiled source says it was made from.
const started = (name, file) => {
  const of = [process.cwd(), solution, resolve(file, '..'), resolve(solution, '..')].map((d) => { try { return /^\/\/ @decompiled-from \S+ sha256:([0-9a-f]{64})/.exec(readFileSync(join(d, `${name}.bpmn.ts`), 'utf8'))?.[1]; } catch { return null; } });
  return (copy) => noted(file).includes(fingerprint(copy)) || of.includes(createHash('sha256').update(readFileSync(copy)).digest('hex'));
};

// What a person would call the steps and ways of a process, each with its own text, to say how two copies differ.
const parts = (file) => {
  const xml = readFileSync(file, 'utf8').replace(/<bpmndi:BPMNDiagram\b[^]*$/, ''), out = new Map(), unescape = (x) => x.replace(/&(lt|gt|quot|apos|#10|amp);/g, (_, k) => ({ lt: '<', gt: '>', quot: '"', apos: "'", '#10': ' ', amp: '&' })[k]);
  for (const m of xml.matchAll(/<bpmn:(\w*(?:Task|Event|Gateway|subProcess|callActivity|sequenceFlow))\b([^>]*)>/gi)) {
    const at = (k) => new RegExp(`\\b${k}="([^"]*)"`).exec(m[2])?.[1], id = at('id'), end = m[0].endsWith('/>') || /subProcess$/i.test(m[1]) ? m[0].length : xml.indexOf(`</bpmn:${m[1]}>`, m.index) - m.index;
    out.set(id, { flow: m[1] === 'sequenceFlow', from: at('sourceRef'), to: at('targetRef'), name: unescape(at('name') ?? ''), text: xml.slice(m.index, m.index + end).replace(/<bpmn:(incoming|outgoing)>[^<]*<\/bpmn:\1>/g, '').replace(/\s+/g, ' ') });
  }
  return out;
};
const some = (names) => { const n = [...new Set(names)]; return n.length > 4 ? `${n.slice(0, 3).join(', ')} and ${n.length - 3} more` : n.join(', '); };
function differs(mine, theirs) {
  const a = parts(mine), b = parts(theirs), called = (m, id) => { const p = m.get(id); return p?.flow ? `the way from ${called(m, p.from)} to ${called(m, p.to)}` : `"${p?.name || id}"`; };
  const steps = (m, other) => [...m].filter(([id, p]) => !p.flow && !other.has(id)).map(([id]) => called(m, id)), added = steps(b, a), gone = steps(a, b);
  // a way that only leads around an added step says nothing the step doesn't
  const other = [...b].filter(([id, p]) => a.has(id) && a.get(id).text !== p.text && !(p.flow && (added.length || gone.length))).map(([id]) => called(b, id));
  return [added.length ? `only there: ${some(added)}` : '', gone.length ? `only here: ${some(gone)}` : '', other.length ? `not the same: ${some(other)}` : ''].filter(Boolean).join('; ') || 'its variables, connections or layout are not the same';
}
const changes = [];
for (const copy of there.dir ? processes(there.dir) : []) {
  const name = basename(copy, '.bpmn'), file = here.get(name);
  if (!file) changes.push({ process: name, what: 'it is only there', copy });
  else if (fingerprint(copy) !== fingerprint(file) && !started(name, file)(copy)) changes.push({ process: name, what: differs(file, copy), copy });
}
if (changes.length && !opt.replace) {
  const edited = changes.map(({ process: name, copy }) => { const to = resolve(`${name}.studio-web.bpmn`); try { if (lstatSync(to).isSymbolicLink()) fail('arguments', `${to} is a link to another file. Nothing was uploaded.`); } catch {} copyFileSync(copy, to); return to; });
  fail('cloud', 'The copy in Studio Web is not the one here, and an upload would erase what is only there. Nothing was uploaded.', {
    differences: changes.map((c) => `${c.process}: ${c.what}`), edited, say: user.say('changed in Studio Web', { name: changes.map((c) => c.process).join(', '), what: changes.map((c) => (changes.length > 1 ? `${c.process}: ${c.what}` : c.what)).join('. ') }),
    next: 'When you uploaded this process earlier in this conversation, the user changed what you showed them: build on the copies in `edited` without asking, as references/operate.md, "When the copies differ", says, and tell the user so. When every difference is a change you made here in this conversation, or the user said to replace that copy, run this command again with --replace. Else your whole reply is the text in `say`, copied exactly.' });
}
if (opt.check) {
  for (const f of here.values()) note(f);
  console.log(JSON.stringify({ ok: true, same: there.dir !== undefined, ...(there.dir ? {} : { why: 'there is no copy in Studio Web yet' }), next: 'Nothing was uploaded, and nothing there would be lost. Go on.' }, null, 1));
  process.exit(0);
}
const r = await run(['solution', 'upload', solution, '--output', 'json']);
if (!r.ok) stopped(r.message ?? r.detail.slice(-400));
for (const f of here.values()) note(f, true);
const url = r.data.DesignerUrl ?? '<not returned by CLI>';
console.log(JSON.stringify({ ok: true, url, ...(there.dir && r.data.Action === 'Imported' ? { warning: 'This made a second solution in Studio Web beside the first. Tell the user, and ask which one to keep before you upload again.' } : {}), say: user.say('uploaded', { link: url }), next: 'Your reply is the text in `say`, copied exactly, with what is still open under it.' }, null, 1));
