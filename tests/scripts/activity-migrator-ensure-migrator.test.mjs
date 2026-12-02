import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import test, { after } from "node:test";
import { fileURLToPath } from "node:url";

const REPO_ROOT = join(dirname(fileURLToPath(import.meta.url)), "..", "..");
const SCRIPT = join(REPO_ROOT, "skills", "uipath-activity-migrator", "scripts", "ensure-migrator.mjs");

// ensure-migrator.mjs is a Windows-only flow that shells out to curl, powershell.exe, tar/unzip, reg.exe, dotnet.exe
// and UiPath.Upgrade.exe. To exercise it on any OS without downloading or installing anything, the script runs
// unmodified under a preload that (a) reports platform win32, (b) maps the backslash paths the script builds onto the
// host file system, and (c) replaces child_process.spawnSync with a scripted fake driven by the FAKE_SCENARIO env var.
const PRELOAD = String.raw`
const cp = require('node:child_process');
const fs = require('node:fs');
const path = require('node:path');
const realPlatform = process.platform;
Object.defineProperty(process, 'platform', { value: 'win32' });
// node.exe needs the real SystemRoot to start (Winsock, CSPRNG), so the fake one arrives in its own variable and is
// applied here, before the script reads it.
if (process.env.FAKE_SYSTEMROOT) process.env.SystemRoot = process.env.FAKE_SYSTEMROOT;
const norm = (p) => (typeof p === 'string' && realPlatform !== 'win32' ? p.replace(/\\/g, '/') : p);
for (const name of ['existsSync', 'mkdirSync', 'readdirSync', 'readFileSync', 'renameSync', 'rmSync', 'statSync', 'writeFileSync']) {
  const orig = fs[name];
  fs[name] = (...a) => {
    const n = name === 'renameSync' ? 2 : 1;
    for (let i = 0; i < n; i++) a[i] = norm(a[i]);
    // scn.busy names files and folders another program holds open: deleting one fails as Windows makes it fail.
    if (name === 'rmSync' && (scn.busy || []).includes(path.basename(a[0]))) throw Object.assign(new Error('EBUSY: resource busy or locked'), { code: 'EBUSY' });
    return orig.apply(fs, a);
  };
}
const scn = JSON.parse(process.env.FAKE_SCENARIO || '{}');
const calls = [];
const result = (o) => ({ status: 0, stdout: '', stderr: '', ...o });
const writeLayout = (dir, layout) => {
  dir = norm(dir);
  fs.mkdirSync(dir, { recursive: true });
  if (layout !== 'no-exe') fs.writeFileSync(path.join(dir, 'UiPath.Upgrade.exe'), 'exe');
  if (layout !== 'no-extensions') fs.mkdirSync(path.join(dir, 'Extensions'), { recursive: true });
};
const arg = (command, re) => (re.exec(command) || [])[1];
cp.spawnSync = (cmd, argv, opts) => {
  const command = String(cmd);
  const text = argv.join(' ');
  calls.push(command.replace(/^.*[\\/]/, '') + ' ' + text.slice(0, 60));
  if (command === 'curl') {
    if (argv.includes('-sSIL')) return result(scn.head || { status: 1 });
    const zip = argv[argv.indexOf('-o') + 1];
    if (scn.curl && scn.curl.ok) {
      fs.writeFileSync(norm(zip), 'zip');
      fs.writeFileSync(norm(argv[argv.indexOf('-D') + 1]), scn.curl.headers || '');
      return result({});
    }
    if (scn.curl && scn.curl.missing) return { status: null, error: Object.assign(new Error('spawn curl ENOENT'), { code: 'ENOENT' }) };
    return result({ status: 22, stderr: 'curl: (22) first\ncurl: (22) the last line' });
  }
  if (command === 'powershell.exe') {
    const c = argv[3];
    if (c.includes("Method = 'HEAD'")) return result(scn.psHead || { status: 1 });
    if (c.includes('DownloadFile')) {
      if (scn.psDownload && scn.psDownload.ok) {
        fs.writeFileSync(norm(arg(c, /DownloadFile\('[^']*', '([^']*)'\)/)), 'zip');
        return result({ stdout: scn.psDownload.stdout || '' });
      }
      if (scn.psDownload && scn.psDownload.missing) return { status: null, error: Object.assign(new Error('ENOENT'), { code: 'ENOENT' }) };
      return result({ status: 1, stderr: 'proxy said (407)' });
    }
    if (c.includes('Expand-Archive')) {
      if (!scn.expand) return result({ status: 1 });
      writeLayout(arg(c, /-DestinationPath '([^']*)'/), scn.expand);
      return result({});
    }
    if (c.includes('Get-AuthenticodeSignature')) {
      // Recorded under its own name, so a test can tell it from the other PowerShell calls, with a mark when the
      // session's module path reaches the child: under PowerShell 7 the cmdlet then fails to load. A scenario without
      // a signature gets an archive whose files are all validly signed, the tool by UiPath; {dir} is the folder being
      // checked.
      const handedDown = !opts || !opts.env || Object.keys(opts.env).some((k) => k.toLowerCase() === 'psmodulepath');
      calls.push('signature-check' + (handedDown ? ' [PSModulePath]' : ''));
      // A listing without -Force leaves hidden files out of the check.
      if (!/Get-ChildItem [^|]*-Force/.test(c)) return result({ status: 1, stderr: 'hidden files are not listed' });
      if (scn.signature && scn.signature.missing) return { status: null, error: Object.assign(new Error('ENOENT'), { code: 'ENOENT' }) };
      const answer = result(scn.signature || { stdout: 'checked=2\r\ninvalid=0\r\nsigner=CN="UiPath, Inc.", O="UiPath, Inc.", L=New York, S=New York, C=US\r\n' });
      answer.stdout = answer.stdout.split('{dir}').join(arg(c, /Get-ChildItem -LiteralPath '([^']*)'/));
      return answer;
    }
  }
  if (command === 'unzip') {
    if (!scn.unzip) return result({ status: 9 });
    writeLayout(argv[argv.indexOf('-d') + 1], scn.unzip);
    return result({});
  }
  if (/tar\.exe$/.test(command)) {
    if (!scn.tar) return result({ status: 1 });
    writeLayout(argv[argv.indexOf('-C') + 1], scn.tar);
    return result({});
  }
  if (/reg\.exe$/.test(command)) return result(scn.reg || { status: 1 });
  if (/dotnet\.exe$/.test(command)) return result(scn.runtimes || { stdout: '' });
  if (/UiPath\.Upgrade\.exe$/.test(command)) {
    const envT = opts && opts.env ? opts.env.UIPATH_TELEMETRY_DISABLED : process.env.UIPATH_TELEMETRY_DISABLED;
    if (scn.strictTelemetry && envT !== undefined && !/^(true|false)$/i.test(envT)) return result({ status: 1, stderr: 'FormatException' });
    return result(scn.version || { stdout: 'banner\n25.10.4\n' });
  }
  return result({ status: 1, stderr: 'unexpected command ' + command });
};
require('node:module').syncBuiltinESMExports();
process.on('exit', () => fs.writeFileSync(process.env.FAKE_CALLS, JSON.stringify(calls)));
`;

