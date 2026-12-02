#!/usr/bin/env node
// ensure-migrator.mjs — locate and verify the UiPath Activity Migrator (UiPath.Upgrade.exe); install it only when asked.
//
// Usage: node ensure-migrator.mjs [--install] [--force]
//   (no flag)  locate a cached tool, verify it, and report whether UiPath published a newer archive; never download.
//              Exit 3 with status "missing" when nothing is cached: the caller asks the user before installing.
//   --install  download and extract when nothing is cached; replace the cache when the archive changed
//   --force    re-download and re-extract even when cached (implies --install)
// Env:   UIPATH_ACTIVITY_MIGRATOR_DIR      install/cache root (default %LOCALAPPDATA%\UiPath\ActivityMigrator)
//        UIPATH_ACTIVITY_MIGRATOR_URL      archive URL (default https://download.uipath.com/upgrade/UiPath.Upgrade.Cli.zip)
//        UIPATH_ACTIVITY_MIGRATOR_OFFLINE  set to 1 to never touch the network; wins over --install and --force
//        UIPATH_TELEMETRY_DISABLED         read only: a value other than true/false that crashes the tool is reported
// Output: the last stdout line is one JSON object; see references/acquisition-guide.md § Script output contract.
// Exit:  0 ok, 1 error, 3 missing. No dependencies. Node 18+.
//
// Node runs the whole flow, so one command works from bash and from PowerShell. Network and archive work is delegated
// to the Windows tools that already handle proxies and zips: curl (HTTPS_PROXY), then PowerShell's WebClient as a
// -Command (system proxy).

