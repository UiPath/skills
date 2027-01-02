// Builder-SDK source for one registry element at one place in the process.
// `e` is a registry entry and `t` the one of its targets (placements) used here: its BPMN element and event definition
// decide what is written. Every writer returns null when the builder SDK has no way to write the element there.
// Every string goes through JSON.stringify.
const q = JSON.stringify;
const xml = (el) => el.replace(/^bpmn:(.)/, (_, c) => 'bpmn:' + c.toLowerCase());
// how the builder takes a timer: a duration, or { date } or { cycle }
const due = (t) => (t?.date ? { date: t.date } : (t ?? 'P1D'));
const EV = {
  'bpmn:TimerEventDefinition': 'timer',
  'bpmn:MessageEventDefinition': 'message',
  'bpmn:ErrorEventDefinition': 'error',
  'bpmn:TerminateEventDefinition': 'terminate',
};
const PLAIN = new Set([
  'bpmn:Task',
  'bpmn:UserTask',
  'bpmn:ServiceTask',
  'bpmn:SendTask',
  'bpmn:ReceiveTask',
  'bpmn:ManualTask',
  'bpmn:BusinessRuleTask',
]);
export const UNBOUND = 'UNBOUND';

// Action types the builder SDK writes with no resource bound and `check` and `validate` accept.
// Every other action type is written as a plain task of its BPMN shape, tagged `unboundType: <type>`, which connecting reads to
// bind it; a typed node with no resource fails `check` or `validate` for those types.
const NATIVE = new Set([
  'Intsvc.UnifiedHttpRequest',
  'Intsvc.AsyncExecution',
  'Intsvc.AsyncWorkflowExecution',
  'Orchestrator.ExecuteApiWorkflowAsync',
  'Orchestrator.ExecuteFunctionAsync',
  'Orchestrator.CreateQueueItem',
  'Orchestrator.CreateAndWaitForQueueItem',
  'Orchestrator.GetTransactionItem',
  'Orchestrator.GetQueueItems',
  'Queue.WaitForEvent',
  'Orchestrator.StartAgenticProcess',
  'Orchestrator.StartAgenticProcessAsync',
  'Orchestrator.StartCaseMgmtProcess',
  'Orchestrator.StartCaseMgmtProcessAsync',
  'Orchestrator.StartFlowProcess',
  'Orchestrator.StartFlowProcessAsync',
]);
// The plain task that stands for an unbound action, by the element the action is written on.
const STAND_IN = {
  'bpmn:IntermediateThrowEvent': 'bpmn:SendTask',
  'bpmn:IntermediateCatchEvent': 'bpmn:ReceiveTask',
  'bpmn:EndEvent': 'bpmn:SendTask',
  'bpmn:BoundaryEvent': 'bpmn:ReceiveTask',
  'bpmn:StartEvent': 'bpmn:ReceiveTask',
};
const standIn = (t) => (PLAIN.has(t.element) ? t.element : (STAND_IN[t.element] ?? 'bpmn:Task'));
// An unbound action: its own BPMN shape, with the type where connecting reads it.
const unbound = (e, t, { id, name, pad = '  ' }) =>
  `${pad}.plainTask(${q(id)}, { name: ${q(name)}, element: ${q(xml(standIn(t)))}, tags: { unboundType: ${q(e.variantOf ?? e.id)} } })`;
// True when the step is written as a plain task standing for an unbound action.
export const isUnbound = (e, t, at = 'step') => e.kind === 'action' && ((at === 'end' && !isSend(e)) || !native(e, t));
const isSend = (e) => (e.variantOf ?? e.id) === 'Maestro.SendMessageEvent';
const native = (e, t) =>
  [
    'Actions.HITL',
    'Orchestrator.StartJob',
    'Orchestrator.StartAgentJob',
    'BPMN.ScriptTask',
    'Maestro.ReceiveMessageEvent',
    'Maestro.SendMessageEvent',
  ].includes(e.variantOf ?? e.id) || NATIVE.has(e.id);