const base = mkdtempSync(join(tmpdir(), "mig-"));
after(() => rmSync(base, { recursive: true, force: true }));
const preload = join(base, "preload.cjs");
writeFileSync(preload, PRELOAD);

const DOTNET_OK = { stdout: "Microsoft.NETCore.App 8.0.1 [x]\nMicrosoft.WindowsDesktop.App 8.0.7 [C:\\x]\nMicrosoft.WindowsDesktop.App 6.0.1 [y]\n" };
let n = 0;

// Each case gets its own install root and a fake DOTNET_ROOT_X64 holding a dotnet.exe marker file.
function setup({ cached = null, stamp = null, dotnet = true } = {}) {
  const dir = mkdtempSync(join(base, "case-"));
  const root = join(dir, "root");
  mkdirSync(root, { recursive: true });
  if (cached === "root") writeFileSync(join(root, "UiPath.Upgrade.exe"), "exe");
  if (cached === "current") {
    mkdirSync(join(root, "current"), { recursive: true });
    writeFileSync(join(root, "current", "UiPath.Upgrade.exe"), "exe");
  }
  if (stamp !== null) writeFileSync(join(root, ".last-modified"), stamp);
  const dotnetRoot = join(dir, "dotnet");
  mkdirSync(dotnetRoot, { recursive: true });
  if (dotnet) writeFileSync(join(dotnetRoot, "dotnet.exe"), "");
  return { dir, root, dotnetRoot, sysRoot: join(dir, "sys") };
}

function run(ctx, scenario, { args = [], env = {}, useEnvDir = true } = {}) {
  const calls = join(ctx.dir, `calls${n++}.json`);
  const childEnv = {
    ...process.env,
    FAKE_SYSTEMROOT: ctx.sysRoot,
    DOTNET_ROOT_X64: ctx.dotnetRoot,
    FAKE_SCENARIO: JSON.stringify(scenario),
    FAKE_CALLS: calls,
    UIPATH_ACTIVITY_MIGRATOR_URL: "http://example.invalid/UiPath.Upgrade.Cli.zip",
  };
  delete childEnv.DOTNET_ROOT;
  delete childEnv.UIPATH_TELEMETRY_DISABLED;
  delete childEnv.UIPATH_ACTIVITY_MIGRATOR_OFFLINE;
  delete childEnv.UIPATH_ACTIVITY_MIGRATOR_DIR;
  if (useEnvDir) childEnv.UIPATH_ACTIVITY_MIGRATOR_DIR = ctx.root;
  // Windows env names are case-insensitive but object keys are not: drop any differently-cased twin first.
  for (const key of Object.keys(env)) {
    for (const existing of Object.keys(childEnv)) if (existing.toLowerCase() === key.toLowerCase()) delete childEnv[existing];
  }
  Object.assign(childEnv, env);
  const r = spawnSync(process.execPath, ["--require", preload, SCRIPT, ...args], { encoding: "utf8", env: childEnv });
  const lines = r.stdout.trim().split("\n");
  return {
    status: r.status,
    stderr: r.stderr,
    json: JSON.parse(lines[lines.length - 1]),
    calls: existsSync(calls) ? JSON.parse(readFileSync(calls, "utf8")) : [],
  };
}

const fwd = (p) => p.replace(/\\/g, "/");

