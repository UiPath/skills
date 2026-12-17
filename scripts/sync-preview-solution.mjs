#!/usr/bin/env node
/**
 * Port changes of `skills/uipath-solution` into its fork, `preview/skills/uipath-solution`.
 *
 * Short version: the preview solution skill (authored through the Maestro
 * Solution SDK) is a fork of `skills/uipath-solution`. Every change that lands
 * in the main skill must also land in the preview copy. The marker file
 * `preview/skills/uipath-solution.upstream.json` records which version of the
 * main skill the preview was last synced from, as the git TREE hash of
 * `skills/uipath-solution` (`git rev-parse <rev>:skills/uipath-solution`).
 * A tree hash, not a commit: main is squash-merged, so a PR that edits the main
 * skill and ports it in the same change cannot know its future commit, but the
 * tree it leaves behind is the same before and after the merge.
 *
 * For each file this script does a 3-way merge (`git merge-file`):
 *
 *   base   = the file in the marker's tree     (main as the preview last saw it)
 *   theirs = the file in <rev>:skills/uipath-solution  (main now; default rev HEAD)
 *   ours   = the preview copy of the file
 *
 * so the main change is replayed onto the preview text, and the preview's own
 * SDK edits stay. *Example:* main rewords three lines of
 * `references/activate-and-manage.md`; the script applies the same three-line
 * change to `preview/skills/uipath-solution/references/activate-and-manage.md`
 * and moves the marker to main's new tree.
 *
 * Which preview file a main file lands in: the same relative path, unless the
 * marker's `files` map says otherwise:
 *
 *   (not listed)                                    the preview keeps a byte copy at the same path.
 *                                                   It must stay byte-identical to main: the copy is
 *                                                   what both authoring routes read, and what
 *                                                   promotion relies on. SDK text goes in another file.
 *   "references/x.md": "references/y.md"           the preview moved it (a fork at another path)
 *   "references/x.md": { "also": ["references/sdk-x.md"] }
 *                                                   a byte copy at the same path, plus a fork that is
 *                                                   3-way merged like a moved file
 *   "SKILL.md": { "split": ["SKILL.md", "references/cli-route.md"] }
 *                                                   the preview carries main's text spread over these
 *                                                   files. Each changed hunk of main is applied to
 *                                                   every listed file that holds the hunk's text (found
 *                                                   by its context lines); a hunk no file holds stops
 *                                                   for review
 *   "references/x.md": { "dropped": "<why>" }       the preview has no copy; a main
 *                                                   change to it is listed for review
 *
 * *Example (split).* Main's SKILL.md feeds the preview router (`SKILL.md`, the
 * rules both routes share) and the CLI route (`references/cli-route.md`, the CLI
 * surface probe and rules 1, 2, 4-7). Main rewords rule 11: that hunk's lines are
 * in the router only, so it lands there. Main adds a section after the rename
 * table: its context lines are in `cli-route.md` only, so it lands there.
 *
 * Outcomes, per changed file:
 *
 *   merged      the change applied cleanly
 *   added       a new main file, copied in
 *   deleted     deleted on main, and the preview had no copy either
 *   conflict    both sides edited the same lines; the preview file now holds
 *               conflict markers (<<<<<<< preview / ======= / >>>>>>> main)
 *               or the merge was clean but repeats a heading or a flavor block:
 *               main added a section the preview already carries in SDK form,
 *               and the file now holds both copies
 *   review      a main file was deleted, or changed while the map drops it, or its
 *               preview copy is missing, or a split hunk landed in no file: nothing
 *               is written for it, a person decides
 *   diverged    a byte copy at main's path no longer equals main (someone edited the
 *               preview copy): move the edit to an SDK page, restore the copy
 *
 * Clean (only merged / added): the marker moves to the new tree. Any conflict
 * or review item: the marker stays, the script exits 1 and lists the files.
 * Resolve them, then run with `--resolved` to move the marker.
 *
 * Usage:
 *   node scripts/sync-preview-solution.mjs [--to <rev>] [--dry-run]
 *   node scripts/sync-preview-solution.mjs --resolved [--to <rev>]
 *   node scripts/sync-preview-solution.mjs --check [--changed-since <rev>]
 *
 *   --to <rev>             the main-skill version to port (default HEAD; must be committed)
 *   --from <rev|tree>      merge base override: a revision (its skills/uipath-solution)
 *                          or a tree hash (default: the marker's tree)
 *   --dry-run              report what would happen; write nothing
 *   --resolved             after resolving conflicts and review items: check that no
 *                          conflict markers (or twice-present flavor blocks) remain,
 *                          then move the marker to <rev>
 *   --check                CI: fail when <rev>:skills/uipath-solution is not the
 *                          marker's tree, i.e. a main change was not ported
 *   --changed-since <rev>  with --check: pass without checking when no file under
 *                          skills/uipath-solution/, preview/skills/uipath-solution/
 *                          or the marker changed between <rev> and HEAD
 */
