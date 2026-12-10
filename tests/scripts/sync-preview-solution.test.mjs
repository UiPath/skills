import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join, resolve } from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";

import {
  applyHunk,
  check,
  COMMAND,
  diffHunks,
  markResolved,
  MARKER,
  PREVIEW,
  readMarker,
  relinkFor,
  sync,
  UPSTREAM,
  upstreamTree,
} from "../../scripts/sync-preview-solution.mjs";

const REPO_ROOT = resolve(dirname(fileURLToPath(import.meta.url)), "../..");

function git(root, ...args) {
  const r = spawnSync("git", args, { cwd: root, encoding: "utf8" });
  assert.equal(r.status, 0, `git ${args.join(" ")}: ${r.stderr}`);
  return r.stdout.trim();
}

function write(root, rel, text) {
  const file = join(root, ...rel.split("/"));
  mkdirSync(dirname(file), { recursive: true });
  writeFileSync(file, text);
}

const read = (root, rel) => readFileSync(join(root, ...rel.split("/")), "utf8");

function commit(root, message) {
  git(root, "add", "-A");
  git(root, "commit", "-q", "-m", message);
  return git(root, "rev-parse", "HEAD");
}

const LINES = (n, tag = "line") => Array.from({ length: n }, (_, i) => `${tag} ${i + 1}`).join("\n") + "\n";

/**
 * A git repo with a main skill and its preview fork, synced, laid out as in the real repo.
 * Synthetic on purpose: the cases below must not break when the real skill is reworded.
 *
 *   copied.md        byte copy of main's
 *   rewritten.md     a byte copy, plus a fork at references/sdk-rewritten.md whose
 *                    first line the SDK route changed (mapped with "also")
 *   moved.md         lives at references/renamed.md in the preview (mapped)
 *   dropped.md       not in the preview (mapped as dropped)
 */
function fixture(t) {
  const root = mkdtempSync(join(tmpdir(), "sync-preview-solution-"));
  t.after(() => rmSync(root, { recursive: true, force: true }));
  git(root, "init", "-q", "-b", "main");
  git(root, "config", "user.email", "test@example.com");
  git(root, "config", "user.name", "test");
  git(root, "config", "commit.gpgsign", "false");
  write(root, `${UPSTREAM}/SKILL.md`, LINES(20, "skill"));
  write(root, `${UPSTREAM}/references/copied.md`, LINES(20, "copied"));
  write(root, `${UPSTREAM}/references/rewritten.md`, LINES(20, "rewritten"));
  write(root, `${UPSTREAM}/references/moved.md`, LINES(5, "moved"));
  write(root, `${UPSTREAM}/references/dropped.md`, LINES(5, "dropped"));
  commit(root, "main skill");
  write(root, `${PREVIEW}/SKILL.md`, LINES(20, "skill"));
  write(root, `${PREVIEW}/references/copied.md`, LINES(20, "copied"));
  write(root, `${PREVIEW}/references/rewritten.md`, LINES(20, "rewritten"));
  write(root, `${PREVIEW}/references/sdk-rewritten.md`, LINES(20, "rewritten").replace("rewritten 1\n", "SDK rewritten 1\n"));
  write(root, `${PREVIEW}/references/renamed.md`, LINES(5, "moved"));
  write(root, `${PREVIEW}/references/sdk-only.md`, "SDK only\n");
  write(
    root,
    MARKER,
    `${JSON.stringify(
      {
        tree: upstreamTree(root, "HEAD"),
        files: {
          "references/moved.md": "references/renamed.md",
          "references/dropped.md": { dropped: "now a check" },
          "references/rewritten.md": { also: ["references/sdk-rewritten.md"] },
        },
      },
      null,
      2,
    )}\n`,
  );
  commit(root, "preview fork");
  return root;
}

function editMain(root, rel, from, to) {
  const text = read(root, `${UPSTREAM}/${rel}`);
  assert.ok(text.includes(from), `fixture text not found in ${rel}: ${from}`);
  write(root, `${UPSTREAM}/${rel}`, text.replace(from, to));
}

test("a synced fork has nothing to port, and --check passes", (t) => {
  const root = fixture(t);
  const r = sync({ root });
  assert.deepEqual(r.results, []);
  assert.equal(check({ root }), null);
});

