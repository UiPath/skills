// Runs a process on paper: every script, expression, branch, loop and error handler in the file, with the steps that
// leave the process (robots, people, connectors) answered by the caller. See process_run.py. Reads { process, errors,
// inputs, steps, fire } on stdin and prints { ends, outputs, visited, vars } or { failed }.
'use strict';
const { process: root, errors, inputs, steps, fire } = JSON.parse(require('fs').readFileSync(0, 'utf8'));
const MAX_MOVES = 5000;
// what this runner has and the engine's script sandbox (Jint) does not: a script that uses one fails there, so it fails here
const NOT_IN_ENGINE = ['require', 'module', 'process', 'global', 'globalThis', 'Buffer', 'console', 'fetch', 'XMLHttpRequest', 'WebSocket', 'window', 'document',
  'navigator', 'crypto', 'performance', 'setTimeout', 'setInterval', 'setImmediate', 'queueMicrotask', 'structuredClone', 'URL', 'URLSearchParams', 'TextEncoder', 'TextDecoder'];
const vars = {}, ends = [], visited = [], did = [], sentBy = {};
let moves = 0;

class Fault extends Error { constructor(code, message) { super(message || code); this.code = code; } }
const fault = (code, message) => { throw new Fault(code, message); };
const broken = (message) => { const e = new Error(message); e.broken = true; throw e; };

const kids = (n, ...names) => n.children.filter((c) => names.includes(c.tag));
const payloads = (n) => kids(n, 'extensionElements').flatMap((x) => kids(x, 'activity', 'event', 'mapping'));
const label = (n) => (n.attrs.name || n.attrs.id || n.tag).replace(/\s+/g, ' ');
const has = (n, def) => kids(n, def).length > 0;