import { spawnSync } from "node:child_process";
import { existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";

export const UPSTREAM = "skills/uipath-solution";
export const PREVIEW = "preview/skills/uipath-solution";
export const MARKER = "preview/skills/uipath-solution.upstream.json";
export const COMMAND = "node scripts/sync-preview-solution.mjs";

const REPO_ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const CONFLICT_LINE = /^(<{7} |>{7} |={7}$)/m;

function git(cwd, args, { input, allowFail = false } = {}) {
  const r = spawnSync("git", args, { cwd, input, encoding: "buffer", maxBuffer: 64 * 1024 * 1024 });
  if (r.status !== 0 && !allowFail) {
    throw new Error(`git ${args.join(" ")} failed: ${r.stderr.toString().trim()}`);
  }
  return r;
}

const gitText = (cwd, args, opts) => git(cwd, args, opts).stdout.toString().trim();

export function readMarker(root = REPO_ROOT) {
  const file = path.join(root, MARKER);
  if (!existsSync(file)) throw new Error(`${MARKER} is missing`);
  let marker;
  try {
    marker = JSON.parse(readFileSync(file, "utf8"));
  } catch (err) {
    throw new Error(`${MARKER} is not valid JSON: ${err.message}`);
  }
  if (!/^[0-9a-f]{40}$/.test(marker.tree ?? "")) throw new Error(`${MARKER}: "tree" must be a 40-hex git tree hash`);
  marker.files ??= {};
  return marker;
}

export function writeMarker(root, marker) {
  writeFileSync(path.join(root, MARKER), `${JSON.stringify(marker, null, 2)}\n`);
}

/** The tree hash of the main skill at `rev`. */
export function upstreamTree(root, rev) {
  const r = git(root, ["rev-parse", "--verify", "--quiet", `${rev}:${UPSTREAM}`], { allowFail: true });
  if (r.status !== 0) throw new Error(`${rev} has no ${UPSTREAM}`);
  return r.stdout.toString().trim();
}

/** `{ relPath: blobHash }` for every file of a tree. */
function treeFiles(root, tree) {
  const out = {};
  const text = gitText(root, ["ls-tree", "-r", "-z", tree]);
  for (const entry of text.split("\0").filter(Boolean)) {
    const [meta, rel] = entry.split("\t");
    const [, type, hash] = meta.split(" ");
    if (type === "blob") out[rel] = hash;
  }
  return out;
}

function blob(root, hash) {
  return git(root, ["cat-file", "blob", hash]).stdout;
}

/** The newest commit in `rev`'s history whose main skill is `tree`, or null. For messages only. */
export function commitForTree(root, tree, rev = "HEAD") {
  const r = git(root, ["log", "--format=%H%x09%s", rev, "--", UPSTREAM], { allowFail: true });
  if (r.status !== 0) return null;
  for (const line of r.stdout.toString().split("\n").filter(Boolean)) {
    const [sha, subject] = line.split("\t");
    const t = git(root, ["rev-parse", "--verify", "--quiet", `${sha}:${UPSTREAM}`], { allowFail: true });
    if (t.status === 0 && t.stdout.toString().trim() === tree) return { sha, subject };
  }
  return null;
}

/**
 * Where the preview keeps main's `rel`:
 *   `{ path, identical: true }`         a byte copy at the same path (the default)
 *   `{ path, identical: true, also }`   that, plus forks merged like a moved file
 *   `{ path, identical: false }`        a fork at another path
 *   `{ split: [paths] }`                main's text spread over these files, ported hunk by hunk
 *   `{ dropped }`                       no copy
 */
export function previewPathFor(marker, rel) {
  const entry = marker.files[rel];
  if (entry === undefined) return { path: rel, identical: true };
  if (typeof entry === "string") return { path: entry, identical: false };
  const list = (v) => Array.isArray(v) && v.length > 0 && v.every((p) => typeof p === "string" && p);
  if (entry && typeof entry.dropped === "string") return { dropped: entry.dropped };
  if (entry && list(entry.split)) return { split: entry.split };
  if (entry && list(entry.also)) return { path: rel, identical: true, also: entry.also };
  throw new Error(
    `${MARKER}: files["${rel}"] must be a preview path, { "also": [paths] }, { "split": [paths] } or { "dropped": "<why>" }`,
  );
}

/** Every preview file `rel` is carried in, with whether it must be a byte copy. */
function previewTargets(home) {
  if (home.dropped) return [];
  if (home.split) return home.split.map((p) => ({ path: p, identical: false, split: true }));
  return [{ path: home.path, identical: home.identical }, ...(home.also ?? []).map((p) => ({ path: p, identical: false }))];
}

/** `--from`: a tree hash of the main skill as is, else the main skill's tree at that revision. */
function resolveBase(root, from) {
  const type = git(root, ["cat-file", "-t", from], { allowFail: true }).stdout.toString().trim();
  return type === "tree" ? gitText(root, ["rev-parse", from]) : upstreamTree(root, from);
}

function assertCommitted(root) {
  const dirty = gitText(root, ["status", "--porcelain", "--", UPSTREAM]);
  if (dirty) {
    throw new Error(
      `${UPSTREAM} has uncommitted changes; commit them first, so the port has a version to point at:\n${dirty}`,
    );
  }
}

/**
 * Port main's skill from the marker's tree to `rev` into the preview copy.
 * Returns `{ from, to, results: [{ file, preview, outcome, detail }], markerMoved }`.
 */
export function sync({ root = REPO_ROOT, to = "HEAD", from, dryRun = false } = {}) {
  const marker = readMarker(root);
  const base = from ? resolveBase(root, from) : marker.tree;
  if (git(root, ["cat-file", "-e", `${base}^{tree}`], { allowFail: true }).status !== 0) {
    throw new Error(
      `the marker's tree ${base} is not in this clone; fetch main's full history (git fetch --unshallow origin, or git fetch origin main)`,
    );
  }
  if (to === "HEAD") assertCommitted(root);
  const target = upstreamTree(root, to);
  const results = [];
  if (base === target) return { from: base, to: target, results, markerMoved: false };

  const before = treeFiles(root, base);
  const after = treeFiles(root, target);
  const scratch = mkdtempSync(path.join(tmpdir(), "sync-preview-solution-"));
  try {
    for (const rel of [...new Set([...Object.keys(before), ...Object.keys(after)])].sort()) {
      if (before[rel] === after[rel]) continue;
      const home = previewPathFor(marker, rel);
      if (home.dropped) {
        results.push({
          file: rel,
          preview: null,
          outcome: "review",
          detail: `changed on main; the preview drops it (${home.dropped}). Port by hand if the change matters, then --resolved`,
        });
        continue;
      }
      if (home.split) {
        results.push(...portSplit({ root, rel, home, base: before[rel], theirs: after[rel], dryRun }));
        continue;
      }
      for (const target of previewTargets(home)) {
        const result = { file: rel, preview: `${PREVIEW}/${target.path}`, outcome: "", detail: "" };
        results.push(result);
        const dest = path.join(root, PREVIEW, target.path);
        if (!after[rel]) {
          if (existsSync(dest)) {
            result.outcome = "review";
            result.detail = "deleted on main; delete the preview copy or keep it on purpose, then --resolved";
          } else result.outcome = "deleted";
          continue;
        }
        if (!before[rel] && !existsSync(dest)) {
          result.outcome = "added";
          if (!dryRun) {
            mkdirSync(path.dirname(dest), { recursive: true });
            writeFileSync(dest, blob(root, after[rel]));
          }
          continue;
        }
        if (!existsSync(dest)) {
          result.outcome = "review";
          result.detail = `changed on main, but ${result.preview} does not exist; restore it, or map the file in ${MARKER}`;
          continue;
        }
        const baseFile = path.join(scratch, "base");
        const theirsFile = path.join(scratch, "theirs");
        const oursFile = path.join(scratch, "ours");
        writeFileSync(baseFile, before[rel] ? blob(root, before[rel]) : "");
        writeFileSync(theirsFile, blob(root, after[rel]));
        writeFileSync(oursFile, readFileSync(dest));
        const merge = git(
          root,
          ["merge-file", "-p", "-L", "preview", "-L", "main@marker", "-L", "main", oursFile, baseFile, theirsFile],
          { allowFail: true },
        );
        if (merge.status < 0 || merge.status > 127 || merge.status === null) {
          throw new Error(`git merge-file failed on ${rel}: ${merge.stderr.toString().trim()}`);
        }
        result.outcome = merge.status === 0 ? (before[rel] ? "merged" : "added") : "conflict";
        if (merge.status > 0) result.detail = `${merge.status} conflict(s); resolve the markers, then --resolved`;
        const repeated = merge.status === 0 ? repeatedBlocks(readFileSync(oursFile, "utf8"), readFileSync(theirsFile, "utf8"), merge.stdout.toString("utf8")) : [];
        if (repeated.length) {
          result.outcome = "conflict";
          result.detail = `merged without a conflict, but the result repeats ${repeated.join(", ")}: check whether main added a block the preview already carries in its own form; if so keep the preview's copy and delete main's, then --resolved`;
        }
        // A byte copy must equal main at the merge base before the port. Not checked with
        // --from: the copy then already holds newer main edits the base lacks.
        if (target.identical && !from && before[rel] && !readFileSync(oursFile).equals(blob(root, before[rel]))) {
          result.outcome = "diverged";
          result.detail = `${result.preview} must be a byte copy of main's ${rel}, and the preview copy had its own edits. Move them to an SDK page (or map the file with "also"), restore the copy, then --resolved`;
        }
        if (!dryRun) writeFileSync(dest, merge.stdout);
      }
    }
  } finally {
    rmSync(scratch, { recursive: true, force: true });
  }

  const blocked = results.some((r) => BLOCKING.has(r.outcome));
  if (!blocked && !dryRun) writeMarker(root, { ...marker, tree: target });
  return { from: base, to: target, results, markerMoved: !blocked && !dryRun };
}

/** Outcomes that keep the marker where it is until a person resolves them. */
export const BLOCKING = new Set(["conflict", "review", "diverged"]);

const toLines = (text) => (text === "" ? [] : text.replace(/\n$/, "").split("\n"));
const fromLines = (lines) => (lines.length ? `${lines.join("\n")}\n` : "");

/**
 * The `git diff -U0` hunks from `baseText` to `theirsText`, as
 * `{ o, n, oldLines, newLines }`: `o` / `n` are the 0-based line indexes where
 * the hunk starts in base / theirs (for a pure insertion, the line it goes before).
 */
export function diffHunks(baseText, theirsText) {
  const dir = mkdtempSync(path.join(tmpdir(), "sync-preview-hunks-"));
  try {
    const a = path.join(dir, "base");
    const b = path.join(dir, "theirs");
    writeFileSync(a, baseText);
    writeFileSync(b, theirsText);
    const r = spawnSync("git", ["diff", "--no-index", "--no-color", "--no-ext-diff", "-U0", a, b], {
      encoding: "utf8",
      maxBuffer: 64 * 1024 * 1024,
    });
    if (r.status === 0) return [];
    if (r.status !== 1) throw new Error(`git diff --no-index failed: ${r.stderr.trim()}`);
    const hunks = [];
    let cur = null;
    for (const line of r.stdout.split("\n")) {
      const m = /^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@/.exec(line);
      if (m) {
        const oc = m[2] === undefined ? 1 : Number(m[2]);
        const nc = m[4] === undefined ? 1 : Number(m[4]);
        cur = { o: oc ? Number(m[1]) - 1 : Number(m[1]), n: nc ? Number(m[3]) - 1 : Number(m[3]), oldLines: [], newLines: [] };
        hunks.push(cur);
      } else if (cur && line.startsWith("-")) cur.oldLines.push(line.slice(1));
      else if (cur && line.startsWith("+")) cur.newLines.push(line.slice(1));
    }
    return hunks;
  } finally {
    rmSync(dir, { recursive: true, force: true });
  }
}

/** The lines before `idx` back to the `k`-th non-blank one (blank lines in between included). */
function contextBefore(lines, idx, k) {
  let i = idx;
  let seen = 0;
  while (i > 0 && seen < k) if (lines[--i].trim()) seen += 1;
  return lines.slice(i, idx);
}

/** The lines from `idx` up to the `k`-th non-blank one. */
function contextAfter(lines, idx, k) {
  let i = idx;
  let seen = 0;
  while (i < lines.length && seen < k) if (lines[i++].trim()) seen += 1;
  return lines.slice(idx, i);
}

/** A line long enough to find a hunk by on its own. */
const substantial = (lines) => lines.some((l) => l.trim().length >= 30);

function positions(lines, seq) {
  const out = [];
  if (seq.length === 0) return out;
  outer: for (let p = 0; p + seq.length <= lines.length; p++) {
    for (let j = 0; j < seq.length; j++) if (lines[p + j] !== seq[j]) continue outer;
    out.push(p);
  }
  return out;
}

/**
 * Apply one hunk of main's change to one split target, finding it by context:
 * two non-blank lines each side, then one, then (when that side is distinctive)
 * one side alone, then the changed lines alone. Returns `{ status, lines }`,
 * status one of `applied`, `already` (the target holds main's new text),
 * `ambiguous` (more than one place matches), `absent`.
 */
export function applyHunk(target, hunk, baseLines, theirsLines) {
  const after = (k) => contextAfter(baseLines, hunk.o + hunk.oldLines.length, k);
  const attempts = [];
  for (const k of [2, 1]) {
    for (const before of [contextBefore(theirsLines, hunk.n, k), contextBefore(baseLines, hunk.o, k)]) {
      if (before.length && after(k).length) attempts.push({ before, after: after(k) });
    }
  }
  const b2 = contextBefore(baseLines, hunk.o, 2);
  if (substantial(b2)) attempts.push({ before: b2, after: [] });
  if (substantial(after(2))) attempts.push({ before: [], after: after(2) });
  if (substantial(hunk.oldLines)) attempts.push({ before: [], after: [] });

  // First: does the target already hold main's new text (ported before, or written ahead of main)?
  for (const { before, after: aft } of attempts) {
    const newSeq = [...before, ...hunk.newLines, ...aft];
    if (hunk.newLines.length && positions(target, newSeq).length === 1) return { status: "already", lines: target };
  }
  for (const { before, after: aft } of attempts) {
    const oldSeq = [...before, ...hunk.oldLines, ...aft];
    if (oldSeq.length === 0) continue;
    const at = positions(target, oldSeq);
    if (at.length > 1) return { status: "ambiguous", lines: target };
    if (at.length === 1) {
      const start = at[0] + before.length;
      const lines = [...target.slice(0, start), ...hunk.newLines, ...target.slice(start + hunk.oldLines.length)];
      return { status: "applied", lines };
    }
  }
  return { status: "absent", lines: target };
}

/**
 * Main's SKILL.md links from the skill root (`references/x.md`, `#section`). A
 * split target in another folder carries the same text with its links rewritten
 * to work from there. `relinkFor('references/cli-route.md')` turns
 * `](references/develop-solution.md#step-2)` into `](develop-solution.md#step-2)`
 * and `](#start-from-an-existing-solution)` into `](../SKILL.md#start-from-an-existing-solution)`.
 * Absolute (`/uipath:…`), external and `mailto:` links stay. Identity for a target at the root.
 */
export function relinkFor(targetPath) {
  const dir = path.posix.dirname(targetPath);
  if (dir === ".") return (line) => line;
  return (line) =>
    line.replace(/\]\(([^)\s]*)\)/g, (whole, link) => {
      if (/^([a-z][a-z0-9+.-]*:|\/)/i.test(link)) return whole;
      const hash = link.indexOf("#");
      const file = hash === -1 ? link : link.slice(0, hash);
      const frag = hash === -1 ? "" : link.slice(hash);
      const rel = path.posix.relative(dir, file === "" ? "SKILL.md" : file);
      return `](${rel}${frag})`;
    });
}

