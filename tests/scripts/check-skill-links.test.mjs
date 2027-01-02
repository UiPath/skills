import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";

const CHECKER = fileURLToPath(new URL("../../scripts/check-skill-links.mjs", import.meta.url));
const SKILL = "skills/uipath-maestro-bpmn";

/** A repo root holding the given `relative path -> text` files. */
function tree(files) {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), "skill-links-"));
  for (const [relative, text] of Object.entries(files)) {
    if (text === undefined) continue;
    const target = path.join(root, relative);
    fs.mkdirSync(path.dirname(target), { recursive: true });
    fs.writeFileSync(target, text);
  }
  return root;
}

function run(files) {
  const result = spawnSync(process.execPath, [CHECKER, tree(files)], { encoding: "utf8" });
  return { status: result.status, out: result.stdout + result.stderr };
}

/** A link from a skill to `#<fragment>` under `heading`. */
function linkTo(heading, fragment) {
  return {
    [`${SKILL}/SKILL.md`]: `# Skill\n\n[go](references/r.md#${fragment})\n`,
    [`${SKILL}/references/r.md`]: `${heading}\n\nbody\n`,
  };
}

test("a dead anchor fails the run", () => {
  const { status, out } = run(linkTo("## Variables", "variables-gone"));
  assert.equal(status, 1);
  assert.match(out, /1 dead anchor\(s\)/);
  assert.match(out, /SKILL\.md:3 -> references\/r\.md#variables-gone/);
});

test("a dead anchor fails the run in every skill, classic tree and flavor", () => {
  for (const files of [
    {
      "skills/uipath-platform/SKILL.md": "# Skill\n\n[go](references/r.md#gone)\n",
      "skills/uipath-platform/references/r.md": "## Here\n",
    },
    {
      "skill-flavors/sw/uipath-flow/.canonical": "classic\n",
      "skills/uipath-flow/SKILL.md": "# Flow\n",
      "classic/skills/uipath-flow/SKILL.md": "# Flow v1\n\n[go](references/r.md#gone)\n",
      "classic/skills/uipath-flow/references/r.md": "## Here\n",
    },
    {
      "skills/uipath-a/SKILL.md": "# A\n\n[x](references/r.md#step-2)\n",
      "skills/uipath-a/references/r.md": `# R\n\n${blockOf("steps", "## Step 2")}`,
      "skill-flavors/sw/uipath-a/references/r.md": blockOf("steps", "## Something else"),
    },
  ]) {
    const { status, out } = run(files);
    assert.equal(status, 1, out);
    assert.match(out, /1 dead anchor\(s\):/);
    assert.doesNotMatch(out, /not enforced/);
  }
});

test("slugs follow GitHub's rules", () => {
  const cases = [
    ["## Variables (`bpmn:variables`)", "variables-bpmnvariables"],
    ["## Script tasks — Jint authoring contract", "script-tasks--jint-authoring-contract"],
    ["## 7. Use `UIP_LOG_LEVEL=info` for debug runs", "7-use-uip_log_levelinfo-for-debug-runs"],
    ["### Relevance Check → `LC_GUARDRAIL_MISAPPLIED`", "relevance-check--lc_guardrail_misapplied"],
    ["## Aggregated loop output (`$vars.<loopId>.output`)", "aggregated-loop-output-varsloopidoutput"],
    ["## Step 11a: Pull a change (`--source remote`)", "step-11a-pull-a-change---source-remote"],
    // Raw HTML renders as nothing. `<N>` is a tag; `<STAGE_NAME>` is not
    // (`_` is not allowed in a tag name), so it stays as text. Checked against
    // github.com's rendered ids for the planner's case-sdd-template.md.
    ["### Stage <N>: <STAGE_NAME> (`<stage_id>`)", "stage--stage_name-stage_id"],
    ["### Secondary Stage: <SECONDARY_STAGE_NAME> (`<stage_id>`)", "secondary-stage-secondary_stage_name-stage_id"],
    ["## Use <b>bold</b> <br/> here", "use-bold--here"],
    // A tag-shaped name inside a code span is text, not a tag; an autolink is
    // not a tag either. Expected ids read from github.com's rendered page.
    ["## Use `<b>` here", "use-b-here"],
    ["## Use `<b>` and <i>x</i>", "use-b-and-x"],
    ["## See <https://x.io> now", "see-httpsxio-now"],
    ["### Stage 1: Intake (`stage_1`)", "stage-1-intake-stage_1"],
  ];
  for (const [heading, fragment] of cases) {
    const { status, out } = run(linkTo(heading, fragment));
    assert.equal(status, 0, `${heading} should slug to #${fragment}\n${out}`);
  }
});

test("a raw HTML tag in a heading adds nothing to the slug", () => {
  const { status, out } = run(linkTo("### Stage <N>: <NAME>", "stage-n-name"));
  assert.equal(status, 1, out);
  assert.match(out, /#stage-n-name/);
});

test("a repeated heading takes the -1 suffix", () => {
  assert.equal(run(linkTo("## Notes\n\ntext\n\n## Notes", "notes-1")).status, 0);
  assert.equal(run(linkTo("## Notes\n\ntext\n\n## Notes", "notes-2")).status, 1);
});

test("headings and links inside fences and inline code are ignored", () => {
  assert.equal(run(linkTo("```\n## Fenced\n```", "fenced")).status, 1);
  const { status } = run({
    [`${SKILL}/SKILL.md`]: "# Skill\n\nFormat `[Red](#,##0)` applies.\n",
  });
  assert.equal(status, 0);
});

test("an `<a name>` target counts as an anchor", () => {
  assert.equal(run(linkTo('<a name="Manual"></a>', "manual")).status, 0);
});

test("a fragment on a missing file reports the file, not the anchor", () => {
  const { status, out } = run({
    [`${SKILL}/SKILL.md`]: "# Skill\n\n[go](references/absent.md#any)\n",
  });
  assert.equal(status, 1);
  assert.match(out, /1 broken link\(s\)/);
  assert.doesNotMatch(out, /dead anchor\(s\):/);
});

test("a malformed % escape is reported as a broken link", () => {
  for (const link of ["references/r%zz.md", "references/r.md#bad%zz"]) {
    const { status, out } = run({
      [`${SKILL}/SKILL.md`]: `# Skill\n\n[go](${link})\n`,
      [`${SKILL}/references/r.md`]: "## Here\n",
    });
    assert.equal(status, 1, out);
    assert.match(out, /1 broken link\(s\)/);
    assert.match(out, /malformed % escape/);
  }
});

// A pinned skill is composed from classic/skills in the pinning flavor and from
// skills/ everywhere else, so a link into it from another skill must land in both.
const PINNED = {
  "skill-flavors/sw/uipath-flow/.canonical": "classic\n",
  "skill-flavors/sw/uipath-flow/SKILL.md": "<!--skill-flavor:x:start-->\n[r](references/old.md)\n<!--skill-flavor:x:end-->\n",
  "skills/uipath-flow/SKILL.md": "# Flow\n\n[r](references/new.md)\n",
  "skills/uipath-flow/references/new.md": "# New\n",
  "classic/skills/uipath-flow/SKILL.md": "# Flow v1\n\n[r](references/old.md)\n",
  "classic/skills/uipath-flow/references/old.md": "# Old\n",
};

test("pinned-skill flavor and classic links resolve against the classic tree", () => {
  const { status, out } = run(PINNED);
  assert.equal(status, 0, out);
});

test("a cross-skill link into a pinned skill must resolve in both generations", () => {
  const onlyNew = run({ ...PINNED, "skills/uipath-other/SKILL.md": "[x](../uipath-flow/references/new.md)\n" });
  assert.equal(onlyNew.status, 1);
  assert.match(onlyNew.out, /no such file in the classic tree the sw flavor\(s\) compose/);

  const both = run({
    ...PINNED,
    "skills/uipath-flow/references/shared.md": "# S\n",
    "classic/skills/uipath-flow/references/shared.md": "# S\n",
    "skills/uipath-other/SKILL.md": "[x](../uipath-flow/references/shared.md)\n",
  });
  assert.equal(both.status, 0, both.out);
});

test("an anchor into a pinned skill must land in both generations", () => {
  const { status, out } = run({
    ...PINNED,
    "skills/uipath-flow/references/shared.md": "# S\n\n## Step 6a\n",
    "classic/skills/uipath-flow/references/shared.md": "# S\n",
    "skills/uipath-other/SKILL.md": "# Other\n\n[x](../uipath-flow/references/shared.md#step-6a)\n",
  });
  assert.equal(status, 1, "a cross-generation dead anchor fails");
  assert.match(out, /shared\.md#step-6a \(in the classic tree the sw flavor\(s\) compose\)/);
});

test("a canonical link inside a block every pinning flavor overrides needs only the current tree", () => {
  const block = (body) => `<!--skill-flavor:flow-pointer:start-->\n${body}\n<!--skill-flavor:flow-pointer:end-->\n`;
  const files = {
    ...PINNED,
    "skills/uipath-other/SKILL.md": `# Other\n\n${block("[x](../uipath-flow/references/new.md)")}`,
  };
  const withoutOverride = run(files);
  assert.equal(withoutOverride.status, 1, "a flavor that composes the block still needs the classic target");
  assert.match(withoutOverride.out, /no such file in the classic tree/);

  const overridden = run({
    ...files,
    "skill-flavors/sw/uipath-other/SKILL.md": block("[x](../uipath-flow/references/old.md)"),
  });
  assert.equal(overridden.status, 0, overridden.out);
});

// Each composition resolves a link with its OWN pins (Copilot review, #3625).
test("a classic source resolves each target with the pins of the flavor that ships it", () => {
  const files = {
    // flavor a pins uipath-a only; flavor b pins uipath-b only
    "skill-flavors/a/uipath-a/.canonical": "classic\n",
    "skill-flavors/a/uipath-a/SKILL.md": "<!--skill-flavor:x:start-->\ny\n<!--skill-flavor:x:end-->\n",
    "skill-flavors/b/uipath-b/.canonical": "classic\n",
    "skill-flavors/b/uipath-b/SKILL.md": "<!--skill-flavor:x:start-->\ny\n<!--skill-flavor:x:end-->\n",
    "skills/uipath-a/SKILL.md": "# A\n",
    "classic/skills/uipath-a/SKILL.md": "# A1\n\n[b](../uipath-b/references/current-only.md)\n",
    "skills/uipath-b/SKILL.md": "# B\n",
    "skills/uipath-b/references/current-only.md": "# C\n",
    "classic/skills/uipath-b/SKILL.md": "# B1\n",
  };
  // Only flavor a ships classic A, and a composes CURRENT B: the link is valid.
  const valid = run(files);
  assert.equal(valid.status, 0, valid.out);
  // Flip it: now the target exists only in classic B, which flavor a never ships.
  const broken = run({
    ...files,
    "skills/uipath-b/references/current-only.md": undefined,
    "classic/skills/uipath-b/references/current-only.md": "# C\n",
  });
  assert.equal(broken.status, 1);
  assert.match(broken.out, /current-only\.md  \(no such file\)/);
});

test("a flavor that pins both source and target never checks the canonical source's links", () => {
  const { status, out } = run({
    "skill-flavors/sw/uipath-a/.canonical": "classic\n",
    "skill-flavors/sw/uipath-b/.canonical": "classic\n",
    "skill-flavors/sw/uipath-a/SKILL.md": "<!--skill-flavor:x:start-->\ny\n<!--skill-flavor:x:end-->\n",
    "skills/uipath-a/SKILL.md": "# A\n\n[b](../uipath-b/references/new.md)\n",
    "classic/skills/uipath-a/SKILL.md": "# A1\n",
    "skills/uipath-b/SKILL.md": "# B\n",
    "skills/uipath-b/references/new.md": "# New\n",
    "classic/skills/uipath-b/SKILL.md": "# B1\n",
  });
  assert.equal(status, 0, out);
});

test("classic and flavor files get their anchors checked too", () => {
  const { out } = run({
    ...PINNED,
    "classic/skills/uipath-flow/SKILL.md": "# Flow v1\n\n[r](references/old.md#gone)\n",
  });
  assert.match(out, /classic\/skills\/uipath-flow\/SKILL\.md:3 -> references\/old\.md#gone/);
});

// Anchors are judged against the file each composition BUILDS (Copilot review, #3646).
const blockOf = (name, body) => `<!--skill-flavor:${name}:start-->\n${body}\n<!--skill-flavor:${name}:end-->\n`;

test("a classic line inside a block the pinning flavor overrides is not checked", () => {
  const { status, out } = run({
    ...PINNED,
    "classic/skills/uipath-flow/SKILL.md": `# Flow v1\n\n${blockOf("gone", "[r](references/missing.md)")}`,
    "skill-flavors/sw/uipath-flow/SKILL.md": blockOf("gone", "replaced"),
  });
  assert.equal(status, 0, out);
});

test("a flavor override's same-file fragment is checked against the composed file", () => {
  const { out } = run({
    "skill-flavors/sw/uipath-a/SKILL.md": blockOf("x", "[top](#no-such-heading)"),
    "skills/uipath-a/SKILL.md": `# A\n\n## Real heading\n\n${blockOf("x", "text")}`,
  });
  assert.match(out, /skill-flavors\/sw\/uipath-a\/SKILL\.md:\d+ -> #no-such-heading/);
});

test("a heading the flavor's override removes is dead in that flavor", () => {
  const { out } = run({
    "skills/uipath-a/SKILL.md": "# A\n\n[x](references/r.md#step-2)\n",
    "skills/uipath-a/references/r.md": `# R\n\n${blockOf("steps", "## Step 2")}`,
    "skill-flavors/sw/uipath-a/references/r.md": blockOf("steps", "## Something else"),
  });
  assert.match(out, /r\.md#step-2 \(in the composed file of the sw flavor\)/);
});

test("a page only one flavor has is reached from that flavor's lines alone", () => {
  const files = {
    "skills/uipath-a/SKILL.md": `# A\n\n${blockOf("more", "")}`,
    "skills/uipath-a/references/r.md": "# R\n\n## Part\n",
    "skill-flavors/sw/uipath-a/SKILL.md": blockOf("more", "[x](references/shapes/x.md#use)"),
    "skill-flavors/sw/uipath-a/references/shapes/x.md": "# X\n\n## Use\n\n[r](../r.md#part) [y](y.md)\n",
    "skill-flavors/sw/uipath-a/references/shapes/y.md": "# Y\n",
  };
  const { status, out } = run(files);
  assert.equal(status, 0, out);

  const dead = run({ ...files, "skill-flavors/sw/uipath-a/SKILL.md": blockOf("more", "[x](references/shapes/x.md#gone)") });
  assert.match(dead.out, /x\.md#gone/);

  const canonical = run({ ...files, "skills/uipath-a/SKILL.md": `# A\n\n[x](references/shapes/x.md)\n\n${blockOf("more", "")}` });
  assert.equal(canonical.status, 1);
  assert.match(canonical.out, /skills\/uipath-a\/SKILL\.md:3 -> references\/shapes\/x\.md {2}\(no such file/);
});
