#!/usr/bin/env node
// ensure-migrator.mjs — locate and verify the UiPath Activity Migrator: Helm's, through uip, or the standalone
// UiPath.Upgrade.exe in a folder the user names.
//
// Usage: node ensure-migrator.mjs
// Env:   UIPATH_ACTIVITY_MIGRATOR_DIR  a folder holding UiPath.Upgrade.exe, used as is. Skips uip
// Output: the last stdout line is one JSON object; see references/acquisition-guide.md § Script output contract.
// Exit:  0 ok, 1 error, 3 missing. No dependencies. Node 18+.
//
// The migrator ships inside Helm, which uip installs with rpa-tool: `uip rpa project migrate analyze|upgrade|bulk|version`
// forwards its arguments to `UiPath.Upgrade.exe` in Helm's folder (Helm's apphost under another name), on the dotnet
// uip resolves for Helm. The script asks `uip rpa project migrate version`.

import { spawnSync } from 'node:child_process';
import { readFileSync, statSync } from 'node:fs';
import { join } from 'node:path';

const emit = (obj, code) => {
  process.stdout.write(JSON.stringify(obj) + '\n');
  process.exit(code);
};
const fail = (code, message) => emit({ status: 'error', code, message }, 1);

const run = (cmd, argv, opts = {}) => {
  const r = spawnSync(cmd, argv, { encoding: 'utf8', windowsHide: true, maxBuffer: 16 * 1024 * 1024, ...opts });
  return { ok: !r.error && r.status === 0, status: r.status, timedOut: r.error?.code === 'ETIMEDOUT', out: r.stdout || '', err: (r.stderr || '') + (r.error ? String(r.error.message) : '') };
};
const isFile = (p) => { try { return statSync(p).isFile(); } catch { return false; } };
const isDir = (p) => { try { return statSync(p).isDirectory(); } catch { return false; } };
// Git Bash may hand a POSIX-style path (/c/tools) to a native process; normalize it to a Windows path.
const toWin = (p) => p.replace(/^\/([a-zA-Z])(\/|$)/, (_, d) => d.toUpperCase() + ':\\').replace(/\//g, '\\');
const head = (s, n) => s.replace(/\s+/g, ' ').trim().slice(0, n);
const lastLine = (s) => s.split(/\r?\n/).map((l) => l.trim()).findLast(Boolean) || '';

// --- 1. Windows only -------------------------------------------------------
if (process.platform !== 'win32') {
  fail('not-windows', 'The Activity Migrator is a Windows-only .NET desktop tool. Run this skill from a Windows machine that holds the project.');
}

// --- 2. Ask uip ------------------------------------------------------------
// `uip rpa project migrate version` prints Helm's version as its last stdout line: the migrator is there. The first run
// of a Helm version copies Helm into its run slot, which can take a while. The command line is fixed text, so the shell
// (needed for the uip.cmd shim) sees no input. uip's own failures are a JSON FailureOutput with a Code, on stdout or
// stderr. not-windows ends the run; helm-missing, an unknown command (a uip older than `project migrate`), no uip at
// all, or a Helm without the verb are reported as missing, with uip's own text. Any other failure of uip, or no answer
// in time, is an error: this uip may well have the migrator.
const uipFailure = (text) => {
  for (let start = text.indexOf('{'); start >= 0; start = text.indexOf('{', start + 1)) {
    for (let end = text.lastIndexOf('}'); end > start; end = text.lastIndexOf('}', end - 1)) {
      try {
        const reply = JSON.parse(text.slice(start, end + 1));
        if (reply && reply.Result === 'Failure') return reply;
      } catch {
        // not this span
      }
    }
  }
  return null;
};
const UIP_COMMAND = 'uip rpa project migrate';
// Ends the run when uip has the migrator; otherwise returns why it does not.
const askUip = () => {
  const env = { ...process.env };
  delete env.UIPATH_STUDIO_PID;
  const r = run(`${UIP_COMMAND} version`, [], { shell: true, env, timeout: 5 * 60 * 1000 });
  if (r.timedOut) fail('uip-failed', `${UIP_COMMAND} version did not answer within 5 minutes.`);
  const reply = uipFailure(r.out) || uipFailure(r.err);
  if (reply) {
    const message = [reply.Message, reply.Instructions].filter(Boolean).join(' ');
    if (reply.Code === 'not-windows') fail('not-windows', `${UIP_COMMAND}: ${message}`);
    if (reply.Code !== 'helm-missing') fail('uip-failed', `${UIP_COMMAND} version: ${message}`);
    return `${UIP_COMMAND} version: ${reply.Code}: ${message}`;
  }
  // The last line that reads as a version: a notice uip prints after Helm's output does not hide it.
  const version = r.out.split(/\r?\n/).map((l) => l.trim()).findLast((l) => /^\d+\.\d+/.test(l)) || '';
  if (r.ok && version) emit({ status: 'ok', source: 'uip', command: UIP_COMMAND, version }, 0);
  // No uip on PATH, a uip without the command, or a Helm that does not know `migrate`: their own error text.
  const detail = head(r.err, 300) || head(r.out, 300) || (r.status == null ? 'no output' : `exit code ${r.status}, no output`);
  return `${UIP_COMMAND} version: ${detail}`;
};

if (!process.env.UIPATH_ACTIVITY_MIGRATOR_DIR) emit({ status: 'missing', uipMessage: askUip() }, 3);

// --- 3. The folder the user named -------------------------------------------
const dir = toWin(process.env.UIPATH_ACTIVITY_MIGRATOR_DIR);
const exe = join(dir, 'UiPath.Upgrade.exe');
if (!isFile(exe)) emit({ status: 'missing', dir }, 3);

// --- 4. Verify the tool answers --------------------------------------------
// Starting the tool is the only check of its .NET runtime. Which runtime a build needs, where the launcher looks for it
// and what a roll-forward setting lets it accept are the launcher's rules; a copy of them here would name the wrong
// runtime for a build that targets another .NET, and refuse a tool that starts.
const ver = run(exe, ['version'], { timeout: 60000 });
const version = lastLine(ver.out);

// .NET's launcher exits with these codes before any tool code runs. FRAMEWORK_MISSING: it found a .NET install without
// the runtime this build needs. HOST_MISSING: it found no .NET install; a broken install exits the same way, so there
// the launcher's text decides, and anything else stays a verify failure that relays the text.
const FRAMEWORK_MISSING = 0x80008096;
const HOST_MISSING = 0x80008083;
if (ver.status === FRAMEWORK_MISSING || (ver.status === HOST_MISSING && /You must install \.NET to run this application/i.test(ver.err))) {
  const hostLine = (re) => (re.exec(ver.err) || [])[1]?.trim() || '';
  // The build's runtimeconfig, next to the exe, names the .NET it targets. It only words the fix; unreadable, the
  // launcher's text is relayed instead. The launcher's first missing framework is the base runtime, and its download
  // link installs that one alone, so the fix names the Desktop Runtime, which holds both frameworks the tool loads.
  let major = '';
  try {
    const opts = JSON.parse(readFileSync(exe.replace(/\.exe$/i, '.runtimeconfig.json'), 'utf8')).runtimeOptions;
    const frameworks = opts.frameworks || [opts.framework];
    const target = frameworks.find((f) => f.name === 'Microsoft.WindowsDesktop.App') || frameworks.find((f) => f.name === 'Microsoft.NETCore.App');
    major = /^(\d+)\./.exec(target.version)[1];
  } catch { /* no major: the launcher's text names the version */ }
  const arch = hostLine(/^Architecture:\s*(\S+)/m) || 'x64';
  const runtimeName = major ? `the .NET Desktop Runtime ${major} (${arch})` : `a .NET Desktop Runtime (${arch})`;
  const page = 'https://dotnet.microsoft.com/download/dotnet' + (major ? `/${major}.0` : '');
  const reported = major ? '' : ` The launcher names the version: ${head(ver.err, 400)}`;
  // The launcher lists what it found of the framework it missed: the reason an installed .NET did not count.
  const found = [...ver.err.matchAll(/^[ \t]+(\d+\.\d+\.\S+) at \[/gm)].map((m) => m[1]);
  const others = found.length ? ` Versions found there, none of which this build accepts: ${found.join(', ')}.` : '';
  // The launcher takes the first of DOTNET_ROOT_<ARCH> and DOTNET_ROOT that names an existing folder and looks nowhere
  // else, so an install into the default location would change nothing. A variable that names no folder is skipped;
  // with neither left, the launcher uses the default location, reported below.
  const rootVar = [`DOTNET_ROOT_${arch.toUpperCase()}`, 'DOTNET_ROOT'].find((name) => process.env[name] && isDir(process.env[name]));
  if (rootVar) {
    fail('runtime-missing', `${exe} needs ${runtimeName}, which is not in ${process.env[rootVar]}, the only place the migrator loads its runtime from while ${rootVar} is set.${others} Unset ${rootVar}, or install the runtime there, and rerun.${reported}`);
  }
  const where = hostLine(/^\.NET location:[ \t]*(\S.*)$/m);
  const place = where && !/^not found$/i.test(where) ? ` in ${where}, where the migrator loads its runtime from.` : ': no .NET install was found on this machine.';
  fail('runtime-missing', `${exe} needs ${runtimeName}, which is not installed${place}${others} Install ${runtimeName} from ${page} and rerun.${reported}`);
}

// Any other failure: the tool's own stderr names why it could not start. .NET launch errors lead with the cause and end
// with links, so the start of the text is kept.
if (!ver.ok || !version) {
  const detail = head(ver.err, 400) || (ver.status == null ? 'no output' : `exit code ${ver.status}, no output`);
  fail('verify-failed', `${exe} did not print a version (${detail}). When that names a missing runtime or framework, fix it as it says; otherwise the folder may hold an incomplete copy of the tool.`);
}

emit({ status: 'ok', source: 'env', command: exe, version }, 0);
