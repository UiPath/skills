// The element registry, and the checks an outline passes before anything is written: each tag names an element the
// registry offers at that place, Maestro runs it, the builder SDK can write it there, and every line can run.
// Shared by model.mjs and its test.
import {
  stepLine,
  startLine,
  endLine,
  boundaryCall,
  eventSubProcessOpts,
  raceArmLine,
  isActivity,
} from './recipes.mjs';
import { condition } from './outline.mjs';

// The element list command's `Data` -> Map of lowercase id -> entry, or null when it holds none.
export function normalize(data) {
  const entries = (data?.Entries ?? []).map((e) => ({
    id: e.Id,
    kind: e.Kind,
    label: e.Label,
    executes: e.Executes,
    flag: e.FeatureFlag,
    version: e.Version,
    variantOf: e.VariantOf,
    targets: e.Placements.map((t) => ({
      placement: t.Placement,
      element: t.BpmnElement,
      def: t.EventDefinition,
      scope: t.Scope,
      interrupting: t.Interrupting,
      flag: t.FeatureFlag,
    })),
  }));
  return entries.length ? new Map(entries.map((e) => [e.id.toLowerCase(), e])) : null;
}
// Where a tag stands decides which of its element's placements it uses.
export const PLACE = {
  start: (t) => t.placement === 'start' && (t.scope ?? 'root') === 'root',
  step: (t) => t.placement === 'step' || t.placement === 'intermediate',
  end: (t) => t.placement === 'end',
  boundary: (t) => t.placement === 'boundary',
  eventStart: (t) => t.placement === 'start' && t.scope === 'eventSubprocess',
  raceArm: (t) => t.placement === 'intermediate' && t.element === 'bpmn:IntermediateCatchEvent',
};
export const WHERE = {
  start: 'start the process',
  step: 'be a step',
  end: 'end a path',
  boundary: 'be a handler on a step or group',
  eventStart: 'start an "anywhere" handler',
  raceArm: 'be an arm of "wait for first of"',
};
// Can the builder SDK write this element here? Each writer returns null when it cannot.
export const writable = (n, e, t) =>
  ({
    start: () => startLine(e, t, { id: 'x', name: 'x' }),
    step: () => stepLine(e, t, { id: 'x', name: 'x' }),
    end: () => endLine(e, t, { id: 'x', name: 'x' }),
    boundary: () => boundaryCall(e, t, { id: 'x', name: 'x', interrupting: true }, '(b) => b'),
    eventStart: () => eventSubProcessOpts(e, t, { name: 'x', interrupting: true }),
    raceArm: () => raceArmLine(e, t, { id: 'x', name: 'x', pad: '' }),
  })[n.at]() !== null;