/** Port a `split` file: each hunk of main's change into every target that holds its text. */
function portSplit({ root, rel, home, base, theirs, dryRun }) {
  const rows = [];
  if (!theirs || !base) {
    return [{
      file: rel,
      preview: home.split.map((p) => `${PREVIEW}/${p}`).join(", "),
      outcome: "review",
      detail: `${theirs ? "new" : "deleted"} on main, and mapped as split; port by hand, then --resolved`,
    }];
  }
  const targets = [];
  for (const p of home.split) {
    const dest = path.join(root, PREVIEW, p);
    if (!existsSync(dest)) {
      rows.push({ file: rel, preview: `${PREVIEW}/${p}`, outcome: "review", detail: `split target ${PREVIEW}/${p} does not exist; restore it, or fix ${MARKER}` });
      continue;
    }
    const text = readFileSync(dest, "utf8");
    targets.push({ path: p, dest, before: text, lines: toLines(text), hunks: 0 });
  }
  if (rows.length) return rows;
  const baseText = blob(root, base).toString("utf8");
  const theirsText = blob(root, theirs).toString("utf8");
  const baseLines = toLines(baseText);
  const theirsLines = toLines(theirsText);
  const unported = [];
  const doubled = [];
  const views = new Map(
    targets.map((target) => {
      const relink = relinkFor(target.path);
      return [target.path, { relink, base: baseLines.map(relink), theirs: theirsLines.map(relink) }];
    }),
  );
  // A hunk that changes lines held by different targets (rule 2 in one, rule 3 in the
  // other) lands nowhere whole; when it changes as many lines as it replaces, retry
  // it line by line.
  const queue = diffHunks(baseText, theirsText);
  const tried = new Set();
  while (queue.length) {
    const hunk = queue.shift();
    let landed = false;
    const ambiguous = [];
    const appliedIn = [];
    for (const target of targets) {
      const v = views.get(target.path);
      const local = { ...hunk, oldLines: hunk.oldLines.map(v.relink), newLines: hunk.newLines.map(v.relink) };
      const r = applyHunk(target.lines, local, v.base, v.theirs);
      if (r.status === "applied") {
        target.lines = r.lines;
        target.hunks += 1;
        appliedIn.push(target.path);
      }
      if (r.status === "applied" || r.status === "already") landed = true;
      if (r.status === "ambiguous") ambiguous.push(target.path);
    }
    // New lines (a new rule) placed in two files by one-sided context, such as a rule main
    // inserts between the CLI route's last rule and the router's first: a person picks one.
    if (hunk.oldLines.length === 0 && appliedIn.length > 1) {
      const first = (hunk.newLines.find((l) => l.trim()) ?? "").slice(0, 80);
      doubled.push(`main line ${hunk.n + 1} ("${first}") went into ${appliedIn.join(" and ")}`);
    }
    if (!landed && hunk.oldLines.length > 1 && hunk.oldLines.length === hunk.newLines.length && !tried.has(hunk)) {
      const parts = hunk.oldLines.map((line, i) => ({ o: hunk.o + i, n: hunk.n + i, oldLines: [line], newLines: [hunk.newLines[i]] }));
      for (const p of parts) tried.add(p);
      queue.unshift(...parts.filter((p) => p.oldLines[0] !== p.newLines[0]));
      continue;
    }
    if (!landed) {
      const first = (hunk.oldLines.find((l) => l.trim()) ?? hunk.newLines.find((l) => l.trim()) ?? "").slice(0, 80);
      unported.push(`main line ${hunk.o + 1} ("${first}")${ambiguous.length ? `, more than one match in ${ambiguous.join(", ")}` : ""}`);
    }
  }
  for (const target of targets) {
    const text = fromLines(target.lines);
    if (text === target.before) continue;
    const row = { file: rel, preview: `${PREVIEW}/${target.path}`, outcome: "merged", detail: `${target.hunks} hunk(s)` };
    const repeated = repeatedBlocks(target.before, theirsText, text);
    if (repeated.length) {
      row.outcome = "conflict";
      row.detail = `the result repeats ${repeated.join(", ")}: main added a block the preview already carries in its own form; keep one, then --resolved`;
    }
    rows.push(row);
    if (!dryRun) writeFileSync(target.dest, text);
  }
  if (doubled.length) {
    rows.push({
      file: rel,
      preview: home.split.map((p) => `${PREVIEW}/${p}`).join(", "),
      outcome: "conflict",
      detail: `new text landed in more than one file: ${doubled.join("; ")}. Keep it in the file it belongs to (a rule both routes share goes in SKILL.md), delete the other copy, then --resolved`,
    });
  }
  if (unported.length) {
    rows.push({
      file: rel,
      preview: home.split.map((p) => `${PREVIEW}/${p}`).join(", "),
      outcome: "review",
      detail: `${unported.length} change(s) of main's ${rel} are in none of these files (text the preview words its own way, such as the front matter): ${unported.join("; ")}. Port by hand where they belong, then --resolved`,
    });
  }
  if (rows.length === 0) rows.push({ file: rel, preview: home.split.map((p) => `${PREVIEW}/${p}`).join(", "), outcome: "merged", detail: "already carried" });
  return rows;
}

