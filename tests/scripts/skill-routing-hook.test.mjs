import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { existsSync, readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";

const root = fileURLToPath(new URL("../../", import.meta.url));
const script = "skill-routing.mjs";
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

test("the skill directory runs synchronously at session start only", () => {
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
  assert.match(hint, /^For UiPath tasks only,.*before.*project files.*empty/i);
  assert.doesNotMatch(hint, /private-session/);
  assert.ok(hint.length <= 3000, `SessionStart adds ${hint.length} characters`);
});

test("every shipped skill has one concise routing hint", () => {
  const { additionalContext } = JSON.parse(run({ CLAUDE_PLUGIN_ROOT: root })).hookSpecificOutput;
  const skills = readdirSync(join(root, "skills"))
    .filter((name) => existsSync(join(root, "skills", name, "SKILL.md")))
    .sort();
  const [, ...lines] = additionalContext.split("\n");
  const routes = lines.map((line) => {
    assert.match(line, /^uipath-[a-z0-9-]+: \S/);
    return line.split(": ")[0];
  });
  assert.deepEqual(routes.sort(), skills);
});

test("overlapping requests have distinct routes by intent", () => {
  const { additionalContext } = JSON.parse(run({ CLAUDE_PLUGIN_ROOT: root })).hookSpecificOutput;
  assert.match(additionalContext, /^uipath-extension: .*community node.*gate.*adopt.*functions as nodes.*index.*node manifest/im);
  assert.match(additionalContext, /^uipath-functions: .*standalone.*function/im);
  assert.match(additionalContext, /^uipath-maestro-flow: .*\.flow/im);
  assert.match(additionalContext, /^uipath-human-in-the-loop: .*author.*approval/im);
  assert.match(additionalContext, /^uipath-tasks: .*assign.*complete/im);
  assert.match(additionalContext, /^uipath-planner: .*write.*genome/im);
  assert.match(additionalContext, /^uipath-genome: .*build.*existing.*genome/im);
});

test("Codex compatibility hooks and non-plugin invocations stay silent", () => {
  assert.equal(run({ CLAUDE_PLUGIN_ROOT: root, PLUGIN_ROOT: root }), "");
  assert.equal(run({}), "");
});
