// Outline tree -> `.bpmn.ts`. Every string goes through JSON.stringify; ids are [A-Za-z0-9_].
// Also fills ir.unbound (steps that need a resource), ir.openValues (what the outline still has to give) and ir.times (times to check).
import {
  stepLine,
  startLine,
  endLine,
  boundaryCall,
  eventSubProcessOpts,
  raceArmLine,
  needsResource,
  blank,
  connectedLine,
  isActivity,
  takesGiven,
} from './recipes.mjs';
import { ended, drops, all, flat } from './elements.mjs';
import { condition, latin, says, short, valueReads } from './outline.mjs';
import { days, language, opposite, words } from './language.mjs';
import { done, eachItem, isForm, isScript, lands, reads, setsOf } from './plan.mjs';

// Rewrites, before anything is written, the two places where a sub-process changes what an end does.
// 1. A parallel join waits for every branch, so a branch where one path ends early runs as a sub-process: that path ends
//    the sub-process, and the branch still reaches the join.
// 2. A terminate end stops only the sub-process it is in (a group, a loop, a branch from 1). "stop everything" there
//    raises an error instead, which the sub-process's own boundary catches and stops one level up, out to the process.
//    An error boundary that names its error is matched before a catch-all, so an "on error" the outline has stays as it is.
const STOP = 'Stop everything';
const TERMINATE = { kind: 'element', id: 'bpmn:EndEvent|bpmn:TerminateEventDefinition' },
  RAISE = { kind: 'element', id: 'bpmn:EndEvent|bpmn:ErrorEventDefinition' },
  CATCH = { kind: 'element', id: 'bpmn:BoundaryEvent|bpmn:ErrorEventDefinition' };
const stop = () => ({
  t: 'end',
  label: 'Stopped',
  el: TERMINATE,
  target: { element: 'bpmn:EndEvent', def: 'bpmn:TerminateEventDefinition' },
});
const isStop = (s) => s.t === 'end' && s.target?.def === 'bpmn:TerminateEventDefinition';
function raise(steps) {
  let any = false;
  for (const s of steps) {
    if (isStop(s)) {
      any = true;
      Object.assign(s, {
        label: STOP,
        el: RAISE,
        target: { element: 'bpmn:EndEvent', def: 'bpmn:ErrorEventDefinition' },
      });
    }
    for (const list of [
      ...(s.arms ?? []).map((a) => a.steps),
      ...(s.branches ?? []),
      ...(s.handlers ?? []).map((h) => h.steps),
      ...(s.t === 'repeat' || s.t === 'handler' ? [s.steps] : []),
    ])
      any = raise(list) || any;
  }
  return any;
}
function settle(steps) {
  for (const s of steps) {
    if (s.branches)
      s.branches = s.branches.map(
        (b) => (
          settle(b),
          !ended(b) && drops(b)
            ? [inside({ t: 'block', label: b.find((k) => k.label)?.label ?? 'Branch', steps: b })]
            : b
        ),
      );
    s.arms?.forEach((a) => settle(a.steps));
    s.handlers?.forEach((h) => settle(h.steps));
    if (s.steps) settle(s.steps);
    if (s.t === 'loop' || s.t === 'block') inside(s);
  }
}
// Items of a loop run side by side, and the engine loses what they write to one value: "total = total + score" would come out
// too low, with no error. So each item keeps its own part, the loop gives them as a list (an output on its sub-process),
// and a step after it adds them up. A loop that also reads the value, or adds to it more than once for an item, takes turns.
// Only for a loop in which a person does something, or that is asked to run at the same time: an engine before release S207 can give two items that finish at the same
// moment each other's part, which people hardly do, while systems do and lose only minutes by taking turns.
// What a loop adds up, when every item can keep its own part of it: [the step, what it adds].
function gathers(s) {
  const inner = s.t === 'loop' && !s.sequential ? flat(s.steps) : [];
  if (!s.together && !people(s)) return null;
  const often = new Set(
    [
      ...inner.filter((k) => ['loop', 'repeat'].includes(k.t)),
      ...inner.filter((k) => k.t === 'handler' && !k.interrupting),
    ].flatMap((k) => flat(k.steps)),
  );
  const adds = inner.filter((k) => k.t === 'set' && k.values[0].value.own),
    rest = new Set(reads({ starts: [], anywhere: [], paths: [{ steps: s.steps }] }, adds).map((x) => x.split('.')[0]));
  const parts = adds.map((k) => /^\(vars\.(\w+) \|\| (?:0|"")\) \+ (.+)$/.exec(k.values[0].value.js));
  return adds.length &&
    adds.every(
      (k, j) =>
        parts[j]?.[1] === k.out &&
        !k.values[0].value.items &&
        !new RegExp(`\\bvars\\.${k.out}\\b`).test(parts[j][2]) &&
        !often.has(k) &&
        !rest.has(k.out) &&
        inner.filter((x) => setsOf(x).includes(k.out)).length === 1,
    )
    ? adds.map((k, j) => [k, parts[j][2]])
    : null;
}
const people = (s) => flat(s.steps).some((k) => k.t === 'task' && (isForm(k) || k.target?.element === 'bpmn:UserTask'));
// The names a loop sets and uses that are also used outside it: what the process holds is one for all items, so then they take turns.
const shared = (ir, s, but = []) => {
  const inner = flat(s.steps),
    root = (list) => new Set(list.map((x) => x.split('.')[0])),
    own = new Set(inner.flatMap((k) => [...setsOf(k), ...(k.asks ?? [])])),
    within = root(reads({ starts: [], anywhere: [], paths: [{ steps: s.steps }] }));
  const kept = s.steps;
  s.steps = [];
  const words = all(ir)
    .flatMap((k) => [k.until, ...(k.arms ?? []).filter((a) => a.kw !== 'else').map((a) => a.text)])
    .flatMap((x) =>
      (x ? (condition(x)?.parts ?? []) : []).filter((c) => c.rhs?.[0] === '"').map((c) => JSON.parse(c.rhs)),
    );
  const beyond = root([
    ...reads(ir),
    ...words,
    ...all(ir)
      .filter((k) => k !== s)
      .flatMap(setsOf),
  ]);
  s.steps = kept;
  return {
    own,
    beyond,
    mixed: [...own].some((x) => beyond.has(x) && within.has(x) && !but.includes(x) && !ir.held?.has(x)),
  };
};
// A deadline on such a loop, or on a group that is only the loop, would take the answers that are already in with it. All items
// start together, so each gets that deadline: the late ones end with nothing and say so, and the lines under it come after the loop.
const deadline = (h) => h.kind === 'timer' && h.interrupting !== false && !h.anywhere && !h.span;
const onlyLoop = (s) => {
  const own = s.t === 'block' ? s.steps.filter((k) => k.t !== 'handler') : [];
  return own.at(-1)?.t === 'loop' && own.slice(0, -1).every((k) => k.t === 'set');
};
const keeps = (k) => k.t === 'set' && k.values.every((x) => x.value.name === x.name); // "scores = scores"
function collect(ir) {
  const known = new Set([...reads(ir), ...all(ir).flatMap(setsOf)].map((x) => x.split('.')[0]));
  const fresh = (own) => {
    while (known.has(own) || known.has(`${own}s`)) own += 'Part';
    known.add(own).add(`${own}s`);
    return own;
  };
  // what ends the loop, or the group it is in, before the parts are together: [the handler, what it is on]
  const stops = (s) => [...(s.handlers ?? []), ...(s.steps ?? []).filter((k) => k.t === 'handler')].map((h) => [h, s]);
  const loses = ([h, on], n, moved) => {
    // an error that only the lines of a moved deadline raise comes after the parts are together
    const fails =
      h.kind === 'error' && h.code
        ? all(ir).filter((k) => k.error && k.label.toLowerCase() === h.code.toLowerCase())
        : [];
    if (h.interrupting === false || (fails.length && fails.every((k) => moved.includes(k)))) return false;
    const anew = h.steps.some((k) => k.out === n && k.t === 'set' && !k.values[0].value.own && !keeps(k)),
      has = (list) => list.some((x) => x.split('.')[0] === n);
    return (
      has(reads({ starts: [], anywhere: [], paths: [{ steps: h.steps.filter((k) => !keeps(k)) }] })) ||
      (!anew && !h.anywhere && !ended(h.steps) && has(reads(ir, flat([{ ...on, handlers: [] }, ...on.steps]))))
    );
  };
  const within = (steps, again, over, around) => {
    for (let i = 0; i < steps.length; i++) {
      const s = steps[i],
        each = s.t === 'loop',
        kids = [
          ...(s.arms ?? []).map((a) => a.steps),
          ...(s.branches ?? []),
          ...(s.steps ? [s.steps] : []),
          ...(s.handlers ?? []).map((h) => h.steps),
        ];
      for (const k of kids)
        within(
          k,
          again || each || s.t === 'repeat',
          k === s.steps ? [...over, ...stops(s)] : over,
          k === s.steps && onlyLoop(s) ? [[s, steps], ...around] : [],
        );
      const adds = each ? gathers(s) : null;
      if (
        !adds ||
        shared(
          ir,
          s,
          adds.map(([k]) => k.out),
        ).mixed
      )
        continue;
      const late = [[s, steps], ...around].flatMap(([x, at]) =>
        (x.handlers ?? []).filter(deadline).map((h) => [h, x, at]),
      );
      const moved = flat(late.flatMap(([h]) => h.steps));
      const lost = [...over, ...stops(s)].filter(
        (o) => !late.some(([h]) => h === o[0]) && adds.some(([k]) => loses(o, k.out, moved)),
      )[0]?.[0];
      if (lost && !people(s)) continue;
      if (lost)
        (ir.maybeEmpty ??= []).push(
          `${adds[0][0].out} (line ${s.n}): what the items give is put together after the loop, so when "${lost.src}" (line ${lost.n}) comes first, what came in until then is missing. When it counts, ${lost.kind === 'timer' && !lost.anywhere ? 'put that deadline under the step in the loop' : 'add ", one at a time" to the loop'}; when not, leave it`,
        );
      const sums = adds.map(([k, part]) => {
        const name = k.out,
          value = k.values[0].value,
          own = fresh(`${name}Item`),
          sum = {
            ...k,
            values: [
              {
                ...k.values[0],
                value: {
                  ...value,
                  js: `(vars.${name} || ${value.type === 'string' ? '""' : 0}) + vars.${own}s`,
                  items: `${own}s`,
                  again,
                },
              },
            ],
          };
        Object.assign(k, {
          out: own,
          label: short(`${k.label} item`),
          values: [
            {
              ...k.values[0],
              name: own,
              value: /^vars\.[\w.]+$/.test(part)
                ? { name: part.slice(5) }
                : /^-?[\d.]+$/.test(part)
                  ? { lit: Number(part) }
                  : { js: part, type: value.type },
            },
          ],
        });
        (s.gives ??= []).push({ of: name, from: own, to: `${own}s` });
        return sum;
      });
      steps.splice(i + 1, 0, ...sums);
      for (const [h, x, at] of late) {
        const work = s.steps.filter((k) => k.t !== 'handler'),
          then = h.steps.every(keeps) ? [] : h.steps,
          own = { ...h, steps: [] };
        const one =
          work.length === 1 && work[0].t === 'block'
            ? work[0]
            : { t: 'block', label: short(cap(s.label.replace(/^For each /, ''))), steps: work };
        x.handlers = x.handlers.filter((k) => k !== h);
        (one.handlers ??= []).push(own);
        s.steps = [one, ...s.steps.filter((k) => k.t === 'handler')];
        if (!then.length) continue;
        const flag = fresh('lateItem');
        s.gives.push({ of: flag, from: flag, to: `${flag}s` });
        own.steps.push({
          t: 'set',
          late: own,
          label: h.event,
          out: flag,
          values: [{ name: flag, value: { lit: true } }],
        });
        // a loop over an empty list gives nothing new, so in another round it is asked whether there were any items
        const any = again && /^[A-Za-z_][\w.]*$/.test(s.list) ? ` && (vars.${s.list} || []).length > 0` : '';
        at.splice(at.indexOf(x) + 1 + (x === s ? sums.length : 0), 0, {
          t: 'choose',
          n: h.n,
          src: h.src,
          arms: [
            {
              t: 'arm',
              n: h.n,
              src: h.src,
              kw: 'if',
              text: `js: (vars.${flag}s || []).includes(true)${any}`,
              late: own,
              steps: then,
            },
          ],
        });
      }
    }
  };
  for (const list of [...ir.paths.map((p) => p.steps), ir.anywhere])
    within(
      list,
      false,
      ir.anywhere.map((h) => [h, h]),
      [],
    );
}
const inside = (s) => {
  if (raise(s.steps))
    (s.handlers ??= []).push({
      kind: 'error',
      event: STOP,
      code: STOP,
      interrupting: true,
      el: CATCH,
      target: { element: 'bpmn:BoundaryEvent', def: 'bpmn:ErrorEventDefinition' },
      steps: [stop()],
    });
  return s;
};