// What a step is written as when this uip's list does not offer its element: the same work through another element, or
// the BPMN shape of that work with no action chosen. An id the list offers is always used as asked.
const MESSAGE = {
  step: 'bpmn:IntermediateCatchEvent|bpmn:MessageEventDefinition',
  raceArm: 'bpmn:IntermediateCatchEvent|bpmn:MessageEventDefinition',
  boundary: 'bpmn:BoundaryEvent|bpmn:MessageEventDefinition',
  eventStart: 'bpmn:StartEvent|bpmn:MessageEventDefinition',
  start: 'bpmn:StartEvent|bpmn:MessageEventDefinition',
};
const SEND = { step: 'bpmn:SendTask', end: 'bpmn:EndEvent|bpmn:MessageEventDefinition' };
const SIGNAL = { ...SEND, step: 'bpmn:IntermediateThrowEvent|bpmn:MessageEventDefinition' };
const AUTOMATED = { step: 'bpmn:ServiceTask' };
const NEAREST = [
  [/^Actions\.HITL\|/, { step: 'Actions.HITL' }],
  [/^DataFabric\.(Read|Create|Update|Delete)Record$/, { step: 'Intsvc.ActivityExecution' }],
  [/^Orchestrator\.BusinessRules$/, { step: 'bpmn:BusinessRuleTask' }],
  [/^Maestro\.ReceiveMessageEvent$|^Queue\.WaitForEvent$|^Orchestrator\.QueueItemAdded$/, MESSAGE],
  [/^Maestro\.SendMessageEvent$/, SIGNAL],
  [/^ConversationalService\.QueueServiceMessage$/, SEND],
  [/^IXP\.Extraction$/, AUTOMATED],
  [
    /^Orchestrator\.(BulkAddQueueItems|DeleteQueueItems|ExecuteFunctionAsync|GetQueueItems|GetTransactionItem|PostponeTransactionItem|SetTransactionProgress|SetTransactionStatus|Start(CaseMgmt|Flow)Process(Async)?)$/,
    AUTOMATED,
  ],
];
const nearest = (n, CAT) => {
  const id = NEAREST.find(([re]) => re.test(n.pin))?.[1][n.at];
  return id && (CAT.get(`${id}${n.meanwhile ? '|nonInterrupting' : ''}`.toLowerCase()) ?? CAT.get(id.toLowerCase()));
};
// Gives each tagged node its element (`el`) and placement (`target`); returns what is wrong, one line each.
// `available` gets, per place, the ids offered there when a tag is not in the list: the list can differ by CLI version.
export function resolveTags(nodes, CAT, available = {}) {
  const errors = [];
  for (const n of nodes) {
    const where = `line ${n.n} "${n.src}"`,
      e = CAT.get(n.pin.toLowerCase()) ?? nearest(n, CAT);
    if (!e) {
      errors.push(`${where}: "${n.pin}" is not in this uip's element list; use one of the ids under "available"`);
      available[n.at] ??= [...CAT.values()]
        .filter((x) => x.executes !== false && x.targets.some((y) => PLACE[n.at](y) && writable(n, x, y)))
        .map((x) => x.id);
      continue;
    }
    if (e.executes === false) {
      errors.push(`${where}: ${e.id} is drawing only: Maestro does not run it`);
      continue;
    }
    let ts = e.targets.filter(PLACE[n.at]);
    if (n.at === 'step' && ts.some((t) => t.placement === 'step')) ts = ts.filter((t) => t.placement === 'step');
    if (n.at === 'boundary' || n.at === 'eventStart') {
      // ", meanwhile" asks for the non-interrupting mode; a tag that offers only that mode is non-interrupting anyway
      const t =
        ts.find((x) => (x.interrupting ?? true) === !n.meanwhile) ??
        (!n.meanwhile && ts.find((x) => x.interrupting === false));
      if (ts.length && !t) {
        errors.push(`${where}: ${e.id} always interrupts what it is on; drop ", meanwhile"`);
        continue;
      }
      ts = t ? [t] : [];
      n.interrupting = t?.interrupting ?? true;
    }
    if (!ts.length) {
      errors.push(
        `${where}: ${e.id} cannot ${WHERE[n.at]}${n.at === 'eventStart' ? '. Put the steps it is for under one line that names them, as "Handle the order:", and this line under that one' : ''}`,
      );
      continue;
    }
    if (!CAT.has(n.pin.toLowerCase())) n.asked = n.pin;
    n.el = e;
    n.target = ts[0];
    if (!writable(n, e, ts[0])) errors.push(`${where}: the builder SDK cannot write ${e.id} to ${WHERE[n.at]} yet`);
    else if (n.at === 'step' && n.handlers?.length && !isActivity(e, ts[0]))
      errors.push(
        `${where}: ${n.src.includes('[') ? e.id : 'a wait'} is an event, which takes no "on …" handlers; use "wait for first of" to race it against a timeout`,
      );
  }
  return errors;
}
// true when no path leaves the list: it closes with an end, or with a fork, first-of or decision whose every branch
// ends (a decision only with an "else", since without one a path goes on when no condition holds)
export const ended = (steps) => {
  const l = steps[steps.length - 1];
  if (!l) return false;
  if (l.t === 'end') return true;
  if (l.t === 'race') return l.arms.every((a) => ended(a.steps));
  if (l.t === 'fork') return l.branches.every(ended);
  if (l.t === 'repeat') return ended(l.steps);
  return !!l.arms && l.arms.some((a) => a.kw === 'else') && l.arms.every((a) => ended(a.steps));
};
// true when some path stops at a plain end before the list runs out, its own handlers' paths included. A fail or stop
// ends more than the path, a group or loop keeps its ends inside, and an inner parallel branch is already kept whole by emit.
const QUITS = new Set(['bpmn:TerminateEventDefinition', 'bpmn:ErrorEventDefinition']);
export const drops = (steps) =>
  steps.some(
    (s) =>
      (s.t === 'end' && !QUITS.has(s.target?.def ?? s.pin?.split('|')[1])) ||
      (s.t === 'fork' && ended([s]) && s.branches.some(drops)) ||
      (s.t === 'repeat' && drops(s.steps)) ||
      s.arms?.some((a) => (a.cuts && !a.rejoins && !ended(a.steps)) || drops(a.steps)) ||
      s.handlers?.some((h) => (h.interrupting ?? !h.meanwhile) && ((!h.rejoins && !ended(h.steps)) || drops(h.steps))),
  );