test("a main edit replays onto a copied page, a page and its SDK fork, and a moved page; the marker moves", (t) => {
  const root = fixture(t);
  editMain(root, "references/copied.md", "copied 10\n", "copied ten\n");
  editMain(root, "references/rewritten.md", "rewritten 15\n", "rewritten fifteen\n");
  editMain(root, "references/moved.md", "moved 3\n", "moved three\n");
  commit(root, "main edits");
  assert.match(check({ root }), /node scripts\/sync-preview-solution\.mjs/);

  const r = sync({ root });
  assert.deepEqual(
    r.results.map((x) => [x.file, x.preview.replace(`${PREVIEW}/`, ""), x.outcome]),
    [
      ["references/copied.md", "references/copied.md", "merged"],
      ["references/moved.md", "references/renamed.md", "merged"],
      ["references/rewritten.md", "references/rewritten.md", "merged"],
      ["references/rewritten.md", "references/sdk-rewritten.md", "merged"],
    ],
  );
  assert.equal(r.markerMoved, true);
  assert.equal(read(root, `${PREVIEW}/references/copied.md`), read(root, `${UPSTREAM}/references/copied.md`));
  assert.equal(read(root, `${PREVIEW}/references/renamed.md`), read(root, `${UPSTREAM}/references/moved.md`));
  assert.equal(read(root, `${PREVIEW}/references/rewritten.md`), read(root, `${UPSTREAM}/references/rewritten.md`));
  const rewritten = read(root, `${PREVIEW}/references/sdk-rewritten.md`);
  assert.match(rewritten, /^SDK rewritten 1\n/, "the SDK edit stays");
  assert.match(rewritten, /\nrewritten fifteen\n/, "the main edit lands");
  assert.equal(readMarker(root).tree, upstreamTree(root, "HEAD"));
  assert.equal(check({ root }), null);
});

test("both sides editing the same line is a conflict: markers written, the marker stays, --resolved moves it", (t) => {
  const root = fixture(t);
  const before = readMarker(root).tree;
  editMain(root, "references/rewritten.md", "rewritten 1\n", "main rewritten 1\n");
  commit(root, "main edit on the SDK line");

  const r = sync({ root });
  assert.deepEqual(
    r.results.map((x) => [x.preview.replace(`${PREVIEW}/`, ""), x.outcome]),
    [
      ["references/rewritten.md", "merged"],
      ["references/sdk-rewritten.md", "conflict"],
    ],
  );
  assert.equal(r.markerMoved, false);
  assert.equal(readMarker(root).tree, before);
  const text = read(root, `${PREVIEW}/references/sdk-rewritten.md`);
  assert.match(text, /^<{7} preview\nSDK rewritten 1\n={7}\nmain rewritten 1\n>{7} main\n/);

  assert.throws(() => markResolved({ root }), /remain in:\n {2}preview\/skills\/uipath-solution\/references\/sdk-rewritten\.md/);
  write(root, `${PREVIEW}/references/sdk-rewritten.md`, text.replace(/^<{7}[^]*?>{7} main\n/, "SDK main rewritten 1\n"));
  markResolved({ root });
  assert.equal(readMarker(root).tree, upstreamTree(root, "HEAD"));
});

test("a section main adds that the SDK fork already added in its own form is a conflict, not a silent second copy", (t) => {
  // git merge-file calls this clean: the fork's edit ends one blank line before
  // main's insertion point, so the two inserts do not overlap and both are kept.
  const root = fixture(t);
  const section = (row) => `## Hand Off\n\n<!--skill-flavor:handoff:start-->\n${row}\n<!--skill-flavor:handoff:end-->\n\n`;
  const page = `${LINES(6, "page")}probe 1\n\n## Rules\n${LINES(6, "rule")}`;
  write(root, `${UPSTREAM}/references/rewritten.md`, page);
  write(root, `${PREVIEW}/references/rewritten.md`, page);
  write(root, `${PREVIEW}/references/sdk-rewritten.md`, page.replace("probe 1\n\n", `sdk tool check\n\n${section("sdk row")}`));
  const marker = readMarker(root);
  commit(root, "seed");
  write(root, MARKER, `${JSON.stringify({ ...marker, tree: upstreamTree(root, "HEAD") }, null, 2)}\n`);
  commit(root, "sync");
  editMain(root, "references/rewritten.md", "probe 1\n\n", `probe 1\n\n${section("cli row")}`);
  commit(root, "main adds the section");

  const r = sync({ root });
  assert.deepEqual(
    r.results.map((x) => [x.preview.replace(`${PREVIEW}/`, ""), x.outcome]),
    [
      ["references/rewritten.md", "merged"],
      ["references/sdk-rewritten.md", "conflict"],
    ],
  );
  assert.match(r.results[1].detail, /repeats "## Hand Off", "<!--skill-flavor:handoff:start-->"/);
  assert.equal(r.markerMoved, false);
  const text = read(root, `${PREVIEW}/references/sdk-rewritten.md`);
  assert.throws(() => markResolved({ root }), /flavor block handoff appears twice/);
  write(root, `${PREVIEW}/references/sdk-rewritten.md`, text.replace(section("cli row"), ""));
  markResolved({ root });
  assert.equal(readMarker(root).tree, upstreamTree(root, "HEAD"));
  assert.match(read(root, `${PREVIEW}/references/sdk-rewritten.md`), /sdk row/);
});

