import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import test, { after } from "node:test";
import { fileURLToPath } from "node:url";

const REPO_ROOT = join(dirname(fileURLToPath(import.meta.url)), "..", "..", "..");
const SCRIPT = join(REPO_ROOT, "skills", "uipath-activity-migrator", "scripts", "ensure-migrator.mjs");

// ensure-migrator.mjs is a Windows-only flow that asks `uip rpa project migrate version` or starts UiPath.Upgrade.exe.
// To exercise it on any OS, the script runs unmodified under a preload that (a) reports platform win32, (b) maps the
// backslash paths the script builds onto the host file system, and (c) replaces child_process.spawnSync with a
// scripted fake driven by the FAKE_SCENARIO env var. The fake knows no reg.exe and no dotnet.exe: the script never
// inspects a .NET install, and a call to either fails as unexpected.
const PRELOAD = String.raw`
const cp = require('node:child_process');
const fs = require('node:fs');
const realPlatform = process.platform;
Object.defineProperty(process, 'platform', { value: 'win32' });
const norm = (p) => (typeof p === 'string' && realPlatform !== 'win32' ? p.replace(/\\/g, '/') : p);
for (const name of ['readFileSync', 'statSync']) {
  const orig = fs[name];
  fs[name] = (...a) => {
    a[0] = norm(a[0]);
    return orig.apply(fs, a);
  };
}
const scn = JSON.parse(process.env.FAKE_SCENARIO || '{}');
const calls = [];
const result = (o) => ({ status: 0, stdout: '', stderr: '', ...o });
cp.spawnSync = (cmd, argv, opts) => {
  const command = String(cmd);
  const text = argv.join(' ');
  if (command.startsWith('uip ')) {
    // One shell command line; record it whole, and whether UIPATH_STUDIO_PID reached it.
    calls.push(command + (opts && opts.env && 'UIPATH_STUDIO_PID' in opts.env ? ' [STUDIO_PID]' : ''));
    if (scn.uip && scn.uip.timedOut) return { status: null, error: Object.assign(new Error('spawnSync cmd.exe ETIMEDOUT'), { code: 'ETIMEDOUT' }) };
    if (scn.uip) return result(scn.uip);
    return result({ status: 1, stderr: "'uip' is not recognized as an internal or external command" });
  }
  calls.push(command.replace(/^.*[\\/]/, '') + ' ' + text.slice(0, 60));
  if (/UiPath\.Upgrade\.exe$/.test(command)) return result(scn.version || { stdout: 'banner\n25.10.4\n' });
  return result({ status: 1, stderr: 'unexpected command ' + command });
};
require('node:module').syncBuiltinESMExports();
process.on('exit', () => fs.writeFileSync(process.env.FAKE_CALLS, JSON.stringify(calls)));
`;

const base = mkdtempSync(join(tmpdir(), "mig-"));
after(() => rmSync(base, { recursive: true, force: true }));
const preload = join(base, "preload.cjs");
writeFileSync(preload, PRELOAD);

let n = 0;

// Each case gets its own folder for the tool.
function setup({ cached = null } = {}) {
  const dir = mkdtempSync(join(base, "case-"));
  const root = join(dir, "root");
  mkdirSync(root, { recursive: true });
  if (cached === "root") writeFileSync(join(root, "UiPath.Upgrade.exe"), "exe");
  return { dir, root };
}

function run(ctx, scenario, { env = {}, useEnvDir = true } = {}) {
  const calls = join(ctx.dir, `calls${n++}.json`);
  const childEnv = {
    ...process.env,
    FAKE_SCENARIO: JSON.stringify(scenario),
    FAKE_CALLS: calls,
  };
  // The script reads these only to word a missing-runtime message; a developer's own values must not leak into it.
  for (const key of Object.keys(childEnv)) if (/^DOTNET_ROOT(_|$)/i.test(key)) delete childEnv[key];
  delete childEnv.UIPATH_ACTIVITY_MIGRATOR_DIR;
  if (useEnvDir) childEnv.UIPATH_ACTIVITY_MIGRATOR_DIR = ctx.root;
  // Windows env names are case-insensitive but object keys are not: drop any differently-cased twin first.
  for (const key of Object.keys(env)) {
    for (const existing of Object.keys(childEnv)) if (existing.toLowerCase() === key.toLowerCase()) delete childEnv[existing];
  }
  Object.assign(childEnv, env);
  const r = spawnSync(process.execPath, ["--require", preload, SCRIPT], { encoding: "utf8", env: childEnv });
  const lines = r.stdout.trim().split("\n");
  return {
    status: r.status,
    stderr: r.stderr,
    json: JSON.parse(lines[lines.length - 1]),
    calls: existsSync(calls) ? JSON.parse(readFileSync(calls, "utf8")) : [],
  };
}

