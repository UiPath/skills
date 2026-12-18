#!/usr/bin/env node
// Generate an SDD's rules-project rows from the rule projects themselves
// (assets/templates/*-sdd-template.md, the rule-reuse block; references/design/business-rules-guide.md § 2c).
//
// Usage: node rule-reuse-block.mjs --sdd <SDD.md> --called-from <project>=<node> [...] <project-dir> [<project-dir> ...]
// Every cell comes from the project: its name from project.uiproj, its entry points and decision ids and the
// decision-keyed reader path from entry-points.json, its test file from tests.json beside or above it, its Source
// link relative to the SDD. Nothing here is inferred from a name. Prints the block; --write replaces the rows
// between <!-- rule-reuse:start --> and <!-- rule-reuse:end --> in the SDD.
// Exit 0 and the block. Exit 1 with one FAIL line per project that cannot be read. Exit 2 on a usage error.
import { existsSync, readFileSync, writeFileSync, readdirSync } from "node:fs";
import { dirname, join, relative, resolve, basename } from "node:path";

const argv = process.argv.slice(2);
const opt = (name) => { const i = argv.indexOf(name); return i === -1 ? null : argv[i + 1]; };
const flag = (name) => argv.includes(name);
const sddPath = opt("--sdd");
const write = flag("--write");
const calledFrom = {};
for (let i = 0; i < argv.length; i++) {
  if (argv[i] === "--called-from" && argv[i + 1]?.includes("=")) {
    const [k, v] = argv[i + 1].split("=");
    calledFrom[k] = v;
  }
}
const dirs = argv.filter((a, i) => !a.startsWith("--") && argv[i - 1] !== "--sdd" && argv[i - 1] !== "--called-from");

if (!sddPath || dirs.length === 0) {
  console.error("usage: node rule-reuse-block.mjs --sdd <SDD.md> [--called-from <project>=<node>] <project-dir> [...]");
  process.exit(2);
}

const base = dirname(resolve(sddPath));
const link = (p) => encodeURI(relative(base, p));
const fails = [];
const rows = [];

for (const dir of dirs) {
  const root = resolve(dir);
  const proj = join(root, "project.uiproj");
  const eps = join(root, "entry-points.json");
  if (!existsSync(proj)) { fails.push(`${dir}: no project.uiproj — not a rules project`); continue; }
  if (!existsSync(eps)) { fails.push(`${dir}: no entry-points.json — build and refresh the project first`); continue; }

  // the name is the project's own, character for character: a caller binds by this exact string
  const name = JSON.parse(readFileSync(proj, "utf8")).name ?? basename(root);
  const dmn = readdirSync(root).find((f) => f.endsWith(".dmn"));
  if (!dmn) { fails.push(`${name}: no .dmn in ${dir}`); continue; }

  const entries = JSON.parse(readFileSync(eps, "utf8")).entryPoints ?? [];
  if (!entries.length) { fails.push(`${name}: entry-points.json declares none`); continue; }

  // the entry point a caller binds to: the whole-rule one when the project publishes it, else the only decision
  const whole = entries.find((e) => !e.filePath.includes("#"));
  const bind = whole ?? entries[0];
  const decisions = entries.filter((e) => e.filePath.includes("#"));

  // the reader path is decision-keyed and is read, never inferred from the decision name
  const out = bind.output ?? {};
  const reads = Object.entries(out.properties ?? {}).map(([decision, shape]) => {
    const col = Object.keys(shape.properties ?? {})[0];
    return col ? `\`=result.${decision}.${col}\`` : `\`=result.${decision}\``;
  });

  const testsHere = join(root, "tests.json");
  const testsAbove = join(root, "..", "..", "tests.json");
  const tests = existsSync(testsHere) ? `[tests.json](${link(testsHere)})`
    : existsSync(testsAbove) ? `[tests.json](${link(resolve(testsAbove))}) (block level)`
    : "none";

  rows.push({
    name,
    source: `[${dmn}](${link(join(root, dmn))})`,
    decisions: decisions.length ? decisions.map((d) => d.displayName).join(", ") : bind.displayName,
    bind: `\`${bind.filePath}\``,
    reads: reads.join("<br>") || "—",
    node: calledFrom[name] ? `\`${calledFrom[name]}\`` : "<CALLED_FROM>",
  });
}

if (fails.length) { for (const f of fails) console.log(`FAIL: ${f}`); process.exit(1); }

const block = [
  "| Rules Project | Source | Decisions | Entry point called | Reads as | Called From Node | Check |",
  "|---|---|---|---|---|---|---|",
  ...rows.map((r) => `| \`${r.name}\` | ${r.source} | ${r.decisions} | ${r.bind} | ${r.reads} | ${r.node} | |`),
].join("\n");

if (write) {
  const sdd = readFileSync(sddPath, "utf8");
  if (!/<!-- rule-reuse:start -->[\s\S]*?<!-- rule-reuse:end -->/.test(sdd)) {
    console.log("FAIL: the SDD has no rule-reuse block to replace");
    process.exit(1);
  }
  writeFileSync(sddPath, sdd.replace(/<!-- rule-reuse:start -->[\s\S]*?<!-- rule-reuse:end -->/,
    `<!-- rule-reuse:start -->\n${block}\n<!-- rule-reuse:end -->`));
  console.log(`OK: ${rows.length} rule project(s) written into ${sddPath}`);
} else {
  console.log(block);
}