test("a new main file is copied in; a deleted one and an edit to a dropped one stop for review", (t) => {
  const root = fixture(t);
  write(root, `${UPSTREAM}/references/scenarios/new.md`, "new page\n");
  rmSync(join(root, ...`${UPSTREAM}/references/copied.md`.split("/")));
  editMain(root, "references/dropped.md", "dropped 2\n", "dropped two\n");
  commit(root, "add, delete, edit a dropped page");

  const r = sync({ root });
  assert.deepEqual(
    r.results.map((x) => [x.file, x.outcome]),
    [
      ["references/copied.md", "review"],
      ["references/dropped.md", "review"],
      ["references/scenarios/new.md", "added"],
    ],
  );
  assert.match(r.results[1].detail, /now a check/);
  assert.equal(read(root, `${PREVIEW}/references/scenarios/new.md`), "new page\n");
  assert.ok(existsSync(join(root, ...`${PREVIEW}/references/copied.md`.split("/"))), "a deletion is not applied for you");
  assert.equal(r.markerMoved, false);
});

test("a main edit to a page the preview lost (and did not map) stops for review", (t) => {
  const root = fixture(t);
  rmSync(join(root, ...`${PREVIEW}/references/copied.md`.split("/")));
  editMain(root, "references/copied.md", "copied 1\n", "copied one\n");
  commit(root, "edit");
  const r = sync({ root });
  assert.equal(r.results[0].outcome, "review");
  assert.match(r.results[0].detail, /does not exist; restore it, or map the file/);
});

test("--dry-run writes nothing", (t) => {
  const root = fixture(t);
  editMain(root, "references/copied.md", "copied 10\n", "copied ten\n");
  commit(root, "edit");
  const marker = read(root, MARKER);
  const r = sync({ root, dryRun: true });
  assert.equal(r.results[0].outcome, "merged");
  assert.equal(read(root, MARKER), marker);
  assert.equal(read(root, `${PREVIEW}/references/copied.md`), LINES(20, "copied"));
});

test("an uncommitted main edit is refused, so the marker always names a committed tree", (t) => {
  const root = fixture(t);
  editMain(root, "references/copied.md", "copied 10\n", "copied ten\n");
  assert.throws(() => sync({ root }), /has uncommitted changes; commit them first/);
});

test("--from and --to port one branch's own change (an open PR) without reverting newer main edits", (t) => {
  const root = fixture(t);
  const forkPoint = git(root, "rev-parse", "HEAD");
  editMain(root, "references/copied.md", "copied 2\n", "copied two (newer main)\n");
  commit(root, "newer main");
  git(root, "checkout", "-q", "-b", "pr", forkPoint);
  editMain(root, "references/copied.md", "copied 18\n", "copied eighteen (pr)\n");
  commit(root, "pr edit");
  git(root, "checkout", "-q", "main");
  sync({ root }); // port the newer main edit first
  const r = sync({ root, from: forkPoint, to: "pr", dryRun: true });
  assert.deepEqual(r.results.map((x) => [x.file, x.outcome]), [["references/copied.md", "merged"]]);
});

test("--check names the one command to run, and --changed-since skips unrelated PRs", (t) => {
  const root = fixture(t);
  const base = git(root, "rev-parse", "HEAD");
  write(root, "README.md", "unrelated\n");
  commit(root, "unrelated");
  assert.equal(check({ root, changedSince: base }), null);

  editMain(root, "references/copied.md", "copied 10\n", "copied ten\n");
  commit(root, "main edit, no port");
  assert.notEqual(check({ root, changedSince: base }), null);
  const message = check({ root });
  assert.match(message, /is not ported into preview\/skills\/uipath-solution/);
  assert.match(message, new RegExp(`\\n {2}${COMMAND.replace(/[.*+?^${}()|[\]\\/]/g, "\\$&")}\\n`));
  assert.match(message, /\(\w{9} main skill\)/, "names the commit the marker's tree came from");
});

