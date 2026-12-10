import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join, resolve } from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";

import {
  check,
  COMMAND,
  markResolved,
  MARKER,
  PREVIEW,
  readMarker,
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
 *   rewritten.md     main's text with the first line changed by the SDK generation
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
  write(root, `${PREVIEW}/references/rewritten.md`, LINES(20, "rewritten").replace("rewritten 1\n", "SDK rewritten 1\n"));
  write(root, `${PREVIEW}/references/renamed.md`, LINES(5, "moved"));
  write(root, `${PREVIEW}/references/sdk-only.md`, "SDK only\n");
  write(
    root,
    MARKER,
    `${JSON.stringify(
      {
        tree: upstreamTree(root, "HEAD"),
        files: { "references/moved.md": "references/renamed.md", "references/dropped.md": { dropped: "now a check" } },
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

test("a main edit replays onto a copied page, a rewritten page and a moved page; the marker moves", (t) => {
  const root = fixture(t);
  editMain(root, "references/copied.md", "copied 10\n", "copied ten\n");
  editMain(root, "references/rewritten.md", "rewritten 15\n", "rewritten fifteen\n");
  editMain(root, "references/moved.md", "moved 3\n", "moved three\n");
  commit(root, "main edits");
  assert.match(check({ root }), /node scripts\/sync-preview-solution\.mjs/);

  const r = sync({ root });
  assert.deepEqual(
    r.results.map((x) => [x.file, x.outcome]),
    [
      ["references/copied.md", "merged"],
      ["references/moved.md", "merged"],
      ["references/rewritten.md", "merged"],
    ],
  );
  assert.equal(r.markerMoved, true);
  assert.equal(read(root, `${PREVIEW}/references/copied.md`), read(root, `${UPSTREAM}/references/copied.md`));
  assert.equal(read(root, `${PREVIEW}/references/renamed.md`), read(root, `${UPSTREAM}/references/moved.md`));
  const rewritten = read(root, `${PREVIEW}/references/rewritten.md`);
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
  assert.deepEqual(r.results.map((x) => [x.file, x.outcome]), [["references/rewritten.md", "conflict"]]);
  assert.equal(r.markerMoved, false);
  assert.equal(readMarker(root).tree, before);
  const text = read(root, `${PREVIEW}/references/rewritten.md`);
  assert.match(text, /^<{7} preview\nSDK rewritten 1\n={7}\nmain rewritten 1\n>{7} main\n/);

  assert.throws(() => markResolved({ root }), /remain in:\n {2}preview\/skills\/uipath-solution\/references\/rewritten\.md/);
  write(root, `${PREVIEW}/references/rewritten.md`, text.replace(/^<{7}[^]*?>{7} main\n/, "SDK main rewritten 1\n"));
  markResolved({ root });
  assert.equal(readMarker(root).tree, upstreamTree(root, "HEAD"));
});

test("a section main adds that the preview already added in its own form is a conflict, not a silent second copy", (t) => {
  // git merge-file calls this clean: the preview's edit ends one blank line before
  // main's insertion point, so the two inserts do not overlap and both are kept.
  const root = fixture(t);
  const section = (row) => `## Hand Off\n\n<!--skill-flavor:handoff:start-->\n${row}\n<!--skill-flavor:handoff:end-->\n\n`;
  const skill = `${LINES(6, "skill")}probe 1\n\n## Rules\n${LINES(6, "rule")}`;
  write(root, `${UPSTREAM}/SKILL.md`, skill);
  write(root, `${PREVIEW}/SKILL.md`, skill.replace("probe 1\n\n", `sdk tool check\n\n${section("sdk row")}`));
  const marker = readMarker(root);
  commit(root, "seed");
  write(root, MARKER, `${JSON.stringify({ ...marker, tree: upstreamTree(root, "HEAD") }, null, 2)}\n`);
  commit(root, "sync");
  editMain(root, "SKILL.md", "probe 1\n\n", `probe 1\n\n${section("cli row")}`);
  commit(root, "main adds the section");

  const r = sync({ root });
  assert.deepEqual(r.results.map((x) => [x.file, x.outcome]), [["SKILL.md", "conflict"]]);
  assert.match(r.results[0].detail, /repeats "## Hand Off", "<!--skill-flavor:handoff:start-->"/);
  assert.equal(r.markerMoved, false);
  const text = read(root, `${PREVIEW}/SKILL.md`);
  assert.throws(() => markResolved({ root }), /flavor block handoff appears twice/);
  write(root, `${PREVIEW}/SKILL.md`, text.replace(section("cli row"), ""));
  markResolved({ root });
  assert.equal(readMarker(root).tree, upstreamTree(root, "HEAD"));
  assert.match(read(root, `${PREVIEW}/SKILL.md`), /sdk row/);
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

test("the repo's marker names a tree and maps only files that exist", () => {
  const marker = readMarker(REPO_ROOT);
  assert.match(marker.tree, /^[0-9a-f]{40}$/);
  for (const [rel, home] of Object.entries(marker.files)) {
    assert.ok(existsSync(join(REPO_ROOT, UPSTREAM, rel)), `${MARKER} maps ${rel}, which ${UPSTREAM} does not have`);
    if (typeof home === "string") assert.ok(existsSync(join(REPO_ROOT, PREVIEW, home)), `${MARKER} maps ${rel} to missing ${home}`);
    else assert.equal(typeof home.dropped, "string", `${rel}: { dropped: "<why>" }`);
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