const lasts = (iso) => {
  const m = /^P(T?)(\d+)([SMHD])$/.exec(iso);
  return m ? Number(m[2]) * { S: 1, M: 60, H: 3600, D: 86400 }[m[3]] : 0;
};
const IN_REPEAT = (k) => {
  // the wait may stand in a group of its own
  const find = (list) =>
    list.reduce((r, s) => r ?? (s.t === 'race' ? s : s.t === 'block' && !s.each ? find(s.steps) : null), null);
  const race = k.t === 'repeat' ? find(k.steps) : null,
    waits = (race?.arms ?? []).filter((a) => typeof a.timer === 'string').map((a) => [a, lasts(a.timer)]);
  return { race, never: waits.filter(([, d]) => waits.some(([b, e]) => e < d && !ended(b.steps))).map(([a]) => a) };
};
// Whether what an arm sets makes "until" hold: false when it can't, or when that also takes something the arm doesn't set.
function met(k, steps) {
  const c = condition(k.until ?? ''),
    set = new Map(steps.filter((s) => s.t === 'set' && s.values?.[0]?.value).map((s) => [s.out, s.values[0].value]));
  if (!c?.parts?.length) return true;
  const one = (p) => {
    const v = set.get(p.lhs);
    if (!v || v.lit === undefined) return null;
    const a = v.lit,
      b = p.rhs === 'null' ? null : JSON.parse(p.rhs),
      same = String(a).toLowerCase() === String(b).toLowerCase();
    return p.op === '=='
      ? same
      : p.op === '!='
        ? !same
        : { '>': +a > +b, '<': +a < +b, '>=': +a >= +b, '<=': +a <= +b }[p.op];
  };
  let i = 0;
  const unit = () => {
    const p = c.parts[i++];
    if (p !== '(') return one(p);
    const v = or();
    i++;
    return v;
  };
  const and = () => {
    let v = unit();
    while (c.parts[i] === '&&') {
      i++;
      const w = unit();
      v = v === false || w === false ? false : v && w ? true : null;
    }
    return v;
  };
  const or = () => {
    let v = and();
    while (c.parts[i] === '||') {
      i++;
      const w = and();
      v = v || w ? true : v === false && w === false ? false : null;
    }
    return v;
  };
  return or() === true;
}
// The time a deadline falls on, worked out once in front of the "repeat:", so no round starts it again, but for the steps in
// `again`, after which the wait is a new one.
function once(list, i, k, waits, again = []) {
  const said = JSON.stringify(list),
    add = [];
  for (const a of waits) {
    let name = 'waitUntil',
      x = 2;
    while (new RegExp(`\\b${name}\\b`).test(said) || add.some((s) => s.out === name) || taken.has(name))
      name = `waitUntil${x++}`;
    taken.add(name);
    const at = { n: k.n, src: k.src },
      set = () => ({
        t: 'set',
        ...at,
        label: 'Set deadline',
        out: name,
        values: [
          {
            name,
            value: { js: `new Date(Date.now() + ${lasts(a.timer) * 1000}).toISOString()`, type: 'string' },
            ...at,
          },
        ],
      });
    add.push(set());
    for (const s of again) s.list.splice(s.list.indexOf(s.step) + 1, 0, set());
    a.first = a.timer;
    a.timer = { name };
  }
  list.splice(i, 0, ...add);
}
let taken = new Set(); // the names of the deadlines worked out so far
const isTimer = (h) =>
  typeof h.timer === 'string' && lasts(h.timer) && !h.meanwhile && (!h.pin || /TimerEventDefinition/.test(h.pin));
