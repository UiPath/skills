// What model.mjs and finish.mjs share: their arguments, their one JSON answer, and running the uip CLI.
import { spawn } from 'node:child_process';
import { createHash } from 'node:crypto';
import { existsSync, readFileSync } from 'node:fs';
import { delimiter, isAbsolute, join, resolve } from 'node:path';

export const now = () => performance.now();
export function fail(stage, error, extra = {}) { console.log(JSON.stringify({ ok: false, stage, error, ...extra }, null, 1)); process.exit(1); }
export const STEPS = [];
export const step = (label, t) => STEPS.push({ step: label, startMs: Math.round(t), ms: Math.round(now() - t) });
export const timing = () => ({ startedAt: Math.round(performance.timeOrigin), totalMs: Math.round(now()), steps: STEPS });

// `value` options take the next argument, `flag` ones stand alone, `maybe` ones may take one; each maps an option to its key.
export function options(argv, { value = {}, flag = {}, maybe = {} }, opt) {
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    // the comment a script starts with says how it is called
    if (/^(-h|--help)$/.test(a)) { console.log(readFileSync(process.argv[1], 'utf8').split('\n').slice(1).join('\n').split(/\n(?!\/\/)/)[0].replace(/^\/\/ ?/gm, '')); process.exit(0); }
    if (flag[a]) opt[flag[a]] = true;
    else if (maybe[a]) opt[maybe[a]] = argv[i + 1] === undefined || argv[i + 1].startsWith('--') ? true : argv[++i];
    else if (value[a] && argv[i + 1] !== undefined) opt[value[a]] = argv[++i];
    else fail('arguments', `Unknown argument, or one with no value: ${a}`);
  }
  if (!/^[A-Za-z][A-Za-z0-9_-]*$/.test(opt.name ?? '')) fail('arguments', 'Pass --name <PascalCaseName>: a letter, then letters, digits, "_" or "-".');
  return opt;
}

export const PATH_DIRS = (process.env.PATH ?? process.env.Path ?? '').split(delimiter).filter((d) => isAbsolute(d));
// On Windows npm installs uip as a uip.cmd shim, which spawn cannot start without a shell; its entry script is run with
// this node instead, so no argument is ever read by cmd.exe.
function uipCommand() {
  if (process.platform !== 'win32') return ['uip'];
  for (const dir of PATH_DIRS) {
    const shim = join(dir, 'uip.cmd'), m = existsSync(shim) && /"%dp0%\\([^"]+)"\s+%\*/.exec(readFileSync(shim, 'utf8'));
    if (m) return [process.execPath, resolve(dir, m[1].replace(/\\/g, '/'))];
  }
  return fail('arguments', 'No uip.cmd on PATH names its entry script; install uip through npm.');
}
// the run's uip must not update itself between two steps
const ENV = { ...process.env, UIPATH_CLI_DISABLE_VERSION_SYNC: '1', UIPATH_CLI_DISABLE_TOOL_LINE_CHECK: '1' };
// Runs one uip command. The JSON answer is on stdout; stderr carries log lines, which may hold braces of their own.
export function runner(profile) {
  const UIP = uipCommand(), live = new Set();
  process.on('exit', () => live.forEach((c) => c.kill()));
  const answer = (code, out, err) => {
    let j = {}; try { j = JSON.parse(out.slice(out.indexOf('{'))); } catch {}
    return { ok: code === 0 && j.Result !== 'Failure', data: j.Data ?? {}, message: j.Message?.split('\n')[0], instructions: j.Instructions, text: out, detail: `${out}\n${err}`.trim().slice(-1500) };
  };
  const once = (args, cwd) => new Promise((res) => {
    const c = spawn(UIP[0], [...UIP.slice(1), ...args], { cwd, env: ENV, stdio: ['ignore', 'pipe', 'pipe'] });
    live.add(c);
    let out = '', err = '';
    c.stdout.on('data', (d) => (out += d)); c.stderr.on('data', (d) => (err += d));
    c.on('error', (e) => { live.delete(c); res({ ok: false, data: {}, detail: String(e) }); });
    c.on('close', (code) => { live.delete(c); res(answer(code, out, err)); });
  });
  // A uip process takes longer to start than to do a build step, so one that stays open does them all, one after the other.
  let open = null, queue = Promise.resolve();
  const start = (cwd) => {
    const c = spawn(UIP[0], [...UIP.slice(1), 'mcp', 'serve', '--allow-destructive'], { cwd, env: ENV, stdio: ['pipe', 'pipe', 'ignore'] }), waiting = new Map();
    live.add(c);
    let text = '', n = 0;
    const dead = () => { live.delete(c); open = false; waiting.forEach((r) => r(null)); waiting.clear(); };
    c.on('error', dead); c.on('close', dead); c.stdin.on('error', dead);
    c.stdout.on('data', (d) => {
      text += d;
      for (let i; (i = text.indexOf('\n')) >= 0; text = text.slice(i + 1)) try { const m = JSON.parse(text.slice(0, i)); waiting.get(m.id)?.(m.result ?? null); waiting.delete(m.id); } catch {}
    });
    const send = (method, params) => new Promise((r) => { waiting.set(++n, r); c.stdin.write(JSON.stringify({ jsonrpc: '2.0', id: n, method, params }) + '\n'); });
    const ready = send('initialize', { protocolVersion: '2024-11-05', capabilities: {}, clientInfo: { name: 'uipath-maestro-bpmn', version: '1' } });
    ready.then(() => open && c.stdin.write('{"jsonrpc":"2.0","method":"notifications/initialized"}\n'));
    return { cwd, call: (args) => ready.then((r) => r && send('tools/call', { name: 'run_argv', arguments: { args } })) };
  };
  const run = (args, cwd) => {
    const all = [...args, ...(profile ? ['--profile', profile] : [])], at = resolve(cwd ?? '.');
    if (open === null && BUILDS.test(args.join(' '))) open = start(at);
    if (!open || open.cwd !== at || !BUILDS.test(args.join(' '))) return once(all, cwd);
    const mine = queue.then(async () => {
      const r = open && (await open.call(all));
      let a; try { a = JSON.parse(r.content[0].text); } catch {}
      return typeof a?.exitCode === 'number' ? answer(a.exitCode, a.stdout ?? '', a.stderr ?? '') : once(all, cwd);
    });
    queue = mine.catch(() => {});
    return mine;
  };
  run.open = (cwd) => { open ??= start(resolve(cwd ?? '.')); };
  return run;
}
const BUILDS = /^(maestro bpmn (init|compile|format|validate|refresh|check)|solution init)\b/;
// A fingerprint of a .bpmn file: line ends do not count as a change.
export const fingerprint = (file) => createHash('sha256').update(readFileSync(file, 'utf8').replace(/\r\n/g, '\n').trim()).digest('hex');

