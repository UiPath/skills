#!/usr/bin/env node
/**
 * Every rule of `skills/uipath-solution` has a home on both routes of the preview skill.
 *
 * Short version: the preview solution skill (`preview/skills/uipath-solution`)
 * routes between the CLI route (today's `uip solution` authoring, kept as main's
 * own text) and the SDK route (the solution file and `solution-sdk`). The map
 * (`docs/guides/uipath-solution-rule-map.md`) records, for each rule of today's
 * skill, where the CLI route keeps it and whether the SDK route drops, moves or
 * keeps it. This check fails when today's skill gains a rule, an anti-pattern, a
 * reference file or a gotcha heading the map does not list, or when the CLI
 * route no longer holds main's text for a row, so nothing the skill teaches is
 * lost by the time the preview is promoted.
 *
 * What counts as an item of today's skill:
 *
 *   rule: <bold lead>            each numbered item under `## Critical Rules` in SKILL.md
 *   anti-pattern: <bold lead>    each numbered item under `## Anti-patterns` in SKILL.md
 *   file: references/<path>      each Markdown file under references/
 *   heading: <file> § <heading>  each `##` / `###` heading of references/develop-solution.md,
 *                                and each `###` under a `## … gotchas` heading of any other
 *                                reference. A `###` is written `<parent ##> › <###>`.
 *
 * A map row is
 *
 *   | <item> | <SDK home> | <SDK where, or why> | kept | <CLI where> |
 *
 * The SDK home is dropped / moved / kept; a `kept` one must link the preview file
 * that keeps it, and that file must exist. The CLI home is always `kept`, and its
 * link is checked against main's text:
 *
 *   rule / anti-pattern   main's whole numbered line is a line of the linked file,
 *                         with its links rewritten for that file's folder
 *   file / heading        the linked page is the preview's byte copy of main's page
 * A row whose item the skill does not have (yet, or any more) is only
 * reported, never a failure: a skill PR that removes or rewords a rule then
 * cannot turn this check red, and a row can be added ahead of the skill PR
 * that brings its item.
 *
 * *Example.* Someone adds `### Queues need a unique name` under
 * `## Variations and Gotchas` in `references/develop-solution.md`. The check
 * fails with:
 *
 *   not in the rule map: heading: develop-solution.md § Variations and Gotchas › Queues need a unique name
 *
 * Fix: add a row for it to the map, saying where that rule lives in the
 * preview skill (or why it is dropped, or which `solution-sdk` code took it).
 *
 * At promotion the current tree moves to `classic/skills/uipath-solution`;
 * point SKILL_DIR there in the same change.
 *
 * CI runs it once, scoped: `--changed-since <rev>` passes without checking when
 * no file under either solution tree, the sync marker or the map changed
 * between <rev> and HEAD. A PR in another area then cannot turn red because a
 * solution PR merged on an older green run; the push-to-main run, whose <rev>
 * is the previous main commit, still checks the merge that brought the drift.
 *
 * Usage: node scripts/check-solution-rule-map.mjs [--skill <dir>] [--map <file>] [--preview <dir>] [--changed-since <rev>]
 */
