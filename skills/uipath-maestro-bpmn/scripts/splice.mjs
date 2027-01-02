// Puts compiled steps between two steps of a decompiled process. Both are `decompile` output in its default style: one
// element or flow per line, a sub-process over several, its content indented by two more. Pure text; no network.
const ELEMENT = /^(\s*)(?:sp)?\.(\w+)\("([^"]+)"/;
const FLOW = /^(\s*)(?:sp)?\.sequenceFlow\("([^"]+)", "([^"]+)"(?:, (\{.*\}))?\)(.*)$/;
const NOT_ELEMENTS = new Set([
  'sequenceFlow',
  'name',
  'binding',
  'var',
  'input',
  'output',
  'flowMode',
  'messageFlow',
  'association',
]);
const nameOf = (line) => {
  const m = /\bname: ("(?:[^"\\]|\\.)*")/.exec(line);
  return m ? JSON.parse(m[1]) : undefined;
};
const same = (a, b) =>
  String(a ?? '')
    .trim()
    .toLowerCase() ===
  String(b ?? '')
    .trim()
    .toLowerCase();
const rows = (lines, list) => {
  const i = lines.findIndex((l) => l === `  .${list}([`);
  if (i < 0) return [];
  const j = lines.findIndex((l, k) => k > i && l === '  ])');
  return lines.slice(i + 1, j);
};

export function scan(source) {
  const lines = source.split('\n'),
    elements = [],
    flows = [];
  lines.forEach((l, n) => {
    const f = FLOW.exec(l),
      e = ELEMENT.exec(l);
    if (f) flows.push({ n, ind: f[1], from: f[2], to: f[3] });
    else if (e && !NOT_ELEMENTS.has(e[2])) elements.push({ n, ind: e[1], kind: e[2], id: e[3], name: nameOf(l) });
  });
  // the names the process holds; an input is read through the variable its start copies it to
  const held = new Map(),
    ids = new Set(elements.map((e) => e.id));
  for (const l of lines) {
    const m = /^\s*\{ id: "([^"]+)"(?:, name: "([^"]+)")?, type: "(\w+)"(.*)\},?$/.exec(l);
    if (m) {
      ids.add(m[1]);
      if (!/direction: "output"/.test(m[4])) {
        held.set(m[1], { id: m[1], type: m[3] });
        if (m[2]) held.set(m[2], { id: m[1], type: m[3] });
      }
    }
  }
  for (const l of lines)
    if (/^\s*(?:sp)?\.startEvent\(/.test(l))
      for (const m of l.matchAll(/\bvar: "([^"]+)", source: "=vars\.(\w+)"/g))
        if (held.has(m[2])) held.set(m[2], { ...held.get(m[2]), id: m[1] });
  for (const m of source.matchAll(/\bid: "([^"]+)"/g)) ids.add(m[1]);
  // an id goes into expressions as it is, so one that is no plain name cannot be used by the new steps
  for (const [k, h] of held) if (!/^[A-Za-z_$][\w$]*$/.test(h.id)) held.delete(k);
  // the loops a line is in, from the outside in: where each begins and ends, and its number
  const around = (n) => {
    const out = [];
    for (let i = n, ind = /^\s*/.exec(lines[n])[0].length; i >= 0; i--) {
      const own = /^\s*/.exec(lines[i])[0].length;
      if (!lines[i].trim() || own >= ind) continue;
      ind = own;
      if (!/\.subProcess\(/.test(lines[i])) continue;
      const end = lines.findIndex((l, k) => k > i && /^\s*\}/.test(l) && /^\s*/.exec(l)[0].length === own),
        m = /\bitemVar: "iterator\[(\d+)\]"/.exec(`${lines[i]} ${lines[end]}`);
      if (m) out.unshift({ start: i, end, n: Number(m[1]) });
    }
    return out;
  };
  // the flow the new steps are put on
  const find = (x) => {
    const byId = elements.filter((e) => e.id === x);
    return byId.length ? byId : elements.filter((e) => same(e.name, x));
  };
  const label = (id) => {
    const e = elements.find((k) => k.id === id);
    return e?.name ? `${e.name} (${id})` : id;
  };
  const place = (after, before) => {
    const [a, more] = find(after);
    if (!a)
      return {
        error: `The process has no step "${after}".`,
        choices: elements.filter((e) => e.kind !== 'endEvent').map((e) => label(e.id)),
      };
    if (more)
      return { error: `"${after}" is the name of several steps; pass an id.`, choices: find(after).map((e) => e.id) };
    let out = flows.filter((f) => f.from === a.id);
    if (!out.length) return { error: `No path leaves "${after}", so nothing can come after it.` };
    if (before) {
      const b = find(before);
      out = out.filter((f) => b.some((e) => e.id === f.to));
      if (!out.length)
        return {
          error: `No path goes from "${after}" straight to "${before}".`,
          choices: flows.filter((f) => f.from === a.id).map((f) => label(f.to)),
        };
    }
    if (out.length > 1)
      return {
        error: `${out.length} paths leave "${after}"; pass --before with the step at the end of the one the new steps go on.`,
        choices: out.map((f) => label(f.to)),
      };
    return {
      ...out[0],
      id: /\bid: "([^"]+)"/.exec(FLOW.exec(lines[out[0].n])[4] ?? '')?.[1],
      inner: out[0].ind.length > 2,
      around: around(out[0].n),
    };
  };
  return { held, ids, place, called: (id) => elements.find((e) => e.id === id)?.name || id, reserved: [] };
}

