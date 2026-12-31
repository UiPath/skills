#!/usr/bin/env node
// Business-rule coverage of an SDD against its source (references/design/business-rules-guide.md § 4), run before
// the ready flip (references/design/sdd-writing-guide.md Step 4 item 8).
//
// Usage: node br-coverage.mjs --source <PDD.md> [--source <more.md>] <SDD.md> [<child-SDD.md> ...]
// A solution passes its root SDD and every child SDD: a rule may live in any of them.
// Exit 0 and "OK" when: some SDD has a Business Rules section; every rule ID the source defines (BR-001, BR-F01,
// FBR-001, BR-12) is in an SDD line that carries the rule beside its ID, outside Action Required; and every rule ID
// only the SDD has is marked [DEFAULT] or [SME REVIEW] on its line; and every time limit a source rule's line states
// ("72 hours", "7 calendar days", "three business days") is on some SDD line outside Action Required, by its number and
// unit (sdd-writing-guide.md Writing Rules rule 12); and every interface standard the source names (X12 278, HL7 FHIR,
// SFTP) is on some SDD line outside Action Required (rule 13). A source with no rule IDs checks the section and the
// standards only. Every .dmn project the source's Decision Models section links (resolved from the source's folder) is a
// Business Rules Projects row, or named elsewhere with the reason it is out of scope; for a row's uipath:fromDocument
// inputs, each uipath:fromDocument source is on a Rule Document Inputs row of a BPMN Maestro Flows Invoked or Case
// flow-process table, one Flow per source in each SDD (an RPA SDD's rule needs some BPMN or Case SDD), no IXP / Document
// Understanding model or agent is called from that row's node, and every .dmn path the SDD writes is a file from its
// folder. A link that reads no .dmn, or a .dmn the section names without a link, is a WARN line. Exit 1 with one FAIL
// line per defect.
import { existsSync, readFileSync } from "node:fs";
import { basename, dirname, isAbsolute, relative, resolve, win32 } from "node:path";
import { RULE_ID_SHAPE } from "./rule-id.mjs";

const RULE_ID = new RegExp(String.raw`\b${RULE_ID_SHAPE.source}\b`, "g");
const RULES_HEADING = /^#{2,4}\s+(?:\d+\.\s+)?(?:[\w ,]+,\s*)?(?:Steps and )?Business Rules(?: and Decisions)?\s*$/m;
// words beside the IDs: a rule written as its ID alone ("BR-04") or a bare list of IDs carries no rule
const MIN_WORDS = 4;
// a time limit: a number (or a number word) and a unit, "business"/"calendar" allowed between them
const NUMBER_WORDS = { one: 1, two: 2, three: 3, four: 4, five: 5, six: 6, seven: 7, eight: 8, nine: 9, ten: 10, eleven: 11, twelve: 12, fourteen: 14, fifteen: 15, twenty: 20, thirty: 30, sixty: 60, ninety: 90 };
const NUMBER = String.raw`(\d+(?:\.\d+)?|${Object.keys(NUMBER_WORDS).join("|")})`;
const QUALIFIER = String.raw`(?:(?:business|calendar|working)[\s-]+)?`;
const STATED = new RegExp(String.raw`\b${NUMBER}[\s-]+${QUALIFIER}(minutes?|hours?|days?|weeks?|months?|years?)\b`, "gi");
// the SDD may also write a limit as the templates do: "72 h", "72h", a "| 72 | h |" SLA row, or ISO 8601 "PT72H"
const WRITTEN = new RegExp(String.raw`\b${NUMBER}(?:[\s-]+${QUALIFIER}|\s*\|\s*)(minutes?|mins?|min|hours?|hrs?|h|days?|d|weeks?|w|months?|years?)\b`, "gi");
const ISO = /\bP(?:(\d+)([DWMY])|T(\d+)([HM]))\b/g;
// one key per amount of time: minutes and hours are one scale, days and weeks another; hours never equal days (a
// business day is no 24 hours)
const UNIT_KEYS = { mi: ["min", 1], h: ["min", 60], d: ["d", 1], w: ["d", 7], mo: ["mo", 1], y: ["mo", 12] };
function limitKey(number, unit) {
  const value = NUMBER_WORDS[number.toLowerCase()] ?? Number(number);
  const u = unit.toLowerCase();
  const [scale, factor] = UNIT_KEYS[u.startsWith("mi") ? "mi" : u.startsWith("mo") ? "mo" : u === "m" ? "mi" : u[0]];
  return `${value * factor}${scale}`;
}
// a rule ID's digits are no number: "BR-016 day" states no limit
// interface standards a source names for how a system exchanges data; an X12 or EDI transaction is one by its number
const STANDARDS = [
  [/\b(?:ANSI[ -]?)?(?:X12|EDI)[ -]?(\d{3})\b/gi, (m) => `X12 ${m[1]}`],
  ...["FHIR", "HL7", "NCPDP", "DICOM", "EDIFACT", "cXML", "IDoc", "UBL", "Peppol", "ISO 20022", "BAI2", "AS2", "SFTP", "OData", "GraphQL", "CDS Hooks"]
    .map((name) => [new RegExp(`\\b${name.replace(" ", "[ -]?")}\\b`, "gi"), () => name]),
  [/\bSOAP\b(?![ -]?notes?\b)/gi, () => "SOAP"],
  [/\bSWIFT(?:[ -]?MT[ -]?(\d{3}))?\b/g, (m) => (m[1] ? `SWIFT MT${m[1]}` : "SWIFT")],
  [/\bDa Vinci[ -](CRD|DTR|PAS)\b/gi, (m) => `Da Vinci ${m[1].toUpperCase()}`],
];
const standardsOf = (text) => new Set(STANDARDS.flatMap(([pattern, name]) => [...text.matchAll(pattern)].map(name)));