const fwd = (p) => p.replace(/\\/g, "/");

// The file the .NET SDK writes next to UiPath.Upgrade.exe. A WPF build lists two frameworks; a build with one names
// it under "framework".
function writeRuntimeConfig(dir, version, { single = false } = {}) {
  const core = { name: "Microsoft.NETCore.App", version };
  const runtimeOptions = single
    ? { tfm: "net" + version.slice(0, -2), framework: core }
    : { tfm: "net" + version.slice(0, -2), frameworks: [core, { name: "Microsoft.WindowsDesktop.App", version }] };
  writeFileSync(join(dir, "UiPath.Upgrade.runtimeconfig.json"), JSON.stringify({ runtimeOptions }, null, 2));
}

// Exit codes and text of .NET's launcher, captured from UiPath.Upgrade.exe 25.10.1 started against .NET installs that
// lack its runtime. Only the paths differ.
const FRAMEWORK_MISSING = 0x80008096;
const HOST_MISSING = 0x80008083;
const DOTNET_DIR = "C:\\Program Files\\dotnet\\";
function frameworkMissing(version, found = []) {
  const lines = [
    "You must install or update .NET to run this application.",
    "",
    "App: C:\\tools\\UiPath.Upgrade.exe",
    "Architecture: x64",
    `Framework: 'Microsoft.NETCore.App', version '${version}' (x64)`,
    `.NET location: ${DOTNET_DIR}`,
    "",
    ...(found.length
      ? ["The following frameworks were found:", ...found.map((v) => `  ${v} at [${DOTNET_DIR}shared\\Microsoft.NETCore.App]`)]
      : ["No frameworks were found."]),
    "",
    "Learn more:",
    "https://aka.ms/dotnet/app-launch-failed",
    "",
    "To install missing framework, download:",
    `https://aka.ms/dotnet-core-applaunch?framework=Microsoft.NETCore.App&framework_version=${version}&arch=x64&rid=win-x64&os=win10`,
  ];
  return { status: FRAMEWORK_MISSING, stderr: lines.join("\r\n") + "\r\n" };
}
const NO_DOTNET = {
  status: HOST_MISSING,
  stderr: [
    "You must install .NET to run this application.",
    "",
    "App: C:\\tools\\UiPath.Upgrade.exe",
    "Architecture: x64",
    "App host version: 8.0.30",
    ".NET location: Not found",
    "",
    "Learn more:",
    "https://aka.ms/dotnet/app-launch-failed",
    "",
    "Download the .NET runtime:",
    "https://aka.ms/dotnet-core-applaunch?missing_runtime=true&arch=x64&rid=win-x64&os=win10&apphost_version=8.0.30",
    "Failed to resolve hostfxr.dll [not found]. Error code: 0x80008083",
  ].join("\r\n"),
};
// A message is checked for the facts it must carry, never for the sentence around them.
function carries(r, ...facts) {
  for (const fact of facts) assert.ok(r.json.message.includes(fact), `"${fact}" is missing from: ${r.json.message}`);
}

test("without the preload the script refuses to run on a non-Windows host", { skip: process.platform === "win32" }, () => {
  const r = spawnSync(process.execPath, [SCRIPT], { encoding: "utf8" });
  assert.equal(r.status, 1);
  const out = JSON.parse(r.stdout.trim());
  assert.equal(out.status, "error");
  assert.equal(out.code, "not-windows");
});

test("a tool in the named folder is verified and reported", () => {
  const ctx = setup({ cached: "root" });
  const r = run(ctx, {});
  assert.equal(r.status, 0);
  assert.equal(r.json.status, "ok");
  assert.equal(r.json.version, "25.10.4");
  assert.equal(r.json.source, "env");
  assert.equal(fwd(r.json.command).endsWith("/root/UiPath.Upgrade.exe"), true);
});