test("without the preload the script refuses to run on a non-Windows host", { skip: process.platform === "win32" }, () => {
  const r = spawnSync(process.execPath, [SCRIPT], { encoding: "utf8" });
  assert.equal(r.status, 1);
  const out = JSON.parse(r.stdout.trim());
  assert.equal(out.status, "error");
  assert.equal(out.code, "not-windows");
});

test("a root-level cached tool is verified and reported without any network call", () => {
  const ctx = setup({ cached: "root" });
  const r = run(ctx, { runtimes: DOTNET_OK });
  assert.equal(r.status, 0);
  assert.equal(r.json.status, "ok");
  assert.equal(r.json.version, "25.10.4");
  assert.equal(r.json.runtime, "8.0.7");
  assert.equal(r.json.source, "env");
  assert.equal(fwd(r.json.exe).endsWith("/root/UiPath.Upgrade.exe"), true);
  assert.ok(!r.calls.some((c) => c.startsWith("curl")), "no download for an env-pinned dir");
});

test("a tool under current/ is found", () => {
  const ctx = setup({ cached: "current" });
  const r = run(ctx, { runtimes: DOTNET_OK });
  assert.equal(r.json.status, "ok");
  assert.match(fwd(r.json.exe), /\/root\/current\/UiPath\.Upgrade\.exe$/);
});

test("a plain run with nothing cached reports missing with the dir and url, and downloads nothing", () => {
  const ctx = setup();
  const r = run(ctx, { curl: { ok: true }, expand: "ok", runtimes: DOTNET_OK });
  assert.equal(r.status, 3);
  assert.equal(r.json.status, "missing");
  assert.match(fwd(r.json.dir), /\/root$/);
  assert.equal(r.json.url, "http://example.invalid/UiPath.Upgrade.Cli.zip");
  assert.deepEqual(r.calls, []);
  assert.ok(!existsSync(join(ctx.root, "current")));
});

test("offline mode with nothing cached is an offline-missing error", () => {
  const ctx = setup();
  const r = run(ctx, {}, { env: { UIPATH_ACTIVITY_MIGRATOR_OFFLINE: "1" } });
  assert.equal(r.status, 1);
  assert.equal(r.json.code, "offline-missing");
  assert.match(r.json.message, /Manual placement/);
});

test("offline wins over --install: nothing cached stays an offline-missing error with no network call", () => {
  const ctx = setup();
  const r = run(ctx, { curl: { ok: true }, expand: "ok" }, { args: ["--install"], env: { UIPATH_ACTIVITY_MIGRATOR_OFFLINE: "1" } });
  assert.equal(r.json.code, "offline-missing");
  assert.deepEqual(r.calls, []);
});

test("offline wins over --force: the cached tool is kept and no network call is made", () => {
  const ctx = setup({ cached: "current" });
  writeFileSync(join(ctx.root, "current", "stale.txt"), "old");
  const r = run(ctx, { curl: { ok: true }, expand: "ok", runtimes: DOTNET_OK }, { args: ["--force"], env: { UIPATH_ACTIVITY_MIGRATOR_OFFLINE: "1" } });
  assert.equal(r.json.status, "ok");
  assert.equal(r.json.source, "env");
  assert.ok(existsSync(join(ctx.root, "current", "stale.txt")));
  assert.ok(!r.calls.some((c) => c.startsWith("curl") || c.startsWith("powershell.exe")));
});

test("LOCALAPPDATA is required when no install dir is given", () => {
  const ctx = setup();
  const r = run(ctx, {}, { useEnvDir: false, env: { LOCALAPPDATA: "" } });
  assert.equal(r.status, 1);
  assert.equal(r.json.code, "verify-failed");
  assert.match(r.json.message, /LOCALAPPDATA is not set/);
});

test("without an install dir the cache lives under LOCALAPPDATA and counts as cached", () => {
  const ctx = setup();
  const local = join(ctx.dir, "local");
  const cacheRoot = join(local, "UiPath", "ActivityMigrator");
  mkdirSync(cacheRoot, { recursive: true });
  writeFileSync(join(cacheRoot, "UiPath.Upgrade.exe"), "exe");
  const r = run(ctx, { head: { status: 1 }, psHead: { status: 1 }, runtimes: DOTNET_OK }, { useEnvDir: false, env: { LOCALAPPDATA: local } });
  assert.equal(r.json.status, "ok");
  assert.equal(r.json.source, "cached");
});

test("--install downloads with curl, extracts with Expand-Archive, stamps Last-Modified and reports downloaded", () => {
  const ctx = setup();
  const r = run(
    ctx,
    {
      curl: { ok: true, headers: "HTTP/1.1 301\r\nLast-Modified: old\r\n\r\nHTTP/1.1 200\r\nLast-Modified: Tue, 01 Oct 2025 10:00:00 GMT\r\n" },
      expand: "ok",
      runtimes: DOTNET_OK,
    },
    { args: ["--install"] },
  );
  assert.equal(r.status, 0);
  assert.equal(r.json.source, "downloaded");
  assert.match(fwd(r.json.exe), /\/root\/current\/UiPath\.Upgrade\.exe$/);
  assert.equal(readFileSync(join(ctx.root, ".last-modified"), "utf8"), "Tue, 01 Oct 2025 10:00:00 GMT");
  assert.ok(existsSync(join(ctx.root, "current", "Extensions")));
  assert.ok(!existsSync(join(ctx.root, "UiPath.Upgrade.Cli.download.zip")), "temporary archive removed");
  assert.ok(!existsSync(join(ctx.root, ".extract-tmp")), "staging folder renamed away");
});

