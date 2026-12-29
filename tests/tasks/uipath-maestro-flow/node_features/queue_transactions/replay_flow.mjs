// Replay a .flow without the platform: follow it from its trigger once per set
// of inputs, evaluating its own expressions, and report what each action got.
//
//   node replay_flow.mjs < {"flow": {...}, "scenarios": [{"inputs": {...}, "outputs": {"<node type>": <value>}}]}
//
// Prints one trace per scenario: {"steps": [{"id", "type", "inputs"}], "returned": {...} | null, "error"?: "..."}.
// `outputs` stubs what an action returns. Steps are assumed to succeed, so error
// branches are not followed. Anything this does not know how to follow is an
// error rather than a guess.
import { readFileSync } from 'node:fs';

const MAX_STEPS = 100;
const ACTION = 'core.action.queue.';
const TRANSFORMS = ['core.action.transform', 'core.action.transform.filter'];

function evaluate(value, $vars) {
  if (typeof value === 'string') {
    return value.startsWith('=js:') ? run(`return (${value.slice(4)});`, $vars) : value;
  }
  if (Array.isArray(value)) return value.map((item) => evaluate(item, $vars));
  if (value === null || typeof value !== 'object') return value;
  if (value.type === 'jsExpression') return run(`return (${value.expression});`, $vars);
  if (value.type === 'literal') return value.expression;
  return Object.fromEntries(Object.entries(value).map(([key, item]) => [key, evaluate(item, $vars)]));
}

const run = (body, $vars) => new Function('$vars', body)(structuredClone($vars));
const test = (expression, $vars) => run(`return (${String(expression).replace(/^=(js:)?/, '')});`, $vars);

const read = (value, path) => path.split('.').reduce((at, key) => at?.[key], value);

// As the platform does it: a rule's value is literal, and a field the item lacks equals nothing.
function matches(item, { field, condition, value }) {
  if (!['equals', 'not_equals'].includes(condition)) throw new Error(`cannot follow '${condition}' on ${field}`);
  if (value === undefined || value === null) throw new Error(`the rule on ${field} has no value`);
  const actual = read(item, field.trim());
  if (actual !== undefined && actual !== null && typeof actual !== typeof value) {
    throw new Error(`the rule on ${field} compares a ${typeof actual} with a ${typeof value}`);
  }
  return (actual === value) === (condition === 'equals');
}

function transform({ collection, operations }, $vars) {
  // The platform looks the collection up as a path. It does not evaluate it.
  if (!/^\$vars(\.\w+)+$/.test(collection)) throw new Error(`collection is not a plain path: ${collection}`);
  return operations.reduce((items, { type, config }) => {
    if (type !== 'filter') throw new Error(`cannot follow a ${type} operation`);
    if (!config.filters?.length) throw new Error('the filter has no rules');
    const every = config.operation !== 'or';
    return items.filter((item) => {
      const results = config.filters.map((rule) => matches(item, rule));
      return every ? results.every(Boolean) : results.some(Boolean);
    });
  }, read({ $vars }, collection) ?? []);
}

function follow(flow, node, port) {
  const edges = flow.edges.filter(
    (e) => e.sourceNodeId === node.id && (port ? e.sourcePort === port : e.sourcePort !== 'error'),
  );
  if (edges.length > 1) throw new Error(`${node.id} starts parallel branches, which this check cannot follow`);
  return edges.length ? flow.nodes.find((n) => n.id === edges[0].targetNodeId) : undefined;
}

function replay(flow, { inputs, outputs }) {
  const trace = { steps: [], returned: null };
  const triggers = flow.nodes.filter((n) => n.type.startsWith('core.trigger.'));
  if (triggers.length !== 1) throw new Error(`expected one trigger, found ${triggers.length}`);
  // The platform declares every variable up front: one that was never set reads as its default or
  // null, and so does a step that never ran. A trigger's arguments are read from its output instead.
  const globals = (flow.variables?.globals ?? []).filter((g) => !g.triggerNodeId);
  const $vars = Object.fromEntries([
    ...globals.map((g) => [g.id, g.defaultValue ?? null]),
    ...flow.nodes.map((n) => [n.id, { output: null, error: null }]),
  ]);
  let node = triggers[0];

  for (let count = 0; node; count += 1) {
    if (count === MAX_STEPS) throw new Error(`the flow loops: still running after ${MAX_STEPS} steps`);
    const given = node.inputs ?? {};
    let port;
    if (node === triggers[0]) {
      $vars[node.id] = { output: inputs };
    } else if (node.type.startsWith(ACTION)) {
      trace.steps.push({ id: node.id, type: node.type, inputs: evaluate(given, $vars) });
      $vars[node.id] = { output: outputs[node.type] };
    } else if (node.type === 'core.action.script') {
      $vars[node.id] = { output: run(given.script, $vars) };
    } else if (TRANSFORMS.includes(node.type)) {
      $vars[node.id] = { output: transform(given, $vars) };
    } else if (node.type === 'core.logic.switch') {
      const match = (given.cases ?? []).find((c) => test(c.expression, $vars));
      port = match ? `case-${match.id}` : 'default';
    } else if (node.type === 'core.logic.decision') {
      port = test(given.expression, $vars) ? 'true' : 'false';
    } else if (node.type === 'core.control.end') {
      const sources = Object.entries(node.outputs ?? {}).map(([name, output]) => [name, output?.source]);
      trace.returned = evaluate(Object.fromEntries(sources), $vars);
      return trace;
    } else if (node.type === 'core.logic.terminate') {
      return trace;
    } else {
      throw new Error(`cannot follow ${node.type} (${node.id})`);
    }
    for (const update of flow.variables?.variableUpdates?.[node.id] ?? []) {
      $vars[update.variableId] = evaluate(update.expression, $vars);
    }
    node = follow(flow, node, port);
  }
  return trace;
}

const { flow, scenarios } = JSON.parse(readFileSync(0, 'utf8'));
const traces = scenarios.map((scenario) => {
  try {
    return replay(flow, scenario);
  } catch (error) {
    return { steps: [], returned: null, error: error.message };
  }
});
process.stdout.write(JSON.stringify(traces));
