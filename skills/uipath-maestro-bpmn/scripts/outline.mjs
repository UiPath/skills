// Pseudocode outline -> process tree. Strict: every line is a keyword or a step tagged with its element, and anything
// else is an error naming the line. Pure text handling: no network, no eval. Element tags are checked against the
// registry by the caller (model.mjs), which knows the elements; this file only knows where each tag stands.

import { COUNT, duration, moment, nextClock, passes, saysTime, schedule } from './times.mjs';

// What a timer waits: a duration, or a date.
const clock = (text) => moment(text) ?? duration(text) ?? nextClock(text);
// A name in letters an id cannot hold, in ones it can: "einschätzung" -> "einschaetzung".
const LETTERS = {
  ä: 'ae',
  ö: 'oe',
  ü: 'ue',
  ß: 'ss',
  Ä: 'Ae',
  Ö: 'Oe',
  Ü: 'Ue',
  æ: 'ae',
  Æ: 'Ae',
  ø: 'o',
  Ø: 'O',
  å: 'a',
  Å: 'A',
  ł: 'l',
  Ł: 'L',
  œ: 'oe',
};
export const latin = (word) =>
  word
    .normalize('NFC')
    .replace(/[^\x00-\x7f]/g, (c) => LETTERS[c] ?? c.normalize('NFD').replace(/[\u0300-\u036f]/g, ''));
const FOREIGN = /[\p{L}_][\p{L}\p{N}_]*(?:-\p{L}[\p{L}\p{N}_]*)*/gu;

// A comment runs from a "#" that starts a line or follows a space, and is followed by a space, to the end of the line; one
// inside quotes is text, and so is "#general".
export function uncomment(raw) {
  let quote = null;
  for (let i = 0; i < raw.length; i++) {
    const c = raw[i];
    if (quote) {
      if (c === '\\') i++;
      else if (c === quote) quote = null;
    } else if (c === '"') quote = c;
    else if (c === '#' && (i === 0 || /\s/.test(raw[i - 1])) && (i === raw.length - 1 || /\s/.test(raw[i + 1])))
      return raw.slice(0, i).trimEnd();
  }
  return raw;
}