import { existsSync, readFileSync, readdirSync, statSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

import { relinkFor, solutionChanged } from "./sync-preview-solution.mjs";

const REPO_ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
export const SKILL_DIR = path.join(REPO_ROOT, "skills", "uipath-solution");
export const MAP_REL = "docs/guides/uipath-solution-rule-map.md";
export const MAP_FILE = path.join(REPO_ROOT, ...MAP_REL.split("/"));
export const PREVIEW_DIR = path.join(REPO_ROOT, "preview", "skills", "uipath-solution");

export const HOMES = ["dropped", "moved", "kept"];
const ITEM_KINDS = /^(rule|anti-pattern|file|heading): /;
const FENCE = /^\s*(`{3,}|~{3,})/;

/** Collapse runs of whitespace, so a reflowed line still matches. */
export function normalize(text) {
  return text.replace(/\s+/g, " ").trim();
}

/** The lines outside fenced code blocks, with their text. */
function proseLines(text) {
  const out = [];
  let fence = null;
  for (const line of text.replace(/\r\n/g, "\n").split("\n")) {
    const m = FENCE.exec(line);
    if (m) {
      if (fence === null) fence = m[1];
      else if (m[1][0] === fence[0] && m[1].length >= fence.length) fence = null;
      continue;
    }
    if (fence === null) out.push(line);
  }
  return out;
}

/** `[{ lead, line }]`: the bold lead and the whole line of each numbered item under `## <title>`. */
function numberedLeads(text, title) {
  const leads = [];
  let inside = false;
  for (const line of proseLines(text)) {
    const h2 = /^##(?!#)\s+(.+?)\s*$/.exec(line);
    if (h2) {
      inside = normalize(h2[1]).toLowerCase() === title.toLowerCase();
      continue;
    }
    if (!inside) continue;
    const item = /^\d+\.\s+\*\*(.+?)\*\*/.exec(line);
    if (item) leads.push({ lead: normalize(item[1]), line });
  }
  return leads;
}

/** `[{ level, text, parent }]` for the `##` and `###` headings of `text`. */
function headings(text) {
  const out = [];
  let parent = null;
  for (const line of proseLines(text)) {
    const m = /^(#{2,3})(?!#)\s+(.+?)\s*#*\s*$/.exec(line);
    if (!m) continue;
    const level = m[1].length;
    const heading = normalize(m[2]);
    if (level === 2) parent = heading;
    out.push({ level, text: heading, parent: level === 3 ? parent : null });
  }
  return out;
}

function markdownFiles(dir, base = dir) {
  const out = [];
  for (const entry of readdirSync(dir).sort()) {
    const full = path.join(dir, entry);
    if (statSync(full).isDirectory()) out.push(...markdownFiles(full, base));
    else if (entry.endsWith(".md")) out.push(path.relative(base, full).split(path.sep).join("/"));
  }
  return out;
}

/**
 * Every item of the skill at `skillDir` with its source: `[{ item, line?, file }]`.
 * `line` is the whole numbered line of a rule or anti-pattern; `file` is the
 * skill-relative file the item is in.
 */
export function skillItemSources(skillDir = SKILL_DIR) {
  const out = [];
  const skill = readFileSync(path.join(skillDir, "SKILL.md"), "utf8");
  for (const { lead, line } of numberedLeads(skill, "Critical Rules")) out.push({ item: `rule: ${lead}`, line, file: "SKILL.md" });
  for (const { lead, line } of numberedLeads(skill, "Anti-patterns")) out.push({ item: `anti-pattern: ${lead}`, line, file: "SKILL.md" });

  const refs = path.join(skillDir, "references");
  for (const rel of markdownFiles(refs)) {
    const file = `references/${rel}`;
    out.push({ item: `file: ${file}`, file });
    const text = readFileSync(path.join(refs, rel), "utf8");
    for (const h of headings(text)) {
      const label = h.level === 3 ? `${h.parent} › ${h.text}` : h.text;
      if (rel === "develop-solution.md" || (h.level === 3 && /gotchas/i.test(h.parent ?? ""))) {
        out.push({ item: `heading: ${rel} § ${label}`, file });
      }
    }
  }
  return out;
}

/** Every item of the skill at `skillDir`, as the map spells it. */
export function skillItems(skillDir = SKILL_DIR) {
  return skillItemSources(skillDir).map((s) => s.item);
}

/** Split one Markdown table row into its cells, honouring `\|`. */
function cells(row) {
  const inner = row.trim().replace(/^\|/, "").replace(/\|$/, "");
  return inner.split(/(?<!\\)\|/).map((c) => c.trim().replace(/\\\|/g, "|"));
}

/** `[{ item, home, where, cliHome, cliWhere, line }]` for every item row of the map. */
export function mapRows(mapText) {
  const rows = [];
  let fence = null;
  mapText.replace(/\r\n/g, "\n").split("\n").forEach((line, i) => {
    const m = FENCE.exec(line);
    if (m) {
      if (fence === null) fence = m[1];
      else if (m[1][0] === fence[0] && m[1].length >= fence.length) fence = null;
      return;
    }
    if (fence !== null || !line.trim().startsWith("|")) return;
    const [item, home, where, cliHome, cliWhere] = cells(line);
    if (!item || !ITEM_KINDS.test(item)) return;
    rows.push({
      item: normalize(item),
      home: (home ?? "").toLowerCase(),
      where: where ?? "",
      cliHome: (cliHome ?? "").toLowerCase(),
      cliWhere: cliWhere ?? "",
      line: i + 1,
    });
  });
  return rows;
}

/** Every problem with the map against the skill, as readable lines. Empty when the map is complete. */
export function checkRuleMap({ skillDir = SKILL_DIR, mapFile = MAP_FILE, previewDir = PREVIEW_DIR } = {}) {
  const problems = [];
  const sources = new Map(skillItemSources(skillDir).map((s) => [s.item, s]));
  const items = [...sources.keys()];
  const rows = mapRows(readFileSync(mapFile, "utf8"));
  const byItem = new Map();
  for (const row of rows) {
    if (byItem.has(row.item)) problems.push(`${path.basename(mapFile)}:${row.line}: listed twice: ${row.item}`);
    byItem.set(row.item, row);
  }

  const seen = new Set();
  for (const item of items) {
    if (seen.has(item)) problems.push(`the skill has two items spelled the same way; give one a different heading: ${item}`);
    seen.add(item);
    if (!byItem.has(item)) problems.push(`not in the rule map: ${item}`);
  }
  const at = (row) => `${path.basename(mapFile)}:${row.line}`;
  const previewLinks = (where) =>
    [...where.matchAll(/\]\(([^)#\s]+)(?:#[^)\s]*)?\)/g)]
      .map((m) => path.resolve(path.dirname(mapFile), m[1]))
      .filter((p) => p === previewDir || p.startsWith(previewDir + path.sep));
  for (const row of rows) {
    // CLI route: always kept, as main's own text.
    if (row.cliHome !== "kept") {
      problems.push(`${at(row)}: the CLI route keeps every rule of main; its home must be "kept", not "${row.cliHome}": ${row.item}`);
    } else {
      const links = previewLinks(row.cliWhere);
      if (links.length === 0) problems.push(`${at(row)}: the CLI route column must link the preview file that keeps it: ${row.item}`);
      for (const p of links) if (!existsSync(p)) problems.push(`${at(row)}: CLI route links ${path.relative(REPO_ROOT, p)}, which does not exist: ${row.item}`);
      const source = sources.get(row.item);
      const target = links.find((p) => existsSync(p));
      if (source && target) {
        const rel = path.relative(previewDir, target).split(path.sep).join("/");
        if (source.line !== undefined) {
          const want = relinkFor(rel)(source.line);
          const lines = readFileSync(target, "utf8").replace(/\r\n/g, "\n").split("\n");
          if (!lines.includes(want)) problems.push(`${at(row)}: ${rel} does not hold main's line for ${row.item} (copy it from ${source.file}, or run the sync script)`);
        } else if (rel !== source.file) {
          problems.push(`${at(row)}: the CLI route keeps ${source.file} as a byte copy at the same path; link ${source.file}, not ${rel}: ${row.item}`);
        } else if (!readFileSync(target).equals(readFileSync(path.join(skillDir, source.file)))) {
          problems.push(`${at(row)}: ${rel} is not a byte copy of main's ${source.file}: ${row.item}`);
        }
      }
    }
    if (!HOMES.includes(row.home)) {
      problems.push(`${path.basename(mapFile)}:${row.line}: home must be one of ${HOMES.join(", ")}, not "${row.home}": ${row.item}`);
      continue;
    }
    if (!row.where.trim()) problems.push(`${path.basename(mapFile)}:${row.line}: says ${row.home} but not where or why: ${row.item}`);
    if (row.home === "kept") {
      const links = [...row.where.matchAll(/\]\(([^)#\s]+)(?:#[^)\s]*)?\)/g)].map((m) => m[1]);
      const inPreview = links
        .map((l) => path.resolve(path.dirname(mapFile), l))
        .filter((p) => p === previewDir || p.startsWith(previewDir + path.sep));
      if (inPreview.length === 0) problems.push(`${path.basename(mapFile)}:${row.line}: a kept row must link the preview file that keeps it: ${row.item}`);
      for (const p of inPreview) if (!existsSync(p)) problems.push(`${path.basename(mapFile)}:${row.line}: links ${path.relative(REPO_ROOT, p)}, which does not exist: ${row.item}`);
    }
  }
  return problems;
}

/** Map rows whose item the skill does not have: reported, not failed. */
export function unmatchedRows({ skillDir = SKILL_DIR, mapFile = MAP_FILE } = {}) {
  const items = new Set(skillItems(skillDir));
  return mapRows(readFileSync(mapFile, "utf8"))
    .filter((row) => !items.has(row.item))
    .map((row) => `${path.basename(mapFile)}:${row.line}: not in skills/uipath-solution (removed, reworded, or not merged yet): ${row.item}`);
}

/** `{ dropped, moved, kept, cli: { kept } }` row counts: the SDK route's homes, and the CLI route's. */
export function homeCounts(mapFile = MAP_FILE) {
  const counts = Object.fromEntries(HOMES.map((h) => [h, 0]));
  counts.cli = Object.fromEntries(HOMES.map((h) => [h, 0]));
  for (const row of mapRows(readFileSync(mapFile, "utf8"))) {
    if (row.home in counts) counts[row.home] += 1;
    if (row.cliHome in counts.cli) counts.cli[row.cliHome] += 1;
  }
  return counts;
}

/** CI scope: did either solution tree, the sync marker or the map change between `since` and `to`? */
export function ruleMapInScope({ root = REPO_ROOT, since, to = "HEAD" }) {
  return solutionChanged({ root, since, to, also: [MAP_REL] });
}

function main(argv) {
  const opts = {};
  let changedSince;
  for (let i = 0; i < argv.length; i += 2) {
    const key = { "--skill": "skillDir", "--map": "mapFile", "--preview": "previewDir", "--changed-since": "changedSince" }[argv[i]];
    if (!key || argv[i + 1] === undefined) {
      console.error("usage: check-solution-rule-map.mjs [--skill <dir>] [--map <file>] [--preview <dir>] [--changed-since <rev>]");
      return 2;
    }
    if (key === "changedSince") changedSince = argv[i + 1];
    else opts[key] = path.resolve(argv[i + 1]);
  }
  if (changedSince && !ruleMapInScope({ since: changedSince })) {
    console.log(`rule map not checked: no solution skill, preview, marker or map file changed since ${changedSince}`);
    return 0;
  }
  const problems = checkRuleMap(opts);
  for (const note of unmatchedRows(opts)) console.warn(`note: ${note}`);
  if (problems.length) {
    for (const p of problems) console.error(p);
    console.error(
      `\n${problems.length} problem(s). Every rule, anti-pattern, reference file and gotcha heading of skills/uipath-solution ` +
        "needs one row in docs/guides/uipath-solution-rule-map.md: on the SDK route dropped (why), moved (into which solution-sdk check " +
        "or apply step) or kept (which preview/skills/uipath-solution file); on the CLI route kept, as main's text.",
    );
    return 1;
  }
  const c = homeCounts(opts.mapFile);
  console.log(`rule map complete: CLI route ${c.cli.kept} kept; SDK route ${c.dropped} dropped, ${c.moved} moved, ${c.kept} kept rows`);
  return 0;
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  process.exitCode = main(process.argv.slice(2));
}
