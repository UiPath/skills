import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { appendFileSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join, resolve } from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";

import { checkRuleMap, MAP_FILE, MAP_REL, mapRows, ruleMapInScope, skillItems, unmatchedRows } from "../../scripts/check-solution-rule-map.mjs";

const REPO_ROOT = resolve(dirname(fileURLToPath(import.meta.url)), "../..");

function write(root, rel, text) {
  const file = join(root, ...rel.split("/"));
  mkdirSync(dirname(file), { recursive: true });
  writeFileSync(file, text);
}

/**
 * A small skill, its preview and a complete map, laid out as in the repo so the map's links resolve.
 * Synthetic on purpose: the cases below must not break when the real skill is reworded.
 */
function fixture(t) {
  const root = mkdtempSync(join(tmpdir(), "solution-rule-map-"));
  t.after(() => rmSync(root, { recursive: true, force: true }));
  write(root, "skills/uipath-solution/SKILL.md", [
    "---", "name: uipath-solution", "---", "", "# Solution", "",
    "## Critical Rules", "", "1. **Always use `--output json`.** Text.", "2. **Never hand-edit `.uipx`.** See [manual edits](references/scenarios/virtual-resource.md).", "",
    "## Workflow", "", "1. **Not a rule.** Numbered, but outside the two sections.", "",
    "## Anti-patterns", "", "1. **Hand-rolling REST.** Text.", "",
  ].join("\n"));
  write(root, "skills/uipath-solution/references/develop-solution.md", [
    "# Develop", "", "## Step 1: Create", "", "### `init` over a `.uipx`", "", "Text.", "",
    "## Variations and Gotchas", "", "### Refresh never removes", "", "```markdown", "### Not a heading", "```", "",
  ].join("\n"));
  write(root, "skills/uipath-solution/references/pack-and-deploy.md", "# Pack\n\n## Step 1\n\n### Not a gotcha\n\n## Variations and Gotchas\n\n### Units Mismatch\n");
  write(root, "skills/uipath-solution/references/scenarios/virtual-resource.md", "# Virtual\n");
  // The preview: a router holding the shared rule, a CLI route page under references/
  // holding main's CLI lines (links rewritten from there), and byte copies of main's pages.
  write(root, "preview/skills/uipath-solution/SKILL.md", "# Preview\n\n## Anti-patterns\n\n1. **Hand-rolling REST.** Text.\n");
  write(root, "preview/skills/uipath-solution/references/cli-route.md", [
    "# CLI route", "", "1. **Always use `--output json`.** Text.", "2. **Never hand-edit `.uipx`.** See [manual edits](scenarios/virtual-resource.md).", "",
  ].join("\n"));
  for (const rel of ["references/develop-solution.md", "references/pack-and-deploy.md", "references/scenarios/virtual-resource.md"]) {
    write(root, `preview/skills/uipath-solution/${rel}`, readFileSync(join(root, "skills/uipath-solution", rel), "utf8"));
  }
  const P = "../../preview/skills/uipath-solution";
  const cli = (rel) => `kept | [${rel.split("/").pop()}](${P}/${rel})`;
  write(root, "docs/guides/uipath-solution-rule-map.md", [
    "# Map", "", "| Item | SDK route | Where | CLI route | Where |", "|---|---|---|---|---|",
    `| rule: Always use \`--output json\`. | moved | \`apply\` parses output | ${cli("references/cli-route.md")} |`,
    `| rule: Never hand-edit \`.uipx\`. | kept | [SKILL.md](${P}/SKILL.md#critical-rules) | ${cli("references/cli-route.md")} |`,
    `| anti-pattern: Hand-rolling REST. | kept | [SKILL.md](${P}/SKILL.md) | ${cli("SKILL.md")} |`,
    `| file: references/develop-solution.md | dropped | Rewritten | ${cli("references/develop-solution.md")} |`,
    `| file: references/pack-and-deploy.md | kept | [pack-and-deploy.md](${P}/references/pack-and-deploy.md), copied | ${cli("references/pack-and-deploy.md")} |`,
    `| file: references/scenarios/virtual-resource.md | moved | \`queue()\` | ${cli("references/scenarios/virtual-resource.md")} |`,
    `| heading: develop-solution.md § Step 1: Create | moved | \`+ solution\` | ${cli("references/develop-solution.md")} |`,
    `| heading: develop-solution.md § Step 1: Create › \`init\` over a \`.uipx\` | moved | \`apply\` step 2 | ${cli("references/develop-solution.md")} |`,
    `| heading: develop-solution.md § Variations and Gotchas | dropped | Section heading | ${cli("references/develop-solution.md")} |`,
    `| heading: develop-solution.md § Variations and Gotchas › Refresh never removes | moved | \`?\` line | ${cli("references/develop-solution.md")} |`,
    `| heading: pack-and-deploy.md § Variations and Gotchas › Units Mismatch | kept | [pack-and-deploy.md](${P}/references/pack-and-deploy.md) | ${cli("references/pack-and-deploy.md")} |`,
    "", "| Section | Home |", "|---|---|", "| Not an item row | anything |", "",
    "```", "| heading: develop-solution.md § Inside a fence | moved | ignored |", "```", "",
  ].join("\n"));
  return {
    skillDir: join(root, "skills", "uipath-solution"),
    previewDir: join(root, "preview", "skills", "uipath-solution"),
    mapFile: join(root, "docs", "guides", "uipath-solution-rule-map.md"),
  };
}

