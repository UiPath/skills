#!/usr/bin/env node
// Check an SDD's rules-project rows against the rule projects they name
// (assets/templates/*-sdd-template.md, the rule-reuse block; references/design/business-rules-guide.md § 2c),
// run before the ready flip beside br-coverage.mjs.
//
// Usage: node rule-binding-check.mjs <SDD.md> [<child-SDD.md> ...] [--write]
// For every row whose Source cell holds a link, four things must hold, and none of them is visible to the build:
//   1. the Source link resolves to a .dmn on disk;
//   2. every decision id the Entry point cites is declared in that .dmn;
//   3. the Rules Project cell equals project.uiproj's name character for character — a caller binds by that
//      exact string, so a case difference resolves to no resource and fails at run time with an empty log;
//   4. every `Reads as` path is decision-keyed and matches the entry point's own output schema — a caller that
//      reads `=result.<decision>` gets the wrapper object, and the SDK's check, compile and validate all pass.
// Exit 0 and "OK". Exit 1 with one FAIL line per defect. Exit 2 on a usage error.
// --write puts each row's verdict in its Check column.
import { existsSync, readFileSync, writeFileSync, readdirSync } from "node:fs";
import { dirname, join, resolve, basename } from "node:path";

const args = process.argv.slice(2);
const write = args.includes("--write");
const sdds = args.filter((a) => !a.startsWith("--"));
if (!sdds.length) {
  console.error("usage: node rule-binding-check.mjs <SDD.md> [<child-SDD.md> ...] [--write]");
  process.exit(2);
}

const fails = [];
let checked = 0;

for (const sddPath of sdds) {
  if (!existsSync(sddPath)) { fails.push(`${sddPath}: no such file`); continue; }
  const sdd = readFileSync(sddPath, "utf8");
  const base = dirname(resolve(sddPath));
  const block = sdd.match(/<!-- rule-reuse:start -->([\s\S]*?)<!-- rule-reuse:end -->/);
  if (!block) continue;                       // no rules-project block: nothing to check here

  const lines = block[1].split("\n");
  const header = lines.find((l) => /^\|/.test(l) && /Source/i.test(l));
  if (!header) { fails.push(`${basename(sddPath)}: the rule-reuse block has no Source column`); continue; }
  const col = Object.fromEntries(header.split("|").slice(1, -1).map((c, i) => [c.trim().toLowerCase(), i]));
  const verdicts = new Map();

  for (const line of lines) {
    if (!/^\|/.test(line) || /^\|\s*-+/.test(line) || line === header) continue;
    const cells = line.split("|").slice(1, -1).map((c) => c.trim());
    const project = (cells[col["rules project"] ?? col["project"]] ?? "").replace(/`/g, "");
    const source = cells[col["source"]] ?? "";
    const entry = (cells[col["entry point called"]] ?? "").replace(/`/g, "");
    const reads = cells[col["reads as"]] ?? "";
    if (project.startsWith("<")) continue;    // an unfilled template row
    const link = source.match(/\]\(([^)]+)\)/);
    if (!link) continue;                      // Source empty: the build creates this project, nothing to check
    checked++;
    const where = `${basename(sddPath)} row "${project}"`;

    // 1. the .dmn resolves
    const dmnPath = resolve(base, decodeURIComponent(link[1]));
    if (!existsSync(dmnPath)) { fails.push(`${where}: Source does not resolve — ${dmnPath}`); verdicts.set(project, "missing file"); continue; }
    const dmn = readFileSync(dmnPath, "utf8");
    const ids = [...dmn.matchAll(/<(?:\w+:)?decision\b[^>]*\bid="([^"]+)"/g)].map((m) => m[1]);

    // 3. the name is the project's own, character for character
    const root = dirname(dmnPath);
    const projFile = join(root, "project.uiproj");
    if (!existsSync(projFile)) { fails.push(`${where}: no project.uiproj beside the .dmn`); verdicts.set(project, "no project file"); continue; }
    const real = JSON.parse(readFileSync(projFile, "utf8")).name ?? basename(root);
    if (real !== project) {
      fails.push(`${where}: the project is named "${real}" — a caller binds by that exact string, and "${project}" resolves to no resource`);
      verdicts.set(project, "name mismatch"); continue;
    }

    // 2. every decision id cited is declared
    const frag = entry.includes("#") ? entry.split("#")[1] : null;
    if (frag && !ids.includes(frag)) {
      fails.push(`${where}: decision "${frag}" is not in ${basename(dmnPath)} — declared: ${ids.join(", ") || "none"}`);
      verdicts.set(project, "id missing"); continue;
    }
    if (!frag && !ids.length) { fails.push(`${where}: ${basename(dmnPath)} declares no decision`); verdicts.set(project, "no decisions"); continue; }

    // 4. every Reads as path matches the entry point's output schema
    const epFile = join(root, "entry-points.json");
    let pathFails = 0;
    if (existsSync(epFile)) {
      const entries = JSON.parse(readFileSync(epFile, "utf8")).entryPoints ?? [];
      const ep = entries.find((e) => e.filePath === entry) ?? entries.find((e) => !e.filePath.includes("#"));
      const props = ep?.output?.properties ?? {};
      const legal = new Set();
      for (const [decision, shape] of Object.entries(props)) {
        const cols = Object.keys(shape.properties ?? {});
        if (cols.length) for (const c of cols) legal.add(`=result.${decision}.${c}`);
        else legal.add(`=result.${decision}`);
      }
      for (const expr of (reads.match(/=result\.[A-Za-z0-9_.]+/g) ?? [])) {
        if (legal.size && !legal.has(expr)) {
          const wrapper = [...legal].some((l) => l.startsWith(`${expr}.`));
          fails.push(wrapper
            ? `${where}: "${expr}" reads the decision's wrapper object — the value is ${[...legal].filter((l) => l.startsWith(`${expr}.`)).join(" or ")}`
            : `${where}: "${expr}" is not in the entry point's output schema — it answers ${[...legal].join(", ")}`);
          pathFails++;
        }
      }
    }
    if (pathFails) { verdicts.set(project, "read path"); continue; }
    verdicts.set(project, `OK · ${ids.length} decision${ids.length === 1 ? "" : "s"}`);
  }

  if (write && verdicts.size) {
    const i = col["check"];
    const patched = sdd.replace(/<!-- rule-reuse:start -->([\s\S]*?)<!-- rule-reuse:end -->/, (_m, body) =>
      "<!-- rule-reuse:start -->" + body.split("\n").map((l) => {
        if (!/^\|/.test(l) || /^\|\s*-+/.test(l) || l === header || i === undefined) return l;
        const cells = l.split("|");
        const name = (cells[1 + (col["rules project"] ?? col["project"])] ?? "").trim().replace(/`/g, "");
        if (!verdicts.has(name)) return l;
        cells[1 + i] = ` ${verdicts.get(name)} `;
        return cells.join("|");
      }).join("\n") + "<!-- rule-reuse:end -->");
    writeFileSync(sddPath, patched);
  }
}

if (fails.length) { for (const f of fails) console.log(`FAIL: ${f}`); process.exit(1); }
console.log(`OK: ${checked} rule binding${checked === 1 ? "" : "s"} resolve`);
