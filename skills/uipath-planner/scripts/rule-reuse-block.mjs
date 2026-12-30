#!/usr/bin/env node
// Generate an SDD's rules-project rows from the rule projects themselves
// (assets/templates/*-sdd-template.md, the rule-reuse block; references/design/business-rules-guide.md § 2c).
//
// Usage: node rule-reuse-block.mjs --sdd <SDD.md> --called-from <project>=<node> [...] <project-dir> [<project-dir> ...]
// Every cell comes from the project: its name from project.uiproj, its entry points and decision ids and the
// decision-keyed reader path from entry-points.json. Nothing here is inferred from a name. The table carries the
// four columns a reader needs — Project, Decisions, Called from, Source, where Source links to §4's
// `#### Rule: <name>` heading in the same document — and the binding facts a caller needs go in the
// <!-- rule-bindings: [...] --> JSON comment beside it, which rule-binding-check.mjs reads and fills.
// Prints the block; --write replaces everything between <!-- rule-reuse:start --> and <!-- rule-reuse:end -->.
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

  rows.push({
    name,
    decisions: decisions.length ? decisions.map((d) => d.displayName).join(", ") : bind.displayName,
    node: calledFrom[name] ? `\`${calledFrom[name]}\`` : "<CALLED_FROM>",
    binding: {
      project: name,
      dmn: relative(base, join(root, dmn)),
      entry: bind.filePath,
      reads: reads.map((r) => r.replace(/`/g, "")),
      check: "",
    },
  });
}

// the anchor of §4's `#### Rule: <name>` heading, as GitHub and pandoc slugify it
const anchor = (name) => `rule-${name.toLowerCase().replace(/[^a-z0-9\s-]/g, "").trim().replace(/\s+/g, "-")}`;

// §4's own heading for a project, when the SDD has one. A host that compiles §4 (Cartographer) titles a rule by
// its display name ("Rule: Authorization requirement") while the project is `authorizationRequirement`, so the
// link goes to the heading that differs from the project name only in case, spaces and punctuation.
const lettersOnly = (text) => text.toLowerCase().replace(/[^a-z0-9]/g, "");
const sddText = existsSync(sddPath) ? readFileSync(sddPath, "utf8") : "";
const ruleHeadings = [...sddText.matchAll(/^####\s+Rule:\s+(.+?)\s*$/gm)].map((m) => m[1]);
const sourceLink = (projectName) => {
  const headingName = ruleHeadings.find((name) => lettersOnly(name) === lettersOnly(projectName)) ?? projectName;
  return `[Rule: ${headingName}](#${anchor(headingName)})`;
};

// JSON for an HTML comment: a project name or path holding `-->` would end the comment and spill the
// rest into the rendered document. \uXXXX escapes are plain JSON, so JSON.parse gives the value back.
const comment = (value) => JSON.stringify(value).replace(/</g, "\\u003c").replace(/>/g, "\\u003e");

if (fails.length) { for (const f of fails) console.log(`FAIL: ${f}`); process.exit(1); }

const block = [
  "| Project | Decisions | Called from | Source |",
  "|---|---|---|---|",
  ...rows.map((r) => `| \`${r.name}\` | ${r.decisions} | ${r.node} | ${sourceLink(r.name)} |`),
  `<!-- rule-bindings: ${comment(rows.map((r) => r.binding))} -->`,
].join("\n");

if (write) {
  const sdd = readFileSync(sddPath, "utf8");
  if (!/<!-- rule-reuse:start -->[\s\S]*?<!-- rule-reuse:end -->/.test(sdd)) {
    console.log("FAIL: the SDD has no rule-reuse block to replace");
    process.exit(1);
  }
  writeFileSync(sddPath, sdd.replace(/<!-- rule-reuse:start -->[\s\S]*?<!-- rule-reuse:end -->/,
    () => `<!-- rule-reuse:start -->\n${block}\n<!-- rule-reuse:end -->`));
  console.log(`OK: ${rows.length} rule project(s) written into ${sddPath}`);
} else {
  console.log(block);
}
