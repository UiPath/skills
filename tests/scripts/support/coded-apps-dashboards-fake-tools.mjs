// Shared test support (not a test file): fake `npm`, `npx` and `uip` executables that
// are put first on PATH so the dashboard scripts never reach the network, a real
// install, or Orchestrator, plus a fake project-local `node_modules/typescript/bin/tsc`
// (written by the fake npm and by writeFakeTsc). `npx` only logs: nothing should call it.
// Behaviour is steered through environment variables:
//
//   FAKE_LOG            file every invocation is appended to ("tool arg arg ...")
//   FAKE_NPM_FAIL       comma list of install kinds that fail: ci-offline, ci, install
//   FAKE_SDK_VERSION    version the fake npm writes for @uipath/uipath-typescript (default 1.5.1)
//   FAKE_METRICS_FAIL   set → `tsc -p tsconfig.metrics.json` fails with a metrics error
//   FAKE_TSC_FAIL       set → `tsc --noEmit` fails
//   FAKE_UIP_RESPONSES  JSON file mapping "uip args without --output json" → response JSON
//                       (a response of {"__fail": true} makes that call exit 1)

import { mkdtempSync, mkdirSync, writeFileSync, readFileSync, existsSync, chmodSync } from 'node:fs'
import { join, delimiter } from 'node:path'
import { tmpdir } from 'node:os'

const FAKE_JS = `
const fs = require('fs'), path = require('path')
const [tool, ...args] = process.argv.slice(2)
if (process.env.FAKE_LOG) fs.appendFileSync(process.env.FAKE_LOG, [tool, ...args].join(' ') + '\\n')
if (tool === 'npm') {
  const kind = args[0] === 'install' ? 'install' : (args.includes('--prefer-offline') ? 'ci-offline' : 'ci')
  if ((process.env.FAKE_NPM_FAIL || '').split(',').includes(kind)) { process.stderr.write('npm ERR! ' + kind + ' failed\\n'); process.exit(1) }
  const nm = path.join(process.cwd(), 'node_modules')
  fs.mkdirSync(path.join(nm, '@uipath', 'uipath-typescript'), { recursive: true })
  fs.writeFileSync(path.join(nm, '.package-lock.json'), '{}')
  fs.writeFileSync(path.join(nm, '@uipath', 'uipath-typescript', 'package.json'), JSON.stringify({ version: process.env.FAKE_SDK_VERSION || '1.5.1' }))
  writeFakeTsc(__filename, nm)
} else if (tool === 'tsc') {
  if (args[0] === '-p' && process.env.FAKE_METRICS_FAIL) {
    process.stdout.write('src/metrics/orders-table.ts(1,1): error TS2322: bad metric\\n'); process.exit(2)
  }
  if (args[0] === '--noEmit' && process.env.FAKE_TSC_FAIL) {
    process.stdout.write('src/App.tsx(1,1): error TS2304: boom\\n'); process.exit(2)
  }
} else if (tool === 'uip') {
  const rest = args.slice(0, -2)
  const responses = JSON.parse(fs.readFileSync(process.env.FAKE_UIP_RESPONSES, 'utf8'))
  const key = rest.join(' ')
  if (!(key in responses) || (responses[key] && responses[key].__fail)) { process.stderr.write('fake uip: no response for ' + key + '\\n'); process.exit(1) }
  process.stdout.write(JSON.stringify(responses[key]))
}
function writeFakeTsc(fakeJs, nm) {
  // Own package.json keeps the CommonJS stub working under a "type": "module" project.
  fs.mkdirSync(path.join(nm, 'typescript', 'bin'), { recursive: true })
  fs.writeFileSync(path.join(nm, 'typescript', 'package.json'), '{}')
  fs.writeFileSync(path.join(nm, 'typescript', 'bin', 'tsc'), 'process.argv.splice(2, 0, "tsc"); require(' + JSON.stringify(fakeJs) + ')\\n')
}

`

/** Create a directory holding fake npm/npx/uip launchers. Returns its path. */
export function installFakeTools() {
  const dir = mkdtempSync(join(tmpdir(), 'fk-'))
  writeFileSync(join(dir, 'fake.js'), FAKE_JS)
  for (const tool of ['npm', 'npx', 'uip']) {
    const sh = join(dir, tool)
    writeFileSync(sh, `#!/bin/sh\nexec "${process.execPath}" "${join(dir, 'fake.js')}" ${tool} "$@"\n`)
    chmodSync(sh, 0o755)
    writeFileSync(join(dir, `${tool}.cmd`), `@"${process.execPath}" "${join(dir, 'fake.js')}" ${tool} %*\r\n`)
  }
  return dir
}

/** Write a fake <nodeModulesDir>/typescript/bin/tsc (same stub the fake npm writes). */
export function writeFakeTsc(fakeDir, nodeModulesDir) {
  mkdirSync(join(nodeModulesDir, 'typescript', 'bin'), { recursive: true })
  writeFileSync(join(nodeModulesDir, 'typescript', 'package.json'), '{}')
  writeFileSync(join(nodeModulesDir, 'typescript', 'bin', 'tsc'), `process.argv.splice(2, 0, "tsc"); require(${JSON.stringify(join(fakeDir, 'fake.js'))})\n`)
}

const pathKey = Object.keys(process.env).find(k => k.toLowerCase() === 'path') ?? 'PATH'

/** An env for a child process that resolves npm/npx/uip to the fakes. */
export function fakeEnv(fakeDir, extra) {
  const env = { ...process.env, [pathKey]: fakeDir + delimiter + process.env[pathKey], ...extra }
  delete env.NODE_TEST_CONTEXT
  return env
}

/** Lines the fakes recorded (one per invocation). */
export function readFakeLog(logFile) {
  return existsSync(logFile) ? readFileSync(logFile, 'utf8').split('\n').filter(Boolean) : []
}

export { pathKey }