const BLOCK_LINE = /^(<!--skill-flavor:[^:\n]+:start-->|#{1,6} \S.*)$/gm;

function blockCounts(text) {
  const counts = new Map();
  for (const [line] of text.matchAll(BLOCK_LINE)) counts.set(line, (counts.get(line) ?? 0) + 1);
  return counts;
}

/**
 * The headings and flavor-block start markers that `merged` holds more often
 * than either side did. `git merge-file` reports a clean merge when main adds a
 * section the preview already added in its own (SDK) form a line or two away, and
 * the result then holds both copies. *Example:* main and the preview both add
 * `## Steps Project Skills Hand Off` with a `handoff-steps` flavor block before
 * `## Critical Rules`, with different rows; the merge keeps both, one after the other.
 */
export function repeatedBlocks(ours, theirs, merged) {
  const o = blockCounts(ours);
  const t = blockCounts(theirs);
  return [...blockCounts(merged)]
    .filter(([line, n]) => n > Math.max(o.get(line) ?? 0, t.get(line) ?? 0))
    .map(([line]) => `"${line}"`);
}

const MARKER_START = /^<!--skill-flavor:([^:\n]+):start-->$/gm;

function repeatedMarkers(text) {
  const seen = new Set();
  const twice = new Set();
  for (const [, name] of text.matchAll(MARKER_START)) (seen.has(name) ? twice : seen).add(name);
  return [...twice];
}

/** Byte copies at main's path that differ from main's tree `tree`: `[previewPath]`. */
export function divergedCopies(root, marker, tree) {
  const out = [];
  for (const [rel, hash] of Object.entries(treeFiles(root, tree))) {
    const home = previewPathFor(marker, rel);
    if (!home.identical) continue;
    const dest = path.join(root, PREVIEW, home.path);
    if (!existsSync(dest) || !readFileSync(dest).equals(blob(root, hash))) out.push(`${PREVIEW}/${home.path}`);
  }
  return out;
}

/** Marker `files` entries that name a main file `tree` lacks, or a preview file that does not exist. */
export function staleMarkerEntries(root, marker, tree) {
  const files = treeFiles(root, tree);
  const out = [];
  for (const rel of Object.keys(marker.files)) {
    if (!(rel in files)) out.push(`files["${rel}"]: ${UPSTREAM} has no ${rel}`);
    for (const { path: p } of previewTargets(previewPathFor(marker, rel))) {
      if (!existsSync(path.join(root, PREVIEW, p))) out.push(`files["${rel}"]: ${PREVIEW}/${p} does not exist`);
    }
  }
  return out;
}

/** After a blocked sync is resolved by hand: move the marker to `rev`, refusing while conflict markers remain. */
export function markResolved({ root = REPO_ROOT, to = "HEAD" } = {}) {
  const marker = readMarker(root);
  if (to === "HEAD") assertCommitted(root);
  const target = upstreamTree(root, to);
  const left = [];
  for (const rel of Object.keys(treeFiles(root, target))) {
    for (const { path: p } of previewTargets(previewPathFor(marker, rel))) {
      const dest = path.join(root, PREVIEW, p);
      if (!existsSync(dest)) continue;
      const text = readFileSync(dest, "utf8");
      if (CONFLICT_LINE.test(text)) left.push(`${PREVIEW}/${p}`);
      const twice = repeatedMarkers(text);
      if (twice.length) left.push(`${PREVIEW}/${p} (flavor block ${twice.join(", ")} appears twice)`);
    }
  }
  if (left.length) throw new Error(`conflict markers or a repeated flavor block remain in:\n  ${[...new Set(left)].join("\n  ")}`);
  const diverged = divergedCopies(root, marker, target);
  if (diverged.length) {
    throw new Error(`these must be byte copies of main's skill at ${to}, and are not:\n  ${diverged.join("\n  ")}\nMove preview-only text to an SDK page, then copy main's file back.`);
  }
  writeMarker(root, { ...marker, tree: target });
  return { to: target };
}

/**
 * Whether any file under either solution tree, the marker, or one of `also`
 * (repo-relative paths) changed between `since` and `to`. CI's scope test, so a
 * PR that touches none of them passes a required check without being checked.
 */
export function solutionChanged({ root = REPO_ROOT, since, to = "HEAD", also = [] }) {
  const changed = gitText(root, ["diff", "--name-only", since, to]).split("\n").filter(Boolean);
  return changed.some((f) => f.startsWith(`${UPSTREAM}/`) || f.startsWith(`${PREVIEW}/`) || f === MARKER || also.includes(f));
}

/** CI: `null` when in sync (or out of scope), else the failure message. */
export function check({ root = REPO_ROOT, to = "HEAD", changedSince } = {}) {
  if (changedSince && !solutionChanged({ root, since: changedSince, to })) return null;
  const marker = readMarker(root);
  const target = upstreamTree(root, to);
  if (target === marker.tree) {
    const stale = staleMarkerEntries(root, marker, target);
    if (stale.length) {
      return [`${MARKER} maps files that do not exist:`, ...stale.map((p) => `  ${p}`), "", "Remove or correct those entries."].join("\n");
    }
    const diverged = divergedCopies(root, marker, target);
    if (diverged.length === 0) return null;
    return [
      `These preview pages must be byte copies of ${UPSTREAM}, and are not:`,
      ...diverged.map((p) => `  ${p}`),
      "",
      "Both authoring routes read them, and promotion replaces the main skill with the preview copy.",
      "Put preview-only (SDK route) text in an SDK page, such as references/sdk-route.md or",
      `references/sdk-develop-solution.md, and copy main's file back. See docs/guides/uipath-solution-rule-map.md.`,
    ].join("\n");
  }
  const synced = commitForTree(root, marker.tree, to);
  return [
    `${UPSTREAM} changed, but the change is not ported into ${PREVIEW}.`,
    `  ${MARKER} records tree ${marker.tree}${synced ? ` (${synced.sha.slice(0, 9)} ${synced.subject})` : ""}`,
    `  ${UPSTREAM} at ${to} is tree ${target}`,
    "",
    "The preview solution skill is a fork of the main one: every main change is ported in the same PR.",
    "Merge or rebase onto origin/main, then run:",
    "",
    `  ${COMMAND}`,
    "",
    "It replays the main change onto the preview copy (3-way merge) and moves the marker. Commit the result.",
  ].join("\n");
}

function parseArgs(argv) {
  const opts = { mode: "sync" };
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    if (a === "--dry-run") opts.dryRun = true;
    else if (a === "--resolved") opts.mode = "resolved";
    else if (a === "--check") opts.mode = "check";
    else if (["--to", "--from", "--changed-since"].includes(a) && argv[i + 1]) {
      opts[{ "--to": "to", "--from": "from", "--changed-since": "changedSince" }[a]] = argv[++i];
    } else return null;
  }
  return opts;
}