/**
 * Main's SKILL.md split over a router (shared rules) and a CLI route page under
 * references/ (the CLI rules, links rewritten from there), as in the real preview.
 */
function splitFixture(t) {
  const root = fixture(t);
  const main = [
    "---",
    "name: s",
    "description: main words its own description",
    "---",
    "",
    "## CLI Surface Probe",
    "",
    "Probe the CLI surface before the first command, every session.",
    "<!--skill-flavor:rename-table:end-->",
    "",
    "## Critical Rules",
    "",
    "1. **Probe the CLI surface first.** See [the probe](#cli-surface-probe) and [develop](references/develop.md#step-2).",
    "2. **Always use `--output json` when you parse the output.**",
    "3. **Use the CLI, never roll your own REST for solution operations.**",
    "4. **Never hand-edit `resources/solution_folder/` because it desyncs.**",
    "5. **A deployment in `Draft` is a failed deploy, not a pending one.**",
    "6. **Never pass `--force` to `deploy uninstall` on your own.**",
    "",
    "## Anti-patterns",
    "",
    "1. **Hand-rolling REST calls for pack, publish and deploy run.**",
    "",
  ].join("\n");
  write(root, `${UPSTREAM}/SKILL.md`, main);
  write(root, `${PREVIEW}/SKILL.md`, [
    "---",
    "name: s",
    "description: the router words its own description",
    "---",
    "",
    "| route table |",
    "",
    "## Critical Rules",
    "",
    "Shared rules; the numbers are main's.",
    "",
    "3. **Use the CLI, never roll your own REST for solution operations.**",
    "5. **A deployment in `Draft` is a failed deploy, not a pending one.**",
    "6. **Never pass `--force` to `deploy uninstall` on your own.**",
    "",
    "## Anti-patterns",
    "",
    "1. **Hand-rolling REST calls for pack, publish and deploy run.**",
    "",
  ].join("\n"));
  write(root, `${PREVIEW}/references/cli-route.md`, [
    "# CLI route",
    "",
    "## CLI Surface Probe",
    "",
    "Probe the CLI surface before the first command, every session.",
    "<!--skill-flavor:rename-table:end-->",
    "",
    "## Critical Rules",
    "",
    "Rules 3, 5 and 6 are in SKILL.md.",
    "",
    "1. **Probe the CLI surface first.** See [the probe](../SKILL.md#cli-surface-probe) and [develop](develop.md#step-2).",
    "2. **Always use `--output json` when you parse the output.**",
    "4. **Never hand-edit `resources/solution_folder/` because it desyncs.**",
    "",
  ].join("\n"));
  const marker = readMarker(root);
  marker.files["SKILL.md"] = { split: ["SKILL.md", "references/cli-route.md"] };
  commit(root, "seed split");
  write(root, MARKER, `${JSON.stringify({ ...marker, tree: upstreamTree(root, "HEAD") }, null, 2)}\n`);
  commit(root, "sync split");
  return root;
}

