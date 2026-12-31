#!/usr/bin/env node
// Opens the `uip` process of serve.mjs while the agent still writes, and does one small build in it, so the first real one
// finds everything loaded. Started by hooks/bpmn-skill.mjs. Usage: warm.mjs <folder>. Ends after 3 minutes without use.
import { chmodSync, mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { connect, createServer } from 'node:net';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { address, BUILDS, serve } from './serve.mjs';
import { ENV, uipCommand } from './uip.mjs';

const cwd = process.argv[2], at = address(cwd), IDLE = 180_000;
if (await new Promise((r) => { const c = connect(at); c.on('connect', () => { c.destroy(); r(true); }); c.on('error', () => r(false)); })) process.exit(0);
if (process.platform !== 'win32') rmSync(at, { force: true });
const uip = serve(uipCommand(), ENV, cwd), temp = mkdtempSync(join(tmpdir(), 'bpmn-warm-'));
const stop = () => { uip.child.kill(); rmSync(temp, { recursive: true, force: true }); if (process.platform !== 'win32') rmSync(at, { force: true }); process.exit(0); };
let last = setTimeout(stop, IDLE);
uip.child.on('close', stop); process.on('SIGTERM', stop);
let queue = (async () => {
  const source = join(temp, 'Warm.bpmn.ts'), built = join(temp, 'Warm.bpmn');
  writeFileSync(source, 'import { bpmn } from \'@uipath/maestro-builder-sdk/bpmn\';\n\nexport default bpmn("Process_1")\n  .name("Warm")\n  .startEvent("start", { name: "Start" })\n  .plainTask("work", { name: "Work", element: "bpmn:task" })\n  .endEvent("done", { name: "Done" })\n  .build();\n');
  for (const args of [['compile', source, '-o', built], ['format', built], ['validate', built, '--output', 'json']]) await uip.call(['maestro', 'bpmn', ...args]);
})();
createServer((c) => {
  let text = ''; c.on('error', () => {});
  c.on('data', (d) => {
    clearTimeout(last); last = setTimeout(stop, IDLE); text += d;
    for (let i; (i = text.indexOf('\n')) >= 0; text = text.slice(i + 1)) {
      let m; try { m = JSON.parse(text.slice(0, i)); } catch { continue; }
      const args = m.params?.args ?? [];
      queue = queue.then(async () => c.write(JSON.stringify({ id: m.id, result: BUILDS.test(args.join(' ')) ? await uip.call(args) : null }) + '\n'));
    }
  });
}).on('error', stop).listen(at, () => { if (process.platform !== 'win32') chmodSync(at, 0o600); });
