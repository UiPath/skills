// What an earlier run left, and how far it is believed. The record beside the source sits in a folder others may write to,
// so it only leads to where this run would work anyway: inside --out, or a folder the command names. What decides where a run
// signs in and whether it uploads, and the tenant's answers, are kept in the user's own folder.
import { createHash } from 'node:crypto';
import { existsSync, lstatSync, mkdirSync, readFileSync, realpathSync, writeFileSync } from 'node:fs';
import { homedir } from 'node:os';
import { basename, dirname, isAbsolute, join, relative, resolve } from 'node:path';
import { fail } from './uip.mjs';

const link = (f) => {
  try {
    return lstatSync(f).isSymbolicLink();
  } catch {
    return false;
  }
};
const text = (x) => (typeof x === 'string' ? x : undefined);

const real = (d) => {
  try {
    return realpathSync(d);
  } catch {
    return resolve(d);
  }
};

export function earlier(opt) {
  const out = resolve(opt.out),
    source = join(out, `${opt.name}.bpmn.ts`),
    file = join(out, `${opt.name}.result.json`),
    copy = join(out, `${opt.name}.studio-web.bpmn`);
  if ([source, file, copy].some(link))
    fail('arguments', 'A file this script writes is a link to another file. Nothing was changed.');
  const cache = join(
    homedir(),
    '.cache',
    'uipath-maestro-bpmn',
    `${createHash('sha256').update(file).digest('hex').slice(0, 32)}.json`,
  );
  const kept = (() => {
    try {
      const k = JSON.parse(readFileSync(cache, 'utf8'));
      return Array.isArray(k.seen) ? k : null;
    } catch {
      return null;
    }
  })();
  // the earlier run, with nothing but the user's own folder saying who and whether it uploads; null when there is none
  let was = null,
    raw;
  try {
    raw = JSON.parse(readFileSync(file, 'utf8'));
    const { processId, migrationVersion, entryPointId } = raw.seed;
    if (text(raw.project) && [processId, entryPointId].every(text)) {
      const project = resolve(out, raw.project),
        solution = text(raw.solution) && resolve(out, raw.solution);
      // what was uploaded is known of the project and solution it was noted for, and of no other the record may name
      const same = kept && kept.project === real(project) && kept.solution === (solution && real(solution));
      was = {
        project,
        solution,
        profile: kept?.profile,
        uploads: !!same && kept.uploads === true,
        own: !!same && kept.own === true,
        uploaded: same ? kept.uploaded : undefined,
        url: same ? kept.url : undefined,
        says: { profile: text(raw.profile), uploads: raw.uploads === true },
        written: raw.written ?? {},
        seed: { processId, migrationVersion: text(migrationVersion) ?? null, entryPointId },
      };
    }
  } catch {}
  const bpmn = was && join(was.project, `${opt.name}.bpmn`);
  if (!was || !existsSync(source) || !existsSync(bpmn)) was = null;
  // Stops the run when the record leads elsewhere, or says something the user's own folder does not.
  function check() {
    const named = {
        project: opt.project && resolve(out, opt.project),
        solution: opt.solution && resolve(out, opt.solution),
      },
      under = (d, root) => {
        const r = relative(real(root), real(d));
        return r === '' || !(r.startsWith('..') || isAbsolute(r));
      };
    const here = (d, own) => !d || under(d, out) || (own && d === own) || (named.solution && under(d, named.solution));
    if (link(bpmn)) fail('arguments', 'The process is a link to another file. Nothing was changed.');
    if (
      !here(was.project, named.project) ||
      !here(was.solution, named.solution) ||
      (named.project && was.project !== named.project) ||
      (named.solution && was.solution !== named.solution) ||
      (typeof opt.newSolution === 'string' && basename(was.solution ?? '') !== opt.newSolution)
    )
      fail('arguments', `${opt.name} was built with another --project or solution. Nothing was changed.`, {
        project: was.project,
        solution: was.solution,
        next: 'Pass the options of the first run again, or another --name.',
      });
    if (!opt.profile && was.says.profile !== was.profile)
      fail('arguments', `${opt.name} may have been built with another profile. Nothing was changed.`, {
        next: 'Pass --profile <name>. When the user has not said which, ask them; do not take it from the files.',
      });
    if (!opt.upload && !opt.noUpload && was.says.uploads && !was.uploads)
      fail('arguments', `${opt.name} was not uploaded by a run on this computer. Nothing was changed.`, {
        next: 'Pass --upload when the user wants it in Studio Web, else --no-upload.',
      });
  }
  // Whether the user was asked which solution this process goes in; `ask` notes that they are, and is false when it cannot.
  const mark = cache.replace(/json$/, 'asked'),
    asked = () => existsSync(mark);
  const ask = () => {
    try {
      mkdirSync(dirname(mark), { recursive: true, mode: 0o700 });
      writeFileSync(mark, '', { mode: 0o600 });
      return true;
    } catch {
      return false;
    }
  };
  const keep = (r, seen) => {
    try {
      mkdirSync(dirname(cache), { recursive: true, mode: 0o700 });
      writeFileSync(
        cache,
        JSON.stringify({
          project: real(r.project),
          solution: r.solution && real(r.solution),
          profile: r.profile,
          uploads: r.uploads,
          own: r.own ?? kept?.own,
          uploaded: r.uploaded,
          url: r.url,
          ...seen,
        }),
        { mode: 0o600 },
      );
    } catch {}
  };
  return { out, source, file, copy, kept, raw, was, check, keep, asked, ask };
}