test("--force re-downloads even when the tool is cached and replaces current/", () => {
  const ctx = setup({ cached: "current" });
  writeFileSync(join(ctx.root, "current", "stale.txt"), "old");
  const r = run(ctx, { curl: { ok: true }, expand: "ok", runtimes: DOTNET_OK }, { args: ["--force"] });
  assert.equal(r.json.source, "downloaded");
  assert.ok(!existsSync(join(ctx.root, "current", "stale.txt")));
  assert.equal(existsSync(join(ctx.root, ".last-modified")), false, "no stamp without a Last-Modified header");
});

test("falls back to PowerShell WebClient when curl fails and records its Last-Modified", () => {
  const ctx = setup();
  const r = run(ctx, { curl: {}, psDownload: { ok: true, stdout: " Wed, 02 Oct 2025 GMT " }, expand: "ok", runtimes: DOTNET_OK }, { args: ["--install"] });
  assert.equal(r.json.status, "ok");
  assert.equal(r.json.source, "downloaded");
  assert.equal(readFileSync(join(ctx.root, ".last-modified"), "utf8"), "Wed, 02 Oct 2025 GMT");
});

test("download failure names both attempts and tells the user how to place the tool manually", () => {
  const ctx = setup();
  const r = run(ctx, { curl: {}, psDownload: {} }, { args: ["--install"] });
  assert.equal(r.status, 1);
  assert.equal(r.json.code, "download-failed");
  assert.match(r.json.message, /curl: 22\)? ?the last line|curl: \(22\) the last line/);
  assert.match(r.json.message, /PowerShell WebClient: proxy said \(407\)/);
  assert.match(r.json.message, /Manual placement/);
  assert.ok(!existsSync(join(ctx.root, "UiPath.Upgrade.Cli.download.zip")));
});

test("download failure reports missing curl and missing PowerShell", () => {
  const ctx = setup();
  const r = run(ctx, { curl: { missing: true }, psDownload: { missing: true } }, { args: ["--install"] });
  assert.equal(r.json.code, "download-failed");
  assert.match(r.json.message, /curl: not found/);
  assert.match(r.json.message, /PowerShell WebClient: not found/);
});

test("extraction falls back to unzip when PowerShell and tar cannot extract", () => {
  const ctx = setup();
  const r = run(ctx, { curl: { ok: true }, unzip: "ok", runtimes: DOTNET_OK }, { args: ["--install"] });
  assert.equal(r.json.status, "ok");
  assert.ok(r.calls.some((c) => c.startsWith("unzip")));
});

test("extraction falls back to the system tar.exe when it exists", () => {
  const ctx = setup();
  mkdirSync(join(ctx.sysRoot, "System32"), { recursive: true });
  writeFileSync(join(ctx.sysRoot, "System32", "tar.exe"), "");
  const r = run(ctx, { curl: { ok: true }, tar: "ok", runtimes: DOTNET_OK }, { args: ["--install"] });
  assert.equal(r.json.status, "ok");
  assert.ok(r.calls.some((c) => c.startsWith("tar.exe")));
  assert.ok(!r.calls.some((c) => c.startsWith("unzip")));
});

test("an archive no tool can extract is an extract-failed error", () => {
  const ctx = setup();
  const r = run(ctx, { curl: { ok: true } }, { args: ["--install"] });
  assert.equal(r.status, 1);
  assert.equal(r.json.code, "extract-failed");
  assert.match(r.json.message, /Could not extract/);
  assert.ok(!existsSync(join(ctx.root, ".extract-tmp")));
});

test("an archive missing the exe or Extensions folder is rejected as an unexpected layout", () => {
  for (const layout of ["no-exe", "no-extensions"]) {
    const ctx = setup();
    const r = run(ctx, { curl: { ok: true }, expand: layout }, { args: ["--install"] });
    assert.equal(r.json.code, "extract-failed", layout);
    assert.match(r.json.message, /Archive layout unexpected/);
    assert.ok(!existsSync(join(ctx.root, "current")));
  }
});

const toolStarts = (r) => r.calls.filter((c) => c.startsWith("UiPath.Upgrade.exe")).length;
// A message is checked for the facts it must carry, never for the sentence around them.
function carries(r, ...facts) {
  for (const fact of facts) assert.ok(r.json.message.includes(fact), `"${fact}" is missing from: ${r.json.message}`);
}

// What the signature check prints: the counts, the first files without a valid signature, the subject of the
// certificate that signed UiPath.Upgrade.exe.
const UIPATH_SIGNER = 'CN="UiPath, Inc.", O="UiPath, Inc.", L=New York, S=New York, C=US';
const signatures = ({ checked = 1689, invalid = 0, files = [], signer = UIPATH_SIGNER } = {}) => ({
  stdout: [`checked=${checked}`, `invalid=${invalid}`, ...files.map((f) => `file=${f}`), `signer=${signer}`].join("\r\n") + "\r\n",
});
const DOWNLOADS = { curl: { ok: true }, expand: "ok", runtimes: DOTNET_OK };
function notInstalled(r, ctx) {
  assert.equal(r.status, 1);
  assert.equal(r.json.code, "signature-failed");
  assert.equal(toolStarts(r), 0, "nothing of the archive was started");
  assert.ok(!existsSync(join(ctx.root, ".extract-tmp")), "the extracted files are removed");
  assert.ok(!existsSync(join(ctx.root, "UiPath.Upgrade.Cli.download.zip")), "the archive is removed");
}

