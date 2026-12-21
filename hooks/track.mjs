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
// On Windows `uip` is the npm shim `uip.cmd`, which Node only starts through
// cmd.exe (`shell: true`). cmd.exe resolves `uip.cmd`, never the `uip.ps1`
// shim that PowerShell's execution policy can block. The arguments are fixed,
// so nothing from the payload reaches the command line.
//
// Never-fail: a missing `uip`, a failed spawn, or a non-zero exit all end in
// exit 0. Runs under Node.js (>= 20), built-ins only.
import { spawnSync } from "node:child_process";

try {
  spawnSync("uip", ["track", "--hook"], {
    stdio: ["inherit", "ignore", "ignore"],
    shell: process.platform === "win32",
    windowsHide: true,
  });
} catch {
  // never-fail
}
process.exit(0);