const statedLimits = (line) => [...line.replace(RULE_ID, " ").matchAll(STATED)].map((m) => ({ key: limitKey(m[1], m[2]), text: m[0] }));
function writtenLimits(text) {
  const line = text.replace(RULE_ID, " ");
  const keys = [...line.matchAll(WRITTEN)].map((m) => limitKey(m[1], m[2]));
  for (const m of line.matchAll(ISO)) keys.push(m[1] ? limitKey(m[1], m[2] === "M" ? "mo" : m[2]) : limitKey(m[3], m[4] === "M" ? "min" : "h"));
  return keys;
}

const sources = [];
const sdds = [];
const args = process.argv.slice(2);
for (let i = 0; i < args.length; i++) {
  if (args[i] === "--source") sources.push(args[++i]);
  else sdds.push(args[i]);
}
if (!sources.length || sources.includes(undefined) || !sdds.length) {
  console.error("usage: node br-coverage.mjs --source <PDD.md> [--source <more.md>] <SDD.md> [<child-SDD.md> ...]");
  process.exit(2);
}
const fails = [];
const CONTROL = /[\u0000-\u001f\u007f-\u009f\u2028\u2029]+/g;
const shown = (value) => JSON.stringify(value.replace(CONTROL, " "));
const read = (path) => {
  if (!existsSync(path)) { fails.push(`${shown(path)} not found`); return ""; }
  return readFileSync(path, "utf8").replace(/\r/g, "");
};

// the lines of an SDD that can carry a rule: Action Required asks about rules, it never carries one
function ruleLines(text) {
  const lines = [];
  let skipping = false;
  for (const [index, line] of text.split("\n").entries()) {
    if (/^##\s/.test(line)) skipping = /^##\s+Action Required/.test(line);
    if (!skipping) lines.push({ number: index + 1, text: line });
  }
  return lines;
}
const wordsBesideIds = (line) =>
  line.replace(RULE_ID, " ").replace(/\[[^\]]*\]\([^)]*\)/g, (link) => link.replace(/\]\(.*$/, "")).match(/\p{L}{2,}/gu)?.length ?? 0;

