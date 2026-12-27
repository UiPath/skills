// A .bpmn as plain objects: its processes, each a scope of nodes and flows.
export function xml(text) {
  const root = { tag: '', kids: [], at: {} }, stack = [root]; let m;
  const un = (s) => s.replace(/&#x([0-9a-f]+);/gi, (_, h) => String.fromCodePoint(parseInt(h, 16))).replace(/&#(\d+);/g, (_, d) => String.fromCodePoint(+d)).replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&quot;/g, '"').replace(/&apos;/g, "'").replace(/&amp;/g, '&');
  const re = /<!--[^]*?-->|<\?[^]*?\?>|<!\[CDATA\[([^]*?)\]\]>|<(\/)?([\w:.-]+)((?:\s+[\w:.-]+\s*=\s*(?:"[^"]*"|'[^']*'))*)\s*(\/)?>|([^<]+)/g;
  while ((m = re.exec(text))) {
    const top = stack.at(-1);
    if (m[1] !== undefined) top.text = (top.text ?? '') + m[1]; else if (m[6]) top.text = (top.text ?? '') + un(m[6]);
    else if (m[3] && m[2]) stack.pop();
    else if (m[3]) { const at = {}; for (const a of m[4].matchAll(/([\w:.-]+)\s*=\s*(?:"([^"]*)"|'([^']*)')/g)) at[a[1]] = un(a[2] ?? a[3]); const e = { tag: m[3].replace(/^.*:/, ''), ns: /:/.test(m[3]) ? m[3].split(':')[0] : '', at, kids: [], up: top }; top.kids.push(e); if (!m[5]) stack.push(e); }
  }
  return root;
}
const deep = (e, f, out = []) => { for (const k of e.kids) { if (f(k)) out.push(k); deep(k, f, out); } return out; };
const DEFS = /EventDefinition$/, NODE = /^(\w*[tT]ask|callActivity|subProcess|adHocSubProcess|transaction|\w*Gateway|startEvent|endEvent|intermediateCatchEvent|intermediateThrowEvent|boundaryEvent)$/;
const cap = (s) => s[0].toUpperCase() + s.slice(1);
function scope(e) {
  const nodes = new Map(), flows = [];
  for (const k of e.kids) {
    if (NODE.test(k.tag)) {
      const ext = k.kids.find((x) => x.tag === 'extensionElements'), type = ext && deep(ext, (x) => x.tag === 'type' && /^[A-Z]\w*\.\w+$/.test(x.at.value ?? ''))[0]?.at.value;
      const defs = k.kids.filter((x) => DEFS.test(x.tag)), multi = k.kids.find((x) => /LoopCharacteristics$/.test(x.tag));
      const n = { id: k.at.id, tag: k.tag, name: (k.at.name ?? '').replace(/\s+/g, ' ').trim(), type, defs: defs.map((d) => cap(d.tag)), timer: defs.flatMap((d) => d.kids).filter((x) => /^time/.test(x.tag)).map((x) => x.text?.trim())[0], default: k.at.default, host: k.at.attachedToRef, cancel: k.at.cancelActivity !== 'false', triggered: k.at.triggeredByEvent === 'true', stops: k.at.isInterrupting !== 'false' };
      if (multi) { const c = deep(multi, (x) => /collection|input/i.test(x.tag))[0]; n.multi = { standard: multi.tag === 'standardLoopCharacteristics', sequential: multi.at.isSequential === 'true', list: multi.at.collection ?? deep(multi, (x) => Object.keys(x.at).some((a) => /collection$/i.test(a))).flatMap((x) => Object.entries(x.at).filter(([a]) => /collection$/i.test(a)).map(([, v]) => v))[0] ?? c?.text?.trim() }; for (const [a, v] of Object.entries(multi.at)) if (/collection$/i.test(a)) n.multi.list = v; }
      if (/^(subProcess|transaction|adHocSubProcess)$/.test(k.tag)) n.scope = scope(k);
      nodes.set(n.id, n);
    } else if (k.tag === 'sequenceFlow') { const c = k.kids.find((x) => x.tag === 'conditionExpression'); flows.push({ id: k.at.id, from: k.at.sourceRef, to: k.at.targetRef, name: (k.at.name ?? '').replace(/\s+/g, ' ').trim(), cond: c?.text?.trim() || undefined }); }
  }
  return { nodes, flows: flows.filter((f) => nodes.has(f.from) && nodes.has(f.to)) };
}
export const processes = (text) => deep(xml(text), (x) => x.tag === 'process').map((p) => ({ id: p.at.id, ...scope(p) })).filter((p) => p.nodes.size);

// A process as pseudocode. Every line ends in "# @<id>": what a step is set to do stays with the step, under that id.
const isGate = (n) => /Gateway$/.test(n?.tag ?? '');
export const pinOf = (n) => (n.type && !isGate(n) ? n.type : `bpmn:${n.tag[0].toUpperCase()}${n.tag.slice(1)}${n.defs?.length ? `|bpmn:${n.defs[0]}` : ''}`);
export function read(p) {
  const breaks = [], out = [], put = (ind, s, id) => out.push(`${'  '.repeat(ind)}${s}${id ? `  # @${id}` : ''}`);
  // how long a wait is, where one number says it
  const time = (n) => { const m = /^=?"?P(?:(\d+)([WD])|T(\d+)([HM]))"?$/.exec(n.timer ?? ''); if (!m) return ''; const k = Number(m[1] ?? m[3]), t = `${k} ${{ W: 'week', D: 'day', H: 'hour', M: 'minute' }[m[2] ?? m[4]]}${k === 1 ? '' : 's'}`; return (n.name ?? '').toLowerCase().includes(t) ? '' : ` (${t})`; };
  const nameOf = (n) => calledSo(n) + (n.name ? time(n) : time(n).replace(/[()]/g, ''));
  const calledSo = (n) => (n.name || `unnamed ${n.tag.replace(/([A-Z])/g, ' $1').toLowerCase()}`).replace(/\s+#/g, ' no.').replace(/[[\]]/g, '|').replace(/:\s*$/, '');
  // "Yes" says nothing without the question it answers
  const asks = (n, f, i) => { const g = n.name && nameOf(n), way = f.name || `way ${i + 1}`; return !g || way.toLowerCase().includes(g.replace(/[?.!]+$/, '').toLowerCase()) ? f : { ...f, name: `${g}${/[?.!]$/.test(g) ? '' : ' is'} ${way}` }; };
  const says = (f, i, isElse) => (isElse ? 'else' : `if ${f.cond ? `${(f.name || `way ${i + 1}`).replace(/[,:]/g, ' ').trim()}, js: ${f.cond.replace(/^=(js:)?/, '').replace(/\s+/g, ' ')}` : (f.name || `way ${i + 1}`).replace(/:\s*$/, '')}`);
  function scope(s, ind, name) {
    const { nodes, flows } = s, outs = new Map([...nodes.keys()].map((k) => [k, []])), ins = new Map([...nodes.keys()].map((k) => [k, []]));
    for (const f of flows) { outs.get(f.from).push(f); ins.get(f.to).push(f); }
    const hung = new Map(); for (const n of nodes.values()) if (n.tag === 'boundaryEvent') (hung.get(n.host) ?? hung.set(n.host, []).get(n.host)).push(n);
    const next = (id) => [...outs.get(id).map((f) => f.to), ...(hung.get(id) ?? []).map((b) => b.id)];
    const done = new Set(), pure = (id) => isGate(nodes.get(id)) && outs.get(id).length === 1;
    const reach = (from, without = new Set()) => { const seen = new Set(), todo = [from]; while (todo.length) { const x = todo.pop(); if (x == null || seen.has(x) || without.has(x)) continue; seen.add(x); todo.push(...next(x)); } return seen; };
    // back edges, by a walk from the starts
    const back = new Map(), state = new Map(), dfs = (r) => { const st = [[r, 0]]; state.set(r, 1); while (st.length) { const t = st.at(-1), k = next(t[0]); if (t[1] < k.length) { const y = k[t[1]++]; if (state.get(y) === 1) (back.get(y) ?? back.set(y, new Set()).get(y)).add(t[0]); else if (!state.has(y)) { state.set(y, 1); st.push([y, 0]); } } else { state.set(t[0], 2); st.pop(); } } };
    const roots = [...nodes.values()].filter((n) => n.tag !== 'boundaryEvent' && !n.triggered && !ins.get(n.id).length);
    for (const r of [...roots.filter((n) => n.tag === 'startEvent'), ...roots.filter((n) => n.tag !== 'startEvent')]) if (!state.has(r.id)) dfs(r.id);
    const goto = (id, ind) => { const n = nodes.get(id); put(ind, `continue at ${nameOf(n)}`, id); breaks.push(back.has(id) ? 'goes back to an earlier step in a way "repeat" can\'t say' : 'joins another path in the middle'); };
    // where ways that part come together again: the nearest step that all of them pass, or end before
    const meet = (heads, stop, avoid) => {
      const block = new Set([...avoid, ...done]); if (stop) block.delete(stop);
      const all = heads.map((h) => reach(h, block)), count = new Map(); all.forEach((a) => a.forEach((x) => count.set(x, (count.get(x) ?? 0) + 1)));
      const shared = [...count].filter(([, n]) => n > 1).map(([x]) => x); if (!shared.length) return stop && all.some((a) => a.has(stop)) ? stop : null;
      const order = [...all.flatMap((a) => [...a])], fits = shared.filter((x) => { const b = new Set([...block, x]); const r = heads.map((h) => (h === x ? new Set() : reach(h, b))); const seen = new Set(); return r.every((a) => [...a].every((y) => (y !== stop || x === stop) && !seen.has(y) && (seen.add(y), true))); });
      const dist = (x) => { let d = 0, layer = new Set(heads), seen = new Set(); while (layer.size) { if (layer.has(x)) return d; layer.forEach((y) => seen.add(y)); layer = new Set([...layer].flatMap(next).filter((y) => !seen.has(y) && !block.has(y))); d++; } return 1e9; };
      return (fits.length ? fits : shared).sort((a, b) => dist(a) - dist(b))[0];
    };
    const step = (n, ind, kw = '') => {
      if (n.scope) {
        if (n.tag !== 'subProcess') breaks.push(`${n.tag} is no "group"`);
        if (n.multi) { if (n.multi.standard) breaks.push('a sub-process that repeats itself'); const js = n.multi.list?.replace(/^=(js:)?/, '').replace(/^vars\./, ''); put(ind, `for each item in ${/^[A-Za-z_][\w.]*$/.test(js ?? '') ? js : 'items'}${n.multi.sequential ? ', one at a time' : ''}:`, n.id); } else put(ind, `group ${nameOf(n)}:`, n.id);
        scope(n.scope, ind + 1, nameOf(n));
      } else { if (n.multi) breaks.push('a single step that runs once for each item'); put(ind, `${kw}${nameOf(n)} [${pinOf(n)}]`, n.id); }
    };
    function seq(id, ind, stop, avoid) {
      let wrote = 0;
      while (id != null && id !== stop) {
        const n = nodes.get(id);
        if (done.has(id) || avoid.has(id)) { goto(id, ind); return; }
        // "repeat": the way back leaves one decision and brings nothing with it
        const tails = [...(back.get(id) ?? [])].filter((t) => !done.has(t));
        if (tails.length && !n.repeating) {
          const direct = tails.length === 1 && nodes.get(tails[0]).tag === 'exclusiveGateway' && outs.get(tails[0]).length === 2 ? tails[0] : null;
          if (direct && direct !== id) {
            n.repeating = true; const exit = outs.get(direct).find((f) => f.to !== id), again = outs.get(direct).find((f) => f.to === id);
            const inside = reach(id, new Set([direct, ...avoid, ...done, ...(stop ? [stop] : [])]));
            if (!inside.has(exit.to)) {
              put(ind, 'repeat:'); seq(id, ind + 1, direct, new Set([...avoid, exit.to, ...(stop ? [stop] : [])])); done.add(direct);
              put(ind, says(exit.cond || exit.name ? exit : { ...exit, name: `not ${again.name || 'again'}` }, 0).replace(/^if /, 'until '), `${direct}|${exit.id}`); wrote++; id = exit.to; continue;
            }
          }
        }
        done.add(id); wrote++;
        const o = outs.get(id), hs = hung.get(id) ?? [];
        if (isGate(n) && o.length <= 1) { if (n.tag !== 'exclusiveGateway') { n.lone = true; put(ind, `${nameOf(n)} [${pinOf(n)}]`, id); breaks.push(`a ${n.tag.replace('Gateway', '')} join with no split to it`); } if (!o.length) { put(ind, `${nameOf(n)} [${pinOf(n)}]`, id); put(ind, 'nothing follows'); return; } id = o[0].to; continue; }
        if (!isGate(n)) {
          if (n.tag === 'endEvent') { put(ind, `end: ${nameOf(n)} [${pinOf(n)}]`, id); return; }
          step(n, ind);
          const main = o.length === 1 ? o[0].to : null, after = main && pure(main) && nodes.get(main).tag === 'exclusiveGateway' ? main : main ?? (o.length ? null : stop);
          const beyond = main ? reach(main, new Set(done)) : new Set(); if (after) beyond.delete(after);
          for (const b of hs) {
            done.add(b.id); const k = b.defs[0], nm = nameOf(b);
            put(ind + 1, `on ${k === 'ErrorEventDefinition' ? `error ${b.name}`.trim() : k === 'TimerEventDefinition' ? `${b.cancel ? 'timeout ' : ''}${nm}` : `message ${nm}`}${b.cancel ? '' : ', meanwhile'}:`, `${b.id}|${k ?? ''}`);
            if (k && !/^(Error|Timer|Message)/.test(k)) breaks.push(`an "on" for ${k.replace('EventDefinition', '').toLowerCase()}`);
            const bo = outs.get(b.id); if (bo.length > 1) breaks.push('several ways out of a handler');
            if (!b.cancel && after && bo[0] && reach(bo[0].to, new Set(done)).has(after)) breaks.push('what runs meanwhile joins the main path');
            const at = out.length; if (!bo[0]) put(ind + 2, 'nothing follows'); else seq(bo[0].to, ind + 2, after ?? undefined, new Set([...avoid, ...beyond, ...(stop && stop !== after ? [stop] : [])]));
            if (bo[0] && out.length === at) put(ind + 2, 'nothing here');
          }
          if (!o.length) { if (stop == null || true) { put(ind, `end: nothing follows`); } return; }
          if (o.length === 1) { if (o[0].cond) breaks.push('a condition on the only way out'); id = o[0].to; continue; }
        }
        // the ways part here
        const kind = isGate(n) ? n.tag : o.some((f) => f.cond) ? 'inclusiveGateway' : 'parallelGateway', virtual = !isGate(n);
        if (virtual) breaks.push('several ways out of a step, with no gateway');
        const join = meet(o.map((f) => f.to), stop, avoid), late = join ? reach(join, new Set(done)) : new Set(); late.delete(join);
        const inner = new Set([...avoid, ...late, ...(stop && stop !== join ? [stop] : [])]), ref = `${virtual ? `${id}+` : id}`;
        const joins = join && isGate(nodes.get(join)) ? nodes.get(join).tag : null;
        if (kind === 'parallelGateway') {
          if (join && join !== stop && joins !== 'parallelGateway') breaks.push('parallel paths come together without waiting for each other');
          const waits = joins === 'parallelGateway' && pure(join) && join !== stop;
          put(ind, 'in parallel:', ref + (waits ? `>${join}` : ''));
          for (const f of o) { put(ind + 1, 'branch:', f.id); const at = out.length; seq(f.to, ind + 2, join ?? undefined, inner); if (out.length === at) put(ind + 2, 'nothing here'); }
          if (waits) { done.add(join); id = outs.get(join)[0]?.to; if (!id) { put(ind, 'nothing follows'); return; } continue; }
        } else if (kind === 'eventBasedGateway') {
          put(ind, 'wait for first of:', ref);
          for (const f of o) { const e = nodes.get(f.to); done.add(e.id); put(ind + 1, `on ${nameOf(e)} [${pinOf(e)}]:`, e.id); const eo = outs.get(e.id); if (eo[0]) seq(eo[0].to, ind + 2, join ?? undefined, inner); }
        } else {
          if (kind === 'complexGateway') breaks.push('a complex gateway');
          const any = kind === 'inclusiveGateway', waits = any && joins === 'inclusiveGateway' && pure(join) && join !== stop, d = o.find((f) => f.id === n.default), rows = [...o.filter((f) => f !== d), ...(d ? [d] : [])];
          if (any && joins && joins !== 'inclusiveGateway') breaks.push('"any of" paths come together without waiting for each other');
          if (!any && (joins === 'parallelGateway' || (joins === 'inclusiveGateway' && pure(join)))) { if (join !== stop) breaks.push('the ways of a decision meet at a join that waits for all of them'); }
          if (any) put(ind, 'any of:', ref + (waits ? `>${join}` : ''));
          rows.forEach((f, i) => { put(ind + (any ? 1 : 0), `${says(asks(n, f, i), i, f === d || (!any && !d && i && i === rows.length - 1 && !f.cond && !f.name)).replace(/^if/, i && !any ? 'else if' : 'if')}:`, any ? f.id : i ? f.id : `${ref}|${f.id}`); const at = out.length; seq(f.to, ind + (any ? 2 : 1), join ?? undefined, inner); if (out.length === at) put(ind + (any ? 2 : 1), 'nothing here'); });
          if (waits) { done.add(join); id = outs.get(join)[0]?.to; if (!id) { put(ind, 'nothing follows'); return; } continue; }
        }
        if (!join) return;
        id = join;
      }
    }
    const starts = roots.filter((n) => n.tag === 'startEvent'), first = !s.inner;
    if (ind === 0) {
      if (!starts.length) { breaks.push('no start event'); put(0, 'when it starts [bpmn:StartEvent]:', 'none'); }
      const groups = new Map(); for (const n of starts) { const t = outs.get(n.id).map((f) => f.to).join('+'); (groups.get(t) ?? groups.set(t, []).get(t)).push(n); }
      for (const g of groups.values()) { for (const n of g) { done.add(n.id); put(0, `when ${nameOf(n)} [${pinOf(n)}]:`, n.id); } const o = outs.get(g[0].id); if (o.length > 1) breaks.push('several ways out of a start'); if (o.length) seq(o[0].to, 1, undefined, new Set()); else put(1, 'nothing follows'); }
      if (!starts.length) { const r = roots[0] ?? [...nodes.values()].find((n) => n.tag !== 'boundaryEvent'); if (r) seq(r.id, 1, undefined, new Set()); }
    } else {
      if (starts.length > 1) breaks.push('a sub-process with several starts');
      s.start = starts[0]?.id; const f = starts[0] ? (done.add(starts[0].id), outs.get(starts[0].id)[0]?.to) : (roots[0]?.id);
      if (!starts.length) breaks.push('a sub-process with no start event');
      if (f) seq(f, ind, undefined, new Set()); else put(ind, 'nothing here');
    }
    for (const n of nodes.values()) if (n.triggered) {
      done.add(n.id); const st = [...n.scope.nodes.values()].find((x) => x.tag === 'startEvent'), k = st?.defs[0], nm = nameOf(st?.name ? st : n);
      if (k && !/^(Error|Timer|Message)/.test(k)) breaks.push(`an "on" for ${k.replace('EventDefinition', '').toLowerCase()}`);
      put(ind, `on ${k === 'ErrorEventDefinition' ? 'error' : k === 'TimerEventDefinition' ? nm : `message ${nm}`} anywhere${st?.stops === false ? ', meanwhile' : ''}:`, n.id); scope(n.scope, ind + 1, nm);
    }
    const left = [...nodes.keys()].filter((k) => !done.has(k)); if (left.length) { breaks.push('steps nothing leads to'); s.left = left; }
  }
  scope(p, 0);
  return { text: out.join('\n') + '\n', breaks };
}
