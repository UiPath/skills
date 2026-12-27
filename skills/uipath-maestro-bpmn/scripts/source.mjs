// A decompiled process as parts that can be moved: per scope its elements, its flows and its variables, each as it was written.
const ELEMENT = /^\s*(?:sp)?\.(\w+)\(("(?:[^"\\]|\\.)*")/, FLOW = /^\s*(?:sp)?\.sequenceFlow\("((?:[^"\\]|\\.)*)", "((?:[^"\\]|\\.)*)"(?:, (\{.*\}))?\);?$/, KEEP = new Set(['name', 'schemaVersion', 'metadata', 'preserve', 'flowMode', 'messageFlow', 'association', 'build', 'bindings', 'vars']);
export function dissect(source) {
  // a long source is written as several statements on one builder, an empty stage on one line
  const lines = source.replace(/;\n(\s*)(?:sp|processBuilder)\n(?=\s*\.)/g, '\n').replace(/^( *)(.*\(sp\) => \{)\}(, .*)$/gm, '$1$2\n$1}$3').split('\n'), from = lines.findIndex((l) => /^(export default|const \w+ =) bpmn\(/.test(l));
  const read = (i, end, ind) => {
    const s = { nodes: new Map(), flows: [], vars: [], bindings: [], rest: [] };
    while (i < end) {
      const l = lines[i].replace(/^(\s*)sp\./, `$1.`), one = [l]; let j = i + 1;
      if (/[[{(]\s*$/.test(l) || (j < end && /^\s*/.exec(lines[j])[0].length > ind)) { while (j < end && !(/^\s*/.exec(lines[j])[0].length <= ind && lines[j].trim())) one.push(lines[j++]); if (j < end && /^\s*[\])}]/.test(lines[j])) one.push(lines[j++]); }
      const f = FLOW.exec(l), e = ELEMENT.exec(l), k = /^\s*\.(\w+)\(/.exec(l)?.[1];
      const cut = (x) => x.map((y) => y.slice(ind));
      if (f) s.flows.push({ from: f[1], to: f[2], opts: f[3] });
      else if (k === 'vars' || k === 'bindings') s[k].push(...one.slice(1, -1).map((x) => x.trim()));
      else if (e && !KEEP.has(k)) { const id = JSON.parse(e[2]), n = { id, kind: k }; if (k === 'subProcess' && /=> \{$/.test(l)) { n.scope = read(i + 1, j - 1, ind + 2); n.head = l.slice(ind); n.tail = one.at(-1).slice(ind).replace(/;$/, ''); } else n.text = cut(one).join('\n').replace(/;$/, ''); s.nodes.set(id, n); }
      else if (l.trim()) s.rest.push(cut(one).join('\n').replace(/;$/, ''));
      i = j;
    }
    return s;
  };
  let end = lines.findIndex((l, i) => i > from && /^  \.build\(\)/.test(l));
  // a source kept in a constant ends with ";" on its last line
  if (end < 0 || lines.slice(from + 1, end).some((l) => /^\S/.test(l) && !/^\s*$/.test(l))) { end = lines.findIndex((l, i) => i > from && /^  \S.*;$/.test(l)); lines[end] = lines[end].replace(/;$/, ''); lines.splice(++end, 0, '  ;'); }
  return { top: lines.slice(0, from + 1).join('\n'), root: read(from + 1, end, 2), end: lines.slice(end).join('\n') };
}
export function assemble({ top, root, end }) {
  const pad = (t, ind) => t.split('\n').map((l) => ' '.repeat(ind) + l).join('\n');
  const list = (k, rows, ind) => (rows.length ? [`${' '.repeat(ind)}.${k}([\n${rows.map((r) => ' '.repeat(ind + 2) + r).join('\n')}\n${' '.repeat(ind)}])`] : []);
  const write = (s, ind) => [...s.rest.map((r) => pad(r, ind)), ...list('bindings', s.bindings, ind), ...list('vars', s.vars, ind),
    ...[...s.nodes.values()].map((n) => (n.scope ? `${pad(n.head, ind)}\n${write(n.scope, ind + 2).join('\n').replace(/^(\s*)\./, '$1sp.')};\n${pad(n.tail, ind)}` : pad(n.text, ind))),
    ...s.flows.map((f) => `${' '.repeat(ind)}.sequenceFlow(${JSON.stringify(f.from)}, ${JSON.stringify(f.to)}${f.opts ? `, ${f.opts}` : ''})`)];
  return `${top}\n${write(root, 2).join('\n')}\n${end}`;
}
// The names a process holds, each with its id and type, every id in it, which of the names its start
// brings, and all that each value is called.
export function scan(source) {
  const lines = source.split('\n');
  // the names the process holds; an input is read through the variable its start copies it to
  const held = new Map(), brought = [], called = new Map(), call = (id, ...names) => called.set(id, new Set([id, ...(called.get(id) ?? []), ...names])), ids = new Set([...source.matchAll(/^\s*(?:sp)?\.(?!sequenceFlow)\w+\("([^"]+)"/gm)].map((m) => m[1]));
  const named = [];
  for (const l of lines) { const m = /^\s*\{ id: "([^"]+)"(.*)\},?$/.exec(l), type = m && /, type: "(\w+)"/.exec(m[2])?.[1], name = m && /, name: "([^"]+)"/.exec(m[2])?.[1]; if (type) { ids.add(m[1]); if (!/direction: "output"/.test(m[2])) { held.set(m[1], { id: m[1], type }); if (name) { named.push([name, { id: m[1], type }]); call(m[1], name); } } } }
  // a name that is also the id of another value means that one
  for (const [n, h] of named) if (!held.has(n)) held.set(n, h);
  for (const l of lines) if (/^\s*(?:sp)?\.startEvent\(/.test(l)) for (const m of l.matchAll(/\{ name: "([^"]+)"[^{}]*?\bvar: "([^"]+)", source: "=vars\.(\w+)"/g)) if (held.has(m[3])) { call(m[2], m[1], m[3], ...(called.get(m[3]) ?? [])); for (const [n, h] of [...held]) if (h.id === m[3]) held.set(n, { ...h, id: m[2] }); brought.push(m[2]); }
  for (const m of source.matchAll(/\bid: "([^"]+)"/g)) ids.add(m[1]);
  // an id goes into expressions as it is, so one that is no plain name cannot be used by the new steps
  for (const [k, h] of held) if (!/^[A-Za-z_$][\w$]*$/.test(h.id)) held.delete(k);
  return { held, ids, called, brought: brought.filter((n) => held.has(n)) };
}
