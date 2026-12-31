// One open `uip` process that does the build steps, since starting uip takes longer than a step. model.mjs opens its own,
// or uses the one warm.mjs opened when the request came in.
import { spawn } from 'node:child_process';
import { existsSync, mkdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { homedir } from 'node:os';
import { createHmac, randomBytes, timingSafeEqual } from 'node:crypto';
import { connect } from 'node:net';
import { dirname, join, resolve } from 'node:path';

// The steps it does; everything else gets a process of its own. Creating the project runs beside it, so a run that is cut
// short has one to carry on from.
export const BUILDS = /^maestro bpmn (compile|format|validate|refresh|check)\b/;
// `check` needs only the source, so it runs beside the others, in a process of its own.
export const CHECKS = /^maestro bpmn check\b/;
// The warm one runs in an empty folder of its own, since it starts before the user has allowed anything: nothing in their
// folder is read or run by it. It listens there, for this user only.
const HOME = join(homedir(), '.cache', 'uipath-maestro-bpmn', 'warm');
export function home() { mkdirSync(HOME, { recursive: true, mode: 0o700 }); return HOME; }
// Its address and key are random and kept in that private folder. Each side proves that it holds the key and neither sends
// it, so another user can't give it commands, or take over the address of one that ended.
const NOTE = () => join(home(), 'warm.json');
export function publish() {
  const key = randomBytes(16).toString('hex'), name = randomBytes(16).toString('hex');
  const at = process.platform === 'win32' ? `\\\\.\\pipe\\${name}` : join(home(), `${name.slice(0, 12)}.sock`);
  return { at, key, open: () => writeFileSync(NOTE(), JSON.stringify({ at, key, pid: process.pid }), { mode: 0o600 }), close: () => { if (known()?.at === at) rmSync(NOTE(), { force: true }); if (process.platform !== 'win32') rmSync(at, { force: true }); } };
}
export function known() { try { return JSON.parse(readFileSync(NOTE(), 'utf8')); } catch { return null; } }
export const nonce = () => randomBytes(16).toString('hex');
export const proof = (who, { at, key }, theirs, ours) => createHmac('sha256', key).update(JSON.stringify([who, at, theirs, ours])).digest('hex');
export const same = (a, b) => { const x = Buffer.from(String(a)), y = Buffer.from(b); return x.length === y.length && timingSafeEqual(x, y); };
// Connects to it and resolves to { socket, line, proof }, or to null, with its note removed, when it doesn't answer as itself.
export function greet(there) {
  return new Promise((done) => {
    const socket = connect(there.at), line = lines(socket, socket), mine = nonce();
    const no = () => { clearTimeout(late); socket.destroy(); if (known()?.at === there.at) rmSync(NOTE(), { force: true }); done(null); };
    const late = setTimeout(no, 1000);
    line.ask('hello', { nonce: mine }).then((r) => {
      if (typeof r?.nonce !== 'string' || !same(r.proof, proof('server', there, mine, r.nonce))) return no();
      clearTimeout(late); done({ socket, line, proof: proof('client', there, r.nonce, mine) });
    });
  });
}
// A folder with its own SDK, or with connections recorded for it, needs a uip process that runs in it.
export function plain(cwd) {
  for (let d = resolve(cwd); ; d = dirname(d)) {
    if (existsSync(join(d, 'node_modules', '@uipath')) || existsSync(join(d, '.flow-sdk'))) return false;
    if (d === dirname(d)) return true;
  }
}
// Lines of JSON, one answer per id, over whatever carries them.
export function lines(from, to) {
  const waiting = new Map(); let text = '', n = 0, over = false;
  const dead = () => { over = true; waiting.forEach((r) => r(null)); waiting.clear(); };
  for (const s of [from, to]) { s.on('error', dead); s.on('close', dead); }
  from.on('data', (d) => {
    text += d;
    for (let i; (i = text.indexOf('\n')) >= 0; text = text.slice(i + 1)) try { const m = JSON.parse(text.slice(0, i)); waiting.get(m.id)?.(m.result ?? null); waiting.delete(m.id); } catch {}
  });
  return { say: (m) => over || to.write(JSON.stringify(m) + '\n'), ask: (method, params) => (over ? Promise.resolve(null) : new Promise((r) => { waiting.set(++n, r); to.write(JSON.stringify({ jsonrpc: '2.0', id: n, method, params }) + '\n'); })), over: () => over };
}
// Resolves each call to { exitCode, stdout, stderr }, or to null when the process cannot be used.
export function serve(command, env, cwd) {
  const child = spawn(command[0], [...command.slice(1), 'mcp', 'serve', '--allow-destructive'], { cwd, env, stdio: ['pipe', 'pipe', 'ignore'] });
  const line = lines(child.stdout, child.stdin); child.on('error', () => child.stdin.destroy());
  const ready = line.ask('initialize', { protocolVersion: '2024-11-05', capabilities: {}, clientInfo: { name: 'uipath-maestro-bpmn', version: '1' } }).then((r) => { if (r) line.say({ jsonrpc: '2.0', method: 'notifications/initialized' }); return !!r; });
  let queue = Promise.resolve(); // one command at a time: they share the process
  return { child, over: line.over, call: (args) => (queue = queue.then(() => one(args))) };
  async function one(args) { const r = (await ready) && (await line.ask('tools/call', { name: 'run_argv', arguments: { args } })); try { const a = JSON.parse(r.content[0].text); return typeof a.exitCode === 'number' ? a : null; } catch { return null; }
  }
}
