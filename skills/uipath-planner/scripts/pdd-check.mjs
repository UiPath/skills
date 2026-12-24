#!/usr/bin/env node
// Checks a PDD written from a genome (pdd-from-genome-guide.md):
// - the `<!-- planner-pdd:v1 -->` marker and every section of assets/templates/pdd-template.md;
// - the Document Control `Genome` row carries the genome's current genome-sha256;
// - the body (every section but Document Control, Open Points and the appendices) names no genome id
//   (D12, CQ4) outside backticks, no build identifier in backticks (a camelCase or PascalCase name, a
//   snake_case name with a lowercase letter, a code file) and no bare snake_case name. A code in capitals in
//   backticks is a value a rule tests (`ON_HOLD`). Nor does it name a robot: its actor is "the automation".
//   In a fenced block (the process map) only the node and edge labels are read: `D1{More refunds?}` holds
//   no genome id.
// Usage: node pdd-check.mjs <NAME>-pdd.md
// Prints `OK: ...` (exit 0) or one `FAIL: ...` line per defect (exit 1); exit 2 is a usage error.
import { readFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { genomeFingerprint, genomeRow } from "./sdd-fingerprint.mjs";

const path = process.argv[2];
if (!path) {
  console.log("usage: node pdd-check.mjs <NAME>-pdd.md");
  process.exit(2);
}
let text;
try {
  text = readFileSync(path, "utf8").replace(/^\uFEFF/, "").replace(/\r\n?/g, "\n");
} catch (e) {
  console.log(`usage: cannot read ${path}: ${e.message}`);
  process.exit(2);
}

const REQUIRED = [
  "Document Control", "Introduction", "Process Overview", "Process Map", "Process Steps", "Business Rules",
  "Exceptions", "Messages and Reports", "Changes From Today's Process", "Known Limitations", "Open Points",
  "Sign-off", "Appendix A — Message Texts", "Appendix B — Names People See", "Appendix C — Traceability",
];
// sections where genome ids and the names people see belong
const OUTSIDE_BODY = ["Document Control", "Open Points", "Appendix A — Message Texts", "Appendix B — Names People See", "Appendix C — Traceability"];
const GENOME_ID = /\b(?:D|CQ)\d{1,3}\b/g;
const BACKTICKED = /`([^`\n]+)`/g;
const MERMAID_LABEL = /\[[^\]]*\]|\([^)]*\)|\{[^}]*\}|\|[^|]*\||"[^"]*"/g;
// a snake_case name outside backticks and addresses: a field, a code, a file or folder name
const BARE_SNAKE = /\b[A-Za-z0-9]+(?:_[A-Za-z0-9]+)+\b/g;
const URL = /https?:\/\/\S+/g;
const ROBOT = /\brobots?\b/gi;
const SHOWN = 3;

const fails = [];
const title = (heading) => heading.replace(/^\d+\.\s+/, "").trim();

/** H2 sections in order: their title (the number dropped) and their lines with 1-based line numbers, each marked when fenced. */
function sections(lines) {
  const out = [];
  let current = { title: "", lines: [] };
  let fenced = false;
  lines.forEach((line, i) => {
    if (/^```/.test(line)) fenced = !fenced;
    const h2 = !fenced && line.match(/^## (.+?)\s*$/);
    if (h2) {
      out.push(current);
      current = { title: title(h2[1]), lines: [] };
      return;
    }
    current.lines.push({ n: i + 1, line, fenced });
  });
  out.push(current);
  return out;
}

const lines = text.split("\n");
const all = sections(lines);

if (!text.includes("<!-- planner-pdd:v1 -->")) fails.push("no `<!-- planner-pdd:v1 -->` marker: write it above `## 1. Document Control`, as pdd-template.md places it");

const present = new Set(all.map((s) => s.title));
const missing = REQUIRED.filter((t) => !present.has(t));
if (missing.length) fails.push(`missing section(s): ${missing.join("; ")} — write every section of pdd-template.md; one whose subject the genome lacks says so in one line`);

const row = genomeRow(text);
if (!row) {
  fails.push("Document Control has no `| **Genome** | <relative path> · genome-sha256 <fingerprint> |` row");
} else {
  let actual;
  try {
    actual = genomeFingerprint(resolve(dirname(path), row.path));
  } catch (e) {
    fails.push(`Genome row names ${row.path}, which cannot be read: ${e.message}`);
  }
  if (actual && actual !== row.fingerprint) fails.push(`Genome row's genome-sha256 does not match ${row.path}: the genome changed since the PDD was written — write the PDD again from it, then the value \`node sdd-fingerprint.mjs --genome <genome>\` prints`);
}

const shown = (hits) => hits.slice(0, SHOWN).map((h) => `line ${h.n} '${h.what}'`).join("; ") + (hits.length > SHOWN ? `; and ${hits.length - SHOWN} more` : "");

const ids = [];
const code = [];
const robots = [];
for (const section of all.filter((s) => s.title && !OUTSIDE_BODY.includes(s.title))) {
  for (const { n, line, fenced } of section.lines) {
    const text = fenced ? (line.match(MERMAID_LABEL) ?? []).join(" ") : line;
    const plain = text.replace(BACKTICKED, "");
    for (const m of plain.matchAll(GENOME_ID)) ids.push({ n, what: m[0] });
    for (const m of plain.matchAll(ROBOT)) robots.push({ n, what: m[0] });
    for (const m of text.matchAll(BACKTICKED)) {
      const token = m[1].trim();
      if (/[\s{}]/.test(token)) continue; // a text with words or inserted values
      if (/[a-z][A-Z]|[A-Z]{2,}[a-z]|^(?=.*[a-z]).*[A-Za-z0-9]_[A-Za-z0-9]|\.(?:xaml|cs|vb|py|ps1|json|js)$/.test(token)) code.push({ n, what: token });
    }
    for (const m of plain.replace(URL, "").matchAll(BARE_SNAKE)) code.push({ n, what: m[0] });
  }
}
if (ids.length) fails.push(`${ids.length} genome id(s) in the body: ${shown(ids)} — name the PDD's own step, rule (R<n>) or exception (X<n>); genome ids go in Open Points and Appendix C only`);
if (code.length) fails.push(`${code.length} build identifier(s) in the body: ${shown(code)} — write what each means for the work; a name people see goes in Appendix B; a code in capitals a rule tests stays in the rule, in backticks`);
if (robots.length) fails.push(`${robots.length} robot(s) named in the body: ${shown(robots)} — the actor is "the automation"; how many robots run it and under which account stay in the genome and the SDD`);

if (fails.length) {
  for (const f of fails) console.log(`FAIL: ${f}`);
  process.exit(1);
}
console.log(`OK: ${REQUIRED.length} sections, genome fingerprint current, no genome id, build identifier or robot in the body`);