function main(argv) {
  const opts = parseArgs(argv);
  if (!opts) {
    console.error(
      "usage: sync-preview-solution.mjs [--to <rev>] [--from <tree-ish>] [--dry-run] | --resolved [--to <rev>] | --check [--changed-since <rev>]",
    );
    return 2;
  }
  try {
    if (opts.mode === "check") {
      const failure = check(opts);
      if (failure) {
        console.error(failure);
        return 1;
      }
      console.log(`${PREVIEW} is synced with ${UPSTREAM}`);
      return 0;
    }
    if (opts.mode === "resolved") {
      const { to } = markResolved(opts);
      console.log(`marker moved to tree ${to}`);
      return 0;
    }
    const { from, to, results, markerMoved } = sync(opts);
    if (from === to) {
      console.log(`nothing to port: ${PREVIEW} is synced with ${UPSTREAM} (tree ${to})`);
      return 0;
    }
    const synced = commitForTree(REPO_ROOT, from, opts.to ?? "HEAD");
    console.log(`porting ${UPSTREAM}: tree ${from}${synced ? ` (${synced.sha.slice(0, 9)} ${synced.subject})` : ""} -> ${to}`);
    for (const r of results) {
      console.log(`  ${r.outcome.padEnd(8)} ${r.file}${r.preview && r.preview !== `${PREVIEW}/${r.file}` ? ` -> ${r.preview}` : ""}${r.detail ? `: ${r.detail}` : ""}`);
    }
    const blocked = results.filter((r) => BLOCKING.has(r.outcome));
    if (opts.dryRun) {
      console.log(blocked.length ? `dry run: ${blocked.length} file(s) need a person` : "dry run: ports cleanly");
      return blocked.length ? 1 : 0;
    }
    if (blocked.length) {
      console.error(
        `\n${blocked.length} file(s) need a person; the marker did not move. Resolve them, then run:\n\n  ${COMMAND} --resolved`,
      );
      return 1;
    }
    console.log(markerMoved ? `marker moved to tree ${to}; commit ${PREVIEW} and ${MARKER}` : "");
    return 0;
  } catch (err) {
    console.error(err.message);
    return 2;
  }
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  process.exitCode = main(process.argv.slice(2));
}
