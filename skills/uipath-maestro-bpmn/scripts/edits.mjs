// Turns a change of the pseudocode into a change of the process: what a line still names stays as it is written, and only the
// steps that came, went or moved, and the ways to and from them, are touched.
import { checkOutline } from './elements.mjs';
import { emit } from './emit.mjs';
import { processes, read } from './existing.mjs';
import { REF, idOf, isJump, isNone, lower, outline } from './lower.mjs';
import { parse, short, tree } from './outline.mjs';
import { misread, placeholders, plan } from './plan.mjs';
import { assemble, dissect, scan } from './source.mjs';

const TIMED = / \(\d+ (?:minute|hour|day|week)s?\)$/, TIME = /\b\d+ (?:minute|hour|day|week)s?\b/, q = JSON.stringify, isGate = (n) => /Gateway$/.test(n?.kind ?? ''), LOOPS = 'keptItems';

// The whole pseudocode, from the parts of it that were sent: each begins and ends with a line that is there already, and takes
// the place of what is between the two. "..." parts them, and "-" in front of a line takes it out.
export function fill(before, sent) {
  const id = (l) => REF.exec(l)?.[1], ind = (l) => /^\s*/.exec(l)[0].replace(/\t/g, '  ').length, jump = (l) => /^\s*continue at\b/i.test(l), errors = [];
  let lines = before.trimEnd().split('\n'); const find = (x) => lines.findIndex((l) => !jump(l) && id(l) === x), known = (l) => !!id(l) && !jump(l) && find(id(l)) >= 0;
  const under = (i) => { let j = i + 1; while (j < lines.length && ind(lines[j]) > ind(lines[i])) j++; return j; };
  const text = sent.replace(/\r/g, '').split('\n').filter((l) => l.trim() && !/^\s*```/.test(l)), all = new Set(text.filter((l) => !/^\s*-\s/.test(l)).map(id).filter(Boolean));
  const parts = [[]]; for (const l of text) if (/^\s*(?:#\s*)?(?:\.{3}|…)/.test(l)) parts.push([]); else parts.at(-1).push(l.replace(/^(\s*)\+ /, '$1'));
  for (const raw of parts) {
    const out = raw.filter((l) => /^\s*-\s/.test(l)), part = raw.filter((l) => !out.includes(l)), anchors = part.filter(known);
    if (!raw.length) continue;
    // `keep` is what stands under a line that goes and is named elsewhere in what was sent
    const cut = (i) => { const to = under(i); lines.splice(i, to - i, ...lines.slice(i + 1, to).filter((l) => all.has(id(l)))); };
    for (const l of out) { const i = id(l) ? find(id(l)) : lines.findIndex((x) => x.replace(REF, '').trim() === l.replace(/^\s*-\s+/, '').replace(REF, '').trim()); if (i < 0) errors.push(`"${l.trim()}": no such line in this process`); else if (part.length === 0 || !all.has(id(lines[i]))) cut(i); }
    if (!part.length) continue;
    if (!anchors.length) { errors.push(`"${part[0].trim()}": begin and end each part with a line of the process that stays, with its "# @…"`); continue; }
    // the outermost line says how far in the part stands, however it was sent
    const outer = Math.min(...anchors.map(ind)), shift = Math.min(...anchors.filter((l) => ind(l) === outer).map((l) => ind(lines[find(id(l))]))) - outer, put = part.map((l) => ' '.repeat(Math.max(0, ind(l) + shift)) + l.trim());
    // what is above the first line was not sent, so that line is where it was
    if (known(put[0]) && part.length > 1 && !(ind(part[1]) > ind(part[0]) && !known(part[1]))) put[0] = lines[find(id(put[0]))].replace(/\S.*$/, '') + put[0].trim();
    let [from, to] = [find(id(anchors[0])), find(id(anchors.at(-1)))]; if (from > to) [from, to] = [to, from];
    // a line that has no element of its own, such as "end: nothing follows", can end the part too
    const close = known(put.at(-1)) ? -1 : lines.findIndex((l, i) => i > to && l.trim() === put.at(-1).trim() && ind(l) === ind(put.at(-1))), closed = close > to && close - to < 40 && !lines.slice(to + 1, close).some((l) => ind(l) < ind(lines[close])); if (closed) to = close;
    // a step from elsewhere in the process moves here, with what stands under it
    for (let k = put.length; k--;) { const i = known(put[k]) ? find(id(put[k])) : -1; if (i < 0) continue; const rest = lines.slice(i + 1, under(i)), open = !(k + 1 < put.length && ind(put[k + 1]) > ind(put[k])), away = i < from || i > to; if (rest.length && open && k < put.length - 1 && away && !rest.some((l) => !jump(l) && id(l) && all.has(id(l)))) put.splice(k + 1, 0, ...rest.map((l) => ' '.repeat(Math.max(0, ind(l) - ind(lines[i]) + ind(put[k]))) + l.trim())); }
    const last = closed ? put.length - 1 : put.findLastIndex(known), tail = put.slice(last + 1), here = new Set(put.map((l) => (jump(l) ? null : id(l))).filter(Boolean));
    const by = ind(put[last]) - ind(lines[to]), kids = (!closed && id(lines[to]) === id(put[last]) ? lines.slice(to + 1, under(to)) : []).filter((l) => !here.has(id(l)) || jump(l)).map((l) => ' '.repeat(Math.max(0, ind(l) + by)) + l.trim()), deeper = tail.length && ind(tail[0]) > ind(put[last]);
    const left = new Set(); for (const x of here) { const i = find(x); if (i >= 0 && (i < from || i >= under(to))) for (let j = i; j < under(i); j++) left.add(j); }
    const stays = (l, i) => !left.has(i), head = lines.slice(0, from).filter(stays), end = lines.filter((l, i) => i >= under(to) && !left.has(i));
    // a way whose steps, up to its end, were all put elsewhere still leads to them
    const way = (l) => /^\s*(?:if|else)\b.*:/i.test(l), bereft = new Map();
    for (const x of left) if (way(lines[x]) === false && /^\s*end\b/i.test(lines[x])) {
      let h = x; while (h >= 0 && (h === x || ind(lines[h]) >= ind(lines[x]))) h--;
      if (h >= 0 && way(lines[h]) && stays(lines[h], h) && (h < from || h >= under(to)) && lines.slice(h + 1, under(h)).every((_, i) => left.has(h + 1 + i))) bereft.set(lines[h], `${' '.repeat(ind(lines[h + 1]))}continue at ${lines[h + 1].replace(REF, '').replace(/\s*\[[^\]]*\]\s*$/, '').trim()}  # @${id(lines[h + 1])}`);
    }
    const still = (part) => part.flatMap((l) => (bereft.has(l) ? [l, bereft.get(l)] : [l]));
    lines = [...still(head), ...put.slice(0, last + 1), ...(deeper ? [...tail, ...kids] : [...kids, ...tail]), ...still(end)];
  }
  return errors.length ? { errors } : { text: `${lines.join('\n')}\n` };
}
export const mine = (source, bpmn) => { const id = /\bbpmn\("((?:[^"\\]|\\.)*)"/.exec(source)?.[1], ps = processes(bpmn); return ps.find((p) => p.id === id) ?? ps[0]; };
const everyone = (t) => { const out = []; const go = (list) => { for (const s of list) { out.push(s); for (const l of [s.steps, ...(s.branches ?? []), ...(s.arms ?? []).map((a) => a.steps), ...(s.handlers ?? []).map((h) => h.steps)]) if (l) go(l); } }; for (const p of t.ir.paths) go(p.steps); for (const h of t.ir.anywhere) go(h.steps); return out; };