// `part` is the decompiled process that holds only the new steps, from its own start to its own end.
export function insert(source, part, at) {
  const lines = source.split('\n'),
    mine = part.split('\n');
  const first = mine.findIndex((l) => /^  \.startEvent\("Event_start"/.test(l)),
    last = mine.findIndex((l, i) => i > first && /^  \.build\(\)/.test(l));
  const body = mine.slice(first + 1, last),
    flows = body.map((l) => (/^  \./.test(l) ? FLOW.exec(l) : null));
  const end = body.map((l) => /^  \.endEvent\("([^"]+)", \{ name: "Added end"/.exec(l)?.[1]).find(Boolean);
  const start = flows.find((f) => f?.[2] === 'Event_start')?.[3];
  if (!start || !end || start === end) return { error: 'The new steps hold nothing that can be added.' };
  const pad = at.ind,
    kept = [];
  body.forEach((l, i) => {
    const f = flows[i];
    if (f?.[2] === 'Event_start' || new RegExp(`^  \\.endEvent\\("${end}"`).test(l)) return;
    // what led to the new steps' own end leads to the step they come before
    kept.push(f?.[3] === end ? `  .sequenceFlow("${f[2]}", "${at.to}", ${withId(f[4], f[2], f[3])})` : l);
  });
  const m = FLOW.exec(lines[at.n]);
  // the old flow keeps its id, which a gateway's default names, its condition and its name; only its end moves
  const moved = `${pad}${/^\s*sp\./.test(lines[at.n]) ? 'sp' : ''}.sequenceFlow("${m[2]}", "${start}", ${withId(m[4], m[2], m[3])})${m[5]}`;
  const tail = m[5].trim();
  lines.splice(
    at.n,
    1,
    ...(tail ? [...kept.map((l) => pad + l.slice(2)), moved] : [moved, ...kept.map((l) => pad + l.slice(2))]),
  );
  for (const list of ['vars', 'bindings']) {
    const add = rows(mine, list).filter((r) => !/elementId: "Event_start"/.test(r));
    if (!add.length) continue;
    // what steps in a loop hold belongs to the loop, since its items run side by side
    const loop = list === 'vars' && at.around?.at(-1);
    if (loop) {
      const ind = /^\s*/.exec(lines[loop.start])[0],
        end = lines.findIndex((l, k) => k > at.n && l.startsWith(`${ind}}`)),
        i = lines.findIndex((l, k) => k > loop.start && k < end && l === `${ind}  .vars([`);
      if (i >= 0) lines.splice(i + 1, 0, ...add.map((l) => ind + l));
      else {
        lines[end - 1] = lines[end - 1].replace(/;\s*$/, '');
        lines.splice(end, 0, `${ind}  .vars([`, ...add.map((l) => ind + l), `${ind}  ]);`);
      }
      continue;
    }
    const i = lines.findIndex((l) => l === `  .${list}([`);
    if (i >= 0)
      lines.splice(
        lines.findIndex((l, k) => k > i && l === '  ])'),
        0,
        ...add,
      );
    else
      lines.splice(
        lines.findIndex((l) => /^(export default|const \w+ =) bpmn\(/.test(l)) + 1,
        0,
        `  .${list}([`,
        ...add,
        '  ])',
      );
  }
  return { source: lines.join('\n') };
}
const withId = (opts, from, to) =>
  opts && /\bid: "/.test(opts) ? opts : `{ id: "Flow_${from}_${to}"${opts ? `, ${opts.slice(1).trim()}` : ' }'}`;