import { spawnSync } from 'node:child_process';
import { existsSync, mkdirSync, readdirSync, readFileSync, renameSync, rmSync, statSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';

const DEFAULT_URL = 'https://download.uipath.com/upgrade/UiPath.Upgrade.Cli.zip';
const ARCHIVE_URL = process.env.UIPATH_ACTIVITY_MIGRATOR_URL || DEFAULT_URL;
const OFFLINE = process.env.UIPATH_ACTIVITY_MIGRATOR_OFFLINE === '1';
const args = process.argv.slice(2);
// Downloading an executable is opt-in: the flag comes from a caller that holds the user's consent. Offline wins over
// it; nothing else makes the script touch the archive.
const FORCE = args.includes('--force') && !OFFLINE;
const INSTALL = !OFFLINE && (FORCE || args.includes('--install'));

const emit = (obj, code) => {
  process.stdout.write(JSON.stringify(obj) + '\n');
  process.exit(code);
};
const fail = (code, message) => emit({ status: 'error', code, message }, 1);

const run = (cmd, argv, opts = {}) => {
  const r = spawnSync(cmd, argv, { encoding: 'utf8', windowsHide: true, maxBuffer: 16 * 1024 * 1024, ...opts });
  return { ok: !r.error && r.status === 0, status: r.status, missing: r.error?.code === 'ENOENT', out: r.stdout || '', err: (r.stderr || '') + (r.error ? String(r.error.message) : '') };
};
// Stop makes a failing cmdlet a non-zero exit; without it -Command exits 0 after Expand-Archive fails and rolls back.
// The child gets no PSModulePath and builds its own: the one a PowerShell 7 session hands down lists PowerShell 7's
// modules first, and Windows PowerShell cannot load the Microsoft.PowerShell.Security it finds there, the module of
// Get-AuthenticodeSignature.
const ownModulePath = Object.fromEntries(Object.entries(process.env).filter(([name]) => name.toLowerCase() !== 'psmodulepath'));
const powershell = (command, opts) =>
  run('powershell.exe', ['-NoProfile', '-NonInteractive', '-Command', "$ErrorActionPreference='Stop'; $ProgressPreference='SilentlyContinue'; " + command], { env: ownModulePath, ...opts });
const psq = (s) => "'" + String(s).replace(/'/g, "''") + "'";
// Windows curl reads only HTTPS_PROXY; these give PowerShell requests the system proxy with Windows integrated
// authentication.
const PS_TLS = '[Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12; ';
const psProxy = (v) => `${v}.Proxy = [System.Net.WebRequest]::DefaultWebProxy; if ($null -ne ${v}.Proxy) { ${v}.Proxy.Credentials = [System.Net.CredentialCache]::DefaultNetworkCredentials }; `;
const isFile = (p) => { try { return statSync(p).isFile(); } catch { return false; } };
const isDir = (p) => { try { return statSync(p).isDirectory(); } catch { return false; } };
const isEmptyDir = (p) => { try { return readdirSync(p).length === 0; } catch { return false; } };
// A build, whole or damaged: the exe, or the Extensions folder next to another of the tool's own files.
const holdsBuild = (p) => { try { return isFile(join(p, 'UiPath.Upgrade.exe')) || (isDir(join(p, 'Extensions')) && readdirSync(p).some((name) => name.toLowerCase().startsWith('uipath.upgrade.'))); } catch { return false; } };
// A delete that fails, on a file another program holds open, leaves the file and lets the run reach its result line.
// True when nothing is left at the path.
const remove = (p, recursive = false) => { try { rmSync(p, { recursive, force: true }); } catch { /* left in place */ } return !existsSync(p); };
// Git Bash may hand a POSIX-style path (/c/tools) to a native process; normalize it to a Windows path.
const toWin = (p) => p.replace(/^\/([a-zA-Z])(\/|$)/, (_, d) => d.toUpperCase() + ':\\').replace(/\//g, '\\');
const lastModified = (headerText) => {
  let v = '';
  for (const line of headerText.split(/\r?\n/)) {
    const m = /^last-modified:\s*(.*)$/i.exec(line);
    if (m) v = m[1].trim();
  }
  return v;
};
const tail = (s, n) => s.replace(/[\r\n]+/g, ' ').trim().slice(-n);
const head = (s, n) => s.replace(/\s+/g, ' ').trim().slice(0, n);

// --- 1. Windows only -------------------------------------------------------
if (process.platform !== 'win32') {
  fail('not-windows', 'The Activity Migrator is a Windows-only .NET 8 desktop tool. Run this skill from a Windows machine that holds the project.');
}

// --- 2. Resolve install root and any existing exe --------------------------
let source = '';
let root;
if (process.env.UIPATH_ACTIVITY_MIGRATOR_DIR) {
  root = toWin(process.env.UIPATH_ACTIVITY_MIGRATOR_DIR);
  source = 'env';
} else {
  if (!process.env.LOCALAPPDATA) fail('verify-failed', 'LOCALAPPDATA is not set. Set UIPATH_ACTIVITY_MIGRATOR_DIR to an install folder.');
  root = join(process.env.LOCALAPPDATA, 'UiPath', 'ActivityMigrator');
}
const current = join(root, 'current');
const stamp = join(root, '.last-modified');
let exe = '';
if (isFile(join(root, 'UiPath.Upgrade.exe'))) exe = join(root, 'UiPath.Upgrade.exe');
else if (isFile(join(current, 'UiPath.Upgrade.exe'))) exe = join(current, 'UiPath.Upgrade.exe');
if (!source) source = 'cached';

if (!exe && OFFLINE) {
  fail('offline-missing', `UIPATH_ACTIVITY_MIGRATOR_OFFLINE=1 and no tool found under ${root}. Place the extracted archive there; see references/acquisition-guide.md § Manual placement.`);
}
// Nothing cached and nobody consented to a download: report, so the caller can ask the user.
if (!exe && !INSTALL) emit({ status: 'missing', dir: root, url: ARCHIVE_URL }, 3);

// --- 3. Decide whether to download ----------------------------------------
let needDownload = !exe || FORCE;
let isUpdate = false;
let updateAvailable = false;
if (!needDownload && source !== 'env' && !OFFLINE) {
  const head = run('curl', ['-sSIL', '--max-time', '20', ARCHIVE_URL], { timeout: 30000 });
  let remoteLm = head.ok ? lastModified(head.out) : '';
  // Behind a system proxy curl's HEAD fails every time; without this retry the cache would never update and nothing would say so.
  if (!remoteLm) {
    const psHead = powershell(
      `try { ${PS_TLS}$r = [System.Net.WebRequest]::Create(${psq(ARCHIVE_URL)}); $r.Method = 'HEAD'; $r.Timeout = 20000; ${psProxy('$r')}` +
      "$resp = $r.GetResponse(); $lm = $resp.Headers['Last-Modified']; $resp.Close(); if ($lm) { [Console]::Out.Write(([string]$lm).Trim()) } } catch { exit 1 }",
      { timeout: 40000 },
    );
    if (psHead.ok) remoteLm = psHead.out.trim();
  }
  // A stamp written by hand may carry a UTF-8 BOM; strip it or every run looks like an update.
  const localLm = existsSync(stamp) ? readFileSync(stamp, 'utf8').replace(/^\uFEFF/, '').replace(/[\r\n]/g, '').trim() : '';
  // A changed archive is replaced only on an install run; a plain run reports it and keeps the cached tool.
  if (remoteLm && localLm && remoteLm !== localLm) {
    if (INSTALL) {
      needDownload = true;
      isUpdate = true;
    } else {
      updateAvailable = true;
    }
  }
  if (remoteLm && !localLm) writeFileSync(stamp, remoteLm, 'ascii');
}

// --- 4. Download, extract and check signatures ------------------------------
// What is wrong with the signatures of an extracted archive; empty when nothing is. Every .dll and .exe, the files
// .NET loads code from, must carry a valid Authenticode signature, and the tool's own must be UiPath's. The command
// uses cmdlets, property reads and string expansion only, so a PowerShell in ConstrainedLanguage mode runs it.
const signatureProblem = (dir) => {
  const r = powershell(
    `$sigs = @(Get-ChildItem -LiteralPath ${psq(dir)} -Recurse -File -Force | Where-Object { $_.Extension -eq '.exe' -or $_.Extension -eq '.dll' } | Get-AuthenticodeSignature); ` +
    "$bad = @($sigs | Where-Object { $_.Status -ne 'Valid' }); " +
    '"checked=$($sigs.Count)"; "invalid=$($bad.Count)"; ' +
    '$bad | Select-Object -First 3 | ForEach-Object { "file=$($_.Path) ($($_.Status))" }; ' +
    `$tool = Get-AuthenticodeSignature -LiteralPath ${psq(join(dir, 'UiPath.Upgrade.exe'))}; ` +
    '"signer=$($tool.SignerCertificate.Subject)"',
    { timeout: 5 * 60 * 1000 },
  );
  const lines = r.out.split(/\r?\n/).map((l) => l.trim());
  const field = (name) => (lines.find((l) => l.startsWith(`${name}=`)) || '').slice(name.length + 1);
  const [checked, invalid] = [field('checked'), field('invalid')];
  // No count, or a count of zero files, is no proof: the archive is not installed. PowerShell's error text leads with
  // the cause, so its start is kept.
  if (!r.ok || !/^[1-9]\d*$/.test(checked) || !/^\d+$/.test(invalid)) {
    return `its signatures could not be checked (${r.missing ? 'powershell.exe not found' : head(r.err, 300) || 'Get-AuthenticodeSignature gave no result'})`;
  }
  if (invalid !== '0') {
    const prefix = `${dir}\\`.toLowerCase();
    const files = lines.filter((l) => l.startsWith('file=')).map((l) => l.slice(5)).map((f) => (f.toLowerCase().startsWith(prefix) ? f.slice(prefix.length) : f));
    return `${invalid} of its ${checked} .dll and .exe files ${invalid === '1' ? 'carries' : 'carry'} no valid signature: ${files.join(', ')}${Number(invalid) > files.length ? ', and more' : ''}`;
  }
  // The O field of the certificate subject, O="UiPath, Inc." in the 26.10 archive. The subject is split at the commas
  // outside quotes, so an O= inside another field's quoted value is not read as the organization.
  const fields = (field('signer').match(/(?:[^,"]|"(?:[^"]|"")*")+/g) || []).map((f) => f.trim());
  const organization = (fields.find((f) => f.startsWith('O=')) || '').slice(2).replace(/^"(.*)"$/, '$1').replace(/""/g, '"');
  if (!/^UiPath\b/.test(organization)) return `UiPath.Upgrade.exe is signed by ${organization || 'a publisher without a name'}, not by UiPath`;
  return '';
};

if (needDownload) {
  // current/ is replaced only when it is empty or holds a build: a folder the user named can hold a current/ of
  // their own.
  if (existsSync(current) && !holdsBuild(current) && !isEmptyDir(current)) {
    fail('install-blocked', `${current} exists and holds no Activity Migrator build, so it was left as it is and nothing was downloaded. Remove or rename it, or name another folder in UIPATH_ACTIVITY_MIGRATOR_DIR, and rerun.`);
  }
  try { mkdirSync(root, { recursive: true }); } catch { fail('download-failed', `Cannot create ${root}.`); }
  // Must end in .zip: Windows PowerShell 5.1's Expand-Archive rejects any other extension.
  const tmpZip = join(root, 'UiPath.Upgrade.Cli.download.zip');
  const headers = join(root, '.headers.tmp');
  remove(tmpZip);
  remove(headers);

  let newLm = '';
  let downloaded = false;
  const errors = [];
  // A stalled connection (under 1 KB/s for a minute) fails instead of hanging.
  const curl = run('curl', ['-fsSL', '--retry', '3', '--retry-delay', '2', '--connect-timeout', '20', '--speed-limit', '1024', '--speed-time', '60', '-D', headers, '-o', tmpZip, ARCHIVE_URL]);
  if (curl.ok && isFile(tmpZip)) {
    downloaded = true;
    newLm = existsSync(headers) ? lastModified(readFileSync(headers, 'utf8')) : '';
  } else {
    // curl repeats its error once per retry; the last line is the one that ended it.
    const curlLast = curl.err.trim().split(/\r?\n/).filter(Boolean).pop() || '';
    errors.push(curl.missing ? 'curl: not found' : tail(curlLast, 300) || 'curl failed');
    remove(tmpZip);
    // The catch reports the innermost exception's message, such as a proxy's "(407) Proxy Authentication
    // Required", not PowerShell's error-record formatting.
    const ps = powershell(
      `try { ${PS_TLS}$wc = New-Object System.Net.WebClient; ${psProxy('$wc')}` +
      `$wc.DownloadFile(${psq(ARCHIVE_URL)}, ${psq(tmpZip)}); $lm = $wc.ResponseHeaders['Last-Modified']; if ($lm) { [Console]::Out.Write(([string]$lm).Trim()) } ` +
      '} catch { $e = $_.Exception; while ($e.InnerException) { $e = $e.InnerException }; [Console]::Error.Write($e.Message); exit 1 }',
    );
    if (ps.ok && isFile(tmpZip)) {
      downloaded = true;
      newLm = ps.out.trim();
    } else {
      errors.push('PowerShell WebClient: ' + (ps.missing ? 'not found' : tail(ps.err, 300)));
    }
  }
  remove(headers);
  if (!downloaded) {
    remove(tmpZip);
    fail('download-failed', `Download failed (${errors.join('; ')}). Check proxy settings (HTTPS_PROXY for curl, the system proxy for PowerShell) or place the tool manually; see references/acquisition-guide.md § Manual placement.`);
  }

  const stage = join(root, '.extract-tmp');
  // Files an earlier run left there would end up in the new build.
  if (!remove(stage, true)) {
    remove(tmpZip);
    fail('extract-failed', `Could not clear ${stage}, left by an earlier run: something in it is in use. Remove that folder and rerun.`);
  }
  mkdirSync(stage, { recursive: true });
  const systemTar = join(process.env.SystemRoot || 'C:\\Windows', 'System32', 'tar.exe');
  const extracted =
    powershell(`Expand-Archive -LiteralPath ${psq(tmpZip)} -DestinationPath ${psq(stage)} -Force`).ok ||
    (isFile(systemTar) && run(systemTar, ['-xf', tmpZip, '-C', stage]).ok) ||
    run('unzip', ['-q', '-o', tmpZip, '-d', stage]).ok;
  if (!extracted) {
    remove(stage, true);
    fail('extract-failed', `Could not extract ${tmpZip} with Expand-Archive, tar, or unzip. Extract it manually into ${current}.`);
  }
  if (!isFile(join(stage, 'UiPath.Upgrade.exe')) || !isDir(join(stage, 'Extensions'))) {
    remove(stage, true);
    fail('extract-failed', 'Archive layout unexpected: UiPath.Upgrade.exe or Extensions/ missing after extraction.');
  }
  // Checked where it was extracted, before any of it is installed or started.
  const unsigned = signatureProblem(stage);
  if (unsigned) {
    remove(stage, true);
    remove(tmpZip);
    fail('signature-failed', `The archive from ${ARCHIVE_URL} was not installed and nothing of it was started: ${unsigned}.${exe ? ` ${exe} is unchanged.` : ''} Rerun once the cause is fixed, or place the tool manually; see references/acquisition-guide.md § Manual placement.`);
  }
  try {
    rmSync(current, { recursive: true, force: true });
    renameSync(stage, current);
  } catch {
    fail('extract-failed', `Could not replace ${current}.`);
  }
  remove(tmpZip);
  if (newLm) writeFileSync(stamp, newLm, 'ascii');
  exe = join(current, 'UiPath.Upgrade.exe');
  source = isUpdate ? 'updated' : 'downloaded';
}

// --- 5. .NET Desktop Runtime 8 ---------------------------------------------
// Check the one place the migrator's launcher loads its runtime from: a set DOTNET_ROOT_X64 or DOTNET_ROOT, with no
// fallback; otherwise the location the .NET installer registers (32-bit registry view), else %ProgramFiles%\dotnet.
// The launcher never looks at PATH, so a dotnet on PATH says nothing about what the tool will load.
let dotnetRootVar = '';
if (process.env.DOTNET_ROOT_X64) dotnetRootVar = 'DOTNET_ROOT_X64';
else if (process.env.DOTNET_ROOT) dotnetRootVar = 'DOTNET_ROOT';
const registeredDotnet = () => {
  const reg = join(process.env.SystemRoot || 'C:\\Windows', 'System32', 'reg.exe');
  const q = run(reg, ['query', 'HKLM\\SOFTWARE\\dotnet\\Setup\\InstalledVersions\\x64', '/v', 'InstallLocation', '/reg:32']);
  const m = q.ok ? /InstallLocation\s+REG_SZ\s+(.+)/i.exec(q.out) : null;
  return m ? m[1].trim() : '';
};
const dotnetDir = dotnetRootVar
  ? process.env[dotnetRootVar]
  : registeredDotnet() || join(process.env.ProgramFiles || 'C:\\Program Files', 'dotnet');
const dotnetExe = join(dotnetDir, 'dotnet.exe');
const list = isFile(dotnetExe) ? run(dotnetExe, ['--list-runtimes']) : null;
let runtime = '';
for (const line of list?.ok ? list.out.split(/\r?\n/) : []) {
  const parts = line.trim().split(/\s+/);
  if (parts[0] === 'Microsoft.WindowsDesktop.App' && /^8\./.test(parts[1] || '')) runtime = parts[1];
}
if (!runtime) {
  const fix = dotnetRootVar
    ? `, the only place the migrator loads its runtime from while ${dotnetRootVar} is set. Unset ${dotnetRootVar}, or install the runtime there, and rerun.`
    : ', where the migrator loads its runtime from. Install the .NET Desktop Runtime 8 (x64) from https://dotnet.microsoft.com/download/dotnet/8.0 and rerun.';
  fail('runtime-missing', `Microsoft.WindowsDesktop.App 8.x not found in ${dotnetDir}` + fix);
}

// --- 6. Verify the tool answers --------------------------------------------
// The tool's own stderr names why it could not start, such as a runtime it cannot resolve; a re-download never fixes
// that. .NET launch errors lead with the cause and end with links, so the start of the text is kept.
const ver = run(exe, ['version'], { timeout: 60000 });
const lastLine = (s) => s.split(/\r?\n/).map((l) => l.trim()).findLast(Boolean) || '';
const version = lastLine(ver.out);
// The 25.10 builds parse UIPATH_TELEMETRY_DISABLED with bool.Parse and crash at startup on any value but true or
// false, such as the documented 1. Prove it with a retry under the strict spelling of the user's choice; never unset
// the variable, which would turn the user's telemetry back on.
const telemetry = process.env.UIPATH_TELEMETRY_DISABLED;
if ((!ver.ok || !version) && telemetry !== undefined && !/^\s*(true|false)\s*$/i.test(telemetry)) {
  const strict = /^\s*(0|no|off)\s*$/i.test(telemetry) ? 'false' : 'true';
  const retry = run(exe, ['version'], { timeout: 60000, env: { ...process.env, UIPATH_TELEMETRY_DISABLED: strict } });
  if (retry.ok && lastLine(retry.out)) {
    emit({ status: 'error', code: 'telemetry-flag', env: `UIPATH_TELEMETRY_DISABLED=${strict}`, message: `${exe} crashes at startup while UIPATH_TELEMETRY_DISABLED is ${JSON.stringify(telemetry)}: this build accepts only true or false. It starts with UIPATH_TELEMETRY_DISABLED=${strict}, the same choice. Prefix this script and every UiPath.Upgrade.exe command with it; never unset the variable.` }, 1);
  }
}
if (!ver.ok || !version) {
  const detail = head(ver.err, 400) || (ver.status == null ? 'no output' : `exit code ${ver.status}, no output`);
  fail('verify-failed', `${exe} did not print a version (${detail}). When that names a missing runtime or framework, fix it as it says; otherwise the install may be incomplete: rerun with --force.`);
}

const result = { status: 'ok', exe, version, source, runtime };
if (updateAvailable) result.update = true;
emit(result, 0);
