import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";

const HOOK = join(dirname(fileURLToPath(import.meta.url)), "..", "..", "hooks", "suggest-permissions.mjs");
const NUDGE = "uipath: To skip 25+ approval prompts per uip build, run: /uipath:install-permissions";
const RETIRE_NUDGE =
  "uipath: Your allowlist has uip group rules that also approve writes and remote commands. To replace them, run: /uipath:install-permissions";

/** Runs the hook in a sandbox: empty HOME, empty cwd, no project dir unless given. */
function run({ env = {}, setup, source = "startup" } = {}) {
  const root = mkdtempSync(join(tmpdir(), "sp-"));
  const home = join(root, "home");
  const cwd = join(root, "cwd");
  mkdirSync(home, { recursive: true });
  mkdirSync(cwd, { recursive: true });
  setup?.({ root, home, cwd });
  const base = { PATH: process.env.PATH, SystemRoot: process.env.SystemRoot, HOME: home, USERPROFILE: home };
  if (process.env.NODE_V8_COVERAGE) base.NODE_V8_COVERAGE = process.env.NODE_V8_COVERAGE;
  try {
    const result = spawnSync(process.execPath, [HOOK], {
      cwd,
      encoding: "utf8",
      input: JSON.stringify({ hook_event_name: "SessionStart", source }),
      env: { ...base, CLAUDE_PLUGIN_ROOT: join(root, "plugin"), ...env },
    });
    return { ...result, root, home, cwd };
  } finally {
    rmSync(root, { recursive: true, force: true });
  }
}

const assertShown = (result, message) => {
  assert.equal(result.status, 0);
  assert.deepEqual(JSON.parse(result.stdout), { systemMessage: message });
  assert.equal(result.stderr, "");
};

const assertSilent = (result) => {
  assert.equal(result.status, 0);
  assert.equal(result.stdout, "");
  assert.equal(result.stderr, "");
};

const writeSettings = (dir, name, content) => {
  mkdirSync(join(dir, ".claude"), { recursive: true });
  writeFileSync(join(dir, ".claude", name), content);
};

test("outside a Claude plugin context the hook stays silent", () => {
  const result = run({ env: { CLAUDE_PLUGIN_ROOT: "" } });
  assertSilent(result);
});

test("Codex sessions (PLUGIN_ROOT set) stay silent", () => {
  const result = run({ env: { PLUGIN_ROOT: "/codex" } });
  assertSilent(result);
});

test("no uip allowlist anywhere: shows the one-line nudge to the user and exits 0", () => {
  const result = run();
  assertShown(result, NUDGE);
});

test("settings files that do not mention uip still get the nudge", () => {
  const result = run({
    setup: ({ cwd, home }) => {
      writeSettings(cwd, "settings.json", JSON.stringify({ permissions: { allow: ["Bash(git status)"] } }));
      writeSettings(home, "settings.json", "{ not even json");
    },
  });
  assertShown(result, NUDGE);
});

for (const [where, place] of [
  ["the working directory's settings.local.json", ({ cwd }) => writeSettings(cwd, "settings.local.json", '{"permissions":{"allow":["Bash(uip:*)"]}}')],
  ["the working directory's settings.json", ({ cwd }) => writeSettings(cwd, "settings.json", '{"permissions":{"deny":["Bash(uip rpa delete:*)"]}}')],
  ["the user's home settings.json", ({ home }) => writeSettings(home, "settings.json", '{"permissions":{"ask":["Bash(uip login)"]}}')],
]) {
  test(`a uip rule in ${where} (allow, ask or deny) silences the nudge`, () => {
    const result = run({ setup: place });
    assertSilent(result);
  });
}

test("a CLAUDE_PROJECT_DIR without settings still gets the nudge", () => {
  const result = run({ env: { CLAUDE_PROJECT_DIR: join(tmpdir(), "sp-does-not-exist") } });
  assertShown(result, NUDGE);
});

test("a uip rule in CLAUDE_PROJECT_DIR settings silences the nudge", () => {
  const project = mkdtempSync(join(tmpdir(), "sp-proj-"));
  try {
    writeSettings(project, "settings.local.json", '{"permissions":{"allow":["Bash(uip:*)"]}}');
    const result = run({ env: { CLAUDE_PROJECT_DIR: project } });
    assertSilent(result);
  } finally {
    rmSync(project, { recursive: true, force: true });
  }
});

test("a retired group rule in allow prints the replace nudge", () => {
  const result = run({
    setup: ({ home }) =>
      writeSettings(home, "settings.json", '{"permissions":{"allow":["Bash(uip login status *)","Bash(uip rpa *)"]}}'),
  });
  assertShown(result, RETIRE_NUDGE);
});

test("a retired group rule in any candidate file wins over a current allowlist in another", () => {
  const result = run({
    setup: ({ cwd, home }) => {
      writeSettings(cwd, "settings.local.json", '{"permissions":{"allow":["Bash(uip rpa build *)"]}}');
      writeSettings(home, "settings.json", '{"permissions":{"allow":["Bash(uip is *)"]}}');
    },
  });
  assertShown(result, RETIRE_NUDGE);
});

test("a retired group rule in deny or ask is the user's decision and stays silent", () => {
  const result = run({
    setup: ({ cwd }) =>
      writeSettings(cwd, "settings.json", '{"permissions":{"deny":["Bash(uip rpa *)"],"ask":["Bash(uip is *)"]}}'),
  });
  assertSilent(result);
});

for (const source of ["resume", "clear", "compact", "fork"]) {
  test(`a session that starts from ${source} does not repeat the nudge`, () => {
    assertSilent(run({ source }));
  });
}