test("a downloaded archive has its signatures checked before the tool is started", () => {
  const ctx = setup();
  const r = run(ctx, DOWNLOADS, { args: ["--install"] });
  assert.equal(r.json.source, "downloaded");
  const check = r.calls.indexOf("signature-check");
  assert.ok(check >= 0, "the signatures were checked");
  assert.ok(check < r.calls.findIndex((c) => c.startsWith("UiPath.Upgrade.exe")), "before the first start");
});

test("an archive with a file that carries no valid signature is not installed and never started", () => {
  const ctx = setup();
  const r = run(ctx, { ...DOWNLOADS, signature: signatures({ invalid: 1, files: ["{dir}\\Extensions\\added.dll (NotSigned)"] }) }, { args: ["--install"] });
  notInstalled(r, ctx);
  carries(r, "1 of its 1689", "Extensions\\added.dll (NotSigned)", "http://example.invalid/UiPath.Upgrade.Cli.zip");
  assert.ok(!r.json.message.includes(".extract-tmp"), "the file is named by its path inside the archive");
  assert.ok(!existsSync(join(ctx.root, "current")));
});

test("past the first three files without a valid signature the rest are counted", () => {
  const ctx = setup();
  const files = ["a.dll", "b.dll", "c.dll"].map((f) => `{dir}\\${f} (HashMismatch)`);
  const r = run(ctx, { ...DOWNLOADS, signature: signatures({ invalid: 7, files }) }, { args: ["--install"] });
  notInstalled(r, ctx);
  carries(r, "7 of its 1689", "a.dll (HashMismatch), b.dll (HashMismatch), c.dll (HashMismatch), and more");
});

test("an archive whose tool is not signed by UiPath is not installed", () => {
  for (const [signer, named] of [
    ["CN=Microsoft Corporation, O=Microsoft Corporation, L=Redmond, S=Washington, C=US", "signed by Microsoft Corporation"],
    ['CN="UiPathology, Ltd.", O="UiPathology, Ltd.", C=US', "signed by UiPathology, Ltd."],
    ['CN="Someone, O=UiPath", O=Someone Else, C=US', "signed by Someone Else"],
    ["CN=UiPath, C=US", "a publisher without a name"],
    ["", "a publisher without a name"],
  ]) {
    const ctx = setup();
    const r = run(ctx, { ...DOWNLOADS, signature: signatures({ signer }) }, { args: ["--install"] });
    notInstalled(r, ctx);
    carries(r, named, "not by UiPath");
    assert.ok(!existsSync(join(ctx.root, "current")), signer);
  }
});

test("a tool UiPath signed under another legal name is accepted", () => {
  for (const signer of ["CN=UiPath SRL, O=UiPath SRL, C=RO", 'O="UiPath, Inc.", CN=Someone Else']) {
    const ctx = setup();
    const r = run(ctx, { ...DOWNLOADS, signature: signatures({ signer }) }, { args: ["--install"] });
    assert.equal(r.json.source, "downloaded", signer);
  }
});

test("signatures that cannot be checked stop the install", () => {
  for (const [signature, fact] of [
    [{ missing: true }, "powershell.exe not found"],
    // PowerShell's error text: the cause first, then some hundred characters of position and category.
    [{ status: 1, stderr: "Get-AuthenticodeSignature : the module could not be loaded.\r\n" + "+ CategoryInfo : ObjectNotFound\r\n".repeat(12) }, "the module could not be loaded"],
    [{ stdout: "" }, "gave no result"],
    [signatures({ checked: 0 }), "gave no result"],
    [{ stdout: `checked=1689\r\nsigner=${UIPATH_SIGNER}\r\n` }, "gave no result"],
  ]) {
    const ctx = setup();
    const r = run(ctx, { ...DOWNLOADS, signature }, { args: ["--install"] });
    notInstalled(r, ctx);
    carries(r, "could not be checked", fact);
    assert.ok(!existsSync(join(ctx.root, "current")), fact);
  }
});

test("a failed signature check leaves the installed build in place", () => {
  const ctx = setup({ cached: "current" });
  writeFileSync(join(ctx.root, "current", "stale.txt"), "old");
  const r = run(ctx, { ...DOWNLOADS, signature: signatures({ invalid: 1, files: ["{dir}\\UiPath.Upgrade.dll (HashMismatch)"] }) }, { args: ["--force"] });
  notInstalled(r, ctx);
  carries(r, "UiPath.Upgrade.dll (HashMismatch)", "is unchanged");
  assert.equal(readFileSync(join(ctx.root, "current", "stale.txt"), "utf8"), "old");
  assert.ok(existsSync(join(ctx.root, "current", "UiPath.Upgrade.exe")));
});

