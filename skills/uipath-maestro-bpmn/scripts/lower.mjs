// Pseudocode of a process that exists, as a flow graph: per scope, which element leads to which. A line that ends in "# @<id>" is
// that element; any other is new, and has the id `emit` gave it.
import { parse, tree } from './outline.mjs';
export const REF = /\s# @(\S+)\s*$/;
export function outline(text, held) {
  const lines = text.replace(/\r/g, '').split('\n'), refs = lines.map((l) => REF.exec(l)?.[1] ?? null);
  // "continue at" and "nothing …" are steps to the parser
  const o = parse(lines.map((l) => l.replace(REF, '').replace(/^(\s*continue at\s.*?)\s*$/i, '$1 [go:to]').replace(/^(\s*)(nothing (?:here|follows))\s*$/i, '$1$2 [bpmn:None]')).join('\n'), held);
  const ir = tree(o, 'Changed'), split = (n) => (refs[n - 1] ?? '').split('|');
  // what each part of the tree is in the process it came from
  const mark = (list) => { for (const s of list) {
    const [a, b] = split(s.t === 'choose' && !refs[s.n - 1] ? s.arms[0].n : s.n);
    if (s.t === 'repeat') { const [g, f] = split(s.untilAt.n); if (g) { s.ref = g; s.flow = f; } }
    else if (a) { s.virtual = a.includes('+'); [s.ref, s.join] = a.replace('+', '').split('>'); }
    if (s.t === 'choose') s.arms.forEach((x) => { const r = split(x.n); x.flow = r[1] ?? (r[0] && !r[0].includes('>') ? r[0] : null); if (!s.inclusive && x === s.arms[0] && !r[1]) x.flow = null; });
    if (s.t === 'fork') s.flows = null;
    if (s.t === 'race') s.arms.forEach((x) => { x.ref = split(x.n)[0] || undefined; });
    for (const h of s.handlers ?? []) { h.ref = split(h.n)[0] || undefined; mark(h.steps); }
    if (s.steps) mark(s.steps); for (const x of [...(s.arms ?? []).map((k) => k.steps), ...(s.branches ?? [])]) mark(x);
  } };
  for (const p of ir.paths) { p.starts.forEach((s) => { s.ref = split(s.n)[0] || undefined; }); mark(p.steps); }
  for (const h of ir.anywhere) { h.ref = split(h.n)[0] || undefined; mark(h.steps); }
  // what stands on a line of the process as it is was never the caller's to put right
  return { ir, errors: o.errors.filter((e) => !refs[Number(/^line (\d+)/.exec(e)?.[1]) - 1]), lines, refs };
}
export const isJump = (s) => s.t === 'task' && s.pin === 'go:to', isNone = (s) => s.t === 'task' && s.pin === 'bpmn:None';
export const idOf = (s) => s.ref ?? (s.t === 'repeat' ? s._gate : s._id);
// `find` gives the id a "continue at" without one names.
export function lower({ ir, refs }, find = () => null) {
  const scopes = new Map(), goes = (s) => refs[s.n - 1]?.split('|')[0] ?? find(s.label.replace(/^continue at\s+/i, ''));
  const first = (list, next) => { const [s, ...rest] = list; return !s ? next : isNone(s) ? (/follows$/i.test(s.label) ? null : first(rest, next)) : isJump(s) ? goes(s) : s.t === 'repeat' ? first(s.steps, idOf(s)) : idOf(s); };
  function walk(list, next, sc, key, tag) {
    const edge = (from, to, more = {}) => { if (from && to) sc.edges.push({ from, to, tag, ...more }); };
    list.forEach((s, i) => {
      const id = idOf(s), after = first(list.slice(i + 1), next); if (isNone(s) || isJump(s)) return;
      if (s.t !== 'repeat' && !s.virtual) sc.has.set(id, s);
      const under = (steps, to, t = tag) => walk(steps, to, sc, key, t);
      const handlers = () => { for (const h of s.handlers ?? []) { const hid = idOf(h); sc.has.set(hid, h); edge(hid, first(h.steps, after)); under(h.steps, after); } };
      if (s.t === 'end') return;
      if (s.t === 'task' || s.t === 'set') { if (!list[i + 1]?.virtual) edge(id, after); return handlers(); }
      if (s.t === 'fork') {
        const join = s.join ?? (s.ref ? null : s.branches.some((b) => !stops(b)) ? `${id}_join` : null), to = join ?? after; if (join) { sc.has.set(join, { t: 'join', of: s }); edge(join, after); }
        return s.branches.forEach((b, k) => { const t = join ? `${join}#${k}` : tag; sc.edges.push({ from: id, to: first(b, to), tag: t, branch: k }); under(b, to, t); });
      }
      if (s.t === 'race') return s.arms.forEach((a) => { const e = idOf(a); sc.has.set(e, a); edge(id, e); edge(e, first(a.steps, after)); under(a.steps, after); });
      if (s.t === 'loop' || s.t === 'block') { scope(s.steps, id, s); edge(id, after); return handlers(); }
      if (s.t === 'repeat') { sc.has.set(id, s); under(s.steps, id); edge(id, after, { flow: s.flow, when: s }); return edge(id, first(s.steps, id), { back: s }); }
      if (!s.arms) return;
      const join = s.join ?? (!s.ref && s.inclusive ? `${id}_join` : null), to = join ?? after; if (join) { sc.has.set(join, { t: 'join', of: s }); edge(join, after); }
      s.arms.forEach((a, k) => { const t = join ? `${join}#${k}` : tag; sc.edges.push({ from: id, to: first(a.steps, to), tag: t, flow: a.flow, arm: a }); under(a.steps, to, t); });
      if (!s.ref && !s.arms.some((a) => a.kw === 'else')) sc.edges.push({ from: id, to, tag, otherwise: true });
    });
  }
  const stops = (list) => { const s = list.at(-1); return !!s && (s.t === 'end' || isJump(s)); };
  const scope = (steps, id, s) => { const sc = { edges: [], has: new Map(), of: s }; scopes.set(id, sc); const end = s?.ref ? null : `${id}_end`; sc.edges.push({ from: '^', to: first(steps, end) }); walk(steps, end, sc, id); };
  const root = { edges: [], has: new Map() }; scopes.set('', root);
  for (const p of ir.paths) { for (const st of p.starts) { root.has.set(idOf(st), st); const to = first(p.steps, null); if (to) root.edges.push({ from: idOf(st), to }); } walk(p.steps, null, root, ''); }
  for (const h of ir.anywhere) if (h.ref) { root.has.set(h.ref, h); scope(h.steps, h.ref, h); }
  return scopes;
}
