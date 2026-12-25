// Outline tree -> `.bpmn.ts`. Every string goes through JSON.stringify; ids are [A-Za-z0-9_].
// Also fills ir.unbound (steps that need a resource), ir.unwired (values no step sets yet) and ir.times (times to check).
import { stepLine, startLine, endLine, boundaryCall, eventSubProcessOpts, raceArmLine, needsResource, blank } from './recipes.mjs';
import { ended, drops, all, flat } from './elements.mjs';
import { condition, short } from './outline.mjs';

// Rewrites, before anything is written, the two places where a sub-process changes what an end does.
// 1. A parallel join waits for every branch, so a branch where one path ends early runs as a sub-process: that path ends
//    the sub-process, and the branch still reaches the join.
// 2. A terminate end stops only the sub-process it is in (a group, a loop, a branch from 1). "stop everything" there
//    raises an error instead, which the sub-process's own boundary catches and stops one level up, out to the process.
//    An error boundary that names its error is matched before a catch-all, so an "on error" the outline has stays as it is.
const STOP = 'Stop everything';
const TERMINATE = { kind: 'element', id: 'bpmn:EndEvent|bpmn:TerminateEventDefinition' }, RAISE = { kind: 'element', id: 'bpmn:EndEvent|bpmn:ErrorEventDefinition' }, CATCH = { kind: 'element', id: 'bpmn:BoundaryEvent|bpmn:ErrorEventDefinition' };
const stop = () => ({ t: 'end', label: 'Stopped', el: TERMINATE, target: { element: 'bpmn:EndEvent', def: 'bpmn:TerminateEventDefinition' } });
const isStop = (s) => s.t === 'end' && s.target?.def === 'bpmn:TerminateEventDefinition';
function raise(steps) {
  let any = false;
  for (const s of steps) {
    if (isStop(s)) { any = true; Object.assign(s, { label: STOP, el: RAISE, target: { element: 'bpmn:EndEvent', def: 'bpmn:ErrorEventDefinition' } }); }
    for (const list of [...(s.arms ?? []).map((a) => a.steps), ...(s.branches ?? []), ...(s.handlers ?? []).map((h) => h.steps), ...(s.t === 'repeat' || s.t === 'handler' ? [s.steps] : [])]) any = raise(list) || any;
  }
  return any;
}
function settle(steps) {
  for (const s of steps) {
    if (s.branches) s.branches = s.branches.map((b) => (settle(b), !ended(b) && drops(b) ? [inside({ t: 'block', label: b.find((k) => k.label)?.label ?? 'Branch', steps: b })] : b));
    s.arms?.forEach((a) => settle(a.steps)); s.handlers?.forEach((h) => settle(h.steps));
    if (s.steps) settle(s.steps);
    if (s.t === 'loop' || s.t === 'block') inside(s);
  }
}
const inside = (s) => { if (raise(s.steps)) (s.handlers ??= []).push({ kind: 'error', event: STOP, code: STOP, interrupting: true, el: CATCH, target: { element: 'bpmn:BoundaryEvent', def: 'bpmn:ErrorEventDefinition' }, steps: [stop()] }); return s; };

const cap = (s) => s.charAt(0).toUpperCase() + s.slice(1);