// What an internal message holds, as Studio Web writes it.
const MESSAGE_SCHEMA = JSON.stringify({
  $schema: 'http://json-schema.org/draft-07/schema#',
  type: 'object',
  properties: {
    Reference: { type: 'string', title: 'Reference' },
    SpecificContent: { type: 'object', title: 'Item information' },
    TimeToLive: { type: 'duration', title: 'Time to live' },
  },
  required: ['Reference', 'name'],
});
// A step: a task, a sub-process, or an intermediate event on the main path. o: { id, name, pad, outcomes, outcomeVar, timer, message, given, keeps, reference, outputVar }.
// `given` is what the outline gives a step whose resource is still open, and `keeps` where its results go, as source text; `takesGiven`
// says which steps have a place for them.
export const takesGiven = (e) =>
  /^Orchestrator\.(Start\w+|Execute\w+|CreateQueueItem|CreateAndWaitForQueueItem)$/.test(e.variantOf ?? e.id) &&
  (NATIVE.has(e.id) || ['Orchestrator.StartJob', 'Orchestrator.StartAgentJob'].includes(e.variantOf ?? e.id));
export function stepLine(e, t, o) {
  const { id, name, pad = '  ' } = o,
    i = q(id),
    n = `name: ${q(name)}`,
    kept = (o.keeps ?? []).map((x) => `, ${x}`).join('');
  if (e.kind === 'action') {
    switch (e.variantOf ?? e.id) {
      case 'Orchestrator.StartAgentJob':
        return `${pad}.startAgent(${i}, { ${n}, process: ${q(UNBOUND)}, folder: 'Shared'${o.given ? `, input: ${o.given}` : ''}${kept} })`;
      case 'Orchestrator.StartJob':
        return `${pad}.startProcess(${i}, { ${n}, process: ${q(UNBOUND)}, folder: 'Shared'${o.given ? `, input: ${o.given}` : ''}${kept} })`;
      // the quick form is complete as written; the action-app variant keeps its type for connecting, which binds an app
      case 'Actions.HITL': {
        const up = { ...(o.outcomeVar && o.shared ? { [o.outcomeVar]: '=Action' } : {}), ...o.form?.updates },
          rows = (m) =>
            Object.entries(m)
              .map(([k, x]) => `${q(k)}: ${q(x)}`)
              .join(', ');
        return `${pad}.humanTask(${i}, { ${n}, form: { fields: ${q(o.form?.fields ?? [])}, outcomes: ${q(o.outcomes ?? ['Done'])} }${o.outcomeVar && !o.shared ? `, outputs: { ${q(o.outcomeVar)}: "=Action" }` : ''}${Object.keys(up).length ? `, updates: { ${rows(up)} }` : ''}${e.variantOf ? '' : `, tags: { unboundType: ${q(e.id)} }`} })`;
      }
      case 'BPMN.ScriptTask':
        return `${pad}.scriptTask(${i}, { ${n}, script: '' })`;
      case 'Maestro.ReceiveMessageEvent':
        return `${pad}.receiveMessage(${i}, { ${n}, message: ${q(o.message ?? name)}, reference: ${q(o.reference ?? '')}${o.outputVar ? `, outputVar: ${q(o.outputVar)}` : ''} })`;
      // the engine sends nothing without a reference, and `validate` refuses it, so until there is one the event is a plain one
      case 'Maestro.SendMessageEvent':
        return o.reference
          ? `${pad}.activity(${i}, ${q(e.id)}, { ${n}, context: { name: ${q(o.message ?? name)}, inputSchema: ${q(MESSAGE_SCHEMA)} }, inputs: { Reference: ${q(o.reference)}, SpecificContent: ${o.given ?? '{}'} } })`
          : `${pad}.intermediateThrowEvent(${i}, { ${n}, message: ${q(o.message ?? name)} })`;
    }
    if (NATIVE.has(e.id))
      return `${pad}.activity(${i}, ${q(e.id)}, { ${n}${e.version ? `, typeVersion: ${q(e.version)}` : ''}${o.given && takesGiven(e) ? `, inputs: ${o.given}` : ''}${kept} })`;
    return unbound(e, t, o);
  }
  if (PLAIN.has(t.element)) return `${pad}.plainTask(${i}, { ${n}, element: ${q(xml(t.element))} })`;
  if (t.element === 'bpmn:ScriptTask') return `${pad}.scriptTask(${i}, { ${n}, script: '' })`;
  if (t.element === 'bpmn:SubProcess' && t.placement === 'step')
    return `${pad}.subProcess(${i}, (sp) => sp.flowMode('sequence').startEvent(${q(id + '_start')}).plainTask(${q(id + '_work')}, { name: ${q(name)} }).endEvent(${q(id + '_end')}), { ${n} })`;
  const k = EV[t.def];
  if (t.element === 'bpmn:IntermediateCatchEvent' && k === 'timer')
    return `${pad}.intermediateCatchEvent(${i}, { ${n}, timer: ${q(due(o.timer))} })`;
  if (t.element === 'bpmn:IntermediateCatchEvent' && k === 'message')
    return `${pad}.intermediateCatchEvent(${i}, { ${n}, message: ${q(o.message ?? name)} })`;
  if (t.element === 'bpmn:IntermediateThrowEvent' && k === 'message')
    return `${pad}.intermediateThrowEvent(${i}, { ${n}, message: ${q(o.message ?? name)} })`;
  if (t.element === 'bpmn:IntermediateThrowEvent' && !t.def) return `${pad}.intermediateThrowEvent(${i}, { ${n} })`;
  return null;
}
// A step whose resource, or whose own content, the outline gives. `w` is what bind.mjs found for its resource; o.give holds
// the options as source text, in order: input, outputs, updates, outputVar, script and so on.
export function connectedLine(e, w, { id, name, pad = '  ', give = [] }) {
  const type = e.variantOf ?? e.id,
    open = (method, ...more) =>
      `${pad}.${method}(${q(id)}, { name: ${q(name)}${[...more, ...give].map((x) => `, ${x}`).join('')} })`;
  if (w?.kind === 'job')
    return open(
      JOB[type][0],
      ...(w.binding
        ? [`process: ${q(`=bindings.${w.binding}`)}`, `folder: ${q(`=bindings.${w.binding}Folder`)}`]
        : [`process: ${q(w.name)}`, `folder: ${q(w.folder)}`]),
    );
  if (w?.kind === 'rule') return open('businessRule', `process: ${q(w.name)}`, `folder: ${q(w.folder)}`);
  if (w?.kind === 'queue')
    return open(
      'queueItem',
      `queue: ${q(`=bindings.${w.binding}`)}`,
      `folder: ${q(`=bindings.${w.binding}Folder`)}`,
      ...(type === 'Orchestrator.CreateAndWaitForQueueItem' ? ['wait: true'] : []),
    );
  if (w?.kind === 'connector') {
    const [inputs, ...rest] = give;
    return `${pad}.connector(${q(id)}, ${q(w.connectorKey)}, ${q(w.operation)}, ${inputs}, { name: ${q(name)}, connection: ${q(w.binding)}, folder: ${q(`${w.binding}Folder`)}${rest.map((x) => `, ${x}`).join('')} })`;
  }
  return open(
    { 'BPMN.ScriptTask': 'scriptTask', 'Intsvc.UnifiedHttpRequest': 'http', 'Actions.HITL': 'humanTask' }[type] ??
      'scriptTask',
  );
}
// How a job is started: the builder's method, and the kind of process it starts as a binding names it. An agent is named
// directly.
export const JOB = {
  'Orchestrator.StartAgentJob': ['startAgent'],
  'Orchestrator.StartJob': ['startProcess', 'Process'],
  'Orchestrator.ExecuteApiWorkflowAsync': ['executeApiWorkflow', 'Api'],
  'Orchestrator.StartAgenticProcess': ['startAgenticProcess', 'ProcessOrchestration'],
};
// True when the step runs only once connecting gives it something of the tenant's: a process, queue, rule, connection or entity.
const SELF_CONTAINED = new Set([
  'Actions.HITL',
  'BPMN.ScriptTask',
  'Intsvc.UnifiedHttpRequest',
  'Maestro.ReceiveMessageEvent',
  'Maestro.SendMessageEvent',
]);
export const needsResource = (e) => e.kind === 'action' && !SELF_CONTAINED.has(e.variantOf ?? e.id);
// What a step written complete but empty still needs before `check` passes, or null.
export const blank = (e, t) =>
  ({
    'BPMN.ScriptTask': 'no script yet',
    'Intsvc.UnifiedHttpRequest': 'no URL yet',
    'Maestro.ReceiveMessageEvent': 'no correlation reference yet',
    'Maestro.SendMessageEvent': 'no correlation reference yet',
  })[e.variantOf ?? e.id] ?? (t.element === 'bpmn:ScriptTask' ? 'no script yet' : null);
