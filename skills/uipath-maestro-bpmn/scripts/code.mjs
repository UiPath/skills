// The code of a script step, as the engine runs it: it sees the process's variables under `vars`, and nothing by its bare name.
const DECLARES = (n) => new RegExp(`\\b(?:const|let|var|function|class|catch)\\b[^;=\\n]*[\\s,{[(]${n}\\b|[(,]\\s*${n}\\s*(?:,[^()]*)?\\)\\s*(?:=>|\\{)|\\b${n}\\s*=>`);
// `return total * 2` -> `return vars.total * 2`, for each of the names the process holds that the code has not made its own.
export function bare(code, names) {
  const known = new Set([...names].filter((n) => new RegExp(`(?<![\\w$]|(?<!\\.\\.)\\.)${n}\\b`).test(code) && !DECLARES(n).test(code)));
  if (!known.size) return code;
  let out = '', last = '';
  const open = [], put = (x) => { out += x; if (x.trim()) last = x.trim().at(-1); };
  for (const m of code.matchAll(/\/\/[^\n]*|\/\*[^]*?\*\/|"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|`(?:\\.|[^`\\])*`|\.{3}|[A-Za-z_$][\w$]*|\s+|[^]/g)) {
    const t = m[0];
    if (/^\/[/*]/.test(t)) { out += t; continue; }
    if (t[0] === '`') { put(t.replace(/\$\{([^{}]*)\}/g, (_, x) => `\${${bare(x, known)}}`)); continue; }
    if (t === '...') { out += t; last = '~'; continue; }
    if (!known.has(t) || last === '.') { if (/^[{[(]$/.test(t)) open.push(t); else if (/^[}\])]$/.test(t)) open.pop(); put(t); continue; }
    // in an object, `{ total: 1 }` only names a field, and `{ total }` names it and reads it
    const next = /^\s*(.?)/.exec(code.slice(m.index + t.length))?.[1], field = open.at(-1) === '{' && /[{,]/.test(last);
    put(field && next === ':' ? t : field && /[,}]/.test(next) ? `${t}: vars.${t}` : `vars.${t}`);
  }
  return out;
}
