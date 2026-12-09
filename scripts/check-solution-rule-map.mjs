#!/usr/bin/env node
/**
 * Every rule of `skills/uipath-solution` has exactly one home in the rule map.
 *
 * Short version: the next generation of the solution skill
 * (`preview/skills/uipath-solution`, authored through the Maestro Solution
 * SDK) drops, moves or keeps each rule of today's skill. The map
 * (`docs/guides/uipath-solution-rule-map.md`) records which. This check fails
 * when today's skill gains a rule, an anti-pattern, a reference file or a
 * gotcha heading the map does not list, so nothing the skill teaches is lost
 * by the time the new generation is promoted.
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
 * A map row is `| <item> | dropped / moved / kept | <where, or why> |`. A
 * `kept` row must link the preview file that keeps it, and that file must
 * exist. A row whose item the skill does not have (yet, or any more) is only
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
 * Usage: node scripts/check-solution-rule-map.mjs [--skill <dir>] [--map <file>] [--preview <dir>]
 */
import { existsSync, readFileSync, readdirSync, statSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const REPO_ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
export const SKILL_DIR = path.join(REPO_ROOT, "skills", "uipath-solution");
export const MAP_FILE = path.join(REPO_ROOT, "docs", "guides", "uipath-solution-rule-map.md");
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

/** The bold leads of the numbered items under the `## <title>` section of `text`. */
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
    if (item) leads.push(normalize(item[1]));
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

/** Every item of the skill at `skillDir`, as the map spells it. */
export function skillItems(skillDir = SKILL_DIR) {
  const items = [];
  const skill = readFileSync(path.join(skillDir, "SKILL.md"), "utf8");
  for (const lead of numberedLeads(skill, "Critical Rules")) items.push(`rule: ${lead}`);
  for (const lead of numberedLeads(skill, "Anti-patterns")) items.push(`anti-pattern: ${lead}`);

  const refs = path.join(skillDir, "references");
  for (const rel of markdownFiles(refs)) {
    items.push(`file: references/${rel}`);
    const text = readFileSync(path.join(refs, rel), "utf8");
    const name = rel;
    for (const h of headings(text)) {
      const label = h.level === 3 ? `${h.parent} › ${h.text}` : h.text;
      if (rel === "develop-solution.md") items.push(`heading: ${name} § ${label}`);
      else if (h.level === 3 && /gotchas/i.test(h.parent ?? "")) items.push(`heading: ${name} § ${label}`);
    }
  }
  return items;
}

/** Split one Markdown table row into its cells, honouring `\|`. */
function cells(row) {
  const inner = row.trim().replace(/^\|/, "").replace(/\|$/, "");
  return inner.split(/(?<!\\)\|/).map((c) => c.trim().replace(/\\\|/g, "|"));
}

/** `[{ item, home, where, line }]` for every item row of the map. */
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
    const [item, home, where] = cells(line);
    if (!item || !ITEM_KINDS.test(item)) return;
    rows.push({ item: normalize(item), home: (home ?? "").toLowerCase(), where: where ?? "", line: i + 1 });
  });
  return rows;
}

/** Every problem with the map against the skill, as readable lines. Empty when the map is complete. */
export function checkRuleMap({ skillDir = SKILL_DIR, mapFile = MAP_FILE, previewDir = PREVIEW_DIR } = {}) {
  const problems = [];
  const items = skillItems(skillDir);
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
  for (const row of rows) {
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

/** `{ dropped, moved, kept }` row counts. */
export function homeCounts(mapFile = MAP_FILE) {
  const counts = Object.fromEntries(HOMES.map((h) => [h, 0]));
  for (const row of mapRows(readFileSync(mapFile, "utf8"))) if (row.home in counts) counts[row.home] += 1;
  return counts;
}

function main(argv) {
  const opts = {};
  for (let i = 0; i < argv.length; i += 2) {
    const key = { "--skill": "skillDir", "--map": "mapFile", "--preview": "previewDir" }[argv[i]];
    if (!key || argv[i + 1] === undefined) {
      console.error("usage: check-solution-rule-map.mjs [--skill <dir>] [--map <file>] [--preview <dir>]");
      return 2;
    }
    opts[key] = path.resolve(argv[i + 1]);
  }
  const problems = checkRuleMap(opts);
  for (const note of unmatchedRows(opts)) console.warn(`note: ${note}`);
  if (problems.length) {
    for (const p of problems) console.error(p);
    console.error(
      `\n${problems.length} problem(s). Every rule, anti-pattern, reference file and gotcha heading of skills/uipath-solution ` +
        "needs one row in docs/guides/uipath-solution-rule-map.md: dropped (why), moved (into which solution-sdk check or apply step) " +
        "or kept (which preview/skills/uipath-solution file).",
    );
    return 1;
  }
  const c = homeCounts(opts.mapFile);
  console.log(`rule map complete: ${c.dropped} dropped, ${c.moved} moved, ${c.kept} kept rows`);
  return 0;
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  process.exitCode = main(process.argv.slice(2));
}
