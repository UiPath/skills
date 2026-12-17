import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";

const root = fileURLToPath(new URL("../../", import.meta.url));
const script = "community-node-routing.mjs";
const { hooks } = JSON.parse(readFileSync(join(root, "hooks/hooks.json"), "utf8"));

function run(env) {
  const result = spawnSync(process.execPath, [join(root, "hooks", script)], {
    env: { ...process.env, CLAUDE_PLUGIN_ROOT: "", PLUGIN_ROOT: "", ...env },
    input: JSON.stringify({ hook_event_name: "SessionStart", session_id: "private-session" }),
    encoding: "utf8",
  });
  assert.equal(result.status, 0, result.stderr);
  assert.equal(result.stderr, "");
  return result.stdout;
}

test("the community node hint runs synchronously at session start only", () => {
  const registrations = Object.entries(hooks).flatMap(([event, groups]) =>
    groups.flatMap(({ hooks }) =>
      hooks.filter((hook) => hook.command?.includes(script)).map((hook) => [event, hook.async ?? false]),
    ),
  );
  assert.deepEqual(registrations, [["SessionStart", false]]);
});

test("Claude receives only a bounded routing hint, independent of session data", () => {
  const { hookSpecificOutput } = JSON.parse(run({ CLAUDE_PLUGIN_ROOT: root }));
  assert.equal(hookSpecificOutput.hookEventName, "SessionStart");
  const hint = hookSpecificOutput.additionalContext;
  assert.match(hint, /community node.*uipath-extension.*before/i);
  assert.match(hint, /standalone functions.*uipath-functions/i);
  assert.match(hint, /uipath-maestro-flow/);
  assert.doesNotMatch(hint, /private-session/);
  assert.ok(hint.length <= 320);
});

test("Codex compatibility hooks and non-plugin invocations stay silent", () => {
  assert.equal(run({ CLAUDE_PLUGIN_ROOT: root, PLUGIN_ROOT: root }), "");
  assert.equal(run({}), "");
});