test("split: a shared-rule edit lands in the router, a CLI-rule edit in the CLI route, links rewritten for its folder", (t) => {
  const root = splitFixture(t);
  editMain(root, "SKILL.md", "not a pending one.**", "not a pending one.** It never advances.");
  editMain(root, "SKILL.md", "[develop](references/develop.md#step-2).", "[develop](references/develop.md#step-3).");
  editMain(root, "SKILL.md", "when you parse the output.**", "when you parse the output.** JSON is stable.");
  commit(root, "main edits two kinds of rule");
  const r = sync({ root });
  assert.deepEqual(
    r.results.map((x) => [x.preview.replace(`${PREVIEW}/`, ""), x.outcome, x.detail]),
    [
      ["SKILL.md", "merged", "1 hunk(s)"],
      ["references/cli-route.md", "merged", "1 hunk(s)"],
    ],
  );
  assert.match(read(root, `${PREVIEW}/SKILL.md`), /not a pending one\.\*\* It never advances\./);
  const cli = read(root, `${PREVIEW}/references/cli-route.md`);
  assert.match(cli, /\[develop\]\(develop\.md#step-3\)/, "the link is rewritten for references/");
  assert.match(cli, /\[the probe\]\(\.\.\/SKILL\.md#cli-surface-probe\)/);
  assert.match(cli, /parse the output\.\*\* JSON is stable\./);
  assert.doesNotMatch(read(root, `${PREVIEW}/SKILL.md`), /JSON is stable/);
  assert.equal(r.markerMoved, true);
});

test("split: one hunk over lines the router and the CLI route each hold is ported line by line", (t) => {
  const root = splitFixture(t);
  editMain(
    root,
    "SKILL.md",
    "when you parse the output.**\n3. **Use the CLI, never roll your own REST for solution operations.**",
    "when you parse your output.**\n3. **Use the CLI, never hand-roll REST for solution operations.**",
  );
  commit(root, "main edits rules 2 and 3 together");
  const r = sync({ root });
  assert.deepEqual(r.results.map((x) => [x.preview.replace(`${PREVIEW}/`, ""), x.outcome]), [
    ["SKILL.md", "merged"],
    ["references/cli-route.md", "merged"],
  ]);
  assert.match(read(root, `${PREVIEW}/SKILL.md`), /never hand-roll REST/);
  assert.match(read(root, `${PREVIEW}/references/cli-route.md`), /parse your output/);
});

test("split: a section main inserts after CLI-only lines lands in the CLI route only", (t) => {
  const root = splitFixture(t);
  editMain(
    root,
    "SKILL.md",
    "<!--skill-flavor:rename-table:end-->\n\n## Critical Rules\n",
    "<!--skill-flavor:rename-table:end-->\n\n## Steps Project Skills Hand Off\n\n| Create the solution | `uip solution init` ([Step 1](references/develop.md#step-1)) |\n\n## Critical Rules\n",
  );
  commit(root, "main adds the CLI hand-off section");
  const r = sync({ root });
  assert.deepEqual(r.results.map((x) => [x.preview.replace(`${PREVIEW}/`, ""), x.outcome]), [["references/cli-route.md", "merged"]]);
  assert.match(read(root, `${PREVIEW}/references/cli-route.md`), /## Steps Project Skills Hand Off\n\n\| Create the solution \| `uip solution init` \(\[Step 1\]\(develop\.md#step-1\)\) \|\n\n## Critical Rules\n/);
  assert.doesNotMatch(read(root, `${PREVIEW}/SKILL.md`), /Hand Off/);

  // Ported again (an open PR's change already carried): nothing to write.
  const again = sync({ root, from: git(root, "rev-parse", "HEAD~1"), to: "HEAD", dryRun: true });
  assert.deepEqual(again.results.map((x) => x.detail), ["already carried"]);
});

test("split: a new rule main inserts where the CLI rules meet the shared ones is a conflict, not a silent second copy", (t) => {
  const root = splitFixture(t);
  // Rules 1-4 in the CLI route, 5-6 in the router: the boundary is between 4 and 5.
  const rule3 = "3. **Use the CLI, never roll your own REST for solution operations.**\n";
  write(root, `${PREVIEW}/SKILL.md`, read(root, `${PREVIEW}/SKILL.md`).replace(rule3, ""));
  write(root, `${PREVIEW}/references/cli-route.md`, read(root, `${PREVIEW}/references/cli-route.md`).replace("4. **Never", `${rule3}4. **Never`));
  commit(root, "move rule 3 to the CLI route");
  editMain(root, "SKILL.md", "because it desyncs.**\n", "because it desyncs.**\n4b. **A brand-new rule that could belong to either file.**\n");
  commit(root, "main inserts a rule between 4 and 5");
  const r = sync({ root });
  const conflict = r.results.find((x) => x.outcome === "conflict");
  assert.ok(conflict, JSON.stringify(r.results));
  assert.match(conflict.detail, /went into SKILL\.md and references\/cli-route\.md/);
  assert.equal(r.markerMoved, false);
});

test("split: a change to text the preview words its own way stops for review and names the line", (t) => {
  const root = splitFixture(t);
  editMain(root, "SKILL.md", "description: main words its own description", "description: main rewords its description");
  editMain(root, "SKILL.md", "on your own.**", "on your own.** Ask first.");
  commit(root, "main edits the front matter and a rule");
  const r = sync({ root });
  assert.deepEqual(
    r.results.map((x) => [x.preview.replace(`${PREVIEW}/`, "").split(",")[0], x.outcome]),
    [
      ["SKILL.md", "merged"],
      ["SKILL.md", "review"],
    ],
  );
  assert.match(r.results[1].detail, /main line 3 \("description: main words its own description"\)/);
  assert.equal(r.markerMoved, false);
  assert.match(read(root, `${PREVIEW}/SKILL.md`), /on your own\.\*\* Ask first\./, "the hunks that land are written");
});

test("applyHunk finds a hunk by its context, and refuses one that matches twice", () => {
  const base = ["a heading", "", "x", "the line that changes, long enough to find alone", "y", ""];
  const theirs = ["a heading", "", "x", "the line that changed, long enough to find alone", "y", ""];
  const [hunk] = diffHunks(`${base.join("\n")}\n`, `${theirs.join("\n")}\n`);
  assert.equal(applyHunk(["other", "x", "the line that changes, long enough to find alone", "y"], hunk, base, theirs).status, "applied");
  assert.equal(applyHunk(["the line that changed, long enough to find alone"], hunk, base, theirs).status, "already");
  assert.equal(applyHunk(["nothing here"], hunk, base, theirs).status, "absent");
  const twice = ["the line that changes, long enough to find alone", "z", "the line that changes, long enough to find alone"];
  assert.equal(applyHunk(twice, hunk, base, theirs).status, "ambiguous");
});

test("relinkFor rewrites root-relative links for a page in references/ and leaves the rest", () => {
  const relink = relinkFor("references/cli-route.md");
  assert.equal(
    relink("[a](references/x.md#s) [b](#top) [c](/uipath:uipath-coded-apps) [d](https://example.com) [e](references/scenarios/m.md)"),
    "[a](x.md#s) [b](../SKILL.md#top) [c](/uipath:uipath-coded-apps) [d](https://example.com) [e](scenarios/m.md)",
  );
  assert.equal(relinkFor("SKILL.md")("[a](references/x.md)"), "[a](references/x.md)");
});

test("a byte copy edited in the preview is diverged: sync stops, --check and --resolved name it", (t) => {
  const root = fixture(t);
  write(root, `${PREVIEW}/references/copied.md`, LINES(20, "copied").replace("copied 3\n", "copied 3, SDK note\n"));
  commit(root, "someone edits the preview copy");
  assert.match(check({ root }), /must be byte copies[^]*references\/copied\.md/);
  editMain(root, "references/copied.md", "copied 10\n", "copied ten\n");
  commit(root, "main edit");
  const r = sync({ root });
  assert.deepEqual(r.results.map((x) => [x.file, x.outcome]), [["references/copied.md", "diverged"]]);
  assert.equal(r.markerMoved, false);
  assert.throws(() => markResolved({ root }), /byte copies of main's skill[^]*references\/copied\.md/);
  write(root, `${PREVIEW}/references/copied.md`, read(root, `${UPSTREAM}/references/copied.md`));
  markResolved({ root });
  assert.equal(check({ root }), null);
});

test("the repo's marker names a tree and maps only files that exist", () => {
  const marker = readMarker(REPO_ROOT);
  assert.match(marker.tree, /^[0-9a-f]{40}$/);
  for (const [rel, home] of Object.entries(marker.files)) {
    assert.ok(existsSync(join(REPO_ROOT, UPSTREAM, rel)), `${MARKER} maps ${rel}, which ${UPSTREAM} does not have`);
    const targets = typeof home === "string" ? [home] : (home.split ?? home.also ?? []);
    for (const p of targets) assert.ok(existsSync(join(REPO_ROOT, PREVIEW, p)), `${MARKER} maps ${rel} to missing ${p}`);
    if (typeof home !== "string" && !home.split && !home.also) assert.equal(typeof home.dropped, "string", `${rel}: { dropped: "<why>" }`);
  }
  for (const rel of ["SKILL.md", "references/activate-and-manage.md"]) {
    assert.ok(existsSync(join(REPO_ROOT, PREVIEW, rel)), `${PREVIEW}/${rel}`);
  }
});

test("the marker sits outside every skill directory and every shipped tree", () => {
  assert.ok(!MARKER.startsWith(`${PREVIEW}/`), "a file inside the skill directory would load and ship with it");
  const pkg = JSON.parse(readFileSync(join(REPO_ROOT, "package.json"), "utf8"));
  assert.ok(!pkg.files.some((entry) => MARKER.startsWith(entry)), `package.json files ships ${MARKER}`);
});