export function emit(ir, seed = {}, reserved = new Set()) {
  settle(ir.steps); settle(ir.anywhere);
  for (const h of ir.anywhere) if (!h.interrupting) raise(h.steps); // it runs beside the process, in its own scope
  const ids = new Set();
  const id = (label, fallback) => {
    let b = label.replace(/\[.*?\]/g, '').replace(/[^A-Za-z0-9 ]/g, ' ').trim().split(/\s+/).slice(0, 5)
      .map((w, i) => (i ? cap(w.toLowerCase()) : w.toLowerCase())).join('') || fallback;
    if (!/^[A-Za-z]/.test(b)) b = fallback + cap(b);
    let x = b, n = 2; while (ids.has(x)) x = b + n++;
    ids.add(x); return x;
  };
  const q = JSON.stringify;
  const vars = new Map(); // name -> declaration line
  // An outline name becomes a variable id: never one of the engine's expression namespaces, never an element's id.
  const safe = new Map();
  const v = (name) => { if (!safe.has(name)) { let x = reserved.has(name.toLowerCase()) ? name + 'Value' : name, n = 2; const b = x; while (ids.has(x)) x = b + n++; ids.add(x); safe.set(name, x); } return safe.get(name); };
  const taken = new Map(); // process input -> the start's variable that holds it, since only the start reads an input itself
  const path = (name) => { const [root, ...rest] = name.split('.'), x = v(root); return [taken.get(x) ?? x, ...rest].join('.'); };
  const LIST = /^[A-Za-z_][\w.]*$/;
  for (const s of all(ir)) { if (s.out) v(s.out); if (s.t === 'loop' && LIST.test(s.list)) v(s.list.split('.')[0]); }
  // a variable's type is what its reads say: a list a "for each" walks, or a value compared with a number or true/false
  const types = new Map();
  const declare = (name, extra = '') => { const x = v(name); if (!vars.has(x)) vars.set(x, `  .var(${q(x)}, ${q(types.get(name) ?? 'string')}${extra})`); };
  // values each variable is compared with, so a human task's outcomes are the ones the process branches on
  const compared = {};
  const compare = (cond) => { for (const [k, v] of Object.entries(cond?.values ?? {})) (compared[k] ??= []).push(...v); return cond; };
  for (const s of all(ir)) for (const arm of s.arms ?? []) if (arm.text && arm.kw !== 'else') arm.cond = compare(condition(arm.text));
  for (const s of all(ir)) if (s.t === 'repeat') s.cond = compare(condition(s.until));
  for (const s of all(ir)) {
    if (s.t === 'loop' && /^[A-Za-z_]\w*$/.test(s.list)) types.set(s.list, 'array');
    for (const c of [s.cond, ...(s.arms ?? []).map((a) => a.cond)]) for (const p of c?.parts ?? []) {
      if (p.lhs?.includes('.') && !types.has(p.lhs.split('.')[0])) types.set(p.lhs.split('.')[0], 'object');
      if (p.lhs && !types.has(p.lhs)) { if (/^-?\d/.test(p.rhs)) types.set(p.lhs, 'number'); else if (/^(true|false)$/.test(p.rhs)) types.set(p.lhs, 'boolean'); }
    }
  }
  // A form owns the variable it sets, unless another step sets it too, or the form is inside a group or loop, whose
  // variables end with it: then the process owns it, and the form writes it as an update.
  const setters = new Map(), nested = new Set();
  for (const s of all(ir)) if (s.out) setters.set(s.out, (setters.get(s.out) ?? 0) + 1);
  for (const s of all(ir)) if (s.t === 'block' || s.t === 'loop' || s.t === 'handler') for (const k of flat(s.steps)) nested.add(k);
  for (const h of ir.anywhere) for (const k of flat(h.steps)) nested.add(k);
  const shares = (s) => setters.get(s.out) > 1 || nested.has(s);
  // a compared value that is itself a name the outline sets ("roll is comeout") is read as that variable, not as text
  const named = new Set(all(ir).map((s) => s.out).filter(Boolean));
  // A name that is read and no step sets comes from whatever starts the process: its caller's input when a plain start
  // takes one, the start's unbound event, or else something wiring has to find.
  const plain = ir.startTarget?.element === 'bpmn:StartEvent' && !ir.startTarget.def && ir.startEl.kind !== 'action';
  const inputs = [];
  const read = (name) => {
if (!named.has(name) && plain) {
      const x = v(name), type = types.get(name) ?? 'string';
      if (taken.has(x)) return;
      let y = x + 'In', n = 2; while (ids.has(y)) y = `${x}In${n++}`;
      ids.add(y); taken.set(x, y);
      vars.set(x, `  .input(${q(x)}, ${q(type)}${x === name ? '' : `, { name: ${q(name)} }`})`); vars.set(y, `  .var(${q(y)}, ${q(type)}, { elementId: "Event_start" })`);
      inputs.push({ name, type, source: `=vars.${x}`, var: y });
      return;
    }
    declare(name);
    if (named.has(name)) return;
    const start = ir.unbound.find((n) => n.id === 'Event_start');
    if (start) start.sets = [...new Set([...(start.sets ?? []), v(name)])]; else ir.unwired.push(`${name} (no step sets it)`);
  };
  // A loop is named the way Studio Web names it, `iterator[N]` with its own N, and its item is read under `.item`; under any
  // other name the engine reads nothing.
  const loops = new Map();
  let loopCount = 0;
  const ref = (name, items) => { const [root, ...rest] = name.split('.'); return items.includes(root) ? [`iterator[${loops.get(root)}].item`, ...rest].join('.') : `vars.${path(name)}`; };
  const value = (rhs, items) => { const w = rhs.startsWith('"') ? JSON.parse(rhs) : null; return w && (named.has(w.split('.')[0]) || items.includes(w.split('.')[0])) && /^[A-Za-z_][\w.]*$/.test(w) ? ref(w, items) : rhs; };
  const expr = (c, items) => '=js:' + c.parts.map((p) => typeof p === 'string' ? p : `${ref(p.lhs, items)} ${p.op} ${value(p.rhs, items)}`).join(' ');
  const when = (c, text, gid, items) => {
    if (c) { c.reads.filter((r) => !items.includes(r)).forEach(read); return expr(c, items); }
    const h = id(text, gid) + 'Holds'; vars.set(h, `  .var(${q(h)}, 'string')`); ir.unwired.push(text); ir.conditions.push({ text, var: h }); return `=js:vars.${h} == "true"`;
  };
  const handlers = (line, hs, ind, items) => {
    if (!hs?.length || !line) return line;
    const pad = '  '.repeat(ind + 1), // a handler's path ends on its own: it never rejoins the steps after what it is on
      path = (h) => { const own = !ended(h.steps) ? `\n${pad}      .endEvent(${q(id(h.event + ' done', 'handled'))})` : ''; return h.steps.length ? `(b) => b\n${chain(h.steps, ind + 3, items)}${own}` : `(b) => b${own}`; };
    const calls = hs.map((h) => { const hid = id(h.event, 'on'); if (needsResource(h.el)) unbound(h.event, h.el, hid); timed(h, said(h)); return `${pad}  ${boundaryCall(h.el, h.target, { id: hid, name: said(h), timer: h.timer, code: h.code, message: h.message, interrupting: h.interrupting }, path(h))}`; });
    return line.replace(/\)$/, () => `, (t) => t\n${calls.join('\n')}\n${'  '.repeat(ind)})`);
  };
  // a scope's own event sub-processes ("anywhere" handlers) come after its flow, which they are not part of
  const scope = (sid, list, ind, items) => {
    const steps = list.filter((k) => k.t !== 'handler'), pad = '  '.repeat(ind + 1);
    return `(sp) => sp.flowMode('sequence')\n${pad}.startEvent(${q(sid + '_start')})\n${chain(steps, ind + 1, items)}${ended(steps) ? '' : `\n${pad}.endEvent(${q(sid + '_end')})`}${list.filter((k) => k.t === 'handler').map((h) => '\n' + eventSub(h, ind + 1, items)).join('')}`;
  };
  const eventSub = (h, ind, items) => {
    const sid = id(h.event, 'handler'), pad = '  '.repeat(ind);
    if (needsResource(h.el)) unbound(h.event, h.el, sid);
    timed(h, said(h));
    return `${pad}.eventSubProcess(${q(sid)}, ${eventSubProcessOpts(h.el, h.target, { name: said(h), timer: h.timer, code: h.code, message: h.message, interrupting: h.interrupting })}, (sp) => sp\n${chain(h.steps, ind + 1, items)}${ended(h.steps) ? '' : `\n${pad}  .endEvent(${q(sid + '_end')})`})`;
  };
  // a handler's name is its event: "Claim withdrawn" for "on message claim withdrawn", "After 3 days" for "after 3 days, meanwhile"
  const said = (h) => short(h.kind === 'message' || h.kind === 'event' ? h.message : h.event);
  // an action with no resource yet: the user is told, and wiring binds it
  const unbound = (step, el, id, sets) => ir.unbound.push({ step: short(step), id, type: el.variantOf ?? el.id, ...(sets ? { sets: [sets] } : {}) });
  // a timer whose text names no duration it can read waits 1 day, and the user is told
  const timed = (n, label) => { if (n.target?.def !== 'bpmn:TimerEventDefinition') return; if (!n.timer) ir.times.push(`"${short(label)}" waits 1 day`); else if (n.timer && /\bmonths?\b/i.test(n.src ?? label)) ir.times.push(`"${short(label)}" waits ${n.timer.slice(1, -1)} days`); };
  function chain(steps, ind, items = []) {
    return steps.map((s) => {
    const pad = '  '.repeat(ind);
    if (s.t === 'task') {
      const sid = (s._id = id(s.label, 'step')), o = { id: sid, name: s.label, pad, timer: s.timer, message: s.message };
      if (s.out) {
        if ((s.el.variantOf ?? s.el.id) === 'Actions.HITL') { const vals = [...new Set(compared[s.out] ?? [])]; o.outcomes = vals.length > 1 ? vals : [...vals, vals.length ? 'Other' : 'Done']; o.outcomeVar = v(s.out); o.shared = shares(s); declare(s.out, o.shared ? '' : `, { elementId: ${q(sid)} }`); }
        else { declare(s.out); if (!needsResource(s.el)) ir.unwired.push(`${s.out} (set by "${s.label}")`); }
      }
      if (needsResource(s.el)) unbound(s.label, s.el, sid, s.out && v(s.out));
      const empty = blank(s.el, s.target); if (empty) ir.unwired.push(`${s.label} (${empty})`);
      timed(s, s.label);
      return handlers(stepLine(s.el, s.target, o), s.handlers, ind, items);
    }
    if (s.t === 'end') { s._id = id(s.label, 'end'); if (needsResource(s.el)) unbound(s.label, s.el, s._id + '_send'); return endLine(s.el, s.target, { id: s._id, name: s.label, pad }); }
    if (s.t === 'fork') return `${pad}.fork(${q((s._id = id('parallel', 'fork')))}, [\n${s.branches.map((b) => `${pad}  (b) => b\n${chain(b, ind + 2, items)},`).join('\n')}\n${pad}])`;
    if (s.t === 'race') {
      const rid = (s._id = id('wait for first', 'race'));
      const arm = (a) => { const aid = id(a.event, 'event'); if (needsResource(a.el)) unbound(a.event, a.el, aid); timed(a, a.event); return raceArmLine(a.el, a.target, { pad: pad + '    ', id: aid, name: short(a.event), timer: a.timer, message: a.message ?? a.event }); };
      return `${pad}.race(${q(rid)}, [\n${s.arms.map((a) => `${pad}  (b) => b\n${arm(a)}${a.steps.length ? '\n' + chain(a.steps, ind + 2, items) : ''},`).join('\n')}\n${pad}])`;
    }
    if (s.t === 'loop' || s.t === 'block') {
      const sid = (s._id = id(s.label, 'block')), inner = s.t === 'loop' ? [...items, s.item] : items;
      const n = s.t === 'loop' ? loopCount++ : 0, outer = loops.get(s.item);
      let loop = '';
      if (s.t === 'loop') { const list = LIST.test(s.list) ? s.list : id(s.list, 'list'); if (!items.includes(list.split('.')[0])) read(list.split('.')[0]); loop = `, loop: { collection: ${q(`=js:${ref(list, items)}`)}, itemVar: ${q(`iterator[${n}]`)}${s.sequential ? ', sequential: true' : ''} }`; }
      if (s.t === 'loop') loops.set(s.item, n);
      const body = scope(sid, s.steps, ind, inner);
      if (s.t === 'loop') loops.set(s.item, outer);
      return handlers(`${pad}.subProcess(${q(sid)}, ${body}, { name: ${q(s.label)}${loop} })`, s.handlers, ind, items);
    }
    if (s.t === 'repeat') {
      // a parallel or "any of" split waits for every flow into it, so going back needs a merge in front of it: a
      // decision with one way out, since the builder takes no bare gateway inside a branch
      const split = s.steps[0]?.t === 'fork' || s.steps[0]?.inclusive, merge = split ? id('again', 'again') : null;
      const inner = chain(s.steps, ind, items), first = (s._id = merge ?? s.steps[0]?._id);
      const body = (split ? `${pad}.choose(${q(merge)}, [{ otherwise: true, body: (b) => b }])\n` : '') + inner;
      if (ended(s.steps)) return body; // refused by the outline check; kept so emit never throws
      const gid = id(s.until, 'until');
      return `${body}\n${pad}.choose(${q(gid)}, [\n${pad}  { when: ${q(when(s.cond, s.until, gid, items))}, label: 'Done', body: (b) => b },\n${pad}  { otherwise: true, label: 'Again', body: (b) => b${first ? `.goto(${q(first)})` : ''} },\n${pad}], { name: ${q(short(s.until) + '?')} })`;
    }
    // if / else if / else, or "any of"
    const gid = (s._id = id(s.arms[0]?.text ?? 'decision', 'decision'));
    const arms = s.arms.map((a) => `${pad}  { ${a.kw === 'else' ? 'otherwise: true' : `when: ${q(when(a.cond, a.text, gid, items))}`}, label: ${q(short(a.text))}, body: ${a.steps.length ? `(b) => b\n${chain(a.steps, ind + 2, items)}` : '(b) => b'} },`);
    if (!s.arms.some((a) => a.kw === 'else')) arms.push(`${pad}  { otherwise: true, label: 'Otherwise', body: (b) => b },`);
    return `${pad}.choose(${q(gid)}, [\n${arms.join('\n')}\n${pad}], { name: ${q(short(s.arms[0]?.text ?? 'Decision') + '?')}${s.inclusive ? ', inclusive: true' : ''} })`;
  }).filter(Boolean).join('\n'); }
  ir.unbound = []; ir.unwired = []; ir.conditions = []; ir.times = [...ir.startTimes];
  if (needsResource(ir.startEl)) unbound(ir.start, ir.startEl, 'Event_start');
  const body = chain(ir.steps, 1);
  const subs = ir.anywhere.map((h) => eventSub(h, 1, []));
  return `import { bpmn } from '@uipath/maestro-builder-sdk/bpmn';

export default bpmn(${q(seed.processId ?? 'Process_1')})
  .name(${q(ir.name)})
${seed.entryPointId ? `  .metadata({ entryPointId: ${q(seed.entryPointId)}${seed.migrationVersion ? `, migrationVersion: ${q(seed.migrationVersion)}` : ''} })\n` : ''}  .flowMode('sequence')
${[...vars.values()].join('\n')}${vars.size ? '\n' : ''}${startLine(ir.startEl, ir.startTarget, { id: 'Event_start', name: ir.start, cycle: ir.cycle, inputs })}
${body}${ended(ir.steps) ? '' : `\n  .endEvent(${q(id(ir.end, 'done'))}, { name: ${q(ir.end)} })`}
${subs.join('\n')}${subs.length ? '\n' : ''}  .build();
`;
}

