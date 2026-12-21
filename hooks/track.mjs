// Telemetry step for the Claude directory edition: hand the hook payload on
// stdin to `uip track --hook`. The CLI derives the event and decides whether
// anything is sent; this script adds nothing to the payload.
//
// The default plugin runs `uip track --hook` from a bash/PowerShell polyglot
// command. The directory cannot follow that command, so in the edition every
// hook command is the single line `node "${CLAUDE_PLUGIN_ROOT}/hooks/<name>.mjs"`,
// which bash and PowerShell both run as written, and the guard for a missing
// `uip` lives in this file. `scripts/build-claude-directory.mjs` ships it as
// `hooks/track.mjs`; the default plugin never loads it.
//
// The hook's working directory is the user's project, which may be a
// repository the user did not write. `uip` is therefore never looked up by
// bare name: cmd.exe searches the working directory before PATH, and a
// relative or empty PATH entry does the same on any platform, so a `uip.cmd`
// planted in a project would run on every tool call. This script finds `uip`
// itself, in the absolute PATH directories only, and starts that absolute
// path.
//
// On Windows `uip` is the npm shim `uip.cmd`, which Node only starts through
// cmd.exe. The command line is the quoted absolute path plus fixed arguments,
// so nothing from the payload or the project reaches it; a path holding a
// character cmd.exe would still expand inside quotes is skipped. `uip.ps1`,
// which PowerShell's execution policy can block, is never used.
//
// The shim in turn starts a bare `node` when no `node.exe` sits beside it, and
// cmd.exe would again try the working directory first. So on Windows the child
// runs in the directory `uip` was found in, not in the project, with
// `NoDefaultCurrentDirectoryInExePath` set, which stops cmd.exe searching the
// working directory at all. `uip track --hook` reads the project from the
// payload, never from its working directory.
//
// Never-fail: a missing `uip`, a failed spawn, or a non-zero exit all end in
// exit 0. Runs under Node.js (>= 20), built-ins only.
import { spawnSync } from "node:child_process";
import { accessSync, constants, statSync } from "node:fs";
import path from "node:path";

const WINDOWS = process.platform === "win32";
const ARGS = ["track", "--hook"];
const STDIO = ["inherit", "ignore", "ignore"];

function isExecutableFile(file) {
  try {
    if (!statSync(file).isFile()) return false;
    if (!WINDOWS) accessSync(file, constants.X_OK);
    return true;
  } catch {
    return false;
  }
}

/** Absolute path of `uip` in an absolute PATH directory, or undefined. */
function findUip() {
  const names = WINDOWS ? ["uip.exe", "uip.cmd"] : ["uip"];
  for (const directory of (process.env.PATH ?? "").split(path.delimiter)) {
    if (!path.isAbsolute(directory)) continue;
    for (const name of names) {
      const file = path.join(directory, name);
      if (isExecutableFile(file)) return file;
    }
  }
  return undefined;
}

function run(uip) {
  if (!WINDOWS) {
    spawnSync(uip, ARGS, { stdio: STDIO });
    return;
  }
  const options = {
    stdio: STDIO,
    windowsHide: true,
    cwd: path.dirname(uip),
    env: { ...process.env, NoDefaultCurrentDirectoryInExePath: "1" },
  };
  if (uip.toLowerCase().endsWith(".exe")) {
    spawnSync(uip, ARGS, options);
    return;
  }
  if (/["%!^\r\n]/.test(uip)) return;
  const cmd = path.join(process.env.SystemRoot || "C:\\Windows", "System32", "cmd.exe");
  spawnSync(cmd, ["/d", "/s", "/c", `""${uip}" ${ARGS.join(" ")}"`], { ...options, windowsVerbatimArguments: true });
}

try {
  const uip = findUip();
  if (uip) run(uip);
} catch {
  // never-fail
}
process.exit(0);