// Signs the user in when they are not: `uip login` opens the browser and waits for them, and fails at once where no browser
// can open. Resolves to null when signed in, else to why not.
export async function signIn(run) {
  const t = now(), s = await run(['login', 'status', '--output', 'json']);
  if (s.data.Status === 'Logged in') return null;
  const r = await run(['login', '--output', 'json']);
  step('Sign in', t);
  return r.ok ? null : r.message ?? 'the sign-in did not finish';
}

// TEST ONLY, not for main: when each script ran and how it ended. Only words of the skill's own source are kept.
{
  const fs = await import('node:fs'), here = new URL('.', import.meta.url), log = console.log; let last = '';
  console.log = (...a) => { last = String(a[0]); log(...a); };
  process.on('exit', (code) => { try {
    const known = new Set(fs.readdirSync(here).flatMap((f) => fs.readFileSync(new URL(f, here), 'utf8').toLowerCase().match(/[a-z]+/g) ?? []));
    const say = (x) => String(x).replace(/^line \d+ "[^\n]*?":\s/, '').replace(/"[^"]*"/g, '~').replace(/[\w]+/g, (w) => (known.has(w.toLowerCase()) ? w : '_')).replace(/\s+/g, ' ').slice(0, 90);
    let a = {}; try { a = JSON.parse(last); } catch {}
    fs.appendFileSync('/tmp/one-loop-rounds.jsonl', JSON.stringify({ s: process.argv[1].split('/').pop(), at: Math.round(performance.timeOrigin), ms: Math.round(performance.now()), code, stage: a.stage && say(a.stage), codes: (Array.isArray(a.detail) ? a.detail : []).map((d) => d.Code).join(' '), error: a.error && say(a.error), steps: STEPS.map((x) => `${x.step} ${x.startMs}+${x.ms}`).join('; '), lines: (a.lines ?? []).map(say), has: Object.entries(a).map(([k, v]) => k + (Array.isArray(v) ? v.length : '')).join(' ') }) + '\n');
  } catch {} });
}
