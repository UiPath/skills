// What each step takes and gives, read from the outline and from what its resource declares. Pure: no network.
import { all } from './elements.mjs';
import { condition, valueReads } from './outline.mjs';

const typeOf = (s) => s.el?.variantOf ?? s.el?.id;
const isForm = (s) => typeOf(s) === 'Actions.HITL', isScript = (s) => typeOf(s) === 'BPMN.ScriptTask' || s.target?.element === 'bpmn:ScriptTask', isHttp = (s) => typeOf(s) === 'Intsvc.UnifiedHttpRequest';
// True when a step that needs no resource has its content: code, or a request.
export const done = (s) => (isScript(s) && !!s.script) || (isHttp(s) && !!s.values?.some((x) => x.name === 'url'));
// Every variable a step sets.
export const setsOf = (s) => [...new Set([s.out, ...(s.sets ?? []).map((x) => x.name), ...(s.asks ?? [])].filter(Boolean))];
// Where each result of a complete step goes: { name, base, from, type }; `from` null is the whole result.
export function lands(s) {
  if (!s.wire && !done(s)) return [];
  const base = s.wire ? (s.wire.kind === 'connector' ? 'response' : 'result') : isScript(s) ? 'result.response' : 'response.body';
  const gives = s.wire?.gives ?? {}, row = (name, from) => ({ name, base, from, type: from === null ? (isScript(s) ? undefined : 'object') : gives[from]?.type ?? gives[from] });
  const kept = (s.sets ?? []).map((x) => row(x.name, x.from));
  if (s.out && !kept.some((k) => k.name === s.out) && s.keep !== undefined) kept.push(row(s.out, s.keep));
  // the builder keeps a whole result in a variable of its own (`outputVar`), except a script's
  return kept.map((k) => ({ ...k, whole: k.from === null && !isScript(s) }));
}

// Everything the outline reads, as written: "claim", "triage.rationale".
function reads(ir) {
  const out = [];
  for (const s of all(ir)) {
    for (const x of s.values ?? []) out.push(...valueReads(x.value));
    out.push(...(s.shows ?? []), ...(s.script ? valueReads({ js: s.script }) : []));
    if (s.t === 'loop') out.push(s.list);
    for (const t of [...(s.arms ?? []).filter((a) => a.kw && a.kw !== 'else').map((a) => a.text), ...(s.until ? [s.until] : [])]) {
      const c = condition(t);
      if (c?.js) out.push(...valueReads({ js: c.js })); else for (const p of c?.parts ?? []) if (p.lhs) out.push(p.lhs);
    }
  }
  return out;
}
const list = (o) => Object.entries(o).map(([k, t]) => `${k} (${t.type ?? t})`).join(', ');

// Checks each step that has its resource against what the resource declares, and settles which result `<name> =` keeps.
// Returns one line for each thing to fix.
export function plan(ir) {
  const errors = [], used = reads(ir), at = (x) => `line ${x.n} "${x.src}"`;
  for (const s of all(ir)) {
    if (s.t !== 'task') continue;
    if (s.asks?.includes(s.out)) errors.push(`${at(s)}: "${s.out}" is the button the person presses; ask for the text under another name`);
    if ((s.shows || s.asks) && !isForm(s)) errors.push(`${at(s)}: only a step a person does shows or asks for something`);
    if (s.script && !isScript(s)) errors.push(`${at(s)}: only a script step holds "js:" code`);
    const w = s.wire;
    if (isScript(s) && s.out) { s.keep = null; continue; }
    if (!w) { if (isHttp(s)) s.keep = null; continue; }
    if (w.takes) {
      const given = new Map((s.values ?? []).map((x) => [x.name, x]));
      for (const x of s.values ?? []) {
        const t = w.takes[x.name];
        if (!t) {
          const near = Object.keys(w.takes).find((k) => k.toLowerCase() === x.name.toLowerCase());
          if (near) { x.name = near; given.set(near, x); } else { errors.push(`${at(x)}: "${w.name}" takes no "${x.name}"; it takes ${list(w.takes) || 'nothing'}`); continue; }
        }
        if (w.takes[x.name].lookup && typeof x.value.lit !== 'string') errors.push(`${at(x)}: "${x.name}" is picked from a list while the process is built, so it needs fixed text in quotes`);
      }
      const known = new Set([...used, ...all(ir).flatMap(setsOf)].map((x) => x.split('.')[0]));
      for (const [k, t] of Object.entries(w.takes)) {
        if (given.has(k)) continue;
        // a value the process holds under the argument's own name needs no line
        const same = !t.lookup && [...known].find((x) => x.toLowerCase() === k.toLowerCase());
        if (same) (s.values ??= []).push({ name: k, value: { name: same }, n: s.n, src: s.src });
        else if (t.required) errors.push(`${at(s)}: "${w.name}" needs ${k} (${t.type}${t.help ? `: ${t.help}` : ''}); add "${k} = …" under the step${t.choices?.length ? `, one of ${t.choices.map((c) => `"${c}"`).join(', ')}` : ''}`);
      }
    }
    if (!w.gives) { if (s.out) s.keep = null; continue; }
    const names = Object.keys(w.gives);
    for (const x of s.sets ?? []) if (names.length && !names.includes(x.from) && !names.includes(x.from.split('.')[0])) errors.push(`${at(x)}: "${w.name}" gives no "${x.from}"; it gives ${list(w.gives)}`);
    if (!s.out || s.sets?.some((x) => x.name === s.out)) continue;
    const mine = used.filter((x) => x.split('.')[0] === s.out), dotted = mine.filter((x) => x.includes('.')).map((x) => x.split('.')[1]);
    const missing = dotted.filter((f) => names.length && !names.some((k) => k.split('.')[0] === f));
    const same = names.find((k) => k.toLowerCase() === s.out.toLowerCase());
    if (w.kind === 'rule' && names.length !== 1 && !same) errors.push(`${at(s)}: "${w.name}" gives ${list(w.gives)}; keep what the process needs with "<name> <- <result>" under the step, one per line`);
    else if (dotted.length && dotted.length === mine.length) { if (missing.length) errors.push(`${at(s)}: "${w.name}" gives no "${missing[0]}"; it gives ${list(w.gives)}`); s.keep = null; }
    else if (names.length === 1) s.keep = names[0];
    else if (same) s.keep = same;
    else if (!mine.length || !names.length || w.kind === 'connector') s.keep = null;
    else errors.push(`${at(s)}: "${w.name}" gives ${list(w.gives)}; say which one "${s.out}" is, with "${s.out} <- <result>" under the step, or read it as ${s.out}.<result>`);
  }
  return errors;
}