// The start's ISO-8601 repeating interval, from the first matching day at the stated time (UTC). What it could not read,
// and the time zone, are added to `times` so the user checks them.
export function cycle(sch, start, times) {
  if (!sch) { times.push(`"${start}" runs every day from when it is published`); return 'R/P1D'; }
  const said = [];
  if (!sch.ok) { const m = /^P(T?)(\d+)([SMHDW])$/.exec(sch.period), u = m && { S: 'second', M: m[1] ? 'minute' : 'month', H: 'hour', D: 'day', W: 'week' }[m[3]]; said.push(`runs every ${!m ? sch.period : m[2] === '1' ? u : `${m[2]} ${u}s`}`); }
  let out = `R/${sch.period}`;
  if (sch.time || sch.weekday != null || sch.monthDay != null) {
    const time = sch.time ?? '00:00', d = new Date(); d.setUTCHours(0, 0, 0, 0);
    if (sch.weekday != null) d.setUTCDate(d.getUTCDate() + ((sch.weekday - d.getUTCDay() + 7) % 7));
    if (sch.monthDay != null) { if (d.getUTCDate() > sch.monthDay) d.setUTCMonth(d.getUTCMonth() + 1); d.setUTCDate(sch.monthDay); }
    if (!sch.utc) said.push(`at ${time} UTC`);
    out = `R/${d.toISOString().slice(0, 10)}T${time}:00Z/${sch.period}`;
  }
  if (said.length) times.push(`"${start}" ${said.join(', ')}`);
  return out;
}
