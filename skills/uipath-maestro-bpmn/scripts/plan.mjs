// What each step takes and gives, read from the outline and from what its resource declares. Pure: no network.
import { all, ended, flat } from './elements.mjs';
import { isActivity, takesGiven } from './recipes.mjs';
import { condition, valueReads, pieces, short, APP, OWN } from './outline.mjs';
import { PATTERN, bare, gives, ofError, strays, fieldless, unheld } from './code.mjs';
import { language } from './language.mjs';

const typeOf = (s) => s.el?.variantOf ?? s.el?.id;
export const isForm = (s) => typeOf(s) === 'Actions.HITL',
  isScript = (s) => typeOf(s) === 'BPMN.ScriptTask' || s.target?.element === 'bpmn:ScriptTask',
  isHttp = (s) => typeOf(s) === 'Intsvc.UnifiedHttpRequest';
// True when a step that needs no resource has its content: code, or a request.
export const done = (s) => (isScript(s) && !!s.script) || (isHttp(s) && !!s.values?.some((x) => x.name === 'url'));
// Every variable a step sets.
export const setsOf = (s) => [
  ...new Set(
    [
      s.out,
      s.holds,
      ...(s.sets ?? []).map((x) => x.name),
      ...(s.gives ?? []).map((x) => x.to),
      ...(s.asks ?? []),
    ].filter(Boolean),
  ),
];
// Where each result of a step goes: { name, base, from, type }; `from` null is the whole result.
export function lands(s) {
  // what an open step will give isn't known, so its result is looked for under the name the process keeps it by
  if (!s.uses && !done(s))
    return s.t === 'task' && s.el && takesGiven(s.el)
      ? [
          ...(s.out
            ? [{ name: s.out, base: 'result', from: s.keep === null ? null : s.out, whole: s.keep === null }]
            : []),
          ...(s.sets ?? [])
            .filter((x) => x.name !== s.out)
            .map((x) => ({ name: x.name, base: 'result', from: x.from, whole: x.from === null })),
        ]
      : [];
  const base = s.uses
    ? s.uses.kind === 'connector'
      ? 'response'
      : 'result'
    : isScript(s)
      ? 'result.response'
      : 'response.body';
  const gives = s.uses?.gives ?? {},
    row = (name, from) => ({
      name,
      base,
      from,
      type: from === null ? (isScript(s) ? undefined : 'object') : (gives[from]?.type ?? gives[from]),
    });
  const kept = (s.sets ?? []).map((x) =>
    x.status ? { name: x.name, base: 'response', from: 'code', type: 'number' } : row(x.name, x.from),
  );
  if (s.out && !kept.some((k) => k.name === s.out) && s.keep !== undefined) kept.push(row(s.out, s.keep));
  // the builder keeps a whole result in a variable of its own (`outputVar`), except a script's
  return kept.map((k) => ({ ...k, whole: k.from === null && !isScript(s) }));
}

// Who began the process, or whom it is about.
const STARTER =
  /^(submitter|requester|requestor|initiator|creator|author|applicant|claimant|employee|originator|sender)$/i;
// The outline's lines that read a name in a way the process cannot follow, one message each. `held` has the names a process
// that exists already holds. Run once the elements are known, before anything is written.
const PRESSED = /^(decision|outcome|result|status|action|answer|response|choice)$/i;
// Who did a person's step is not known to the process.
const partsOf = (n) =>
  n
    .replace(/([a-z])([A-Z])/g, '$1_$2')
    .toLowerCase()
    .split(/[_.]/);