// Everything new in the tree, each part ready to be built by itself: a step that stays is a plain task under its own id.
function fresh(steps) {
  const pairs = [], kept = (s) => ({ t: 'task', n: s.n, src: s.src, label: 'Kept step', text: 'Kept step', pin: 'bpmn:Task', at: 'step', ref: idOf(s), handlers: [] });
  const copy = (s, more) => { const c = { ...s, ...more }; pairs.push([s, c]); return c; };
  // a way that only goes on elsewhere has no step of its own, and nothing is built from a decision with only such ways
  const way = (a, steps) => (steps.length ? steps : [{ ...kept(a), ref: undefined }]);
  const conv = (s) => {
    if (isJump(s) || isNone(s)) return [];
    if (s.ref) { const inner = units([s]); return [kept(s), ...(inner.length ? [{ t: 'fork', n: s.n, src: s.src, branches: inner.map((u) => [u]) }] : [])]; }
    const list = (l) => { const x = l.flatMap(conv); return x; };
    const arm = (a) => (s.t === 'choose' ? way(a, list(a.steps)) : list(a.steps));
    return [copy(s, { ...(s.steps ? { steps: list(s.steps) } : {}), ...(s.branches ? { branches: s.branches.map(list) } : {}), ...(s.arms ? { arms: s.arms.map((a) => copy(a, { steps: arm(a) })) } : {}), ...(s.handlers ? { handlers: s.handlers.map((h) => copy(h, { steps: list(h.steps) })) } : {}) })];
  };
  function units(list) {
    const out = [];
    for (const s of list) {
      if (isJump(s) || isNone(s)) continue;
      if (!s.ref) { out.push(...conv(s)); continue; }
      const own = (s.handlers ?? []).filter((h) => !h.ref);
      if (own.length) out.push({ ...kept(s), handlers: own.map((h) => copy(h, { steps: h.steps.flatMap(conv) })) });
      for (const h of s.handlers ?? []) if (h.ref) out.push(...units(h.steps));
      const arms = (s.arms ?? []).filter((a) => s.t === 'choose' && (!a.flow || a.changed) && a.kw !== 'else');
      if (arms.length) out.push({ t: 'choose', n: s.n, src: s.src, arms: arms.map((a, i) => copy(a, { kw: i ? 'else if' : 'if', steps: way(a, a.flow ? [] : a.steps.flatMap(conv)) })) });
      for (const a of s.arms ?? []) { if (s.t === 'race' && !a.ref) { out.push({ t: 'race', n: s.n, src: s.src, arms: [copy(a, { steps: a.steps.flatMap(conv) }), { ...a, n: a.n, steps: [], event: '1 day', timer: 'P1D', pin: 'bpmn:IntermediateCatchEvent|bpmn:TimerEventDefinition' }] }); continue; } if (s.t !== 'choose' || (a.flow || a.kw === 'else')) out.push(...units(a.steps)); }
      for (const b of s.branches ?? []) out.push(...units(b));
      if (s.steps) { const inner = units(s.steps); if (inner.length) out.push(...(s.t === 'loop' ? [{ t: 'loop', n: s.n, src: s.src, item: s.item, list: LOOPS, sequential: s.sequential, label: 'Kept loop', ref: s.ref, handlers: [], steps: [{ t: 'fork', n: s.n, src: s.src, branches: inner.map((u) => [u]) }] }] : inner)); }
    }
    return out;
  }
  return { units: units(steps), pairs };
}