test("a tool that starts is trusted: no .NET install is inspected, whatever runtime the build targets", () => {
  for (const target of ["8.0.0", "10.0.0"]) {
    const ctx = setup({ cached: "root" });
    writeRuntimeConfig(ctx.root, target);
    const r = run(ctx, {});
    assert.equal(r.json.status, "ok", target);
    assert.deepEqual(Object.keys(r.json), ["status", "source", "command", "version"]);
    assert.deepEqual(r.calls, ["UiPath.Upgrade.exe version"], "starting the tool is the only runtime check");
  }
});

test("a named folder without the tool is reported as missing, with the folder", () => {
  const ctx = setup();
  const r = run(ctx, {});
  assert.equal(r.status, 3);
  assert.deepEqual(Object.keys(r.json), ["status", "dir"]);
  assert.equal(r.json.status, "missing");
  assert.match(fwd(r.json.dir), /\/root$/);
  assert.deepEqual(r.calls, []);
});

test("a build whose runtime is missing is told which Desktop Runtime to install, whatever .NET it targets", () => {
  for (const [target, major] of [["8.0.0", "8"], ["10.0.0", "10"], ["12.0.0", "12"]]) {
    const ctx = setup({ cached: "root" });
    writeRuntimeConfig(ctx.root, target);
    const r = run(ctx, { version: frameworkMissing(target, ["9.0.22", "11.0.1"]) });
    assert.equal(r.status, 1, target);
    assert.equal(r.json.code, "runtime-missing", target);
    carries(r, `.NET Desktop Runtime ${major} (x64)`, `https://dotnet.microsoft.com/download/dotnet/${major}.0`, DOTNET_DIR, "9.0.22", "11.0.1");
    assert.doesNotMatch(r.json.message, /aka\.ms/, "the launcher's link installs the base runtime alone");
    assert.deepEqual(r.calls, ["UiPath.Upgrade.exe version"]);
  }
});

test("a runtimeconfig that names one framework is read as well", () => {
  const ctx = setup({ cached: "root" });
  writeRuntimeConfig(ctx.root, "10.0.0", { single: true });
  const r = run(ctx, { version: frameworkMissing("10.0.0") });
  assert.equal(r.json.code, "runtime-missing");
  carries(r, ".NET Desktop Runtime 10 (x64)");
});

test("a machine with no .NET install gets the runtime the build targets and no folder", () => {
  const ctx = setup({ cached: "root" });
  writeRuntimeConfig(ctx.root, "10.0.0");
  const r = run(ctx, { version: NO_DOTNET });
  assert.equal(r.json.code, "runtime-missing");
  carries(r, ".NET Desktop Runtime 10 (x64)", "https://dotnet.microsoft.com/download/dotnet/10.0");
  assert.doesNotMatch(r.json.message, /Not found/, "the launcher's placeholder is not passed on as a folder");
});

test("a set DOTNET_ROOT_X64 is named with its folder, and no install is suggested", () => {
  const ctx = setup({ cached: "root" });
  writeRuntimeConfig(ctx.root, "8.0.0");
  const r = run(ctx, { version: frameworkMissing("8.0.0", ["10.0.0"]) }, { env: { DOTNET_ROOT_X64: ctx.root, DOTNET_ROOT: ctx.dir } });
  assert.equal(r.json.code, "runtime-missing");
  carries(r, ".NET Desktop Runtime 8 (x64)", ctx.root, "DOTNET_ROOT_X64", "10.0.0");
  assert.doesNotMatch(r.json.message, /download/, "an install into the default location would change nothing");
});

test("DOTNET_ROOT is named when DOTNET_ROOT_X64 is not set", () => {
  const ctx = setup({ cached: "root" });
  writeRuntimeConfig(ctx.root, "8.0.0");
  const r = run(ctx, { version: NO_DOTNET }, { env: { DOTNET_ROOT: ctx.dir } });
  assert.equal(r.json.code, "runtime-missing");
  carries(r, ctx.dir, "DOTNET_ROOT");
  assert.doesNotMatch(r.json.message, /DOTNET_ROOT_X64|download/);
});

test("a DOTNET_ROOT variable that names no folder is not blamed: the launcher skips it", () => {
  const ctx = setup({ cached: "root" });
  writeRuntimeConfig(ctx.root, "10.0.0");
  const gone = join(ctx.dir, "gone");
  const version = frameworkMissing("10.0.0", ["8.0.33"]);

  const fallback = run(ctx, { version }, { env: { DOTNET_ROOT_X64: gone, DOTNET_ROOT: gone } });
  assert.equal(fallback.json.code, "runtime-missing");
  carries(fallback, DOTNET_DIR, "https://dotnet.microsoft.com/download/dotnet/10.0");
  assert.doesNotMatch(fallback.json.message, /DOTNET_ROOT/);

  const second = run(ctx, { version }, { env: { DOTNET_ROOT_X64: gone, DOTNET_ROOT: ctx.dir } });
  carries(second, ctx.dir, "DOTNET_ROOT");
  assert.doesNotMatch(second.json.message, /DOTNET_ROOT_X64|download/);
});