// True when the step is an activity, which may carry boundary handlers; an event may not.
export const isActivity = (e, t) =>
  e.kind === 'action'
    ? !['bpmn:IntermediateCatchEvent', 'bpmn:IntermediateThrowEvent'].includes(t.element) || isUnbound(e, t)
    : PLAIN.has(t.element) || ['bpmn:ScriptTask', 'bpmn:SubProcess'].includes(t.element);

// An event has no unbound form the SDK can tag yet, so the message it stands for says which it is. Its name is what the user sees.
const awaited = (name, e) => `${name} (${e.id})`;
// The process's start.
export function startLine(e, t, o) {
  const { id, name, pad = '  ' } = o,
    n = `name: ${q(name)}`;
  if (e.kind === 'action') return `${pad}.startEvent(${q(id)}, { ${n}, message: ${q(awaited(name, e))} })`;
  const k = EV[t.def];
  if (!t.def)
    return `${pad}.startEvent(${q(id)}, { ${n}${o.inputs?.length ? `, payload: { type: 'BPMN.Variables', outputRows: ${q(o.inputs)} }` : ''} })`;
  if (k === 'timer')
    return `${pad}.startEvent(${q(id)}, { ${n}, timer: ${o.cycle?.date ? `{ date: ${q(o.cycle.date)} }` : `{ cycle: ${q(o.cycle ?? 'R/P1D')} }`} })`;
  if (k === 'message') return `${pad}.startEvent(${q(id)}, { ${n}, message: ${q(name)} })`;
  return null;
}