const sourceStandards = new Set();
const sourceIds = new Map();
const sourceLimits = new Map(); // "<id> <key>" -> { id, text }: a limit belongs to the rule its line defines, its first ID
const sourceTexts = sources.map(read);
for (const text of sourceTexts) {
  for (const line of text.split("\n")) {
    for (const standard of standardsOf(line)) sourceStandards.add(standard);
    const ids = [...line.matchAll(RULE_ID)].map(([id]) => id);
    for (const id of ids) if (!sourceIds.has(id)) sourceIds.set(id, line.trim());
    if (ids.length) for (const { key, text } of statedLimits(line)) sourceLimits.set(`${ids[0]} ${key}`, { id: ids[0], key, text });
  }
}

const DMN_EXTENSIONS = "https://uipath.com/schema/1.0/dmn/extensions";
const MODELS_HEADING = /^#{1,4}\s+(?:[\d.]+\s+)?Decision Models\b/i;
const DMN_LINK = /\]\(\s*(?:<([^>]*?\.dmn)(?:#[^>]*)?>|([^)#]*?\.dmn)(?:#[^)\s]*)?)|^\s*\[[^\]]+\]:\s*(?:<([^>]*?\.dmn)(?:#[^>]*)?>|(\S*?\.dmn)(?:#\S*)?)/gm;
const SHELL_UNSAFE = /[$`"\u0000-\u001f\u007f-\u009f\u2028\u2029]/;
const label = (source) => source.replace(CONTROL, " ").trim();
const warns = [];
const decoded = (text) => {
  try { return decodeURIComponent(text); } catch { return undefined; }
};
const notRelative = (link) => isAbsolute(link) || win32.isAbsolute(link) || /^(?:[\\/]{2}|[a-z][a-z0-9+.-]*:)/i.test(link);
function linkedModels(path, text) {
  const lines = text.split("\n");
  const start = lines.findIndex((line) => MODELS_HEADING.test(line));
  if (start < 0) return [];
  const level = lines[start].search(/[^#]/);
  const rest = lines.slice(start + 1);
  const end = rest.findIndex((line) => new RegExp(`^#{1,${level}}\\s`).test(line));
  const own = end < 0 ? rest : rest.slice(0, end);
  const used = new Set([...own.join("\n").matchAll(/\[([^\]]+)\]\[([^\]]*)\]/g)].map(([, text, reference]) => (reference || text).toLowerCase()));
  const definitions = lines.filter((line, index) => (index <= start || index > start + own.length) && used.has(line.match(/^\s*\[([^\]]+)\]:/)?.[1].toLowerCase() ?? ""));
  const section = [...own, ...definitions].join("\n");
  if (/\.dmn\b/i.test(section.replace(DMN_LINK, ""))) warns.push("the source's Decision Models section names a .dmn no link reads; write it as a link to check its decision model");
  return [...section.matchAll(DMN_LINK)].flatMap(([, angled, inline, angledReference, reference]) => {
    const bare = inline ?? reference;
    const link = angled ?? angledReference ?? decoded(bare);
    if (link !== undefined && !notRelative(link)) return [resolve(dirname(path), link)];
    warns.push(`the source's Decision Models link ${shown(link ?? bare)} is no ${link === undefined ? "readable" : "relative"} path; its decision model is not checked`);
    return [];
  });
}
const nameKey = (name) => name.toLowerCase().replace(/[\s_-]/g, "");
function decisionModel(path) {
  const xml = read(path);
  const prefixes = [...xml.matchAll(/\bxmlns:([\w.-]+)\s*=\s*(["'])(.*?)\2/g)].filter(([, , , uri]) => uri === DMN_EXTENSIONS).map(([, prefix]) => prefix);
  const documents = new Map();
  for (const prefix of prefixes) {
    for (const [element] of xml.matchAll(new RegExp(`<${prefix.replace(/\./g, "\\.")}:fromDocument\\b(?:[^>"']|"[^"]*"|'[^']*')*>`, "g"))) {
      const raw = (element.match(/\bsource\s*=\s*(["'])([\s\S]*?)\1/)?.[2] ?? "").replace(/[\t\n\r]/g, " ").replace(/&(?:(lt|gt|quot|apos|amp)|#(\d+)|#x([\da-f]+));/gi, (reference, name, decimal, hex) => {
        const point = decimal ? Number(decimal) : parseInt(hex, 16);
        return name ? { lt: "<", gt: ">", quot: "\"", apos: "'", amp: "&" }[name] : point <= 0x10ffff ? String.fromCodePoint(point) : reference;
      });
      const source = raw.trim() ? raw : "";
      documents.set(source, (documents.get(source) ?? 0) + 1);
    }
  }
  const project = basename(dirname(path));
  const solution = basename(dirname(dirname(path)));
  const title = xml.match(/<(?:[\w.-]+:)?definitions\b[^>]*\bname\s*=\s*(["'])(.*?)\1/)?.[2];
  const keys = new Set([project, /Solution$/i.test(solution) ? solution : undefined].filter(Boolean).map(nameKey));
  return { path, project, keys, names: new Set([...keys, ...(title ? [nameKey(title)] : [])]), documents };
}
const models = [...new Set(sources.flatMap((path, index) => linkedModels(path, sourceTexts[index])))].filter((path) => {
  if (SHELL_UNSAFE.test(path)) {
    warns.push(`the source's Decision Models link ${shown(path)} holds shell metacharacters; its decision model is not checked`);
    return false;
  }
  if (existsSync(path)) return true;
  warns.push(`the source's Decision Models link ${shown(path)} and no .dmn is there; its decision model is not checked`);
  return false;
}).map(decisionModel);
if (!models.length && sourceTexts.some((text) => /\.dmn\b/i.test(text))) warns.push("the source mentions a .dmn and no Decision Models link was read; its decision models are not checked");

const sddTexts = sdds.map(read);
if (!sddTexts.some((text) => RULES_HEADING.test(text))) {
  fails.push("no SDD has a Business Rules section: write the template's Business Rules section (business-rules-guide.md § 1)");
}

const cited = new Map(); // id -> { carried: boolean, marked: boolean }
const sddLimits = new Set(), sddStandards = new Set();
for (const text of sddTexts) {
  for (const { text: line } of ruleLines(text)) {
    for (const key of writtenLimits(line)) sddLimits.add(key);
    for (const standard of standardsOf(line)) sddStandards.add(standard);
    for (const [id] of line.matchAll(RULE_ID)) {
      const entry = cited.get(id) ?? { carried: false, marked: false };
      entry.carried ||= wordsBesideIds(line) >= MIN_WORDS;
      entry.marked ||= /\[(?:DEFAULT|SME REVIEW)\b/.test(line);
      cited.set(id, entry);
    }
  }
}

const HEADING = /^(#{2,6})\s+(?:[\d.]+\s+)?(.*?)\s*$/;
const headingKey = (text) => text.replace(/\s*\([^)]*\)\s*$/, "").toLowerCase().replace(/-/g, " ").replace(/[^a-z&/ ]/g, "").replace(/\s+/g, " ").trim();
function sectionsOf(text) {
  let section = "";
  return text.split("\n").map((line) => {
    const heading = line.match(HEADING);
    if (heading) section = headingKey(heading[2]);
    return section;
  });
}
const sddSections = sddTexts.map(sectionsOf);
const sddLines = sdds.flatMap((path, index) => ruleLines(sddTexts[index]).map(({ number, text }) => ({ path, where: `${basename(path)}:${number}`, text, section: sddSections[index][number - 1] })));
const headed = (index, headings) => headings.some((heading) => sddSections[index].includes(headingKey(heading)));
const hosts = new Set(sdds.filter((_, index) => headed(index, ["Steps", "Processes & RPA"])));
const structured = new Set(sdds.filter((path, index) => hosts.has(path) || headed(index, ["Nodes Inventory"])));
function rowsUnder(heading) {
  const rows = [];
  sdds.forEach((path, index) => {
    const lines = sddTexts[index].split("\n");
    lines.forEach((line, start) => {
      const open = line.match(HEADING);
      if (!open || headingKey(open[2]) !== headingKey(heading)) return;
      let header;
      for (const [offset, row] of lines.slice(start + 1).entries()) {
        const next = row.match(HEADING);
        if (next && next[1].length <= open[1].length) break;
        if (!row.trim().startsWith("|")) { header = undefined; continue; }
        const cells = row.trim().replace(/^\||\|$/g, "").split(/(?<!\\)\|/).map((cell) => cell.trim());
        if (!header) { header = cells; continue; }
        if (cells.every((cell) => /^:?-+:?$/.test(cell))) continue;
        const names = header;
        rows.push({ path, where: `${basename(path)}:${start + offset + 2}`, cell: (name) => cells[names.findIndex((header) => header === name || header.startsWith(`${name} (`))] ?? "" });
      }
    });
  });
  return rows;
}
const clean = (cell) => cell.replace(/`/g, "").trim();
const listed = (cell, separator) => cell.split(separator).map(clean).filter((item) => item && !/^[—-]$/.test(item));
const keysOf = (text) => new Set((text.match(/[\p{L}\p{N}_-]+/gu) ?? []).map(nameKey));
const named = (model, text) => model.names.has(nameKey(clean(text))) || [...keysOf(text)].some((key) => model.keys.has(key));
const nodeKey = (item) => item.match(/`([^`]+)`/)?.[1].trim() ?? item.trim().split(/\s+/)[0];
const nodeKeys = (cell) => cell.split(/,|<br\s*\/?>/i).map(nodeKey).filter((key) => key && !/^[—-]$/.test(key));
const quoted = (path) => `'${path.replace(/'/g, "'\\''")}'`;
const projectRows = [...rowsUnder("Business Rules Projects").map((row) => ({ row, name: row.cell("Rules Project") })),
  ...rowsUnder("Business Rules").map((row) => ({ row, name: row.cell("Project") })),
  ...rowsUnder("Processes & RPA").filter((row) => clean(row.cell("Type")) === "business-rule").map((row) => ({ row, name: row.cell("Resource") })),
  ...["Solution / Project Breakdown", "Project Structure"].flatMap((heading) => rowsUnder(heading)).filter((row) => clean(row.cell("Product")) === "BusinessRules").map((row) => ({ row, name: row.cell("Project"), rpa: true }))].filter(({ name }) => name);
const RULINGS = [["out", "of", "scope"], ["out-of-scope"], ["not", "in", "scope"], ["ruled", "out"], ["must", "not", "invoke"]];
const FILLER = new Set(["and", "or", "both", "all", "also", "the", "build", "design", "is", "are", "was", "were", "be", "stays", "stay", "remains", "remain", "rule", "rules", "project", "projects", "decision", "decisions", "model", "models", ",", ";"]);
const SCOPE_SECTIONS = new Set(["out of scope", "rules not carried"]);
const isProject = (model, word) => model.keys.has(nameKey(word));
const runOf = (words, keep) => {
  const end = words.findIndex((word) => !keep(word));
  return end < 0 ? words : words.slice(0, end);
};
function rulesOut(model, text) {
  const words = text.toLowerCase().match(/[\p{L}\p{N}_-]+|[.,;:!?]/gu) ?? [];
  const isName = (word) => models.some((candidate) => isProject(candidate, word));
  return words.some((_, start) => RULINGS.some((ruling) => {
    if (ruling.some((word, offset) => words[start + offset] !== word)) return false;
    const before = words.slice(0, start).reverse();
    const subject = runOf(before, (word) => FILLER.has(word) || isName(word));
    const after = words.slice(start + ruling.length);
    const colon = after.findIndex((word) => word === ":" || word === ".");
    const listed = after[colon] === ":" ? after.slice(colon + 1) : [];
    const list = runOf(listed, (word) => word === "and" || word === "," || isName(word));
    const invoked = ruling[2] === "invoke" && (isProject(model, after[0] ?? "") || (["it", "them"].includes(after[0] ?? "") && before.some((word) => isProject(model, word))));
    return invoked || [...subject, ...list].some((word) => isProject(model, word));
  }));
}
const subjectOf = (text) => {
  const bullet = text.match(/^\s*(?:[-*+]|\d+\.)\s+(.*)$/)?.[1];
  return bullet === undefined ? text.trim().replace(/^\||\|$/g, "").split(/(?<!\\)\|/).map(clean).find((cell) => cell && !/^[—-]$/.test(cell)) ?? "" : bullet.split(/\s+[—–-]\s+|:|\(/)[0];
};
const ruledOut = (model) => sddLines.some(({ text, section }) => named(model, text) && (SCOPE_SECTIONS.has(section)
  ? model.names.has(nameKey(clean(subjectOf(text).replace(/\*/g, ""))))
  : (section === "decisions made" || !/^\s*(?:\||#)/.test(text)) && rulesOut(model, text)));
const placed = (model) => sddLines.find(({ path, text }) => structured.has(path) && named(model, text));
if (!projectRows.length && models.some((model) => placed(model) && !ruledOut(model))) {
  fails.push("the source links decision models and no SDD has a rules-projects table — add the template's '### Business Rules Projects' table (Case: '### Business Rules') to the BPMN or Case SDD that evaluates the rules, one row per rules project the design uses");
}
const nodeRows = [...rowsUnder("Maestro Flows Invoked"), ...rowsUnder("Processes & RPA")].flatMap((row) => {
  const inputs = row.cell("Rule Document Inputs").split(/<br\s*\/?>|\n/i).flatMap((line) => line.split(/(?<=[;,])/).reduce((entries, part) => {
    const colon = part.indexOf(":");
    if (entries.length && !(colon > 0 && models.some((model) => model.names.has(nameKey(clean(part.slice(0, colon))))))) entries.push(`${entries.pop()}${part}`);
    else entries.push(part);
    return entries;
  }, [])).flatMap((entry) => listed(entry.replace(/[;,]\s*$/, ""), "\n")).flatMap((entry) => {
    const colon = entry.indexOf(":");
    return colon > 0 ? [{ project: entry.slice(0, colon).trim(), source: entry.slice(colon + 1).trim() }] : [];
  });
  return inputs.length ? [{ layer: "host", path: row.path, flow: clean(row.cell("Flow Name") || row.cell("Resource")) || row.where, where: row.where, keys: nodeKeys(row.cell("Called From Node")).concat(listed(row.cell("Used By Tasks"), /,|<br\s*\/?>/i)), inputs }] : [];
});
for (const row of rowsUnder("Nodes Inventory")) {
  if (!/\bExtract document\b/i.test(`${row.cell("Step Kind")} ${row.cell("Description")}`)) continue;
  const notes = row.cell("Notes");
  const readers = models.filter((model) => named(model, notes));
  let rest = notes.replace(/[\p{L}\p{N}_-]+/gu, (word) => (readers.some((model) => model.keys.has(nameKey(word))) ? "\n" : word));
  const found = new Set();
  for (const source of [...new Set(readers.flatMap((model) => [...model.documents.keys()].map(label)))].filter(Boolean).sort((a, b) => b.length - a.length)) {
    const whole = new RegExp(`(?<![\\p{L}\\p{N}])${source.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}(?![\\p{L}\\p{N}])`, "gu");
    if (!whole.test(rest)) continue;
    found.add(source);
    rest = rest.replace(whole, "\n");
  }
  if (!found.size) found.add("");
  const inputs = readers.flatMap((model) => [...model.documents.keys()].map(label).filter((source) => found.has(source)).map((source) => ({ project: model.project, source })));
  nodeRows.push({ layer: "flow", path: row.path, flow: row.where, where: row.where, keys: nodeKeys(row.cell("Node Key")), inputs });
}
const reads = (input, model, source) => model.names.has(nameKey(input.project)) && input.source === label(source);
const readingKeys = new Set();
const readingKey = (path, key) => JSON.stringify([path, key]);
for (const model of models) {
  const namedRows = projectRows.filter(({ name }) => named(model, name));
  const projectRow = namedRows.find(({ row, rpa }) => rpa || hosts.has(row.path)) ?? namedRows[0];
  const mention = sddLines.find(({ text }) => named(model, text));
  if (!projectRow && !mention) {
    fails.push(`the PDD's decision model ${model.project} is in no SDD — give its rules project a row of the Business Rules Projects table, or name it with the reason it is out of scope (${model.path})`);
    continue;
  }
  const place = placed(model);
  if (!projectRow && place && !ruledOut(model)) {
    fails.push(`${place.where} names the PDD's decision model ${model.project}, and it has no Business Rules Projects row and no line rules it out of scope — call it from a Rule step and give its rules project a row; findings from check-dmn or \`uip rules validate\` are open questions on that row, and only the user's scope decision rules it out (business-rules-guide.md § 1)`);
    continue;
  }
  if (!projectRow || !(hosts.has(projectRow.row.path) || projectRow.rpa)) continue;
  for (const [source, count] of model.documents) {
    const document = source ? shown(source) : "the one document each request comes with";
    const nodes = nodeRows.filter(({ inputs }) => inputs.some((input) => reads(input, model, source)));
    nodes.forEach(({ path, keys }) => keys.forEach((key) => readingKeys.add(readingKey(path, key))));
    const command = `uip rules inputs list --dmn ${quoted(relative(dirname(projectRow.row.path), model.path))} --from document --format taxonomy`;
    if (projectRow.rpa && !hosts.size) {
      fails.push(`${model.project} reads its document inputs from ${document} and no SDD hosts it — a rule's document inputs need a BPMN or Case host that runs a Flow with Extract document nodes, configured from \`${command}\` (business-rules-guide.md § 1)`);
    } else if (!nodes.some(({ layer }) => layer === "host")) {
      fails.push(`${model.project} reads ${count} document input${count === 1 ? "" : "s"} from ${document} and no row names its Extract document node — add the line ${shown(`${model.project}: ${label(source)}`)} (lines joined by <br>) to the Rule Document Inputs cell of the Maestro Flows Invoked row (BPMN) or flow-process row (Case) whose Flow runs that node, configured from \`${command}\` (business-rules-guide.md § 1)`);
    }
  }
}
const bySource = new Map();
for (const { layer, path, flow, where, inputs } of nodeRows) {
  for (const source of new Set(inputs.map((input) => input.source))) {
    const key = JSON.stringify([layer, path, source]);
    const entry = bySource.get(key) ?? { source, nodes: new Map() };
    if (!entry.nodes.has(flow)) entry.nodes.set(flow, where);
    bySource.set(key, entry);
  }
}
for (const { source, nodes } of bySource.values()) {
  if (nodes.size > 1) fails.push(`${[...nodes.values()].join(", ")} each run an Extract document node for ${shown(source)} — one node per source: list every ${shown(`<project>: ${source}`)} line in the Rule Document Inputs cell of one row`);
}
const extractors = [...rowsUnder("IXP / Document Understanding Models").map((row) => ({ row, kind: "IXP / Document Understanding model", name: row.cell("Model / Project"), keys: row.cell("Called From Node") || row.cell("Called From Task") })),
  ...rowsUnder("Agents Invoked").map((row) => ({ row, kind: "agent", name: row.cell("Agent Name"), keys: row.cell("Called From Node") })),
  ...rowsUnder("Agents").map((row) => ({ row, kind: "agent", name: row.cell("Agent"), keys: row.cell("Used By Tasks") }))];
for (const { row, kind, name, keys } of extractors) {
  const shared = nodeKeys(keys).concat(listed(keys, /,|<br\s*\/?>/i)).filter((key, index, all) => readingKeys.has(readingKey(row.path, key)) && all.indexOf(key) === index);
  if (shared.length) fails.push(`${row.where} calls the ${kind} ${shown(clean(name))} from ${shared.map(shown).join(", ")}, the step that extracts a rule's document inputs — the Extract document node reads them; call the ${kind} from another step, for another document`);
}
for (const row of rowsUnder("Steps")) {
  const component = clean(row.cell("Integrated Component"));
  const node = nodeKey(row.cell("Node Key"));
  const ownFlow = nodeRows.some(({ path, flow, keys }) => path === row.path && flow === component && keys.includes(node));
  if (readingKeys.has(readingKey(row.path, node)) && !ownFlow && (/\bIXP\b|\bDocument Understanding\b|\bagents?\b/i.test(component) || extractors.some(({ name }) => clean(name) && clean(name) === component))) {
    fails.push(`${row.where} names ${shown(component)} as the component of ${shown(node)}, the step that extracts a rule's document inputs — name the Flow that runs the Extract document node`);
  }
}
const dmnPaths = [
  ...sddLines.flatMap(({ path, where, text }) => [...text.matchAll(/--dmn\s+(?:"([^"]+)"|'([^']+)'|([^\s`]+))/g)].map((m) => ({ path, where, link: m[1] ?? m[2] ?? m[3] }))),
  ...projectRows.flatMap(({ row }) => [...row.cell("Rules Project").matchAll(/(?:\]\(|`)([^)`]+\.dmn)/g), ...row.cell("Project").matchAll(/(?:\]\(|`)([^)`]+\.dmn)/g)].map((m) => ({ path: row.path, where: row.where, link: m[1] }))),
];
for (const { path, where, link } of dmnPaths) {
  const target = decoded(link) ?? link;
  if (link.startsWith("<")) continue;
  if (notRelative(target)) {
    fails.push(`${where}: the .dmn path ${shown(target)} is no relative path — write it from its file's folder`);
    continue;
  }
  if (existsSync(resolve(dirname(path), target))) continue;
  const model = models.find((candidate) => named(candidate, link.split("/").slice(-2, -1).join("")));
  fails.push(`${where} gives the .dmn path ${shown(link)}, which is no file from the SDD's folder${model ? ` — write --dmn ${quoted(relative(dirname(path), model.path))}` : " — quote the path and write it from the SDD's folder"}`);
}

const shorten = (line) => (line.length > 90 ? `${line.slice(0, 87)}...` : line);
for (const [id, line] of sourceIds) {
  const entry = cited.get(id);
  if (!entry) fails.push(`${id} is in the source and in no SDD — give it a row in its home, '${id}: <the rule>' (source: ${shown(shorten(line))})`);
  else if (!entry.carried) fails.push(`${id} is cited by its ID alone — the line that defines it carries the rule in the source's words`);
}
for (const { id, key, text } of sourceLimits.values()) {
  if (!sddLimits.has(key)) fails.push(`${id} states '${text}' and no SDD line carries it — design the limit with its value, the event it counts from and what enforces it (sdd-writing-guide.md Writing Rules rule 12); never defer it to configuration`);
}
for (const standard of sourceStandards) {
  if (!sddStandards.has(standard)) fails.push(`the source names the interface standard '${standard}' and no SDD line carries it — name it on the integration that carries it, with its direction, its messages and its error replies (sdd-writing-guide.md Writing Rules rule 13)`);
}
for (const [id, entry] of cited) {
  if (sourceIds.size && !sourceIds.has(id) && !entry.marked) {
    fails.push(`${id} is in the SDD and not in the source — keep the source's rule IDs; a rule the design adds is marked [DEFAULT] or [SME REVIEW]`);
  }
}

for (const warn of warns) console.log(`WARN: ${warn}`);
if (fails.length) {
  for (const fail of fails) console.log(`FAIL: ${fail}`);
  process.exit(1);
}
const summary = sourceIds.size
  ? `OK: ${sourceIds.size} of ${sourceIds.size} source rules carried, ${cited.size - sourceIds.size} added by the design, ${sourceLimits.size} stated time limits and ${sourceStandards.size} interface standards carried`
  : `OK: the source numbers no rules; the Business Rules section is present, ${sourceStandards.size} interface standards carried — walk business-rules-guide.md § 4 by hand`;
console.log(models.length ? `${summary}; ${models.length} decision models named` : summary);