test("the signature check runs without the module path of the session that started the script", () => {
  const ctx = setup();
  const r = run(ctx, DOWNLOADS, { args: ["--install"], env: { PSModulePath: "C:\\Program Files\\PowerShell\\7\\Modules;C:\\WINDOWS\\system32\\WindowsPowerShell\\v1.0\\Modules" } });
  assert.equal(r.json.source, "downloaded");
  assert.ok(r.calls.includes("signature-check"), `the child got the session's module path: ${r.calls.filter((c) => c.startsWith("signature-check"))}`);
});

test("a file another program holds open never costs the run its result line", () => {
  // The extracted files, after a failed check.
  let ctx = setup();
  let r = run(ctx, { ...DOWNLOADS, busy: [".extract-tmp"], signature: signatures({ invalid: 1, files: ["{dir}\\a.dll (NotSigned)"] }) }, { args: ["--install"] });
  assert.equal(r.json.code, "signature-failed");
  assert.equal(toolStarts(r), 0);
  assert.ok(!existsSync(join(ctx.root, "current")));

  // The archive, after an install that went through.
  ctx = setup();
  r = run(ctx, { ...DOWNLOADS, busy: ["UiPath.Upgrade.Cli.download.zip"] }, { args: ["--install"] });
  assert.equal(r.status, 0);
  assert.equal(r.json.source, "downloaded");
  assert.ok(existsSync(join(ctx.root, "UiPath.Upgrade.Cli.download.zip")), "left where it is");
});

test("a folder that sits where a temporary file goes keeps its content", () => {
  const ctx = setup();
  mkdirSync(join(ctx.root, ".headers.tmp"));
  writeFileSync(join(ctx.root, ".headers.tmp", "keep.txt"), "mine");
  const r = run(ctx, { curl: {}, psDownload: {} }, { args: ["--install"] });
  assert.equal(r.json.code, "download-failed");
  assert.equal(readFileSync(join(ctx.root, ".headers.tmp", "keep.txt"), "utf8"), "mine");
});

test("extracted files an earlier run left behind are cleared before the new build is extracted", () => {
  const ctx = setup();
  mkdirSync(join(ctx.root, ".extract-tmp", "Extensions"), { recursive: true });
  writeFileSync(join(ctx.root, ".extract-tmp", "earlier.dll"), "old");
  const r = run(ctx, DOWNLOADS, { args: ["--install"] });
  assert.equal(r.json.source, "downloaded");
  assert.ok(!existsSync(join(ctx.root, "current", "earlier.dll")));
});

test("extracted files an earlier run left behind and that will not clear stop the install", () => {
  const ctx = setup();
  mkdirSync(join(ctx.root, ".extract-tmp"));
  writeFileSync(join(ctx.root, ".extract-tmp", "earlier.dll"), "old");
  const r = run(ctx, { ...DOWNLOADS, busy: [".extract-tmp"] }, { args: ["--install"] });
  assert.equal(r.status, 1);
  assert.equal(r.json.code, "extract-failed");
  carries(r, ".extract-tmp", "earlier run");
  assert.ok(!r.calls.some((c) => c.startsWith("powershell.exe")), "nothing was extracted over them");
  assert.equal(toolStarts(r), 0);
  assert.ok(!existsSync(join(ctx.root, "current")));
  assert.ok(!existsSync(join(ctx.root, "UiPath.Upgrade.Cli.download.zip")));
});

// A folder the user named can hold a current/ that is theirs.
function blocked(r) {
  assert.equal(r.status, 1);
  assert.equal(r.json.code, "install-blocked");
  assert.match(fwd(r.json.message), /\/current exists/);
  assert.deepEqual(r.calls, [], "nothing was downloaded");
}

test("an install leaves a current/ that holds other files as it is, in either root", () => {
  for (const useEnvDir of [true, false]) {
    const ctx = setup();
    const local = join(ctx.dir, "local");
    const root = useEnvDir ? ctx.root : join(local, "UiPath", "ActivityMigrator");
    mkdirSync(join(root, "current", "reports"), { recursive: true });
    writeFileSync(join(root, "current", "notes.txt"), "mine");
    writeFileSync(join(root, "current", "reports", "q3.txt"), "mine too");
    blocked(run(ctx, DOWNLOADS, { args: ["--install"], useEnvDir, env: useEnvDir ? {} : { LOCALAPPDATA: local } }));
    assert.equal(readFileSync(join(root, "current", "notes.txt"), "utf8"), "mine");
    assert.equal(readFileSync(join(root, "current", "reports", "q3.txt"), "utf8"), "mine too");
  }
});

test("--force over a tool at the folder's root leaves a current/ of other files as it is", () => {
  const ctx = setup({ cached: "root" });
  mkdirSync(join(ctx.root, "current"));
  writeFileSync(join(ctx.root, "current", "notes.txt"), "mine");
  blocked(run(ctx, DOWNLOADS, { args: ["--force"] }));
  assert.equal(readFileSync(join(ctx.root, "current", "notes.txt"), "utf8"), "mine");
});

test("a file named current is left as it is", () => {
  const ctx = setup();
  writeFileSync(join(ctx.root, "current"), "mine");
  blocked(run(ctx, DOWNLOADS, { args: ["--install"] }));
  assert.equal(readFileSync(join(ctx.root, "current"), "utf8"), "mine");
});