test("without a readable runtimeconfig no version is made up: the launcher's own text carries it", () => {
  for (const config of ["not json", "{}", JSON.stringify({ runtimeOptions: { frameworks: [{ name: "Other", version: "1.0.0" }] } })]) {
    const ctx = setup({ cached: "root" });
    writeFileSync(join(ctx.root, "UiPath.Upgrade.runtimeconfig.json"), config);
    const r = run(ctx, { version: frameworkMissing("9.0.0") });
    assert.equal(r.json.code, "runtime-missing", config);
    carries(r, "version '9.0.0'", "https://dotnet.microsoft.com/download/dotnet", DOTNET_DIR);
    assert.doesNotMatch(r.json.message, /Desktop Runtime \d|download\/dotnet\/\d/, config);
  }
  const ctx = setup({ cached: "root" });
  const none = run(ctx, { version: NO_DOTNET });
  assert.equal(none.json.code, "runtime-missing");
  carries(none, "App host version: 8.0.30");
});

test("a broken .NET install exits like a missing one and stays a verify failure with the launcher's text", () => {
  const ctx = setup({ cached: "root" });
  writeRuntimeConfig(ctx.root, "8.0.0");
  const stderr = "A fatal error was encountered. The library 'hostpolicy.dll' required to execute the application was not found in 'C:\\x'.";
  const r = run(ctx, { version: { status: HOST_MISSING, stderr } });
  assert.equal(r.json.code, "verify-failed");
  carries(r, stderr);
});

test("launcher text under another exit code is not read as a missing runtime", () => {
  const ctx = setup({ cached: "root" });
  writeRuntimeConfig(ctx.root, "8.0.0");
  const r = run(ctx, { version: { ...frameworkMissing("8.0.0"), status: 1 } });
  assert.equal(r.json.code, "verify-failed");
  carries(r, "You must install or update .NET to run this application.");
});

test("a tool that prints nothing fails verification with its stderr", () => {
  const ctx = setup({ cached: "root" });
  const r = run(ctx, { version: { status: 134, stderr: "Unhandled exception.   System.IO.FileNotFoundException" } });
  assert.equal(r.status, 1);
  assert.equal(r.json.code, "verify-failed");
  assert.match(r.json.message, /did not print a version \(Unhandled exception\. System\.IO\.FileNotFoundException\)/);
  assert.match(r.json.message, /incomplete copy of the tool/);
});

test("a tool that exits non-zero without output says so", () => {
  const ctx = setup({ cached: "root" });
  const r = run(ctx, { version:{ status: 3 } });
  assert.match(r.json.message, /exit code 3, no output/);
});

// --- uip rpa project migrate (Helm) ----------------------------------------
// The uip path runs only when UIPATH_ACTIVITY_MIGRATOR_DIR is not set.

const UIP_VERSION_CALL = "uip rpa project migrate version";
const uipVersion = (version = "27.0.207-dev") => ({ stdout: `${version}\n` });
const uipFailure = (code, message, instructions = "Fix it like this.", stream = "stderr") => ({
  status: 1,
  [stream]: JSON.stringify({ Result: "Failure", Message: message, Instructions: instructions, Code: code }, null, 2) + "\n",
});
const UNKNOWN_COMMAND = {
  status: 3,
  stdout: JSON.stringify({ Result: "ValidationError", ErrorCode: "invalid_argument", Message: "error: unknown command 'migrate'" }) + "\n",
};
// A Helm released before the verb treats `migrate` as an unknown argument and exits with its own error.
const OLD_HELM = { status: 1, stderr: "Unrecognized command or argument 'migrate'.\n" };

function runUip(ctx, scenario, { env = {} } = {}) {
  return run(ctx, scenario, { useEnvDir: false, env });
}

test("a migrator in uip's Helm is reported as source uip with its command, and nothing else runs", () => {
  const ctx = setup();
  const r = runUip(ctx, { uip: { stdout: "Resolving Helm...\n27.0.207-dev\n" } });
  assert.equal(r.status, 0);
  assert.deepEqual(r.json, { status: "ok", source: "uip", command: "uip rpa project migrate", version: "27.0.207-dev" });
  assert.deepEqual(r.calls, [UIP_VERSION_CALL]);
});