function edit(file, from, to) {
  const text = readFileSync(file, "utf8");
  assert.ok(text.includes(from), `fixture text not found in ${file}: ${from}`);
  writeFileSync(file, text.replace(from, to));
}

test("the fixture map is complete, and its items are the ones the rules name", (t) => {
  const f = fixture(t);
  assert.deepEqual(checkRuleMap(f), []);
  assert.deepEqual(unmatchedRows(f), []);
  assert.deepEqual(skillItems(f.skillDir), [
    "rule: Always use `--output json`.",
    "rule: Never hand-edit `.uipx`.",
    "anti-pattern: Hand-rolling REST.",
    "file: references/develop-solution.md",
    "heading: develop-solution.md § Step 1: Create",
    "heading: develop-solution.md § Step 1: Create › `init` over a `.uipx`",
    "heading: develop-solution.md § Variations and Gotchas",
    "heading: develop-solution.md § Variations and Gotchas › Refresh never removes",
    "file: references/pack-and-deploy.md",
    "heading: pack-and-deploy.md § Variations and Gotchas › Units Mismatch",
    "file: references/scenarios/virtual-resource.md",
  ]);
  assert.equal(mapRows(readFileSync(f.mapFile, "utf8")).length, 11);
});

test("a new gotcha heading the map does not list fails the check", (t) => {
  const f = fixture(t);
  for (const dir of [f.skillDir, f.previewDir]) {  // main's change, ported to the byte copies
    appendFileSync(join(dir, "references", "develop-solution.md"), "\n### Queues need a unique name\n\nText.\n");
    appendFileSync(join(dir, "references", "pack-and-deploy.md"), "\n### Feeds Need a Login\n");
  }
  assert.deepEqual(checkRuleMap(f), [
    "not in the rule map: heading: develop-solution.md § Variations and Gotchas › Queues need a unique name",
    "not in the rule map: heading: pack-and-deploy.md § Variations and Gotchas › Feeds Need a Login",
  ]);
});

test("a new critical rule, anti-pattern or reference file fails the check", (t) => {
  const f = fixture(t);
  const skill = join(f.skillDir, "SKILL.md");
  edit(skill, "\n## Workflow", "3. **Never pack a solution twice.** Text.\n\n## Workflow");
  appendFileSync(skill, "2. **Deploying from a laptop.** Text.\n");
  write(f.skillDir, "references/scenarios/new-scenario.md", "# New\n");
  assert.deepEqual(checkRuleMap(f), [
    "not in the rule map: rule: Never pack a solution twice.",
    "not in the rule map: anti-pattern: Deploying from a laptop.",
    "not in the rule map: file: references/scenarios/new-scenario.md",
  ]);
});

test("a reworded rule fails until the map row is updated; the old row is only a note", (t) => {
  const f = fixture(t);
  edit(join(f.skillDir, "SKILL.md"), "**Never hand-edit `.uipx`.**", "**Never edit `.uipx` by hand.**");
  assert.deepEqual(checkRuleMap(f), ["not in the rule map: rule: Never edit `.uipx` by hand."]);
  const notes = unmatchedRows(f);
  assert.equal(notes.length, 1);
  assert.match(notes[0], /: rule: Never hand-edit `\.uipx`\.$/);
});

test("a kept row whose preview file is gone fails the check, on both routes", (t) => {
  const f = fixture(t);
  rmSync(join(f.previewDir, "references", "pack-and-deploy.md"));
  const problems = checkRuleMap(f);
  assert.equal(problems.length, 4, problems.join("\n"));
  assert.ok(problems.every((p) => p.includes("references/pack-and-deploy.md, which does not exist")), problems.join("\n"));
});

test("the CLI route must hold main's own line, links rewritten for its folder", (t) => {
  const f = fixture(t);
  edit(join(f.previewDir, "references", "cli-route.md"), "**Always use `--output json`.** Text.", "**Always use `--output json`.** Reworded.");
  edit(join(f.previewDir, "references", "cli-route.md"), "(scenarios/virtual-resource.md)", "(references/scenarios/virtual-resource.md)");
  const problems = checkRuleMap(f);
  assert.deepEqual(problems.map((p) => p.replace(/^[^:]+:\d+: /, "")), [
    "references/cli-route.md does not hold main's line for rule: Always use `--output json`. (copy it from SKILL.md, or run the sync script)",
    "references/cli-route.md does not hold main's line for rule: Never hand-edit `.uipx`. (copy it from SKILL.md, or run the sync script)",
  ]);
});

