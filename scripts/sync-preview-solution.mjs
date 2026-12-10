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
 *   "references/x.md": "references/y.md"           the preview moved it
 *   "references/x.md": { "dropped": "<why>" }       the preview has no copy; a main
 *                                                    change to it is listed for review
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
 *               preview copy is missing: nothing is written, a person decides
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
  const marker = JSON.parse(readFileSync(file, "utf8"));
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

/** Where the preview keeps main's `rel`: `{ path }`, or `{ dropped }`. */
export function previewPathFor(marker, rel) {
  const entry = marker.files[rel];
  if (entry === undefined) return { path: rel };
  if (typeof entry === "string") return { path: entry };
  if (entry && typeof entry.dropped === "string") return { dropped: entry.dropped };
  throw new Error(`${MARKER}: files["${rel}"] must be a preview path or { "dropped": "<why>" }`);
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
      const result = { file: rel, preview: home.path ? `${PREVIEW}/${home.path}` : null, outcome: "", detail: "" };
      results.push(result);

      if (home.dropped) {
        result.outcome = "review";
        result.detail = `changed on main; the preview drops it (${home.dropped}). Port by hand if the change matters, then --resolved`;
        continue;
      }
      const dest = path.join(root, PREVIEW, home.path);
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
      if (!dryRun) writeFileSync(dest, merge.stdout);
    }
  } finally {
    rmSync(scratch, { recursive: true, force: true });
  }

  const blocked = results.some((r) => r.outcome === "conflict" || r.outcome === "review");
  if (!blocked && !dryRun) writeMarker(root, { ...marker, tree: target });
  return { from: base, to: target, results, markerMoved: !blocked && !dryRun };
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

/** After a blocked sync is resolved by hand: move the marker to `rev`, refusing while conflict markers remain. */
export function markResolved({ root = REPO_ROOT, to = "HEAD" } = {}) {
  const marker = readMarker(root);
  if (to === "HEAD") assertCommitted(root);
  const target = upstreamTree(root, to);
  const left = [];
  for (const rel of Object.keys(treeFiles(root, target))) {
    const home = previewPathFor(marker, rel);
    if (!home.path) continue;
    const dest = path.join(root, PREVIEW, home.path);
    if (!existsSync(dest)) continue;
    const text = readFileSync(dest, "utf8");
    if (CONFLICT_LINE.test(text)) left.push(`${PREVIEW}/${home.path}`);
    const twice = repeatedMarkers(text);
    if (twice.length) left.push(`${PREVIEW}/${home.path} (flavor block ${twice.join(", ")} appears twice)`);
  }
  if (left.length) throw new Error(`conflict markers or a repeated flavor block remain in:\n  ${left.join("\n  ")}`);
  writeMarker(root, { ...marker, tree: target });
  return { to: target };
}

/** CI: `null` when in sync (or out of scope), else the failure message. */
export function check({ root = REPO_ROOT, to = "HEAD", changedSince } = {}) {
  if (changedSince) {
    const changed = gitText(root, ["diff", "--name-only", changedSince, to]).split("\n").filter(Boolean);
    const relevant = changed.filter(
      (f) => f.startsWith(`${UPSTREAM}/`) || f.startsWith(`${PREVIEW}/`) || f === MARKER,
    );
    if (relevant.length === 0) return null;
  }
  const marker = readMarker(root);
  const target = upstreamTree(root, to);
  if (target === marker.tree) return null;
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
    const blocked = results.filter((r) => r.outcome === "conflict" || r.outcome === "review");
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
