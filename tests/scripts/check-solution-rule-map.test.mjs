import assert from "node:assert/strict";
import { appendFileSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join, resolve } from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";

import { checkRuleMap, homeCounts, MAP_FILE, mapRows, skillItems, unmatchedRows } from "../../scripts/check-solution-rule-map.mjs";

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
    "## Critical Rules", "", "1. **Always use `--output json`.** Text.", "2. **Never hand-edit `.uipx`.** Text.", "",
    "## Workflow", "", "1. **Not a rule.** Numbered, but outside the two sections.", "",
    "## Anti-patterns", "", "1. **Hand-rolling REST.** Text.", "",
  ].join("\n"));
  write(root, "skills/uipath-solution/references/develop-solution.md", [
    "# Develop", "", "## Step 1: Create", "", "### `init` over a `.uipx`", "", "Text.", "",
    "## Variations and Gotchas", "", "### Refresh never removes", "", "```markdown", "### Not a heading", "```", "",
  ].join("\n"));
  write(root, "skills/uipath-solution/references/pack-and-deploy.md", "# Pack\n\n## Step 1\n\n### Not a gotcha\n\n## Variations and Gotchas\n\n### Units Mismatch\n");
  write(root, "skills/uipath-solution/references/scenarios/virtual-resource.md", "# Virtual\n");
  write(root, "preview/skills/uipath-solution/SKILL.md", "# Preview\n");
  write(root, "preview/skills/uipath-solution/references/pack-and-deploy.md", "# Pack\n");
  const P = "../../preview/skills/uipath-solution";
  write(root, "docs/guides/uipath-solution-rule-map.md", [
    "# Map", "", "| Item | Home | Where |", "|---|---|---|",
    "| rule: Always use `--output json`. | moved | `apply` parses output |",
    `| rule: Never hand-edit \`.uipx\`. | kept | [SKILL.md](${P}/SKILL.md#critical-rules) |`,
    `| anti-pattern: Hand-rolling REST. | kept | [SKILL.md](${P}/SKILL.md) |`,
    "| file: references/develop-solution.md | dropped | Rewritten |",
    `| file: references/pack-and-deploy.md | kept | [pack-and-deploy.md](${P}/references/pack-and-deploy.md), copied |`,
    "| file: references/scenarios/virtual-resource.md | moved | `queue()` |",
    "| heading: develop-solution.md § Step 1: Create | moved | `+ solution` |",
    "| heading: develop-solution.md § Step 1: Create › `init` over a `.uipx` | moved | `apply` step 2 |",
    "| heading: develop-solution.md § Variations and Gotchas | dropped | Section heading |",
    "| heading: develop-solution.md § Variations and Gotchas › Refresh never removes | moved | `?` line |",
    `| heading: pack-and-deploy.md § Variations and Gotchas › Units Mismatch | kept | [pack-and-deploy.md](${P}/references/pack-and-deploy.md) |`,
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

test("the repo's rule map gives every item of skills/uipath-solution one home", () => {
  assert.deepEqual(checkRuleMap(), []);
  const counts = homeCounts();
  assert.ok(counts.dropped + counts.moved + counts.kept >= skillItems().length);
});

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
  appendFileSync(join(f.skillDir, "references", "develop-solution.md"), "\n### Queues need a unique name\n\nText.\n");
  appendFileSync(join(f.skillDir, "references", "pack-and-deploy.md"), "\n### Feeds Need a Login\n");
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

test("a kept row whose preview file is gone fails the check", (t) => {
  const f = fixture(t);
  rmSync(join(f.previewDir, "references", "pack-and-deploy.md"));
  const problems = checkRuleMap(f);
  assert.equal(problems.length, 2, problems.join("\n"));
  assert.ok(problems.every((p) => p.includes("references/pack-and-deploy.md, which does not exist")), problems.join("\n"));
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
  appendFileSync(f.mapFile, "\n| rule: Always use `--output json`. | dropped | Twice |\n");
  assert.ok(checkRuleMap(f).some((p) => p.includes("listed twice: rule: Always use `--output json`.")));
});

test("the map is outside every shipped tree", () => {
  const rel = MAP_FILE.slice(REPO_ROOT.length + 1).split("\\").join("/");
  assert.match(rel, /^docs\//);
  const pkg = JSON.parse(readFileSync(join(REPO_ROOT, "package.json"), "utf8"));
  assert.ok(!pkg.files.some((entry) => rel.startsWith(entry)), `package.json files ships ${rel}`);
});