// A line that reads as one that is gone is that one, sent without its id.
function named(before, sent) {
  const id = (l) => REF.exec(l)?.[1], bare = (l) => l.replace(REF, '').trim(), there = new Set(sent.split('\n').map(id)), gone = before.split('\n').filter((l) => /\[[^\]]+\]/.test(l) && id(l) && !there.has(id(l)));
  return sent.split('\n').map((l) => { const k = id(l) || !l.trim() ? -1 : gone.findIndex((g) => bare(g) === l.trim()); return k < 0 ? l : `${l.trimEnd()}  # @${id(gone.splice(k, 1)[0])}`; }).join('\n');
}

// "Mark as rejected [BPMN.Variables]" with values under it is how the process shows a step that sets them; a new one is only its values.
function plainSets(text) {
  const out = []; let from = -1; // how far in such a step stands, while its values follow
  for (const l of text.split('\n')) {
    const ind = /^\s*/.exec(l)[0].length;
    if (from >= 0 && l.trim() && ind <= from) from = -1;
    if (/\[BPMN\.Variables\]\s*$/.test(l) && !/^\s*(?:when|on|end)\b/i.test(l)) { from = ind; out.push(l); continue; }
    if (from >= 0 && /^\s*\w+\s*=[^=]/.test(l)) { if (/\[BPMN\.Variables\]\s*$/.test(out.at(-1))) out.pop(); out.push(' '.repeat(from) + l.trim()); } else out.push(l);
  }
  return out.join('\n');
}

