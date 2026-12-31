#!/usr/bin/env node
// Opens the `uip` process of serve.mjs while the agent still writes, and does one small build in it, so the first real one
// finds everything loaded. Started by hooks/bpmn-skill.mjs. Ends after 3 minutes without use.
import { chmodSync, mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { createServer } from 'node:net';
import { join } from 'node:path';
import { BUILDS, CHECKS, greet, home, known, nonce, proof, publish, same, serve } from './serve.mjs';
import { ENV, uipCommand } from './uip.mjs';

const cwd = home(), IDLE = 180_000, there = known();
if (there && await greet(there)) process.exit(0);
const mine = publish();
const uip = serve(uipCommand(), ENV, cwd), checker = serve(uipCommand(), ENV, cwd), temp = mkdtempSync(join(cwd, 'build-'));
const stop = () => { uip.child.kill(); checker.child.kill(); rmSync(temp, { recursive: true, force: true }); mine.close(); process.exit(0); };
let last = setTimeout(stop, IDLE);
uip.child.on('close', stop); checker.child.on('close', stop); process.on('SIGTERM', stop);
{
  const source = join(temp, 'Warm.bpmn.ts'), built = join(temp, 'Warm.bpmn');
  writeFileSync(source, 'import { bpmn } from \'@uipath/maestro-builder-sdk/bpmn\';\n\nexport default bpmn("Process_1")\n  .name("Warm")\n  .startEvent("start", { name: "Start" })\n  .plainTask("work", { name: "Work", element: "bpmn:task" })\n  .endEvent("done", { name: "Done" })\n  .build();\n');
  for (const args of [['compile', source, '-o', built], ['format', built], ['validate', built, '--output', 'json']]) uip.call(['maestro', 'bpmn', ...args]);
  checker.call(['maestro', 'bpmn', 'check', source, '--source']);
}
createServer((c) => {
  let text = '', expected = null; c.on('error', () => {});
  c.on('data', (d) => {
    clearTimeout(last); last = setTimeout(stop, IDLE); text += d;
    for (let i; (i = text.indexOf('\n')) >= 0; text = text.slice(i + 1)) {
      let m; try { m = JSON.parse(text.slice(0, i)); } catch { continue; }
      if (m.method === 'hello' && !expected && typeof m.params?.nonce === 'string') {
        const ours = nonce(); expected = proof('client', mine, ours, m.params.nonce);
        c.write(JSON.stringify({ id: m.id, result: { nonce: ours, proof: proof('server', mine, m.params.nonce, ours) } }) + '\n'); continue;
      }
      if (!expected || !same(m.params?.proof, expected)) return c.destroy();
      const args = m.params.args ?? [], command = args.join(' ');
      Promise.resolve(CHECKS.test(command) ? checker.call(args) : BUILDS.test(command) ? uip.call(args) : null).then((result) => c.destroyed || c.write(JSON.stringify({ id: m.id, result }) + '\n'));
    }
  });
}).on('error', stop).listen(mine.at, () => { if (process.platform !== 'win32') chmodSync(mine.at, 0o600); mine.open(); });