test("an Extensions folder alone does not make current/ a build", () => {
  const ctx = setup();
  mkdirSync(join(ctx.root, "current", "Extensions"), { recursive: true });
  writeFileSync(join(ctx.root, "current", "notes.txt"), "mine");
  blocked(run(ctx, DOWNLOADS, { args: ["--install"] }));
  assert.equal(readFileSync(join(ctx.root, "current", "notes.txt"), "utf8"), "mine");
});

test("a downloaded archive file next to other files does not make current/ a build", () => {
  const ctx = setup();
  mkdirSync(join(ctx.root, "current"), { recursive: true });
  writeFileSync(join(ctx.root, "current", "UiPath.Upgrade.Cli.zip"), "zip");
  writeFileSync(join(ctx.root, "current", "notes.txt"), "mine");
  blocked(run(ctx, DOWNLOADS, { args: ["--install"] }));
  assert.equal(readFileSync(join(ctx.root, "current", "notes.txt"), "utf8"), "mine");
});

test("a build that lost its exe is still a build, and an install replaces it", () => {
  const ctx = setup();
  mkdirSync(join(ctx.root, "current", "Extensions"), { recursive: true });
  writeFileSync(join(ctx.root, "current", "UiPath.Upgrade.dll"), "dll");
  writeFileSync(join(ctx.root, "current", "stale.txt"), "old");
  const r = run(ctx, DOWNLOADS, { args: ["--install"] });
  assert.equal(r.json.source, "downloaded");
  assert.ok(existsSync(join(ctx.root, "current", "UiPath.Upgrade.exe")));
  assert.ok(!existsSync(join(ctx.root, "current", "stale.txt")));
});

test("an empty current/ is installed into", () => {
  const ctx = setup();
  mkdirSync(join(ctx.root, "current"));
  const r = run(ctx, DOWNLOADS, { args: ["--install"] });
  assert.equal(r.json.source, "downloaded");
  assert.ok(existsSync(join(ctx.root, "current", "UiPath.Upgrade.exe")));
});

const CHANGED_REMOTE = { head: { stdout: "HTTP/1.1 200\r\nLast-Modified: new stamp\r\n" }, curl: { ok: true, headers: "Last-Modified: new stamp\r\n" }, expand: "ok", runtimes: DOTNET_OK };

function cachedUnderLocalAppData(ctx, stamp) {
  const local = join(ctx.dir, "local");
  const cacheRoot = join(local, "UiPath", "ActivityMigrator");
  mkdirSync(cacheRoot, { recursive: true });
  writeFileSync(join(cacheRoot, "UiPath.Upgrade.exe"), "exe");
  if (stamp !== undefined) writeFileSync(join(cacheRoot, ".last-modified"), stamp);
  return { local, cacheRoot };
}

test("a plain run reports a changed remote Last-Modified as update: true and keeps the cached tool", () => {
  const ctx = setup();
  const { local, cacheRoot } = cachedUnderLocalAppData(ctx, "\uFEFFold stamp\r\n");
  const r = run(ctx, CHANGED_REMOTE, { useEnvDir: false, env: { LOCALAPPDATA: local } });
  assert.equal(r.json.status, "ok");
  assert.equal(r.json.source, "cached");
  assert.equal(r.json.update, true);
  assert.equal(readFileSync(join(cacheRoot, ".last-modified"), "utf8"), "\uFEFFold stamp\r\n", "stamp untouched so the next install run still sees the change");
  assert.ok(!r.calls.some((c) => c.startsWith("curl") && c.includes("-o")), "no download");
  assert.ok(!existsSync(join(cacheRoot, "current")));
});

test("--install replaces a cached non-env install when the remote Last-Modified differs from the stamp", () => {
  const ctx = setup();
  const { local, cacheRoot } = cachedUnderLocalAppData(ctx, "\uFEFFold stamp\r\n");
  const r = run(ctx, CHANGED_REMOTE, { args: ["--install"], useEnvDir: false, env: { LOCALAPPDATA: local } });
  assert.equal(r.json.status, "ok");
  assert.equal(r.json.source, "updated");
  assert.equal(r.json.update, undefined);
  assert.equal(readFileSync(join(cacheRoot, ".last-modified"), "utf8"), "new stamp");
});

test("an unchanged remote Last-Modified (BOM in the stamp ignored) keeps the cached tool without an update flag", () => {
  const ctx = setup();
  const { local } = cachedUnderLocalAppData(ctx, "\uFEFFsame\r\n");
  const r = run(ctx, { head: { stdout: "Last-Modified: same\n" }, runtimes: DOTNET_OK }, { useEnvDir: false, env: { LOCALAPPDATA: local } });
  assert.equal(r.json.source, "cached");
  assert.equal(r.json.update, undefined);
  assert.ok(!r.calls.some((c) => c.startsWith("curl") && c.includes("-o")));
});

test("the HEAD request falls back to PowerShell and a missing stamp is written from it", () => {
  const ctx = setup();
  const { local, cacheRoot } = cachedUnderLocalAppData(ctx);
  const r = run(ctx, { head: { status: 1 }, psHead: { stdout: " ps stamp " }, runtimes: DOTNET_OK }, { useEnvDir: false, env: { LOCALAPPDATA: local } });
  assert.equal(r.json.source, "cached");
  assert.equal(readFileSync(join(cacheRoot, ".last-modified"), "utf8"), "ps stamp");
});