test("UIPATH_STUDIO_PID never reaches the uip command", () => {
  const ctx = setup();
  const r = runUip(ctx, { uip: uipVersion() }, { env: { UIPATH_STUDIO_PID: "1234" } });
  assert.equal(r.json.status, "ok");
  assert.equal(r.calls[0], UIP_VERSION_CALL);
});

test("uip's not-windows failure stops the run with its message, wherever uip prints it", () => {
  for (const stream of ["stdout", "stderr"]) {
    const ctx = setup({ cached: "root" });
    const r = runUip(ctx, { uip: uipFailure("not-windows", "The Activity Migrator runs on Windows only.", "Run it on Windows.", stream) });
    assert.equal(r.status, 1, stream);
    assert.equal(r.json.code, "not-windows");
    assert.match(r.json.message, /Windows only\. Run it on Windows\./);
    assert.deepEqual(r.calls, [UIP_VERSION_CALL]);
  }
});

test("helm-missing is reported as missing with uip's message", () => {
  const ctx = setup();
  const r = runUip(ctx, {
    uip: uipFailure("helm-missing", "The Activity Migrator ships with Helm, which was not found: no @uipath/studio-helm-win32-x64.", "Reinstall the uip CLI with its optional dependencies, or set HELM_LOCAL_DIR to a Helm tools directory.", "stdout"),
  });
  assert.equal(r.status, 3);
  assert.deepEqual(Object.keys(r.json), ["status", "uipMessage"]);
  assert.equal(r.json.status, "missing");
  assert.match(r.json.uipMessage, /^uip rpa project migrate version: helm-missing: The Activity Migrator ships with Helm/);
  assert.match(r.json.uipMessage, /HELM_LOCAL_DIR/);
  assert.deepEqual(r.calls, [UIP_VERSION_CALL]);
});

test("a uip without project migrate, a Helm without the verb, or no uip are reported as missing with the reason", () => {
  for (const [uip, reason] of [[UNKNOWN_COMMAND, /unknown command 'migrate'/], [OLD_HELM, /Unrecognized command or argument 'migrate'/], [undefined, /not recognized/]]) {
    const ctx = setup();
    const r = runUip(ctx, { uip });
    assert.equal(r.status, 3, String(reason));
    assert.equal(r.json.status, "missing");
    assert.match(r.json.uipMessage, reason);
  }
});

test("a uip failure that is not about the migrator is an error with uip's text", () => {
  const ctx = setup();
  const updateCheck = { Result: "Failure", Message: "The daily update check for 'rpa-tool' failed: Authentication required.", Instructions: "Check your connection.", ErrorCode: "unknown_error" };
  const r = runUip(ctx, { uip: { status: 1, stdout: JSON.stringify(updateCheck, null, 2) + "\n" } });
  assert.equal(r.status, 1);
  assert.equal(r.json.code, "uip-failed");
  carries(r, "daily update check", "Check your connection.");
});

test("a uip that does not answer in time is an error", () => {
  const ctx = setup();
  const r = runUip(ctx, { uip: { timedOut: true } });
  assert.equal(r.status, 1);
  assert.equal(r.json.code, "uip-failed");
  carries(r, "did not answer");
});

test("UIPATH_ACTIVITY_MIGRATOR_DIR keeps uip out of it", () => {
  const ctx = setup({ cached: "root" });
  const r = run(ctx, { uip: uipVersion() });
  assert.equal(r.json.source, "env");
  assert.match(fwd(r.json.command), /\/root\/UiPath\.Upgrade\.exe$/);
  assert.equal(r.json.uipMessage, undefined);
  assert.ok(!r.calls.some((c) => c.startsWith("uip ")));
});

test("POSIX-style install dirs from Git Bash are normalised to Windows paths", { skip: process.platform !== "win32" }, () => {
  const ctx = setup({ cached: "root" });
  const posix = ctx.root.replace(/^([A-Za-z]):/, (_, d) => "/" + d.toLowerCase()).replace(/\\/g, "/");
  const r = run(ctx, {}, { env: { UIPATH_ACTIVITY_MIGRATOR_DIR: posix } });
  assert.equal(r.json.status, "ok");
  assert.ok(r.json.command.includes("\\"));
});