// The deadlines that end a wait of the "repeat:", and whether anything reminds while it waits.
function deadlines(k) {
  const find = (list) =>
    list.reduce(
      (r, s) => r ?? (s.t === 'race' || s.waits ? s : s.t === 'block' && !s.each ? find(s.steps) : null),
      null,
    );
  const s = k.t === 'repeat' ? find(k.steps) : null,
    on = s?.t === 'race' ? s.arms : (s?.handlers ?? []);
  const late = on.filter((h) => isTimer(h) && h.steps.length && (h.cuts || s.waits || ended(h.steps)));
  return { wait: s, late, reminds: on.some((h) => h.timer && !late.includes(h)) };
}
// The steps that ask for the same thing again before the next wait: what is sent on the way round, but not by a timer.
const SENDS = /^(Intsvc\.ActivityExecution|bpmn:SendTask|Maestro\.SendMessageEvent|bpmn:IntermediateThrowEvent\b.*)$/i,
  OTHER_WORK = /HITL|UserTask|ScriptTask|BusinessRule/i;
function asks(k, wait) {
  const out = [];
  let after = false;
  const walk = (list) => {
    if (!ended(list))
      for (const step of list) {
        if (step === wait) after = true;
        if (step.t === 'race') {
          for (const a of step.arms) if (!a.timer) walk(a.steps);
          continue;
        }
        const text = step.text ?? '',
          sends = SENDS.test(step.pin ?? '') || /^(send|email|tell|notify|message|inform)\b/i.test(text);
        if (step.t === 'task' && step !== wait && !OTHER_WORK.test(step.pin ?? '')) {
          const sure =
            /^(please\s+)?(re-?)?(ask|request|send back|return|resend)\b/i.test(text) ||
            (sends && /\b(again|another|resend|resubmit|correct(ed|ions?)?|missing)\b/i.test(text));
          if (sure || sends) out.push({ step, list, sure, after });
        }
        if (step.steps && !step.waits) walk(step.steps);
        for (const l of [...(step.branches ?? []), ...(step.arms ?? []).map((a) => a.steps)]) walk(l);
      }
  };
  walk(k.steps);
  return out;
}
// A round that asks again starts its deadline again; one that only reminds goes on under the same one. When the outline leaves
// that open, one of the two is built and `counts` says which, for the user to be asked. ", each round" and ", in all" settle it.
function spans(k, never) {
  const { wait, late, reminds } = deadlines(k),
    again = late.length ? asks(k, wait) : [],
    one = [],
    anew = [];
  for (const h of late) {
    const loops = never.includes(h) || (h.soon && wait.t === 'race' && reminds),
      asked = again.some((x) => x.after || !loops),
      sure = again.some((x) => x.sure && (x.after || !loops));
    const round = h.span
      ? h.span === 'round'
      : asked || (!again.length && !reminds && !h.soon && !/\b(deadline|due)\b/i.test(h.event));
    if (!h.span && !(asked ? sure : !again.length && (reminds || h.soon || !round))) h.counts = round ? 'round' : 'all';
    // where a reminder leads back to the wait, a plain duration would start again with it
    if (!round) one.push(h);
    else if (loops) anew.push(h);
  }
  return { one, anew, again: again.filter((x) => x.after) };
}
const without = (s, arms) => ({
  ...s,
  ...(s.steps ? { steps: s.steps.map((x) => without(x, arms)) } : {}),
  ...(s.arms ? { arms: s.arms.filter((a) => !arms.includes(a)) } : {}),
});
// A deadline among the waits of a "repeat:" starts again each time round. One that is for all rounds, and only sets values or
// ends there, means the same as a deadline on all of the "repeat:", so it is put there. So does one that does some work and
// then sets what "until" asks for.
export function overall(list) {
  list.forEach((k, i) => {
    for (const x of ['steps', 'handlers']) if (k[x]) overall(k[x]);
    k.branches?.forEach(overall);
    k.arms?.forEach((a) => overall(a.steps));
    const { race, never } = IN_REPEAT(k),
      { one, anew, again } = spans(k, never),
      out = never
        .filter((a) => (!a.pin || /TimerEventDefinition/.test(a.pin)) && !anew.includes(a))
        .filter(
          (a) =>
            ended(a.steps) ||
            (a.steps.length &&
              (a.steps.every((s) => s.t === 'set') ||
                a.steps.some((s) => s.t === 'set' && new RegExp(`\\b${s.out}\\b`).test(k.until ?? ''))) &&
              met(k, a.steps)),
        );
    // an "end:" in the repeat ends the process, which it could not from inside a group
    const group =
      out.length &&
      out.length === never.length &&
      race.arms.length - out.length > 1 &&
      one.every((a) => out.includes(a)) &&
      !drops([without(k, out)]);
    if (!group) {
      const all_ = [...new Set([...one, ...(out.length === never.length ? out : [])])];
      if (anew.length) once(list, i, k, anew, again);
      if (all_.length) once(list, i, k, all_);
      return;
    }
    race.arms = race.arms.filter((a) => !out.includes(a));
    list[i] = {
      t: 'block',
      n: k.n,
      src: k.src,
      label: race.arms[0].event.replace(/^./, (c) => c.toUpperCase()),
      steps: [k],
      handlers: out.map((a) => ({
        t: 'handler',
        n: a.n,
        src: a.src,
        kind: 'timer',
        event: a.event,
        timer: a.timer,
        soon: a.soon,
        ...(a.counts ? { counts: a.counts } : {}),
        pin: 'bpmn:BoundaryEvent|bpmn:TimerEventDefinition',
        at: 'boundary',
        anywhere: false,
        meanwhile: false,
        ...(ended(a.steps) ? {} : { rejoins: true }),
        steps: a.steps,
      })),
    };
  });
}
// A line that comes after every path before it has ended can never run.
export function unreachable(list, errors = []) {
  const steps = list.filter((k) => k.t !== 'handler');
  const cut = steps.findIndex((_, i) => i < steps.length - 1 && ended(steps.slice(0, i + 1)));
  if (cut >= 0) {
    const k = steps[cut + 1];
    errors.push(
      `line ${k.n} "${k.src ?? k.label ?? k.t}": nothing reaches this line, because every path before it has ended`,
    );
  }
  for (const k of list) {
    // the first of several waits in a "repeat:" starts every one of them again, so a longer one that is to end it never comes
    for (const a of IN_REPEAT(k).never)
      errors.push(
        `line ${a.n} "${a.src}": the "repeat:" starts this wait again each time, so it never ends. Put the "repeat:" in a "group <Name>:" and this under the group, as "on timeout ${(/(\d+|an?|[a-z]+) (second|minute|hour|day|week|month)s?/i.exec(a.src) ?? [a.event.replace(/^(on\s+)?timeout\s*/i, '') || 'deadline'])[0]}:"`,
      );
    if (k.t === 'repeat' && k.untilAt && ended(k.steps))
      errors.push(
        `line ${k.untilAt.n} "${k.untilAt.src}": nothing reaches this check, because every path in the "repeat:" body ends`,
      );
    for (const x of ['steps', 'handlers']) if (k[x]) unreachable(k[x], errors);
    k.branches?.forEach((b) => unreachable(b, errors));
    k.arms?.forEach((a) => unreachable(a.steps, errors));
  }
  return errors;
}
export const checkOutline = (ir, CAT, available) => {
  taken = new Set([
    ...ir.starts.flatMap((s) => (s.takes ?? []).map((x) => x.name)),
    ...all(ir).flatMap((s) => [s.out, ...(s.sets ?? []).map((x) => x.name)]),
  ]);
  for (const p of ir.paths) overall(p.steps);
  return [
    ...resolveTags(
      [...ir.starts, ...all(ir)].filter((k) => k.pin),
      CAT,
      available,
    ),
    ...ir.starts
      .filter((s) => s.takes.length && s.target && /Timer/.test(s.target.def ?? ''))
      .map(
        (s) =>
          `line ${s.n} "${s.src}": only a start by hand or by a call takes values. What the event brings is read by its name, with no "take" line`,
      ),
    ...ir.paths.flatMap((p) => unreachable(p.steps)),
    ...unreachable(ir.anywhere),
  ];
};

// every node of the process, at any depth: branches, loop and block bodies, handler paths, race arms
export const flat = (steps, acc = []) => {
  for (const s of steps) {
    acc.push(s);
    s.arms?.forEach((a) => {
      if (s.t === 'race') acc.push(a);
      flat(a.steps, acc);
    });
    s.branches?.forEach((b) => flat(b, acc));
    if (s.steps) flat(s.steps, acc);
    s.handlers?.forEach((h) => {
      acc.push(h);
      flat(h.steps, acc);
    });
  }
  return acc;
};
export const all = (ir) => flat([...ir.paths.flatMap((p) => p.steps), ...ir.anywhere]);