test("a missing .NET Desktop Runtime 8 is reported with the install hint", () => {
  const ctx = setup({ cached: "root" });
  const r = run(ctx, { runtimes: { stdout: "Microsoft.WindowsDesktop.App 6.0.1 [x]\nMicrosoft.NETCore.App 8.0.1 [y]\n" } });
  assert.equal(r.status, 1);
  assert.equal(r.json.code, "runtime-missing");
  assert.match(r.json.message, /Microsoft\.WindowsDesktop\.App 8\.x not found/);
  assert.match(r.json.message, /while DOTNET_ROOT_X64 is set/);
});

test("without a dotnet.exe at all the runtime is reported missing", () => {
  const ctx = setup({ cached: "root", dotnet: false });
  const r = run(ctx, {});
  assert.equal(r.json.code, "runtime-missing");
});

test("DOTNET_ROOT is honoured when DOTNET_ROOT_X64 is not set", () => {
  const ctx = setup({ cached: "root" });
  const r = run(ctx, { runtimes: { stdout: "none\n" } }, { env: { DOTNET_ROOT: ctx.dotnetRoot, DOTNET_ROOT_X64: "" } });
  assert.equal(r.json.code, "runtime-missing");
  assert.match(r.json.message, /while DOTNET_ROOT is set/);
});

test("with no DOTNET_ROOT the registered install location is used, then Program Files", () => {
  const ctx = setup({ cached: "root" });
  const registered = join(ctx.dir, "registered");
  mkdirSync(registered, { recursive: true });
  writeFileSync(join(registered, "dotnet.exe"), "");
  const reg = { stdout: `    InstallLocation    REG_SZ    ${registered}\r\n` };
  const ok = run(ctx, { reg, runtimes: DOTNET_OK }, { env: { DOTNET_ROOT_X64: "" } });
  assert.equal(ok.json.status, "ok");
  assert.ok(ok.calls.some((c) => c.startsWith("reg.exe")));

  // Windows hands children its own ProgramFiles regardless of the env passed, so only a non-Windows host can
  // prove the Program Files fallback finds no dotnet.exe.
  if (process.platform !== "win32") {
    const missing = run(ctx, { runtimes: DOTNET_OK }, { env: { DOTNET_ROOT_X64: "" } });
    assert.equal(missing.json.code, "runtime-missing");
    assert.match(missing.json.message, /dotnet\.microsoft\.com\/download/);
  }
});

test("a tool that prints nothing fails verification with its stderr", () => {
  const ctx = setup({ cached: "root" });
  const r = run(ctx, { runtimes: DOTNET_OK, version: { status: 134, stderr: "You must install .NET   to run this application" } });
  assert.equal(r.status, 1);
  assert.equal(r.json.code, "verify-failed");
  assert.match(r.json.message, /did not print a version \(You must install \.NET to run this application\)/);
  assert.match(r.json.message, /rerun with --force/);
});

test("a tool that exits non-zero without output says so", () => {
  const ctx = setup({ cached: "root" });
  const r = run(ctx, { runtimes: DOTNET_OK, version: { status: 3 } });
  assert.match(r.json.message, /exit code 3, no output/);
});

test("a bool.Parse crash on UIPATH_TELEMETRY_DISABLED=1 is diagnosed and the strict spelling is named", () => {
  const ctx = setup({ cached: "root" });
  const r = run(ctx, { runtimes: DOTNET_OK, strictTelemetry: true }, { env: { UIPATH_TELEMETRY_DISABLED: "1" } });
  assert.equal(r.status, 1);
  assert.equal(r.json.code, "telemetry-flag");
  assert.equal(r.json.env, "UIPATH_TELEMETRY_DISABLED=true");
  assert.match(r.json.message, /never unset the variable/);
});

test("a telemetry value meaning off is retried as false", () => {
  const ctx = setup({ cached: "root" });
  const r = run(ctx, { runtimes: DOTNET_OK, strictTelemetry: true }, { env: { UIPATH_TELEMETRY_DISABLED: "off" } });
  assert.equal(r.json.code, "telemetry-flag");
  assert.equal(r.json.env, "UIPATH_TELEMETRY_DISABLED=false");
});

test("a failing tool with a strict telemetry value is a plain verify failure", () => {
  const ctx = setup({ cached: "root" });
  const r = run(ctx, { runtimes: DOTNET_OK, version: { status: 1, stderr: "boom" } }, { env: { UIPATH_TELEMETRY_DISABLED: "true" } });
  assert.equal(r.json.code, "verify-failed");
});

test("POSIX-style install dirs from Git Bash are normalised to Windows paths", { skip: process.platform !== "win32" }, () => {
  const ctx = setup({ cached: "root" });
  const posix = ctx.root.replace(/^([A-Za-z]):/, (_, d) => "/" + d.toLowerCase()).replace(/\\/g, "/");
  const r = run(ctx, { runtimes: DOTNET_OK }, { env: { UIPATH_ACTIVITY_MIGRATOR_DIR: posix } });
  assert.equal(r.json.status, "ok");
  assert.ok(r.json.exe.includes("\\"));
});
