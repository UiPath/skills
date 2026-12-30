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
// unit, and no such line leaves a limit to configuration or policy instead of giving it (sdd-writing-guide.md Writing
// Rules rule 12); and every interface standard the source names (X12 278, HL7 FHIR,
// SFTP) is on some SDD line outside Action Required (rule 13). A source with no rule IDs checks the section and the
// standards only. Exit 1 with one FAIL line per defect.
import { existsSync, readFileSync } from "node:fs";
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
// a line that names a limit and says configuration or policy sets it; "Windows" is the operating system. A name in
// backticks right after the phrase ("per configuration `InfoWindowDays`") is the setting whose own line gives the value.
const LIMIT_NAME = /deadline|time[ -]?limit|timer|reminder|validity|\bSLA\b|due date|\bperiod\b/i;
const WINDOW = /[Ww]indow(?!s)|\bwindows\b/;
const DEFERRED = /(?:\b(?:per|by|from|to|(?:set|given) in)\s+(?:the\s+)?(?:[\w-]+\s+){0,2}configuration|\bconfigurable|\bto be (?:bound|configured)|\bper\s+(?:[\w-]+\s+)?polic(?:y|ies))\b(?![^|`]{0,20}`)/i;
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

// a rule ID's digits are no number: "BR-016 day" states no limit
const statedLimits = (line) => [...line.replace(RULE_ID, " ").matchAll(STATED)].map((m) => ({ key: limitKey(m[1], m[2]), text: m[0] }));
function writtenLimits(text) {
  const line = text.replace(RULE_ID, " ");
  const keys = [...line.matchAll(WRITTEN)].map((m) => limitKey(m[1], m[2]));
  for (const m of line.matchAll(ISO)) keys.push(m[1] ? limitKey(m[1], m[2] === "M" ? "mo" : m[2]) : limitKey(m[3], m[4] === "M" ? "min" : "h"));
  return keys;
}

// what a line puts in the place of a limit's value, or undefined
const limitLeftTo = (line) =>
  (LIMIT_NAME.test(line) || WINDOW.test(line)) && !writtenLimits(line).length && !/\[SME REVIEW\b/.test(line) ? line.match(DEFERRED)?.[0] : undefined;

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
const read = (path) => {
  if (!existsSync(path)) { fails.push(`${path} not found`); return ""; }
  return readFileSync(path, "utf8").replace(/\r/g, "");
};

// the lines of an SDD that can carry a rule: Action Required asks about rules, it never carries one
function ruleLines(text) {
  const lines = [];
  let skipping = false;
  for (const line of text.split("\n")) {
    if (/^##\s/.test(line)) skipping = /^##\s+Action Required/.test(line);
    if (!skipping) lines.push(line);
  }
  return lines;
}
const wordsBesideIds = (line) =>
  line.replace(RULE_ID, " ").replace(/\[[^\]]*\]\([^)]*\)/g, (link) => link.replace(/\]\(.*$/, "")).match(/\p{L}{2,}/gu)?.length ?? 0;

const sourceStandards = new Set();
const sourceIds = new Map();
const sourceLimits = new Map(); // "<id> <key>" -> { id, text }: a limit belongs to the rule its line defines, its first ID
for (const path of sources) {
  for (const line of read(path).split("\n")) {
    for (const standard of standardsOf(line)) sourceStandards.add(standard);
    const ids = [...line.matchAll(RULE_ID)].map(([id]) => id);
    for (const id of ids) if (!sourceIds.has(id)) sourceIds.set(id, line.trim());
    if (ids.length) for (const { key, text } of statedLimits(line)) sourceLimits.set(`${ids[0]} ${key}`, { id: ids[0], key, text });
  }
}

const sddTexts = sdds.map(read);
if (!sddTexts.some((text) => RULES_HEADING.test(text))) {
  fails.push("no SDD has a Business Rules section: write the template's Business Rules section (business-rules-guide.md § 1)");
}

const cited = new Map(); // id -> { carried: boolean, marked: boolean }
const sddLimits = new Set(), sddStandards = new Set(), openLimits = [];
for (const text of sddTexts) {
  for (const line of ruleLines(text)) {
    for (const key of writtenLimits(line)) sddLimits.add(key);
    const phrase = sourceLimits.size && limitLeftTo(line);
    if (phrase) openLimits.push({ phrase, line: line.trim() });
    for (const standard of standardsOf(line)) sddStandards.add(standard);
    for (const [id] of line.matchAll(RULE_ID)) {
      const entry = cited.get(id) ?? { carried: false, marked: false };
      entry.carried ||= wordsBesideIds(line) >= MIN_WORDS;
      entry.marked ||= /\[(?:DEFAULT|SME REVIEW)\b/.test(line);
      cited.set(id, entry);
    }
  }
}

const shorten = (line) => (line.length > 90 ? `${line.slice(0, 87)}...` : line);
for (const [id, line] of sourceIds) {
  const entry = cited.get(id);
  if (!entry) fails.push(`${id} is in the source and in no SDD — give it a row in its home, '${id}: <the rule>' (source: ${shorten(line)})`);
  else if (!entry.carried) fails.push(`${id} is cited by its ID alone — the line that defines it carries the rule in the source's words`);
}
for (const { id, key, text } of sourceLimits.values()) {
  if (!sddLimits.has(key)) fails.push(`${id} states '${text}' and no SDD line carries it — design the limit with its value, the event it counts from and what enforces it (sdd-writing-guide.md Writing Rules rule 12); never defer it to configuration`);
}
for (const { phrase, line } of openLimits) {
  fails.push(`an SDD line has '${phrase}' where a time limit's value belongs — write the source's value there, or mark the line [SME REVIEW] when the source names that limit without a value (sdd-writing-guide.md Writing Rules rule 12): ${shorten(line)}`);
}
for (const standard of sourceStandards) {
  if (!sddStandards.has(standard)) fails.push(`the source names the interface standard '${standard}' and no SDD line carries it — name it on the integration that carries it, with its direction, its messages and its error replies (sdd-writing-guide.md Writing Rules rule 13)`);
}
for (const [id, entry] of cited) {
  if (sourceIds.size && !sourceIds.has(id) && !entry.marked) {
    fails.push(`${id} is in the SDD and not in the source — keep the source's rule IDs; a rule the design adds is marked [DEFAULT] or [SME REVIEW]`);
  }
}

if (fails.length) {
  for (const fail of fails) console.log(`FAIL: ${fail}`);
  process.exit(1);
}
console.log(sourceIds.size
  ? `OK: ${sourceIds.size} of ${sourceIds.size} source rules carried, ${cited.size - sourceIds.size} added by the design, ${sourceLimits.size} stated time limits and ${sourceStandards.size} interface standards carried`
  : `OK: the source numbers no rules; the Business Rules section is present, ${sourceStandards.size} interface standards carried — walk business-rules-guide.md § 4 by hand`);