// `build(source)` compiles a process and gives it back decompiled. Returns { source, added, removed, moved, ir } or { errors }.
export async function change({ source, bpmn, text: sent, list, build, bind = async () => [], prepare = async () => [] }) {
  const p = mine(source, bpmn), before = read(p).text, a = outline(before), text = plainSets(named(before, sent)), was = scan(source), b = outline(text, was.held), errors = [...b.errors], doc = dissect(source);
  const at = (n) => `line ${n} "${b.lines[n - 1]?.replace(/\s*# @.*$/, '').trim()}"`;
  const known = new Map(); a.refs.forEach((r, i) => r && known.set(r, a.lines[i].replace(/\s*# @.*$/, '').trim()));
  const seen = new Set();
  b.refs.forEach((r, i) => { if (!r) return; if (!known.has(r)) errors.push(`${at(i + 1)}: no line of this process is "# @${r}". Leave the "# @…" off a line that is new`); else if (seen.has(r) && !/^\s*continue at\b/i.test(b.lines[i])) errors.push(`${at(i + 1)}: another line is "# @${r}" already. When a second way leads to that step, write "continue at <its name>" there; leave the "# @…" off a line that is new`); if (!/^\s*continue at\b/i.test(b.lines[i])) seen.add(r); });
  if (errors.length) return { errors };
  const old = everyone(a).filter((s) => !isJump(s)), now = everyone(b), byRef = new Map(old.filter((s) => s.ref && !s.virtual).map((s) => [s.ref, s])), arms = new Map(old.flatMap((s) => (s.arms ?? []).filter((x) => x.flow).map((x) => [x.flow, x])));
  const names = [], bare = (t, n) => t.lines[n - 1].replace(/\s*# @.*$/, '').trim(), hand = 'is changed in the process itself (references/by-hand-guide.md)';
  const lineOf = new Map(); a.refs.forEach((x, i) => { if (x && !/^\s*continue at\b/i.test(a.lines[i])) lineOf.set(x, i + 1); });
  const changed = (n) => { const w = lineOf.get(b.refs[n - 1]); return !!w && bare(a, w) !== bare(b, n); };
  // a handler, an end of a "repeat" or a kind of step that reads differently now is a new one in the same place
  const redone = [], anew = (s) => { redone.push([s.ref, s, bare(b, s.t === 'repeat' ? s.untilAt.n : s.n)]); delete s.ref; delete s.flow; };
  for (const p of b.ir.paths) for (const s of p.starts) if (s.ref && changed(s.n)) { const w = a.ir.paths.flatMap((x) => x.starts).find((x) => x.ref === s.ref); if (w?.pin === s.pin && !s.values?.length) names.push([s.ref, s.label]); else errors.push(`${at(s.n)}: how a process starts ${hand}`); }
  for (const s of now) {
    const o = s.ref && !s.virtual && !isJump(s) && byRef.get(s.ref);
    for (const h of s.handlers ?? []) if (h.ref && changed(h.n)) anew(h);
    for (const x of s.arms ?? []) if (s.t === 'race' ? x.ref && changed(x.n) : x.flow && arms.has(x.flow) && x.kw !== 'else' && arms.get(x.flow).kw !== 'else' && arms.get(x.flow).text !== x.text) { if (s.t === 'race') anew(x); else x.changed = true; }
    if (!o) continue;
    if (s.t !== o.t || (s.t === 'task' && s.pin !== o.pin)) { if (s.t === 'task') anew(s); else errors.push(`${at(s.n)}: "# @${s.ref}" was a different kind of line`); continue; }
    // a wait whose time reads differently is a new one; one that only got another name is not
    if (s.t === 'task' && changed(s.n) && /TimerEventDefinition/.test(s.pin)) { const time = TIME.exec(bare(a, o.n))?.[0]; if (time && !bare(b, s.n).includes(time)) { anew(s); continue; } }
    if (s.t === 'repeat') { if (o.until !== s.until) anew(s); continue; }
    // its steps were put under other lines, so it would decide nothing
    if (s.t === 'choose' && !s.arms.some((x) => x.steps.length) && o.arms.some((x) => x.steps.length)) errors.push(`${at(s.n)}: nothing is left under this decision, since its steps are under new lines now. Send it with its "# @…" in place of the new decision, and put only what is new under it`);
    if (s.t === 'choose' || s.t === 'race' || s.t === 'fork') continue;
    if (changed(s.n)) { if (s.t === 'loop') errors.push(`${at(s.n)}: what this goes over ${hand}`); else names.push([s.ref, s.label.replace(TIMED, '')]); }
    if (s.t === 'task' && ['values', 'sets', 'shows', 'asks', 'picks', 'script', 'retry'].some((k) => s[k]?.length ?? s[k])) errors.push(`${at(s.n)}: what a step that is there is set to do ${hand}. To build it anew instead, leave the "# @…" off its line`);
  }
  for (const h of b.ir.anywhere) if (!h.ref) errors.push(`${at(h.n)}: a handler for the whole process can't be added here`);
  if (errors.length) return { errors };

  // what is new is built apart, and its elements are taken from there
  const { units, pairs } = fresh([...b.ir.paths.flatMap((x) => x.steps), ...b.ir.anywhere.flatMap((h) => h.steps)]);
  let made = { nodes: new Map(), scopes: new Map(), vars: [], bindings: [] }, ir = null;
  if (units.length) {
    ir = tree(parse('when added [bpmn:StartEvent]:\n  hold [bpmn:Task]'), 'Added', 'Added end');
    ir.paths[0].steps = units.length > 1 ? [{ t: 'fork', n: 0, src: '', branches: units.map((u) => [u]) }] : units;
    Object.assign(ir, { brought: was.brought, called: was.called });
    const unknown = {}, wrong = [...checkOutline(ir, list, unknown), ...misread(ir, was.held), ...placeholders(ir)];
    if (wrong.length) return { errors: wrong, ...(Object.keys(unknown).length ? { available: unknown } : {}) };
    const ids = new Set(was.ids), nodesOf = (s) => { for (const n of s.nodes.values()) { ids.add(n.id); if (n.scope) nodesOf(n.scope); } }; nodesOf(doc.root);
    Object.assign(ir, { held: new Map([...was.held, [LOOPS, { id: LOOPS, type: 'array' }]]), ids, inner: true });
    const more = await bind(ir); if (!more.length) more.push(...plan(ir)); if (!more.length) more.push(...await prepare(ir)); if (more.length) return { errors: more };
    const src = emit(ir, {}, new Set());
    if (ir.unset?.length) return { errors: ir.unset.map((n) => { const k = b.lines.findIndex((l, i) => !b.refs[i] && new RegExp(`\\b${n}\\b`).test(l)); return `${k < 0 ? '' : `${at(k + 1)}: `}nothing sets "${n}". Use a value the process holds (${[...new Map([...was.held].map(([x, h]) => [h.id, x])).values(), ...new Set(old.filter((s) => s.t === 'loop').map((s) => s.item))].join(', ')}), or have a new step give it`; }) };
    const done = await build(src);
    if (done.error) return { errors: [done.error] };
    for (const [s, c] of pairs) for (const k of ['_id', '_gate', '_when', 'says', 'label', 'cond']) if (c[k] !== undefined) s[k] = c[k];
    const d = dissect(done.source), take = (s, id) => { made.scopes.set(id, s); for (const n of s.nodes.values()) { made.nodes.set(n.id, n); if (n.scope) take(n.scope, n.id); } };
    take(d.root, ''); made.vars = d.root.vars; made.bindings = d.root.bindings;
  }
  const byName = new Map(everyone(b).filter((s) => s.label && !isJump(s) && !isNone(s)).map((s) => [s.label.toLowerCase(), idOf(s)]));
  const L0 = lower(a), L1 = lower(b, (x) => byName.get(x.trim().toLowerCase()) ?? null);
  // a way that went on at a step that is gone goes on at what came after it
  const stay = new Set([...L1].flatMap(([k, sc]) => [`${k}_end`, ...sc.has.keys()]));
  for (const [k, sc] of L1) for (const e of sc.edges) for (let i = 0; e.to && !stay.has(e.to) && i < 99; i++) e.to = L0.get(k)?.edges.find((x) => x.from === e.to)?.to;
  for (const s of now) if (isJump(s) && !b.refs[s.n - 1] && !byName.has(s.label.replace(/^continue at\s+/i, '').trim().toLowerCase())) errors.push(`${at(s.n)}: no step has that name`);
  if (errors.length) return { errors };

  // ---------- the parts, scope by scope ----------
  const scopes = new Map(), home = new Map(), collect = (s, id) => { scopes.set(id, s); for (const n of s.nodes.values()) { home.set(n.id, s); if (n.scope) collect(n.scope, n.id); } }; collect(doc.root, '');
  const flowIds = new Map(), names_ = (s) => { for (const f of s.flows) flowIds.set(f.id, f); for (const n of s.nodes.values()) if (n.scope) names_(n.scope); }; names_(p);
  const inScope = (sc) => new Map([...sc.has].map(([id]) => [id, true]));
  const had = new Map([...L0].flatMap(([k, sc]) => [...inScope(sc).keys()].map((id) => [id, k]))), has = new Map([...L1].flatMap(([k, sc]) => [...inScope(sc).keys()].map((id) => [id, k])));
  // the source keeps an element that has nothing to say for itself out of its text only when it was refused, which is told
  const removed = [...had.keys()].filter((id) => id && !has.has(id)), added = [...has.keys()].filter((id) => !had.has(id));
  const nodeOf = new Map([...home].map(([id, s]) => [id, s.nodes.get(id)]));
  const label = (s) => short(s.says ?? s.text ?? s.label ?? '');
  // steps that went take the elements hung on them and their variables with them
  const drop = new Set(removed);
  for (const [id, n] of nodeOf) { const host = /\battachedTo: "([^"]+)"/.exec(n.text ?? '')?.[1]; if (host && drop.has(host)) drop.add(id); }
  const moving = new Map(); for (const [id, k] of has) if (had.has(id) && had.get(id) !== k) moving.set(id, nodeOf.get(id));
  for (const id of [...drop, ...moving.keys()]) { const s = home.get(id); if (!s) continue; s.nodes.delete(id); s.vars = s.vars.filter((v) => !drop.has(/\belementId: "([^"]+)"/.exec(v)?.[1] ?? '')); }
  const put = (k, n) => { const s = scopes.get(k); s.nodes.set(n.id, n); if (n.scope) scopes.set(n.id, n.scope); home.set(n.id, s); };
  // new stages first, from the outside in, since other steps go into them
  const T = made.nodes, order = [...L1.keys()].filter((k) => k && !L0.has(k));
  const where = (id) => [...L1].find(([, sc]) => sc.has.has(id))?.[0];
  for (const k of order) { const n = T.get(k); if (!n) return { errors: [`"${k}" was not built`] }; put(where(k), { ...n, scope: { nodes: new Map([...n.scope.nodes].filter(([id]) => id === `${k}_start` || id === `${k}_end`)), flows: [], vars: n.scope.vars, bindings: [], rest: n.scope.rest } }); }
  for (const [k, sc] of L1) {
    for (const [id, s] of sc.has) {
      if (had.has(id)) { if (moving.has(id)) put(k, moving.get(id)); continue; }
      if (order.includes(id)) continue;
      const n = T.get(id) ?? (s.t === 'join' ? { id, kind: `${s.of.inclusive ? 'inclusive' : 'parallel'}Gateway`, text: `.${s.of.inclusive ? 'inclusive' : 'parallel'}Gateway(${q(id)})` } : null);
      if (!n) return { errors: [`${s.n ? at(s.n) : id}: this could not be built`] };
      put(k, n);
    }
  }
  for (const [id, x] of names) { const n = nodeOf.get(id); const set = (t) => (/\bname: "(?:[^"\\]|\\.)*"/.test(t) ? t.replace(/\bname: "(?:[^"\\]|\\.)*"/, () => `name: ${q(x)}`) : t); if (n) n[n.scope ? (/\bname:/.test(n.tail) ? 'tail' : 'head') : 'text'] = set(n[n.scope ? (/\bname:/.test(n.tail) ? 'tail' : 'head') : 'text']); }
  const called = (line) => line.replace(/^on\s+(?:timeout\s+)?|,\s*meanwhile|\s*\[[^\]]*\]|:\s*$/gi, '').trim();
  for (const [, s, line] of redone) if (/^on\s/i.test(line) && T.has(s._id)) { const n = T.get(s._id); n.text = n.text.replace(/\bname: "(?:[^"\\]|\\.)*"/, () => `name: ${q(short(called(line).replace(TIMED, '')))}`); }
  // variables of what is new: with the stage or loop it is in, else with the process
  for (const [k, s] of made.scopes) { const rows = s.vars.filter((v) => !v.includes(`"${LOOPS}"`)); if (k === '') doc.root.vars.push(...rows); else if (scopes.has(k) && !order.includes(k)) scopes.get(k).vars.push(...rows); }
  doc.root.bindings.push(...made.bindings.filter((x) => !doc.root.bindings.includes(x)));

  // ---------- the ways between them ----------
  const led = [];
  for (const [k, sc] of L1) {
    const s = scopes.get(k), start = [...s.nodes.values()].find((n) => n.kind === 'startEvent')?.id, orig = (id) => s.flows.filter((f) => f.from === id), pure = (id) => s.nodes.get(id)?.kind === 'exclusiveGateway' && orig(id).length === 1 && !sc.has.has(id);
    const land = (id, i = 0) => (pure(id) && i < 50 ? land(orig(id)[0].to, i + 1) : id);
    const landing = new Map(s.flows.map((f) => [f, land(f.to)])), byId = (id) => { const x = flowIds.get(id); return x && s.flows.find((f) => f.from === x.from && f.to === x.to && (!/\bid: "/.test(f.opts ?? '') || f.opts.includes(`id: ${q(id)}`))); };
    const mergesTo = new Map(); for (const id of s.nodes.keys()) if (pure(id)) { const t = land(id); if (!mergesTo.has(t)) mergesTo.set(t, id); }
    const used = new Set(), todo = [], L0s = L0.get(k), old_ = L0s?.edges ?? [];
    const flowOf = (e, inOld) => (e.flow ? byId(e.flow) : null) ?? (orig(e.from).length === 1 ? orig(e.from)[0] : orig(e.from).find((f) => landing.get(f) === e.to && (!inOld || !used.has(f))));
    // what the text of the process as it was says about each way, so that a way it never spoke of is left alone
    const spoken = new Set(old_.map((e) => flowOf({ ...e, from: e.from === '^' ? start : e.from }, false)).filter(Boolean));
    for (const e0 of sc.edges) {
      const e = { ...e0, from: e0.from === '^' ? start : e0.from }; if (!e.from || !e.to || (e0.from === '^' && k && L0.has(k) && !start)) continue;
      const f = had.has(e.from) || e0.from === '^' ? flowOf(e, true) : null;
      if (f && !used.has(f)) { used.add(f); if (landing.get(f) !== e.to || !s.nodes.has(f.to)) todo.push([f, e]); else e.same = true; if (e.arm?.changed) f.opts = condition(f.opts, e.arm); }
      else todo.push([null, e]);
    }
    s.flows = s.flows.filter((f) => s.nodes.has(f.from) && (used.has(f) || !spoken.has(f) || pure(f.from)));
    const live = (m) => s.flows.some((f) => f.to === m && !todo.some(([g]) => g === f));
    for (const [f, e] of todo) {
      const m = mergesTo.get(e.to), to = m && s.nodes.has(m) && live(m) ? m : e.to;
      if (f) { if (!/\bid: "/.test(f.opts ?? '')) f.opts = `{ id: ${q(`Flow_${f.from}_${f.to}`)}${f.opts ? `, ${f.opts.slice(1).trim()}` : ' }'}`; led.push(/\bid: "([^"]+)"/.exec(f.opts)[1]); f.to = to; continue; }
      const a_ = e.arm, name = a_ && a_.kw !== 'else' ? label(a_) : a_ || e.otherwise ? 'Otherwise' : e.when ? 'Done' : e.back ? 'Again' : null, when = a_ && a_.kw !== 'else' ? a_._when : e.when?._when, id = freeFlow(s, `Flow_${e.from}_${to}`);
      s.flows.push({ from: e.from, to, opts: `{ id: ${q(id)}${name ? `, name: ${q(name)}` : ''}${when ? `, condition: ${q(when)}` : ''} }` });
      if ((a_?.kw === 'else' || e.otherwise || e.back) && s.nodes.get(e.from)) { const n = s.nodes.get(e.from); n.text = n.text.replace(/, default: "(?:[^"\\]|\\.)*"|default: "(?:[^"\\]|\\.)*",? ?/, '').replace(/\)$/, () => (/\}\)$/.test(n.text) ? ')' : ')')); n.text = /\{.*\}\)$/s.test(n.text) ? n.text.replace(/ ?\}\)$/, () => `, default: ${q(id)} })`).replace('{,', '{') : n.text.replace(/\)$/, () => `, { default: ${q(id)} })`); }
    }
    // a merge nothing leads to any more, or that led to a step that went
    for (let again = true; again;) { again = false; for (const id of [...s.nodes.keys()]) if (!sc.has.has(id) && s.nodes.get(id).kind === 'exclusiveGateway' && L0s && mergesTo.size && [...mergesTo.values()].includes(id) && !s.flows.some((f) => f.to === id)) { s.nodes.delete(id); s.flows = s.flows.filter((f) => f.from !== id); again = true; } }
    s.flows = s.flows.filter((f) => s.nodes.has(f.from) && s.nodes.has(f.to));
    // a split or join waits for every flow into it, so ways that come to it one or the other go through a merge first
    for (const [id, n] of [...s.nodes]) if (/^(parallel|inclusive)Gateway$/.test(n.kind)) {
      const into = sc.edges.filter((e) => e.to === id), groups = Map.groupBy(into, (e) => (e.tag?.startsWith(`${id}#`) ? e.tag : ''));
      for (const g of groups.values()) { const fs = g.map((e) => s.flows.find((f) => f.from === (e.from === '^' ? start : e.from) && f.to === id)).filter(Boolean); if (fs.length < 2 || !todo.some(([, e]) => e.to === id)) continue; let m = `${id}_merge`, i = 2; while (home.has(m) || s.nodes.has(m)) m = `${id}_merge${i++}`; s.nodes.set(m, { id: m, kind: 'exclusiveGateway', text: `.exclusiveGateway(${q(m)})` }); fs.forEach((f) => { f.to = m; }); s.flows.push({ from: m, to: id, opts: `{ id: ${q(`Flow_${m}_${id}`)} }` }); }
    }
  }
  const again = new Set(redone.flatMap(([was, s]) => [was, idOf(s)])), saysIt = (s) => (s.label ?? short(s.says ?? s.text ?? called(s.src ?? ''))).trim();
  const namesOf = (sc, ids) => ids.filter((id) => !again.has(id)).map((id) => [...sc.values()].map((x) => x.has.get(id)).find(Boolean)).filter((s) => s && s.t !== 'join').map(saysIt).filter(Boolean).map((x) => `"${x}"`);
  return { source: assemble(doc), added, removed, gone: [...drop], led, differs: before.trim() !== text.trim(), moved: [...moving.keys()], renamed: names.map(([id]) => id), says: { added: namesOf(L1, added), removed: namesOf(L0, removed), changed: [...redone.map(([, , line]) => `"${called(line)}"`), ...now.flatMap((s) => (s.arms ?? []).filter((x) => x.changed).map((x) => `"${short(x.says ?? x.text)}"`))], moved: namesOf(L1, shifted(a, b)), renamed: names.map(([id, x]) => `"${called(known.get(id) ?? '').replace(TIMED, '')}" to "${x}"`) }, ir, before, flows: L1 };
}
// The steps that changed places: those outside the longest run that is still in its old order. One put under a new line did not move.
function shifted(a, b) {
  const ids = (t) => t.refs.filter((r, i) => r && !/[|+>]/.test(r) && /\[[^\]]+\]|^\s*(?:group|for each)\b/.test(t.lines[i]) && !/^\s*(?:continue at|when|end)\b/i.test(t.lines[i]));
  const was = new Map(ids(a).map((x, i) => [x, i])), now = ids(b).filter((x) => was.has(x)), best = now.map(() => [1, -1]);
  now.forEach((x, i) => { for (let j = 0; j < i; j++) if (was.get(now[j]) < was.get(x) && best[j][0] + 1 > best[i][0]) best[i] = [best[j][0] + 1, j]; });
  const keep = new Set(); for (let i = best.findIndex(([n]) => n === Math.max(0, ...best.map(([m]) => m))); i >= 0; i = best[i][1]) keep.add(now[i]);
  return now.filter((x) => !keep.has(x));
}
const freeFlow = (s, id) => { let x = id, n = 2; while (s.flows.some((f) => f.opts?.includes(`id: ${q(x)}`))) x = `${id}_${n++}`; return x; };
const condition = (opts, a) => { let o = opts ?? '{ }'; o = o.replace(/,? ?\bcondition: "(?:[^"\\]|\\.)*"/, '').replace(/,? ?\bname: "(?:[^"\\]|\\.)*"/, ''); return o.replace(/ ?\}$/, () => `, name: ${q(short(a.says ?? a.text))}, condition: ${q(a._when)} }`).replace(/\{\s*,/, '{'); };