const WHO = {
  test: (n) =>
    /(^|[._])((approver|reviewer|assignee|user)(name|id|email)|(approved|completed|reviewed|rejected|decided|done|signed)by)$/i.test(
      n,
    ) ||
    partsOf(n).some((w) =>
      /^(who|by|person|user|username|approver|reviewer|signer|assignee|actor|completedby|approvedby)$/.test(w),
    ),
};
// Compared with another value the process holds, these say who somebody is too: "approval.email is not claim.email".
const IDENTITY = {
  test: (n) => WHO.test(n) || partsOf(n).some((w) => /^(email|mail|name|id|manager|owner|role|login)$/.test(w)),
};
export function misread(ir, held = new Map()) {
  const errors = [],
    every = all(ir);
  const failing = new Set(
      [...ir.anywhere, ...every.flatMap((s) => s.handlers ?? [])]
        .filter((h) => h.kind === 'error')
        .flatMap((h) => flat(h.steps)),
    ),
    holds = [
      ...held.keys(),
      ...takes(ir),
      ...(ir.events?.keys() ?? []),
      ...every.flatMap((s) => [
        ...setsOf(s),
        ...(s.picks ?? []).map((x) => x.name),
        ...(s.t === 'loop' ? [s.item] : []),
      ]),
    ];
  for (const s of every) if (s.t === 'task' && isScript(s) && !s.bind) errors.push(...code(s));
  errors.push(...every.filter((s) => s.script && s.sets).flatMap(kept));
  // the loop a step is in, whose count its code may read by its bare name
  const loopOf = new Map();
  for (const s of every) if (s.t === 'loop') for (const k of flat(s.steps)) loopOf.set(k, s.item);
  // `iterator` is how the engine calls the loop's item: said by the item's own name, it reaches the step
  const around = new Map();
  (function walk(steps, over) {
    for (const s of flat(steps)) {
      if (!(around.get(s)?.length > over.length)) around.set(s, over);
      if (s.t === 'loop') walk(s.steps, [...over, s.item]);
    }
  })([...ir.paths.flatMap((p) => p.steps), ...ir.anywhere.flatMap((h) => h.steps)], []);
  const reach = (s, x, where) => {
    if (!x || !/\biterator\b|\bloopCounter\b/.test(x)) return x;
    const over = around.get(s) ?? [],
      at = `line ${where.n ?? s.n} "${where.src ?? s.src}"`;
    if (over.length && /\bloopCounter\s*\+\s*1\b/.test(x))
      errors.push(
        `${at}: loopCounter starts at 1, so the first is "loopCounter" and not "loopCounter + 1"; when one more than the count is meant, write "1 + loopCounter"`,
      );
    return x.replace(/(?<![\w$.])(?:vars\.)?iterator(?:\[(\d+)\])?\.(item|loopCounter)\b/g, (m, n, k) => {
      const item = over[over.length > 1 && n !== undefined ? n : over.length - 1];
      if (!item) {
        errors.push(`${at}: only a step in a "for each" has an item to read`);
        return m;
      }
      return `vars.${item}${k === 'item' ? '' : '.loopCounter'}`;
    });
  };
  for (const s of every) {
    s.script = reach(s, s.script, s);
    if (s.script === undefined) delete s.script;
    for (const v of s.values ?? []) {
      if (v.value?.js) {
        v.value.js = reach(s, v.value.js, v);
        if (v.value.type && around.get(s)?.length && !holds.includes('loopCounter'))
          v.value.js = v.value.js.replace(/\bvars\.loopCounter\b/g, `vars.${around.get(s).at(-1)}.loopCounter`);
      }
      if (around.get(s)?.length && !holds.includes('loopCounter'))
        for (const x of [v.value, ...(v.value?.parts ?? [])])
          if (x?.name === 'loopCounter') x.name = `${around.get(s).at(-1)}.loopCounter`;
    }
    for (const [o, k] of [[s, 'until'], ...(s.arms ?? []).map((a) => [a, 'text'])])
      if (/\bjs:/.test(o[k] ?? '')) o[k] = reach(s, o[k], o);
  }
  // its own result is what the process holds before the step, unless the code makes a value of that name
  const makes = (s) =>
    !s.out ||
    new RegExp(`(?<![\\w$.])${s.out}\\s*(=(?![=>])|[-+*/]=|\\+\\+|--)`).test(s.script) ||
    !holds.some((n, i) => n === s.out && holds.indexOf(n) !== i);
  for (const s of every)
    if (s.script) {
      const counts = loopOf.get(s) && !holds.includes('loopCounter') ? ['loopCounter'] : [];
      s.script = bare(
        s.script,
        new Set([...holds.filter((n) => n !== s.out || !makes(s)), ...counts, ...(failing.has(s) ? ['error'] : [])]),
      );
      if (counts.length) s.script = s.script.replace(/\bvars\.loopCounter\b/g, `vars.${loopOf.get(s)}.loopCounter`);
      for (const n of unheld(s.script))
        errors.push(
          `line ${s.n} "${s.src}": its code reads "${n}", and nothing sets that. When a step gives it, write "${n} = " in front of that step; when the start brings it, add it to the "take" line`,
        );
      // code that gives back a value of the process changed it, and only what a step gives is kept
      const gave = !s.out && !s.sets?.length && !s.bind && /\breturn\s+vars\.(\w+)\s*;?\s*$/.exec(s.script)?.[1];
      if (gave && every.some((k) => k !== s && setsOf(k).includes(gave))) s.out = gave;
    }
  for (const s of every) if (isHttp(s) && !s.uses) errors.push(...statuses(s, every));
  for (const s of every) if (isHttp(s) && s.sets) errors.push(...answered(s, every));
  const answers = every
    .filter((s) => isHttp(s) && !s.uses)
    .flatMap(setsOf)
    .filter((n) => every.filter((s) => setsOf(s).includes(n)).length === 1);
  for (const s of every) if (s.script) s.script = opened(s.script, answers);
  // a condition or a value written as code reads the process the way a script does
  const names = new Set(holds),
    own = names.has('error');
  for (const s of every)
    for (const [x, k, line] of [
      ...(s.arms ?? []).map((a) => [a, 'text']),
      [s, 'until'],
      ...[...(s.values ?? []), { value: s.assign }]
        .filter((v) => v.value?.js && !v.value.type)
        .map((v) => [v.value, 'js', v]),
    ]) {
      const m = k === 'js' ? [x.js, '', x.js] : /^((?:.+?,\s*)?js:\s*)(.+)$/s.exec(x[k] ?? '');
      if (!m) continue;
      const code = bare(m[2], failing.has(s) ? new Set([...names, 'error']) : names),
        lost = strays(code);
      x[k] = m[1] + code;
      if (lost.length)
        errors.push(
          `line ${(line ?? x).n ?? s.n} "${(line ?? x).src ?? s.src ?? x[k]}": the process holds no ${lost.map((n) => `"${n}"`).join(' or ')}. Write a name the process holds, or "vars.<name>" for one its start brings`,
        );
    }
  // in an "on error", `error` is what went wrong there, however the code spells it
  if (!own)
    for (const s of failing) {
      const fix = (o, k) => {
        if (o?.[k] && !names.has('Error')) o[k] = ofError(o[k]);
      };
      fix(s, 'script');
      for (const x of s.values ?? []) fix(x.value, 'js');
      fix(s.assign, 'js');
      for (const a of s.arms ?? []) if (/\bjs:/.test(a.text ?? '')) fix(a, 'text');
      if (/\bjs:/.test(s.until ?? '')) fix(s, 'until');
    }
  // two plain starts that bring the same are one: whoever fills in the form, the process is called the same way
  const brings = (s) => [...new Set(s.takes.map((x) => x.name))].sort().join();
  for (const { starts } of ir.paths)
    starts.forEach((s, i) => {
      const same = starts
        .slice(0, i)
        .find(
          (k) =>
            k.pin === 'bpmn:StartEvent' &&
            s.pin === k.pin &&
            (brings(k) === brings(s) || !k.takes.length || !s.takes.length),
        );
      if (same)
        errors.push(
          `line ${s.n} "${s.src}": this starts the process the same way as line ${same.n} does, so leave it out, and keep one "when" line with one "take" line under it. Another person who fills in the same form is no second start`,
        );
    });
  // a plain start is somebody or something that calls the process, and the calendar calls nobody
  for (const s of ir.starts) {
    const x =
      s.pin === 'bpmn:StartEvent' &&
      /(?<![\p{L}-])(day|week|weekend|month|quarter|year|morning|evening|night)(?![\p{L}-])/iu.exec(
        s.trigger ?? '',
      )?.[1];
    if (x)
      (ir.maybeEmpty ??= []).push(
        `${s.label} (line ${s.n}): this starts only when somebody starts it. When the ${x} itself starts it, end the line with [bpmn:StartEvent|bpmn:TimerEventDefinition], and the user is asked for the time`,
      );
  }
  // an app's event needs an app: a form on the company's own site has none, and the user would be asked for it
  const by = (s) =>
    s.trigger?.replace(/^./u, (c) => (/^\p{Lu}\p{Ll}/u.test(s.trigger) ? c.toLowerCase() : c)) ??
    s.label.replace(/^./u, (c) => c.toLowerCase());
  for (const s of ir.starts)
    if (
      s.pin === 'Intsvc.EventTrigger' &&
      (!APP.test(s.trigger ?? by(s)) || (OWN.test(by(s)) && !/\p{Lu}/u.test(by(s))))
    )
      errors.push(
        `line ${s.n} "${s.src}": this waits for an event of an app, and names none. When it comes from the company's own website, portal, app or form, end the line with [bpmn:StartEvent]; when an app reports it, name that app in this line, or say "in an app" when it isn't chosen yet`,
      );
  given(ir, every);
  buttons(ir, every, new Set(reads(ir).map((x) => x.split('.')[0])));
  absent(every);
  errors.push(...pressedOnly(ir, every, new Set(reads(ir)))); // "approval.total" is a field, and is looked at elsewhere
  errors.push(...whole(ir, every));
  errors.push(...asText(ir, every, held), ...judged(ir));
  if (errors.length) return errors;
  errors.push(...handBack(ir, every, held));
  if (!errors.length) errors.push(...outside(ir, held));
  if (errors.length) return errors;
  goesOn(ir);
  unread(ir, every, held);
  lost(ir);
  shown(ir);
  const set = new Set([
    ...held.keys(),
    ...takes(ir),
    ...every.flatMap(setsOf),
    ...every.filter((s) => s.t === 'loop').map((s) => s.item),
  ]);
  const pressed = new Set(every.filter((s) => s.out && isForm(s)).map((s) => s.out));
  for (const s of every) if (s.out && !isForm(s)) pressed.delete(s.out);
  const at = (x) => `line ${x.n} "${x.src}"`;
  const nobody = (x, n) =>
    errors.push(
      `${at(x)}: the process does not know who did "${n}", only which button they pressed. Drop this check, and show the person what they need to judge it with "show <name>"`,
    );
  // "amount <- amount" under a person's step is a field they fill in
  for (const s of every)
    if (s.sets && isForm(s) && !s.bind) {
      for (const x of s.sets)
        if (WHO.test(x.from) || WHO.test(x.name)) nobody(x, s.label);
        else if (PRESSED.test(x.from) && !s.out) s.out = x.name;
        else if (!(s.asks ??= []).includes(x.name)) s.asks.push(x.name);
      delete s.sets;
    }
  if (errors.length) return errors;
  // a look-up of who did a person's step, after it: the process cannot know, and a step that finds out would be made up
  const people = every.filter((s) => s.t === 'task' && isForm(s)),
    last = Math.max(0, ...people.map((s) => s.n)),
    first = Math.min(...people.map((s) => s.n));
  const compares = new Set(
    every
      .flatMap((s) => [...(s.arms ?? []).map((a) => a.text), s.until])
      .flatMap((t) => (t && condition(t)?.parts) || [])
      .filter((c) => c.lhs && /^[=!]=$/.test(c.op))
      .flatMap((c) => [c.lhs, c.rhs.replace(/^"|"$/g, '')]),
  );
  for (const s of every)
    if (s.t === 'task' && !isForm(s) && s.out && s.n > first && s.text) {
      const who = /\bwho\b.*\b(approv|complet|review|reject|decid|sign|did|acted)/i.test(s.text),
        named = [...compares].some((c) => c.split('.')[0] === s.out && WHO.test(c));
      const used = [...compares].some((c) => c.split('.')[0] === s.out);
      if (used && (who || (named && s.n > last))) nobody(s, people.filter((p) => p.n < s.n).at(-1).label);
    }
  if (errors.length) return errors;
  if (!pressed.size && !every.some((s) => isForm(s) && s.asks)) return errors;
  // a person's step gives the button they pressed, as text: "approval.decision is approved" says that in other words
  const read = (text) =>
    text.replace(/\b([A-Za-z_]\w*)\.([A-Za-z_]\w*)\b/g, (all, root, f) =>
      pressed.has(root) && PRESSED.test(f) ? root : all,
    );
  // and "approval.amount" is a field they fill in, which their step then asks for
  const typed = (x, text) =>
    text.replace(/\b([A-Za-z_]\w*)\.([A-Za-z_]\w*)\b/g, (all_, root, f) => {
      if (!pressed.has(root)) return all_;
      if (WHO.test(f)) {
        nobody(x, root);
        return all_;
      }
      const steps = every.filter((s) => s.out === root),
        own = steps.some((s) => s.asks?.includes(f)) ? f : root + f.charAt(0).toUpperCase() + f.slice(1);
      for (const s of steps)
        if (!(s.asks ??= []).includes(own)) {
          s.asks.push(own);
          (s.askedAs ??= {})[own] = f;
        }
      return own;
    });
  const asked = new Map(every.filter(isForm).flatMap((s) => (s.asks ?? []).map((n) => [n, s.out ?? s.label])));
  const value = (x, v) => {
    if (v.name) v.name = typed(x, read(v.name));
    if (v.js) v.js = v.js.replace(/\bvars\.([\w.]+)/g, (_, n) => `vars.${typed(x, read(n))}`);
    v.parts?.forEach((p) => p.name && value(x, p));
  };
  // a plain name something else reads is a value the start brings
  const known = new Set(reads(ir, [], false));
  for (const s of every) {
    for (const x of s.values ?? []) value(x, x.value);
    if (s.shows) s.shows = s.shows.map((n) => typed(s, read(n)));
    if (s.returns) s.returns = s.returns.map((n) => typed(s, read(n)));
    if (s.script)
      s.script = s.script.replace(/\bvars\.[\w.]+/g, (n) => typed(s, read(n.slice(5))).replace(/^/, 'vars.'));
    if (s.t === 'loop') s.list = typed(s, s.list);
    const lines = [
      ...(s.arms ?? []).filter((a) => a.kw && a.kw !== 'else').map((a) => [a, 'text', a]),
      ...(s.until ? [[s, 'until', s.untilAt]] : []),
    ];
    for (const [o, k, x] of lines) {
      const cond = condition(o[k]),
        pairs = cond?.js
          ? /[=!]=|\b(includes|indexOf|localeCompare|startsWith|endsWith|match|test)\(/.test(cond.js) &&
            new Set(valueReads(cond)).size > 1
            ? [valueReads(cond)]
            : []
          : (cond?.parts ?? [])
              .filter((c) => /^[=!]=$/.test(c.op ?? '') && c.rhs[0] === '"')
              .map((c) => [c.lhs, JSON.parse(c.rhs)]);
      for (const two of pairs) {
        const isValue = (n) =>
          /^[A-Za-z_]\w*(\.\w+)*$/.test(n) &&
          (n.includes('.') || cond.js || set.has(n) || STARTER.test(partsOf(n)[0]) || known.has(n));
        if (two.every(isValue))
          for (const n of two) {
            const [root, f] = n.split('.');
            if (f ? pressed.has(root) && IDENTITY.test(f) : asked.has(n) && IDENTITY.test(n))
              nobody(x, f ? root : asked.get(n));
          }
      }
    }
    for (const [o, k, x] of lines) {
      if (o.says) o.says = read(o.says);
      o[k] = o[k]
        .split(/("[^"]*")/)
        .map((t, i) =>
          i % 2
            ? t
            : t.replace(/\bvars\.([\w.]+)|[A-Za-z_][\w.]*/g, (all_, n) =>
                n ? `vars.${typed(x, read(n))}` : typed(x, read(all_)),
              ),
        )
        .join('');
    }
  }
  return [...new Set(errors)];
}
const STATE = /^(status|state|stage|phase|decision|outcome|reason|failure|error|problem|cause|note|remark|by)$/,
  NOUNS = /^(an?|the|no|not|this|some)\s/i;
// Words that read as work to do: "validate the order", "look up customer", "Rechnung prüfen".
const VERBS =
  'add|analy[sz]e|apply|approve|archive|ask|assess|assign|book|build|calculate|call|cancel|capture|categori[sz]e|charge|check|choose|classify|clean|close|collect|combine|compare|compile|complete|compute|confirm|convert|copy|create|decide|delete|determine|download|draft|enrich|enter|escalate|estimate|evaluate|extract|fetch|figure|file|fill|find|forward|gather|generate|get|identify|import|inform|inspect|insert|judge|list|load|locate|log|look|make|match|merge|move|notify|obtain|parse|pay|pick|post|prepare|process|publish|pull|push|query|rank|read|receive|reconcile|record|register|reject|request|retrieve|review|route|run|save|scan|schedule|score|search|select|send|settle|sort|split|store|submit|sum|summari[sz]e|sync|tell|total|transform|translate|triage|trigger|update|upload|validate|verify|wait|work out|write';
const isWork = (t) =>
  new RegExp(`^(re-?)?(${VERBS})\\s`, 'i').test(t) ||
  (/^\p{L}+\s+(the|an?|all|each|every|its|their|whether|if)\s/iu.test(t) && !NOUNS.test(t)) ||
  /^\p{Lu}.*\s\p{Ll}+(en|ern|eln)$/u.test(t);
// A person's step takes no values. Who it is for is set in Studio Web, so it is told; a value of the process is something to show.
const ASSIGNEE = /^(assignees?|assign(ed)?_?to|assign(ed)?_?user|approver|reviewer)$/i;
function given(ir, every) {
  for (const s of every)
    if (isForm(s) && !s.bind && s.values) {
      for (const x of s.values) {
        if (ASSIGNEE.test(x.name.trim().replace(/\s+/g, '_'))) s.assign = x.value;
        else if (x.value.name) {
          if (!(s.shows ??= []).includes(x.value.name)) s.shows.push(x.value.name);
        } else
          (ir.justText ??= []).push(
            `"${x.src}" is left out: a person's step takes "show <name>", "ask <name>" and "assignee = <who>"`,
          );
      }
      delete s.values;
    }
}
// A plain "on error" of a "for each" handles the one item that failed, and the others go on.
export const eachItem = (s, h) => s.t === 'loop' && h.kind === 'error' && !h.code;
// A `fail:` in a loop is meant to stop the loop. With nothing to catch it the whole process fails, so that has to be said.
export function uncaught(ir) {
  const errors = [],
    key = (x) => x.trim().toLowerCase(),
    codes = (list) => (list ?? []).filter((h) => h.kind === 'error').map((h) => (h.code ? key(h.code) : '*'));
  const walk = (steps, caught, inLoop, plain) => {
    for (const s of steps ?? []) {
      if (s.error && inLoop && !caught.some((c) => c === '*' || c === key(s.label)))
        errors.push(
          `line ${s.n} "${s.src}": nothing catches this, so it fails the whole process and what comes after the "for each" never runs. Keep this line, since the loop has to stop here, and add two lines at the end of the "for each", the first level with its steps: "on error ${s.label.toLowerCase()}:" and, indented under it, what happens then, such as "end: ${s.label.toLowerCase()}" ("${s.src}" again when the whole process should fail)${plain ? '. The plain "on error" is for an item whose step failed: when only this item is over and the others go on, write "end:" here in place of "fail:"' : ''}`,
        );
      // a plain "on error" of a loop is about one item, so it does not catch what stops the loop
      const here = [
        ...caught,
        ...(s.t === 'loop' || s.t === 'block' ? codes(s.handlers).filter((c) => s.t === 'block' || c !== '*') : []),
      ];
      const each = s.t === 'loop' ? (s.handlers ?? []).some((h) => eachItem(s, h)) : plain;
      walk(s.steps, here, inLoop || s.t === 'loop', each);
      for (const part of [...(s.arms ?? []), ...(s.branches ?? [])])
        walk(Array.isArray(part) ? part : part.steps, here, inLoop, plain);
      for (const h of s.handlers ?? []) walk(h.steps, eachItem(s, h) ? here : caught, inLoop || eachItem(s, h));
    }
  };
  for (const p of ir.paths) walk(p.steps, codes(ir.anywhere), false);
  return errors;
}
// Only an end of the process itself gives something back: one in a stage, a loop or a branch ends that part alone.
export function returning(ir) {
  const errors = [],
    own = new Set(),
    walk = (steps) => {
      for (const s of steps ?? []) {
        own.add(s);
        if (s.t === 'choose' || s.t === 'race') s.arms.forEach((a) => walk(a.steps));
        if (s.t === 'repeat') walk(s.steps);
        (s.handlers ?? []).forEach((h) => walk(h.steps));
      }
    };
  ir.paths.forEach((p) => walk(p.steps));
  for (const s of all(ir))
    if (s.returns && (!own.has(s) || s.target?.def || s.el?.kind === 'action'))
      errors.push(
        `line ${s.n} "${s.src}": only a plain "end:" of the whole process can return values. Keep them with "name = …" and return them where the process ends`,
      );
  return errors;
}
// { step, who } of each task the user has to assign, in words.
// "approver.email", "approverEmail" and "people.approverEmail" are the approver, whom the step that sets it picks.
export const toAssign = (ir) =>
  all(ir)
    .filter((s) => s.assign)
    .map((s) => {
      const person = (n) => {
        const parts = n.split('.').map((p) =>
          p
            .replace(/([a-z0-9])([A-Z])/g, '$1 $2')
            .replace(/_/g, ' ')
            .toLowerCase()
            .trim(),
        );
        const role = (p) => {
          const words = p.split(/\s+/);
          while (
            words.length &&
            /^(emails?|e|mail|address|ids?|names?|full|display|user|username|upn|login|value|result)$/.test(
              words.at(-1),
            )
          )
            words.pop();
          return words.join(' ');
        };
        const from = all(ir).find((x) => x.t === 'task' && setsOf(x).includes(n.split('.')[0]));
        return `the ${parts.map(role).reverse().find(Boolean) ?? parts.join(' ')}${from ? ` that "${from.label}" gives` : ''}`;
      };
      const a = s.assign;
      return {
        step: s.label,
        who: a.name ? person(a.name) : a.lit !== undefined ? String(a.lit) : valueReads(a).map(person).join(' or '),
      };
    });
// What a person picks from is the step's buttons, kept under the name the process reads; a second list is a field.
function buttons(ir, every, read) {
  for (const s of every) {
    // "reached = rep calls the lead" with "ask reached" is one thing: a yes or no is their button, anything else a field
    if (isForm(s) && s.asks?.includes(s.out)) {
      if (ir.typed?.some(([n, t]) => n === s.out && t === 'boolean')) {
        s.asks = s.asks.filter((n) => n !== s.out);
        s.buttons ??= ['yes', 'no'];
        ir.typed = ir.typed.filter(([n]) => n !== s.out);
      } else delete s.out;
    }
    if (!s.picks) continue;
    const free = !s.out || !read.has(s.out),
      main =
        s.picks.find((p) => p.name === s.out) ??
        (free ? (s.picks.find((p) => read.has(p.name)) ?? s.picks[0]) : s.picks.find((p) => !read.has(p.name)));
    if (main) {
      if (free && read.has(main.name)) s.out = main.name;
      else s.out ??= main.name;
      s.buttons = main.of;
    }
    for (const p of s.picks)
      if (p !== main) {
        (s.asks ??= []).push(p.name);
        (s.askedAs ??= {})[p.name] = `${p.name} (${p.of.join(' / ')})`;
      }
    if (!isForm(s)) s.asks ??= [];
    delete s.picks;
  }
}
// "phone is missing" asks whether it has a value, unless "missing" is a text the process gives it.
const NONE = /^(missing|empty|blank|absent|unset)$/i,
  SOME = /^(set|given|provided|filled in)$/i;
// "score = panel member scores application" keeps the button that was pressed, and with nothing that says which buttons there
// are, that is only "Done": no score, whoever reads it.
function pressedOnly(ir, every, read) {
  const chosen = (n) =>
    every.some(
      (s) =>
        [...(s.arms ?? []).filter((a) => a.kw && a.kw !== 'else').map((a) => a.text), s.until]
          .filter(Boolean)
          .some((t) => {
            const c = condition(t);
            return c && !c.js
              ? c.parts.some((p) => p.lhs === n && /^[=!]=$/.test(p.op) && p.rhs !== 'null' && !/^-?\d/.test(p.rhs))
              : new RegExp(`(?<![\\w$.])(vars\\.)?${n}(?![\\w$])`).test(t);
          }) ||
        (s.script &&
          new RegExp(
            `(?<![\\w$.])(vars\\.)?${n}\\s*(?:[!=]==?\\s*["'\`]|\\?*\\.\\s*(?:toLowerCase|toUpperCase|trim|includes|startsWith|match))|\\.(?:includes|test)\\(\\s*(vars\\.)?${n}\\b`,
          ).test(s.script)),
    );
  // "exam = office types it in", where another step gives exam too: it is what the person fills in, field by field, as that step gives it
  for (const s of every)
    if (
      s.t === 'task' &&
      isForm(s) &&
      s.out &&
      !s.uses &&
      !s.buttons &&
      !s.picks &&
      !s.asks?.includes(s.out) &&
      !s.sets?.length &&
      every.some((k) => !isForm(k) && setsOf(k).includes(s.out)) &&
      !compared(every, s.out).length
    ) {
      const fields = [
        ...new Set([...read].filter((n) => n.startsWith(`${s.out}.`)).map((n) => n.split('.')[1])),
      ].filter((f) => !PRESSED.test(f) && !WHO.test(f));
      if (!s.asks?.length && !fields.length) continue;
      for (const f of fields) {
        const own = s.out + f.charAt(0).toUpperCase() + f.slice(1);
        if (!s.asks?.includes(f)) {
          if (!s.asks?.includes(own)) (s.asks ??= []).push(own);
          (s.askedAs ??= {})[own] = f;
        }
      }
      s.holds = s.out;
      delete s.out;
    }
  const bare_ = every.filter(
      (s) =>
        s.t === 'task' &&
        isForm(s) &&
        s.out &&
        !s.uses &&
        !s.buttons &&
        !(s.asks ?? []).includes(s.out) &&
        !(s.sets ?? []).length &&
        read.has(s.out) &&
        !chosen(s.out),
    ),
    number = (n) =>
      every.some(
        (s) =>
          [...(s.arms ?? []).map((a) => a.text), s.until]
            .filter(Boolean)
            .some((t) =>
              condition(t)?.parts?.some((p) => p.lhs === n && (/^[<>]/.test(p.op) || /^-?\d/.test(p.rhs))),
            ) ||
          (s.script && new RegExp(`(?:Number|parseFloat|parseInt)\\(\\s*(?:vars\\.)?${n}\\s*[,)]`).test(s.script)),
      );
  // what is only passed on or compared as a number is something they fill in; code that works with it needs to know what it is
  const sums = (n) =>
    every.some((s) =>
      [s.script, ...(s.values ?? []).map((x) => x.value?.js)].some(
        (c) => c && new RegExp(`(?<![\\w$.])(?:vars\\.)?${n}(?![\\w$])`).test(c),
      ),
    );
  const unclear = [];
  for (const s of bare_) {
    if (number(s.out)) (ir.typed ??= []).push([s.out, 'number']);
    else if (sums(s.out)) {
      unclear.push(s);
      continue;
    } else if (/\bapprov(e|es|al)\b/i.test(s.label)) {
      s.buttons = ['approve', 'reject'];
      continue;
    }
    (s.asks ??= []).push(s.out);
    delete s.out;
  }
  return unclear.map(
    (s) =>
      `line ${s.n} "${s.src}": "${s.out}" would only hold which button was pressed, which is "Done". For something the person fills in, take "${s.out} =" out of this line and write "ask ${s.out}" under it, with its type, as "ask ${s.out} (number)"; for a choice, write the buttons, as "ask ${s.out} (approve or reject)"`,
  );
}
function absent(every) {
  const texts = new Set(
    every
      .flatMap((s) => [
        ...(s.values ?? []).map((x) => x.value.lit),
        ...(s.buttons ?? []),
        ...(s.script ? [...s.script.matchAll(/["'](\w+)["']/g)].map((m) => m[1]) : []),
      ])
      .filter((x) => typeof x === 'string')
      .map((x) => x.toLowerCase()),
  );
  const read = (text) =>
    /\bjs:/.test(text)
      ? text
      : pieces(text)
          .map((x, i, list) => {
            // "status is late or empty": what the one before asks about
            const of =
                i > 1 &&
                NONE.test(x.trim()) &&
                /^\s*(or|and)\s*$/i.test(list[i - 1]) &&
                /^([A-Za-z_][\w.]*\s+is\s+(?:not\s+)?)/i.exec(list[i - 2].trim())?.[1],
              b = of ? of + x.trim() : x;
            const m = /^([A-Za-z_][\w.]*)\s+is\s+(not\s+)?(.+)$/i.exec(b.trim());
            if (
              !m ||
              !(NONE.test(m[3]) || SOME.test(m[3])) ||
              texts.has(m[3].toLowerCase()) ||
              /^(status|state|decision|outcome|result)$/i.test(partsOf(m[1]).at(-1))
            )
              return b;
            return `${m[1]} is ${NONE.test(m[3]) === !m[2] ? '' : 'not '}null`;
          })
          .join('');
  for (const s of every) {
    for (const a of s.arms ?? []) if (a.kw && a.kw !== 'else') a.text = read(a.text);
    if (s.until) {
      s.says ??= s.until;
      s.until = read(s.until);
    }
  }
}
// The texts conditions compare a name with, in small letters.
const compared = (every, name) =>
  every
    .flatMap((k) => [...(k.arms ?? []).map((a) => a.text), k.until])
    .flatMap((t) => (t && condition(t)?.values?.[name]) || [])
    .map((x) => x.toLowerCase());
// A plain word that nothing sets or reads is text: "outcome = settled". One in the form of a name is left as one.
function asText(ir, every, held) {
  const words = every.filter(
    (s) =>
      s.t === 'set' && /^[A-Za-z]+$/.test(s.values[0].value.name ?? '') && !/[a-z][A-Z]/.test(s.values[0].value.name),
  );
  const known = new Set([
    ...held.keys(),
    ...takes(ir),
    ...every.flatMap((s) => [...setsOf(s), ...(s.t === 'loop' ? [s.item] : [])]),
    ...reads(ir, words).map((x) => x.split('.')[0]),
  ]);
  // a limit something is measured against is no text either
  const measured = new Set(
    every
      .flatMap((s) => [...(s.arms ?? []).map((a) => a.text), s.until])
      .flatMap((t) => (t && condition(t)?.parts) || [])
      .filter((c) => /^[<>]/.test(c.op ?? ''))
      .flatMap((c) => [c.lhs, c.rhs.replace(/^"|"$/g, '')]),
  );
  for (const s of words)
    if (!known.has(s.values[0].value.name) && !measured.has(s.out)) s.values[0].value = { lit: s.values[0].value.name };
  // "result = validate", then "if result is ok": no text the name ever gets is one it is compared with, so work was lost
  const errors = [],
    read = new Set(reads(ir).map((x) => x.split('.')[0]));
  // Several words with no quotes are text, unless they read as work: that is a step that lost its element, and is not guessed
  // at. A condition that asks for the words, or a name that holds a state, settles it.
  const phrases = every.filter((s) => s.phrase),
    asked = (s) => compared(every, s.out).includes(s.values[0].value.lit.toLowerCase());
  for (const s of phrases)
    if (!asked(s) && !STATE.test(partsOf(s.out).at(-1)) && isWork(s.values[0].value.lit))
      errors.push(
        `line ${s.n} "${s.src}": for work, end the line with the element id that does it, in square brackets; a fixed text of several words goes in double quotes`,
      );
  // "season = quarter as Spring" names a value the process holds, so it is no text to keep
  for (const s of phrases) {
    const of =
      !asked(s) &&
      !errors.some((e) => e.startsWith(`line ${s.n} `)) &&
      s.values[0].value.lit.split(' ').find((w) => w !== s.out && known.has(w));
    if (of)
      errors.push(
        `line ${s.n} "${s.src}": the process holds "${of}", so this is not read as a text. Write "${s.out} = ${of}" for its value, a fixed text in double quotes, or end the line with the element that works it out`,
      );
  }
  for (const s of [...words, ...phrases].filter((w) => w.values[0].value.lit && !held.has(w.out))) {
    const setters = every.filter((k) => setsOf(k).includes(s.out)),
      texts = setters.map((k) => (k.t === 'set' ? k.values[0].value.lit : undefined));
    const against = compared(every, s.out);
    // "accepted = reply" under "on message reply": the word names what came in, and the process does not hold that
    const near = every.find(
      (k) =>
        (k.event || k.arms?.some((a) => a.event)) &&
        [k, ...(k.arms ?? [])].some(
          (e) =>
            e.event &&
            flat(e.steps ?? []).includes(s) &&
            e.event
              .toLowerCase()
              .split(/[^\p{L}]+/u)
              .includes(s.values[0].value.lit.toLowerCase()),
        ),
    );
    if (near && against.length && !asked(s))
      errors.push(
        `line ${s.n} "${s.src}": the process does not hold "${s.values[0].value.lit}", so this would only keep that word, and no check on "${s.out}" would see what was answered. Keep what the event brings with "<name> <- <its result>", or add a step that reads it; for a text, put it in quotes`,
      );
    else if (against.length && texts.every((t) => typeof t === 'string' && !against.includes(t.toLowerCase())))
      errors.push(
        `line ${s.n} "${s.src}": "${s.out}" would only ever hold the text "${s.values[0].value.lit}", which nothing asks for. For work that gives ${s.out}, end the line with the element that does it; for a text, put it in quotes`,
      );
    else if (!read.has(s.out) || (s.phrase && !asked(s)))
      (ir.justText ??= []).push(
        `"${s.src}" only keeps the text "${s.values[0].value.lit}". When it is work to do, end the line with the element that does it`,
      );
  }
  return errors;
}

// A person who is shown nothing can't tell which case it is about, so a task with no "show" gets what the process holds by then:
// what the start brought first, then the newest results. A list or an object only when there is nothing else, and never what
// not everybody may see: that takes a "show" of its own. What was filled in here is kept in the result file.
const PRIVATE =
  /\b(ssns?|bsns?|sins?|social ?security|national ?id|tax ?(id|number)|salar(y|ies)|wages?|payroll|passwords?|passwd|pwd|passcode|secrets?|credentials?|tokens?|api ?keys?|ibans?|(bank|credit|debit) ?(accounts?|cards?|details)|(card|account) ?(numbers?|no)|cvvs?|cvcs?|pins?|passports?|diagnos\w*|medical|health|dobs?|birth ?(date|day)|date ?of ?birth|salario|sueldo|nomina|gehalt|lohn|salaire|stipendio|salaris|loon|wynagrodzenie|contrasena|senha|passwort|mot de passe|wachtwoord|haslo|konto\w*|numer konta|cuenta|conto|compte|rekening\w*|codice fiscale|steuer\w*|nif|dni|pesel|cpf|(?:fecha )?(?:de )?nacimiento|geburt\w*|naissance|nascita|nascimento|geboorte\w*|urodzenia|gesundheit\w*|salud|sante|salute|saude|gezondheid\w*|zdrowi\w*|krankheit\w*|enfermedad|maladie|malattia)\b/i;
const spacedOut = (n) =>
  n
    .replace(/[_.]/g, ' ')
    .replace(/([a-z\d])([A-Z])/g, '$1 $2')
    .replace(/([A-Z]+)([A-Z](?!s(?![a-z]))[a-z])/g, '$1 $2')
    .replace(/([A-Za-z])(\d)/g, '$1 $2');
function shown(ir) {
  const types = new Map([...(ir.typed ?? []), ...ir.starts.flatMap((s) => s.takes.map((x) => [x.name, x.type]))]);
  // next to private data only what is surely one value is shown: what a step or a loop gives may hold the rest of the record
  const flat_ = new Set([
    ...takes(ir),
    ...all(ir)
      .filter((s) => s.t === 'task' && isForm(s))
      .flatMap((s) => s.asks ?? []),
  ]);
  const walk = (list, before, added = []) => {
    const has = [...before],
      add = (names) => {
        for (const n of names) if (!has.includes(n)) has.push(n);
      };
    for (const s of list) {
      if (s.t === 'task' && isForm(s) && !s.uses && !s.shows?.length && !s.values?.length) {
        const own = setsOf(s),
          free = has.filter(
            (n) =>
              !added.includes(n) &&
              !own.includes(n) &&
              !own.includes(n.split('.')[0]) &&
              n !== 'error' &&
              !PRIVATE.test(spacedOut(n)),
          ),
          hidden = has.some((n) => PRIVATE.test(spacedOut(n))),
          plain = free.filter((n) => (!hidden || flat_.has(n)) && !/^(list|array|object)$/.test(types.get(n) ?? '')),
          all_ = plain.length || hidden ? plain : free;
        if (all_.length) s.shows = all_.length > 8 ? [...all_.slice(0, 5), ...all_.slice(-3)] : all_;
        if (all_.length) (ir.shown ??= []).push({ step: s.label, shows: s.shows });
        else {
          const kept = has.filter((n) => !own.includes(n.split('.')[0]) && n !== 'error');
          if (kept.length)
            (ir.maybeEmpty ??= []).push(
              `${s.label} (line ${s.n}): shows nothing, since the process only holds ${kept.join(', ')}, which not everybody may see. When this person may, add "show ${kept[0]}" under it`,
            );
        }
      }
      // what the items add up is not shown to the person who works on one of them
      if (s.steps) {
        const sums =
            s.t === 'loop'
              ? [
                  ...added,
                  ...flat(s.steps)
                    .filter((k) => k.t === 'set' && k.values?.[0]?.value?.own)
                    .map((k) => k.out),
                ]
              : added,
          inside = s.t === 'loop' && s.item ? [...has, s.item] : has,
          out = walk(s.steps, inside, sums);
        if (s.t !== 'loop') add(out);
      }
      for (const l of [...(s.branches ?? []), ...[...(s.arms ?? []), ...(s.handlers ?? [])].map((a) => a.steps)])
        l && walk(l, has, added);
      add(s.t === 'loop' ? setsOf(s) : flat([s]).flatMap(setsOf));
    }
    return has;
  };
  for (const p of ir.paths)
    walk(
      p.steps,
      p.starts.flatMap((s) => s.takes.map((x) => x.name)),
    );
  walk(
    ir.anywhere.flatMap((h) => h.steps ?? []),
    ir.starts.flatMap((s) => s.takes.map((x) => x.name)),
  );
}

// Work only a system does cannot stay a box that stands for anything.
const SYSTEM =
  /^(re-?)?(retrieve|fetch|query|load|download|upload|import|export|sync|synchroni[sz]e|extract|calculate|compute|generate|e-?mail|notify|look up)\s/i;
// Nor can a message: nobody would get it.
const TELLS = /^(tell|inform|remind|nudge|notify|alert|e-?mail|escalate)\s/i,
  SENDS = /^((re-?send|send|forward)\s|(give|share)\s.*\b(summary|report|notice|message)$)/i;
const MAIL = /(?<!\p{L})(e-?mails?|correo|courriel|sms|slack)(?!\p{L})/iu;
export function placeholders(ir) {
  const tasks = all(ir).filter((s) => s.t === 'task'),
    unsent = tasks.filter(
      (s) =>
        (/^bpmn:(Manual)?Task$/.test(s.pin) && TELLS.test(s.label)) ||
        (s.pin === 'bpmn:Task' && SENDS.test(s.label)) ||
        (s.pin === 'bpmn:IntermediateThrowEvent' && [TELLS, SENDS, MAIL].some((x) => x.test(s.label))) ||
        (s.pin === 'bpmn:SendTask' && MAIL.test(s.label)),
    );
  // "on tenant replies that they stay" beside "on tenant replies that they leave": the app reports a reply, not what it says
  const twins = all(ir)
    .filter((s) => s.t === 'race')
    .flatMap((s) => {
      const who = (a) =>
        /^Intsvc\./.test(a.pin ?? '') &&
        /^(.*?\b(?:repl(?:y|ies)|writes?|answers?|responds?|e-?mails?|says?|confirms?|declines?|accepts?|refuses?))\b/i
          .exec(a.event ?? '')?.[1]
          .toLowerCase()
          .replace(
            /\b(confirms?|declines?|accepts?|refuses?|says?|writes?|answers?|responds?|repl(?:y|ies)|e-?mails?)$/,
            '',
          )
          .trim();
      return s.arms
        .filter((a, i) => who(a) && s.arms.slice(0, i).some((b) => who(b) === who(a)))
        .map(
          (a) =>
            `line ${a.n} "${a.src}": any answer from them sets this off, and the line before it too, whatever it says. Keep one "on" line for their answer, take its text, and add a step that reads it, such as an agent; an "if" on what that step gives then parts the ways`,
        );
    });
  const mailed = all(ir).filter(
      (s) =>
        /^(Maestro\.SendMessageEvent|bpmn:(IntermediateThrow|End)Event\|bpmn:MessageEventDefinition)$/.test(
          s.pin ?? '',
        ) && MAIL.test(s.label ?? ''),
    ),
    reads = tasks.filter(
      (s) =>
        s.pin === 'Orchestrator.BusinessRules' &&
        /\b(messages?|free text|text|e-?mails?|repl(y|ies)|letters?|comments?|complaints?)\b(?!\s+(address|domain|type|kind|length|count|size|format|id))/i.test(
          s.label,
        ),
    );
  const boxes = tasks.filter((s) => s.pin === 'bpmn:Task' && !unsent.includes(s)),
    sure = boxes.filter((s) => SYSTEM.test(s.label)),
    rest = boxes.filter((s) => !sure.includes(s));
  // a start at a time of its own is a schedule, and the user is asked for the time
  const timed = ir.starts
    .filter(
      (s) =>
        s.pin === 'bpmn:StartEvent' &&
        /^(on|every|each)\s+(?:\S+\s+){0,3}?\S*(days?|weeks?|months?|mornings?|evenings?|nights?)$/i.test(
          s.trigger ?? '',
        ),
    )
    .map(
      (s) =>
        `line ${s.n} "${s.src}": this starts by the calendar, so end the line with [bpmn:StartEvent|bpmn:TimerEventDefinition]. Write only the days and the time the request gives: the user is asked for the rest`,
    );
  return [
    ...timed,
    ...twins,
    ...mailed.map(
      (s) =>
        `line ${s.n} "${s.src}": [${s.pin}] only reaches another process that waits for this message, so no email goes out. Give the email a step of its own with [Intsvc.ActivityExecution], also when the user picks the app later`,
    ),
    ...reads.map(
      (s) =>
        `line ${s.n} "${s.src}": business rules compare values and can't read what somebody wrote. End the line with [Orchestrator.StartAgentJob]. When the rules do look at a value, name that value in the line`,
    ),
    ...unsent.map(
      (s) =>
        `line ${s.n} "${s.src}": [${s.pin}] sends nothing, so nobody hears of it. End the line with what sends it, such as [Intsvc.ActivityExecution] for mail or a chat app, also when the user picks the app later, or [Actions.HITL] when that person does something the process waits for${SENDS.test(s.label) ? '; [bpmn:ManualTask] only for goods a person hands over or sends' : ''}`,
    ),
    ...systems(sure, rest),
  ];
}
function systems(sure, rest) {
  return sure.map(
    (s, k) =>
      `line ${s.n} "${s.src}": a system does this, so end the line with the element that does it, also when the user connects it later; bpmn:ServiceTask only when no element fits${!k && rest.length ? `. Look at these again too: ${rest.map((x) => `"${x.label}"`).join(', ')}` : ''}`,
  );
}
// What went wrong comes as free text, so no fixed words will match it.
function judged(ir) {
  // so does what somebody writes back, which has to be read first
  // code that looks for words in what somebody wrote takes "no change needed" for a change
  const WRITTEN =
      /(?<![\w$.])(?:vars\.)?((?!vars\b|error\b|response\b)[\w.]*(?:reply|message|body|text|comment|feedback)s?)(?:In)?\b/i,
    words = (code) =>
      [...code.matchAll(new RegExp(`${PATTERN}|"[^"\\n]*"|'[^'\\n]*'|\`[^\`]*\``, 'g'))]
        .map((m) => m[0].replace(/\/[a-z]*$/, ''))
        .filter((x) => !/\\[dw]|\[/.test(x))
        .flatMap((x) => x.toLowerCase().match(/\p{L}{3,}/gu) ?? []);
  const sought = all(ir).flatMap((s) => {
    const n = s.script && /\.(?:test|includes|match|search|indexOf)\(/.test(s.script) && WRITTEN.exec(s.script)?.[1],
      of = n ? words(s.script) : [];
    return of.length
      ? [
          `line ${s.n} "${s.src}": this looks for words in "${n}", which somebody wrote, so "no change needed" counts as a change. End the line with [Orchestrator.StartAgentJob], which reads it and gives the answer, also when the request names the words`,
        ]
      : [];
  });
  for (const s of all(ir))
    for (const a of s.arms ?? []) {
      const n = /\s+contains\s/i.test(a.text ?? '') && WRITTEN.exec(a.text)?.[1];
      if (n)
        (ir.maybeEmpty ??= []).push(
          `"${a.src}" (line ${a.n}): looks for words in "${n}", which somebody wrote. When it has to know what they mean, a step before it reads it and gives the answer, such as an agent; when the request itself names the words, leave it`,
        );
    }
  // nor does what they wrote come with a yes or no: "reply.wantsChanges is true"
  const waits = [...all(ir), ...all(ir).flatMap((s) => (s.t === 'race' ? s.arms : []))].filter(
      (s) =>
        /^Intsvc\.WaitForEvent/.test(s.pin ?? '') &&
        /\b(writes?|wrote|repl(?:y|ies)|answers?|responds?|response|e-?mails?|messages?)\b/i.test(
          s.label ?? s.event ?? '',
        ),
    ),
    given_ = new Set(all(ir).flatMap(setsOf));
  const texts = new Set(
      [
        ...waits.map((s) => s.out),
        ...(waits.length ? ['reply', 'answer', 'response'].filter((n) => !given_.has(n)) : []),
      ].filter(Boolean),
    ),
    kept = new Map(
      all(ir)
        .filter((s) => s.t === 'set' && texts.has(s.values[0].value.name?.split('.')[0]))
        .map((s) => [s.out, s.values[0].value.name]),
    );
  const claims = all(ir)
    .flatMap((s) => [
      ...(s.arms ?? []).filter((a) => a.kw && a.kw !== 'else'),
      ...(s.until ? [{ text: s.until, ...s.untilAt }] : []),
    ])
    .flatMap((a) => {
      const p = condition(a.text)?.parts?.find((x) => {
        const n = kept.get(x.lhs) ?? x.lhs;
        return (
          n &&
          texts.has(n.split('.')[0]) &&
          (/^(true|false)$/.test(x.rhs) || (!n.includes('.') && /^[=!]=$/.test(x.op) && x.rhs[0] === '"'))
        );
      });
      return p
        ? [
            `line ${a.n} "${a.src}": what comes back is text somebody wrote, and holds no "${kept.get(p.lhs) ?? (p.rhs[0] === '"' ? JSON.parse(p.rhs) : p.lhs)}". Add a step before this that reads it and gives the answer, such as an agent, and ask for that answer here`,
          ]
        : [];
    });
  const wrote = (n) =>
    ir.events?.has(n.split('.')[0]) && /(reply|message|body|text|content|answer|response|comment)s?$/i.test(n);
  const read = [
    ...sought,
    ...claims,
    ...all(ir).flatMap((s) =>
      (s.arms ?? [])
        .filter((a) => a.kw && a.kw !== 'else')
        .flatMap((a) => {
          const p = condition(a.text)?.parts?.find(
            (x) =>
              x.lhs &&
              /^[=!]=$/.test(x.op) &&
              x.rhs[0] === '"' &&
              (wrote(x.lhs) || (ir.events?.has(x.lhs.split('.')[0]) && x.rhs.trim().split(/\s+/).length > 2)),
          );
          return p
            ? [
                `line ${a.n} "${a.src}": "${p.lhs}" is what somebody wrote, which never equals fixed words. Add a step before this that reads it and keeps its answer, such as an agent, and ask for that answer here`,
              ]
            : [];
        }),
    ),
  ];
  if (all(ir).some((s) => setsOf(s).includes('error')) || takes(ir).includes('error')) return read;
  return [
    ...read,
    ...all(ir).flatMap((s) =>
      (s.arms ?? [])
        .filter(
          (a) =>
            a.kw &&
            a.kw !== 'else' &&
            condition(a.text)?.parts?.some((p) => /^error(\.message)?$/.test(p.lhs ?? '') && p.rhs[0] === '"'),
        )
        .map(
          (a) =>
            `line ${a.n} "${a.src}": an error comes as free text, which never equals fixed words. Add a step before this that judges {error.message} and keeps its answer, such as an agent, and ask for that answer here`,
        ),
    ),
  ];
}
// What the process gives back has to come from somewhere: a step, the start, or a field of what one script returns.
function handBack(ir, every, held) {
  const errors = [],
    ends = every.filter((s) => s.returns);
  if (!ends.length) return errors;
  const set = new Set([...held.keys(), ...takes(ir), ...every.flatMap(setsOf), ...(ir.events?.keys() ?? [])]),
    open = !ir.starts.some((s) => s.takes.length);
  const fieldOf = (n) => {
    const of = every.filter(
      (s) =>
        s.script &&
        s.out &&
        [...s.script.matchAll(/\breturn\s*\{([^]*?)\}/g)].some((m) =>
          new RegExp(`(^|[,\\s])${n}\\s*(,|:|$)`).test(m[1]),
        ),
    );
    return of.length === 1 ? of[0].out : null;
  };
  for (const s of ends)
    s.returns = s.returns.map((n) => {
      const root = n.split('.')[0];
      if (set.has(root)) return n;
      const from = fieldOf(root);
      if (from) return `${from}.${n}`;
      if (!open)
        errors.push(
          `line ${s.n} "${s.src}": nothing sets "${n}", which it returns. Keep it from the step that finds it, with "${n} <- <its result>" under that step. Only when no step finds it and whoever starts the process gives it, add it to the "take" line`,
        );
      return n;
    });
  // a value set on only some of the ways to an end is empty on the others
  // a yes or no that is only ever set to true is a no on the ways that don't set it: "reviewed = true" after a person looked at it
  const flags = new Set(
    [...(ir.typed ?? []), ...ends.flatMap((s) => s.returnTypes ?? [])]
      .filter(
        ([n, type]) =>
          type === 'boolean' &&
          every.every(
            (s) =>
              !setsOf(s).includes(n) || (s.t === 'set' && s.values.every((v) => v.name !== n || v.value?.lit === true)),
          ),
      )
      .map(([n]) => n),
  );
  const said = new Set(),
    check = (s, has) => {
      for (const n of s.returns ?? []) {
        const root = n.split('.')[0];
        if (!has.has(root) && set.has(root) && !said.has(root)) {
          said.add(root);
          if (flags.has(n)) (ir.noYet ??= new Set()).add(n);
          else
            (ir.maybeEmpty ??= []).push(
              `${root} (returned at line ${s.n} and set on only some of the ways there, so it comes back empty on the others: set it before the ways part, unless the request means it to be empty)`,
            );
        }
      }
    };
  const walk = (steps, before) => {
    let has = new Set(before);
    const halves = []; // an "if" with no "else", and what it sets: "if x < 5" after "if x >= 5" is its other half
    for (const s of steps ?? []) {
      check(s, has);
      for (const h of s.handlers ?? []) walk(h.steps, has);
      const ways = (lists, all_) => {
        const out = lists
          .map((l) => [walk(l, has), ended(l)])
          .filter(([, e]) => !e)
          .map(([x]) => x);
        if (out.length)
          has = all_
            ? new Set(out.flatMap((x) => [...x]))
            : new Set([...out[0]].filter((n) => out.every((x) => x.has(n))));
      };
      if (s.t === 'choose')
        ways([
          ...s.arms.map((a) => a.steps),
          ...(s.inclusive ||
          !(
            s.arms.some((a) => a.kw === 'else') ||
            s.arms.some((a, i) => s.arms.some((b, j) => j > i && opposite(a.text, b.text)))
          )
            ? [[]]
            : []),
        ]);
      else if (s.t === 'race') ways(s.arms.map((a) => a.steps));
      else if (s.t === 'fork') ways(s.branches, true);
      else if (s.steps && s.t !== 'handler') has = walk(s.steps, has);
      setsOf(s).forEach((n) => has.add(n));
      const only = s.t === 'choose' && s.arms.length === 1 && s.arms[0].kw !== 'else' ? s.arms[0] : null;
      const sets = only && new Set(only.steps.flatMap((k) => (ended(only.steps) ? [] : setsOf(k)))),
        changed = new Set(flat([s]).flatMap(setsOf));
      if (only) {
        for (const h of halves) if (opposite(h.text, only.text)) for (const n of sets) if (h.sets.has(n)) has.add(n);
      }
      for (let i = halves.length; i--;)
        if (condition(halves[i].text).parts.some((p) => changed.has(p.lhs?.split('.')[0]))) halves.splice(i, 1);
      if (
        only &&
        condition(only.text)?.parts?.length === 1 &&
        !changed.has(condition(only.text).parts[0].lhs?.split('.')[0])
      )
        halves.push({ text: only.text, sets });
    }
    return has;
  };
  const base = new Set([...held.keys(), ...(ir.events?.keys() ?? [])]);
  for (const p of ir.paths)
    walk(
      p.steps,
      new Set([
        ...base,
        ...(p.starts.length
          ? p.starts[0].takes.map((x) => x.name).filter((n) => p.starts.every((s) => s.takes.some((x) => x.name === n)))
          : []),
      ]),
    );
  return errors;
}
// "x >= 5" and "x < 5": one of the two always holds.
const OTHER = { '==': '!=', '!=': '==', '>': '<=', '<=': '>', '<': '>=', '>=': '<' };
function opposite(a, b) {
  const [x, y] = [a, b].map((t) => {
    const c = t && condition(t);
    return !c?.js && c?.parts?.length === 1 ? c.parts[0] : null;
  });
  return (
    !!x?.lhs &&
    x.lhs === y?.lhs &&
    ((x.rhs === y.rhs && OTHER[x.op] === y.op) ||
      (x.op === y.op && /^[=!]=$/.test(x.op) && [x.rhs, y.rhs].sort().join() === 'false,true'))
  );
}
// An "on error" or a deadline that stops its step stands in for it: when its lines are done, the process goes on with the
// next step, unless they end it. What another event leads to ends there, except when it only sets values to go on with.
function goesOn(ir) {
  const every = all(ir),
    tell = (x) => (ir.maybeEmpty ??= []).push(x),
    before = new Set(takes(ir));
  // what still runs after a step: the rest of its list, then what follows the block it is in, and the check of a "repeat:"
  const next = new Map(),
    follow = (list, tail) =>
      list.forEach((s, i) => {
        const rest = [...list.slice(i + 1), ...tail];
        next.set(s, rest);
        if (s.steps) follow(s.steps, [...(s.until ? [{ until: s.until, untilAt: s.untilAt }] : []), ...rest]);
        for (const l of [...(s.branches ?? []), ...[...(s.arms ?? []), ...(s.handlers ?? [])].map((a) => a.steps)])
          follow(l, rest);
      });
  for (const list of [...ir.paths.map((p) => p.steps), ir.anywhere]) follow(list, []);
  for (const s of every) {
    for (const h of [...(s.handlers ?? []), ...(s.t === 'race' ? s.arms.filter((a) => a.cuts) : [])]) {
      const only = h.steps.every((k) => k.t === 'set'),
        late = h.kind === 'error' || h.kind === 'timer' || !!h.timer;
      if (
        h.interrupting === false ||
        h.meanwhile ||
        h.anywhere ||
        eachItem(s, h) ||
        !(h.steps.length || h.goesOn) ||
        ended(h.steps) ||
        !(only || late)
      )
        continue;
      h.rejoins = true;
      const line = `line ${h.n ?? s.n} "${h.src ?? s.src}"`,
        sets = new Set(flat(h.steps).flatMap(setsOf)),
        after = flat(next.get(s) ?? []),
        reader = (n, but = []) => after.find((k) => !but.includes(k) && readsOf(k).some((x) => x.split('.')[0] === n));
      if (sets.size && only && ![...sets].some((n) => reader(n)))
        tell(
          `${[...sets].join(', ')} (${line} sets it and nothing reads it: read it in a later step, or leave it out)`,
        );
      // a message about a step that failed doesn't do its work, so "charge card" could fail and the order still ship
      const says = (k) =>
          k.t === 'task' &&
          !isForm(k) &&
          (/^(Intsvc\.ActivityExecution|bpmn:SendTask|Maestro\.SendMessageEvent)$/.test(k.pin ?? '') ||
            TELLS.test(k.label) ||
            SENDS.test(k.label)),
        then = after.find((k) => k.t !== 'end' || k.label !== 'Done');
      if (
        !only &&
        !h.goesOn &&
        !s.waits &&
        s.t !== 'race' &&
        !isForm(s) &&
        !(says(s) && [TELLS, SENDS, MAIL].some((x) => x.test(s.label))) &&
        then &&
        !sets.size &&
        h.steps.every((k) => says(k) || k.t === 'set')
      )
        tell(
          `${line}: after it the process goes on with "${short(then.label ?? then.src ?? then.untilAt?.src ?? then.arms?.[0]?.src ?? 'the next step')}", although "${short(s.label ?? s.src)}" was not done. When that must not happen, finish with "end: <name>", "fail: <what went wrong>" or "stop everything"; when it may, finish with "go on"`,
        );
      // what the stopped step would have given, and the lines under the "on" don't
      for (const n of new Set((s.t === 'race' ? [] : flat([{ ...s, handlers: [] }])).flatMap(setsOf)))
        if (!sets.has(n) && !before.has(n)) {
          // an "if" that only names what it is does nothing when it is empty, which is meant when the lines under the "on" say what holds instead
          const parts_ = (a) => (a.kw !== 'else' && condition(a.text)?.parts) || [];
          const named = (a) => {
            const c = parts_(a),
              own = c.filter((p) => p.lhs === n);
            return (
              own.length &&
              own.every((p) => p.op === '==' && p.rhs !== 'null') &&
              (!c.includes('||') || c.every((p) => !p.lhs || p.lhs === n))
            );
          };
          // and what stands under "if answer is missing" is not run after the lines under the "on" gave the answer
          const fixed = new Set(
              h.steps.flatMap((k) =>
                k.t === 'set' ? k.values.filter((x) => (x.value?.lit ?? null) !== null).map((x) => x.name) : [],
              ),
            ),
            passed = (a, x) =>
              !parts_(a).includes('||') &&
              parts_(a).some(
                (p) =>
                  fixed.has(p.lhs) &&
                  p.op === '==' &&
                  p.rhs === 'null' &&
                  ![...h.steps.filter((k) => k.t !== 'set'), ...after.slice(0, after.indexOf(x))].some((k) =>
                    setsOf(k).includes(p.lhs),
                  ),
              );
          const still = sets.size
            ? after
                .filter((x) => x.t === 'choose')
                .flatMap((x) =>
                  [...(x.arms.every(named) ? [x, ...x.arms] : x.arms.filter((a) => passed(a, x)))].flatMap((a) => [
                    a,
                    ...flat(a.steps ?? []),
                  ]),
                )
            : [];
          const k = reader(n, still),
            sees =
              [...(k?.arms ?? []).map((a) => a.text), k?.until].some(
                (t) => t && condition(t)?.parts?.some((c) => c.lhs === n && c.rhs === 'null'),
              ) || // "if rate is missing" sees to it, and so does code that checks for it
              (k?.script &&
                new RegExp(
                  `(?<![\\w$.])(?:!\\s*(?:vars\\.)?${n}\\b(?!\\.)|(?:vars\\.)?${n}\\s*(?:&&|\\|\\||\\?\\?|[=!]==?\\s*(?:null|undefined)\\b))`,
                ).test(k.script));
          if (k && !sees)
            tell(
              `${n} (${line} goes on with the next step, and "${short(k.label ?? k.src ?? k.untilAt?.src ?? k.arms?.[0]?.src ?? 'a later step')}" reads ${n}, which is empty then: have a step under that line give it, as "${n} = ..." or "ask ${n}", or finish with "end: <name>", "fail: <what went wrong>" or "stop everything")`,
            );
        }
    }
    setsOf(s).forEach((n) => before.add(n));
  }
}

// Code that gives an object: comparing all of it with one value never holds, and a field it doesn't give is always empty.
function whole(ir, every) {
  const errors = [],
    used = reads(ir);
  for (const s of every) {
    // what is read from a document is all its fields, never one word, and a document that can't be read fails the step
    const word =
      typeOf(s) === 'IXP.Extraction' && s.out && !s.sets?.some((x) => x.name === s.out) && compared(every, s.out)[0];
    if (word)
      errors.push(
        `line ${s.n} "${s.src}": "${s.out}" is every field of the document, so comparing it with "${word}" never holds. Compare a field of it, as ${s.out}.<field>; what happens when it can't be read goes under this step, as "on error:"`,
      );
    const has =
      s.script && s.out && every.filter((k) => setsOf(k).includes(s.out)).length === 1 ? gives(s.script) : null;
    if (!has || s.sets?.some((x) => x.name === s.out)) continue;
    const at = `line ${s.n} "${s.src}"`,
      list_ = [...has].join(', '),
      dotted = used.filter((n) => n.startsWith(`${s.out}.`)).map((n) => n.split('.')[1]);
    // "note = ..." with "return { note: ... }" means that field, unless something reads it as note.note
    if (has.size === 1 && has.has(s.out) && !dotted.includes(s.out)) {
      (s.sets ??= []).push({ name: s.out, from: s.out, n: s.n, src: s.src });
      continue;
    }
    const asked = every
      .flatMap((k) => [...(k.arms ?? []).map((a) => a.text), k.until])
      .some((t) => {
        const c = t && condition(t);
        return c?.js
          ? new RegExp(`\\bvars\\.${s.out}\\s*(?:[=!]==?|[<>]=?)(?!\\s*(?:null|undefined)\\b)`).test(c.js)
          : c?.parts?.some((p) => p.lhs === s.out && p.rhs !== 'null');
      });
    if (asked && has.has(s.out) && !dotted.length) {
      (s.sets ??= []).push({ name: s.out, from: s.out, n: s.n, src: s.src });
      continue;
    }
    if (asked)
      errors.push(
        `${at}: "${s.out}" is all its code gives (${list_}), so comparing it with one value never holds. Compare a field of it: ${s.out}.${has.has(s.out) ? s.out : [...has][0]}`,
      );
    const none = [...new Set(dotted)].filter((f) => !has.has(f));
    if (none.length) errors.push(`${at}: its code gives no "${none.join('", "')}"; it gives ${list_}`);
  }
  return errors;
}

// A value the steps set and nothing reads or returns is lost when the process ends.
function unread(ir, every, held) {
  const read = new Set(reads(ir).map((n) => n.split('.')[0])),
    said = (ir.maybeEmpty ?? []).join('\n'),
    lost = new Map();
  for (const s of every)
    if (
      s.t === 'set' &&
      s.out &&
      !s.until &&
      !read.has(s.out.split('.')[0]) &&
      !held.has(s.out) &&
      !new RegExp(`(^|\\n|, )${s.out}\\b`).test(said)
    )
      lost.set(s.out, [...(lost.get(s.out) ?? []), s.n]);
  // an answer that was given buttons, or in the last step before an end a name or an approval, and nothing uses
  for (const list of [...ir.paths.map((p) => p.steps), ir.anywhere].flatMap(rows))
    list.forEach((s, i) => {
      if (
        s.t === 'task' &&
        s.el?.id?.startsWith('Actions.HITL') &&
        (s.buttons?.length > 1 ||
          ((s.out || s.el.id.endsWith('|quick')) && (!list[i + 1] || list[i + 1].t === 'end'))) &&
        !setsOf(s).some((n) => read.has(n.split('.')[0]))
      )
        (ir.onlyEnds ??= []).push(`${s.label} (line ${s.n}): nothing uses what the person answers`);
    });
  for (const s of every)
    if (s.pin === 'bpmn:ManualTask')
      (ir.maybeEmpty ??= []).push(
        `${s.label} (line ${s.n}): the process tells nobody to do this and goes straight on. When the person hears of it from this process, end the line with [Actions.HITL]; when they already know to do it, leave it`,
      );
  // a person who gets hold of something gives it to the process only through "ask"
  for (const s of every)
    if (
      s.t === 'task' &&
      isForm(s) &&
      !setsOf(s).length &&
      /^(?:\S+\s+){0,4}?(collects?|gets?|gathers?|obtains?|provides?|enters?|finds?|uploads?|looks? up|fills? in)\s+\S/i.test(
        s.label,
      )
    )
      (ir.maybeEmpty ??= []).push(
        `${s.label} (line ${s.n}): nothing of this comes back to the process. When a later step needs it, or it has to be kept, add "ask <name>" under it, as "ask passport copy (file)"; else leave it`,
      );
  // "end" in a "for each" is the end of one round, and a "no" often means more than that
  const answered = new Set(every.filter((s) => isForm(s) && s.out).map((s) => s.out));
  for (const list of [...ir.paths.map((p) => p.steps), ir.anywhere].flatMap(rows))
    list.forEach((s, i) => {
      if (s.t !== 'loop') return;
      const next = list[i + 1],
        inside = (steps, asked) =>
          steps.forEach((k) => {
            if (
              k.t === 'end' &&
              asked &&
              !k.label.toLowerCase().split(/\W+/).includes(String(s.item).toLowerCase()) &&
              k.pin === 'bpmn:EndEvent' &&
              !k.error
            )
              (ir.maybeEmpty ??= []).push(
                `"${k.src}" (line ${k.n}): ends only this round, and the other items still have their turn${next ? `, and then comes "${short(next.label ?? next.src ?? 'the next step')}"` : ''}. When everything ends here, finish with "stop everything", after what the line does; when only this item is done, leave it`,
              );
            for (const a of k.arms ?? [])
              inside(
                a.steps,
                asked ||
                  (!!a.kw && (s.sequential || readsOf({ arms: k.arms }).some((n) => answered.has(n.split('.')[0])))),
              );
            if (k.t === 'repeat') inside(k.steps, asked);
          });
      inside(s.steps, false);
    });
  // a name such as BankUpload or Kronos in a step nobody chose an action for: the robot or the app is known
  const local = language(every.filter((s) => s.t === 'task' && s.label).map((s) => s.label));
  for (const s of every)
    if (/^bpmn:(Service|Send)Task$/.test(s.pin ?? '')) {
      const x =
        /\b[A-Z][a-z]+[A-Z]\w*/.exec(s.label)?.[0] ??
        (local === 'de' ? null : /(?<=\S\s)\p{Lu}\p{Ll}{2,}\p{L}*/u.exec(s.label)?.[0]);
      if (x)
        (ir.maybeEmpty ??= []).push(
          `${s.label} (line ${s.n}): when ${x} is an app or a system, end the line with [Intsvc.ActivityExecution], and when it is a robot with [Orchestrator.StartJob], also when the user connects it later; else leave it`,
        );
    }
  // "end" on one of the ways through a group ends the group alone, and the steps after it still run
  const leaves = (list, after) =>
    list.forEach((s, i) => {
      const next = list[i + 1] ?? after,
        inner = s.t === 'loop' || s.t === 'repeat' ? undefined : next;
      for (const l of [
        s.steps,
        ...(s.branches ?? []),
        ...(s.arms ?? []).map((a) => a.steps),
        ...(s.handlers ?? []).map((h) => h.steps),
      ])
        if (l) leaves(l, inner);
      if (s.t !== 'block' || !next || next.t === 'end') return;
      for (const k of flat(s.steps))
        if (k.t === 'end' && k !== s.steps.at(-1) && k.pin === 'bpmn:EndEvent' && !k.error && k.label !== 'Done')
          (ir.maybeEmpty ??= []).push(
            `"${k.src}" (line ${k.n}): ends only the group, and the process goes on with "${short(next.label ?? next.src ?? 'the next step')}". When everything ends here, finish with "stop everything", after what the line does; when it goes on, leave it`,
          );
    });
  for (const list of [...ir.paths.map((p) => p.steps), ir.anywhere]) leaves(list);
  // a way out of a person's answer that only ends, while another one does something
  const answers = new Set(every.filter((s) => s.el?.id?.startsWith('Actions.HITL') && s.out).map((s) => s.out)),
    ends = (list) => list.every((s) => s.t === 'end' && s.el?.id === 'bpmn:EndEvent' && !s.error);
  for (const list of [...ir.paths.map((p) => p.steps), ir.anywhere].flatMap(rows))
    list.forEach((s, i) => {
      const arms = s.t === 'task' ? [] : (s.arms ?? []).filter((a) => a.kw),
        after = list.slice(i + 1);
      if (!arms.some((a) => readsOf({ arms: [a] }).some((n) => answers.has(n.split('.')[0])))) return;
      const bare = arms.filter((a) => a.steps.length && ends(a.steps)),
        works = arms.some((a) => !ends(a.steps));
      if (!works && ends(after)) return;
      const says = bare.map((a) => `"${a.kw === 'else' ? 'else' : `${a.kw} ${a.text}`}" (line ${a.steps[0].n}`);
      if (!arms.some((a) => a.kw === 'else') && works && after.length && ends(after))
        says.push(`the answer that no "if" at line ${s.n} names (line ${after[0].n}`);
      for (const x of says) (ir.onlyEnds ??= []).push(`${x}): nothing is done here, it only ends`);
    });
  for (const [n, at] of lost)
    (ir.maybeEmpty ??= []).push(
      `${n} (set at line ${at.join(', ')}, and nothing reads or returns it: when it is the result, write "return ${n}" under the "end:" of the whole process, else read it in a step or leave it out)`,
    );
}

// Lists of steps that run one after the other.
const rows = (steps) => [
  steps,
  ...steps.flatMap((s) =>
    [s.steps, ...(s.branches ?? []), ...(s.arms ?? []).map((a) => a.steps), ...(s.handlers ?? []).map((h) => h.steps)]
      .filter(Boolean)
      .flatMap(rows),
  ),
];
// A result another step replaces before anything reads it, and an "on error <name>" that no "fail:" raises: neither does anything.
function lost(ir) {
  const tell = (x) => (ir.maybeEmpty ??= []).push(x),
    every = all(ir);
  for (const s of every)
    if (s.t === 'task' && s.out && s.el && s.target && !s.uses && !isForm(s) && !done(s) && isActivity(s.el, s.target))
      for (const k of every)
        for (const [o, key, at] of checksOf(k))
          if (key === 'text' || key === 'until') {
            const n = new RegExp(
              `(?<![\\w$.])(?:vars\\.)?(${s.out}\\.(?:is_?|has_?)?(?:success|successful|succeeded|ok|failed|failure|errors?))(?![\\w$.])`,
              'i',
            ).exec(o[key])?.[1];
            if (n)
              (ir.maybeEmpty ??= []).push(
                `${n} (line ${at.n ?? k.n}: nothing says "${s.label}" gives this, and a step that fails raises an error: write what happens then under that step, as "on error:", in place of this check)`,
              );
          }
  const fails = new Set(every.filter((s) => s.error).map((s) => s.label.toLowerCase()));
  for (const list of [...ir.paths.map((p) => p.steps), ir.anywhere].flatMap(rows))
    list.forEach((s, i) => {
      if (s.t !== 'task' || !s.out) return;
      const next = list.findIndex((k, n) => n > i && k.t === 'task' && k.out === s.out);
      if (next < 0) return;
      const between = list
        .slice(i + 1, next + 1)
        .flatMap((k) => flat([k]))
        .concat(s.handlers ?? []);
      if (!between.some((k) => readsOf(k).some((n) => n.split('.')[0] === s.out)))
        tell(
          `${s.out} (line ${list[next].n} replaces what line ${s.n} gave before anything reads it: give each its own name)`,
        );
    });
  // a step a system does reports errors of its own, by a code such as 404 or FINANCE_DOWN
  const reports = (s) =>
      s.t === 'task' && !!s.el && !!s.target && !isForm(s) && !isScript(s) && isActivity(s.el, s.target),
    known = new Set(
      every.some(reports)
        ? [
            ...ir.anywhere,
            ...every.filter((s) => reports(s) || flat(s.steps ?? []).some(reports)).flatMap((s) => s.handlers ?? []),
          ].filter((h) => /^(?=.*[A-Z\d])[A-Z\d_.-]+$/.test(h.code ?? ''))
        : [],
    );
  for (const h of [...ir.anywhere, ...every.flatMap((s) => s.handlers ?? [])])
    if (h.kind === 'error' && h.code && !known.has(h) && !fails.has(short(h.code).toLowerCase()))
      tell(
        `"${h.src}" (line ${h.n}) never runs, since nothing raises it: write "fail: ${h.code}" where that is found out, or "on error:" for a step that fails`,
      );
}
// The item of a "for each" is known in it alone.
function outside(ir, held) {
  const errors = [],
    every = all(ir),
    items = new Set(every.filter((s) => s.t === 'loop').map((s) => s.item)),
    known = new Set([...held.keys(), ...takes(ir), ...every.flatMap(setsOf)]);
  const walk = (steps, here) => {
    for (const s of steps ?? []) {
      for (const n of new Set(readsOf(s).map((x) => x.split('.')[0])))
        if (items.has(n) && !here.has(n) && !known.has(n))
          errors.push(
            `line ${s.n} "${s.src ?? s.label}": "${n}" is known only inside its "for each". Put this step in there, or keep what it needs with "name = ${n}.<field>" in the loop`,
          );
      walk(s.steps, s.t === 'loop' ? new Set([...here, s.item]) : here);
      s.branches?.forEach((b) => walk(b, here));
      s.arms?.forEach((a) => walk(a.steps, here));
      s.handlers?.forEach((h) => walk(h.steps, s.t === 'loop' ? new Set([...here, s.item]) : here));
    }
  };
  ir.paths.forEach((p) => walk(p.steps, new Set()));
  ir.anywhere.forEach((h) => walk(h.steps, new Set()));
  return errors;
}

// A script gives back what its code returns. One expression needs no "return", and code in quotes or a formula is code too.
const CODE = /^(script|code|js|javascript|formula|expression|calculation|result|value)$/i;
function code(s) {
  const at = `line ${s.n} "${s.src}"`,
    parses = (x) => {
      try {
        new Function('vars', 'iterator', x);
        return null;
      } catch (e) {
        return e.message;
      }
    };
  const x =
    !s.script &&
    s.values?.length === 1 &&
    (CODE.test(s.values[0].name) || s.values[0].name === s.out) &&
    s.values[0].value;
  if (x) {
    s.script = x.name
      ? `vars.${x.name}`
      : (x.js ?? (x.parts ? x.parts.map((p) => (p.name ? `{${p.name}}` : p.lit)).join('') : String(x.lit)));
    delete s.values;
  }
  if (!s.script) return [];
  // a remark after the code, in the outline's own form
  const plainer = s.script.replace(/^((?:(?!\/\/)[^\n])*?)\s+#(?=\s)[^\n"'`]*$/gm, '$1');
  if (plainer !== s.script && parses(s.script) && !parses(plainer)) s.script = plainer;
  const one = s.script
    .trim()
    .replace(/;$/, '')
    .replace(new RegExp(`^(?:(?:const|let|var)\\s+)?${s.out ?? 'result'}\\s*=(?!=)\\s*`), '');
  if (one && !parses(`return (${one}\n)`)) {
    s.script = `return ${one}`;
    return [];
  }
  const wrong = parses(s.script);
  if (wrong) return [`${at}: its code cannot run (${wrong}). Correct the lines under "js:"`];
  return /\breturn\b/.test(s.script)
    ? []
    : [`${at}: its code gives nothing back. End it with "return <what it works out>"`];
}
// "people <- result.response" under a script keeps all its code gives; a field the code plainly doesn't give is always empty.
function kept(s) {
  const has = gives(s.script),
    none = !has && fieldless(s.script),
    errors = [];
  for (const x of [...s.sets]) {
    if (has?.has(x.from.split('.')[0])) continue;
    let from = x.from;
    const path = /^result\.response\.(.+)/.exec(from)?.[1];
    if (has?.has(path?.split('.')[0])) from = path;
    while (/^(result|response|output)(\.|$)/i.test(from) && !has?.has(from.split('.')[0]))
      from = from.replace(/^\w+\.?/, '');
    const all_ = !from || (none && s.sets.length === 1 && [x.name, s.out].includes(from));
    if (all_) {
      if (!s.out || s.out === x.name) {
        s.out = x.name;
        s.keep = null;
        s.sets = s.sets.filter((y) => y !== x);
      } else x.from = null;
      continue;
    }
    x.from = from;
    const root = from.split('.')[0];
    if ((has && !has.has(root) && root !== s.out) || none)
      errors.push(
        `line ${x.n} "${x.src}": the code ${has ? `gives no "${root}"; it gives ${[...has].join(', ')}` : 'gives one value, with no fields'}. To keep all of it, write "${x.name} <- result"`,
      );
  }
  if (!s.sets.length) delete s.sets;
  return errors;
}
// What a web request keeps is read from the body it gets back, so "body" and "response" in front mean all of it. Any other
// name is a field, "result" too. Kept alone, "weather <- weather" with "weather.current" read later may mean that field or all
// of it, and the wrong one stops the run.
// The status of a web request is not in what it answers: "statusCode" says it, and so does "status" or "code" held against a number like 200.
const STATUS = /^(?:(?:result\.)?response\.)?(?:(http_?status(?:_?code)?|status_?code)|status|code)$/i,
  HTTP = '[1-5]\\d\\d(?![\\d.])';
const against = (n) =>
  new RegExp(
    `(?<![\\w$.])(?:vars\\.)?${n.replace(/\./g, '\\??\\.')}(?![\\w$.])\\s*(?:is not|is|[=!]==?|[<>]=?)\\s*["']?${HTTP}`,
    'i',
  );
const checksOf = (s) => [
  ...(s.arms ?? []).filter((a) => a.kw && a.kw !== 'else').map((a) => [a, 'text', a]),
  ...(s.until ? [[s, 'until', s.untilAt ?? s]] : []),
  ...(s.script ? [[s, 'script', s]] : []),
  ...(s.values ?? []).filter((v) => v.value?.js).map((v) => [v.value, 'js', v]),
  ...(s.assign?.js ? [[s.assign, 'js', s]] : []),
];
function statuses(s, every) {
  const out = s.out ?? s.sets?.find((x) => /^(?:(?:result\.)?response|(?:response\.)?body)$/i.test(x.from ?? ''))?.name,
    errors = [],
    checks = every.flatMap(checksOf),
    names = new Set();
  for (const x of s.sets ?? []) {
    const m = STATUS.exec(x.from ?? '');
    if (!m) continue;
    if (m[1] || checks.some(([o, k]) => against(x.name).test(o[k]))) {
      x.status = true;
      names.add(x.name);
    } else if (!checks.some(([o, k]) => new RegExp(`(?<![\\w$.])${x.name}\\s*(is|==)`).test(o[k])))
      errors.push(
        `line ${x.n} "${x.src}": say which is meant: "${x.name} <- statusCode" for the number the request came back with, such as 200, or "${x.name} <- body.${x.from.split('.').at(-1)}" for a field of what it answers`,
      );
  }
  // the same read off the answer the step keeps
  if (out)
    for (const f of ['statusCode', 'status_code', 'status', 'code']) {
      const n = `${out}.${f}`,
        all_ = /^status_?code$/i.test(f),
        read = new RegExp(`(?<![\\w$.])(vars\\.)?${out}\\??\\.${f}(?![\\w$])`, 'g');
      if (!all_ && !checks.some(([o, k]) => against(n).test(o[k]))) continue;
      const own = `${out}Status`;
      let used = false;
      for (const k of every) {
        for (const [o, key] of checksOf(k))
          o[key] = o[key].replace(read, (_, v) => {
            used = true;
            return `${v ?? ''}${own}`;
          });
        for (const v of [...(k.values ?? []).map((x) => x.value), k.assign].filter(Boolean))
          for (const x of [v, ...(v.parts ?? [])])
            if (x.name === n) {
              used = true;
              x.name = own;
            }
        for (const key of ['shows', 'returns'])
          if (k[key]?.includes(n)) {
            used = true;
            k[key] = k[key].map((x) => (x === n ? own : x));
          }
      }
      if (used) {
        names.add(own);
        if (!s.sets?.some((x) => x.name === own))
          (s.sets ??= []).push({ name: own, from: 'statusCode', status: true, n: s.n, src: s.src });
      }
    }
  // a request answered with 400 or more fails, so what checks for it afterwards is never reached
  const caught = every.some((k) => k.handlers?.some((h) => h.kind === 'error'));
  for (const [o, k, at] of checks)
    if (k === 'text' || k === 'until')
      for (const n of names) {
        const m = new RegExp(`${against(n).source.replace(HTTP, `(${HTTP})`)}`, 'i').exec(o[k]);
        if (!m) continue;
        const code = Number(m[1]),
          equal = /(\bis|==)\s*["']?\d+$/i.test(m[0]);
        if (code >= 400 ? equal || !caught : code === 200 && !caught)
          errors.push(
            `line ${at.n ?? s.n} "${at.src ?? o[k]}": a request that comes back with 400 or more fails, so this check never sees it. Write what happens then under "${s.label}" (line ${s.n}), as "on error ${code >= 400 ? code : 404}:" for one number or "on error:" for any, and leave this check out`,
          );
      }
  return errors;
}
function answered(s, every) {
  const unsure =
    s.sets.length > 1
      ? []
      : s.sets.filter(
          (x) =>
            !x.status &&
            (x.from === x.name || /^(content|result|output)$/.test(x.from)) &&
            every.some(
              (k) =>
                readsOf(k).some((n) => n.startsWith(`${x.name}.`)) ||
                new RegExp(`\\bJSON\\.parse\\(\\s*vars\\.${x.name}\\s*\\)`).test(k.script ?? ''),
            ),
        );
  if (unsure.length)
    return unsure.map(
      (x) =>
        `line ${x.n} "${x.src}": say which is meant: "${x.name} <- body" for all the request gets back, or "${x.name} <- body.${x.from}" for the field "${x.from}" in it`,
    );
  for (const x of s.sets)
    if (x.from && !x.status)
      x.from = x.from.replace(/^(?:(?:result\.)?response(?:\.|$))?(?:body(?:\.|$))?/i, '') || null;
  for (const x of s.sets) if (x.status) x.from = 'code';
  const all_ = !s.out && s.sets.find((x) => x.from === null);
  if (all_) {
    s.out = all_.name;
    s.keep = null;
    s.sets = s.sets.filter((x) => x !== all_);
  }
  return [];
}
// What a web request gives back is an object by the time code reads it: parsing it again stops the run, and "answer.body" is
// not in it. Where the answer does hold a text, or a field called "body", that still counts.
function opened(code, names) {
  for (const n of names) {
    const part = (k) => `(vars.${n}.${k} !== undefined ? vars.${n}.${k} : vars.${n})`,
      read = (x) => `(typeof ${x} === "string" ? JSON.parse(${x}) : ${x})`;
    code = code
      .replace(new RegExp(`\\bJSON\\.parse\\(\\s*vars\\.${n}(?:\\??\\.(body|content))?\\s*\\)`, 'g'), (_, k) =>
        read(k ? part(k) : `vars.${n}`),
      )
      .replace(new RegExp(`(?<![\\w$.])vars\\.${n}\\??\\.body(?=\\??\\.\\w)`, 'g'), part('body'));
  }
  return code;
}
const takes = (ir) => ir.starts.flatMap((s) => s.takes.map((x) => x.name));
// Everything the outline reads, as written: "claim", "triage.rationale".
export function reads(ir, but = [], conditions = true) {
  return all(ir).flatMap((s) => readsOf(s, !but.includes(s), conditions));
}
function readsOf(s, own = true, conditions = true) {
  const out = [];
  {
    if (own) for (const x of s.values ?? []) out.push(...valueReads(x.value));
    out.push(
      ...valueReads(s.assign),
      ...(s.shows ?? []),
      ...(own ? (s.returns ?? []) : []),
      ...(s.script ? valueReads({ js: s.script }) : []),
    );
    if (s.t === 'loop') out.push(s.list);
    for (const x of [s, ...(s.handlers ?? []), ...(s.t === 'race' ? s.arms : [])])
      if (x.timer?.name) out.push(x.timer.name);
    if (conditions)
      for (const t of [
        ...(s.arms ?? []).filter((a) => a.kw && a.kw !== 'else').map((a) => a.text),
        ...(s.until ? [s.until] : []),
      ]) {
        const c = condition(t);
        if (c?.js) out.push(...valueReads({ js: c.js }));
        else for (const p of c?.parts ?? []) if (p.lhs) out.push(p.lhs);
      }
  }
  return out;
}
const list = (o) =>
  Object.entries(o)
    .map(([k, t]) => `${k} (${t.type ?? t})`)
    .join(', ');

// Checks each step that has its resource against what the resource declares, and settles which result `<name> =` keeps.
// Returns one line for each thing to fix.
export function plan(ir) {
  const errors = [],
    used = reads(ir),
    at = (x) => `line ${x.n} "${x.src}"`;
  for (const s of all(ir)) {
    if (s.t !== 'task') continue;
    if (s.retry && (isForm(s) || !isActivity(s.el, s.target)))
      errors.push(
        `${at(s)}: only work a system does is tried again. Leave the "retry" line out; to ask a person again, put this step in a "repeat:" that ends with "until <they answered>"`,
      );
    if (s.asks && !isForm(s)) errors.push(`${at(s)}: only a step a person does asks for something`);
    // what a message or a job has to say is one of its values, once it is connected
    if (s.shows && !isForm(s)) {
      const given = new Set((s.values ?? []).flatMap((x) => valueReads(x.value)));
      s.tells = s.shows.filter((n) => !given.has(n));
      delete s.shows;
    }
    if (s.script && !isScript(s)) errors.push(`${at(s)}: only a script step holds "js:" code`);
    const w = s.uses;
    // "row <- bounds.row" under "bounds = …" names the step's own result again; only what it gives inside counts
    if (
      s.out &&
      !Object.keys(w?.gives ?? {}).some((k) => k.split('.')[0] === s.out) &&
      !new RegExp(`\\b${s.out}\\s*[:,}]`).test(s.script ?? '')
    )
      for (const x of s.sets ?? []) if (x.from?.startsWith(`${s.out}.`)) x.from = x.from.slice(s.out.length + 1);
    if (isScript(s) && s.out) {
      s.keep = null;
      continue;
    }
    if (!w) {
      if (isHttp(s)) s.keep = null;
      continue;
    }
    if (w.takes) {
      const given = new Map((s.values ?? []).map((x) => [x.name, x]));
      for (const x of s.values ?? []) {
        const t = w.takes[x.name];
        if (!t) {
          const near = Object.keys(w.takes).find((k) => k.toLowerCase() === x.name.toLowerCase());
          if (near) {
            x.name = near;
            given.set(near, x);
          } else {
            errors.push(`${at(x)}: "${w.name}" takes no "${x.name}"; it takes ${list(w.takes) || 'nothing'}`);
            continue;
          }
        }
        if (w.takes[x.name].lookup && typeof x.value.lit !== 'string')
          errors.push(
            `${at(x)}: "${x.name}" is picked from a list while the process is built, so it needs fixed text in quotes`,
          );
      }
      const known = new Set([...used, ...all(ir).flatMap(setsOf)].map((x) => x.split('.')[0]));
      for (const [k, t] of Object.entries(w.takes)) {
        if (given.has(k)) continue;
        // a value the process holds under the argument's own name needs no line
        const same = !t.lookup && [...known].find((x) => x.toLowerCase() === k.toLowerCase());
        if (same) (s.values ??= []).push({ name: k, value: { name: same }, n: s.n, src: s.src });
        // the step keeps its resource, and what is still open is told
        else if (t.required)
          (s.missing ??= []).push({
            name: k,
            type: t.type,
            says: `${k} (${t.type}${t.help ? `: ${t.help}` : ''}${
              t.choices?.length
                ? `; one of ${t.choices
                    .slice(0, 20)
                    .map((c) => `"${c}"`)
                    .join(', ')}`
                : t.lookup
                  ? '; fixed text'
                  : ''
            })`,
          });
      }
    }
    // nothing it takes is required, and it gets none of it: it would run on nothing
    if (Object.keys(w.takes ?? {}).length && !s.values?.length && !s.missing)
      (ir.maybeEmpty ??= []).push(`${s.label}: gets nothing, and it takes ${list(w.takes)}`);
    if (!w.gives) {
      if (s.out) s.keep = null;
      continue;
    }
    const names = Object.keys(w.gives);
    for (const x of s.sets ?? [])
      if (names.length && !names.includes(x.from) && !names.includes(x.from.split('.')[0]))
        errors.push(`${at(x)}: "${w.name}" gives no "${x.from}"; it gives ${list(w.gives)}`);
    if (!s.out || s.sets?.some((x) => x.name === s.out)) continue;
    const mine = used.filter((x) => x.split('.')[0] === s.out),
      dotted = mine.filter((x) => x.includes('.')).map((x) => x.split('.')[1]);
    const missing = dotted.filter((f) => names.length && !names.some((k) => k.split('.')[0] === f));
    const same = names.find((k) => k.toLowerCase() === s.out.toLowerCase());
    // a rule answers { decision: { column } }: "team.why" reads a column, so the step keeps that decision
    const of = w.kind === 'rule' ? [...new Set(names.map((k) => k.split('.')[0]))] : [];
    if (
      of.length === 1 &&
      dotted.length &&
      dotted.length === mine.length &&
      dotted.every((f) => names.includes(`${of[0]}.${f}`)) &&
      !mine.every((x) => names.includes(x.split('.').slice(1).join('.')))
    ) {
      s.keep = of[0];
      continue;
    }
    if (w.kind === 'rule' && names.length !== 1 && !same)
      errors.push(
        `${at(s)}: "${w.name}" gives ${list(w.gives)}; keep what the process needs with "<name> <- <result>" under the step, one per line`,
      );
    else if (dotted.length && dotted.length === mine.length) {
      if (missing.length) errors.push(`${at(s)}: "${w.name}" gives no "${missing[0]}"; it gives ${list(w.gives)}`);
      s.keep = null;
    } else if (names.length === 1) s.keep = names[0];
    else if (same) s.keep = same;
    else if (!mine.length || !names.length || w.kind === 'connector') s.keep = null;
    else
      errors.push(
        `${at(s)}: "${w.name}" gives ${list(w.gives)}; say which one "${s.out}" is, with "${s.out} <- <result>" under the step, or read it as ${s.out}.<result>`,
      );
  }
  return errors;
}
