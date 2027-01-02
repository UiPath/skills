// The user's messages. Their wording lives only in SKILL.md, in the ```message blocks of its steps; this fills it in.
import { readFileSync } from 'node:fs';

// what the scripts can fill in, per message; the agent fills in what they never send
const PARTS = {
  'which solution': ['solutions'],
  'changed in Studio Web': ['name', 'what'],
  'uploaded': ['link'],
  'not uploaded': ['file'],
  'no time yet': ['step', 'does'],
  'everything connected': ['link'],
  'some steps still open': ['step', 'missing', 'found', 'more'],
  'a task to assign': ['step', 'who'],
  'cannot be connected here': ['step', 'name'],
  'before making something new': ['what', 'where'],
  'changed': ['file', 'what'],
  'sign-in failed': ['reason'],
  'upload failed': ['reason', 'folder'],
  'cannot be built': ['reason'],
};
const MOST = 5;
const holes = (text) => [...text.matchAll(/\{([^{}]*)\}/g)].map((m) => m[1]);
const list = (x) => (x.length > 1 ? `${x.slice(0, -1).join(', ')} and ${x.at(-1)}` : (x[0] ?? ''));

// { texts, errors } of a SKILL.md: a name at the left margin that ends in ":", its text indented under it.
export function readMessages(skill) {
  const blocks = [...skill.matchAll(/^```message[ \t]*\r?\n([\s\S]*?)^```/gm)].map((m) => m[1]),
    texts = {},
    wrong = [];
  let lines;
  for (const line of blocks.join('\n').split(/\r?\n/)) {
    const name = /^(\S.*):\s*$/.exec(line)?.[1];
    if (name && texts[name]) wrong.push(`"${name}:" is there twice`);
    if (name) lines = texts[name] = [];
    else if (/^\S/.test(line)) wrong.push(`"${line}" has to be indented under the message it belongs to`);
    else lines?.push(line.replace(/^ {1,2}/, ''));
  }
  for (const k of Object.keys(texts)) texts[k] = texts[k].join('\n').trim();
  const errors = [
    ...wrong,
    ...Object.keys(PARTS)
      .filter((k) => !texts[k])
      .map((k) => `"${k}:" has no text`),
  ];
  for (const [k, text] of Object.entries(texts)) {
    if (!PARTS[k]) errors.push(`"${k}:" is no message the skill sends; it sends ${Object.keys(PARTS).join(', ')}`);
    else
      for (const h of holes(text))
        if (!PARTS[k].includes(h))
          errors.push(`"${k}:" cannot use {${h}}; it has ${PARTS[k].map((x) => `{${x}}`).join(', ')}`);
  }
  return { texts, errors };
}

// A [part in brackets] is left out when a value in it is empty.
const fill = (text, values) =>
  text
    .replace(/\[([^[\]]*\{[^[\]]*)\]/g, (_, part) => (holes(part).every((h) => values[h]) ? part : ''))
    .replace(/\{([^{}]*)\}/g, (_, h) => String(values[h] ?? ''));

export function messages(file) {
  const { texts, errors } = readMessages(readFileSync(file, 'utf8'));
  return {
    errors,
    say: (name, values) => fill(texts[name], values),
    // `open` is [{ step, lacks: [text], found: [name] }]. The line that names {step} is written once for each.
    ask: (open) =>
      !open.length
        ? null
        : texts['some steps still open']
            .split('\n')
            .flatMap((line) => {
              if (holes(line).includes('step'))
                return open
                  .slice(0, MOST)
                  .map((o) =>
                    fill(line, { step: o.step, missing: list(o.lacks), found: list((o.found ?? []).slice(0, 3)) }),
                  );
              const text = fill(line, { more: open.length > MOST ? open.length - MOST : '' });
              return text || !line ? [text] : [];
            })
            .join('\n'),
  };
}
