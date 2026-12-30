#!/usr/bin/env node
// Check an SDD's rules-project block against the rule projects it names
// (assets/templates/*-sdd-template.md, the rule-reuse block; references/design/business-rules-guide.md § 2d),
// run before the ready flip beside br-coverage.mjs.
//
// Usage: node rule-binding-check.mjs <SDD.md> [<child-SDD.md> ...] [--write]
// The block's four columns are for a reader; what a build binds with is the <!-- rule-bindings: [...] --> JSON
// comment beside them. For every binding that names a project on disk, four things must hold, and none of them is
// visible to the build:
//   1. `dmn` resolves to a .dmn on disk;
//   2. the decision id `entry` cites is declared in that .dmn;
//   3. `project` equals project.uiproj's name character for character — a caller binds by that exact string, so a
//      case difference resolves to no resource and fails at run time with an empty log;
//   4. every `reads` path is decision-keyed and matches the entry point's own output schema — a caller that reads
//      `=result.<decision>` gets the wrapper object, and the SDK's check, compile and validate all pass.
// Each table row is checked too: its Project is one the bindings carry, and its Source resolves to a heading of
// this same document (business-rules-guide.md § 2d — Source never points out of the file).
// Exit 0 and "OK". Exit 1 with one FAIL line per defect. Exit 2 on a usage error.
// --write puts each binding's verdict in its `check` field.
import { existsSync, readFileSync, writeFileSync } from "node:fs";
import { dirname, join, resolve, basename } from "node:path";

const args = process.argv.slice(2);
const write = args.includes("--write");
const sdds = args.filter((a) => !a.startsWith("--"));
if (!sdds.length) {
  console.error("usage: node rule-binding-check.mjs <SDD.md> [<child-SDD.md> ...] [--write]");
  process.exit(2);
}

const BINDINGS = /<!--\s*rule-bindings:\s*([\s\S]*?)-->/;
// JSON for an HTML comment: `-->` in a value would end the comment early (rule-reuse-block.mjs writes
// it the same way). A string replacement would expand `$&` out of the values, so both replaces below
// take a function.
const comment = (value) => JSON.stringify(value).replace(/</g, "\\u003c").replace(/>/g, "\\u003e");
// a heading's anchor, as GitHub and pandoc slugify it
const slug = (s) => s.toLowerCase().replace(/[^a-z0-9\s-]/g, "").trim().replace(/\s+/g, "-");

const fails = [];
let checked = 0;

