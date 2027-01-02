// The code of a script step, as the engine runs it: it sees the process's variables under `vars`, and nothing by its bare name.
const DECLARES = (n) =>
  new RegExp(
    `\\b(?:const|let|var|function|class|catch)\\b[^;=\\n]*[\\s,{[(]${n}\\b|[(,]\\s*${n}\\s*(?:,[^()]*)?\\)\\s*(?:=>|\\{)|\\b${n}\\s*=>`,
  );
// A pattern such as /urgent/i, which stands where a value can start: not after a name, where "/" divides.
export const PATTERN = String.raw`(?:(?<![\w$)\]]\s*)|(?<=\b(?:return|typeof|case|in|of|else|do|void)\s*))\/(?![/*])(?:\\.|\[(?:\\.|[^\]\\\n])*\]|[^/\\\n[])+\/[a-z]*`;
const TOKEN = new RegExp(
  String.raw`\/\/[^\n]*|\/\*[^]*?\*\/|"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|\`(?:\\.|[^\`\\])*\`|${PATTERN}|\.{3}|[A-Za-z_$][\w$]*|\s+|[^]`,
  'g',
);
// `return total * 2` -> `return vars.total * 2`, for each of the names the process holds that the code has not made its own.
export function bare(code, names) {
  const known = new Set(
    [...names].filter((n) => new RegExp(`(?<![\\w$]|(?<!\\.\\.)\\.)${n}\\b`).test(code) && !DECLARES(n).test(code)),
  );
  if (!known.size) return code;
  let out = '',
    last = '';
  const open = [],
    put = (x) => {
      out += x;
      if (x.trim()) last = x.trim().at(-1);
    };
  for (const m of code.matchAll(TOKEN)) {
    const t = m[0];
    if (/^\/[/*]/.test(t)) {
      out += t;
      continue;
    }
    if (t[0] === '`') {
      put(t.replace(/\$\{([^{}]*)\}/g, (_, x) => `\${${bare(x, known)}}`));
      continue;
    }
    if (t === '...') {
      out += t;
      last = '~';
      continue;
    }
    if (!known.has(t) || last === '.') {
      if (/^[{[(]$/.test(t)) open.push(t);
      else if (/^[}\])]$/.test(t)) open.pop();
      put(t);
      continue;
    }
    // in an object, `{ total: 1 }` only names a field, and `{ total }` names it and reads it
    const next = /^\s*(.?)/.exec(code.slice(m.index + t.length))?.[1],
      field = open.at(-1) === '{' && /[{,]/.test(last);
    put(field && next === ':' ? t : field && /[,}]/.test(next) ? `${t}: vars.${t}` : `vars.${t}`);
  }
  return out;
}

const WORDS = new Set(
  'true false null undefined typeof instanceof in of new void return if else const let var function this await async delete NaN Infinity'.split(
    ' ',
  ),
);
// The bare names in an expression that are nothing it can read: not its own, not JavaScript's.
export function strays(code) {
  const plain = code.replace(
    new RegExp(String.raw`"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|\`(?:\\.|[^\`\\])*\`|${PATTERN}`, 'g'),
    '""',
  );
  return [...new Set([...plain.matchAll(/(?<![\w$.])[A-Za-z_$][\w$]*(?!\s*:(?!:))/g)].map((m) => m[0]))].filter(
    (n) => !WORDS.has(n) && !['vars', 'iterator'].includes(n) && !(n in globalThis) && !DECLARES(n).test(plain),
  );
}
// The names a script reads a field of, such as `forecast.current`, that it neither makes nor could know. A name it only
// mentions is left alone, since code can bring one about in more ways than are looked for here.
export function unheld(code) {
  const x = code.replace(/\/\/[^\n]*|\/\*[^]*?\*\/|"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|`(?:\\.|[^`\\])*`/g, (m) =>
    m[0] === '/' ? ' ' : '""',
  );
  const makes = (n) =>
    new RegExp(
      `(?<![\\w$.])${n}\\s*=(?![=>])|\\b(?:const|let|var)\\s*[{[][^=]*\\b${n}\\b[^=]*=|[{[][^{}()]*\\b${n}\\b[^{}()]*[}\\]][^()]*\\)\\s*(?:=>|\\{)`,
    ).test(x);
  return strays(x).filter(
    (n) =>
      new RegExp(`(?<![\\w$.])${n.replace(/\$/g, '\\$')}\\s*(?:\\?\\.|\\.|\\[)`).test(x) &&
      !makes(n.replace(/\$/g, '\\$')),
  );
}
// `error` is held as an object already, so parsing it again would fail.
export const ofError = (code) =>
  code
    .replace(/\bvars\.Error\b/g, 'vars.error')
    .replace(
      /\bJSON\.parse\(\s*(?:String\(\s*vars\.error\s*\)|vars\.error)(?:\s*(?:\|\||\?\?)\s*(?:"[^"]*"|'[^']*'))?\s*\)/g,
      'vars.error',
    );
// Whether every value the code gives back is plainly a list, a text or a number: one with no fields to keep apart.
export function fieldless(code) {
  let x = code
    .replace(/\/\/[^\n]*|\/\*[^]*?\*\//g, ' ')
    .replace(/"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|`(?:\\.|[^`\\])*`/g, '""');
  // what stands in brackets says nothing about what comes out, and holds the returns of inner functions
  for (let was; was !== x;) {
    was = x;
    x = x.replace(/\([^()]*\)/g, '\u0001');
  }
  const inner = /(?:=>|\bfunction\b)/.test(x),
    is = (v) =>
      /^(\[|""|-?\d)/.test(v) ||
      /\.(map|filter|sort|concat|slice|splice|split|reverse|flatMap|flat|join|trim|toUpperCase|toLowerCase|toFixed|toString|toISOString|replace|replaceAll)\u0001$/.test(
        v,
      ) ||
      /\.length$/.test(v);
  const all = [...x.matchAll(/\breturn\b\s*([^;\n}]*)/g)].map((m) => m[1].trim()),
    made = (n) => new RegExp(`\\b(?:const|let|var)\\s+${n}\\s*=\\s*([^;\\n]*)`).exec(x)?.[1].trim() ?? '';
  return !inner && all.length > 0 && all.every((v) => is(v) || (/^[A-Za-z_$][\w$]*$/.test(v) && is(made(v))));
}
// The fields of the object the code gives, when every `return` spells one out; else null.
export function gives(code) {
  let x = code.replace(/\/\/[^\n]*|\/\*[^]*?\*\/|"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|`(?:\\.|[^`\\])*`/g, (m) =>
    /^["']/.test(m) && /^[A-Za-z_$][\w$]*$/.test(m.slice(1, -1)) ? `"${m.slice(1, -1)}"` : m[0] === '/' ? ' ' : '""',
  );
  const upTo = (at) => {
    let d = 0;
    for (let i = at; i < x.length; i++) {
      if (/[{[(]/.test(x[i])) d++;
      else if (/[}\])]/.test(x[i]) && !--d) return i + 1;
    }
    return x.length;
  };
  // what a function inside the code returns is not what the code gives
  for (let m; (m = /(?:=>\s*|\bfunction\b[^{]*)\{/.exec(x));) {
    const at = m.index + m[0].length - 1;
    x = `${x.slice(0, m.index)}""${x.slice(upTo(at))}`;
  }
  const out = new Set(),
    all = [...x.matchAll(/\breturn\b\s*/g)];
  for (const m of all) {
    const at = m.index + m[0].length,
      end = x[at] === '{' ? upTo(at) : 0;
    if (!end || !/^\s*(;|\}|$|\n)/.test(x.slice(end))) return null;
    let d = 0,
      part = '';
    const parts = [];
    for (const c of x.slice(at + 1, end - 1)) {
      if (/[{[(]/.test(c)) d++;
      else if (/[}\])]/.test(c)) d--;
      if (c === ',' && !d) {
        parts.push(part);
        part = '';
      } else part += c;
    }
    for (const p of [...parts, part]) {
      if (!p.trim()) continue;
      const k = /^\s*"?([A-Za-z_$][\w$]*)"?\s*(:|$)/.exec(p);
      if (!k) return null;
      out.add(k[1]);
    }
  }
  return all.length && out.size ? out : null;
}