test("a reference page the CLI route keeps must be the byte copy at main's path", (t) => {
  const f = fixture(t);
  writeFileSync(join(f.previewDir, "references", "develop-solution.md"), "# Develop, SDK edition\n");
  edit(f.mapFile, `| file: references/scenarios/virtual-resource.md | moved | \`queue()\` | kept | [virtual-resource.md](../../preview/skills/uipath-solution/references/scenarios/virtual-resource.md) |`,
    "| file: references/scenarios/virtual-resource.md | moved | `queue()` | kept | [pack-and-deploy.md](../../preview/skills/uipath-solution/references/pack-and-deploy.md) |");
  const problems = checkRuleMap(f).map((p) => p.replace(/^[^:]+:\d+: /, ""));
  assert.equal(problems.filter((p) => p.startsWith("references/develop-solution.md is not a byte copy")).length, 5, problems.join("\n"));
  assert.ok(problems.includes("the CLI route keeps references/scenarios/virtual-resource.md as a byte copy at the same path; link references/scenarios/virtual-resource.md, not references/pack-and-deploy.md: file: references/scenarios/virtual-resource.md"));
});

test("a CLI route home other than kept, or with no link, fails the check", (t) => {
  const f = fixture(t);
  edit(f.mapFile, "| `apply` parses output | kept | [cli-route.md]", "| `apply` parses output | dropped | [cli-route.md]");
  edit(f.mapFile, "| Rewritten | kept | [develop-solution.md](../../preview/skills/uipath-solution/references/develop-solution.md) |", "| Rewritten | kept | develop-solution.md |");
  const problems = checkRuleMap(f);
  assert.ok(problems.some((p) => p.includes('its home must be "kept", not "dropped": rule: Always use `--output json`.')), problems.join("\n"));
  assert.ok(problems.some((p) => p.includes("the CLI route column must link the preview file that keeps it: file: references/develop-solution.md")), problems.join("\n"));
});

test("a row with an unknown home, no reason, or a kept row with no preview link fails the check", (t) => {
  const f = fixture(t);
  edit(f.mapFile, "| file: references/scenarios/virtual-resource.md | moved |", "| file: references/scenarios/virtual-resource.md | maybe |");
  edit(f.mapFile, "| file: references/develop-solution.md | dropped | Rewritten |", "| file: references/develop-solution.md | dropped |  |");
  edit(f.mapFile, "| anti-pattern: Hand-rolling REST. | kept | [SKILL.md](", "| anti-pattern: Hand-rolling REST. | kept | SKILL.md (");
  const problems = checkRuleMap(f);
  assert.equal(problems.length, 3, problems.join("\n"));
  assert.ok(problems.some((p) => p.includes('home must be one of dropped, moved, kept, not "maybe"')));
  assert.ok(problems.some((p) => p.includes("says dropped but not where or why")));
  assert.ok(problems.some((p) => p.includes("a kept row must link the preview file") && p.endsWith("anti-pattern: Hand-rolling REST.")));
});

test("a row listed twice fails the check", (t) => {
  const f = fixture(t);
  appendFileSync(f.mapFile, "\n| rule: Always use `--output json`. | dropped | Twice | kept | [cli-route.md](../../preview/skills/uipath-solution/references/cli-route.md) |\n");
  assert.ok(checkRuleMap(f).some((p) => p.includes("listed twice: rule: Always use `--output json`.")));
});

test("the map is outside every shipped tree", () => {
  const rel = MAP_FILE.slice(REPO_ROOT.length + 1).split("\\").join("/");
  assert.match(rel, /^docs\//);
  const pkg = JSON.parse(readFileSync(join(REPO_ROOT, "package.json"), "utf8"));
  assert.ok(!pkg.files.some((entry) => rel.startsWith(entry)), `package.json files ships ${rel}`);
});

/**
 * CI runs the check against the repo's own skill only when a solution file changed. The
 * repo's map is not checked here: in an unscoped test, a solution PR merged on an older
 * green run would turn every later PR red, in any area of the repo.
 */
test("--changed-since scope: either solution tree, the marker or the map; nothing else", (t) => {
  const f = fixture(t);
  const root = dirname(dirname(f.skillDir));
  const git = (...args) => {
    const r = spawnSync("git", ["-c", "user.name=t", "-c", "user.email=t@example.invalid", ...args], { cwd: root, encoding: "utf8" });
    assert.equal(r.status, 0, r.stderr);
    return r.stdout.trim();
  };
  const commitFile = (rel, text) => {
    write(root, rel, text);
    git("add", "-A");
    git("commit", "-q", "-m", rel);
  };
  git("init", "-q");
  commitFile("README.md", "base\n");
  const cases = [
    ["README.md", false],
    [".github/workflows/x.yml", false],
    ["skills/uipath-solution-other/SKILL.md", false],
    ["skills/uipath-solution/references/pack-and-deploy.md", true],
    ["preview/skills/uipath-solution/SKILL.md", true],
    ["preview/skills/uipath-solution.upstream.json", true],
    [MAP_REL, true],
  ];
  for (const [rel, want] of cases) {
    const since = git("rev-parse", "HEAD");
    commitFile(rel, `changed ${rel}\n`);
    assert.equal(ruleMapInScope({ root, since }), want, rel);
  }
});