// 3. An "on error" of a "for each" handles one item: it goes on that item's work, inside the loop. A "fail:" in the loop still
//    stops the loop, so it is raised again past it.
const escapes = (steps) =>
  new Set(
    steps.flatMap((s) => {
      const kept = (s.handlers ?? [])
        .filter((h) => h.kind === 'error' && !eachItem(s, h))
        .map((h) => h.code?.toLowerCase());
      const inner =
        s.steps && s.t !== 'handler'
          ? [...escapes(s.steps)].filter((x) => !kept.some((c) => !c || c === x.toLowerCase()))
          : [];
      return [
        ...(s.error ? [s.label] : []),
        ...inner,
        ...[
          ...(s.arms ?? []).map((a) => a.steps),
          ...(s.branches ?? []),
          ...(s.handlers ?? []).map((h) => h.steps),
        ].flatMap((l) => [...escapes(l)]),
      ];
    }),
  );
const passOn = (label) => ({
  kind: 'error',
  event: label,
  code: label,
  interrupting: true,
  el: CATCH,
  target: { element: 'bpmn:BoundaryEvent', def: 'bpmn:ErrorEventDefinition' },
  steps: [
    { t: 'end', label, error: true, el: RAISE, target: { element: 'bpmn:EndEvent', def: 'bpmn:ErrorEventDefinition' } },
  ],
});
function perItem(steps, T) {
  for (const s of flat(steps)) {
    const own = s.t === 'loop' ? (s.handlers ?? []).filter((h) => eachItem(s, h)) : [];
    if (!own.length) continue;
    s.handlers = s.handlers.filter((h) => !own.includes(h));
    const work = s.steps.filter((k) => k.t !== 'handler'),
      one =
        work.length === 1 &&
        work[0].t === 'task' &&
        isActivity(work[0].el, work[0].target) &&
        !work[0].handlers?.some((h) => h.kind === 'error' && !h.code)
          ? work[0]
          : null;
    if (one) {
      (one.handlers ??= []).push(...own);
      continue;
    }
    s.steps = [
      {
        t: 'block',
        label: short(T.handle(s.label.replace(/^For each /, ''))),
        steps: work,
        handlers: [...[...escapes(work)].map(passOn), ...own],
      },
      ...s.steps.filter((k) => k.t === 'handler'),
    ];
  }
}

const cap = (s) => s.charAt(0).toUpperCase() + s.slice(1);