for (const sddPath of sdds) {
  if (!existsSync(sddPath)) { fails.push(`${sddPath}: no such file`); continue; }
  const sdd = readFileSync(sddPath, "utf8");
  const base = dirname(resolve(sddPath));
  const where0 = basename(sddPath);
  const block = sdd.match(/<!-- rule-reuse:start -->([\s\S]*?)<!-- rule-reuse:end -->/);
  // §4's rule projects, one `#### Rule: <name>` heading each. Each needs a row of the rules-project block:
  // without the row a build has the decisions and no step to call them from, so it packages the rule
  // projects and wires none.
  const ruleHeadings = [...sdd.matchAll(/^####\s+(Rule:\s+.+?)\s*$/gm)].map((m) => m[1]);
  if (!block) {
    if (ruleHeadings.length) {
      const shown = ruleHeadings.slice(0, 3).map((h) => `"${h}"`).join(", ");
      fails.push(`${where0}: §4 has ${ruleHeadings.length} rule project${ruleHeadings.length === 1 ? "" : "s"} (${shown}${ruleHeadings.length > 3 ? ", …" : ""}) and no Business Rules Projects block — generate it with rule-reuse-block.mjs, passing every rule project folder and one --called-from <project>=<step> each, so a build knows which step calls which rule`);
    }
    continue;
  }
  const linkedAnchors = new Set([...block[1].matchAll(/\]\(#([^)]+)\)/g)].map((m) => m[1]));
  for (const heading of ruleHeadings) {
    if (!linkedAnchors.has(slug(heading))) {
      fails.push(`${where0}: §4's "${heading}" has no row in the Business Rules Projects block — regenerate the block with rule-reuse-block.mjs, including that project and the step that calls it`);
    }
  }

  const found = block[1].match(BINDINGS);
  if (!found) { fails.push(`${where0}: the rule-reuse block has no <!-- rule-bindings: [...] --> comment — regenerate it with rule-reuse-block.mjs`); continue; }
  let bindings;
  try { bindings = JSON.parse(found[1].trim()); } catch (e) { fails.push(`${where0}: rule-bindings is not JSON — ${e.message}`); continue; }
  if (!Array.isArray(bindings)) { fails.push(`${where0}: rule-bindings is not a list`); continue; }

  // the rendered rows: Project must be one the bindings carry, Source must resolve inside this document
  const anchors = new Set([...sdd.matchAll(/^#{1,6}\s+(.+?)\s*$/gm)].map((m) => slug(m[1])));
  const named = new Set(bindings.map((b) => b.project));
  for (const line of block[1].split("\n")) {
    if (!/^\|/.test(line) || /^\|\s*-+/.test(line) || /\|\s*Project\s*\|/.test(line)) continue;
    const cells = line.split("|").slice(1, -1).map((c) => c.trim());
    const project = (cells[0] ?? "").replace(/`/g, "");
    if (!project || project.startsWith("<")) continue;     // an unfilled template row
    if (bindings.length && !named.has(project)) {
      fails.push(`${where0} row "${project}": no rule-bindings entry — regenerate the block with rule-reuse-block.mjs`);
    }
    const calledFrom = (cells[2] ?? "").replace(/`/g, "");
    if (!calledFrom || calledFrom.startsWith("<")) {
      fails.push(`${where0} row "${project}": Called from names no step — regenerate the block with --called-from ${project}=<the step that evaluates it>, or ${project}=— when no step of this design evaluates it`);
    }
    const link = (cells[3] ?? "").match(/\]\(([^)]+)\)/);
    if (!link) { fails.push(`${where0} row "${project}": Source is not a link into this document`); continue; }
    if (!link[1].startsWith("#")) {
      fails.push(`${where0} row "${project}": Source points out of the document — "${link[1]}"; it links to §4's "#### Rule: ${project}" heading`);
    } else if (!anchors.has(link[1].slice(1))) {
      fails.push(`${where0} row "${project}": Source "${link[1]}" matches no heading — §4 has no "#### Rule: …" heading with that anchor`);
    }
  }

  let patched = false;
  for (const b of bindings) {
    const project = b.project ?? "";
    if (!b.dmn) continue;                     // no project on disk: the build creates it, nothing to bind against
    checked++;
    const where = `${where0} binding "${project}"`;
    const verdict = (v) => { if (b.check !== v) { b.check = v; patched = true; } };

    // 1. the .dmn resolves
    const dmnPath = resolve(base, decodeURIComponent(b.dmn));
    if (!existsSync(dmnPath)) { fails.push(`${where}: dmn does not resolve — ${dmnPath}`); verdict("missing file"); continue; }
    const dmn = readFileSync(dmnPath, "utf8");
    const ids = [...dmn.matchAll(/<(?:\w+:)?decision\b[^>]*\bid="([^"]+)"/g)].map((m) => m[1]);

    // 3. the name is the project's own, character for character
    const root = dirname(dmnPath);
    const projFile = join(root, "project.uiproj");
    if (!existsSync(projFile)) { fails.push(`${where}: no project.uiproj beside the .dmn`); verdict("no project file"); continue; }
    const real = JSON.parse(readFileSync(projFile, "utf8")).name ?? basename(root);
    if (real !== project) {
      fails.push(`${where}: the project is named "${real}" — a caller binds by that exact string, and "${project}" resolves to no resource`);
      verdict("name mismatch"); continue;
    }

    // 2. every decision id cited is declared
    const entry = b.entry ?? "";
    const frag = entry.includes("#") ? entry.split("#")[1] : null;
    if (frag && !ids.includes(frag)) {
      fails.push(`${where}: decision "${frag}" is not in ${basename(dmnPath)} — declared: ${ids.join(", ") || "none"}`);
      verdict("id missing"); continue;
    }
    if (!frag && !ids.length) { fails.push(`${where}: ${basename(dmnPath)} declares no decision`); verdict("no decisions"); continue; }

    // 4. every reads path matches the entry point's output schema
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
      for (const expr of (b.reads ?? [])) {
        if (legal.size && !legal.has(expr)) {
          const wrapper = [...legal].some((l) => l.startsWith(`${expr}.`));
          fails.push(wrapper
            ? `${where}: "${expr}" reads the decision's wrapper object — the value is ${[...legal].filter((l) => l.startsWith(`${expr}.`)).join(" or ")}`
            : `${where}: "${expr}" is not in the entry point's output schema — it answers ${[...legal].join(", ")}`);
          pathFails++;
        }
      }
    }
    if (pathFails) { verdict("read path"); continue; }
    verdict(`OK · ${ids.length} decision${ids.length === 1 ? "" : "s"}`);
  }

  if (write && patched) {
    writeFileSync(sddPath, sdd.replace(/<!-- rule-reuse:start -->([\s\S]*?)<!-- rule-reuse:end -->/, (_m, body) =>
      `<!-- rule-reuse:start -->${body.replace(BINDINGS, () => `<!-- rule-bindings: ${comment(bindings)} -->`)}<!-- rule-reuse:end -->`));
  }
}

if (fails.length) { for (const f of fails) console.log(`FAIL: ${f}`); process.exit(1); }
console.log(`OK: ${checked} rule binding${checked === 1 ? "" : "s"} resolve`);