// An end of a path. An action end (a connector call as the last thing) is its unbound task, then a plain end.
export function endLine(e, t, o) {
  const { id, name, pad = '  ' } = o,
    n = `name: ${q(name)}`;
  if (isSend(e)) return `${pad}.endEvent(${q(id)}, { ${n}, message: ${q(o.message ?? name)} })`;
  if (e.kind === 'action') return `${unbound(e, t, { ...o, id: id + '_send' })}\n${pad}.endEvent(${q(id)}, { ${n} })`;
  const k = EV[t.def];
  if (!t.def)
    return `${pad}.endEvent(${q(id)}, { ${n}${o.returns ? `, payload: { type: 'BPMN.Variables', outputRows: ${JSON.stringify(o.returns)} }` : ''} })`;
  if (k === 'message') return `${pad}.endEvent(${q(id)}, { ${n}, message: ${q(name)} })`;
  if (k === 'error') return `${pad}.endEvent(${q(id)}, { ${n}, error: ${q(name)} })`;
  if (k === 'terminate') return `${pad}.endEvent(${q(id)}, { ${n}, terminate: true })`;
  return null;
}

// What an event waits for, as the SDK's handler and event-sub-process options take it: { kind, value, name } or null.
// An action (a connector event, an internal message) waits as a message for now.
function waitsFor(e, t, { name, timer, code, message }) {
  if (e.kind === 'action')
    return ['bpmn:MessageEventDefinition', undefined].includes(t.def)
      ? { kind: 'message', value: e.id.startsWith('Maestro.') ? (message ?? name) : awaited(message ?? name, e) }
      : null;
  const k = EV[t.def];
  if (k === 'error') return { kind: 'error', value: code ?? true };
  if (k === 'timer') return { kind: 'timer', value: due(timer) };
  if (k === 'message') return { kind: 'message', value: message ?? name };
  return null;
}

// A boundary handler on the activity it sits under, with its path `body` ("(b) => b…"). o: { id, name, timer, code, message, interrupting }.
export function boundaryCall(e, t, o, body) {
  const w = waitsFor(e, t, o);
  if (!w) return null;
  const opts = `{ id: ${q(o.id)}, name: ${q(w.name ?? o.name)}${w.kind === 'error' ? (o.errorVar ? `, errorVar: ${q(o.errorVar)}` : '') : `, interrupting: ${o.interrupting}`} }`;
  return w.kind === 'error'
    ? `.onError(${q(w.value)}, ${opts}, ${body})`
    : w.kind === 'timer'
      ? `.onTimer(${q(w.value)}, ${opts}, ${body})`
      : `.onMessage(${q(w.value)}, ${opts}, ${body})`;
}

// The options of an event sub-process started by this element, or null.
export function eventSubProcessOpts(e, t, o) {
  const w = waitsFor(e, t, o);
  if (!w) return null;
  return `{ name: ${q(w.name ?? o.name)}, ${w.kind}: ${q(w.value)}${w.kind === 'error' ? '' : `, interrupting: ${o.interrupting}`} }`;
}

// The catch event an arm of "wait for first of" starts with.
export function raceArmLine(e, t, o) {
  const w = waitsFor(e, t, o);
  if (!w || w.kind === 'error') return null;
  return `${o.pad}.intermediateCatchEvent(${q(o.id)}, { name: ${q(w.name ?? o.name)}, ${w.kind}: ${q(w.value)} })`;
}