// What a value line gives a step: "text", text with {name} in it, a number or true/false, a name the process holds,
// `js: <expression>`, or a JSON list or object. Null when it is none of these.
const NAME = /^[A-Za-z_]\w*(\.[\w$]+)*$/;
export function valueOf(text) {
  const t = text.trim(),
    js = /^js:\s*(.+)$/s.exec(t);
  if (js) return { js: js[1].trim() };
  if (/^-?\d+(\.\d+)?$/.test(t)) return { lit: Number(t) };
  if (/^(true|false|null)$/.test(t)) return { lit: JSON.parse(t) };
  if (/^".*"$/s.test(t)) {
    let v;
    try {
      v = JSON.parse(t);
    } catch {
      return null;
    }
    // "{count + 1} left": a sum in braces is worked out, and other code there is not text either
    const inside = [...v.matchAll(/\{([^{}"]+)\}/g)]
      .map((m) => m[1].trim())
      .filter((x) => !/^[A-Za-z_]\w*(\.[\w$]+)*$/.test(x));
    if (inside.some((x) => valueOf(x)?.type))
      return {
        js: v
          .split(/(\{[^{}"]+\})/)
          .map((b) => {
            const x = /^\{([^{}"]+)\}$/.exec(b)?.[1].trim(),
              of = x && valueOf(x);
            return !b ? '' : of?.type ? `(${of.js})` : of?.name ? `vars.${x}` : JSON.stringify(b);
          })
          .filter(Boolean)
          .reduce((s, b, i) => (i ? `${s} + ${b}` : b[0] === '"' ? b : `"" + ${b}`), ''),
        type: 'string',
      };
    if (inside.some((x) => /^[A-Za-z_][\w.$]*\s*(\(|\[|\|\||&&|\?)/.test(x))) return null;
    const bits = v.split(/\{([A-Za-z_]\w*(?:\.[\w$]+)*)\}/);
    return bits.length === 1
      ? { lit: v }
      : { parts: bits.map((b, i) => (i % 2 ? { name: b } : { lit: b })).filter((b) => b.name || b.lit) };
  }
  if (/^[[{]/.test(t))
    try {
      return { lit: JSON.parse(t) };
    } catch {
      return null;
    }
  if (NAME.test(t)) return { name: t };
  // a sum of names, numbers and quoted text, each operator between spaces: "failed + 1", "price * 1.2"
  const bits = t.match(/"(?:[^"\\]|\\.)*"|\S+/g) ?? [],
    sum = bits.flatMap((b) => (b[0] === '"' ? [b] : b.split(/([()])/).filter(Boolean)));
  const isOperator = (b) => /^[-+*/%]$/.test(b),
    isValue = (b) => b[0] === '"' || /^-?\d+(\.\d+)?$/.test(b) || NAME.test(b);
  let shape = sum.map((b) => (/^[()]$/.test(b) ? b : isOperator(b) ? 'o' : isValue(b) ? 'v' : '?')).join('');
  for (let was; was !== shape;) {
    was = shape;
    shape = shape.replace(/\(v(ov)*\)/g, 'v');
  }
  if (!sum.some(isOperator) || !/^v(ov)*$/.test(shape)) return null;
  // a text in a sum may have names in it too
  const said = (b) => {
    const v = /\{[^{}"]+\}/.test(b) && valueOf(b);
    return v?.js
      ? `(${v.js})`
      : v?.parts
        ? `(${v.parts[0].name ? '"" + ' : ''}${v.parts.map((p) => (p.name ? `vars.${p.name}` : JSON.stringify(p.lit))).join(' + ')})`
        : b;
  };
  return {
    js: sum.map((b) => (NAME.test(b) ? `vars.${b}` : b[0] === '"' ? said(b) : b)).join(' '),
    type: sum.some((b) => b[0] === '"') ? 'string' : 'number',
  };
}
// What a line says is counted or built up from itself starts from nothing: "failed = failed + 1".
const fromNothing = (value, name) =>
  value?.type
    ? {
        ...value,
        js: value.js.replace(
          new RegExp(`\\bvars\\.${name}\\b(?!\\.)`, 'g'),
          `(vars.${name} || ${value.type === 'string' ? '""' : 0})`,
        ),
        own: new RegExp(`\\bvars\\.${name}\\b`).test(value.js),
      }
    : value;
// The variables an expression reads, as written: vars.a.b -> "a.b".
export const jsReads = (code) => [...code.matchAll(/\bvars\.([A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*)/g)].map((m) => m[1]);
// Everything a value reads.
export const valueReads = (v) =>
  !v ? [] : v.name ? [v.name] : v.js ? jsReads(v.js) : (v.parts ?? []).map((p) => p.name).filter(Boolean);

// A condition's comparisons, with what stands between them ("and", "or", brackets) at every odd place. Quoted text is kept whole.
export const pieces = (text) => {
  const out = [''];
  for (const [x] of text.matchAll(/"(?:[^"\\]|\\.)*"|\s+(?:and|or)\s+|\s*\(\s*|\s*\)|[^]/gi))
    if (/^(\s+(and|or)\s+|\s*\(\s*|\s*\))$/i.test(x)) out.push(x, '');
    else out[out.length - 1] += x;
  return out;
};
const NUMBER = "(?:-|(?:US|CA|A)?[$€£]\\s*|(?:USD|EUR|GBP|CHF)\\s+)?-?\\d(?:[\\d.,]|['’ ](?=\\d{3}(?!\\d)))*",
  SIZE = '(?:\\s*(?:k|thousand|million|billion|bn)\\b)?';
// "over five thousand": a count in words, before a size or after a measure
const COUNTED = Object.keys(COUNT)
  .filter((w) => !/^(an?|other|second|third|fourth)$/.test(w))
  .join('|');
const MORE = '(?:more|greater|higher|larger|bigger)',
  LESS = '(?:less|fewer|lower|smaller)',
  AGAINST = { '>': '<=', '>=': '<', '<': '>=', '<=': '>' };
// each sign, the words for it that end in "than" or the sign itself, and those that count only before a number: "is under review" is a state
const MEASURES = [
  ['>=', `${MORE} than or equal to|no ${LESS} than|>=`, 'at least'],
  ['<=', `${LESS} than or equal to|no ${MORE} than|<=`, 'at most|up to|within'],
  ['>', `${MORE} than|>`, 'over|above|exceeds?'],
  ['<', `${LESS} than|<`, 'under|below'],
].map(([op, any, number]) => [
  op,
  new RegExp(
    `\\s+(?:is\\s+|does\\s+)?(not\\s+)?(?:(?:${any})\\s*(?=${NUMBER}|[A-Za-z_])|(?:${number})\\s+(?=${NUMBER}))`,
    'gi',
  ),
]);
const BETWEEN = new RegExp(
  `([A-Za-z_][\\w.]*)\\s+(?:is\\s+)?(not\\s+)?between\\s+(${NUMBER}${SIZE})\\s+and\\s+(${NUMBER}${SIZE})`,
  'gi',
);
const OR_MORE = new RegExp(
  `\\s+is\\s+(not\\s+)?(${NUMBER}\\s*(?:%|(?!or\\b)[a-z]+)?)\\s+or\\s+(?:(more|higher|greater|above|over)|less|fewer|lower|below|under)\\b(?!\\s+than|\\s+${NUMBER})`,
  'gi',
);
// What is measured, said with signs: "is not over 300" -> "<= 300", "is 5 or more" -> ">= 5", "is between 1 and 5" -> both ends.
const signs = (text) => {
  const plain = text
    .replace(
      new RegExp(`\\b(${COUNTED}|a|an)(?=\\s+(?:hundred|thousand|million|billion)\\b)`, 'gi'),
      (w) => COUNT[w.toLowerCase()] ?? 1,
    )
    .replace(/\b(\d+) hundred\b/gi, (_, n) => n * 100)
    .replace(
      new RegExp(`\\b(than|over|above|under|below|at least|at most|up to|within|exceeds?)\\s+(${COUNTED})\\b`, 'gi'),
      (_, w, n) => `${w} ${COUNT[n.toLowerCase()]}`,
    )
    .replace(/\b(is|does)n['’]t\b/gi, '$1 not')
    .replace(/\s+(?:is\s+(not\s+)?equal\s+to|(does\s+not\s+)equal|equals)\s+/gi, (_, a, b) =>
      a || b ? ' is not ' : ' is ',
    )
    .replace(BETWEEN, (_, n, not, a, b) => (not ? `(${n} < ${a} or ${n} > ${b})` : `(${n} >= ${a} and ${n} <= ${b})`))
    .replace(OR_MORE, (_, not, n, up) => {
      const op = up ? '>=' : '<=';
      return ` ${not ? AGAINST[op] : op} ${n}`;
    });
  return MEASURES.reduce((s, [op, re]) => s.replace(re, (_, not) => ` ${not ? AGAINST[op] : op} `), plain);
};
const spans = (text) =>
  text
    .split(/("(?:[^"\\]|\\.)*")/)
    .map((x, k) => (k % 2 ? x : signs(x)))
    .join('');
// "$5,000", "5.000 EUR", "2,5", "5k", "3 million", "90%", "10 days" -> the number, or null when what stands after it could change its size.
const TIMES = { k: 1e3, thousand: 1e3, million: 1e6, billion: 1e9, bn: 1e9 },
  UNITS =
    /^(%|percent|[$€£]|euros?|dollars?|pounds?|(second|minute|hour|day|week|month|year|item|line|piece|unit|point|page|person|time|mile)s?|people|kg|km|usd|eur|gbp)$/i,
  CURRENCY = /^(?!MIO|MLN|BLN|MRD|BIO)[A-Z]{3}$/;
function numberIn(text) {
  const m = /^(-?)\s*((?:US|CA|A)?[$€£]|(?:USD|EUR|GBP|CHF)\s)?\s*(-?)(\d[\d.,]*?)\s*([a-z%$€£]*)$/i.exec(
    text.trim().replace(/(?<=\d)['’ ](?=\d{3}(?!\d))/g, ''),
  );
  if (!m || /^0\d/.test(m[4])) return null;
  // "5m" alone may be metres or minutes; with a currency it is millions
  const [, minus, coin, minus2, digits, after] = m,
    times = coin && /^m$/i.test(after) ? 1e6 : TIMES[after.toLowerCase()];
  if (after && !times && !UNITS.test(after) && !CURRENCY.test(after)) return null;
  // a comma or a point before three digits parts the thousands, except a single point, as in 1.125; "5.000" is five thousand
  const n = /^\d{1,3}(,\d{3})+(\.\d+)?$/.test(digits)
    ? digits.replace(/,/g, '')
    : /^[1-9]\d{0,2}((\.\d{3}){2,}|\.000)(,\d+)?$/.test(digits) || /^\d{1,3}(\.\d{3})+,\d+$/.test(digits)
      ? digits.replace(/\./g, '').replace(',', '.')
      : /^\d+(\.\d+)?$/.test(digits)
        ? digits
        : /^\d+,\d+$/.test(digits)
          ? digits.replace(',', '.')
          : null;
  return n === null ? null : `${minus || minus2}${times ? Number((Number(n) * times).toFixed(6)) : n}`;
}
// Left in what "is" compares with, it measures in a way that is not read: comparing it as text would always or never hold.
const UNREAD = new RegExp(
  `[<>]|^(?:after|before|later|earlier|(?:one|any|either)\\s+of)\\s|\\bthan\\b|\\b(?:within|exceed\\w*)\\s|\\b(?:over|above|under|below|at least|at most|up to|between|about|around|nearly|almost|roughly)\\s+${NUMBER}`,
  'i',
);

// A number among other words, "a minimum of 500" or "from 100 to 500", measures in a way that is not read. "Tier 1", or "level 2"
// for a level, is a name; so is anything in quotes.
const ALONE = /(^|\s)[$€£]?\d[\d.,]*%?(?=\s|$)/;
const measures = (lhs, rhs) =>
  /\s/.test(rhs) &&
  ALONE.test(rhs) &&
  !(
    /^[A-Z]\w* \d+$/.test(rhs) ||
    (/^[a-z]+ \d+$/i.test(rhs) && lhs.toLowerCase().includes(rhs.split(' ')[0].toLowerCase()))
  );
// "days > 1 month": the name counts in one unit of time and the number stands in another
const SPAN = /^(second|minute|hour|day|week|month|year)s?$/i,
  spanOf = (w) => SPAN.exec(w)?.[1].toLowerCase();
const unlike = (lhs, rhs) => {
  const has = lhs
      .replace(/([a-z\d])([A-Z])/g, '$1_$2')
      .split(/[_.]/)
      .map(spanOf)
      .filter(Boolean),
    unit = rhs.split(/\s+/).map(spanOf).find(Boolean);
  return !!unit && has.length > 0 && !has.includes(unit);
};

const turned = (c) => c && { ...c, op: AGAINST[c.op] ?? (c.op === '==' ? '!=' : '==') };
// "not (a and b)": every comparison in the brackets the other way round, "and" and "or" swapped. Both at one level without
// brackets of their own would change which goes first, so that is not read.
function turnAll(parts, at) {
  const levels = [];
  for (let i = at, deep = 0; i < parts.length; i++) {
    const p = parts[i];
    if (p === '(') {
      deep++;
      levels[deep] = null;
    } else if (p === ')') {
      if (!--deep) return true;
    } else if (typeof p === 'string') {
      if (levels[deep] && levels[deep] !== p) return false;
      levels[deep] = p;
      parts[i] = p === '&&' ? '||' : '&&';
    } else parts[i] = turned(p);
  }
  return false;
}
// "both a and b", "either a or b", "neither a nor b" and a comma before "and" say how a condition hangs together: the same
// with brackets, or null when which part belongs where is not certain.
export function joint(text) {
  if (/\bjs:/.test(text)) return text;
  const held = [],
    bare = text.replace(/"(?:[^"\\]|\\.)*"/g, (x) => `\u0001${held.push(x) - 1}\u0001`),
    full = (s) => s.replace(/\u0001(\d+)\u0001/g, (_, k) => held[k]);
  let s = bare.replace(/\bis\s+neither\s+(.+?)\s+nor\s+/gi, 'is not $1 or ').replace(/\bis\s+either\s+/gi, 'is ');
  // "x > 5 and either b is c or d is e"
  const tail = /^([^()]+?)\s+(and|or)\s+(?:both|either)\s+([^()]+)$/i.exec(s),
    far = (w) => (/^and$/i.test(w) ? /\sor\s/i : /\sand\s/i);
  if (
    tail &&
    far(tail[2]).test(tail[3]) &&
    !far(tail[2]).test(tail[1]) &&
    !new RegExp(`\\s${tail[2]}\\s`, 'i').test(tail[3])
  )
    return full(`${tail[1]} ${tail[2]} (${tail[3]})`);
  const and = /\sand\s/i.test(s.replace(/\bbetween\s+\S+(\s+\S+)?\s+and\s/gi, '')),
    or = /\sor\s(?!equal\b|more\b|less\b|higher\b|above\b|fewer\b|lower\b|below\b|greater\b)/i.test(s),
    mixed = and && or;
  const parted = /,\s+(and|or)\s+/i.exec(s);
  if (/^neither\s/i.test(s)) {
    if (and || or) return null;
    return full(s.replace(/^neither\s+/i, 'not ').replace(/,?\s+nor\s+/gi, ' and not '));
  }
  if (/^both\s/i.test(s) && and) {
    if (or) return null;
    s = s.slice(5);
  }
  if (/^either\s/i.test(s) && or) {
    if (and && !/,\s+or\s/i.test(s)) return null;
    s = s.slice(7);
  }
  if (parted) {
    const at = s.search(/,\s+(and|or)\s+/i),
      rest = s.slice(at).replace(/^,\s+/, ''),
      [word] = rest.split(/\s/);
    if (mixed && (/[()]/.test(s) || /,\s+(and|or)\s+/i.test(rest))) return null;
    s = mixed
      ? `(${s.slice(0, at)}) ${word} (${rest.slice(word.length).trim()})`
      : s.replace(/,(?=\s+(and|or)\s)/gi, '');
  }
  return /(^|\b(and|or)\s+|\()\s*(both|either|neither)\s.*([<>=]|\bis\b)/i.test(s) ? null : full(s);
}

// "is one of a, b" names each thing it may be, as "is a or b" does
const eachOf = (text) =>
  text.replace(
    /\b(is\s+(?:not\s+)?)(?:one|any|either)\s+of:?\s+[([]?((?:"[^"]*"|[^\s,()[\]"]+)(?:\s*,?\s+(?:or\s+(?!not\b|[(]|(?:vars\.)?[A-Za-z_][\w.]*\s*(?:is\b|has\b|does\b|[<>=!]|over\b|under\b|above\b|below\b|at\b|exceeds?\b|contains\b)))?(?:"[^"]*"|(?!and\b|or\b)[^\s,()[\]"]+))*)[)\]]?(?=\s+(?:and|or)\s|\s*\)|\s*$)/gi,
    (all, is, list) => {
      const each =
        list
          .match(/("[^"]*"|[^,"]+?)(?=\s*,|\s+or\s|\s*$)/g)
          ?.map((x) => x.replace(/^[\s,]*(or\s+)?/i, '').trim())
          .filter(Boolean) ?? [];
      return each.length > 1 && !each.some((x) => x[0] !== '"' && /\b(is|not|has|does)\b|[<>=!]/i.test(x))
        ? `${is}${each.map((x) => (/\s/.test(x) && x[0] !== '"' ? `"${x}"` : x)).join(' or ')}`
        : all;
    },
  );
// "<name> is <value>", "<name> is not <value>", "<name> > 5000", joined by and/or -> { parts, reads[], values{name:[...]} } or null.
export function condition(text) {
  const js = /^(?:.+?,\s*)?js:\s*(.+)$/.exec(text);
  if (js) {
    const values = {};
    for (const [, name, , word] of js[1].matchAll(/\bvars\.([\w.]+)\s*[!=]==?\s*(["'])(.*?)\2/g))
      (values[name] ??= []).push(word);
    return { js: js[1].trim(), parts: [], reads: [...new Set(jsReads(js[1]).map((p) => p.split('.')[0]))], values };
  }
  const reads = new Set(),
    values = {},
    parts = [];
  text = eachOf(text);
  // one comparison, or null
  const compare = (bit) => {
    const m = /^([A-Za-z_][\w.]*)\s*(is not\b|is\b|==|!=|>=|<=|>|<)\s*(.+)$/.exec(bit.trim());
    if (!m || (/^is/.test(m[2]) && !/^["']/.test(m[3]) && UNREAD.test(m[3]))) return null;
    const [, lhs, op, raw] = m,
      rhs = raw.trim().replace(/^["']|["']$/g, ''),
      as = { is: '==', 'is not': '!=' }[op] ?? op;
    if (rhs === 'null' && /^[=!]=$/.test(as)) {
      reads.add(lhs.split('.')[0]);
      return { lhs, op: as, rhs };
    }
    const num =
        raw.trim()[0] !== '"' &&
        (/^[<>]/.test(as) ||
          /^[^a-z]*(?:(?:USD|EUR|GBP|CHF|US\$)\s*)?\d[\d.,'’ ]*(?:\s*(?:k|thousand|million|billion|bn))?$/i.test(rhs))
          ? numberIn(rhs)
          : null,
      bool = /^(true|false)$/i.test(rhs) ? rhs.toLowerCase() : null;
    if (
      !/^["']/.test(raw.trim()) &&
      ((num === null && bool === null && !/^[<>]/.test(as) && measures(lhs, rhs)) || unlike(lhs, rhs))
    )
      return null;
    reads.add(lhs.split('.')[0]);
    if (num === null && bool === null) (values[lhs] ??= []).push(rhs);
    return {
      lhs,
      op: as,
      rhs: num ?? bool ?? JSON.stringify(rhs),
      ...(/^["']/.test(raw.trim()) ? { quoted: true } : {}),
    };
  };
  // "decision is pay or reject" and "decision is (pay or reject)" name the thing once; "is not a or b" is neither of them
  if (/\s(and|or)\s*$/i.test(text)) return null;
  const all = pieces(spans(text)),
    more = (x) => /^("[^"]*"|'[^']*'|[\w-]+)$/.test(x.trim());
  let last = null,
    from = -1,
    open = null,
    inherits = false;
  const negated = [];
  const shut = () => {
    if (inherits) parts.push(')');
    inherits = false;
  };
  for (let i = 0; i < all.length; i++) {
    const x = all[i].trim(),
      next = all[i + 1]?.trim();
    if (i % 2) {
      if (x === '(') {
        if (!open) shut();
        parts.push('(');
        if (open) open.deep++;
      } else if (x === ')') {
        shut();
        parts.push(')');
        if (open && !--open.deep) open = null;
        last = null;
      } else {
        const goes =
          !open &&
          last &&
          /^[=!]=$/.test(last.op) &&
          more(all[i + 1] ?? '') &&
          (x.toLowerCase() === 'or' || last.op === '!=');
        if (goes && !inherits) {
          parts.splice(from, 0, '(');
          inherits = true;
        }
        if (!goes) shut();
        const not = (goes && last.op === '!=') || open?.not;
        parts.push(x.toLowerCase() === 'and' || not ? '&&' : '||');
      }
      continue;
    }
    if (!x) continue;
    const head = next === '(' && /^([A-Za-z_][\w.]*)\s+is(\s+not)?$/i.exec(x);
    if (/^not$/i.test(x) && next === '(') {
      negated.push(parts.length);
      continue;
    }
    if (head) {
      open = { lhs: head[1], not: !!head[2], deep: 0 };
      continue;
    }
    const c = open
      ? more(x) && compare(`${open.lhs} is ${open.not ? 'not ' : ''}${x}`)
      : inherits || (last && more(x) && i && /^(and|or)$/i.test(all[i - 1].trim()))
        ? compare(`${last.lhs} is ${last.op === '!=' ? 'not ' : ''}${x}`)
        : last && /^[<>]/.test(x)
          ? compare(`${last.lhs} ${x}`)
          : /^not\s+\S/i.test(x)
            ? turned(compare(x.slice(4)))
            : compare(x);
    if (!c) return null;
    if (!inherits) from = parts.length;
    parts.push(c);
    last = c;
  }
  shut();
  for (const at of negated.reverse()) if (!turnAll(parts, at)) return null;
  let shape = parts.map((p) => (typeof p !== 'string' ? 'v' : /^[()]$/.test(p) ? p : 'o')).join('');
  for (let was; was !== shape;) {
    was = shape;
    shape = shape.replace(/\(v(ov)*\)/g, 'v');
  }
  return /^v(ov)*$/.test(shape) ? { parts, reads: [...reads], values } : null;
}

export const short = (s) => {
  const w = s.trim().split(/\s+/);
  return (w.length > 9 ? `${w.slice(0, 6).join(' ')} … ${w.slice(-3).join(' ')}` : s.trim()).replace(/^./, (c) =>
    c.toUpperCase(),
  );
};

// The element id a keyword stands for, so keyword lines and tagged lines reach the same element.
export const KEYWORD_ELEMENT = {
  waitTimer: 'bpmn:IntermediateCatchEvent|bpmn:TimerEventDefinition',
  waitMessage: 'bpmn:IntermediateCatchEvent|bpmn:MessageEventDefinition',
  end: 'bpmn:EndEvent',
  fail: 'bpmn:EndEvent|bpmn:ErrorEventDefinition',
  stop: 'bpmn:EndEvent|bpmn:TerminateEventDefinition',
};
const DEF = {
  error: 'bpmn:ErrorEventDefinition',
  timer: 'bpmn:TimerEventDefinition',
  message: 'bpmn:MessageEventDefinition',
};
// A keyword handler's element, once it is known whether it sits on a step (boundary) or covers a block (event sub-process).
const handlerElement = (h) =>
  `${h.at === 'eventStart' ? 'bpmn:StartEvent' : 'bpmn:BoundaryEvent'}|${DEF[h.kind]}${h.meanwhile ? '|nonInterrupting' : ''}`;

// The name a condition goes by: its words, without the `js:` part.
export const says = (text) => {
  const m = /^(?:(.+?),\s*)?js:\s*(.+)$/.exec(text);
  return m ? (m[1] ?? m[2]) : text;
};

// a resource's name or folder may hold a pair of brackets of its own: [… -> Triage (Shared/[Fusion] Claims)]
const TAG = /^(.*?\S)\s*\[((?:[^[\]]|\[[^[\]]*\])+)\]$/;
// what an app reports; and the company's own website, shop or portal, which no connector does: that starts the process itself
export const APP =
  /\p{Lu}|\b(e-?mails?|mails?|correo|courriel|inbox|mailbox|buzón|bo[iî]te|caixa de (?:entrada|correio)|casella|postfach|posteingang|postvak|skrzynk\p{L}*|messages?|chat|channel|sms|files?|folder|drive|documents?|upload\w*|tickets?|issues?|cases?|records?|rows?|sheet|spreadsheet|calendar|events?|opportunity|leads?|contacts?|pull request|commit|app|crm|erp)\b/u;
export const OWN =
  /\b(?:(?:from|in|on|through|via) (?:the|our|a) (?:[\p{Ll}-]+ )?(?:app|site|page|shop)|(?:contact|web|online|website) form|web ?site|web ?shop|portal)\b/u;
const EACH =
  /^for each\s+([A-Za-z_]\w*(?: \w+){0,3}?)\s+in\s+(.+?)(?:,?\s*(?:(one at a time|one by one|one after (?:the other|another)|in (?:order|sequence)|sequentially)|(?:all )?(at the same time|at once|together|side by side|in parallel)))?$/i;
const TYPES = {
  text: 'string',
  number: 'number',
  integer: 'integer',
  'whole number': 'integer',
  'true or false': 'boolean',
  list: 'array',
  object: 'object',
  string: 'string',
  boolean: 'boolean',
  array: 'array',
  date: 'string',
  file: 'file',
  document: 'file',
  files: 'array',
  json: 'object',
  record: 'object',
  whole: 'integer',
  int: 'integer',
  decimal: 'number',
  amount: 'number',
  money: 'number',
  currency: 'number',
  'true/false': 'boolean',
  'yes or no': 'boolean',
  'yes/no': 'boolean',
  bool: 'boolean',
  checkbox: 'boolean',
};
// The type a note in brackets says, or undefined for one that says something else, such as "(optional)".
const typeOnly = (note) =>
  TYPES[note.trim().toLowerCase()] ??
  (/^(list|array) of\b/i.test(note.trim())
    ? 'array'
    : /^(?:(?:one of|from|between)\s+)?\d+(?:\s*(?:,|to|and|or|-|–|\/|…|\.{2,3})\s*(?:(?:or|and|…|\.{3})\s*,?\s*)?\d*)*\d$/i.test(
          note.trim(),
        ) && /\D\d/.test(note.trim())
      ? 'number'
      : undefined);
// "integer, 1 to 10" and "number, in euros" are a type and what else is said of it; "text, file" are two things to pick from
const typeIn = (note) => {
  const own = typeOnly(note),
    [first, ...rest] = note.split(/\s*[,;:]\s*|\s+(?=(?:from|between|in|up to)\s)/);
  return (
    own ??
    (rest.length && !rest.every((x) => TYPES[x.trim().toLowerCase()]) ? TYPES[first.trim().toLowerCase()] : undefined)
  );
};
// "amount (number), choice (yes, no)" -> its parts: a comma in brackets or quotes splits nothing.
const parts = (s) =>
  s
    .match(/(?:"(?:[^"\\]|\\.)*"|\([^()]*\)|[^,])+/g)
    ?.map((x) => x.trim())
    .filter(Boolean) ?? [];
const NOTED = /^(.+?)\s*\(([^()]*)\)$/;
// A message goes by its own name when the line gives one in quotes, else by the line's words.
const messageIn = (s) => /"([^"]+)"/.exec(s)?.[1] ?? s;
const PHRASE = /^[\p{L}][\p{L}\p{N}_'-]*(?: [\p{L}\p{N}_'-]+){1,13}$/u;
const PICK = /^ask\s+([A-Za-z_]\w*(?: \w+){0,3})\s*:\s*([^:]*(?:,|\bor\b)[^:]*)$/i;
const NO_TIME =
  'this time cannot be read. Write a duration such as "3 days", a date as YYYY-MM-DD, or the name of a date the process holds; when the request gives no time, leave the number out, as "reply deadline", and the user is asked';
const EVENTS =
  'say which event: "on error", "on timeout <duration>", "after <duration>, meanwhile", "every <duration>, meanwhile", "on message <name>", or "on <event> [element id]"';

// A block line as the language has it: its colon, no tag of its own but on a "when" or an "on", and its steps on lines of their own.
const BLOCK =
  /^(?!\w+\s*=(?!=))(?:if\s.+|else(?:\s+if\s.+)?|for each\s.+|in parallel|any of|repeat|group\s.+|branch(?:\s.*)?|wait for first of|on\s.+|after\s.+|every\s.+|when\s.+)$/i;
function blocks(lines, k) {
  const l = lines[k],
    kid = lines[k + 1]?.ind > l.ind ? lines[k + 1] : null;
  let m;
  if (/^on (any |an )?(failure|fail|failed|errors|exception)\s*(?=[:,]|$)/i.test(l.s))
    l.s = l.s.replace(/^on (any |an )?\w+/i, 'on error');
  if (/^(otherwise|elif|else ?if)\b/i.test(l.s))
    l.s = l.s.replace(/^otherwise\b/i, 'else').replace(/^(elif|else ?if)\b/i, 'else if');
  // "or x is 4:" after an "if" is its next way, and right under one that holds nothing it is more of the same condition
  if (/^or\s+\S/i.test(l.s) && (kid || l.s.endsWith(':')) && !TAG.test(l.s)) {
    let at = k - 1;
    while (at >= 0 && lines[at].ind > l.ind) at--;
    let over = at;
    while (over >= 0 && lines[over].ind >= l.ind) over--;
    if (lines[at]?.ind === l.ind && /^(else\s+)?if\s/i.test(lines[at].s)) {
      const rest = l.s.replace(/^or\s+(if\s+)?/i, '');
      if (at === k - 1) {
        lines.splice(k, 1);
        lines[at].s = `${lines[at].s.replace(/:$/, '')} or ${rest.replace(/:?$/, ':')}`;
        if (lines[at].said) lines[at].said += ` or ${(l.said ?? rest).replace(/^or\s+(if\s+)?|:$/gi, '')}`;
        return;
      }
      l.s = `${/^any of\b/i.test(lines[over]?.s ?? '') ? 'if' : 'else if'} ${rest}`;
    }
  }
  // "if x > 3: step [...]" on one line
  if (
    !kid &&
    (m = /^((?:else\s+)?if\s[^:"]+|else|branch|(?:on|after|every)\s[^:"[]+):\s+(\S.*)$/i.exec(l.s)) &&
    !/\bjs$/i.test(m[1])
  ) {
    lines.splice(k, 1, { ...l, s: `${m[1]}:` }, { ...l, s: m[2], ind: l.ind + 1 });
    return;
  }
  if (/^until\s.*:$/i.test(l.s)) l.s = l.s.slice(0, -1);
  if (/^repeat until\s/i.test(l.s) && kid) {
    let to = k + 1;
    while (lines[to]?.ind > l.ind) to++;
    lines.splice(to, 0, { ...l, s: l.s.replace(/^repeat\s+/i, '').replace(/:$/, '') });
    l.s = 'repeat:';
    return;
  }
  if (
    kid &&
    !l.s.endsWith(':') &&
    BLOCK.test(TAG.exec(l.s)?.[1] ?? l.s) &&
    (!TAG.test(l.s) || /^(when|on|if|else|for each|in parallel|any of|repeat|group|branch)\b(?!\s*=)/i.test(l.s))
  )
    l.s += ':';
  const own = l.s.endsWith(':') && TAG.exec(l.s.slice(0, -1).trim());
  if (own && !/^(when|on)\s/i.test(own[1])) l.s = BLOCK.test(own[1]) ? `${own[1]}:` : l.s.slice(0, -1).trim();
  if (/^on error\b.*,\s*meanwhile/i.test(l.s)) l.s = l.s.replace(/,\s*meanwhile/i, '');
  if ((m = /^on timeout\s+(.+?),\s*meanwhile(.*)$/i.exec(l.s))) l.s = `after ${m[1]}, meanwhile${m[2]}`;
  // "after 3 days:" lets the step go on, unless what it leads to ends there
  if (kid && (m = /^after\s+(.+?)(\s+anywhere)?:$/i.exec(l.s)) && !/\bmeanwhile\b/i.test(l.s)) {
    let to = k + 1;
    while (lines[to + 1]?.ind > l.ind) to++;
    l.s =
      /^(end|fail|stop)\b/i.test(lines[to].s) && !TAG.test(lines[to].s)
        ? `on timeout ${m[1]}${m[2] ?? ''}:`
        : `after ${m[1]}, meanwhile${m[2] ?? ''}:`;
  }
  if (/^retry\b.*:$/i.test(l.s)) l.s = l.s.slice(0, -1);
  if (/^retry\b/i.test(l.s) && !TAG.test(l.s) && k && lines[k - 1].ind === l.ind && TAG.test(lines[k - 1].s)) l.ind++;
  // 'single quotes' around a text
  if ((m = /^([^"'=]+=\s*)'([^'"]*)'$/.exec(l.s))) l.s = `${m[1]}"${m[2]}"`;
}

// Other ways of writing what the language already says, put into its own words before anything is read. `typed` gets the types noted.
function tidy(lines, typed, bad) {
  // whether a line sets this name, or takes or asks for it: "end: return goods" may only be the name of an end
  const holds = (x, upTo = lines.length) => {
    const n = x
      .replace(NOTED, '$1')
      .split('.')[0]
      .trim()
      .replace(/[^\p{L}\p{N}_ ]/gu, '');
    const code = new RegExp(`\\breturn\\b.*\\b${n}\\b|^${n}\\s*[:,]`);
    return lines
      .slice(0, upTo)
      .some(
        (l) =>
          ((l.code || /^js:/.test(l.s)) && code.test(l.s)) ||
          new RegExp(`^${n}\\s*(\\([^()]*\\)\\s*)?(=|<-)|^(take|ask)\\s(.*[\\s,])?${n}\\s*(,|\\(|:|$)`, 'iu').test(l.s),
      );
  };
  const note = (name, type) => type && typed.push([name.trim(), type]),
    put = (k, ...now) => lines.splice(k, 1, ...now.map((x) => ({ ...lines[k], ...x })));
  // steps written at the left margin under a "when" belong to it
  // also when only its "take" lines are indented, and then the steps go as deep as those
  for (let k = 0, by = 0; k < lines.length; k++) {
    const l = lines[k];
    if (/^when\b/i.test(l.s)) {
      let to = k + 1;
      while (lines[to]?.ind > 0 && /^take\s/i.test(lines[to].s) && !TAG.test(lines[to].s)) to++;
      by =
        l.ind === 0 && lines[to]?.ind === 0 && !/^(when|on|after|every)\b/i.test(lines[to].s)
          ? to > k + 1
            ? lines[k + 1].ind
            : 2
          : 0;
      if (by) k = to - 1;
      continue;
    }
    if (by) Object.assign(l, { ind: l.ind + by, raw: `${' '.repeat(by)}${l.raw}` });
  }
  // "take" among the steps of a "when" goes to the top, where what the start is given stands
  for (let k = 0, w = -1; k < lines.length; k++) {
    if (/^when\b/i.test(lines[k].s)) {
      w = k;
      continue;
    }
    if (w < 0 || !/^take\s/i.test(lines[k].s) || TAG.test(lines[k].s) || lines[k].ind !== lines[w + 1].ind) continue;
    let to = w + 1;
    while (/^take\s/i.test(lines[to].s) && to < k) to++;
    if (to < k) lines.splice(to, 0, ...lines.splice(k, 1));
  }
  // "on reject:" under a person's step is the button they press: the ways out of the answer, after the step
  const bare = (s) => s.toLowerCase().replace(/"/g, '').trim(),
    near = (x, y) => x.length > 4 && y.length > 4 && x.slice(0, 5) === y.slice(0, 5);
  // the button itself, else the ones that begin like it: "on rejection" is "reject"
  const meant = (names, word) => {
    const same = names.filter((n) => bare(n) === bare(word));
    return same.length ? same.slice(0, 1) : names.filter((n) => near(bare(n), bare(word)));
  };
  for (let k = lines.length - 1; k >= 0; k--) {
    const l = lines[k];
    if (l.code || !/\[Actions\.HITL[^\]]*\]:?$/i.test(l.s)) continue;
    let to = k + 1;
    while (lines[to]?.ind > l.ind) to++;
    const kids = lines.slice(k + 1, to),
      ons = kids.filter(
        (x) => x.ind === kids[0].ind && !x.code && !/# @/.test(x.raw) && /^on\s+("[^"]+"|[\p{L} ]+):$/iu.test(x.s),
      ),
      said = (x) => x.s.slice(3, -1).trim();
    const listed = kids
        .map((x) => /^(?:(?:buttons?|options|choices|outcomes):?|ask\s+([A-Za-z_]\w*)\s*[:(])\s*(.+?)\)?$/i.exec(x.s))
        .find((x) => x && /,|\bor\b/.test(x[2])),
      plain = ons.filter((x) => /^"?(approv|reject|accept|declin)\p{L}*"?$/iu.test(said(x)));
    const names = listed
      ? listed[2].split(/\s*(?:,|\bor\b)\s*/).filter(Boolean)
      : plain.length > 1
        ? plain.map((x) => said(x).replace(/"/g, ''))
        : plain.length && /^"?(approv|reject)/i.test(said(plain[0]))
          ? ['approve', 'reject']
          : [];
    const found = ons.map((x) => [x, meant(names, said(x))]).filter(([, n]) => n.length),
      ways = found.map(([x, n]) => [x, n[0]]);
    if (!ways.length) continue;
    const unsure = found.filter(([, n], i) => n.length > 1 || ways.findIndex(([, w]) => w === n[0]) !== i);
    if (unsure.length) {
      for (const [x] of unsure)
        bad(x, `which button this is for is not certain. Name one of ${names.join(', ')}, each once`);
      continue;
    }
    let name = /^([A-Za-z_]\w*)\s*=(?!=)/.exec(l.s)?.[1] ?? listed?.[1];
    if (!name) {
      let n = 2;
      name = 'decision';
      while (lines.some((x) => new RegExp(`\\b${name}\\b`).test(x.s))) name = `decision${n++}`;
      l.s = `${name} = ${l.s}`;
    }
    const out = [],
      gone = new Set();
    ways.forEach(([x, n], i) => {
      let j = lines.indexOf(x),
        by = x.ind - l.ind;
      gone.add(x);
      const last = i && i === names.length - 1;
      out.push({
        ...x,
        ind: l.ind,
        said: `${name} is ${n}`,
        s: last ? 'else:' : `${i ? 'else ' : ''}if ${name} is "${n.replace(/"/g, '')}":`,
      });
      while (lines[++j]?.ind > x.ind) {
        gone.add(lines[j]);
        out.push({ ...lines[j], ind: lines[j].ind - by, raw: lines[j].raw.replace(new RegExp(`^ {0,${by}}`), '') });
      }
    });
    lines.splice(
      k + 1,
      to - k - 1,
      ...(listed ? [] : [{ ...l, ind: kids[0].ind, s: `buttons: ${names.join(', ')}` }]),
      ...kids.filter((x) => !gone.has(x)),
      ...out,
    );
  }
  for (let k = 0; k < lines.length; k++) {
    const l = lines[k];
    let m;
    if (/^js:/.test(l.s) || l.code) continue;
    if (/^end:$/i.test(l.s)) l.s = 'end';
    if (/^(stop|(end|stop) (the )?(whole )?process)$/i.test(l.s)) l.s = 'stop everything';
    // "go on" ends the lines of a deadline that is meant to lead to what comes after the wait
    if (/^(then\s+)?go on$/i.test(l.s)) {
      const over = (at) => {
          let j = at;
          while (j >= 0 && lines[j].ind >= lines[at].ind) j--;
          return j;
        },
        on = over(k);
      if (/^on\s/i.test(lines[on]?.s ?? '')) {
        lines[on].goesOn = true;
        lines.splice(k--, 1);
        continue;
      }
    }
    blocks(lines, k);
    const tag = TAG.exec(l.s),
      kid = lines[k + 1]?.ind > l.ind ? lines[k + 1] : null;
    // "offers = offers + [offer]", or the same as code, adds one to a list, and names no element
    if (
      (m =
        /^([A-Za-z_]\w*)\s*=\s*(?:\1\s*\+\s*\[\s*([a-z_][\w.]*)\s*\]|\1\.concat\(\[\s*([a-z_][\w.]*)\s*\]\)|\[\s*\.\.\.\1\s*,\s*([a-z_][\w.]*)\s*\])$/.exec(
          l.s,
        ))
    ) {
      l.s = `${m[1]} = ${m[1]} + ${m[2] ?? m[3] ?? m[4]}`;
      note(m[1], 'array');
      continue;
    }
    // "startRow, endRow = work out rows [...]" keeps several results
    if (tag && (m = /^([A-Za-z_]\w*(?:\s*,\s*[A-Za-z_]\w*)+)\s*=(?!=)\s*(.+)$/.exec(tag[1]))) {
      l.s = `${m[2]} [${tag[2]}]`;
      lines.splice(
        k + 1,
        0,
        ...m[1].split(',').map((x) => ({ ...l, ind: kid?.ind ?? l.ind + 2, s: `${x.trim()} <- ${x.trim()}` })),
      );
      continue;
    }
    // an end that posts or emails is that step, which can be connected and given values, and then a plain end
    if (tag && /^Intsvc\.ActivityExecution\b/.test(tag[2]) && (m = /^end:\s*(.+)$/i.exec(tag[1]))) {
      let to = k + 1;
      while (lines[to]?.ind > l.ind) to++;
      const under = lines.slice(k + 1, to),
        back = under.filter((x) => x.ind === under[0].ind && !x.code && /^return\s/i.test(x.s));
      l.s = `${m[1]} [${tag[2]}]`;
      lines.splice(
        k + 1,
        under.length,
        ...under.filter((x) => !back.includes(x)),
        { ...l, s: `end: ${m[1]}` },
        ...back,
      );
      k--;
      continue;
    }
    // "quote = 5 + (2 * weight) [...]" is all there is to work out: a value the process sets, or a script's code
    if (
      tag &&
      !kid &&
      /^(bpmn:(Service|Script)?Task|BPMN\.ScriptTask)$/i.test(tag[2]) &&
      (m = /^([A-Za-z_]\w*)\s*=(?!=)\s*(.+)$/.exec(tag[1])) &&
      valueOf(m[2])?.type
    ) {
      if (/Script/i.test(tag[2]) && !jsReads(valueOf(m[2]).js).includes(m[1]))
        put(k, { s: `${m[1]} = set ${m[1]} [${tag[2]}]` }, { s: `js: return ${valueOf(m[2]).js}`, ind: l.ind + 2 });
      else l.s = tag[1];
      continue;
    }
    const parent = lines
        .slice(0, k)
        .reverse()
        .find((x) => x.ind < l.ind),
      under = parent && TAG.test(parent.s),
      ends = parent && /^end\b/i.test(parent.s);
    // "end: return risk", and "return risk" with no "end:" above it
    if (
      (m = /^end:?\s*return\s+(.+)$/i.exec(l.s)) &&
      parts(m[1]).every((x) => /^[\p{L}_][\p{L}\p{N}_.]*( [\p{L}\p{N}_]+){0,3}(\s*(\(|=).*)?$/u.test(x)) &&
      parts(m[1]).some((x) => x.includes('=') || holds(x))
    ) {
      put(k, { s: 'end' }, { s: `return ${m[1]}`, ind: l.ind + 2 });
      k--;
      continue;
    }
    // "end: done, return lines"
    if (
      (m = /^end:\s*(.+?)(?:\s*[,;]|\s+and)\s+returns?\s+(.+)$/i.exec(l.s)) &&
      !TAG.test(l.s) &&
      parts(m[2]).every((x) => /^[\p{L}_][\p{L}\p{N}_.]*( [\p{L}\p{N}_]+){0,3}(\s*(\(|=).*)?$/u.test(x)) &&
      parts(m[2]).some((x) => x.includes('=') || holds(x))
    ) {
      put(k, { s: `end: ${m[1]}` }, { s: `return ${m[2]}`, ind: l.ind + 2 });
      k--;
      continue;
    }
    // a fixed value under a step, 'season <- "Spring"', is what the process holds after it, and no result of the step's
    if (tag && kid) {
      const plain = /^(set|update|mark)\s+(?!=)(\S.*)$/i.exec(tag[1])?.[2],
        own = /^bpmn:(Service|Manual)?Task$/i.test(tag[2]),
        FIXED = /^("(?:[^"\\]|\\.)*"|-?\d+(\.\d+)?|true|false)$/;
      let to = k + 1;
      while (lines[to]?.ind > l.ind) to++;
      const moved = lines.slice(k + 1, to).filter((x) => {
        const y = x.ind === kid.ind && !x.code && /^([\p{L}_][\p{L}\p{N}_ ]*?)\s*(<-|=(?!=))\s*(.+)$/u.exec(x.s);
        return (
          y &&
          ((y[2] === '<-' && FIXED.test(y[3])) ||
            (y[2] === '=' && own && plain && y[1].toLowerCase() === plain.toLowerCase()))
        );
      });
      if (moved.length) {
        lines.splice(
          k + 1,
          to - k - 1,
          ...lines.slice(k + 1, to).filter((x) => !moved.includes(x)),
          ...moved.map((x) => ({ ...x, s: x.s.replace(/\s*<-\s*/, ' = '), ind: l.ind })),
        );
        if (own && plain && moved.length === to - k - 1) lines.splice(k--, 1);
        continue;
      }
    }
    if ((m = /^return\s+(.+)$/i.exec(l.s)) && !ends && !under && !TAG.test(l.s) && parent) {
      put(k, { s: 'end' }, { s: l.s, ind: l.ind + 2 });
      k--;
      continue;
    }
    // "return result = "blocked"" sets it first
    if (m && ends && parts(m[1]).some((x) => /^[^"=]+=(?!=)/.test(x))) {
      const at = lines.indexOf(parent),
        sets = [],
        names = parts(m[1]).map((x) => {
          const p = /^([^"=]+?)\s*=\s*(.+)$/.exec(x);
          if (!p) return x;
          const name = p[1].replace(NOTED, '$1'),
            typed_ = NOTED.exec(p[2]),
            type = typed_ && TYPES[typed_[2].trim().toLowerCase()] && typed_[2],
            value = type ? typed_[1] : p[2];
          if (name !== value) sets.push({ ...l, s: `${name} = ${value}`, ind: parent.ind });
          return type ? `${name} (${type})` : p[1];
        });
      l.s = `return ${names.join(', ')}`;
      lines.splice(at, 0, ...sets);
      k += sets.length;
      continue;
    }
    if (
      under &&
      (m = /^(?:buttons?|options|choices|outcomes):?\s+(.+)$/i.exec(l.s)) &&
      !/[=]/.test(l.s) &&
      /,|\bor\b/.test(m[1])
    ) {
      l.s = `ask ${/^([A-Za-z_][\w ]*?)\s*=/.exec(parent.s)?.[1] ?? 'decision'}: ${m[1]}`;
      continue;
    }
    // what a person's step takes is what they fill in; any other step is given it
    if (under && (m = /^take\s+(.+)$/i.exec(l.s))) {
      if (/Actions\.HITL/i.test(parent.s)) l.s = `ask ${m[1]}`;
      else {
        put(k, ...parts(m[1]).map((x) => ({ s: `${x} = ${x.replace(NOTED, '$1')}` })));
        k--;
        continue;
      }
    }
    // "result (within policy or outside policy), reason" under a step names what it gives, or, when the process holds it, what it gets
    if (
      under &&
      !kid &&
      !/[:"=<>[\]]/.test(l.s) &&
      !/^(show|ask|retry|return|end|stop|fail|wait|take)\b/i.test(l.s) &&
      parts(l.s).every((x) => /^[\p{L}_][\p{L}\p{N}_]*( [\p{L}\p{N}_]+){0,2}(\s*\([^()]*\))?$/u.test(x)) &&
      (/[,(]/.test(l.s) || /^[\p{L}\p{N}_]+$/u.test(l.s))
    ) {
      const own = /^([A-Za-z_]\w*)\s*=/.exec(parent.s)?.[1],
        at = lines.indexOf(parent),
        camel = (x) =>
          x
            .split(' ')
            .map((w, j) => (j ? w.charAt(0).toUpperCase() + w.slice(1) : w))
            .join('');
      const rows = parts(l.s).flatMap((x) => {
        const p = NOTED.exec(x),
          name = camel(p ? p[1] : x),
          type = p && typeIn(p[2]);
        if (holds(p ? p[1] : x, at)) return [/Actions\.HITL/i.test(parent.s) ? `show ${name}` : `${name} = ${name}`];
        if (/Actions\.HITL/i.test(parent.s)) return [p ? `ask ${name} (${p[2]})` : `ask ${name}`];
        if (type) typed.push([own ? `${own}.${name}` : name, type]);
        // read as a field of the whole result, it needs no line
        return own && (own === name || lines.some((y) => new RegExp(`\\b${own}\\.${name}\\b`).test(y.s)))
          ? []
          : [`${name} <- ${name}`];
      });
      put(k, ...rows.map((s) => ({ s })));
      k -= rows.length && /Actions\.HITL/i.test(parent.s) ? 1 : 1 - rows.length;
      continue;
    }
    // "ask score from 1 to 10" asks for a number called score
    if (/^ask\s+[^:]+$/i.test(l.s))
      l.s = `ask ${parts(l.s.slice(4))
        .map((x) => {
          const p = /^([^()"]+?)\s+((?:from|between|of)?\s*\d.*)$/i.exec(x);
          return p && typeOnly(p[2]) ? `${p[1]} (${p[2].trim()})` : x;
        })
        .join(', ')}`;
    // the type of a value, where the line names it
    if ((m = /^(show|ask)\s+([^:]+)$/i.exec(l.s)) && m[2].includes('(')) {
      const picks = [],
        names = parts(m[2])
          .map((x) => {
            const p = NOTED.exec(x);
            if (!p) return x;
            const type = typeIn(p[2]);
            note(p[1], type);
            if (!type && m[1] === 'ask' && /,|\/|\bor\b/.test(p[2])) {
              picks.push({
                s: `ask ${p[1]}: ${p[2].replace(/^\s*(?:one of|either)\s+/i, '').replace(/\s*\/\s*/g, ', ')}`,
              });
              return null;
            }
            return p[1];
          })
          .filter(Boolean);
      put(k, ...(names.length ? [{ s: `${m[1]} ${names.join(', ')}` }] : []), ...picks);
      k += (names.length ? 1 : 0) + picks.length - 1;
      continue;
    }
    if ((m = /^([\p{L}_][\p{L}\p{N}_ ]*?)\s*\(([^()]*)\)\s*(=(?!=)|<-)\s*(.*)$/u.exec(l.s))) {
      note(m[1], typeIn(m[2]));
      l.s = `${m[1]} ${m[3]} ${m[4]}`;
    }
    if (/^for each\s/i.test(l.s)) l.s = l.s.replace(/\s*\([^()]*\)(?=\s+in\s|\s*,|\s*:$)/gi, '');
  }
  // "permit = work permit added" right under that "when", or its "on": what comes with the event
  lines.forEach((l, k) => {
    const m = k && /^([A-Za-z_]\w*)\s*=\s*([^"=[\]]+)$/.exec(l.s),
      of = m && /^when\s+(.+?)\s*\[[^\]]*\]:$/i.exec(lines[k - 1].s)?.[1];
    if (of && of.toLowerCase() === m[2].trim().toLowerCase())
      l.s = `take ${m[1]}${lines.some((x) => new RegExp(`\\b${m[1]}\\.\\w`).test(x.s)) ? ' (object)' : ''}`;
  });
}

// Each node carries `n` (its line, counting the "when" line as line 1) and `src` (the line as written), and `pin` with
// `at` when it names an element: `at` is where the element stands (start, step, end, boundary, eventStart, raceArm).
export function parse(text) {
  const errors = [];
  const rows = text.replace(/\t/g, '  ').split('\n');
  // lines of code under "js:" are kept as they are, a "#" and all
  let code = -1;
  const lines = rows
    .map((raw, k) => {
      const ind = raw.search(/\S/),
        inCode = code >= 0 && (ind < 0 || ind > code);
      if (!inCode) code = /^\s*js:\s*(#\s.*)?$/.test(raw) ? ind : -1;
      return {
        n: k + 1,
        ind,
        raw,
        ...(inCode ? { code: true } : {}),
        s: (inCode || /^\s*js:/.test(raw) ? raw : uncomment(raw)).trim(),
      };
    })
    .filter((l) => l.s);
  const bad = (l, why) => errors.push(`line ${l.n} "${l.s ?? l.src}": ${why}`); // a raw line, or a node
  const doubtful = []; // names read out of a condition that may hold a word too many
  const untyped = []; // a type noted that is none
  const typed = []; // [name, type] of the values whose line says what they are
  for (const l of lines) {
    const m = !l.code && /^((?:else ?|el)?if|(?:repeat )?until)\s+((?:"(?:[^"\\]|\\.)*"|[^":])+)/i.exec(l.s);
    if (!m || /\bjs$/i.test(m[2])) continue;
    l.said = m[2].replace(TAG, '$1').trim();
    const reads = joint(m[2]);
    if (reads === null)
      bad(
        l,
        'which parts belong together is not certain. Put brackets around them, as "(a > 1 and b is x) or c is y", without "both", "either" or "neither"',
      );
    else l.s = m[1] + ' ' + reads + l.s.slice(m[0].length);
  }
  for (const l of lines)
    if (!l.code && /\[(?:bpmn:\w+|[A-Z]\w+\.\w+)[^\]]*\]\s*\[/.test(l.s))
      bad(l, 'a line names one element. Keep the one that does this step, or write two steps');
  tidy(lines, typed, bad);
  // a name may be written in words: "review limit = 1000" is read as reviewLimit wherever a line reads a value
  const inWords = (s) =>
      /^([A-Za-z_]\w*(?: \w+){0,3})\s*=(?!=)\s*(.+)$/.exec(s.replace(/^(?:set|let)\s+(?=\S+(?: \S+)*\s*=)/i, '')),
    join = (s) =>
      s
        .split(' ')
        .map((w, k) => (k ? w.charAt(0).toUpperCase() + w.slice(1) : w))
        .join('');
  const phrases = new Map(),
    above = [];
  // names written in letters an id cannot hold get ones it can, wherever a line reads or sets them; `spelled` keeps how they were
  const spelled = new Map();
  if (/[^\x00-\x7f]|\p{L}-\p{L}/u.test(text)) {
    const plainly = (s) =>
        s.replace(FOREIGN, (w) => {
          const x = latin(w).replace(/-+(\w)/g, (_, c) => c.toUpperCase());
          if (x !== w) spelled.set(x, w);
          return x;
        }),
      up = [];
    const upTo = (s, re) => {
      const m = re.exec(s);
      return m ? plainly(m[0]) + s.slice(m[0].length) : s;
    };
    for (const l of lines) {
      while (up.length && up[up.length - 1].ind >= l.ind) up.pop();
      const holder = up[up.length - 1];
      up.push(l);
      if (TAG.test(l.s.replace(/:$/, ''))) {
        l.s = upTo(l.s, /^[^="[]+=(?!=)/);
        continue;
      }
      if (/^(show|ask|take|return|receives?|takes)\s/i.test(l.s)) l.s = upTo(l.s, /^[^:]*/);
      else if (/^for each\s/i.test(l.s)) l.s = plainly(l.s);
      else if (/^((else\s+)?if|until)\s/i.test(l.s))
        l.s = l.s
          .split(/(\s+(?:and|or)\s+)/i)
          .map((b) => (/\bjs:/.test(b) ? b : upTo(b, /^.*?(?=\s+is\b|\s*[=!<>]=?)/)))
          .join('');
      else if (!holder || holder.s.endsWith(':') || /<-/.test(l.s)) l.s = upTo(l.s, /^[^="[<]+(?:=(?!=)|<-)/);
    }
    const known = [...spelled].map(([x, w]) => [w, x]).sort((a, b) => b[0].length - a[0].length),
      swap = (s) =>
        known.reduce((t, [w, x]) => t.replace(new RegExp(`(?<![\\p{L}\\p{N}_.])${w}(?![\\p{L}\\p{N}_])`, 'gu'), x), s);
    // elsewhere a known name is one in code, in a value and in the braces of a text, and nowhere else
    for (const l of lines) {
      l.raw = l.raw.replace(/\bvars\.[\p{L}\p{N}_]+/gu, (x) => `vars.${swap(x.slice(5))}`);
      l.s = l.s
        .replace(/\bvars\.[\p{L}\p{N}_]+/gu, (x) => `vars.${swap(x.slice(5))}`)
        .replace(/\{[^{}"]+\}/g, (x) => (/^\{[^{}:]*\}$/.test(x) ? swap(x) : x));
      const value =
        !TAG.test(l.s) && /^((?:(?:else\s+)?if|until)\s|[^="]+=(?!=)|wait until\s|on\s|after\s)(.*)$/is.exec(l.s);
      if (value && !/^js:/.test(value[2]))
        l.s =
          value[1] +
          value[2]
            .split(/("(?:[^"\\]|\\.)*")/)
            .map((x, k) => (k % 2 ? x : swap(x)))
            .join('');
    }
  }
  // "request = refund request with order number, amount" and "receives order number, amount" right under a "when" say what it takes
  lines.forEach((l, k) => {
    if (!k || !/^when\b.*:$/i.test(lines[k - 1].s) || TAG.test(l.s) || l.s.endsWith(':')) return;
    const m =
        /^(?:takes|receives?|gets|inputs?:?)\s+(.+)$/i.exec(l.s) ??
        /^(?!js\b)[A-Za-z_]\w*\s*=\s*[^",=]+?\s+(?:with|containing|including|holding)\s+([^"]+,[^"]+)$/i.exec(l.s),
      whole = /^([A-Za-z_]\w*)\s*=/.exec(l.s)?.[1];
    if (m)
      l.s =
        whole && new RegExp(`\\b${whole}\\.\\w`).test(text)
          ? `take ${whole} (object)`
          : `take ${m[1].replace(/,?\s+and\s+/g, ', ')}`;
  });
  // "guests = guest number changed.guests": a value that comes with an event the outline waits for, by the event's own words
  const events = new Map(),
    arrive = [];
  for (const l of lines) {
    const w = /^(?:on(?: message)?|wait for)\s+([A-Za-z_][\w ]*?)(?:,\s*meanwhile)?\s*(?:\[[^\]]*\])?:?$/i.exec(
      l.s,
    )?.[1];
    if (
      w &&
      !/^(error|timeout|first of)\b/i.test(w) &&
      !duration(w) &&
      new RegExp(`(?:=|\\{|\\bif|\\band|\\bor|\\bshow|,)\\s*(?:the )?${w}\\.\\w`, 'i').test(text)
    ) {
      events.set(join(w), w);
      if (w.includes(' ')) phrases.set(w, join(w));
    }
  }
  const spaced = (text) =>
      text
        .split(',')
        .map((x) => x.trim())
        .filter((x) => /^[A-Za-z_]\w*(?: \w+){1,5}$/.test(x)),
    flags = new Set();
  for (const l of lines) {
    while (above.length && above[above.length - 1].ind >= l.ind) above.pop();
    const m = above[above.length - 1]?.s.endsWith(':') && inWords(l.s);
    if (m && m[1].includes(' ')) phrases.set(m[1], join(m[1]));
    const each = EACH.exec(l.s.replace(/:$/, ''));
    if (each?.[1].includes(' ')) phrases.set(each[1], join(each[1]));
    if (m && !TAG.test(l.s) && (/^(true|false)$/.test(m[2]) || condition(m[2]))) flags.add(join(m[1]));
    // a field a person sees or fills in may be named in words too
    for (const p of /^(show|ask|take) /.test(l.s) && !l.s.includes('=') && !TAG.test(l.s)
      ? spaced(l.s.replace(/^\w+ /, '').replace(/\([^)]*\)|:.*/g, ''))
      : [])
      phrases.set(p, join(p));
    above.push(l);
  }
  // "if years with us >= 3" reads a name in words too, unless it starts with something the process holds: "invoice total > 5"
  const whole = lines.map((l) => l.s).join('\n');
  for (const l of lines)
    for (const p of (/^(?:(?:else\s+)?if|until)\s+(.+?):?$/i.exec(l.s)?.[1] ?? '').split(/\s+(?:and|or)\s+/i)) {
      const name = /^([A-Za-z_]\w*(?: \w+){1,3})\s*(?:[<>]=?|[=!]=)/.exec(p)?.[1],
        first = name?.split(' ')[0];
      if (
        name &&
        !/\b(is|are|has|have|not|than|the|a|an|any|all|no|every)\b/i.test(name) &&
        !new RegExp(`(^|\\n)${first}\\s*=|\\b${first}\\.\\w|for each ${first}\\b`).test(whole)
      ) {
        phrases.set(name, join(name));
        // "also days", where the process holds "days": the first word may be no part of the name
        const less = name.slice(first.length + 1);
        if (
          new RegExp(
            `(^|\\n)${less}\\s*(\\([^()]*\\)\\s*)?(=|<-)|\\.${join(less)}\\b|(^|\\n)take\\s(.*[\\s,])?${less}\\s*(,|\\(|\\n|$)`,
          ).test(whole)
        )
          doubtful.push(join(name));
      }
    }
  // "tracking number <- trackingNumber", and "translation.translated text" of something the process holds
  for (const l of lines) {
    const kept = /^([A-Za-z_]\w*(?: \w+)+)\s*<-/.exec(l.s)?.[1],
      field = !TAG.test(l.s) && /^[^"=]+=\s*(([A-Za-z_]\w*)\.\w+(?: \w+)+)$/.exec(l.s);
    if (kept) phrases.set(kept, join(kept));
    if (field && new RegExp(`(^|\\n)(take\\s(.*[\\s,])?)?${field[2]}\\s*([=,(]|\\n|$)`).test(whole))
      phrases.set(field[1], join(field[1]));
  }
  const named = (text) =>
    phrases.size
      ? text
          .split(/("(?:[^"\\]|\\.)*")/)
          .map((x, k) =>
            k % 2
              ? x.replace(/\{([^{}]+)\}/g, (all, p) => (phrases.has(p.trim()) ? `{${phrases.get(p.trim())}}` : all))
              : [...phrases]
                  .sort((a, b) => b[0].length - a[0].length)
                  .reduce((t, [p, n]) => t.replace(new RegExp(`\\b${p}\\b`, 'g'), n), x),
          )
          .join('')
      : text;
  // "if all approved": a name that holds true or false says it all by itself. A person's answer is a button, which it is not.
  const pressed = new Set(
    lines
      .filter((l) => /\[Actions\.HITL/i.test(l.s))
      .map((l) => inWords(l.s)?.[1])
      .filter(Boolean)
      .map(join),
  );
  // asked for nothing but yes or no, that button is what "is true" means
  const yesNo = new Set(
    [...pressed].filter(
      (n) =>
        !new RegExp(`\\b${n}\\s+(?:is\\s+(?:not\\s+)?|[!=]=\\s*)(?!(?:not|true|false|yes|no)\\b)`, 'i').test(whole) &&
        !lines.some((l) => new RegExp(`^ask\\b.*\\b${n}\\s*(?:\\((?!\\s*(?:yes|true)\\b)|:)`, 'i').test(l.s)),
    ),
  );
  const answer = (b) => {
    const m = /^(\s*)(not\s+)?([A-Za-z_]\w*)(?:\s+is\s+(not\s+)?(true|false))?(\s*)$/i.exec(b);
    return m && yesNo.has(m[3])
      ? `${m[1]}${m[3]} is ${(!!m[2] !== !!m[4]) !== /false/i.test(m[5] ?? '') ? 'no' : 'yes'}${m[6]}`
      : b;
  };
  // "amount is over limit" compares sizes only when both are known to be numbers. "policy.result is within policy" is the
  // answer of the step that judged it, so it stays text. Anything else that could be either is asked about, never built as a guess.
  const judges = new Map(
    lines
      .filter((l) => /\[(Actions\.HITL|Orchestrator\.(BusinessRules|StartAgentJob))/i.test(l.s) && inWords(l.s))
      .map((l) => [join(inWords(l.s)[1]), inWords(l.s)[2]]),
  );
  const root = (n) => n.split('.')[0],
    fixed = new Set(
      lines
        .map((l) => /^([^="<>]+?)\s*=\s*-?\d+(?:\.\d+)?$/.exec(l.s)?.[1])
        .filter(Boolean)
        .map(join),
    ),
    isNumber = (n) => fixed.has(n) || typed.some((x) => join(x[0]) === n && x[1] === 'number');
  const against = (text) =>
    text.replace(
      /([A-Za-z_][\w.]*)\s+(is\s+(?:not\s+)?|(?:does\s+not\s+)?(?=exceed))(over|above|exceeds?|under|below|at least|at most|up to|within)\s+((?:the\s+)?([A-Za-z_][\w.]*)(?:\s+(?!and\b|or\b)[A-Za-z_]\w*)*)(?=\s+(?:and|or)\b|\s*[)]|\s*$)/gi,
      (all, lhs, is, w, said, n) => {
        const one = said.replace(/^the\s+/i, '') === n,
          own = one && [lhs, root(lhs)].includes(n),
          other = one && !own && holds.has(root(n)),
          verb = /^exceed/i.test(w),
          sure = other && isNumber(lhs) && isNumber(n);
        if (sure)
          return `${lhs} is ${/not/i.test(is) ? 'not ' : ''}${{ over: 'more than', above: 'more than', exceed: 'more than', exceeds: 'more than', under: 'less than', below: 'less than', 'at least': 'no less than' }[w.toLowerCase()] ?? 'no more than'} ${n}`;
        // the answer names what the step judged: "within policy" from "check claim against policy". Anything else a step's answer or a
        // known number is held against is a size, and so is "at least", or something with "the" before it.
        const words = said
            .replace(/^the\s+/i, '')
            .toLowerCase()
            .split(/\s+/),
          about = `${lhs} ${judges.get(root(lhs)) ?? ''}`
            .replace(/([a-z\d])([A-Z])/g, '$1 $2')
            .toLowerCase()
            .split(/[^\p{L}\p{N}]+/u);
        const size =
          verb ||
          /^at |^up/i.test(w) ||
          isNumber(lhs) ||
          typed.some((x) => x[1] === 'number' && lhs.endsWith(`.${join(x[0])}`));
        if (!size && (own || (judges.has(root(lhs)) && !other && words.some((x) => about.includes(x)))))
          return `${lhs} ${is.trim()} "${w} ${said}"`;
        return other || own || size || judges.has(root(lhs)) || /^the\s/i.test(said)
          ? `${lhs} is measured than ${n}`
          : all;
      },
    );
  const asked = (text) =>
    /^(?:.+?,\s*)?js:/.test(text)
      ? text
      : pieces(spans(against(named(spans(text)))))
          .map(answer)
          .map((b) => {
            const m = /^(not\s+)?([A-Za-z_]\w*(?:\.\w+)*)$/i.exec(b.trim()),
              name = m?.[2],
              type = name && typed.find((x) => join(x[0]) === name)?.[1];
            if (!m || !(flags.has(name) || holds.has(name.split('.')[0])) || pressed.has(name)) return b;
            return type && type !== 'boolean'
              ? `${name} is ${m[1] ? '' : 'not '}null`
              : `${name} is ${!m[1] ? 'true' : flags.has(name) ? 'false' : 'not true'}`;
          })
          .join('');
  // a date the process holds: "wait until dates.reminder", "on timeout loan date", "2 days before the event date"
  const holds = new Set([
    ...phrases.values(),
    ...lines.flatMap((l) => {
      const m = !/^(show|ask|take)\s/i.test(l.s) && inWords(l.s);
      return m
        ? [join(m[1])]
        : /^(show|ask|take)\s/i.test(l.s)
          ? spaced(`${l.s.replace(/^\w+ /, '')}`)
              .concat(
                l.s
                  .replace(/^\w+ /, '')
                  .replace(/\([^)]*\)/g, '')
                  .split(',')
                  .map((x) => x.trim()),
              )
              .map(join)
          : [EACH.exec(l.s.replace(/:$/, ''))?.[1]].filter(Boolean).map(join);
    }),
  ]);
  const held = (text, strict) => {
    const m = /^(?:(.+?)\s+(before|after)\s+)?(?:the\s+)?(.+)$/i.exec(text.trim()),
      away = m[1] && duration(m[1]),
      bare = m[1] && !away ? text.trim() : m[3],
      name = NAME.test(bare) ? bare : join(named(bare));
    if (
      !NAME.test(name) ||
      !(holds.has(name.split('.')[0]) || (/\.|[a-z][A-Z]/.test(name) && !/\s/.test(bare))) ||
      (strict && !/(date|day|deadline|due|until|time|when|datum|termin|frist|start|end)/i.test(name.split('.').pop()))
    )
      return null;
    const t = away && /^P(T?)(\d+)([SMHD])$/.exec(away);
    return {
      name,
      ...(t
        ? {
            away:
              (m[2].toLowerCase() === 'before' ? -1 : 1) * Number(t[2]) * { S: 1e3, M: 6e4, H: 36e5, D: 864e5 }[t[3]],
          }
        : {}),
    };
  };
  // "2 days before the event" counts from the one date the process holds for it, "eventDate"; without one, "before" can't be told
  const DATE = /(date|day|deadline|due|until|time|when|datum|termin|frist|start|end)$/i,
    partsIn = (n) =>
      n
        .replace(/([a-z\d])([A-Z])/g, '$1 $2')
        .toLowerCase()
        .split(/[\s_.]+/);
  // "courseDate minus 3 days" and "course starts + 1 day" say it the other way round
  const turned = (text) => {
    const m = /^(.+?)\s+(minus|plus|less|-|\+)\s+(.+)$/i.exec(String(text).trim());
    return m && duration(m[3]) ? `${m[3]} ${/^(minus|less|-)$/i.test(m[2]) ? 'before' : 'after'} ${m[1]}` : text;
  };
  const nearest = (text) => {
    const m = /^(.+?)\s+(before|after)\s+(?:the\s+|an?\s+)?(.+)$/i.exec(text.trim());
    if (!m || !duration(m[1]) || moment(m[3])) return undefined;
    const said = partsIn(m[3]),
      about = said.filter((w) => !/^(starts?|begins?|date|day|is|takes|place)$/.test(w)),
      dates = [...holds].filter((n) => DATE.test(n)),
      of = (words) => (words.length ? dates.filter((n) => words.every((w) => partsIn(n).includes(w))) : []);
    const whole = of(said),
      fits = whole.length ? whole : of(about).filter((n) => !/(end|due|deadline|until)$/i.test(n));
    return fits.length === 1 ? held(`${m[1]} ${m[2]} ${fits[0]}`) : /^before$/i.test(m[2]) ? null : undefined;
  };
  const due = (given, strict) => {
    if (!given) return null;
    const text = turned(given),
      near = /\b(before|after)\b/i.test(text) ? (held(text, strict) ?? nearest(text)) : undefined,
      at = near === undefined && text !== given ? null : near;
    return at !== undefined ? at : (clock(text) ?? held(text, strict));
  };
  const NO_DATE =
    'this counts from a date, and the process holds none by that name. Write the name of the date it holds, as "2 days before eventDate", and have the start or an earlier step give it';
  const undated = (text, timer) => {
    const said = text.replace(/^(on timeout|on|after)\s+/i, ''),
      t = turned(said);
    return !timer && (t !== said ? !nearest(t) : /\bbefore\b/i.test(t) && nearest(t) === null);
  };
  // "until" waits for a moment, so a length after it says how far from what: "wait until a week after the visit"
  const PASSED =
    /^(?:an?other\s+)?\S+\s+\S+?(?:\s+(?:(?:have|has|had)\s+)?(?:passed|elapsed|later|gone by|went by|from now|are over|is over))?$/i;
  const FROM_WHAT =
    'this says "until" and gives only a length, which would count from the moment the process gets here. When it counts from a date, write the name of the date the process holds, as "wait until 3 days before eventDate", and have the start or an earlier step give it; when it does count from here, write "wait 3 days"';
  // a timer the request gives no time for: it waits a day for now, and the user is asked
  const soon = (timer, text, sure) =>
    timer || saysTime(text) || !(sure || passes(text)) ? { timer } : { timer: 'P1D', soon: true };
  let i = 0;
  const block = (ind, inRace) => {
    const out = [];
    while (i < lines.length && lines[i].ind > ind) {
      const k = node(inRace);
      if (k) out.push(...(k.t === 'fork' && k.branches.length === 1 ? k.branches[0] : [k]));
    }
    return out;
  }; // one branch alone is no split
  const isHandler = (k) => k.t === 'handler';

  // "on error", "on timeout 3 days", "after 2 days, meanwhile", "on message X[, meanwhile]", or "on <event>" with a tag;
  // "anywhere" before the tag makes it an event sub-process of the block it sits in.
  function handler(l, head, pin) {
    // "anywhere" and ", meanwhile" close the head, in either order
    let e = head,
      anywhere = false,
      meanwhile = false;
    for (let k = 0; k < 2; k++) {
      if (/[\s,]+anywhere$/i.test(e)) {
        anywhere = true;
        e = e.replace(/[\s,]+anywhere$/i, '');
      }
      if (/,\s*meanwhile$/i.test(e)) {
        meanwhile = true;
        e = e.replace(/,\s*meanwhile$/i, '');
      }
    }
    // "on timeout 3 days, each round" or ", in all": what the deadline covers when the wait is in a "repeat:"
    const cover = /^on timeout\b/i.test(e) && /,?\s+(?:(each round|per round)|in all|in total)$/i.exec(e);
    if (cover) e = e.slice(0, cover.index);
    const base = {
      t: 'handler',
      n: l.n,
      src: l.s,
      ...(cover ? { span: cover[1] ? 'round' : 'all' } : {}),
      anywhere,
      meanwhile,
      event: e,
      pin,
      at: anywhere ? 'eventStart' : 'boundary',
    };
    let m;
    if ((m = /^on error\b\s*(.*)$/i.exec(e)) && !meanwhile)
      return {
        ...base,
        kind: 'error',
        code:
          m[1].trim().replace(/^(?:(?:http|status|code|is)\s+)*([45]\d\d)(?:\s+(?:not found|errors?))?$/i, '$1') ||
          null,
      };
    if ((m = /^on timeout\b\s*(.*)$/i.exec(e)) && !meanwhile)
      return { ...base, kind: 'timer', ...soon(due(m[1]), m[1], true) };
    if ((m = /^after\s+(.+)$/i.exec(e)) && meanwhile) return { ...base, kind: 'timer', ...soon(due(m[1]), m[1], true) };
    // "every 3 days, meanwhile": again and again while the step goes on
    if (!pin && /^on every\s/i.test(e) && schedule(e.slice(3)).period) e = e.slice(3);
    if (/^every\s/i.test(e))
      return {
        ...base,
        kind: 'timer',
        meanwhile: true,
        ...((p) => (p ? { timer: { cycle: `R/${p}` } } : saysTime(e) ? {} : { timer: { cycle: 'R/P1D' }, soon: true }))(
          schedule(e).period,
        ),
      };
    if ((m = /^on message\s+(.+)$/i.exec(e))) return { ...base, kind: 'message', message: messageIn(m[1].trim()) };
    if ((m = /^on\s+(.+)$/i.exec(e)) && !/^(error|timeout)\b/i.test(m[1]))
      return {
        ...base,
        kind: 'event',
        message: messageIn(m[1].trim()),
        ...(pin && !/TimerEvent/.test(pin) ? { timer: due(m[1], true) } : soon(due(m[1], !pin), m[1], !!pin)),
      };
    return null;
  }

  // an arm of "wait for first of" (`inRace`) may hold nothing: its event just lets the process go on
  function node(inRace = false) {
    const l = lines[i++],
      opens = l.s.endsWith(':');
    const body = opens ? l.s.slice(0, -1).trim() : l.s,
      tagged = TAG.exec(body),
      [pin, bind] = boundTo(l, tagged?.[2]),
      head = tagged ? tagged[1] : body;
    const race = /^wait for first of$/i.test(head),
      kids = () => {
        const k = block(l.ind, race);
        if (
          opens &&
          !k.length &&
          !l.goesOn &&
          !(inRace && /^on\b/i.test(head)) &&
          !/^(if|else)\b/i.test(head) &&
          !errors.some((x) => x.startsWith(`line ${l.n} `))
        )
          bad(l, 'nothing is indented under it; a line ending in ":" holds the lines under it');
        return k;
      };
    let m;
    if (bind && (opens || /^end\b/i.test(head)))
      bad(
        l,
        `only a step can name a resource after "->". Write this line as "${head} [${pin}]${opens ? ':' : ''}"; it is connected by hand once the rest is (references/connectors.md#6-connector-events)`,
      );
    if (opens) {
      if ((m = /^when\s+(.+)$/i.exec(head))) {
        if (l.ind !== 0) {
          bad(l, 'a "when" line stands at the left margin');
          kids();
          return null;
        }
        if (!pin) bad(l, 'end the "when" line with its start element in square brackets, before the colon');
        const takes = written(l, m[1], pin, taken(l)),
          next = lines[i],
          on = next?.ind === 0 && /^when\b/i.test(next.s);
        // with no steps of its own, it starts the steps of the "when" after it
        return {
          t: 'when',
          n: l.n,
          src: l.s,
          trigger: m[1].trim(),
          label: short(m[1]),
          pin: pin === 'Intsvc.EventTrigger' && OWN.test(m[1]) && !APP.test(m[1]) ? 'bpmn:StartEvent' : pin,
          at: 'start',
          takes,
          on,
          steps: on ? [] : kids(),
        };
      }
      const h = /^(on|after|every)\b/i.test(head) && handler(l, head, pin);
      if (h) {
        // what comes with the message or event the process waits for
        if (['message', 'event'].includes(h.kind) && !h.timer)
          for (const x of written(l, head, pin, taken(l))) {
            events.set(x.name, h.message);
            arrive.push(x.name);
            if (lines[i] && lines[i].ind <= l.ind) return { ...h, steps: [] };
          }
        const steps = plain(kids());
        if (undated(h.event, h.timer)) bad(l, NO_DATE);
        else if (h.kind === 'timer' && !h.timer) bad(l, NO_TIME);
        return { ...h, ...(l.goesOn ? { goesOn: true } : {}), steps };
      }
      if (pin) {
        bad(l, 'only "when" and "on …" blocks take an element tag');
        kids();
        return null;
      }
      if ((m = /^(else if|if)\s+(.+)$/i.exec(head)))
        return {
          t: 'arm',
          n: l.n,
          src: l.s,
          kw: m[1].toLowerCase(),
          text: asked(m[2]),
          says: l.said ?? says(m[2]),
          steps: plain(kids()),
        };
      if (/^else$/i.test(head))
        return { t: 'arm', n: l.n, src: l.s, kw: 'else', text: 'Otherwise', steps: plain(kids()) };
      if (/^any of$/i.test(head))
        return {
          t: 'choose',
          n: l.n,
          src: l.s,
          inclusive: true,
          arms: only(l, kids(), (k) => k.t === 'arm', '"any of" holds only "if" and "else" blocks'),
        };
      if (/^in parallel$/i.test(head))
        return {
          t: 'fork',
          n: l.n,
          src: l.s,
          branches: only(l, kids(), (k) => !isHandler(k), '"in parallel" holds steps and "branch:" blocks').map((k) =>
            k.t === 'branch' ? k.steps : [k],
          ),
        };
      if (/^branch\b/i.test(head)) return { t: 'branch', n: l.n, src: l.s, steps: plain(kids()) };
      if (race) {
        const arms = only(
          l,
          kids(),
          (k) => k.t === 'handler' && !k.anywhere && !k.meanwhile && k.kind !== 'error',
          '"wait for first of" holds only "on <event>:" blocks',
        );
        // an arm is the event it waits for: its tag, else a timer when it names a duration, else a message
        return {
          t: 'race',
          n: l.n,
          src: l.s,
          arms: arms.map((k) => ({
            t: 'arm',
            n: k.n,
            src: k.src,
            event: k.event.replace(/^on\s+/i, ''),
            timer: k.timer,
            soon: k.soon,
            message: k.message,
            pin: k.pin ?? (k.timer ? KEYWORD_ELEMENT.waitTimer : KEYWORD_ELEMENT.waitMessage),
            at: 'raceArm',
            ...(k.goesOn ? { goesOn: true } : {}),
            ...(k.span ? { span: k.span } : {}),
            steps: k.steps,
          })),
        };
      }
      if ((m = EACH.exec(head)))
        return {
          t: 'loop',
          n: l.n,
          src: l.s,
          item: join(m[1]),
          list: named(m[2].trim()),
          sequential: !!m[3],
          together: !!m[4],
          label: `For each ${m[1]}`,
          ...split(kids()),
        };
      if ((m = /^group\s+(?!=)(.+)$/i.exec(head)))
        return { t: 'block', n: l.n, src: l.s, label: m[1].trim(), ...split(kids()) };
      if (/^repeat$/i.test(head)) {
        const steps = plain(kids());
        if (lines[i] && lines[i].ind === l.ind && (m = /^until\s+(.+)$/i.exec(lines[i].s))) {
          const u = lines[i++];
          return {
            t: 'repeat',
            n: l.n,
            src: l.s,
            steps,
            until: asked(m[1]),
            says: u.said ?? says(m[1]),
            untilAt: { n: u.n, src: u.s },
          };
        }
        bad(l, 'a "repeat:" block ends with "until <condition>" on the line after it, at the same indent as "repeat:"');
        return { t: 'repeat', n: l.n, src: l.s, steps, until: 'done is true' };
      }
      bad(
        l,
        /^on error\b.*,\s*meanwhile/i.test(head)
          ? 'an error always stops what it is on; drop ", meanwhile"'
          : /^on timeout\b.*,\s*meanwhile/i.test(head)
            ? 'a timer that lets the step go on is "after <duration>, meanwhile"'
            : /^after\b/i.test(head)
              ? '"after <duration>" needs ", meanwhile"; a timer that stops the step is "on timeout <duration>"'
              : /^on\b/i.test(head)
                ? EVENTS
                : /^while\b/i.test(head)
                  ? 'write "repeat:" with these steps under it, then "until <the opposite>" at the same indent as "repeat:"; put both under an "if" with this condition when it may not hold the first time'
                  : 'unknown block; a sub-process is "group <Name>:"',
      );
      kids();
      return null;
    }
    if (!pin && /^take\s/i.test(head)) {
      bad(l, '"take" goes right under a "when" line, before its steps, as "take <name>, <name> (integer)"');
      kids();
      return null;
    }
    // single lines: an end, a keyword, or a step tagged with its element
    if ((m = /^end(?::\s*(.+))?$/i.exec(head)))
      return {
        t: 'end',
        n: l.n,
        src: l.s,
        label: m[1] ? short(m[1]) : 'Done',
        pin: pin ?? KEYWORD_ELEMENT.end,
        at: 'end',
        ...returns(l),
        ...noKids(l),
      };
    if (!pin) {
      if ((m = /^fail:\s*(.+)$/i.exec(head)))
        return {
          t: 'end',
          n: l.n,
          src: l.s,
          label: short(m[1]),
          error: true,
          pin: KEYWORD_ELEMENT.fail,
          at: 'end',
          ...noKids(l),
        };
      if (/^stop everything$/i.test(head))
        return { t: 'end', n: l.n, src: l.s, label: 'Stopped', pin: KEYWORD_ELEMENT.stop, at: 'end', ...noKids(l) };
      if ((m = /^wait for\s+(.+)$/i.exec(head)) && !passes(m[1]))
        return waiting(l, {
          t: 'task',
          n: l.n,
          src: l.s,
          label: short(`Wait for ${m[1].replace(/"/g, '')}`),
          message: messageIn(m[1]),
          pin: KEYWORD_ELEMENT.waitMessage,
          at: 'step',
          handlers: handlersOnly(l, kids()),
        });
      if ((m = /^wait\s+(until\s+|for\s+(?!\d))?(.+)$/i.exec(head))) {
        const d = m[1] ? (moment(m[2]) ?? due(m[2])) : clock(m[2]);
        if (/^until/i.test(m[1] ?? '') && /^P/.test(typeof d === 'string' ? d : '') && !PASSED.test(m[2].trim()))
          bad(l, undated(m[2]) ? NO_DATE : FROM_WHAT);
        else if (!d && saysTime(m[2])) bad(l, undated(m[2], d) ? NO_DATE : NO_TIME);
        return waiting(l, {
          t: 'task',
          n: l.n,
          src: l.s,
          label: short(head),
          ...soon(d, m[2], true),
          pin: KEYWORD_ELEMENT.waitTimer,
          at: 'step',
          handlers: handlersOnly(l, kids()),
        });
      }
      // "<name> = <value>": the process sets a variable, with no step's work in it
      if ((m = inWords(head)) && valueOf(named(m[2]))) {
        const out = join(m[1]);
        return {
          t: 'set',
          n: l.n,
          src: l.s,
          label: short(`Set ${m[1]}`),
          out,
          values: [{ name: out, value: fromNothing(valueOf(named(m[2])), out), n: l.n, src: l.s }],
          ...noKids(l, 'a value'),
        };
      }
      // "<name> = <condition>" holds true or false; its condition is kept where a "repeat:" keeps its own
      if (m && condition(asked(m[2]))) {
        const out = join(m[1]),
          at = { n: l.n, src: l.s };
        return {
          t: 'set',
          ...at,
          label: short(`Set ${m[1]}`),
          out,
          until: asked(m[2]),
          untilAt: at,
          values: [{ name: out, value: { type: 'boolean' }, ...at }],
          ...noKids(l, 'a value'),
        };
      }
      // "status = in progress" is text, or a step whose element was left out: plan.mjs tells them apart
      if (m && PHRASE.test(m[2]) && !(lines[i]?.ind > l.ind)) {
        const out = join(m[1]),
          at = { n: l.n, src: l.s };
        return {
          t: 'set',
          ...at,
          label: short(`Set ${m[1]}`),
          out,
          phrase: true,
          values: [{ name: out, value: { lit: m[2] }, ...at }],
        };
      }
      if (/^retry\b/i.test(head))
        bad(l, '"retry" goes under the step to try again, as "retry 3 times, 1 minute apart"');
      else if (/^until\b/i.test(head))
        bad(l, '"until" goes right after its "repeat:" block, at the same indent as "repeat:"');
      else if (/^(else|if|when|for each|in parallel|any of|repeat|group|branch|on|after|every)\b(?!\s*=)/i.test(head))
        bad(l, 'a block line ends with ":"');
      else
        bad(
          l,
          `end each step with its element id in square brackets, or use a keyword${m ? '; a fixed text goes in double quotes' : ''}; a remark starts with "# "`,
        );
      kids();
      return null;
    }
    if (/^when\b/i.test(head)) {
      bad(l, 'the "when" line ends with ":"');
      kids();
      return null;
    }
    // a wait has no handlers of its own. What cuts it short races it; what runs beside it goes on a stage around it.
    if (WAITS.test(pin) && lines[i]?.ind > l.ind && !bind) return waiting(l, step(l, head, pin));
    return step(l, head, pin, bind);
  }
  const WAITS =
    /^(Maestro\.ReceiveMessageEvent|Intsvc\.WaitForEvent|Queue\.WaitForEvent|bpmn:IntermediateCatchEvent\b.*)$/i;
  function waiting(l, s) {
    const hs = s.handlers ?? [];
    if (!hs.length) return s;
    const inner = { ...s, handlers: [] };
    if (s.out || s.values || s.sets || hs.some((h) => h.meanwhile || h.kind === 'error'))
      return { t: 'block', waits: true, n: l.n, src: l.s, label: s.label, steps: [inner], handlers: hs };
    const arm = (k, steps) => ({
      t: 'arm',
      n: k.n,
      src: k.src,
      event: k.event.replace(/^on\s+(timeout\s+)?/i, ''),
      timer: k.timer,
      soon: k.soon,
      message: k.message,
      pin: k.pin ?? (k.timer ? KEYWORD_ELEMENT.waitTimer : KEYWORD_ELEMENT.waitMessage),
      at: 'raceArm',
      ...(k.goesOn ? { goesOn: true } : {}),
      ...(k.span ? { span: k.span } : {}),
      steps,
    });
    return {
      t: 'race',
      n: l.n,
      src: l.s,
      arms: [arm({ ...inner, event: s.label }, []), ...hs.map((h) => ({ ...arm(h, h.steps), cuts: true }))],
    };
  }
  function step(l, head, pin, bind) {
    // a step: [name =] what happens, who or what does it [element id]; "on …" handlers may sit under it
    const a = !/^(set|let|make|mark|update|calculate|compute)\s+(?!=)/i.test(head) && inWords(head),
      sentence = a ? a[2] : head;
    return {
      t: 'task',
      n: l.n,
      src: l.s,
      label: short(sentence),
      text: sentence,
      out: a ? join(a[1]) : undefined,
      pin,
      at: 'step',
      timer: duration(sentence) ?? nextClock(sentence.replace(/^wait\s+(?:until|for)\s+/i, '')) ?? null,
      message: messageIn(sentence),
      ...(bind ? { bind } : {}),
      ...stepBody(l),
    };
  }
  // "<element id> -> <resource> (<folder>)", with ": <operation>" after it for a connector
  function boundTo(l, tag) {
    if (tag == null) return [];
    const k = tag.indexOf('->');
    if (k < 0) return [tag.trim()];
    const m = /^(.+?)(?:\s+\(([^()]*)\))?(?:\s*:\s*([\w.-]+))?$/.exec(tag.slice(k + 2).trim());
    if (!m) {
      bad(l, 'after "->" comes a resource, as "<name> (<folder>)"');
      return [tag.slice(0, k).trim()];
    }
    return [tag.slice(0, k).trim(), { name: m[1].trim(), folder: m[2]?.trim(), operation: m[3] }];
  }
  // What is indented under a step: the values it takes, the results it keeps, its code, its form's fields, then handlers.
  function stepBody(l) {
    const values = [],
      sets = [],
      shows = [],
      asks = [],
      picks = [],
      handlers = [],
      vague = [];
    let script, retry;
    while (i < lines.length && lines[i].ind > l.ind) {
      const k = lines[i];
      let m;
      if ((m = /^js:\s*(.*)$/.exec(k.s))) {
        i++;
        const more = [];
        while (i < lines.length && lines[i].ind > k.ind) more.push(lines[i++]);
        const cut = Math.min(...more.map((x) => x.ind)),
          body = [m[1].replace(/^#\s.*$/, ''), ...more.map((x) => x.raw.slice(cut).trimEnd())]
            .filter(Boolean)
            .join('\n');
        if (!body) bad(k, 'no code after "js:"');
        else if (script) bad(k, 'a step has one "js:"');
        script = body;
      } else if (/^retry\b/i.test(k.s) && !k.s.includes('=')) {
        i++;
        const times = /^retry\s+(?:up to\s+)?(\d+|[a-z]+)\s+(?:more\s+)?times?\b(.*)$/i.exec(k.s),
          n = times
            ? Number(COUNT[times[1].toLowerCase()] ?? times[1])
            : /^retry\s+once\b/i.test(k.s)
              ? 1
              : /^retry\s+twice\b/i.test(k.s)
                ? 2
                : saysTime(k.s)
                  ? null
                  : 3,
          late = times?.[2] ?? (n && /(?:after|every|,)\s*(.*)$/i.exec(k.s)?.[1]),
          wait = late && (duration(late) || saysTime(late)) ? duration(late) : undefined;
        if (n && !times && !/^retry\s+(once|twice)\b/i.test(k.s))
          vague.push('tried again 3 times for now, since no number is given');
        if (!n || wait === null)
          bad(k, 'write "retry <number> times, <duration> apart", as "retry 3 times, 1 minute apart"');
        else retry = { times: n, wait };
      } else if ((m = PICK.exec(k.s))) {
        // "ask choice: retry, reclassify or stop": something the person picks, not types
        i++;
        picks.push({
          name: join(m[1]),
          of: [
            ...new Set(
              m[2]
                .split(/\s*,\s*(?:or\s+)?|\s+or\s+/)
                .map((x) => x.trim().replace(/^["']|["']$/g, ''))
                .filter(Boolean),
            ),
          ],
        });
      } else if (
        (m = /^(show|ask)\s+([A-Za-z_][\w.]*(?: \w[\w.]*){0,5}(?:\s*,\s*[A-Za-z_][\w.]*(?: \w[\w.]*){0,5})*)$/.exec(
          k.s,
        ))
      ) {
        i++;
        (m[1] === 'show' ? shows : asks).push(
          ...named(m[2])
            .split(/\s*,\s*/)
            .map(join),
        );
      } else if ((m = /^([A-Za-z_]\w*(?: \w+)*)\s*<-\s*(\S.*)$/.exec(k.s))) {
        i++;
        sets.push({ name: join(m[1]), from: join(m[2].trim()), n: k.n, src: k.s });
      } else if (
        !k.s.endsWith(':') &&
        (m = /^"?([\p{L}_$][^="]*?)"?\s*=\s*(.+)$/u.exec(k.s)) &&
        (/^(js:|"|[[{])/.test(m[2]) || !TAG.test(m[2]))
      ) {
        i++;
        const value = valueOf(named(/^\p{L}+$/u.test(m[2]) ? latin(m[2]) : m[2]));
        // a text to read needs no quotes; other words may stand for something the process holds, so they are told instead of written
        if (
          !value &&
          /^(message|subject|body|text|title|note|comment|content|description|summary|reason)$/i.test(m[1].trim()) &&
          /^[^"=[\]]+ [^"=[\]]+$/.test(m[2])
        )
          values.push({ name: m[1].trim(), value: valueOf(named(JSON.stringify(m[2]))), n: k.n, src: k.s });
        else if (!value && /^[\p{L}][^"=[\]{}()]* [^"=[\]{}()]+$/u.test(m[2]))
          vague.push(`${m[1].trim()} = ${m[2]} (write the name of the value that is, or a fixed text in quotes)`);
        else if (!value)
          bad(k, 'a value is "text" in double quotes, a number, a name the process holds, or js: <expression>');
        else values.push({ name: m[1].trim(), value, n: k.n, src: k.s });
      } else {
        const h = node();
        if (!h) continue;
        if (isHandler(h) && !h.anywhere) handlers.push(h);
        else if (isHandler(h))
          bad(
            h,
            '"anywhere" handlers go under a group, a "for each", the "when" line, or at the left margin, not under a step',
          );
        else bad(l, 'only values, results and "on …" handlers may be indented under a step');
      }
    }
    return {
      handlers,
      ...(vague.length ? { vague } : {}),
      ...(values.length ? { values } : {}),
      ...(sets.length ? { sets } : {}),
      ...(script ? { script } : {}),
      ...(retry ? { retry } : {}),
      ...(shows.length ? { shows } : {}),
      ...(asks.length ? { asks } : {}),
      ...(picks.length ? { picks } : {}),
    };
  }
  function only(l, list, ok, why) {
    const keep = list.filter(ok);
    if (keep.length < list.length) bad(l, why);
    return keep;
  }
  function handlersOnly(l, list) {
    return list.filter((k) => {
      if (isHandler(k) && !k.anywhere) return true;
      if (isHandler(k))
        bad(
          k,
          '"anywhere" handlers go under a group, a "for each", the "when" line, or at the left margin, not under a step',
        );
      else bad(l, 'only "on …" handlers may be indented under a step');
      return false;
    });
  }
  // a decision arm, a branch, a "repeat:" body or a handler's path holds steps, not handlers
  // but an "on error <reason>" level with the loop or stage that raises it is that one's
  function plain(list) {
    const raises = (k, code) =>
      (k.error && short(k.label).toLowerCase() === code) ||
      ['steps', 'handlers', 'arms', 'branches'].some((x) =>
        k[x]?.some((y) => (Array.isArray(y) ? y.some((z) => raises(z, code)) : raises(y, code))),
      );
    return list.filter((k, n) => {
      if (!isHandler(k)) return true;
      const own =
        k.kind === 'error' &&
        k.code &&
        !k.anywhere &&
        list
          .slice(0, n)
          .reverse()
          .find((s) => (s.t === 'loop' || s.t === 'block') && raises(s, short(k.code).toLowerCase()));
      if (own) own.handlers = [...(own.handlers ?? []), k];
      else bad(k, '"on …" goes under a step, a group or a "for each", under the "when" line, or at the left margin');
      return false;
    });
  }
  // outside "wait for first of", an "on <event>" handler names its element
  function settle(h) {
    // "on reminder timer 3 days" says a timer in other words
    if (
      h.kind === 'event' &&
      !h.pin &&
      h.timer &&
      (h.soon ||
        h.timer.date ||
        h.timer.name ||
        /\b(timer|timeout|deadline|reminder)\b/i.test(h.event) ||
        /^(\d+|an?|[a-z]+) (minute|hour|day|week|month)s?$/i.test(h.message))
    )
      Object.assign(h, { kind: 'timer', event: h.message });
    // an event of no kind given is a message, and the user is asked what sends it
    if (h.kind === 'event' && !h.pin) h.kind = 'message';
    if (!h.pin) h.pin = handlerElement(h);
    return h;
  }
  // "return price, saved" under the end of the process: what whoever started it gets back
  function returns(l) {
    const names = [],
      given = [];
    for (let m; lines[i]?.ind > l.ind && (m = /^return\s+(.+)$/i.exec(lines[i].s)); i++)
      for (const x of parts(named(m[1]))) {
        const p = NOTED.exec(x),
          type = p && typeIn(p[2]),
          n = join(p ? p[1] : x);
        if (type) given.push([n, type]);
        if (NAME.test(n)) names.push(n);
        else
          bad(
            lines[i],
            'write "return" with the names of the values to give back, separated by commas; compute them in a step before',
          );
      }
    return names.length ? { returns: names, ...(given.length ? { returnTypes: given } : {}) } : {};
  }
  // "take expense id, amount (number)" under a "when": what whoever starts the process hands over
  // an email holds text: whether somebody agrees in it is for a person or an agent to say
  function written(l, head, pin, takes) {
    const yes =
      /^Intsvc\./.test(pin ?? '') && /(?<!\p{L})(e-?mails?|mail|correo|courriel)(?!\p{L})/iu.test(head)
        ? takes.filter((x) => x.type === 'boolean')
        : [];
    if (yes.length)
      bad(
        l,
        `an email holds text, and no ${yes.map((x) => `"${x.name}"`).join(' or ')}. Take its text, as "take reply", and add a step that reads it and gives the answer: an agent, or a person`,
      );
    return takes;
  }
  function taken(l) {
    const out = [];
    for (let m; lines[i]?.ind > l.ind && !TAG.test(lines[i].s) && (m = /^take\s+(.+)$/i.exec(lines[i].s)); i++)
      for (const x of parts(m[1])) {
        const p = /^([A-Za-z_]\w*(?: \w+){0,5})(?:\s*\(([^()]*)\))?$/i.exec(x),
          type = p?.[2] && typeIn(p[2]);
        if (p && out.some((o) => o.name === join(p[1]))) {
          bad(lines[i], `"${p[1]}" is taken twice; give each its own name`);
          continue;
        }
        if (
          p?.[2] &&
          !type &&
          /^\w+$/.test(p[2].trim()) &&
          !/^(optional|required|mandatory|unique|id|email|url|phone|name|code)$/i.test(p[2].trim())
        )
          untyped.push(
            `${p[1]} ("${p[2].trim()}" is no type, so it is text: write (text), (number), (true or false), (list), (object) or (file))`,
          );
        if (p) {
          out.push({ name: join(p[1]), type });
          if (type) typed.push([join(p[1]), type]);
        } else
          bad(
            lines[i],
            `write "take" with names separated by commas, each with its type after it when the request gives one: ${Object.keys(
              TYPES,
            )
              .slice(0, 5)
              .map((t) => `(${t})`)
              .join(', ')}`,
          );
      }
    return out;
  }
  function noKids(l, what = 'an end') {
    const k = block(l.ind);
    if (k.length) bad(l, `nothing may be indented under ${what}`);
    return {};
  }
  function split(list) {
    return {
      steps: list.filter((k) => !isHandler(k) || k.anywhere),
      handlers: list.filter((k) => isHandler(k) && !k.anywhere),
    };
  }

  const top = [];
  while (i < lines.length) {
    const k = node();
    if (k) top.push(k);
  }
  // fold if / else if / else runs into one decision
  const fold = (list) => {
    const out = [];
    for (const n of list) {
      for (const k of ['steps', 'handlers']) if (n[k]) n[k] = fold(n[k]);
      if (n.branches) n.branches = n.branches.map(fold);
      if (n.arms) n.arms.forEach((a) => (a.steps = fold(a.steps ?? [])));
      if (n.t === 'arm') {
        const prev = out[out.length - 1];
        if (n.kw !== 'if' && prev?.t === 'choose' && !prev.inclusive && !prev.closed) {
          prev.arms.push(n);
          if (n.kw === 'else') prev.closed = true;
        } else if (n.kw === 'if') out.push({ t: 'choose', n: n.n, arms: [n] });
        else errors.push(`line ${n.n} "${n.src}": "${n.kw}" needs an "if" block right before it`);
      } else if (n.t === 'branch') errors.push(`line ${n.n} "${n.src}": "branch:" goes directly under "in parallel:"`);
      else out.push(n);
    }
    return out;
  };
  const whens = top.filter((k) => k.t === 'when');
  if (!whens.length && !errors.length)
    errors.push('the outline starts with a "when <trigger> [start element id]:" line');
  for (const k of top)
    if (k.t !== 'when' && !isHandler(k))
      errors.push(
        `line ${k.n} "${k.src ?? ''}": everything but "on … anywhere:" handlers goes inside the "when" block`,
      );
  // a handler in the "when" block, or at the left margin, covers the whole process: an event sub-process
  for (const w of whens) w.steps = fold(w.steps);
  const anywhere = [...whens.flatMap((w) => w.steps.filter(isHandler)), ...fold(top.filter(isHandler))].map((h) =>
    Object.assign(h, { anywhere: true, at: 'eventStart' }),
  );
  for (const h of anywhere)
    if (h.goesOn && !h.steps.length)
      bad(
        { n: h.n, s: h.src },
        'this stops the whole process, so nothing goes on after it: put it under the step or group it is about, or leave it out',
      );
  // the paths of the process: each has its steps, and one start or more that lead into them
  const paths = [];
  let starts = [];
  for (const w of whens) {
    const { steps, on, ...start } = w;
    starts.push(start);
    if (!on) {
      paths.push({ starts, steps: steps.filter((k) => !isHandler(k)) });
      starts = [];
    }
  }
  // starts that lead into the same steps share one "take": each brings those values, but for a schedule, which brings nothing
  for (const p of paths) {
    const said = p.starts.filter((s) => s.takes.length),
      names = said[0]?.takes.map((x) => x.name);
    if (said.length === 1)
      for (const s of p.starts)
        if (!s.takes.length) {
          if (/TimerEventDefinition/.test(s.pin)) s.without = names;
          else s.takes = said[0].takes.map((x) => ({ ...x }));
        }
  }
  // of several with no time given, a reminder comes before a deadline
  const first = (x) => (x.meanwhile ? 0 : /remind|nudge|follow|chase/i.test(x.event) ? 1 : 2);
  // every handler, now that its place is known
  const walk = (list) => {
    for (const k of list) {
      if (isHandler(k)) settle(k);
      [...(k.handlers ?? []), ...(k.t === 'race' ? k.arms : [])]
        .filter((x) => x.soon && !x.timer.cycle)
        .sort((a, b) => first(a) - first(b))
        .forEach((x, n) => {
          x.timer = `P${n + 1}D`;
        });
      for (const x of ['steps', 'handlers']) if (k[x]) walk(k[x]);
      k.branches?.forEach(walk);
      k.arms?.forEach((a) => walk(a.steps));
    }
  };
  // a wait between two looks, "wait until next check" in a "repeat:", is short: with a day for now it would look once a day
  const paced = (list, round) => {
    for (const k of list) {
      if (round && k.t === 'task' && k.soon && !/(day|week|month|morning|evening|night|year)/i.test(k.label))
        k.timer = 'PT15M';
      for (const x of [
        k.steps,
        ...(k.branches ?? []),
        ...(k.arms ?? []).map((a) => a.steps),
        ...(k.handlers ?? []).map((h) => h.steps),
      ])
        if (x) paced(x, round || k.t === 'repeat');
    }
  };
  paths.forEach((p) => paced(p.steps, false));
  paths.forEach((p) => walk(p.steps));
  walk(anywhere);
  return {
    paths,
    anywhere,
    errors,
    events,
    arrive,
    spelled,
    untyped,
    doubtful,
    typed: typed.map(([n, t]) => [join(latin(n)), t]),
  };
}
// What the other scripts work on: the paths and handlers of the outline, with every start in one list.
export const tree = (o, name, end = 'Done') => ({
  name,
  end,
  paths: o.paths,
  starts: o.paths.flatMap((p) => p.starts),
  anywhere: o.anywhere,
  events: o.events,
  arrive: o.arrive,
  spelled: o.spelled,
  doubtful: o.doubtful,
  typed: o.typed,
  ...(o.untyped.length ? { maybeEmpty: [...o.untyped] } : {}),
  startTimes: [],
});
