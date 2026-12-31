// One open `uip` process that does the build steps, since starting uip takes longer than a step. model.mjs opens its own,
// or uses the one warm.mjs opened when the request came in.
import { spawn } from 'node:child_process';
import { mkdirSync } from 'node:fs';
import { homedir } from 'node:os';
import { createHash } from 'node:crypto';
import { join, resolve } from 'node:path';

// The steps it does; everything else gets a process of its own. Creating the project runs beside it, so a run that is cut
// short has one to carry on from.
export const BUILDS = /^maestro bpmn (compile|format|validate|refresh|check)\b/;
// `check` needs only the source, so it runs beside the others, in a process of its own.
export const CHECKS = /^maestro bpmn check\b/;
// Where the warm one listens, per user and folder: compile reads the SDK and the recorded connections of the folder it is in.
export function address(cwd) {
  const id = createHash('sha256').update(resolve(cwd)).digest('hex').slice(0, 16);
  if (process.platform === 'win32') return `\\\\.\\pipe\\uipath-maestro-bpmn-${id}`;
  const dir = join(homedir(), '.cache', 'uipath-maestro-bpmn');
  mkdirSync(dir, { recursive: true, mode: 0o700 });
  return join(dir, `${id}.sock`);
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