function evaluate(code, scope, what) {
  const names = Object.keys(scope).filter((k) => /^[A-Za-z_$][\w$]*$/.test(k));
  try { return new Function(...names, `return (${code}\n);`)(...names.map((k) => scope[k])); }
  catch (e) { if (e instanceof Fault) throw e; return broken(`${what}: ${code.trim().slice(0, 160)} fails: ${e.message}`); }
}
function value(raw, scope, what) {
  const text = String(raw ?? '').trim();
  if (text.startsWith('=js:')) return evaluate(text.slice(4), scope, what);
  if (text.startsWith('=')) return evaluate(text.slice(1), scope, what);
  return text;
}
function body(raw, scope, what) {
  const fill = (x) => typeof x === 'string' ? value(x, scope, what) : Array.isArray(x) ? x.map(fill)
    : x && typeof x === 'object' ? Object.fromEntries(Object.entries(x).map(([k, v]) => [k, fill(v)])) : x;
  const text = String(raw ?? '').trim();
  if (/^[[{]/.test(text)) { let parsed; try { parsed = JSON.parse(text); } catch (e) { broken(`${what}: its JSON does not parse: ${e.message}`); } return fill(parsed); }
  return value(text, scope, what);
}
const contents = (row) => row.text || row.attrs.value || '';

function apply(node, scope) {
  for (const p of payloads(node)) for (const out of kids(p, 'output')) {
    const to = out.attrs.var;
    if (!to || !out.attrs.source) continue;
    vars[to] = value(out.attrs.source, scope, `"${label(node)}"`);
  }
}
const base = (at) => ({ vars, iterator: at.iterator, metadata: {}, Error: at.error, bindings: {}, undefined: undefined });

function script(node, at) {
  const code = kids(node, 'script').map((s) => s.text).join('\n');
  if (!code.trim()) {
    // one the request leaves open can be answered like any other open step
    if (steps.some(([about]) => new RegExp(about, 'i').test(label(node)))) return outside(node, at);
    broken(`"${label(node)}" has no script`);
  }
  const row = payloads(node).flatMap((p) => kids(p, 'input')).find((r) => r.attrs.target === 'bodyField' || r.attrs.name === 'args');
  let seen = { vars, iterator: at.iterator, metadata: {} };
  if (row) {
    // a script sees only what is passed to it
    const given = body(contents(row), base(at), `"${label(node)}"`);
    seen = { args: given, iterator: {} };
    for (const [k, v] of Object.entries(given ?? {})) {
      const loop = /^iterator\[["']?(.+?)["']?\]$/.exec(k);
      if (loop) seen.iterator[loop[1]] = v; else seen[k] = v;
    }
  }
  const names = Object.keys(seen).filter((k) => /^[A-Za-z_$][\w$]*$/.test(k));
  const absent = NOT_IN_ENGINE.filter((k) => !names.includes(k));
  let response;
  try { response = new Function(...names, ...absent, code)(...names.map((k) => seen[k])); }
  catch (e) { fault('SCRIPT_ERROR', `"${label(node)}": ${e.message}`); }
  apply(node, { ...base(at), result: { response }, Error: undefined });
}

// a person may leave every field of a form empty
function empty(node) {
  const form = payloads(node).flatMap((p) => [p, ...kids(p, 'context')]).flatMap((p) => kids(p, 'input')).find((r) => r.attrs.name === '__hitlFormSchema');
  let fields; try { fields = JSON.parse(contents(form ?? { attrs: {} })).fields ?? []; } catch { fields = []; }
  return Object.fromEntries(fields.filter((f) => /^(output|inOut)$/i.test(f.direction)).map((f) => [f.id, f.type === 'boolean' ? false : /^(number|integer)$/.test(f.type) ? null : '']));
}

// a web request or connector gives a `response`, a robot or person doesn't; with no answer from the caller it's an empty one
const calls = (node) => payloads(node).flatMap((p) => kids(p, 'type')).some((x) => /^Intsvc\./.test(x.attrs.value ?? ''));
const nothingBack = () => ({ response: { code: 200, headers: {}, body: {} } });

function outside(node, at) {
  const rows = payloads(node).filter((p) => p.tag !== 'mapping').flatMap((p) => kids(p, 'input'));
  const sent = Object.fromEntries(rows.map((r) => { let v; try { v = body(contents(r), base(at), label(node)); } catch { v = undefined; } return [r.attrs.name, v]; }));
  (sentBy[label(node)] ??= []).push(sent);
  const answer = steps.find(([about]) => new RegExp(about, 'i').test(label(node)));
  let result = answer ? evaluate(answer[1], { ...base(at), sent, fail: fault }, `the answer for "${label(node)}"`) : calls(node) ? nothingBack() : {};
  if (node.tag === 'userTask' && result && typeof result === 'object') result = { ...empty(node), ...result };
  apply(node, { ...base(at), ...(result && typeof result === 'object' ? result : {}), result, Error: undefined });
}

const codeOf = (event) => { const ref = kids(event, 'errorEventDefinition')[0]?.attrs.errorRef; return ref ? errors[ref] ?? '' : ''; };
const catches = (event, e) => { const code = codeOf(event); return !code || code === e.code; };
const best = (events, e) => events.find((x) => codeOf(x) && codeOf(x) === e.code) ?? events.find((x) => !codeOf(x));

function scope(container, at) {
  const nodes = Object.fromEntries(container.children.filter((c) => c.attrs.id && c.tag !== 'sequenceFlow').map((c) => [c.attrs.id, c]));
  const flows = kids(container, 'sequenceFlow'), out = (n) => flows.filter((f) => f.attrs.sourceRef === n.attrs.id), into = (n) => flows.filter((f) => f.attrs.targetRef === n.attrs.id);
  const attached = (n) => kids(container, 'boundaryEvent').filter((b) => b.attrs.attachedToRef === n.attrs.id);
  const nets = kids(container, 'subProcess').filter((s) => s.attrs.triggeredByEvent === 'true');
  const queue = [], waiting = new Map();
  const reaches = (from, to, seen = new Set()) => { for (const f of flows.filter((x) => x.attrs.sourceRef === from)) { const t = f.attrs.targetRef; if (t === to) return true; if (!seen.has(t)) { seen.add(t); if (reaches(t, to, seen)) return true; } } return false; };
  const go = (fs) => { for (const f of fs) { const to = nodes[f.attrs.targetRef]; if (!to) broken(`flow ${f.attrs.id} leads nowhere`); queue.push(to); } };
  const leave = (n) => {
    const fs = out(n), test = (f) => { const c = kids(f, 'conditionExpression')[0]; return c && String(c.text).trim() ? !!value(c.text, base(at), `the condition "${f.attrs.name || f.attrs.id}"`) : null; };
    if (n.tag === 'exclusiveGateway' || n.tag === 'inclusiveGateway') {
      if (fs.length < 2) return go(fs);
      const other = fs.filter((f) => f.attrs.id !== n.attrs.default), fallback = fs.filter((f) => f.attrs.id === n.attrs.default);
      const open = n.tag === 'exclusiveGateway' ? other.filter((f, i) => other.findIndex((g) => test(g) !== false) === i) : other.filter((f) => test(f) !== false);
      if (!open.length && !fallback.length) broken(`"${label(n)}" has no path that applies, so the run stops there`);
      return go(open.length ? open : fallback);
    }
    if (n.tag === 'eventBasedGateway') {
      const first = fs.find((f) => fire.some((x) => new RegExp(x, 'i').test(label(nodes[f.attrs.targetRef])))) ?? fs[0];
      return go([first]);
    }
    return go(fs.filter((f) => test(f) !== false));
  };
  const handle = (n, e) => {
    if (!(e instanceof Fault)) throw e;
    const renamed = n && kids(n, 'extensionElements').flatMap((x) => kids(x, 'errorMapping')).flatMap((m) => kids(m, 'error'))
      .find((m) => value(m.attrs.condition, { ...base(at), vars: { ...vars, Error: { code: e.code, message: e.message } } }, `the error condition of "${label(n)}"`));
    if (renamed && errors[renamed.attrs.errorRef]) e.code = errors[renamed.attrs.errorRef];
    at.error = { code: e.code, message: e.message, detail: e.message, category: 'System', status: 500, element: n?.attrs.id };
    const own = n && best(attached(n).filter((b) => has(b, 'errorEventDefinition') && catches(b, e)), e);
    if (own) { visited.push(label(own)); apply(own, base(at)); return go(out(own)); }
    const net = nets.find((s) => kids(s, 'startEvent').some((x) => has(x, 'errorEventDefinition') && catches(x, e)));
    if (net) { queue.length = 0; waiting.clear(); visited.push(label(net)); return scope(net, at); }
    throw e;
  };
  const once = (n) => {
    if (++moves > MAX_MOVES) broken('the run does not end');
    visited.push(label(n));
    switch (n.tag) {
      // a handler for a whole scope gets the error as text, a handler on a step gets the error itself
      case 'startEvent': apply(n, { ...base(at), ...(container.attrs.triggeredByEvent === 'true' && at.error ? { Error: JSON.stringify(at.error) } : {}) }); return leave(n);
      case 'endEvent': case 'intermediateThrowEvent': {
        apply(n, base(at));
        if (n.tag === 'intermediateThrowEvent') return leave(n);
        if (container === root || container.attrs.triggeredByEvent === 'true') ends.push(label(n));
        if (has(n, 'errorEventDefinition')) fault(codeOf(n) || 'ERROR', label(n));
        if (has(n, 'terminateEventDefinition')) { queue.length = 0; waiting.clear(); }
        return undefined;
      }
      case 'parallelGateway': case 'inclusiveGateway': case 'exclusiveGateway': case 'eventBasedGateway': return leave(n);
      case 'intermediateCatchEvent': did.push(label(n)); outside(n, at); return leave(n);
      default: {
        const early = attached(n).filter((b) => !has(b, 'errorEventDefinition') && fire.some((x) => new RegExp(x, 'i').test(label(b))));
        for (const b of early) { visited.push(label(b)); apply(b, base(at)); go(out(b)); }
        if (early.some((b) => b.attrs.cancelActivity !== 'false')) return undefined;
        did.push(label(n));
        each(n, at);
        return leave(n);
      }
    }
  };
  const start = kids(container, 'startEvent').find((s) => container.attrs.triggeredByEvent === 'true' || !has(s, 'errorEventDefinition'));
  if (!start) broken(`"${label(container)}" has no start`);
  queue.push(start);
  for (;;) {
    while (queue.length) {
      const n = queue.shift();
      if ((n.tag === 'parallelGateway' || n.tag === 'inclusiveGateway') && into(n).length > 1) { waiting.set(n.attrs.id, (waiting.get(n.attrs.id) ?? 0) + 1); continue; }
      try { once(n); } catch (e) { handle(n, e); }
    }
    // a join goes on once nothing that is still running can reach it
    const ready = [...waiting.keys()].find((id) => ![...waiting.keys()].some((other) => other !== id && reaches(other, id)));
    if (!ready) return;
    const n = nodes[ready], came = waiting.get(ready);
    waiting.delete(ready);
    if (n.tag === 'parallelGateway' && came < into(n).length) broken(`"${label(n)}" waits forever: ${came} of ${into(n).length} paths arrive`);
    once(n);
  }
}

function work(node, at) {
  if (node.tag === 'subProcess') { scope(node, { ...at }); return apply(node, base(at)); }
  if (node.tag === 'scriptTask') return script(node, at);
  return node.tag === 'task' ? apply(node, base(at)) : outside(node, at);
}

function each(node, at) {
  const loop = kids(node, 'multiInstanceLoopCharacteristics')[0];
  if (!loop) return work(node, at);
  const how = kids(loop, 'extensionElements').flatMap((x) => kids(x, 'loopCharacteristics'))[0]?.attrs ?? {};
  let items = value(how.inputCollection, base(at), `the list of "${label(node)}"`);
  if (typeof items === 'string') { try { items = JSON.parse(items); } catch {} }
  if (!Array.isArray(items)) broken(`"${label(node)}" has no list to go through`);
  const key = /^iterator\[["']?(.+?)["']?\]$/.exec(how.inputElement ?? '')?.[1] ?? how.inputElement ?? '0';
  // the engine counts from 1; a looped task reads iterator.item, a looped sub-process iterator[0].item
  items.forEach((item, i) => {
    const now = { item, loopCounter: i + 1 };
    work(node, { ...at, iterator: { ...at.iterator, ...(node.tag === 'subProcess' ? {} : now), [key]: now } });
  });
}

const plain = (s) => String(s).toLowerCase().replace(/[^a-z0-9]/g, '');
const declared = kids(root, 'extensionElements').flatMap((x) => kids(x, 'variables')).flatMap((x) => x.children);
const answer = (() => {
  try {
    for (const [name, v] of Object.entries(inputs)) {
      const to = declared.find((d) => d.tag === 'input' && [d.attrs.name, d.attrs.id].some((x) => plain(x) === plain(name)));
      if (!to) broken(`the process takes no input called ${name}: it takes ${declared.filter((d) => d.tag === 'input').map((d) => d.attrs.name).join(', ') || 'none'}`);
      vars[to.attrs.id] = v;
    }
    scope(root, { iterator: {}, error: undefined });
  } catch (e) { return { failed: e.broken ? e.message : `ended by an error nothing catches: ${e.code ?? ''} ${e.message}`, ends, visited, did, sent: sentBy, vars }; }
  return { ends, visited, did, sent: sentBy, vars, outputs: Object.fromEntries(declared.filter((d) => d.tag === 'output').map((d) => [d.attrs.name, vars[d.attrs.id]])) };
})();
process.stdout.write(JSON.stringify(answer, (k, v) => (v === undefined ? null : v)));