// The numbers in what a script returns: [name, 'number'] of an object's where every `return` agrees on it, ['', 'number'] when it is one itself.
// `code` has its texts emptied, and `known` says which process names hold numbers. Anything unclear is left out.
function fields(code, known) {
  // what is in brackets is not looked into, but for a sum that starts at a number: `reduce((sum, x) => sum + x.total, 0)`
  const flat = (x) => {
    let y = x,
      z;
    do {
      z = y;
      y = y.replace(/\([^()]*\)/g, (m) => (/,\s*-?\d+(\.\d+)?\s*\)$/.test(m) ? '\u0002' : '\u0001'));
    } while (y !== z);
    return y.trim();
  };
  const local = new Map(
    [...flat(code).matchAll(/\b(const|let|var)\s+([A-Za-z_$][\w$]*)\s*=\s*([^;\n]+)/g)]
      .filter((m) => m[1] === 'const' || /^-?\d+(\.\d+)?$|^\[/.test(m[3].trim()))
      .map((m) => [m[2], m[3]]),
  );
  const number = (x, seen = []) => {
    const e = x.trim();
    if (
      /^-?\d+(\.\d+)?$/.test(e) ||
      /^(Number|parseFloat|parseInt|Math\.\w+)[\u0001\u0002]$/.test(e) ||
      /\.reduce\u0002$/.test(e) ||
      /^[\w$.]+\.length$/.test(e)
    )
      return true;
    if (/^vars\.[A-Za-z_]\w*$/.test(e)) return known(e.slice(5));
    if (local.has(e)) return !seen.includes(e) && number(local.get(e), [...seen, e]);
    if (/[?<>=!&|"'`[\]{}:%]/.test(e)) return false;
    const terms = e.split('+');
    return terms.length > 1 ? terms.every((t) => number(t, seen)) : /[^\s*/-]\s*[*/-]/.test(e);
  };
  const all_ = [...flat(code).matchAll(/\breturn\s*\{([^{}]*)\}/g)].map(
    (m) =>
      new Map(
        m[1]
          .split(',')
          .map((p) => /^\s*([A-Za-z_$][\w$]*)\s*(?::([^]*))?$/.exec(p))
          .filter(Boolean)
          .map((p) => [p[1], number(p[2] ?? p[1])]),
      ),
  );
  const plain = [...flat(code).matchAll(/\breturn\b([^;\n]*)/g)].map((m) => m[1]);
  if (plain.length && plain.every((x) => number(x))) return [['', 'number']];
  const list = (x) => {
    const e = x.trim();
    return (
      /^\[|(\.(filter|map|sort|reverse|flat|flatMap|split)|\bArray\.from|\bObject\.(keys|values|entries))[\u0001\u0002]$/.test(
        e,
      ) ||
      (local.has(e) && list(local.get(e).replace(new RegExp(`\\b${e}\\b`, 'g'), '')))
    );
  };
  if (plain.length && plain.every(list)) return [['', 'array']];
  return all_.length ? [...all_[0].keys()].filter((k) => all_.every((r) => r.get(k))).map((k) => [k, 'number']) : [];
}

// a step's own gap, as the user is asked about it
const LACKS = {
  'no script yet': 'what it should work out',
  'no URL yet': 'the address it calls',
  'no correlation reference yet': 'what tells the message for this case from the others, such as an order number',
};
// A button is called what the person's language calls it, when nothing but the conditions reads it.
function answers(ir, T) {
  const every = all(ir),
    elsewhere = new Set(reads(ir, [], false).map((n) => n.split('.')[0])),
    conds = every.flatMap((s) => [
      ...(s.arms ?? []).filter((a) => a.text && a.kw !== 'else').map((a) => [a, 'text']),
      ...(s.until ? [[s, 'until']] : []),
    ]);
  for (const name of new Set(
    every.filter((s) => s.t === 'task' && s.out && (s.el?.variantOf ?? s.el?.id) === 'Actions.HITL').map((s) => s.out),
  )) {
    const asks = every.filter((s) => setsOf(s).includes(name)),
      mine = conds.filter(([o, k]) => new RegExp(`(?<![\\w.])(?:vars\\.)?${name}(?!\\w)`).test(o[k]));
    if (
      elsewhere.has(name) ||
      ir.held?.has(name) ||
      asks.some((s) => (s.el?.variantOf ?? s.el?.id) !== 'Actions.HITL') ||
      mine.some(([o, k]) => !condition(o[k]) || condition(o[k]).js)
    )
      continue;
    const used = [
        ...new Set([
          ...mine.flatMap(([o, k]) => condition(o[k]).values[name] ?? []),
          ...asks.flatMap((s) => s.buttons ?? []),
        ]),
      ],
      to = new Map(used.map((w) => [w, T.answer(w) ?? w]));
    if (new Set([...to.values()].map((x) => x.toLowerCase())).size !== new Set(used.map((x) => x.toLowerCase())).size)
      continue;
    // only its own comparisons may change: another value held against the same word keeps what its step gives
    if (
      mine.some(([o, k]) =>
        condition(o[k]).parts.some(
          (p) =>
            p.lhs &&
            [p.lhs, ...(p.lhs === name ? [] : [String(p.rhs).replace(/^"|"$/g, '')])].some((x) =>
              used.some((w) => T.answer(w) && x.toLowerCase() === w.toLowerCase()),
            ),
        ),
      )
    )
      continue;
    const swap = (text) =>
      [...to].reduce(
        (s, [w, x]) => (w === x ? s : s.replace(new RegExp(`(?<![\\p{L}\\d_.])${w}(?![\\p{L}\\d_.])`, 'gu'), x)),
        text,
      );
    for (const [o, k] of mine) {
      o[k] = swap(o[k]);
      if (o.says) o.says = swap(o.says);
    }
    for (const s of asks) if (s.buttons) s.buttons = s.buttons.map((w) => to.get(w) ?? w);
  }
}
// The names the scripts made up, in the language of the outline's own.
function translate(ir, T) {
  if (ir.end === 'Done') ir.end = T.done;
  // a condition written as code has words of its own in front, or shows the code
  const shown = (said, text) =>
    /\bjs:/.test(text)
      ? said === says(text) && !/^.+?,\s*js:/.test(text)
        ? said
        : T.says(said)
      : T.says(said, condition(said) ?? condition(text));
  answers(ir, T);
  for (const s of all(ir)) {
    const m = /^(Set|For each) (.+)$/.exec(s.label ?? ''),
      wait = s.t === 'task' && !/\[/.test(s.src ?? '') && /^wait (for |until )?(.+)$/i.exec(s.label ?? '');
    if ((s.t === 'set' || s.script) && m) s.label = short(T.set(m[2]));
    else if (s.t === 'loop' && m) s.label = short(T.each(m[2]));
    else if (wait)
      s.label = short(
        wait[1]
          ? T[/for/i.test(wait[1]) ? 'awaits' : 'until'](wait[2])
          : T.wait((s.soon ? null : T.time(s.timer)) ?? wait[2]),
      );
    else if (s.t === 'end' && s.label === 'Done') s.label = T.done;
    else if (s.t === 'end' && s.label === 'Stopped') s.label = T.stopped;
    if (s.arms)
      for (const a of s.arms)
        if (a.kw && a.kw !== 'else') a.says = shown(a.says ?? a.text, a.text);
        else if (a.kw) a.says = T.otherwise;
        else if (typeof a.timer === 'string' && !a.soon) {
          a.message ??= a.event;
          a.event = T.time(a.timer) ?? a.event;
        }
    if (s.until) s.says = shown(s.says ?? says(s.until), s.until);
  }
  for (const h of [
    ...ir.anywhere,
    ...all(ir).flatMap((s) => [...(s.handlers ?? []), ...(s.steps ?? []).filter((k) => k.t === 'handler')]),
  ]) {
    if (h.kind === 'timer')
      h.event = h.soon
        ? h.event.replace(/^(on timeout|after|on)\s+(?=\S)/i, '').replace(/^every\s+(.+)$/i, (_, x) => T.every(x))
        : h.timer?.cycle
          ? T.every(T.time(h.timer.cycle.slice(2)))
          : (T.time(h.timer) ?? h.event.replace(/^(on timeout|after)\s+/i, ''));
    else if (h.kind === 'error' && /^on error/i.test(h.event)) h.event = h.code ? `${T.error}: ${h.code}` : T.error;
  }
}

export function emit(ir, seed = {}, reserved = new Set()) {
  const tops = [...ir.paths.map((p) => p.steps), ir.anywhere];
  const T = words(
    language(
      [
        ...ir.starts.map((s) => s.label),
        ...all(ir).flatMap((s) => [
          (s.t === 'task' && !/^wait\b/i.test(s.src ?? '')) || s.t === 'end' || s.t === 'block' ? s.label : '',
          s.t === 'handler' || s.kind ? (s.message ?? s.code ?? '') : '',
        ]),
      ].filter(Boolean),
    ),
  );
  tops.forEach((l) => perItem(l, T));
  collect(ir);
  tops.forEach(settle);
  if (T.lang !== 'en') translate(ir, T);
  for (const s of all(ir)) {
    if (s.late) s.label = cap(s.late.event);
    for (const a of s.arms ?? []) if (a.late) a.says = a.late.event;
  }
  // a name written with a letter or hyphen an id cannot hold is shown as it was written
  if (ir.spelled?.size)
    for (const s of all(ir))
      if (['set', 'loop'].includes(s.t) || s.script)
        s.label = s.label.replace(
          /[A-Za-z_]\w*/g,
          (w) =>
            ir.spelled.get(w) ?? (/^[A-Z]/.test(w) ? cap(ir.spelled.get(w[0].toLowerCase() + w.slice(1)) ?? w) : w),
        );
  if (ir.spelled?.size)
    for (const s of all(ir))
      for (const x of [s, ...(s.arms ?? [])])
        if (x.says) x.says = x.says.replace(/[A-Za-z_]\w*/g, (w) => ir.spelled.get(w) ?? w);
  const inTurn = (s) => {
    const own = flat(s.steps);
    s.sequential = true;
    if (own.some((k) => k.t === 'race' || (k.t === 'task' && (isForm(k) || k.timer))))
      (ir.notes ??= []).push(
        `${s.label}: one after another, since each needs what the ones before it gave, so all wait while one is open. When the user asked for all at the same time, tell them`,
      );
    else if (own.some((k) => k.t === 'task' && !isScript(k) && k.el?.id && !k.el.id.startsWith('bpmn:')))
      (ir.notes ??= []).push(
        `${s.label}: one after another, so that what they add up comes out right. When the user asked for all at the same time, tell them`,
      );
  };
  // what is left counts on what the items before it gave, so the items take turns
  for (const s of all(ir))
    if (s.t === 'loop' && flat(s.steps).some((k) => k.t === 'set' && k.values[0].value.own)) inTurn(s);
  // what every item sets anew is one value, so a step after the loop reads one item's
  for (const s of all(ir))
    if (s.t === 'loop') {
      const own = flat(s.steps),
        roots = (x) => new Set(x.map((n) => n.split('.')[0])),
        after = roots(reads(ir, own)),
        within = roots(reads({ starts: [], anywhere: [], paths: [{ steps: s.steps }] }));
      for (const n of new Set(own.flatMap(setsOf)))
        if (after.has(n) && !within.has(n) && !(s.gives ?? []).some((g) => g.from === n))
          (ir.maybeEmpty ??= []).push(
            `${n}: every ${s.item} sets it, so after the loop only one of them is left. To keep them all, write "${n} = []" before the loop and "${n} = ${n} + <what this one adds>" in it; when one is enough, leave it`,
          );
    }
  for (const h of ir.anywhere) if (!h.interrupting) raise(h.steps); // it runs beside the process, in its own scope
  // steps added to a process that exists: `held` maps the names it holds to { id, type }, and `ids` are the ones it uses
  const held = ir.held ?? new Map(),
    ids = new Set(ir.ids ?? []);
  const id = (label, fallback) => {
    let b =
      latin(label)
        .replace(/\[.*?\]/g, '')
        .replace(/[^A-Za-z0-9 ]/g, ' ')
        .trim()
        .split(/\s+/)
        .slice(0, 5)
        .map((w, i) => (i ? cap(w.toLowerCase()) : w.toLowerCase()))
        .join('') || fallback;
    if (!/^[A-Za-z]/.test(b)) b = fallback + cap(b);
    let x = b,
      n = 2;
    while (ids.has(x)) x = b + n++;
    ids.add(x);
    return x;
  };
  const q = JSON.stringify;
  const vars = new Map(); // name -> declaration line
  // An outline name becomes a variable id: never one of the engine's expression namespaces, never an element's id.
  const safe = new Map();
  // "scores = scores + score" on a list puts one more in it
  const listed = (s, x) => {
    const m = /^=js:\((vars\.\w+) \|\| (?:0|"")\) \+ (.+)$/s.exec(x),
      list = types.get(s.out) === 'array';
    if (!m) return x;
    if (s.values[0].value.items) {
      const had = `(${m[2]} || []).filter((x) => x != null)`;
      return list
        ? `=js:[...(${m[1]} || []), ...${had}]`
        : `=js:${had}.reduce((a, b) => a + b, ${m[1]} || ${types.get(s.out) === 'string' ? '""' : 0})`;
    }
    return list ? `=js:[...(${m[1]} || []), ${m[2]}]` : x;
  };
  const v = (name) => {
    if (held.has(name)) return held.get(name).id;
    if (!safe.has(name)) {
      let x = reserved.has(name.toLowerCase()) ? name + 'Value' : name,
        n = 2;
      const b = x;
      while (ids.has(x)) x = b + n++;
      ids.add(x);
      safe.set(name, x);
    }
    return safe.get(name);
  };
  const taken = new Map(); // process input -> the start's variable that holds it, since only the start reads an input itself
  const path = (name) => {
    const [root, ...rest] = name.split('.'),
      x = v(root);
    return [taken.get(x) ?? x, ...rest].join('.');
  };
  const LIST = /^[A-Za-z_][\w.]*$/;
  for (const s of all(ir)) {
    setsOf(s).forEach(v);
    if (s.t === 'loop' && LIST.test(s.list)) v(s.list.split('.')[0]);
  }
  // a variable's type is what its reads say: a list a "for each" walks, or a value compared with a number or true/false
  const types = new Map([...held].map(([k, h]) => [k, h.type]));
  for (const s of ir.starts) for (const x of s.takes) if (x.type) types.set(x.name, x.type);
  for (const [name, type] of ir.typed ?? []) types.set(name, type);
  for (const s of all(ir)) for (const [name, type] of s.returnTypes ?? []) types.set(name, type);
  const of_ = (loop) => locals.get(loop) ?? locals.set(loop, new Map()).get(loop);
  const declare = (name, extra = '') => {
    if (held.has(name)) return;
    const x = v(name),
      to = inside.has(name) ? of_(inside.get(name)) : vars;
    if (!to.has(x)) to.set(x, `  .var(${q(x)}, ${q(types.get(name) ?? 'string')}${extra})`);
  };
  // values each variable is compared with, so a human task's outcomes are the ones the process branches on
  const compared = {};
  const compare = (cond) => {
    for (const [k, v] of Object.entries(cond?.values ?? {})) (compared[k] ??= []).push(...v);
    return cond;
  };
  for (const s of all(ir))
    for (const arm of s.arms ?? []) if (arm.text && arm.kw !== 'else') arm.cond = compare(condition(arm.text));
  for (const s of all(ir)) if (s.until) s.cond = compare(condition(s.until));
  for (const s of all(ir)) {
    if (s.t === 'loop' && /^[A-Za-z_]\w*$/.test(s.list)) types.set(s.list, 'array');
    if (s.t === 'loop') {
      types.set(`${s.item}.loopCounter`, 'integer');
      for (const x of s.gives ?? []) types.set(x.to, 'array');
    }
    for (const c of [s.cond, ...(s.arms ?? []).map((a) => a.cond)])
      for (const p of c?.parts ?? []) {
        if (p.lhs?.includes('.') && !types.has(p.lhs.split('.')[0])) types.set(p.lhs.split('.')[0], 'object');
        if (p.lhs && !types.has(p.lhs)) {
          if (/^-?\d/.test(p.rhs)) types.set(p.lhs, 'number');
          else if (/^(true|false)$/.test(p.rhs)) types.set(p.lhs, 'boolean');
        }
      }
  }
  // an open step whose result is read by field gives all of it
  const fielded = new Set(
    reads(ir)
      .filter((x) => x.includes('.'))
      .map((x) => x.split('.')[0]),
  );
  for (const s of all(ir)) if (s.t === 'task' && !s.uses && !done(s) && fielded.has(s.out)) s.keep = null;
  // what a step's own resource says about the values it takes and gives beats a guess from how they are read
  for (const s of all(ir)) for (const l of lands(s)) if (l.type) types.set(l.name, l.type);
  // code says what it works on and gives: a name it multiplies, divides or subtracts is a number, `return {` an object
  for (const s of all(ir))
    if (s.script) {
      const code = String(s.script).replace(/'(?:\\.|[^'\\])*'|"(?:\\.|[^"\\])*"|\/\/.*$|\/\*[^]*?\*\//gm, '""');
      for (const m of code.matchAll(/(?:([*/-])\s*)?\bvars\.([A-Za-z_]\w*)(?![\w.[(])(?:\s*([*/-]))?/g))
        if ((m[1] || m[3]) && !types.has(m[2])) types.set(m[2], 'number');
      const gives = new Set([...code.matchAll(/\breturn\s*(\S)/g)].map((m) => ({ '{': 'object', '[': 'array' })[m[1]]));
      if (s.out && gives.size === 1 && [...gives][0] && !types.has(s.out) && !s.sets?.some((x) => x.name === s.out))
        types.set(s.out, [...gives][0]);
      if (s.sets)
        for (const [k, t] of fields(code, (n) => ['number', 'integer'].includes(types.get(n))))
          for (const x of s.sets) if (x.from === k && !types.has(x.name)) types.set(x.name, t);
      if (s.out)
        for (const [k, t] of fields(code, (n) => ['number', 'integer'].includes(types.get(n)))) {
          const x = k ? `${s.out}.${k}` : s.out;
          if (!types.has(x)) types.set(x, t);
        }
    }
  for (const s of all(ir))
    for (const x of s.values ?? []) {
      const t = s.uses?.takes?.[x.name]?.type;
      if (x.value.name && !x.value.name.includes('.') && t && !types.has(x.value.name)) types.set(x.value.name, t);
    }
  for (const s of all(ir))
    for (const x of [...(s.values ?? []).flatMap((x) => valueReads(x.value)), ...(s.shows ?? [])])
      if (x.includes('.') && !types.has(x.split('.')[0])) types.set(x.split('.')[0], 'object');
  for (const s of all(ir))
    if (s.t === 'set' && !types.has(s.out)) {
      const x = s.values[0].value,
        t =
          x.type ??
          (/^[[{]/.test(x.js ?? '') ? (x.js[0] === '[' ? 'array' : 'object') : null) ??
          (x.name
            ? types.get(x.name)
            : x.parts
              ? 'string'
              : x.lit == null
                ? undefined
                : Array.isArray(x.lit)
                  ? 'array'
                  : typeof x.lit);
      if (t) types.set(s.out, t);
    }
  for (const s of all(ir))
    if (s.t === 'set') {
      const x = s.values[0].value.name;
      if (x && !x.includes('.') && !types.has(x) && types.has(s.out)) types.set(x, types.get(s.out));
    }
  for (const s of all(ir))
    for (const c of [s.cond, ...(s.arms ?? []).map((a) => a.cond)])
      for (const p of c?.parts ?? [])
        if (/^[<>]=?$/.test(p.op) && p.rhs[0] === '"' && types.get(JSON.parse(p.rhs)) === 'number' && !types.has(p.lhs))
          types.set(p.lhs, 'number');
  for (const s of all(ir))
    for (const x of s.gives ?? [])
      if (!types.has(x.from)) types.set(x.from, types.get(x.of) === 'array' ? 'any' : (types.get(x.of) ?? 'any'));
  // An error is caught under the name it is raised with: "on error contract rejected" is "fail: Contract rejected".
  const raised = new Map(
    all(ir)
      .filter((s) => s.t === 'end' && s.target?.def === 'bpmn:ErrorEventDefinition')
      .map((s) => [s.label.toLowerCase(), s.label])
      .reverse(),
  );
  for (const s of all(ir)) {
    if (s.t === 'end' && raised.has(s.label.toLowerCase()) && s.target?.def === 'bpmn:ErrorEventDefinition')
      s.label = raised.get(s.label.toLowerCase());
    if (s.code) s.code = raised.get(short(s.code).toLowerCase()) ?? s.code;
  }
  // A step owns the variable it sets, unless another step sets it too, or the form is inside a group or loop, whose
  // variables end with it: then the process owns it, and the step writes it as an update.
  // Items of a loop run side by side, and what the process holds is one for all of them: a name only the loop uses is the loop's
  // own, one for each item. A name that is also used outside it can't be, so then the items take turns.
  const inside = new Map(),
    locals = new Map();
  for (const s of all(ir))
    if (s.t === 'loop' && !s.sequential) {
      const { own, beyond, mixed } = shared(ir, s);
      if (mixed) {
        inTurn(s);
        continue;
      }
      for (const x of own) if (!beyond.has(x) && !held.has(x)) inside.set(x, s); // a loop in a loop comes later, so the innermost one has it
    }
  const setters = new Map(),
    nested = new Set();
  for (const s of all(ir)) for (const x of setsOf(s)) setters.set(x, (setters.get(x) ?? 0) + 1);
  for (const s of all(ir))
    if (s.t === 'block' || s.t === 'loop' || s.t === 'handler') for (const k of flat(s.steps)) nested.add(k);
  for (const h of ir.anywhere) for (const k of flat(h.steps)) nested.add(k);
  const shares = (s, name = s.out) =>
    ir.inner || s.t === 'set' || held.has(name) || setters.get(name) > 1 || nested.has(s);
  // a compared value that is itself a name the outline sets ("roll is comeout") is read as that variable, not as text
  const named = new Set(all(ir).flatMap(setsOf)),
    taking = new Set(ir.starts.flatMap((s) => s.takes.map((x) => x.name)));
  const dated = (n) => {
    const w = n
      .replace(/([a-z\d])([A-Z])/g, '$1_$2')
      .toLowerCase()
      .split(/[_.]/);
    return (
      w.some((x) => /^(date|day|deadline|time|timestamp)$/.test(x)) ||
      /^(due|start|end)$/.test(
        w.length === 1 || !/^(amount|total|balance|sum|cost|price|fee|payment|rent|tax|interest)$/.test(w.at(-2))
          ? w.at(-1)
          : '',
      )
    );
  };
  // what a person answers is one of their buttons, never what a value of the same name holds
  const answers = new Set(
    all(ir)
      .filter((s) => s.el?.id === 'Actions.HITL' || s.target?.element === 'bpmn:UserTask')
      .map((s) => s.out),
  );
  // two values held against each other for size are numbers, unless their names say they are dates: "amount > limit"
  for (const s of all(ir))
    for (const c of [s.cond, ...(s.arms ?? []).map((a) => a.cond)])
      for (const p of c?.parts ?? []) {
        const other = /^[<>]/.test(p.op ?? '') && p.rhs[0] === '"' ? JSON.parse(p.rhs) : null;
        if (other && [other, p.lhs].every((n) => (taking.has(n) || named.has(n)) && !dated(n)))
          for (const n of [other, p.lhs]) if (!types.has(n)) types.set(n, 'number');
      }
  // A name that is read and no step sets comes from whatever starts the process: its caller's input when a plain start
  // takes one, the start's unbound event, or else something the next outline has to give.
  const plain = (s) => s.target?.element === 'bpmn:StartEvent' && !s.target.def && s.el.kind !== 'action';
  ir.starts.forEach((s, i) => {
    s._id = i ? `Event_start${i + 1}` : 'Event_start';
    s.inputs = [];
  });
  let here = ir.paths[0].starts; // the starts of the path being written
  // what comes with an event that starts the process is kept in a variable, which connecting the start fills
  const brought = new Set();
  const arrives = (name, start) => {
    brought.add(name);
    const x = taken.get(v(name)) ?? v(name),
      n = ir.unbound.find((k) => k.id === start._id);
    if (x === v(name)) declare(name);
    if (n) n.sets = [...new Set([...(n.sets ?? []), x])];
    else {
      ir.openValues.push(`${name} (comes with "${start.label}")`);
      (start.brings ??= []).push(name.replace(/([a-z\d])([A-Z])/g, '$1 $2').toLowerCase());
    }
  };
  // Only a start reads an input of the process, so it hands it on in a variable. Two starts that take the same thing, or a step that
  // changes it, share that variable.
  const input = (name, starts, shared = starts.length > 1) => {
    const x = v(name),
      type = types.get(name) ?? 'string',
      free = (b) => {
        let y = b,
          n = 2;
        while (ids.has(y)) y = `${b}${n++}`;
        ids.add(y);
        return y;
      };
    const to = named.has(name) ? x : free(`${x}In`);
    if (to === x) declare(name);
    else taken.set(x, to);
    starts.forEach((s, i) => {
      const own = to === x ? free(`${x}In`) : i ? free(x) : x,
        of = ir.starts.length > 1 ? `elementId: ${q(s._id)}` : '';
      vars.set(
        own,
        `  .input(${q(own)}, ${q(type)}${own === name && !of ? '' : `, { ${[`name: ${q(name)}`, of].filter(Boolean).join(', ')} }`})`,
      );
      s.inputs.push({ name, type, source: `=vars.${own}`, var: to });
    });
    if (to !== x) vars.set(to, `  .var(${q(to)}, ${q(type)}${shared ? '' : `, { elementId: ${q(starts[0]._id)} }`})`);
  };
  // the start says what it takes, and this name is not among it: it would come in empty, so it is told
  const untaken = [],
    unset = [],
    bareJobs = [];
  const read = (name) => {
    if (held.has(name)) return;
    if (brought.has(name)) return;
    if (!named.has(name) && ir.events?.has(name)) {
      if (!vars.has(v(name)) || ir.arrive?.includes(name))
        ir.openValues.push(`${name} (comes with "${ir.events.get(name)}")`);
      return declare(name);
    }
    const by = here.find((s) => plain(s) && !s.takes.length) ?? here.find(plain) ?? ir.starts.find(plain);
    if (!named.has(name) && by) {
      if (!taken.has(v(name))) {
        input(name, [by]);
        if (taking.size || ir.doubtful?.includes(name)) untaken.push(name);
        else (ir.fromTheStart ??= []).push(name);
      }
      return;
    }
    declare(name);
    if (named.has(name)) return;
    const start =
      ir.unbound.find((n) => here.some((s) => s._id === n.id)) ??
      ir.unbound.find((n) => ir.starts.some((s) => s._id === n.id));
    const says = here.length ? here : ir.starts;
    // an event that starts the process brings what the outline says it does, and nothing else
    if (start && !says.some((s) => s.takes.length)) start.sets = [...new Set([...(start.sets ?? []), v(name)])];
    else {
      ir.openValues.push(`${name} (no step sets it)`);
      unset.push(name);
    }
  };
  // What the process gives back is its own output, which only an end event may write; ends that return the same name share it.
  const givenBack = new Map();
  const back = (name, items, end, all_) => {
    const last = (n) => n.split('.').pop(),
      alone = all_.filter((n) => last(n) === last(name)).length < 2;
    const as = alone ? last(name) : name.replace(/\.(.)/g, (_, c) => c.toUpperCase()),
      source = give({ name }, items).replace(/^=js:(vars\.\w+)$/, (x, of) =>
        ir.noYet?.has(name) ? `=js:${of} || false` : x,
      ),
      type = types.get(name) ?? 'string';
    if (!givenBack.has(as)) {
      let x = as + 'Out',
        n = 2;
      while (ids.has(x)) x = `${as}Out${n++}`;
      ids.add(x);
      givenBack.set(as, { x, type, end });
      vars.set(x, '');
    }
    const o = givenBack.get(as);
    if (o.end !== end) o.shared = true;
    vars.set(
      o.x,
      `  .output(${q(o.x)}, ${q(o.type)}, { name: ${q(as)}${o.shared ? '' : `, elementId: ${q(o.end)}`} })`,
    );
    return { name: as, type: o.type, source, var: o.x };
  };
  // A loop is named the way Studio Web names it, `iterator[N]`, and its item is read under `.item`; under any other name the
  // engine gives null, and nothing fails. N is how deep the loop is: a script in `iterator[1]` with no `iterator[0]` around it fails.
  const loops = new Map();
  const item = (root) => (root === 'error' ? caught : `iterator[${loops.get(root)}].item`),
    counter = (x) => x.replace(/\]\.item\.loopCounter\b/g, '].loopCounter');
  // `error` in an "on error" is what went wrong there, unless the outline has a name of its own for it
  let caught = null;
  const usesError = (h) =>
    h.kind === 'error' &&
    !named.has('error') &&
    reads({ starts: [], paths: [{ steps: h.steps }], anywhere: [] }).some((x) => x.split('.')[0] === 'error');
  const within = (as, items, write) => {
    const was = caught;
    caught = as;
    const out = write([...items.filter((x) => x !== 'error'), 'error']);
    caught = was;
    return out;
  };
  const around = ir.around ?? []; // the loops that new steps are put in
  // what went wrong is in the detail; the message only says what kind of step failed
  const wrong = () => `(${caught}.detail || ${caught}.message)`;
  const ref = (name, items) => {
    const [root, ...rest] = name.split('.');
    if (root === 'error' && items.includes(root) && /^(message)?$/.test(rest.join('.'))) return wrong();
    return items.includes(root) ? counter([item(root), ...rest].join('.')) : `vars.${path(name)}`;
  };
  // what the start takes is read as a value where sizes are compared, or where both are of one type: "priority is urgent" is text beside a yes-or-no called urgent
  const like = (p, w) => /^[<>]/.test(p.op) || (types.get(p.lhs) ?? 'string') === (types.get(w) ?? 'string');
  const value = (p, items) => {
    const rhs = p.rhs,
      w = rhs.startsWith('"') ? JSON.parse(rhs) : null;
    return w &&
      !p.quoted &&
      !(/=$/.test(p.op) && !/^[<>]/.test(p.op) && answers.has(p.lhs)) &&
      (named.has(w.split('.')[0]) || (taking.has(w.split('.')[0]) && like(p, w)) || items.includes(w.split('.')[0])) &&
      /^[A-Za-z_][\w.]*$/.test(w)
      ? (items.includes(w.split('.')[0]) || read(w.split('.')[0]), ref(w, items))
      : rhs;
  };
  // code the outline gives, with each variable under the id it got
  const js = (code, items) =>
    counter(
      code.replace(/\bvars\.([A-Za-z_]\w*)(\.message\b)?/g, (m, root, says = '', at) => {
        if (root === 'error' && items.includes(root))
          return says
            ? wrong()
            : /^\s*(\?\.|[.[])/.test(code.slice(at + m.length))
              ? caught
              : `Object.assign({}, ${caught}, { message: ${caught}.detail || ${caught}.message })`;
        if (items.includes(root)) return item(root) + says;
        read(root);
        return `vars.${path(root)}${says}`;
      }),
    );
  // a value the outline gives a step, as the builder takes it
  const give = (x, items) => {
    if (x.type)
      return `=js:${x.js
        .split(/("(?:[^"\\]|\\.)*")/)
        .map((t, i) => (i % 2 ? t : js(t, items)))
        .join('')}`;
    if (x.js) return `=js:${js(x.js, items)}`;
    if (x.name) {
      const root = x.name.split('.')[0];
      if (!items.includes(root)) read(root);
      return `=js:${ref(x.name, items)}`;
    }
    if (x.parts)
      return (
        '=js:' +
        (x.parts[0].name ? '"" + ' : '') +
        x.parts.map((p) => (p.name ? give(p, items).slice(4) : JSON.stringify(p.lit))).join(' + ')
      );
    return literal(x.lit);
  };
  // the engine evaluates any text that starts with "=", at any depth of an object or list
  const literal = (x) =>
    typeof x === 'string'
      ? x.startsWith('=')
        ? `=js:${JSON.stringify(x)}`
        : x
      : Array.isArray(x)
        ? x.map(literal)
        : x && typeof x === 'object'
          ? Object.fromEntries(Object.entries(x).map(([k, y]) => [k, literal(y)]))
          : x;
  // a value put into the middle of a URL is escaped, so a space or a slash in it cannot change the address
  const address = (x, items) =>
    x.parts
      ? '=js:' +
        x.parts
          .map((p, i) =>
            !p.name
              ? JSON.stringify(p.lit)
              : i === 0
                ? give(p, items).slice(4)
                : `encodeURIComponent(${give(p, items).slice(4)})`,
          )
          .join(' + ')
      : x.type
        ? give(x, items).replace(/"(?:[^"\\]|\\.)*"|(?:vars|iterator\[\d+\])\.[\w.$]+/g, (m, at) =>
            m[0] === '"' || at <= 4 ? m : `encodeURIComponent(${m})`,
          )
        : give(x, items);
  // "person.onLeave is yes": what a system gives may be that word or true
  const YES = { '"yes"': true, '"no"': false },
    flag = (p) =>
      /^[=!]=$/.test(p.op) && !p.quoted && !answers.has(p.lhs.split('.')[0]) ? YES[p.rhs.toLowerCase()] : null;
  const either = (p, x) =>
    p.op === '==' ? `(${x} == ${flag(p)} || ${x} == ${p.rhs})` : `(${x} != ${flag(p)} && ${x} != ${p.rhs})`;
  const expr = (c, items) =>
    '=js:' +
    (c.js
      ? js(c.js, items)
      : c.parts
          .map((p) =>
            typeof p === 'string'
              ? p
              : p.rhs === 'null'
                ? `${p.op === '!=' ? '!' : ''}(${ref(p.lhs, items)} == null || ${ref(p.lhs, items)}.length === 0)`
                : typeof flag(p) === 'boolean'
                  ? either(p, ref(p.lhs, items))
                  : `${ref(p.lhs, items)} ${p.op} ${value(p, items)}`,
          )
          .join(' '));
  // a number held against words, or a size against words the process holds no value for, never holds or always does: it is told
  const number = (n) =>
    types.get(n) === 'number' ||
    all(ir).some((s) => s.sets?.some((x) => `${s.out}.${x.from}` === n && types.get(x.name) === 'number'));
  const pointless = (c, items) =>
    c.parts?.some(
      (p) =>
        p.rhs?.[0] === '"' &&
        !/^"\d{4}-\d\d(-\d\d(T[\d:.]+(Z|[+-][\d:]+)?)?)?"$/.test(p.rhs) &&
        value(p, items) === p.rhs &&
        (/^[<>]/.test(p.op) || number(p.lhs)),
    );
  const when = (c, text, gid, items, said = text) => {
    if (c && !pointless(c, items)) {
      if (!c.js) c.reads.filter((r) => !items.includes(r)).forEach(read);
      return expr(c, items);
    }
    const h = id(said, gid) + 'Holds';
    vars.set(h, `  .var(${q(h)}, 'string')`);
    ir.openValues.push(
      /\bmeasured than\b/.test(text)
        ? `${said} (with >, >=, < or <= when both are numbers; with the answer in quotes when it is one)`
        : said,
    );
    ir.conditions.push({ text: said, var: h });
    return `=js:vars.${h} == "true"`;
  };
  const handlers = (line, hs, ind, items) => {
    if (!hs?.length || !line) return line;
    const pad = '  '.repeat(ind + 1), // a handler's path ends on its own, unless it only brings a value to go on with
      path = (h, items) => {
        const own =
          !ended(h.steps) && !h.rejoins ? `\n${pad}      .endEvent(${q(id(h.event + ' done', 'handled'))})` : '';
        return h.steps.length ? `(b) => b\n${chain(h.steps, ind + 3, items)}${own}` : `(b) => b${own}`;
      };
    const calls = hs.map((h) => {
      const hid = id(h.event, 'on');
      if (needsResource(h.el)) unbound(h.event, h.el, hid);
      timed(h, said(h), items);
      heard(h, said(h));
      const errorVar = usesError(h) ? id('failure', 'failure') : undefined;
      return `${pad}  ${boundaryCall(h.el, h.target, { id: hid, name: said(h), timer: h.timer, code: h.code, message: h.message, interrupting: h.interrupting, errorVar }, errorVar ? within(`vars.${errorVar}`, items, (all_) => path(h, all_)) : path(h, items))}`;
    });
    return line.replace(/\)$/, () => `, (t) => t\n${calls.join('\n')}\n${'  '.repeat(ind)})`);
  };
  // a scope's own event sub-processes ("anywhere" handlers) come after its flow, which they are not part of
  const scope = (sid, list, ind, items, loop) => {
    const steps = list.filter((k) => k.t !== 'handler'),
      pad = '  '.repeat(ind + 1);
    const flow = chain(steps, ind + 1, items),
      subs = list
        .filter((k) => k.t === 'handler')
        .map((h) => '\n' + eventSub(h, ind + 1, items))
        .join('');
    return `(sp) => sp.flowMode('sequence')${[...(locals.get(loop)?.values() ?? [])]
      .filter(Boolean)
      .map((x) => `\n${pad}${x.trim()}`)
      .join(
        '',
      )}\n${pad}.startEvent(${q(sid + '_start')})\n${flow}${ended(steps) ? '' : `\n${pad}.endEvent(${q(sid + '_end')})`}${subs}`;
  };
  const eventSub = (h, ind, items) => {
    const sid = id(h.event, 'handler'),
      pad = '  '.repeat(ind);
    if (needsResource(h.el)) unbound(h.event, h.el, sid);
    timed(h, said(h), items);
    heard(h, said(h));
    return `${pad}.eventSubProcess(${q(sid)}, ${eventSubProcessOpts(h.el, h.target, { name: said(h), timer: h.timer, code: h.code, message: h.message, interrupting: h.interrupting })}, (sp) => sp\n${usesError(h) ? within(`JSON.parse(vars.${sid}_Error)`, items, (all_) => chain(h.steps, ind + 1, all_)) : chain(h.steps, ind + 1, items)}${ended(h.steps) ? '' : `\n${pad}  .endEvent(${q(sid + '_end')})`})`;
  };
  // a handler's name is its event: "Claim withdrawn" for "on message claim withdrawn", "After 3 days" for "after 3 days, meanwhile"
  const said = (h) =>
    short(
      h.kind === 'message' || h.kind === 'event'
        ? h.message
        : h.soon
          ? h.event.replace(/^(on timeout|on|after)\s+(?=\S)/i, '').replace(/^on (?=timeout$)/i, '')
          : h.event,
    );
  // an action with no resource yet: the user is told, and connecting it gives it one
  const unbound = (step, el, id, sets, given) =>
    ir.unbound.push({
      step: short(step),
      id,
      type: el.variantOf ?? el.id,
      ...(sets?.length ? { sets } : {}),
      ...(given ? { given } : {}),
    });
  // a timer whose text names no duration it can read waits 1 day, and the user is told
  const lasting = (iso) => (iso === 'P1D' ? '1 day' : iso === 'PT15M' ? '15 minutes' : `${iso.slice(1, -1)} days`);
  const timed = (n, label, items) => {
    if (n.target?.def !== 'bpmn:TimerEventDefinition') return;
    if (n.timer?.name) {
      const x = give({ name: n.timer.name }, items).slice(4);
      n.timer = {
        date: `=js:new Date(${n.timer.away ? `new Date(${x}).getTime() ${n.timer.away < 0 ? '-' : '+'} ${Math.abs(n.timer.away)}` : x}).toISOString()`,
      };
      if (n.first && n.soon) {
        const does = `waits ${lasting(n.first)}`;
        ir.times.push(`"${short(label)}" ${does}`);
        ir.openValues.push(`${short(label)} (no time given, so it ${does} for now)`);
        ir.timeless.push({ step: short(label), does });
      }
    } else if (!n.timer) {
      ir.times.push(`"${short(label)}" waits 1 day`);
      ir.openValues.push(`${short(label)} (no date or duration in it that can be read, so it waits 1 day)`);
      ir.timeless.push({ step: short(label), does: 'waits 1 day' });
    } else if (n.soon) {
      const does = n.timer.cycle ? 'repeats every day' : `waits ${lasting(n.timer)}`;
      ir.times.push(`"${short(label)}" ${does}`);
      ir.openValues.push(`${short(label)} (no time given, so it ${does} for now)`);
      ir.timeless.push({ step: short(label), does });
    } else if (typeof n.timer === 'string' && /\b(business|working)\s+days?\b/i.test(n.src ?? label))
      ir.times.push(`"${short(label)}" counts weekends too`);
    else if (n.timer.clock) {
      if (!n.timer.utc) ir.times.push(`"${short(label)}" is at ${n.timer.clock} UTC`);
    } else if (n.timer.day) ir.times.push(`"${short(label)}" is ${n.timer.date}, the start of that day`);
    else if (typeof n.timer === 'string' && /\bmonths?\b/i.test(n.src ?? label))
      ir.times.push(`"${short(label)}" waits ${n.timer.slice(1, -1)} days`);
  };
  // a plain message waits for whoever sends it, and nothing in the model says who: the user is asked
  const heard = (n, label) => {
    if (
      n.target?.def === 'bpmn:MessageEventDefinition' &&
      n.target.element !== 'bpmn:IntermediateThrowEvent' &&
      n.el.kind !== 'action'
    )
      ir.blanks.push({ step: short(label), lacks: 'what sends it' });
  };
  // Where a step's results go: a variable the step owns takes the result as an output; one that another step also sets, or that
  // outlives the group or loop the step is in, belongs to the process and is updated.
  const outputs = (s, sid) => {
    const job = s.uses?.kind === 'job' || (!s.uses && !done(s) && !/Queue/.test(s.el.id)),
      out = {},
      up = {},
      opts = [],
      own = (x, type, name) =>
        (inside.has(name) ? of_(inside.get(name)) : vars).set(
          x,
          `  .var(${q(x)}, ${q(type ?? 'string')}, { elementId: ${q(sid)} })`,
        );
    const whole = (l) => l.whole && !opts.some((o) => o.startsWith('outputVar: ')),
      spare = (x) => {
        let y = `${x}Result`,
          n = 2;
        while (ids.has(y)) y = `${x}Result${n++}`;
        ids.add(y);
        return y;
      };
    // a job's result is under one name: the variable that keeps all of it, when there is one
    const all_ = job && lands(s).find((l) => l.whole && !(shares(s, l.name) && s.uses?.kind !== 'rule')),
      from = all_ ? v(all_.name) : `${sid}_processResponse`;
    for (const l of lands(s)) {
      const x = v(l.name),
        at = l.from === null ? '' : field(l.from);
      if (!shares(s, l.name) || s.uses?.kind === 'rule') {
        if (whole(l)) {
          opts.push(`outputVar: ${q(x)}`);
          vars.set(x, '');
        } else {
          own(x, l.type ?? types.get(l.name), l.name);
          out[x] = source(l.base, l.from);
        }
        continue;
      }
      declare(l.name);
      if (job) {
        up[x] = `=js:vars.${from}${at}`;
        continue;
      }
      const y = spare(x);
      if (whole(l)) opts.push(`outputVar: ${q(y)}`);
      else out[y] = source(l.base, l.from);
      up[x] = `=js:vars.${y}`;
    }
    const rows = (o) =>
      `{ ${Object.entries(o)
        .map(([k, e]) => `${q(k)}: ${q(e)}`)
        .join(', ')} }`;
    return [
      ...(Object.keys(out).length ? [`outputs: ${rows(out)}`] : []),
      ...(Object.keys(up).length ? [`updates: ${rows(up)}`] : []),
      ...opts,
    ];
  };
  const field = (f) =>
    f
      .split('.')
      .map((k) => (/^[A-Za-z_$][\w$]*$/.test(k) ? `.${k}` : `[${JSON.stringify(k)}]`))
      .join('');
  // a name that is not an identifier has to be read with brackets: `=result.a-b` is a subtraction
  const source = (base, f) =>
    f === null ? `=${base}` : /^[A-Za-z_$][\w$.]*$/.test(f) ? `=${base}.${f}` : `=this[${JSON.stringify(f)}]`;
  const object = (values, items) => `{ ${values.map((x) => `${q(x.name)}: ${s2(give(x.value, items))}`).join(', ')} }`,
    s2 = (x) => q(x);
  // a script sees a loop's item only when it is passed in, and an inner loop's only with the ones around it
  const passed = (code, items) => {
    const own = items.filter((x) => x !== 'error');
    return own.some((x) => new RegExp(`\\bvars\\.${x}\\b`).test(code))
      ? [
          `inputs: { ${[...around, ...own.map((x) => loops.get(x))].map((n) => `'iterator[${n}]': '=iterator[${n}]'`).join(', ')} }`,
        ]
      : [];
  };
  // The line of a step that has all it needs, or null when it is still to be connected.
  const complete = (s, sid, pad, items) => {
    const type = s.el.variantOf ?? s.el.id,
      o = { id: sid, name: s.label, pad },
      w = s.uses;
    // the builder takes no connector call without its required inputs, so one still open is left blank
    if (w?.kind === 'connector')
      return connectedLine(s.el, w, {
        ...o,
        give: [
          `{ ${[...(s.missing ?? []).map((x) => `${q(x.name)}: ${x.type === 'string' ? '""' : '"=js:null"'}`), ...(s.values ?? []).map((x) => `${q(x.name)}: ${w.takes[x.name]?.lookup ? `lookup(${q(w.connectorKey)}, ${q(w.operation)}, ${q(x.name)}).by(${q(w.takes[x.name].by)}, ${q(x.value.lit)})` : q(give(x.value, items))}`)].join(', ')} }`,
          ...outputs(s, sid),
        ],
      });
    if (w)
      return connectedLine(s.el, w, {
        ...o,
        give: [
          ...(s.values?.length ? [`${w.kind === 'queue' ? 'item' : 'input'}: ${object(s.values, items)}`] : []),
          ...outputs(s, sid),
        ],
      });
    if (s.script && (type === 'BPMN.ScriptTask' || s.target.element === 'bpmn:ScriptTask'))
      return connectedLine(s.el, null, {
        ...o,
        give: [`script: ${q(js(s.script, items))}`, ...passed(s.script, items), ...outputs(s, sid)],
      });
    if (type === 'Intsvc.UnifiedHttpRequest' && s.values?.some((x) => x.name === 'url')) {
      const of = (n) => s.values.find((x) => x.name === n),
        under = (n) =>
          s.values.filter((x) => x.name.startsWith(`${n}.`)).map((x) => ({ ...x, name: x.name.slice(n.length + 1) }));
      const parts = [
        ['headers', 'headers'],
        ['query', 'parameters'],
        ['body', 'body'],
      ].flatMap(([n, opt]) =>
        of(n)
          ? [`${opt}: ${q(give(of(n).value, items))}`]
          : under(n).length
            ? [`${opt}: ${object(under(n), items)}`]
            : [],
      );
      return connectedLine(s.el, null, {
        ...o,
        give: [
          `url: ${q(address(of('url').value, items))}`,
          ...(of('method')
            ? [`method: ${q(String(of('method').value.lit ?? of('method').value.name).toUpperCase())}`]
            : []),
          ...parts,
          ...outputs(s, sid),
        ],
      });
    }
    return null;
  };
  // What a person's form shows and asks for.
  const form = (s, sid, items) => {
    const kind = (n) => ({ number: 'number', integer: 'number', boolean: 'boolean' })[types.get(n)] ?? 'string',
      label = (n) =>
        short(
          n
            .split('.')
            .pop()
            .replace(/[A-Za-z]+/g, (w) => ir.spelled?.get(w) ?? w)
            .replace(/([a-z])([A-Z])/g, '$1 $2')
            .replace(/_/g, ' ')
            .toLowerCase(),
        );
    const used = new Set(),
      fid = (n) => {
        let b = n.replace(/\W+/g, '_');
        if (/^action$/i.test(b) || reserved.has(b.toLowerCase())) b += 'Field';
        let x = b,
          k = 2;
        while (used.has(x)) x = b + k++;
        used.add(x);
        return x;
      };
    const up = {},
      fields = [];
    for (const n of s.shows ?? [])
      fields.push({ id: fid(n), label: label(n), type: kind(n), direction: 'input', value: give({ name: n }, items) });
    for (const n of s.asks ?? []) {
      let x = v(n);
      if (shares(s, n)) {
        declare(n);
        let y = `${x}Answer`,
          k = 2;
        while (ids.has(y)) y = `${x}Answer${k++}`;
        ids.add(y);
        up[x] = `=js:vars.${y}`;
        x = y;
      } else vars.set(x, '');
      fields.push({
        id: fid(n),
        label: label(s.askedAs?.[n] ?? n),
        type: kind(n),
        direction: 'output',
        variable: x,
        of: n,
      });
    }
    if (s.holds) {
      declare(s.holds);
      up[v(s.holds)] =
        `=js:({ ${s.asks.map((n) => `${JSON.stringify(s.askedAs?.[n] ?? n)}: vars.${fields.find((f) => f.of === n).variable}`).join(', ')} })`;
    }
    return { fields: fields.map(({ of, ...f }) => f), updates: up };
  };
  // the step's own `on error` runs once the last try has failed
  const again = (line, r) =>
    r && line
      ? line.replace(
          / \}\)$/,
          () => `, retry: { maxRetries: ${r.times}${r.wait ? `, backoff: ${q(r.wait)}` : ''}, allErrors: true } })`,
        )
      : line;
  // a parallel or "any of" split waits for every flow into it, so what can reach it two ways is merged first
  // A deadline that does some work and then goes on goes the way of what the wait was for: the user says whether that is meant.
  const passes = (list, after = null) =>
    list.forEach((s, i) => {
      const next = list[i + 1] ?? after;
      // a wait, or a person's task whose answer has no name: nothing in the process says later that the deadline took its place
      const waited = s.waits || (s.t === 'task' && isForm(s) && !setsOf(s).length),
        cuts = s.t === 'race' && s.arms.some((a) => a.cuts),
        kept = waited || cuts;
      if ((s.t === 'race' || waited) && next && (next.t !== 'end' || (kept && next.label !== 'Done'))) {
        const late = (a) => !!a.timer || a.target?.def === 'bpmn:TimerEventDefinition',
          others = waited ? [] : s.arms.filter((a) => !late(a) && !ended(a.steps));
        const told = new Set([...others.flatMap((a) => flat(a.steps).flatMap(setsOf)), ...(ir.events?.keys() ?? [])]),
          splits =
            !waited &&
            [next, ...(next.arms ?? [])].some((x) => (x.cond?.reads ?? []).some((n) => told.has(n.split('.')[0])));
        // another person who does it instead is what the deadline is for
        const instead = (a) => flat(a.steps).some((k) => setsOf(k).length || (waited && k.t === 'task' && isForm(k)));
        for (const a of (waited || others.length) && !splits ? (waited ? (s.handlers ?? []) : s.arms) : [])
          if (
            late(a) &&
            ((!a.cuts && !waited) || a.rejoins) &&
            !a.goesOn &&
            a.steps.length &&
            !ended(a.steps) &&
            !instead(a)
          ) {
            const step = short(a.event),
              then = `goes on with "${short(next.label ?? next.arms?.[0]?.says ?? next.src ?? 'the next step')}"`;
            ir.openValues.push(
              `${step} (${then}, as if what it waited for had come: end its lines with "end: <name>", "fail: <what went wrong>" or "stop everything", or with "go on" when going on is meant)`,
            );
            ir.blanks.push({ step, lacks: `what happens after it, since for now it ${then}` });
          }
      }
      if (s.t === 'loop' || s.t === 'repeat') passes(s.steps);
      else if (s.steps) passes(s.steps, next);
      for (const l of [...(s.branches ?? []), ...(s.arms ?? []).map((a) => a.steps)]) passes(l, next);
      for (const h of s.handlers ?? []) passes(h.steps);
    });
  const twoWays = (s) => s?.handlers?.some((h) => h.rejoins);
  const merge = (ind) =>
    `${'  '.repeat(ind)}.choose(${q(id('goes on', 'merge'))}, [{ otherwise: true, body: (b) => b }])`;
  function chain(steps, ind, items = []) {
    return steps
      .map((s, at) => {
        const pad = '  '.repeat(ind);
        if ((s.t === 'fork' || s.inclusive) && twoWays(steps[at - 1]))
          return `${merge(ind)}\n${chain([s], ind, items)}`;
        if (s.t === 'set') {
          const sid = (s._id = id(s.label, 'set')),
            to = s.until ? when(s.cond, s.until, sid, items) : listed(s, give(s.values[0].value, items));
          declare(s.out);
          return `${pad}.task(${q(sid)}, { name: ${q(s.label)}, set: { ${q(v(s.out))}: ${q(typeof to === 'string' ? to : `=js:${JSON.stringify(to)}`)}${s.values[0].value.again ? `, ${q(v(s.values[0].value.items))}: "=js:[]"` : ''} } })`;
        }
        if (s.t === 'task') {
          const sid = (s._id = id(s.label, 'step')),
            o = { id: sid, name: s.label, pad, timer: s.timer, message: s.message, outcomes: [T.done] };
          if (s.out) {
            if ((s.el.variantOf ?? s.el.id) === 'Actions.HITL') {
              const vals = [
                ...new Map(
                  [...(compared[s.out] ?? []), ...(s.buttons ?? [])].map((x) => [x.toLowerCase(), x]).reverse(),
                ).values(),
              ].reverse(); // "if approve / else if reject / else": the last way needs a button too, and the user says what it is called
              const third =
                vals.length > 1 &&
                all(ir).some((k) => {
                  const ways = (k.arms ?? []).filter((a) => a.kw && a.kw !== 'else'),
                    rest = k.arms?.find((a) => a.kw === 'else');
                  return (
                    rest?.steps.some((x) => x.t !== 'end') &&
                    ways.length &&
                    ways.every((a) => a.cond?.values?.[s.out]) &&
                    vals.every((x) =>
                      ways.some((a) => a.cond.values[s.out].some((y) => y.toLowerCase() === x.toLowerCase())),
                    )
                  );
                });
              if (third) {
                ir.blanks.push({ step: s.label, lacks: `what its third button says (now "${T.other}")` });
                vals.push(T.other);
              }
              o.outcomes =
                vals.length > 1 ? vals : [...vals, vals.length ? (opposite(vals[0], T.lang) ?? T.other) : T.done];
              o.outcomeVar = v(s.out);
              o.shared = shares(s);
              declare(s.out, o.shared ? '' : `, { elementId: ${q(sid)} }`);
            } else if ((s.el.variantOf ?? s.el.id) === 'Maestro.ReceiveMessageEvent' && !shares(s)) {
              o.outputVar = v(s.out);
              vars.set(o.outputVar, '');
            } else if (!s.uses && !done(s) && !takesGiven(s.el)) {
              declare(s.out);
              if (!needsResource(s.el)) ir.openValues.push(`${s.out} (set by "${s.label}")`);
            }
          }
          if ((s.el.variantOf ?? s.el.id) === 'Actions.HITL' && (s.shows || s.asks)) o.form = form(s, sid, items);
          timed(s, s.label, items);
          heard(s, s.message ?? s.label);
          o.timer = s.timer;
          // what an open step is to be given is known already, so the process holds it, and asks its caller for what nothing sets
          if (!s.uses && !done(s))
            for (const n of [...(s.values ?? []).flatMap((x) => valueReads(x.value)), ...(s.tells ?? [])]) {
              const root = n.split('.')[0];
              if (!items.includes(root)) read(root);
            }
          const whole = complete(s, sid, pad, items);
          for (const x of s.tells ?? []) ir.openValues.push(`${s.label}: has to say ${x}`);
          for (const x of s.vague ?? []) ir.openValues.push(`${s.label}: ${x}`);
          if (whole) for (const x of s.missing ?? []) ir.openValues.push(`${s.label}: ${x.says}`);
          if (whole) return handlers(again(whole, s.retry), s.handlers, ind, items);
          // what it is to be given stays with it: in the step where that has a place, else beside what it needs in the result file
          if (needsResource(s.el) && takesGiven(s.el)) {
            if (s.values?.length) o.given = object(s.values, items);
            // an agent or a queue item always has something to work on; a robot may not, unless something the start takes is left over
            else if (
              !s.tells?.length &&
              (vars.size || ir.starts.some((x) => !plain(x) && x.target?.def !== 'bpmn:TimerEventDefinition'))
            ) {
              if (/AgentJob|QueueItem/.test(s.el.id))
                ir.openValues.push(`${s.label}: nothing goes in yet; add what it works on`);
              else bareJobs.push(s.label);
            }
            o.keeps = outputs(s, sid);
          }
          if (needsResource(s.el))
            unbound(
              s.label,
              s.el,
              sid,
              setsOf(s).map(v),
              s.values?.length && !o.given
                ? Object.fromEntries(s.values.map((x) => [x.name, give(x.value, items)]))
                : undefined,
            );
          const sends = (s.el.variantOf ?? s.el.id) === 'Maestro.SendMessageEvent',
            own = (n) =>
              (sends || (s.el.variantOf ?? s.el.id) === 'Maestro.ReceiveMessageEvent') &&
              s.values?.find((x) => x.name.toLowerCase() === n)?.value,
            key = own('reference');
          if (key) o.reference = String(give(key, items));
          // what is sent may have a `message` in it: only one word is the name it is sent under
          const called = own('message')?.lit,
            isName = called && !(sends && (s.message || /\s/.test(String(called))));
          if (isName) o.message = String(called);
          const content = sends
            ? (s.values ?? []).filter(
                (x) => x.name.toLowerCase() !== 'reference' && !(isName && x.name.toLowerCase() === 'message'),
              )
            : [];
          if (content.length) o.given = object(content, items);
          const empty = key ? null : blank(s.el, s.target);
          if (empty) {
            ir.openValues.push(
              `${s.label} (${empty}${/reference/.test(empty) ? ': add "reference = <a value both sides know>"' : ''})`,
            );
            ir.blanks.push({ step: s.label, lacks: LACKS[empty] });
          }
          return handlers(again(stepLine(s.el, s.target, o), s.retry), s.handlers, ind, items);
        }
        if (s.t === 'end') {
          s._id = id(s.label, 'end');
          if (needsResource(s.el)) unbound(s.label, s.el, s._id + '_send');
          const empty = s.el.kind === 'action' && blank(s.el, s.target);
          if (empty) {
            ir.openValues.push(
              `${s.label} (${empty}: send it in a step before a plain end, with "reference = <a value both sides know>")`,
            );
            ir.blanks.push({ step: s.label, lacks: LACKS[empty] });
          }
          return endLine(s.el, s.target, {
            id: s._id,
            name: s.label,
            pad,
            returns: s.returns?.map((n) => back(n, items, s._id, s.returns)),
          });
        }
        if (s.t === 'fork')
          return `${pad}.fork(${q((s._id = id('parallel', 'fork')))}, [\n${s.branches.map((b) => `${pad}  (b) => b\n${chain(b, ind + 2, items)}${twoWays(b.at(-1)) ? `\n${merge(ind + 2)}` : ''},`).join('\n')}\n${pad}])`;
        if (s.t === 'race') {
          const rid = (s._id = id('wait for first', 'race'));
          const arm = (a) => {
            const aid = id(a.event, 'event');
            if (needsResource(a.el)) unbound(a.event, a.el, aid);
            timed(a, a.event, items);
            heard(a, a.message ?? a.event);
            return raceArmLine(a.el, a.target, {
              pad: pad + '    ',
              id: aid,
              name: short(a.event),
              timer: a.timer,
              message: a.message ?? a.event,
            });
          };
          return `${pad}.race(${q(rid)}, [\n${s.arms.map((a) => `${pad}  (b) => b\n${arm(a)}${a.steps.length ? '\n' + chain(a.steps, ind + 2, items) : ''}${a.cuts && !a.rejoins && !ended(a.steps) ? `\n${pad}    .endEvent(${q(id(a.event + ' done', 'handled'))})` : ''},`).join('\n')}\n${pad}])`;
        }
        if (s.t === 'loop' || s.t === 'block') {
          const sid = (s._id = id(s.label, 'block')),
            inner = s.t === 'loop' ? [...items, s.item] : items;
          let loop = '';
          const n = Math.max(-1, ...around, ...items.map((x) => loops.get(x) ?? -1)) + 1,
            outer = loops.get(s.item);
          if (s.t === 'loop') {
            const list = LIST.test(s.list) ? s.list : id(s.list, 'list');
            if (!items.includes(list.split('.')[0])) read(list.split('.')[0]);
            loop = `, loop: { collection: ${q(`=js:${ref(list, items)}`)}, itemVar: ${q(`iterator[${n}]`)}${s.sequential ? ', sequential: true' : ''} }`;
          }
          if (s.t === 'loop') loops.set(s.item, n);
          const body = scope(sid, s.steps, ind, inner, s);
          if (s.t === 'loop') loops.set(s.item, outer);
          // "vars" is the item's own here; "result.vars" gives null for every item, with no error (seen in real runs)
          const gives = (s.gives ?? []).map((x) => {
            declare(x.to);
            return { name: v(x.to), type: 'array', source: `=vars.${v(x.from)}`, var: v(x.to), custom: true };
          });
          if (gives.length)
            loop += `, payload: { type: 'BPMN.Variables', tag: 'uipath:mapping', outputRows: ${JSON.stringify(gives)} }`;
          return handlers(
            `${pad}.subProcess(${q(sid)}, ${body}, { name: ${q(s.label)}${loop} })`,
            s.handlers,
            ind,
            items,
          );
        }
        if (s.t === 'repeat') {
          // a parallel or "any of" split waits for every flow into it, so going back needs a merge in front of it: a
          // decision with one way out, since the builder takes no bare gateway inside a branch
          const split = s.steps[0]?.t === 'fork' || s.steps[0]?.inclusive,
            merge = split ? id('again', 'again') : null;
          const inner = chain(s.steps, ind, items),
            first = (s._id = merge ?? s.steps[0]?._id);
          const body = (split ? `${pad}.choose(${q(merge)}, [{ otherwise: true, body: (b) => b }])\n` : '') + inner;
          if (ended(s.steps)) return body; // refused by the outline check; kept so emit never throws
          const gid = id(s.says ?? says(s.until), 'until');
          return `${body}\n${pad}.choose(${q(gid)}, [\n${pad}  { when: ${q(when(s.cond, s.until, gid, items, s.says))}, label: ${q(T.done)}, body: (b) => b },\n${pad}  { otherwise: true, label: ${q(T.again)}, body: (b) => b${first ? `.goto(${q(first)})` : ''} },\n${pad}], { name: ${q(short(s.says ?? says(s.until)) + '?')} })`;
        }
        // if / else if / else, or "any of"
        const gid = (s._id = id(s.arms[0]?.says ?? s.arms[0]?.text ?? 'decision', 'decision'));
        const arms = s.arms.map(
          (a) =>
            `${pad}  { ${a.kw === 'else' ? 'otherwise: true' : `when: ${q(when(a.cond, a.text, gid, items, a.says))}`}, label: ${q(short(a.says ?? a.text))}, body: ${a.steps.length ? `(b) => b\n${chain(a.steps, ind + 2, items)}` : '(b) => b'} },`,
        );
        if (!s.arms.some((a) => a.kw === 'else'))
          arms.push(`${pad}  { otherwise: true, label: ${q(T.otherwise)}, body: (b) => b },`);
        return `${pad}.choose(${q(gid)}, [\n${arms.join('\n')}\n${pad}], { name: ${q(short(s.arms[0]?.says ?? s.arms[0]?.text ?? 'Decision') + '?')}${s.inclusive ? ', inclusive: true' : ''} })`;
      })
      .filter(Boolean)
      .join('\n');
  }
  ir.unbound = [];
  ir.onlyEnds ??= [];
  ir.openValues = [...(ir.maybeEmpty ?? [])];
  ir.conditions = [];
  ir.blanks = [];
  ir.timeless = [];
  ir.times = [...ir.startTimes];
  for (const s of ir.starts)
    if (s.without)
      ir.openValues.push(
        `${s.without.join(', ')} (nothing brings ${s.without.length > 1 ? 'them' : 'it'} when "${s.label}" starts the process: find ${s.without.length > 1 ? 'them' : 'it'} in a step first)`,
      );
  for (const s of ir.starts) if (needsResource(s.el)) unbound(s.label, s.el, s._id);
  for (const s of ir.starts)
    if (s.untimed) {
      ir.openValues.push(`${s.label} (no time given, so it runs every day for now)`);
      ir.timeless.push({ step: s.label, does: 'runs every day' });
    }
  for (const name of new Set(ir.starts.flatMap((s) => s.takes.map((x) => x.name)))) {
    const by = ir.starts.filter((s) => s.takes.some((x) => x.name === name)),
      own = by.filter(plain);
    if (own.length) input(name, own, by.length > 1);
    by.filter((s) => !plain(s)).forEach((s) => arrives(name, s));
  }
  for (const s of ir.starts)
    if (s.brings) {
      ir.blanks.push({
        step: s.label,
        lacks: `what sends it, with ${s.brings.join(', ').replace(/, ([^,]*)$/, ' and $1')}`,
      });
      delete s.brings;
    } else heard(s, s.label);
  // each path with the start it opens on; other starts of it lead into the same place, through a merge
  const parts = ir.paths.map((p) => {
    here = p.starts;
    const merge = here.length > 1 ? id('started', 'started') : null,
      steps = chain(p.steps, 1),
      end = ended(p.steps) ? '' : `\n  .endEvent(${q(id(ir.end, 'done'))}, { name: ${q(ir.end)} })`;
    return { p, merge, steps, end };
  });
  here = ir.starts;
  const subs = ir.anywhere.map((h) => eventSub(h, 1, []));
  const used = new Set(reads(ir).map((n) => n.split('.')[0])),
    idle = ir.starts
      .filter(plain)
      .flatMap((s) => s.takes.map((x) => x.name))
      .filter((n) => !used.has(n));
  if (idle.length && bareJobs.length)
    ir.openValues.push(
      `${[...new Set(idle)].join(', ')} (the start takes ${idle.length > 1 ? 'them' : 'it'} and nothing reads ${idle.length > 1 ? 'them' : 'it'}, while nothing goes into ${bareJobs.map((x) => `"${x}"`).join(', ')}: write under a step what it works on)`,
    );
  if (untaken.length) {
    ir.openValues.push(
      ...untaken.map(
        (n) => `${n} (nothing sets it and no "take" names it: correct the name, set it in a step, or add it to "take")`,
      ),
    );
  }
  const nowhere = [...untaken, ...unset].map((n) => n.replace(/([a-z\d])([A-Z])/g, '$1 $2').toLowerCase());
  if (nowhere.length)
    ir.blanks.push({
      step: ir.starts[0]?.label ?? ir.name,
      lacks: `where ${nowhere.join(', ').replace(/, ([^,]*)$/, ' and $1')} ${nowhere.length > 1 ? 'come' : 'comes'} from`,
    });
  for (const h of all(ir))
    if (h.counts) {
      const step = h.t === 'handler' ? said(h) : short(h.event),
        now =
          h.counts === 'round'
            ? ['starts again each round', 'covers all rounds']
            : ['covers all rounds', 'starts again each round'];
      ir.openValues.push(
        `${step} (${now[0]} for now: end its line with ", each round:" or ", in all:" to say what is meant)`,
      );
      ir.blanks.push({ step, lacks: `whether it ${now[0]}, as it does now, or ${now[1]}` });
    }
  ir.paths.forEach((p) => passes(p.steps));
  ir.anywhere.forEach((h) => passes(h.steps));
  const lookups = all(ir).some((s) =>
    Object.keys(s.uses?.takes ?? {}).some((k) => s.uses.takes[k].lookup && s.values?.some((x) => x.name === k)),
  );
  const bindings = [
    ...new Map(
      all(ir)
        .filter((s) => s.uses?.rows)
        .map((s) => [s.uses.binding, s.uses.rows]),
    ).values(),
  ]
    .flat()
    .map(([b, o]) => `  .binding(${q(b)}, ${q(o)})\n`)
    .join('');
  const begin = (s) => startLine(s.el, s.target, { id: s._id, name: s.label, cycle: s.cycle, inputs: s.inputs });
  // one interval cannot name several days of the week, so it starts every day and ends at once on the others
  const onDays = (s, go) => {
    if (!s.days && !s.only) return '';
    const name = s.only ? short(s.label) : days(s.days, T.lang),
      runs = [
        ...(s.days ? [`${JSON.stringify(s.days)}.indexOf(new Date().getUTCDay()) >= 0`] : []),
        ...(s.only ? [s.only] : []),
      ].join(' && ');
    return `\n  .choose(${q(id('runs today', 'today'))}, [\n    { when: ${q(`=js:${runs}`)}, label: ${q(name)}, body: (b) => b${go} },\n    { otherwise: true, label: ${q(T.otherwise)}, body: (b) => b.endEvent(${q(id('no run today', 'off'))}, { name: ${q(T.off)} }) },\n  ], { name: ${q(`${name}?`)} })`;
  };
  const body = parts
    .map(({ p, merge, steps, end }) =>
      [
        begin(p.starts[0]) + onDays(p.starts[0], ''),
        ...(merge ? [`  .choose(${q(merge)}, [{ otherwise: true, body: (b) => b }])`] : []),
        steps + end,
        ...p.starts
          .slice(1)
          .map((s) => begin(s) + (onDays(s, `.goto(${q(merge)})`) || `\n  .sequenceFlow(${q(s._id)}, ${q(merge)})`)),
      ].join('\n'),
    )
    .join('\n');
  return `import { bpmn } from '@uipath/maestro-builder-sdk/bpmn';${lookups ? "\nimport { lookup } from '@uipath/maestro-builder-sdk';" : ''}

export default bpmn(${q(seed.processId ?? 'Process_1')})
  .name(${q(ir.name)})
${seed.entryPointId ? `  .metadata({ entryPointId: ${q(seed.entryPointId)}${seed.migrationVersion ? `, migrationVersion: ${q(seed.migrationVersion)}` : ''} })\n` : ''}  .flowMode('sequence')
${bindings}${[...vars.values()]
    .filter(Boolean)
    .map((x) => x + '\n')
    .join('')}${body}
${subs.join('\n')}${subs.length ? '\n' : ''}  .build();
`;
}
