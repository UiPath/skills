#!/usr/bin/env node
// Checks a genome, and its Source Map's step tables against the source export. Node >= 20, built-ins only.
//
// Usage:
//   check-genome.mjs component <genome.md> [--profile core|strict] [--expect TOKEN ...] [--source-map TOKEN ...]
//   check-genome.mjs process   <genome.md> [--profile core|strict] [--skills SKILL ...] [--expect TOKEN ...]
//   check-genome.mjs tokens    <pattern>   --expect TOKEN ... [--min FRACTION] [--files N]
//   check-genome.mjs skills                 JSON of the skill names a genome may cite: build and operate
//   check-genome.mjs -h | --help
//   component and process also take: [--shape transactional|stub [--flows N] [--unit TOKEN ...]]
//                                    [--shape-checks gate|advisory]  advisory: Transactional Shape findings
//                                    are graded by the strict profile only (a task that tests something else)
//                                    [--processes <inventory.json> --recordsets <recordsets.json>]
//                                    [--source-references]  the genome is still being written: its lines may
//                                    end with references to the source reading (`{@12-18}`), else a finding
//                                    [--part]  the genome is one part of an extraction: what only the reconciliation
//                                    of the parts settles (a rule without its ID, a `{{ref:…}}`) is a NOTE, never a FAIL
//
// uipath-planner runs it with --profile strict after `author`, `extract` and `edit`, and for `check`. An
// extraction through the framework migration pack adds the two files the pack's `data` command writes. The
// genome tasks grade with this file.
//
// Layouts: a genome has the sections of the genome template, or, when one of its headings is `## Build With`,
// `## Actors and Systems`, `## Complexity` or `## Error Handling and Recovery`, those of the earlier layout. A process
// genome of the template's layout holds every project's steps itself, or links a file of its own for each project in
// Components and has a Process Map in place of its Workflow. The skills table is Components, a component genome's in
// the earlier layout Build With.
//
// Profiles:
//   core    the genome contract a smoke test gates on: level and preamble, every section, valid skill names,
//           steps and criteria present (none in a component whose skills section is one `Withdrawn:` line, every
//           step and criterion of it withdrawn), no Workflow step number written twice (a withdrawn step keeps its number
//           and counts as no step), a Transactional Shape that is the stub or has flows that each name their
//           unit of work, Source Map tokens, expected facts; in an extracted genome (one with a Source Map), a
//           `### Steps` table with exactly one row per Workflow step, a change genome's new steps (the `new` of the
//           `Approved change` row of its Status table or its Source Map) without a row until they are built and the steps it
//           withdraws keeping theirs until then; every item that row names held by the
//           genome its group names (`component 2:`, by its number in Components; the genome carrying the row where the
//           component has no file of its own, and for the items of no group):
//           a changed or new step live in its Workflow, a withdrawn one withdrawn there, a rule defined in its
//           Business Rules (a rule's trailing `(BR-07)`, a decision-table row's `BR-21: …` cell or a formula's
//           `**Rule:** BR-22: …` line), a criterion live.
//   strict  core plus every mechanical rule of the genome format, the transactional shape and the extracted
//           genome's Source Map. Of the template's layout alone: its sections in its order and no other; the Status table
//           with its five rows (in no project's own file); the Workflow's `**Steps:**` line, `in full` or `the course
//           only; …`; Components rows that all link a file of their own or none; a flow's `Decided:` line (in a project's own file
//           `Decided: per the process genome, Flow N.`), or `Undecided (D<n>)`,
//           an open entry, with the Split options table, or the side outside the genome, and its consumer's `Step groups:` and
//           `Outcomes:` lines. Of the earlier layout alone: the As-is table, exactly the outcome rows the transactional shape
//           allows, the Split options table, a decided flow's too, and criteria by the stated complexity. Of both:
//           behavioural wording (no code-level tokens outside Status, Record of the Build and Source Map), configuration question kind
//           and default, bold step names, acceptance criteria numbered 1, 2, 3 … in order with no number twice (a
//           withdrawn one keeping its place), every business rule (`- …` or `* …`) ending with its ID (`(BR-07)`,
//           in the shape rule-id.mjs holds) and no ID defined twice, split options named by letter with only their Requires and Changes cells,
//           complete for every unit and alternative unit, a `Decided:` project chain on option B only and naming two
//           or more projects, retry and consecutive-failure stop; step table cells
//           holding references only, its columns those of the course (Step, Source objects, Notes) only where the Workflow holds the
//           course only; a change genome's `Approved change` row in its form (`CR-3 (<design>): changed
//           4; new 14; withdrawn 9; rules BR-03; criteria 5`, a process genome's items in one `component 2: ….` group
//           per component, each ending with a period) and on no component genome of a process;
//           Open Decisions entries open, decided (`(decided 2026-12-22: …)`, or with who answered, `(decided 2026-12-22
//           by the process owner: …)`) or withdrawn, each leading with its own
//           question; the Decided table's columns and in each row its number (`D3`), date, decision (`Withdrawn: …` for an entry
//           withdrawn) and who took it; every number once over the two and without a gap, each open entry named where the genome states its point,
//           every `*[Inferred]*` mark naming an open entry or a Configuration Question that exists (`*[Inferred: D3]*`,
//           `process D3`, `CQ2`) and every `(ruling open: CQ<n>)` of a component genome naming a Configuration Question that exists,
//           a withdrawn configuration question kept in place, an entry withdrawn as Configuration Question <n> with a line marked
//           `*[Inferred: CQ<n>]*`; Platform Dependencies' tables
//           in the kinds' order, the Data model objects table with its columns (the seven, the five of a table with an `Ontology:` line, or the earlier four) and
//           its `Ontology:` line when present (a `.ofn` schema, optionally a `.ttl` constraints file, each existing
//           relative to the genome, the table's rows then the schema's classes and no other, a pending source of record
//           reading `pending` alone or with its `*[Inferred: Dn]*` mark, a native one `UiPath`), the Data model use table after it (only under an `Ontology:` line and never in a component genome of a process: its four columns,
//           one row or more of four cells, each Object and each object of With a row of the table above, an access of its lowercase
//           vocabulary, an `*[Inferred: D<n>]*` mark on the With cell only, no two rows of a component with the same Object and set of
//           With objects, a component genome's rows naming its own component, a process genome's component named in the Object's Read by
//           to read and Written by to write and in the Read by of each object of With, each component a Written by names having a
//           writing row starting at that object, and each a Read by names having a reading row starting at it or naming it in a With;
//           no With naming its row's own Object, and a 'write' or 'read-write' row's With '—'), and Deployment with its four bullets (in the earlier layout a process genome's); a process genome beside
//           its `<slug>-genome/` component folder, never inside it; a case component (`uipath-maestro-case` in the skills table) beside a Case
//           Management SDD naming that SDD in its Interface or its `Designed in:` line; no H2 heading twice; no
//           component genome linked twice; a withdrawn Components row (ending `Withdrawn: …`) naming no skill, its genome
//           withdrawn too, and a withdrawn genome's row withdrawn; no cross-part reference left unfilled (`{{ref:…}}`), no stub in the template's `*Stub: "…"*` form; the `Source framework`
//           row in the Source Map of a process or standalone component genome; a `Designed in:` line carrying its
//           `sdd-sha256` fingerprint, linking an SDD that can be read (a solution root with every child SDD it
//           lists), still has that fingerprint and, unless the genome is `Part of:` a process, records it in a `Genome`
//           handoff row, and a component genome carrying its SDD's Action Required items; an SDD written from the genome (`<slug>-sdd.md`, a process
//           genome's `<slug>-solution-sdd.md`) whose `Genome` row carries the genome's current genome-sha256; a component
//           genome's SDD, designed or written from it, whose Action Required asks each open entry (a reading may be
//           left out) and each Configuration Question under the genome's id.
//
// Export check (--processes and --recordsets, both required together):
//   --processes   a list of {"id", "name", "recordset" (name or null), "calls": [{"calleeId", "recordset"}]}
//   --recordsets  a list of {"id", "name"}; an entry with "drives": false is provenance, never a data set
//   In every step table: each source object is `Name` (id) with the id a process of that name, each data set
//   `Name` (id) with the id a data set of that name, and every row names at least one source object. A library
//   step's process that no built root reaches while a same-named copy is reachable is the wrong copy; a library
//   workflow nothing in the genome calls is a NOTE. The check reads no prose and derives nothing.
//
// <genome.md> and <pattern> may be a quoted glob ("*-genome.md"): the file name is the agent's choice, only the
// -genome.md suffix is a contract. component and process need exactly one match; tokens searches every match,
// case-sensitively, like a file_contains criterion.
//
// Options take `--flag value` or `--flag=value`. Input files are read as strict UTF-8; a missing, unreadable or
// invalid input file is a FAIL line.
//
// A strict pass of a genome ends with whether it can be built: `Ready to build`, that only the user's approval is still to
// come (nothing is open and Status says `not yet`), or per genome the questions that hold
// the build: each open entry (`D3`) and each constant without a value (`CQ4`: its default begins with `none`, or says `not in
// the export`). An SDD Build Assumption holds none, its build skill confirms it; nor does a reading ending `; checked against
// the application)`, which the message counts. On an entry of another tier that ending is a finding. A component of a process
// says that its process genome decides.
//
// Exit 0 when every check passes; exit 1 with one line per failure; exit 2 on a usage error.

import { existsSync, readdirSync, readFileSync, realpathSync, statSync } from "node:fs";
import { dirname, join, resolve as resolvePath } from "node:path";
import { pathToFileURL } from "node:url";
import { RULE_ID_SHAPE } from "./rule-id.mjs";
import { childSdds, genomeFingerprint, genomeRow, sddFingerprint } from "./sdd-fingerprint.mjs";

export const VALID_SKILLS = new Set([
  "uipath-rpa", "uipath-maestro-flow", "uipath-maestro-bpmn", "uipath-maestro-case",
  "uipath-agents", "uipath-functions", "uipath-api-workflow", "uipath-coded-apps",
  "uipath-connector-builder", "uipath-ixp", "uipath-process-mining", "uipath-mcp-servers", "uipath-a2a-agents",
  "uipath-solution", "uipath-human-in-the-loop", "uipath-rules",
  "uipath-ontology",
]);
export const OPERATE_SKILLS = new Set([ // allowed in Platform Dependencies / Deployment, never in a row of the skills table
  "uipath-platform", "uipath-tasks", "uipath-test", "uipath-admin", "uipath-insights",
  "uipath-troubleshoot", "uipath-governance", "uipath-review", "uipath-planner", "uipath-aops",
  "uipath-automationhub", "uipath-feedback", "uipath-documents", "uipath-mobile",
  "uipath-activity-migrator", "uipath-bundles", "uipath-extension", "uipath-vertical-solutions",
]);
// build skills that never own a row of the skills table (skill-mapping-guide.md § Build Skills)
const NOT_A_ROW_SKILL = {
  "uipath-human-in-the-loop": "the containing component's skill owns the checkpoint; name it in the {notes} column",
  "uipath-solution": "solution packaging is recorded under Deployment",
};
const RETIRED_SKILLS = ["uipath-rpa-workflows", "uipath-coded-workflows", "uipath-coded-agents"];
// the skill a genome's preamble routes its build to
export const BUILDER = "uipath-genome";
const routesToBuilder = (s) => /\buipath-genome(?![\w-])/.test(s);

// The sections of a genome in the template's order. A process genome whose projects have files of their own has a
// Process Map where the others have their Workflow.
export const GENOME_SECTIONS = [
  "Overview", "Workflow", "Business Rules", "Messages, Files and Reports", "Error Handling", "Acceptance Criteria",
  "Differences from the Source", "Open Decisions", "Decided", "Conditions of the Build", "Components", "Handoffs",
  "Target Applications", "Platform Dependencies", "Configuration Questions", "Transactional Shape", "Interface",
  "Deployment", "Record of the Build", "Source Map",
];
// written only where they apply
export const OPTIONAL_SECTIONS = ["Differences from the Source", "Decided", "Conditions of the Build", "Handoffs", "Interface", "Source Map"];
// the process genome's alone, for a project with a file of its own
const WHOLE_GENOME_SECTIONS = ["Deployment", "Record of the Build"];
// the Status table above the Overview; an `Approved change` row joins these while a change waits to be built
export const STATUS_ROWS = ["Written from", "Approved", "Built", "Deployed", "Lists"];

// The earlier layout, known by a heading the template does not have: a genome in it keeps its own sections and order.
const EARLIER_HEADING = /^## (?:Build With|Actors and Systems|Complexity|Error Handling and Recovery)\b/im;
const isEarlierLayout = (text) => EARLIER_HEADING.test(text);
export const EARLIER_COMPONENT_SECTIONS = [
  "Overview", "Target Applications", "Build With", "Platform Dependencies", "Interface",
  "Configuration Questions", "Open Decisions", "Workflow", "Business Rules", "Error Handling",
  "Transactional Shape", "Acceptance Criteria", "Complexity", "Tags",
];
export const EARLIER_PROCESS_SECTIONS = [
  "Overview", "Actors and Systems", "Components", "Process Map", "Handoffs",
  "Platform Dependencies", "Configuration Questions", "Open Decisions", "Business Rules",
  "Error Handling and Recovery", "Transactional Shape", "Acceptance Criteria", "Deployment",
  "Complexity", "Tags",
];
// Platform Dependencies: one `###` table per kind, in this order, then any other service's
export const DEPENDENCY_KINDS = ["Queues", "Assets", "Credentials", "Storage buckets", "Connections", "Data model objects", "Data model use", "Triggers"];
// a kind's earlier heading, still accepted in its place
const KIND_ALIASES = { "Data Fabric entities": "Data model objects" };
// the Data model objects table: one row per object of the model, never per entity; the earlier columns stay valid
export const DF_OBJECT_COLUMNS = [
  ["object", "source of record", "fields", "links", "written by", "read by", "existing"],
  ["object", "source of record", "written by", "read by", "existing"],
  ["entity", "fields", "written by", "read by"],
];
// the Data model use table: each component's access patterns, written only under an `Ontology:` line
export const DF_USE_COLUMNS = ["component", "object", "access", "with"];
const NO_DEPENDENCIES = "No Orchestrator or Integration Service resources required";
// Deployment: what holds wherever the automation is deployed; the environments themselves are not the genome's
export const DEPLOYMENT_LABELS = ["Packaging and route", "Entry points", "Runtime", "Kept out of the logs"];
// an Open Decisions entry is open (its tier and who answers it), decided or withdrawn; it is never removed
export const DECISION_TIERS = ["business outcome", "run behaviour", "reading", "material"];
const OPEN_ENTRY = new RegExp(`\\((?:${DECISION_TIERS.join("|")}); answered by: `);
const DECIDED_ENTRY = /\(decided \d{4}-\d{2}-\d{2}(?: by (?:[^:()\n]|\([^()\n]*\))+)?: /;
const WITHDRAWN_ENTRY = /\(withdrawn: /;
// what the build settles itself: an assumption its build skill confirms, a reading it checks by looking
const BUILD_ASSUMPTION = /— SDD Build Assumption A\d+/;
const CHECKED_AGAINST_APPLICATION = /; checked against the application\)\s*(?:[—–-]|$)/;
const NO_DEFAULT = /\(constant; default:\s*(?!(?:[^();]|\([^()]*\))*, given \d{4}-\d{2}-\d{2} by )(?:[`*"']*none\b|(?:[^();]|\([^()]*\))*(?:\bnot in the export\b|, *[`*"']*none[`*"']* +for\b))/i;
const ENTRY_STATE = new RegExp(`${OPEN_ENTRY.source}|${DECIDED_ENTRY.source}|${WITHDRAWN_ENTRY.source}`);
const NO_DECISIONS = "No open decisions";
// the decisions taken, a table of their own; an entry of it is withdrawn by its Decision cell
export const DECIDED_COLUMNS = ["#", "date", "decision", "by", "why"];
const WITHDRAWN_CELL = /^Withdrawn: \S/;
const ASKED_AS_QUESTION = /^Withdrawn: asked as Configuration Question (?:CQ)?(\d+)/;
// `*[Inferred]*`, `*[Inferred: D3]*`, `*[Inferred: process D3]*`, `*[Inferred: CQ2]*`
const INFERRED_MARK = /\*\[Inferred(?::\s*([^\]]*))?\]\*/g;
const MARK_TARGET = /^(process\s+)?(D|CQ)(\d+)\b/;
// Code-level tokens that must not appear in the genome body (Source Map excluded).
const BANNED_BODY_TOKENS = [
  "InvokeWorkflowFile", "RetryScope", "TryCatch", "ReadRange", "AppendRange", "WriteRange",
  "GetIMAPMailMessages", "SaveAttachments", "AddQueueItem", "ReadPDFText", "LogMessage",
  "AndAlso", "OrElse", "dt_", "in_", "out_", ".xaml", "core.action", "core.logic",
  "uipath.core.", "activityType", "JsInvoke",
];
// A text the source writes (a log line, a message) is quoted in the body as it is spelled, a source file's name in it included; a quotation that is or ends in a file name (`Process Invoice.xaml`) is no such text.
const QUOTED_TEXT = /`[^`\n]*`|(?<![^\s(])"[^"\n]*"/g;
const TEXT_TOKENS = new Set([".xaml"]);
// a number another agent of an extraction in parts fixes later, which reconciliation fills in
const UNFILLED_REFERENCE = /\{\{ref:[^}\n]*\}\}/g;
export const OUTCOME_ROWS = new Set(["Success", "Business exception", "System exception", "Postponed"]);
// the floor of Workflow steps and Acceptance Criteria every genome with a Workflow meets; core gates on it. How many a
// genome has beyond the floor its source decides; in the earlier layout strict asks for criteria by the stated complexity.
const CORE_FLOOR = 3;
const MIN_CRITERIA_BY_COMPLEXITY = { simple: 3, medium: 5, complex: 7 };
const UNRATED_MIN_CRITERIA = 5;
const SPLIT_OPTIONS = ["A", "B", "C"];
export const SPLIT_COLUMNS = ["unit of work", "option", "requires", "changes against as-is"];
export const STUB = "Not transactional";
// a flow with one side outside the genome names it instead of the table
const EXTERNAL_SIDE = /Split options:(?:\*\*)? none\s*[—–-]+\s*the (consumer|producer) is outside this genome/i;
// where the steps stand, the first line of a Workflow
const STEPS_LINE = /^\*\*Steps:\*\*[ \t]*(.*)$/m;
const STEPS_IN_FULL = /^in full\.?$/;
const COURSE_ONLY = /^the course only\b/;
// an extracted genome's Source Map step table, and the one a genome with the course only may have
export const STEPS_COLUMNS = ["step", "source objects", "data sets", "captures", "notes"];
export const COURSE_COLUMNS = ["step", "source objects", "notes"];
const REFERENCE = /^`([^`]+)`(?:\s*\(((?:[^()`]|`[^`]*`)*)\))?$/; // `Name`, `Name` (id), `Name` (id, locator)
// The `{…}` placeholders of the genome template's Transactional Shape and of the transactional shape guide's layout
// tables, a one-word one with the word before it or what it is attached to (`retried {n}`, `(D{n}`). A genome's own
// braces — a value built from parts, such as `{item}_{date}` or `INV-{n}` — are content, not a placeholder left
// unfilled. tests/tasks/uipath-planner/_shared/test_genome_contract.py keeps this list equal to the two files.
export const TEMPLATE_PLACEHOLDERS = [
  "transactional: {reason}",
  "{unit of work}",
  ": {producer}",
  "→ {consumer}",
  "one {item}",
  "{field(s) that stay the same when the item comes again}",
  "{volume and cadence}",
  "**Decided:** {option}",
  ", {unit}",
  "{who decided}",
  "(D{n}",
  "steps {n}",
  "{p–q}",
  "steps {r}",
  "{what is recorded}",
  "{the rules by ID}",
  ", {effect}",
  "retried {n}",
  "after {m}",
  "{steps that read the source and create the items; how often; one source or several; how a second population is prevented — lock, ledger, \"once per date\" — or not}",
  "{steps that work the items; one robot or several; how a robot picks its items — any, by parent, by kind — and in which order}",
  "{where items live today: framework work queue, Orchestrator queue, database table, in-memory list, folder}",
  "{which of: status text, tags, data fields, output}",
  "{what keeps runs and item levels from colliding — parent items, ledgers, locks, tag joins — and what each is for; \"none\" when absent}",
  "{one kind, or the kinds the consumer routes between and what differs per kind: payload, work, outcomes}",
  "| {unit}",
  "{what this flow needs to produce and work its items in one job — or \"excluded: <the fact that rules it out>\"}",
  "{what changes against as-is: projects and schedules, retry granularity, where per-item state is visible}",
  "{what this flow needs for a producer process and a consumer process with one queue between them — or \"excluded: <fact>\"}",
  "{what this flow needs for one process that fills and works its own queue, and the once-guard its population uses — or \"excluded: <fact>\"}",
];
// the same of the earlier layout
const EARLIER_PLACEHOLDERS = [
  "— {unit}",
  "{a–b}",
  "{c–d}",
  "{unit of work}",
  ": {producer}",
  "→ {consumer}",
  "{producer | consumer | producer and consumer | consumer of Flow {M}",
  "{one sentence}",
  "one {item}",
  "{identifying field(s)}",
  "{volume and cadence}",
  "because {reason}",
  "{other item}",
  "when {condition}",
  "{steps that read the source and create the items; how often; one source or several; how a second population is prevented — lock, ledger, \"once per date\" — or not}",
  "{steps that work the items; one robot or several; how a robot picks its items — any, by parent, by kind — and in which order}",
  "{where items live today: framework work queue, Orchestrator queue, database table, in-memory list, folder}",
  "{which of: status text, tags, data fields, output}",
  "{what keeps runs and item levels from colliding — parent items, ledgers, locks, tag joins — and what each is for; \"none\" when absent}",
  "{one kind, or the kinds the consumer routes between and what differs per kind: payload, work, outcomes}",
  "steps {n}",
  "{p–q}",
  "steps {r}",
  "with {result}",
  "rules: {names}",
  "{business effect}",
  "handlers: {names}",
  "retried {n}",
  "after {m}",
  "| {unit}",
  "{what this flow needs to produce and work its items in one job — or \"excluded: <the fact that rules it out>\"}",
  "{what changes against as-is: projects and schedules, retry granularity, where per-item state is visible}",
  "{what this flow needs for a producer process and a consumer process with one queue between them — or \"excluded: <fact>\"}",
  "{what this flow needs for one process that fills and works its own queue, and the once-guard its population uses — or \"excluded: <fact>\"}",
  "{alternative unit}",
  "{facts that bear on the split, never a verdict: robot count, schedules, sources, applications per item kind, whether items survive a run today}",
  "{option, unit — source}",
  "{a, b}",
  "{c, d}",
  "{what is recorded per item today and where — reference, outcome and reason; screenshot on system exception; run summary}",
  "transactional: {reason}",
  "component {p}",
  "component {c}",
  "row {n}",
  "component {d}",
  "row {m}",
  "{component and steps that read the source and create the items; how often; one source or several; how a second population is prevented — lock, ledger, \"once per date\" — or not}",
  "{component and steps that work the items; one robot or several; how a robot picks its items — any, by parent, by kind — and in which order}",
  "run: {steps}",
  "item: {steps}",
  "end: {steps}",
  "{component #}",
  "{same block}",
];

const DEFAULTS = {
  profile: "core", expect: [], sourceMap: [], skills: [], shape: null, shapeChecks: "gate", flows: null,
  unit: [], minCriteria: null, min: 1.0, files: null, processes: null, recordsets: null,
};

/** Collects findings; a strict finding is dropped under the core profile. */
class Report {
  constructor(profile, shapeGates = true, partNotes = null) {
    this.profile = profile;
    this.shapeGates = shapeGates; // --shape-checks advisory: Transactional Shape findings count as strict
    this.partNotes = partNotes; // --part: takes the findings reconciliation settles
    this.errors = [];
  }
  /** A finding that stands in every part of an extraction until its parts are reconciled. */
  reconciled(path, message) {
    if (!this.partNotes) this.strict(message);
    else if (this.profile === "strict") this.partNotes.push(`${baseName(path)}: ${message} (settled when the parts are reconciled)`);
  }
  shape(message) { (this.shapeGates ? this.core : this.strict).call(this, message); }
  core(message) { this.errors.push(message); }
  strict(message) { if (this.profile === "strict") this.errors.push(message); }
}

// --- markdown helpers --------------------------------------------------------------------------

const esc = (s) => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
const lines = (s) => s.split("\n");
const repr = (list) => `[${list.map((x) => `'${x}'`).join(", ")}]`; // a list as the findings have always printed it
/** A file the checker cannot read: missing, unreadable or not UTF-8. Printed as a FAIL line, never a stack trace. */
class InputError extends Error {}
const UTF8 = new TextDecoder("utf-8", { fatal: true });
/** [bytes, text] of a file, decoded as strict UTF-8. */
function decode(path) {
  let raw;
  try { raw = readFileSync(path); } catch (e) { throw new InputError(`${posix(String(path))}: cannot be read (${e.code ?? e.message})`); }
  try { return [raw, UTF8.decode(raw)]; } catch { throw new InputError(`${posix(String(path))}: not valid UTF-8`); }
}
const SOURCE_REFERENCE = /[ \t]*\{@\s*\d[\d\s,–-]*\}/g; // a line's reference to the numbered source reading, `{@12-18}`
const MISSPELT_REFERENCE = /\{@\s*(?:lines?\s*|L|#)?\d[^}\n]{0,60}\}?/i; // one that `source-reading.mjs close` does not take for a reference: `{@L12}`
const referring = new Set(); // the files read that still hold one
const read = (path) => decode(path)[1].replace(/\r\n?/g, "\n").replace(SOURCE_REFERENCE, () => { referring.add(posix(String(path))); return ""; });
/** A Markdown link's path as a file path: `<my design.pdf>` and `my%20design.pdf` name `my design.pdf`. */
function linkPath(link) {
  const bare = link.replace(/^<(.*)>$/, "$1");
  try { return decodeURIComponent(bare); } catch { return bare; }
}
const posix = (p) => p.replace(/\\/g, "/");

function h2Positions(text) {
  const pos = new Map();
  for (const m of text.matchAll(/^## (.+)$/gm)) pos.set(m[1].trim(), m.index);
  return pos;
}

/** Position of the first heading that starts with name, any case ('Error Handling and Recovery'
 * counts as 'Error Handling'). The exact heading is a format rule, graded by strict. */
function sectionPos(pos, name) {
  for (const [h, p] of pos) if (h.toLowerCase().startsWith(name.toLowerCase())) return p;
  return null;
}

export function sectionBody(text, heading) {
  const m = text.match(new RegExp(`^## ${esc(heading)}\\b[^\\n]*$([\\s\\S]*?)(?=^## |(?![\\s\\S]))`, "mi"));
  return m ? m[1] : "";
}

function complexityOf(text) {
  const m = sectionBody(text, "Complexity").match(/\b(simple|medium|complex)\b/i);
  return m ? m[1].toLowerCase() : null;
}

/** strict: a process or standalone component genome's Source Map (one holding a table) has a `Source framework`
 * row in any of its tables (`| Row |` in a component, `| Component |` in a process); a part inherits it. */
function checkSourceFramework(text, r) {
  const rows = lines(sectionBody(text, "Source Map")).filter((l) => l.trim().startsWith("|")).map(cells);
  const hasFrameworkRow = rows.some((c) => c.length > 1 && c[0].replace(/\*/g, "").trim().toLowerCase() === "source framework");
  if (rows.length && !hasFrameworkRow) r.strict("Source Map has no 'Source framework' row");
}

/** The text above a genome's first section, where its Status table stands. */
const opening = (text) => text.split(/^## /m)[0];

/** A genome's text without the three places that name files and projects on purpose: Status, Record of the Build and Source Map. */
function specification(text) {
  const body = text.split(/^## Source Map\s*$/m)[0], top = opening(body);
  return top.replace(/^\| Status \|.*\n(?:\|.*\n?)*/m, "") + body.slice(top.length).replace(/^## Record of the Build\b[\s\S]*?(?=^## |(?![\s\S]))/m, "");
}

const cells = (row) => row.trim().replace(/^\|+|\|+$/g, "").split("|").map((c) => c.trim());

/** Data rows of the first markdown table in block whose header row starts with headerStart. */
export function tableRows(block, headerStart) {
  const ls = lines(block);
  for (let i = 0; i < ls.length; i++) {
    if (!ls[i].trim().startsWith(headerStart)) continue;
    const rows = [];
    for (const row of ls.slice(i + 2)) {
      if (!row.trim().startsWith("|")) break;
      rows.push(cells(row));
    }
    return rows;
  }
  return [];
}

/** The rows of a genome's Status table, each value by its row's name in lower case; empty without the table. */
const statusRows = (text) => new Map(tableRows(opening(text), "| Status |").map((row) => [row[0].toLowerCase(), row[1] ?? ""]));

/** The header cells and the rows of the first table in block, whatever its columns. */
function firstTable(block) {
  const header = lines(block).find((l) => l.trim().startsWith("|"))?.trim();
  return header ? [cells(header), tableRows(block, header)] : [[], []];
}

/** The rows of a genome's Decided table: { number (null when the row has none), date, decision, by, text }. */
const decidedRows = (text) => firstTable(sectionBody(text, "Decided"))[1]
  .map((row) => ({ number: Number(row[0].match(/^D(\d+)$/)?.[1] ?? NaN) || null, date: row[1] ?? "", decision: row[2] ?? "", by: row[3] ?? "", text: row.join(" | ") }));

/** [name, body] per '### Flow N' block of the Transactional Shape. */
function flowBlocks(ts) {
  const parts = ts.split(/^(### Flow\b.*)$/m);
  const out = [];
  for (let i = 1; i < parts.length - 1; i += 2) out.push([parts[i].replace(/^[# ]+/, "").split(":")[0].trim(), parts[i + 1]]);
  return out;
}

/** The numbers of the Workflow's top-level steps, in order; a withdrawn step (`N. Withdrawn: …`) is none. */
export const workflowSteps = (text) => [...sectionBody(text, "Workflow").matchAll(/^(\d+)\.\s(?!Withdrawn:)/gm)].map((m) => m[1]);
/** The section of a component genome that holds its skills table. */
const skillsSection = (text) => (isEarlierLayout(text) ? "Build With" : "Components");
/** A component whose project is gone: its skills section is one `Withdrawn:` line naming where its work went. */
export const withdrawnComponent = (text) => /^Withdrawn: \S/.test(sectionBody(text, skillsSection(text)).trim());

/** The numbers written more than once in a numbered list, withdrawn entries included: a number is one entry's identity. */
const repeatedNumbers = (body) => repeated([...body.matchAll(/^(\d+)\.\s/gm)].map((m) => m[1]));

/** The values that occur more than once, in first-seen order. */
const repeated = (values) => [...new Set(values.filter((v, i) => values.indexOf(v) !== i))];

// a rule ends with its ID, `(BR-07)`; a decision table's row carries it at the start of its Rule cell, `BR-21: …`,
// and a formula decision at the start of its `**Rule:** BR-22: …` line
const RULE_ID = new RegExp(String.raw`\((${RULE_ID_SHAPE.source})\)\s*$`);
const RULE_CELL = new RegExp(String.raw`^(${RULE_ID_SHAPE.source}):\s`);
const RULE_LINE = new RegExp(String.raw`^\*\*Rule:\*\*\s+(${RULE_ID_SHAPE.source}):\s`);

/** [[line, its ID or null] per top-level rule (`- …` or `* …`), the IDs the decision tables' Rule cells and the
 * formula decisions' Rule lines define] of a genome's Business Rules section. */
function businessRules(text) {
  const body = lines(sectionBody(text, "Business Rules"));
  const rules = body.filter((l) => /^[-*] \S/.test(l)).map((l) => [l, l.match(RULE_ID)?.[1] ?? null]);
  const tabled = new Set([
    ...body.filter((l) => l.trim().startsWith("|")).flatMap((l) => cells(l).map((c) => c.match(RULE_CELL)?.[1]).filter(Boolean)),
    ...body.map((l) => l.match(RULE_LINE)?.[1]).filter(Boolean),
  ]);
  return [rules, tabled];
}

/** [rules without their ID, IDs defined twice]; a table's rule several rows share is defined once. */
function ruleIds(text) {
  const [rules, tabled] = businessRules(text);
  return [rules.filter(([, id]) => id === null).map(([l]) => l), repeated([...rules.map(([, id]) => id).filter(Boolean), ...tabled])];
}

/** The rule IDs a genome's Business Rules define, withdrawn ones included. */
function definedRules(text) {
  const [rules, tabled] = businessRules(text);
  return new Set([...rules.map(([, id]) => id).filter(Boolean), ...tabled]);
}

/** [live, withdrawn]: the numbers of a numbered section's entries, a withdrawn one written `N. Withdrawn: …`. */
function numberedEntries(body) {
  const live = new Set(), withdrawn = new Set();
  for (const [, n, rest] of body.matchAll(/^(\d+)\. (.*)$/gm)) (/^Withdrawn:/.test(rest) ? withdrawn : live).add(n);
  return [live, withdrawn];
}

/** [header cells, rows] of the Source Map's `### Steps` table; null when the Source Map has none. */
function stepsTable(text) {
  const m = sectionBody(text, "Source Map").match(/^### Steps\s*$([\s\S]*?)(?=^#{2,3} |(?![\s\S]))/m);
  if (!m) return null;
  const header = lines(m[1]).find((l) => l.trim().startsWith("|")) ?? "";
  return [cells(header).map((c) => c.toLowerCase()), header ? tableRows(m[1], header.trim()) : []];
}

/** The parts of a step table cell, split on '; ' outside backticks and parentheses. */
function splitReferences(cell) {
  const parts = [];
  let part = "", tick = false, depth = 0;
  for (const ch of cell) {
    if (ch === "`") tick = !tick;
    else if (!tick && (ch === "(" || ch === ")")) depth = ch === "(" ? depth + 1 : Math.max(0, depth - 1);
    if (ch === ";" && !tick && depth === 0) { parts.push(part); part = ""; } else part += ch;
  }
  return [...parts, part].map((p) => p.trim()).filter(Boolean);
}

/** [[name, id or null] per reference, the parts that are no reference] of a step table cell; `none` is empty. */
function references(cell) {
  if (cell.trim().toLowerCase() === "none") return [[], []];
  const refs = [], prose = [];
  for (const part of splitReferences(cell)) {
    const m = part.match(REFERENCE);
    if (!m) { prose.push(part); continue; }
    const ident = (m[2] ?? "").split(",")[0].trim();
    refs.push([m[1], ident || null]);
  }
  return [refs, prose];
}

const skillNames = (body) => [...new Set([...body.matchAll(/`(uipath-[a-z-]+)`/g)].map((m) => m[1]))].sort();

// --- checks shared by both levels ---------------------------------------------------------------

function checkCommon(path, text, level, sections, r, minCriteria, floor = CORE_FLOOR) {
  if (!new RegExp(`UIPATH-AUTOMATION-GENOME:\\s*${level}`, "i").test(text)) r.core(`missing preamble comment 'UIPATH-AUTOMATION-GENOME: ${level}'`);
  else if (!text.includes(`UIPATH-AUTOMATION-GENOME: ${level}`)) r.strict(`preamble comment not written exactly 'UIPATH-AUTOMATION-GENOME: ${level}'`);
  if (!/UiPath automation blueprint/i.test(text)) r.core("missing blueprint blockquote");
  else if (!text.includes("This is a UiPath automation blueprint")) r.strict("blueprint blockquote not written as the template words it");
  // the preamble routes the agent to the skill that builds the genome, not to a skill of the skills table
  const comment = text.match(/<!--\s*UIPATH-AUTOMATION-GENOME[\s\S]*?-->/i);
  if (comment && !routesToBuilder(comment[0])) r.strict(`preamble comment does not name ${BUILDER} as the skill that builds the genome`);
  const blockquote = text.match(/^>.*UiPath automation blueprint.*$/im);
  if (blockquote && !routesToBuilder(blockquote[0])) r.strict(`blueprint blockquote does not name ${BUILDER} as the skill that builds the genome`);
  const designedIn = text.match(/^>\s*Designed in:[^\n]*/m);
  if (designedIn && !/\bsdd-sha256\s+[0-9a-f]{64}\b/.test(designedIn[0])) r.strict("Designed in: line has no sdd-sha256 fingerprint");
  checkDesignedIn(path, text, level, r);
  const pos = h2Positions(text);
  const headings = [...text.matchAll(/^## (.+)$/gm)].map((m) => m[1].trim());
  for (const h of new Set(headings.filter((h, i) => headings.indexOf(h) !== i))) r.strict(`heading '## ${h}' appears more than once`);
  for (const s of sections) {
    if (sectionPos(pos, s) === null) r.core(`missing section '## ${s}'`);
    else if (!pos.has(s)) r.strict(`section '## ${s}' present under a longer or differently cased heading`);
  }
  const earlier = isEarlierLayout(text);
  for (const name of [...RETIRED_SKILLS].sort()) if (text.includes(name)) r.core(`retired skill name '${name}' present`);
  // skill names are read where a genome names skills; elsewhere `uipath-…` is also an Integration
  // Service connector key (`uipath-slack`, `uipath-salesforce-sfdc`), not a skill
  for (const heading of ["Build With", "Components"]) {
    for (const name of skillNames(sectionBody(text, heading))) {
      if (!VALID_SKILLS.has(name) && !OPERATE_SKILLS.has(name) && name !== BUILDER) r.core(`unknown skill name '${name}' in ${heading}`);
    }
  }
  for (const heading of ["Build With", "Components"]) {
    for (const name of skillNames(sectionBody(text, heading))) {
      // advisory: a platform row in Build With does no harm — the
      // resources still reach the target through the solution and the open-items files
      if (OPERATE_SKILLS.has(name)) r.strict(`operate-only skill '${name}' in ${heading}; it belongs under Platform Dependencies`);
    }
    const body = sectionBody(text, heading);
    const header = lines(body).find((l) => l.trim().startsWith("|"));
    const col = header ? cells(header).findIndex((c) => c.toLowerCase() === "skill") : -1;
    if (col < 0) continue;
    for (const row of tableRows(body, header.trim())) {
      for (const name of skillNames(row[col] ?? "")) {
        if (NOT_A_ROW_SKILL[name]) r.strict(`'${name}' in the Skill column of ${heading}; ${NOT_A_ROW_SKILL[name].replace("{notes}", earlier ? "Rationale" : "Notes")}`);
      }
    }
  }
  // a criterion is a list item in any form: '- ', '- [ ] ', '* ' or '1. '; the genome format numbers them
  const criteria = lines(sectionBody(text, "Acceptance Criteria")).filter((l) => /^(?:[-*]|\d+\.) (?!Withdrawn:)\S/.test(l));
  if (criteria.length < floor) r.core(`acceptance criteria: ${criteria.length} found, expected >= ${CORE_FLOOR}`);
  else if (criteria.length < minCriteria) r.strict(`acceptance criteria: ${criteria.length} found, expected >= ${minCriteria}${earlier ? " for the stated complexity" : ""}`);
  if (criteria.some((l) => !/^\d+\. /.test(l))) r.strict("acceptance criteria are not numbered ('1. …'), so a report cannot cite them by number");
  // the order check reads withdrawn criteria too, since each keeps its place; a number written twice is reported below
  const numbered = [...sectionBody(text, "Acceptance Criteria").matchAll(/^(\d+)\. /gm)].map((m) => Number(m[1]));
  const broken = numbered.findIndex((n, i) => n !== i + 1);
  if (broken >= 0 && !numbered.slice(0, broken).includes(numbered[broken])) r.strict(`acceptance criteria are numbered ${numbered.slice(0, broken + 1).join(", ")}…; they run 1, 2, 3 … in order, a withdrawn criterion keeping its number, so a report cites a criterion by its number`);
  for (const line of criteria) if (/completes successfully|handles errors properly/i.test(line)) r.core(`generic acceptance criterion: ${line.trim()}`);
  for (const n of repeatedNumbers(sectionBody(text, "Acceptance Criteria"))) r.strict(`acceptance criteria: number ${n} is written twice — a criterion keeps its own number`);
  const [unnumbered, twice] = ruleIds(text);
  for (const line of unnumbered) r.reconciled(path, `business rule without its ID — end it with its ID, as (BR-07): ${line.slice(0, 80)}`);
  for (const id of twice) r.strict(`business rule ID ${id} is written twice — a rule keeps its own ID`);

  const body = specification(text);
  const bodyOutsideTexts = body.replace(QUOTED_TEXT, (quoted) => (/\s/.test(quoted.slice(1, -1).trim()) && !/\.xaml\s*.$/.test(quoted) ? "" : quoted));
  for (const tok of BANNED_BODY_TOKENS) {
    const searched = TEXT_TOKENS.has(tok) ? bodyOutsideTexts : body;
    // a prefix token counts at a word start, in a word holding a capital, as UiPath names arguments and variables:
    // `in_Folder`, `in_strPath`, never "login_page" or a record's field `in_reply_to`, which the genome spells as the source does
    if (tok.endsWith("_") ? new RegExp(`\\b${esc(tok)}\\w*[A-Z]`).test(searched) : searched.includes(tok)) r.strict(`code-level token '${tok}' in the genome body (outside Source Map)`);
  }
  const misspelt = text.match(MISSPELT_REFERENCE);
  if (misspelt) r.strict(`a reference to the source reading that is misspelt, so nothing removes it: ${misspelt[0]} — written {@12-18,40}, or taken out`);
  if (/^\*Stub: /m.test(text)) r.strict("a line opens with '*Stub:', the template's own note: write only the words in its quotes");
  const unfilled = text.match(UNFILLED_REFERENCE);
  if (unfilled) r.reconciled(path, `${unfilled.length} cross-part reference(s) left unfilled, first: ${unfilled[0]}`);
  for (const [, num, question] of sectionBody(text, "Configuration Questions").matchAll(/^(\d+)\. (.*)$/gm)) {
    const pointer = !question.includes("?") && /Configuration Question \d+/.test(question); // a question the process genome asks
    const withdrawn = /^Withdrawn: /.test(question); // kept so later questions keep their numbers
    if (!pointer && !withdrawn && !/\((setting|constant); default:/.test(question)) r.strict(`configuration question ${num} does not name its kind and default as '(setting; default: …)' or '(constant; default: …)'`);
  }
}

/** strict: a genome in the template's layout has its sections in the template's order and no other, and, unless it is
 * one project's file of a process genome, its Status table. */
function checkLayout(text, sections, part, r) {
  const at = (heading) => sections.findIndex((s) => heading.toLowerCase().startsWith(s.toLowerCase()));
  const headings = [...h2Positions(text).keys()], known = headings.filter((h) => at(h) >= 0);
  for (const h of headings.filter((h) => at(h) < 0)) r.strict(`section '## ${h}' is none of this genome's sections: ${sections.join("; ")}`);
  const early = known.findIndex((h, i) => i > 0 && at(h) < at(known[i - 1]));
  if (early > 0) r.strict(`section '## ${known[early]}' stands after '## ${known[early - 1]}'; the sections stand in the template's order: ${sections.join("; ")}`);
  if (part) return;
  const status = statusRows(text);
  const missing = STATUS_ROWS.filter((row) => !status.has(row.toLowerCase()));
  if (!status.size) r.strict(`no Status table ('| Status | |') above the Overview, with the rows ${STATUS_ROWS.join(", ")}`);
  else if (missing.length) r.strict(`Status table: no row for ${repr(missing)}`);
}

/** The sections of a genome in the template's layout: mapped, a process genome whose projects have files of their own. */
const layoutSections = (mapped) => (mapped ? GENOME_SECTIONS.map((s) => (s === "Workflow" ? "Process Map" : s)) : GENOME_SECTIONS);
const requiredSections = (sections, part) => sections.filter((s) => !OPTIONAL_SECTIONS.includes(s) && !(part && WHOLE_GENOME_SECTIONS.includes(s)));

/** Map of entry number → 'open' | 'decided' | 'withdrawn' | 'malformed' for the entries of a genome's Open Decisions
 * and the rows of its Decided. */
export function openDecisions(text) {
  const entries = new Map();
  for (const [, num, entry] of sectionBody(text, "Open Decisions").matchAll(/^(\d+)\. (.*)$/gm)) {
    const status = DECIDED_ENTRY.test(entry) ? "decided" : WITHDRAWN_ENTRY.test(entry) ? "withdrawn" : OPEN_ENTRY.test(entry) ? "open" : "malformed";
    entries.set(Number(num), status);
  }
  for (const { number, decision } of decidedRows(text)) {
    if (number !== null && !entries.has(number)) entries.set(number, WITHDRAWN_CELL.test(decision) ? "withdrawn" : "decided");
  }
  return entries;
}

/** [number, entry] of the Open Decisions entries nobody has answered, the SDD Build Assumptions left out. */
const unanswered = (text) => [...sectionBody(text, "Open Decisions").matchAll(/^(\d+)\. (.*)$/gm)].map(([, n, entry]) => [n, entry])
  .filter(([, entry]) => !DECIDED_ENTRY.test(entry) && !WITHDRAWN_ENTRY.test(entry) && OPEN_ENTRY.test(entry) && !BUILD_ASSUMPTION.test(entry));

/** An open entry's tier. */
const tierOf = (entry) => entry.match(OPEN_ENTRY)?.[0].slice(1).split(";")[0];
/** Looking at the application settles what something is called or offers, never what the business wants. */
const isCheckedAtBuild = (entry) => tierOf(entry) === "reading" && CHECKED_AGAINST_APPLICATION.test(entry);

/** The questions that hold a build: `D<n> (who answers it)` per open entry only a person settles, `CQ<n> (no default)`
 * per constant the build has no value for. */
export function openQuestions(text) {
  return [
    ...unanswered(text).filter(([, entry]) => !isCheckedAtBuild(entry))
      .map(([n, entry]) => `D${n} (${entry.match(/answered by:\s*([^;)]+)/)?.[1].trim() ?? "nobody named"})`),
    ...[...sectionBody(text, "Configuration Questions").matchAll(/^(\d+)\. (?!Withdrawn: )(.*)$/gm)]
      .filter(([, , question]) => NO_DEFAULT.test(question)).map(([, n]) => `CQ${n} (no default)`),
  ];
}

/** What a component of a process says of its build: its process genome's questions hold it too, the ones it names first of all. */
function partVerdict(text) {
  const named = [...new Set([...text.matchAll(/\bprocess ((?:D|CQ)\d+)\b/g)].map(([, id]) => id))];
  return `No open question of its own. Its process genome decides whether it can be built: check that one${named.length ? `, whose ${named.join(", ")} this component rests on` : ""}.`;
}

/** How many open readings the build settles by looking at the application. */
export const checkedAtBuild = (text) => unanswered(text).filter(([, entry]) => isCheckedAtBuild(entry)).length;

/** The entry numbers a genome's text names outside its Open Decisions section: its own (`D3`), or with
 * processScope the process genome's (`process D3`). */
export function namedEntries(text, processScope = false) {
  const rest = text.replace(sectionBody(text, "Open Decisions"), "");
  if (processScope) return new Set([...rest.matchAll(/\bprocess\s+D(\d+)\b/g)].map((m) => Number(m[1])));
  // the forms that name an entry: a mark (`*[Inferred: D3]*`), a defect's `(ruling open: D3)`, a row's `(D3)` or `(D1, D3)`
  const named = new Set();
  for (const m of rest.matchAll(/\*\[Inferred:\s*D(\d+)\]\*|\((?:ruling open:\s*)?(D\d+(?:\s*,\s*D\d+)*)\)/g)) {
    for (const n of (m[1] ? `D${m[1]}` : m[2]).matchAll(/D(\d+)/g)) named.add(Number(n[1]));
  }
  return named;
}

/** strict: a genome's Decided table has its columns, and each row its number, date, decision and who took it. */
function checkDecided(text, r) {
  const section = sectionBody(text, "Decided");
  if (!section.trim()) return;
  const [header] = firstTable(section);
  if (header.map((c) => c.toLowerCase()).join("|") !== DECIDED_COLUMNS.join("|")) {
    r.strict(`Decided: ${header.length ? `columns ${repr(header)}` : "no table"}, expected '| # | Date | Decision | By | Why |'`);
    return;
  }
  for (const { number, date, decision, by, text: row } of decidedRows(text)) {
    if (number === null) { r.strict(`Decided: row '${row.slice(0, 60)}' does not start with its number, 'D<n>'`); continue; }
    if (!/^\d{4}-\d{2}-\d{2}$/.test(date)) r.strict(`Decided D${number}: '${date}' is no date, YYYY-MM-DD`);
    if (!decision) r.strict(`Decided D${number}: no decision`);
    if (!by) r.strict(`Decided D${number}: By names nobody — the role that decided, 'the planner' or 'the build'`);
  }
}

/** strict: Open Decisions entries in one of their forms, the numbers of Open Decisions and Decided each given once and
 * without a gap, and every `*[Inferred]*` mark naming an open entry or a Configuration Question that exists. A
 * `process D<n>` mark is checked only when the process genome's entries are known (the component is checked through its
 * process genome). */
function checkOpenDecisions(text, r, processEntries = null, namedElsewhere = new Set(), component = true) {
  const section = sectionBody(text, "Open Decisions");
  const entries = openDecisions(text);
  const numbers = [...section.matchAll(/^(\d+)\. /gm)].map((m) => Number(m[1]));
  if (section.trim() && !numbers.length && !section.includes(NO_DECISIONS)) r.strict("Open Decisions: neither numbered entries nor the stub line");
  for (const num of repeated(numbers)) r.strict(`Open Decisions: entry ${num} appears more than once`);
  checkDecided(text, r);
  const decided = decidedRows(text).filter((row) => row.number !== null);
  if (decided.length) {
    const taken = decided.map((row) => row.number);
    for (const num of repeated(taken)) r.strict(`Decided: D${num} has more than one row`);
    for (const num of new Set(taken.filter((n) => numbers.includes(n)))) r.strict(`D${num} stands in Open Decisions and in Decided: an entry that is settled leaves Open Decisions`);
    const all = [...entries.keys()].sort((a, b) => a - b), gap = all.findIndex((n, i) => n !== i + 1);
    if (gap >= 0) r.strict(`Open Decisions and Decided: D${gap + 1} is in neither, D${all[gap]} is; an entry stays in one of the two when decided or withdrawn, so the numbers never skip`);
  } else {
    [...entries.keys()].forEach((num, i) => {
      if (num !== i + 1) r.strict(`Open Decisions: entry ${num} follows entry ${i}; an entry stays when decided or withdrawn, so the numbers never skip`);
    });
  }
  const earlier = isEarlierLayout(text), settled = "an entry that is settled is a row of Decided";
  const forms = earlier ? "is none of '({tier}; answered by: …', '(decided YYYY-MM-DD: …', '(decided YYYY-MM-DD by {role}: …' or '(withdrawn: …'" : `has no '({tier}; answered by: …'; ${settled}`;
  for (const [num, status] of entries) {
    if (status === "malformed") r.strict(`Open Decisions entry ${num} ${forms} — tiers: ${DECISION_TIERS.join(", ")}`);
  }
  for (const [, num, entry] of section.matchAll(/^(\d+)\. (.*)$/gm)) {
    const state = entry.search(ENTRY_STATE);
    if (state >= 0 && !/[A-Za-z]/.test(entry.slice(0, state))) r.strict(`Open Decisions entry ${num} has no question before its parenthesis: ${earlier ? `an entry keeps its own question and number when decided or withdrawn, one entry per point — '${num}. {Question}? (decided YYYY-MM-DD: {the answer})'` : `one entry per point — '${num}. {Question}? ({tier}; answered by: …)'; ${settled}`}`);
    if (entries.get(Number(num)) === "open" && CHECKED_AGAINST_APPLICATION.test(entry) && tierOf(entry) !== "reading") r.strict(`Open Decisions entry ${num} is a ${tierOf(entry)} and ends '; checked against the application)': only a reading is settled by looking at the application, so remove the ending and let its answerer settle it`);
  }
  const questions = new Set([...sectionBody(text, "Configuration Questions").matchAll(/^(\d+)\. /gm)].map((m) => Number(m[1])));
  const unnamed = [];
  for (const [mark, target] of text.matchAll(INFERRED_MARK)) {
    const m = (target ?? "").trim().match(MARK_TARGET);
    if (!m) { unnamed.push(mark); continue; }
    const [, processScope, kind, n] = m;
    const num = Number(n);
    if (kind === "CQ") {
      if (!processScope && !questions.has(num)) r.strict(`${mark} names Configuration Question ${num}, which this genome does not have`);
      continue;
    }
    const pool = processScope ? processEntries : entries;
    if (!pool) continue;
    const where = processScope ? "the process genome's Open Decisions" : "Open Decisions";
    if (!pool.has(num)) r.strict(`${mark} names entry ${num}, which ${where} does not have`);
    else if (pool.get(num) !== "open") r.strict(`${mark} names entry ${num} of ${where}, which is ${pool.get(num)}: a settled point keeps no marker`);
  }
  if (unnamed.length) r.strict(`${unnamed.length} *[Inferred]* mark(s) name no Open Decisions entry or Configuration Question (write *[Inferred: D<n>]*), first: ${unnamed[0]}`);
  // a process genome's defect index names its components' questions (component 2's `(ruling open: CQ5)`)
  for (const [mark, n] of component ? text.matchAll(/\(ruling open:\s*CQ(\d+)\)/g) : []) {
    if (!questions.has(Number(n))) r.strict(`${mark} names Configuration Question ${n}, which this genome does not have`);
  }
  // an entry withdrawn into a Configuration Question keeps its point marked on the line that uses the question
  const asked = [...section.matchAll(/^(\d+)\. .*\(withdrawn: asked as Configuration Question (?:CQ)?(\d+)/gm)].map(([, num, n]) => [`Open Decisions entry ${num}`, n]);
  for (const { number, decision } of decided) if (ASKED_AS_QUESTION.test(decision)) asked.push([`Decided D${number}`, decision.match(ASKED_AS_QUESTION)[1]]);
  for (const [entry, n] of asked) {
    if (!new RegExp(`\\*\\[Inferred:\\s*CQ${n}\\]\\*`).test(text)) r.strict(`${entry} is withdrawn as Configuration Question ${n}, and no line carries *[Inferred: CQ${n}]*: mark the line that uses the question, *[Inferred: CQ${n}]* (SDD [SME REVIEW]: <note>)`);
  }
  const named = namedEntries(text);
  const tiers = new Map([...section.matchAll(/^(\d+)\. (.*)$/gm)].map(([, num, entry]) => [Number(num), tierOf(entry)]));
  for (const [num, status] of entries) {
    if (status !== "open" || named.has(num) || namedElsewhere.has(num)) continue;
    const confirmed = tiers.get(num) === "reading" ? "a reading the user confirmed reads decided"
      : `confirming the inferred points settles readings only, and this entry is a ${tiers.get(num)}: it stays named until it is answered`;
    r.strict(`Open Decisions entry ${num} is named nowhere in the genome: mark the line that states its point (*[Inferred: D${num}]*), or name it at its defect, row or step; ${confirmed}`);
  }
}

/** strict: the SDD a `Designed in:` line links still has the fingerprint the line records. */
function checkDesignedIn(path, text, level, r) {
  const m = text.match(DESIGNED_IN);
  if (!m || !m[2]) return;
  const sdd = resolvePath(dirname(path), linkPath(m[1]));
  let matches;
  // a line taken over the whole SDD, its Action Required section included, still matches an SDD that has not changed
  try { matches = sddFingerprint(sdd) === m[2] || sddFingerprint(sdd, { keepOpenQuestions: true }) === m[2]; } catch { r.strict(`Designed in: ${m[1]} or a child SDD it lists cannot be read`); return; }
  if (!matches) r.strict(`Designed in: sdd-sha256 does not match ${m[1]}; the SDD changed since the genome was written — write the value \`node sdd-fingerprint.mjs <SDD>\` prints (not sha256sum: the fingerprint leaves out the Genome row)`);
  if (!/\.md$/i.test(sdd)) return; // a PDF or a Word file: no handoff row or Action Required section to compare
  checkGenomeRow(path, text, sdd, m[1], r);
  checkBuildAssumptions(path, text, sdd, m[1], r);
  // a component genome holds every gap of its SDD: an SDD with Action Required items, a genome with none of them
  if (level !== "component") return;
  const asked = sectionBody(read(sdd), "Action Required");
  const hasItems = /\[(?:SME REVIEW|DEFAULT)\]/.test(asked) || /^\|\s*\d+\s*\|/m.test(asked) || /\*\*(?:D|CQ)\d+/.test(asked);
  if (hasItems && !/\(SDD \[(?:SME REVIEW|DEFAULT)\]/.test(text) && !openDecisions(text).size) {
    r.strict(`${m[1]} has Action Required items and the genome carries none: write each as an Open Decisions entry and its marked line, *[Inferred: D<n>]* (SDD [SME REVIEW]: <note>); an operator setting as a Configuration Question, ${isEarlierLayout(text) ? "its entry 'withdrawn:" : "its row of Decided 'Withdrawn:"} asked as Configuration Question <n>' and its line marked *[Inferred: CQ<n>]*`);
  }
  checkActionRequiredIds(sdd, text, r);
}

// an Action Required item asks a genome question when the two share at least half the words of the longer
const SAME_QUESTION = 0.5;
const STOP_WORDS = new Set(["the", "and", "for", "which", "what", "does", "how", "are", "its", "with", "that", "this",
  "from", "when", "into", "per", "can", "any", "has", "was", "who", "why", "where", "should", "there", "their"]);
const ITEM_HEADING = /^\*\*((?:D|CQ)\d+)(?:[.:]|\s+[—–-])(?:\*\*)?\s+(.*)$/gm;
const ITEM_TAIL = new RegExp(`\\s+\\((?:setting|constant|${DECISION_TIERS.join("|")})\\b.*$`);
const OPEN_QUESTION = new RegExp(`^(\\d+)\\. (.*?) \\((${DECISION_TIERS.join("|")}); answered by: `, "gm");
const CONFIGURATION_QUESTION = /^(\d+)\. (.*?) \((?:setting|constant); default: /gm;

function contentWords(text) {
  return new Set(text.toLowerCase().replace(/[^a-z0-9]+/g, " ").split(" ")
    .filter((w) => w.length > 2 && !STOP_WORDS.has(w)).map((w) => (w.length > 3 ? w.replace(/s$/, "") : w)));
}

function asksSame(a, b) {
  const [x, y] = [contentWords(a), contentWords(b)];
  const shared = [...x].filter((w) => y.has(w)).length;
  return shared / (Math.max(x.size, y.size) || 1) >= SAME_QUESTION;
}

/** The genome's open entries and Configuration Questions that an SDD's Action Required asks under another id or
 * not at all, as { id, question, asked: the item headings under that id }. A reading may sit in the build's
 * application checklist instead of an item, so it is not required; an Action Required holding no `**D<n>.` or
 * `**CQ<n>.` item (a Case Management SDD's review table) is not checked. */
export function misplacedItems(sddText, genomeText) {
  const items = new Map();
  for (const [, id, heading] of sectionBody(sddText, "Action Required").matchAll(ITEM_HEADING)) {
    items.set(id, [...(items.get(id) ?? []), heading.replace(/\*\*/g, "").replace(ITEM_TAIL, "").trim()]);
  }
  if (!items.size) return [];
  const wanted = [];
  for (const [, n, question, tier] of sectionBody(genomeText, "Open Decisions").matchAll(OPEN_QUESTION)) {
    if (tier !== "reading") wanted.push([`D${n}`, question]);
  }
  for (const [, n, question] of sectionBody(genomeText, "Configuration Questions").matchAll(CONFIGURATION_QUESTION)) wanted.push([`CQ${n}`, question]);
  return wanted.filter(([id, question]) => !(items.get(id) ?? []).some((h) => asksSame(question, h)))
    .map(([id, question]) => ({ id, question, asked: items.get(id) ?? [] }));
}

/** strict: a component genome's SDD, designed or written from it, asks each open entry and Configuration Question
 * under the genome's id in its Action Required, so an answer written beside an id lands on that entry. */
function checkActionRequiredIds(sdd, text, r) {
  let misplaced;
  try { misplaced = misplacedItems(read(sdd), text); } catch { return; }
  if (!misplaced.length) return;
  const each = misplaced.map(({ id, question, asked }) => `${id} "${question}" ${asked.length ? `is asked as "${asked.join('" / "')}"` : "has no item"}`);
  r.strict(`${baseName(sdd)}: Action Required asks ${misplaced.length} of the genome's open entries and Configuration Questions under another id or not at all; write it again from the genome, each under the genome's id: ${each.join("; ")}`);
}

/** strict: the SDD a `Designed in:` line links records this genome as its `| **Genome** |` handoff row — the link back
 * every later `design` revise and `interview` reads to find the genome. A component of a process is exempt: only the
 * root SDD's handoff carries the row, and the child SDDs are not edited. */
function checkGenomeRow(path, text, sdd, sddName, r) {
  if (/^>\s*Part of:/m.test(text)) return;
  let body;
  try { body = readFileSync(sdd, "utf8"); } catch { return; }
  // an SDD with no handoff table (a host's published copy that drops the Planner Handoff) has nowhere to hold the row
  if (!/^\|\s*\*\*(?:Status|Genome)\*\*\s*\|/m.test(body)) return;
  const row = body.match(/^\|\s*\*\*Genome\*\*\s*\|([^\n]*)$/m);
  if (!row) { r.strict(`${sddName} has no '| **Genome** | ${baseName(path)} |' row: add it as the last row of its Planner Handoff table (the fingerprint leaves the row out, so the Designed in: line stays valid)`); return; }
  if (!row[1].includes(baseName(path))) r.strict(`${sddName}: its 'Genome' handoff row does not name ${baseName(path)}`);
}

/** strict: every Build Assumptions row of the linked SDD is an Open Decisions entry or a Decided row of this genome or one of its component genomes. */
function checkBuildAssumptions(path, text, sdd, sddName, r) {
  // a component of a process is covered by the process genome's check, which reads every component beside it
  if (/^>\s*Part of:/m.test(text)) return;
  // a solution's rows sit in its child SDDs, each numbered from A1: their trailers name the child as well
  let children;
  try { children = childSdds(sdd); } catch { return; }
  const designs = [sdd, ...children];
  const folder = path.replace(/\.md$/, "");
  let genomes = text;
  if (existsSync(folder) && statSync(folder).isDirectory()) {
    for (const name of readdirSync(folder)) if (name.endsWith(".md")) genomes += readFileSync(resolvePath(folder, name), "utf8");
  }
  for (const design of designs) {
    let body;
    try { body = readFileSync(design, "utf8"); } catch { continue; }
    const of = design === sdd ? "" : ` of ${baseName(design)}`;
    const named = design === sdd ? sddName : baseName(design);
    // an entry keeps its trailer open, decided or withdrawn, so the trailer is the key, never `answered by:`
    for (const id of buildAssumptionIds(body)) {
      const trailer = `SDD Build Assumption ${id}${of}`;
      if (!new RegExp(`^(?:\\d+\\. |\\|\\s*D\\d+\\s*\\|)[^\\n]*${esc(trailer)}(?![\\w.-])`, "m").test(genomes)) {
        r.strict(`Build Assumption ${id} of ${named} has no Open Decisions entry: write one ending '— ${trailer}' in the genome of the component whose skill confirms it, and mark the steps that rely on it '*[Inferred: D<n>]*'`);
      }
    }
  }
}

/** The A<n> row ids of an SDD's Build Assumptions table. */
function buildAssumptionIds(design) {
  const start = design.search(/^#{2,4} Build Assumptions\s*$/m);
  if (start < 0) return [];
  const rest = design.slice(start).split("\n").slice(1);
  const end = rest.findIndex((line) => /^#{1,4} /.test(line));
  return (end < 0 ? rest : rest.slice(0, end)).map((line) => line.match(/^\|\s*(A\d+)\s*\|/)?.[1]).filter(Boolean);
}

/** strict: the SDD written from this genome — `<slug>-sdd.md` beside it, a process genome's `<slug>-solution-sdd.md` —
 * still carries the genome's fingerprint. A genome with a `Designed in:` line has its SDD as the source instead. */
function checkWrittenSdd(path, text, level, r) {
  if (DESIGNED_IN.test(text)) return;
  const slug = baseName(path).replace(/-genome\.md$/i, "");
  const sdd = join(dirname(path), `${slug}${level === "process" ? "-solution" : ""}-sdd.md`);
  if (!existsSync(sdd)) return;
  if (level === "component") checkActionRequiredIds(sdd, text, r);
  const row = genomeRow(read(sdd));
  if (!row) { r.strict(`${baseName(sdd)} beside the genome has no 'Genome' handoff row carrying its genome-sha256 fingerprint`); return; }
  let current;
  try { current = genomeFingerprint(path); } catch { r.strict(`${baseName(sdd)}: a component genome the genome links cannot be read for its genome-sha256`); return; }
  if (current !== row.fingerprint) r.strict(`${baseName(sdd)}: genome-sha256 does not match the genome; the genome changed since the SDD was written from it`);
}

/** strict: Platform Dependencies holds the stub or a table per kind in the kinds' order, another service's after
 * them; Deployment holds its bullets, wherever the genome has one. */
function checkPlatformDependencies(path, text, level, r) {
  const body = sectionBody(text, "Platform Dependencies");
  const tables = [...body.matchAll(/^### (.+)$/gm)].map((m) => m[1].trim());
  if (!tables.length && !body.includes(NO_DEPENDENCIES)) r.strict(`Platform Dependencies: neither a table per kind nor the stub line '${NO_DEPENDENCIES}.'`);
  let last = -1, other = null;
  for (const h of tables) {
    const kind = DEPENDENCY_KINDS.indexOf(KIND_ALIASES[h] ?? h);
    if (kind === -1) { other ??= h; continue; }
    if (other) r.strict(`Platform Dependencies: '### ${h}' after '### ${other}'; another service's table follows the kinds`);
    else if (kind < last) r.strict(`Platform Dependencies: '### ${h}' out of the kinds' order ${repr(DEPENDENCY_KINDS)}`);
    last = Math.max(last, kind);
  }
  checkDataFabricEntities(path, body, r);
  checkDataModelUse(text, body, level, r);
  if (isEarlierLayout(text) ? level !== "process" : sectionPos(h2Positions(text), "Deployment") === null) return;
  const missing = DEPLOYMENT_LABELS.filter((l) => !new RegExp(`^- \\*\\*${esc(l)}:\\*\\*`, "m").test(sectionBody(text, "Deployment")));
  if (missing.length) r.strict(`Deployment: no bullet for ${repr(missing)}`);
}

/** strict: the Data model objects table has one of the format's column sets; its `Ontology:` line, when there is
 * one, names a `.ofn` schema and optionally a `.ttl` constraints file, each present relative to the genome, and the
 * table's rows are then the schema's classes, each once and no other; a pending source of record reads `pending`
 * alone, and a native one `UiPath`; an Existing cell is `—` or one entity name. */
function checkDataFabricEntities(path, dependencies, r) {
  const m = dependencies.match(/^### (?:Data model objects|Data Fabric entities)\s*$([\s\S]*?)(?=^#{2,3} |(?![\s\S]))/m);
  if (!m) return;
  const header = lines(m[1]).find((l) => l.trim().startsWith("|"));
  if (header) {
    const got = cells(header).map((c) => c.toLowerCase()).join("|");
    if (!DF_OBJECT_COLUMNS.some((c) => c.join("|") === got)) r.strict(`Data model objects: columns ${repr(cells(header))}, expected ${repr(DF_OBJECT_COLUMNS.map((c) => c.join(" · ")))}`);
  }
  const rows = lines(m[1]).filter((l) => l.trim().startsWith("|")).slice(2).map(cells).filter((c) => c.length > 1);
  const sourceAt = header ? cells(header).map((c) => c.toLowerCase()).indexOf("source of record") : -1;
  const existingAt = header ? cells(header).map((c) => c.toLowerCase()).indexOf("existing") : -1;
  for (const row of rows) {
    const source = sourceAt < 0 ? "" : row[sourceAt].trim();
    if (/^pending\b/i.test(source) && !/^pending(\s+\*\[Inferred: [^\]]+\]\*)?$/i.test(source)) {
      r.strict(`Data model objects: '${row[0]}' source of record '${source}': a pending source reads 'pending' alone, or with the *[Inferred: Dn]* mark of its open decision; a proposed system goes into that decision`);
    }
    if (/^UiPath Data Fabric$/i.test(source)) r.strict(`Data model objects: '${row[0]}' source of record 'UiPath Data Fabric': write 'UiPath'`);
    const existing = existingAt < 0 ? "" : (row[existingAt] ?? "").replace(/`/g, "").trim();
    if (existing && existing !== "—" && !/^[A-Za-z][A-Za-z0-9_]*$/.test(existing)) {
      r.strict(`Data model objects: '${row[0]}' existing '${existing}': the cell is '—', or the one name of the tenant entity the build reuses`);
    }
  }
  const line = lines(m[1]).find((l) => /^Ontology:/i.test(l.trim()));
  if (!line) return;
  const files = line.trim().replace(/^Ontology:\s*/i, "").split("·").map((f) => f.trim().replace(/^`|`$/g, ""));
  const [schema, constraints] = files;
  if (files.length > 2 || !schema || !/\.ofn$/i.test(schema) || (files.length === 2 && !/\.ttl$/i.test(constraints))) {
    r.strict(`Data model objects: 'Ontology:' line '${line.trim()}' is not 'Ontology: <schema>.ofn' or 'Ontology: <schema>.ofn · <constraints>.ttl'`);
    return;
  }
  for (const f of files) if (!existsSync(resolvePath(dirname(path), f))) r.strict(`Data model objects: 'Ontology:' names '${f}', which does not exist relative to the genome`);
  const schemaPath = resolvePath(dirname(path), schema);
  if (!existsSync(schemaPath)) return;
  const classes = [...readFileSync(schemaPath, "utf8").matchAll(/Declaration\(\s*Class\(\s*:([A-Za-z_][\w.-]*)\s*\)\s*\)/g)].map((c) => c[1]);
  const named = rows.map((c) => c[0].replace(/[`*]/g, "").trim());
  const missing = classes.filter((c) => !named.includes(c));
  const extra = named.filter((n) => !classes.includes(n));
  if (missing.length) r.strict(`Data model objects: no row for the schema's ${repr(missing)}; with an 'Ontology:' line the rows are the schema's classes`);
  if (extra.length) r.strict(`Data model objects: ${repr(extra)} not a class of '${schema}'; with an 'Ontology:' line the rows are the schema's classes only`);
}

/** strict: the Data model use table, the kind after Data model objects, is written only under an `Ontology:` line,
 * never in a component genome of a process, and has its four columns and at least one row, each of four cells; each
 * row names, as its Object, an object of the table above, an access of its lowercase vocabulary and, in With, objects
 * of that table or `—`; an `*[Inferred]*` mark sits on the With cell only and names an Open Decisions entry; no two
 * rows of a component share the Object and the set of With objects; a component genome's rows name its own component;
 * in a process genome the component is one of the Components table, is named in the Object's Read by when the row
 * reads and in its Written by when it writes, and in the Read by of each object of With; each component a Written by
 * names has a `write` or `read-write` row starting at that object, and each a Read by names has a `read` or
 * `read-write` row starting at that object or names it in a With; a With never names its row's own Object, and a
 * `write` or `read-write` row's With is `—`, since a write reads no other object. */
function checkDataModelUse(text, dependencies, level, r) {
  const block = (heading) => dependencies.match(new RegExp(`^### (?:${heading})\\s*$([\\s\\S]*?)(?=^#{2,3} |(?![\\s\\S]))`, "m"));
  const use = block("Data model use");
  if (!use) return;
  if (level === "component" && text.includes("Part of:")) {
    r.strict("Data model use: a component genome of a process carries no Data model use table; the process genome's covers its components");
    return;
  }
  const objects = block("Data model objects|Data Fabric entities");
  if (!objects || !lines(objects[1]).some((l) => /^Ontology:/i.test(l.trim()))) {
    r.strict("Data model use: written only under a Data model objects table with an 'Ontology:' line");
    return;
  }
  const table = lines(use[1]).filter((l) => l.trim().startsWith("|"));
  const header = table.length ? cells(table[0]).map((c) => c.toLowerCase()) : [];
  if (header.join("|") !== DF_USE_COLUMNS.join("|")) {
    r.strict(`Data model use: columns ${repr(header)}, expected ${repr([DF_USE_COLUMNS.join(" · ")])}`);
    return;
  }
  const plain = (c) => (c ?? "").replace(/\*\[Inferred[^\]]*\]\*/g, "").replace(/[`*]/g, "").trim();
  const names = (c) => plain(c).split(/\s*(?:,|;|·)\s*/).filter(Boolean); // the components a Written by or Read by cell names
  const objectTable = lines(objects[1]).filter((l) => l.trim().startsWith("|"));
  const objectHeader = objectTable.length ? cells(objectTable[0]).map((c) => c.toLowerCase()) : [];
  const objectRows = new Map(objectTable.slice(2).map(cells).filter((c) => c.length > 1).map((c) => [plain(c[0]), c]));
  const components = level === "process" ? tableRows(sectionBody(text, "Components"), "| #").map((c) => plain(c[1])) : [];
  const own = level === "component" ? plain(text.match(/^# Genome:\s*(.+)$/m)?.[1]) : "";
  const raw = table.slice(2).map(cells);
  if (!raw.length) {
    r.strict("Data model use: no rows; delete the heading, or write one row per component per distinct access pattern");
    return;
  }
  const rows = [];
  for (const c of raw) {
    if (c.length !== 4) { r.strict(`Data model use: row ${repr([c.join(" | ")])} has ${c.length} cells, expected 4`); continue; }
    const row = {
      component: plain(c[0]), object: plain(c[1]), access: plain(c[2]),
      reaches: ["", "—"].includes(plain(c[3])) ? [] : plain(c[3]).split(",").map((w) => w.trim()).filter(Boolean),
    };
    if ([0, 1, 2].some((i) => /\*\[Inferred/.test(c[i]))) {
      r.strict(`Data model use: '${row.component}' on '${row.object}': an *[Inferred]* mark goes on the With cell only`);
    }
    if (/\*\[Inferred/.test(c[3]) && !/\*\[Inferred:\s*D\d+\]\*/.test(c[3])) {
      r.strict(`Data model use: '${row.component}' on '${row.object}': the With cell's mark names an Open Decisions entry, *[Inferred: D<n>]*`);
    }
    rows.push(row);
  }
  const seen = new Set();
  for (const row of rows) {
    const at = `'${row.component}' on '${row.object}'`;
    const fail = (message) => r.strict(`Data model use: ${at}${message}`);
    const set = [...new Set(row.reaches)].sort();
    const pattern = JSON.stringify([row.component, row.object, set]);
    if (seen.has(pattern)) fail(` with With '${set.length ? set.join(", ") : "—"}' has more than one row; one row per distinct access pattern`);
    seen.add(pattern);
    if (!objectRows.has(row.object)) fail(`: '${row.object}' is no row of the Data model objects table`);
    if (!["read", "write", "read-write"].includes(row.access)) fail(`: access '${row.access}' is not 'read', 'write' or 'read-write'`);
    const unknown = row.reaches.filter((w) => !objectRows.has(w));
    if (unknown.length) fail(`: With names ${repr(unknown)}, no row of the Data model objects table`);
    if (row.reaches.includes(row.object)) fail(`: With names the Object '${row.object}'; an object of With is another object`);
    if (["write", "read-write"].includes(row.access) && row.reaches.length) {
      fail(`: access '${row.access}' with With '${row.reaches.join(", ")}'; a write reads no other object, so a 'write' or 'read-write' row's With is '—': write a 'read' row for the objects read with it`);
    }
    if (own && row.component !== own) fail(`: a component genome's rows name its own component, '${own}'`);
    if (!components.length) continue;
    if (!components.includes(row.component)) fail(`: '${row.component}' is no component of the Components table`);
    const cell = (object, name) => names(objectRows.get(object)?.[objectHeader.indexOf(name)]);
    const named = { read: ["read by"], write: ["written by"], "read-write": ["written by", "read by"] }[row.access] ?? [];
    for (const name of named) {
      if (objectRows.has(row.object) && !cell(row.object, name).includes(row.component)) {
        fail(`: access '${row.access}', but the object's ${name === "read by" ? "Read by" : "Written by"} does not name the component; a cell names each component whole, separated by commas`);
      }
    }
    for (const w of row.reaches.filter((x) => objectRows.has(x) && !cell(x, "read by").includes(row.component))) {
      fail(`: With names '${w}', but its Read by does not name the component; an object of With is read`);
    }
  }
  for (const [object, c] of components.length ? objectRows : []) {
    const writers = new Set(names(c[objectHeader.indexOf("written by")]));
    const readers = new Set(names(c[objectHeader.indexOf("read by")]));
    for (const component of components.filter((x) => writers.has(x))) {
      if (!rows.some((row) => row.component === component && row.object === object && ["write", "read-write"].includes(row.access))) {
        r.strict(`Data model use: '${component}' is named in the Written by of '${object}' and has no 'write' or 'read-write' row starting at it; an object of With is read, never written`);
      }
    }
    for (const component of components.filter((x) => readers.has(x))) {
      if (!rows.some((row) => row.component === component && ((row.object === object && row.access !== "write") || row.reaches.includes(object)))) {
        r.strict(`Data model use: '${component}' is named in the Read by of '${object}' and has no 'read' or 'read-write' row starting at it and does not name it in a With; a 'write' row does not read`);
      }
    }
  }
}

/** [flows, headed]: the '### Flow N' blocks, or — when there is no such heading but the section names a
 * unit of work — the whole section as one flow. The heading is a format rule; the unit of work is the contract. */
function effectiveFlows(ts) {
  const blocks = flowBlocks(ts);
  if (blocks.length) return [blocks, true];
  if (/unit of work/i.test(ts)) return [[["Flow 1", ts]], false];
  return [[], false];
}

const DECIDED_CHAIN = /:\s+([^:]*→[^:]*|[A-Za-z][\w.-]*)\s*$/;
// project names after the source's last ': ' joined by any chain separator; only ' → ' names a chain
const DECIDED_LIST = /:\s+([A-Z][\w.-]*(?:\s*(?:→|->|,|\band\b)\s*[A-Z][\w.-]*)+)\s*$/;
const LIST_SEPARATOR = /\s*(?:→|->|,|\band\b)\s*/g;

// the number a Decided row gives a flow's `Decided:` line, at its end
const DECIDED_NUMBER = /\s*\(D\d+(?:\s*,\s*D\d+)*\)\.?\s*$/;
// a project's own file leaves the division of a flow to its process genome
const DECIDED_BY_PROCESS = /Decided:(?:\*\*)? per the process genome/i;
// a flow whose split nobody has decided names the open entry that asks it above its Split options table
const UNDECIDED = /\bUndecided \(D(\d+)\)/;

/** strict: a flow's Split options table and its `Decided:` line. */
function checkSplit(name, body, split, earlier, r) {
  const units = new Map();
  for (const row of split) {
    const m = row.length >= 2 ? row[1].match(/^([ABC])\b/) : null;
    if (m) { if (!units.has(row[0])) units.set(row[0], new Set()); units.get(row[0]).add(m[1]); }
    if (row.length >= 2 && !SPLIT_OPTIONS.includes(row[1].trim())) r.strict(`Transactional Shape ${name}: option cell '${row[1]}' of '${row[0]}' holds more than its letter — the transactional shape guide defines A, B and C`);
  }
  // a split the SDD, the request or the refactor answers already took (`**Decided:** B, ...`) names one row of a table kept whole
  const line = lines(body).find((l) => l.startsWith("**Decided:**")) ?? "", decidedLine = earlier ? line : line.replace(DECIDED_NUMBER, "");
  const decided = decidedLine.match(/^\*\*Decided:\*\*\s*([ABC])\b(?:\s*\([^)]*\))?(?:,\s*([^—–]+?))?\s*(?:[—–]\s*(.*)|$)/);
  if (decidedLine && !decided) r.strict(`Transactional Shape ${name}: the 'Decided:' line does not start with its option: A (one robot, no queue), B (one fills a queue, another works it) or C (one robot fills and works its own queue)`);
  if (decided) {
    // `<source>: <Project> → <Project> …` — a bare single name after the last ': ' is a one-project chain
    const chain = (decided[3] ?? "").match(DECIDED_CHAIN);
    const list = decided[1] === "B" ? (decided[3] ?? "").match(DECIDED_LIST) : null;
    if (list && list[1].match(LIST_SEPARATOR).some((sep) => sep.trim() !== "→")) {
      r.strict(`Transactional Shape ${name}: the 'Decided:' project chain '${list[1].trim()}' separates its projects with '->', ',' or ' and ' — separate them with ' → '`);
    } else if (chain) {
      const projects = chain[1].split("→").map((p) => p.trim());
      if (decided[1] !== "B") r.strict(`Transactional Shape ${name}: the 'Decided:' line of option ${decided[1]} names a project chain — only option B names its projects`);
      else if (projects.length < 2 || projects.some((p) => !p)) r.strict(`Transactional Shape ${name}: the 'Decided:' project chain '${chain[1].trim()}' does not name two or more projects separated by ' → '`);
    }
  }
  if (!earlier && !split.length) return; // a decided flow needs no table
  if (decided) {
    const unit = (decided[2] ?? "").trim();
    const pool = unit && units.has(unit) ? [units.get(unit)] : unit ? [] : [...units.values()];
    if (!pool.some((opts) => opts.has(decided[1]))) r.strict(`Transactional Shape ${name}: decided option ${decided[1]}${unit ? ` of '${unit}'` : ""} has no Split options row`);
  }
  for (const [unit, opts] of units) {
    const missing = SPLIT_OPTIONS.filter((o) => !opts.has(o));
    if (missing.length) r.strict(`Transactional Shape ${name}: unit '${unit}' lacks option(s) ${repr(missing)}`);
  }
  const alt = lines(body).find((l) => l.startsWith("**Alternative units of work:**")) ?? "";
  if (alt && !/:\*\*\s*none\b/i.test(alt) && units.size < 2) r.strict(`Transactional Shape ${name}: alternative units of work named but split options cover only one unit`);
  const header = lines(body).find((l) => l.trim().startsWith("| Unit of work | Option |")) ?? "";
  const cols = cells(header).map((c) => c.toLowerCase());
  if (!cols.includes("requires") || !cols.includes("changes against as-is")) {
    r.strict(`Transactional Shape ${name}: Split options table has no Requires and Changes against as-is columns`);
    return;
  }
  if (cols.join("\u0000") !== SPLIT_COLUMNS.join("\u0000")) r.strict(`Transactional Shape ${name}: Split options columns are ${repr(cols)}, expected Unit of work, Option, Requires, Changes against as-is`);
  const ir = cols.indexOf("requires"), ic = cols.indexOf("changes against as-is");
  for (const row of split) {
    if (row.length > Math.max(ir, ic) && SPLIT_OPTIONS.includes(row[1].slice(0, 1))) {
      if (!row[ir] || !row[ic]) r.strict(`Transactional Shape ${name}: option ${row[1].slice(0, 1)} of '${row[0]}' has an empty Requires or Changes cell`);
      if (/\b(recommended|best option|preferred)\b/i.test(`${row[ir]} ${row[ic]}`)) r.strict(`Transactional Shape ${name}: option ${row[1].slice(0, 1)} of '${row[0]}' ranks the options`);
    }
  }
}

// the consumer owes the item retry and the consecutive-failure stop
const statesRetryAndStop = (said) => /retr(y|ie)/i.test(said) && /consecutive|stops? after \d/i.test(said);
const NO_RETRY_AND_STOP = "outcomes do not state the item retry and the consecutive-failure stop";

/** strict: how a flow of the template's layout is divided — decided, open under the entry that asks it, or not the
 * genome's to divide — and its consumer's step groups and outcomes. */
function checkFlowLines(name, body, split, external, consumerOutside, entries, r) {
  const isDecided = body.includes("**Decided:**"), undecided = body.match(UNDECIDED)?.[1];
  if (!external && !isDecided && !undecided) r.strict(`Transactional Shape ${name}: no '**Decided:**' line, no 'Undecided (D<n>)' above the Split options table and no 'outside this genome' line`);
  if (undecided && isDecided) r.strict(`Transactional Shape ${name}: a '**Decided:**' line beside 'Undecided (D${undecided})'`);
  else if (undecided) {
    if (!split.length) r.strict(`Transactional Shape ${name}: 'Undecided (D${undecided})' without its Split options table`);
    if (entries.get(Number(undecided)) !== "open") r.strict(`Transactional Shape ${name}: 'Undecided (D${undecided})' names no open entry of Open Decisions`);
  }
  if (consumerOutside) return;
  for (const label of ["Step groups", "Outcomes"]) if (!body.includes(`**${label}:**`)) r.strict(`Transactional Shape ${name}: no '**${label}:**' line`);
  const outcomes = body.match(/^\*\*Outcomes:\*\*([\s\S]*?)(?=^(?:\*\*|\||#)|(?![\s\S]))/m)?.[1];
  if (outcomes !== undefined && !statesRetryAndStop(outcomes)) r.strict(`Transactional Shape ${name}: ${NO_RETRY_AND_STOP}`);
}

/** Transactional Shape: the stub, or flow blocks of the transactional shape format. */
function checkTransactional(text, level, r, partOf = false) {
  const ts = sectionBody(text, "Transactional Shape");
  if (!ts.trim() || ts.trim().startsWith(STUB)) return;
  if (ts.includes("**Recommendation:**") || /^\|\s*(Producer|Consumer)\s*\|/m.test(ts)) r.strict("Transactional Shape carries a verdict (Recommendation line or Producer/Consumer mode table)");
  const [flows, headed] = effectiveFlows(ts);
  if (!flows.length) { r.shape("Transactional Shape is neither the stub nor flows naming their unit of work"); return; }
  if (!headed) r.strict("Transactional Shape describes its flow without '### Flow N' headings");
  // a component reached through a process genome's links is inside it, with or without its 'Part of:' line
  const inProcess = level === "component" && (partOf || text.includes("Part of:"));
  const earlier = isEarlierLayout(text), entries = openDecisions(text);
  if (!inProcess && (earlier || flows.length > 1) && !ts.includes("**Flows:**")) r.strict("Transactional Shape has no 'Flows:' line");
  const unfilled = (earlier ? EARLIER_PLACEHOLDERS : TEMPLATE_PLACEHOLDERS).filter((p) => ts.includes(p));
  if (unfilled.length) {
    const first = unfilled.reduce((a, b) => (ts.indexOf(b) < ts.indexOf(a) ? b : a));
    r.strict(`Transactional Shape leaves a template placeholder unfilled: ${first}`);
  }
  for (const [name, body] of flows) {
    if (inProcess) {
      if (!body.includes("**Role:**")) r.shape(`Transactional Shape ${name}: a component inside a process has no 'Role:' line`);
      if (earlier && !body.includes("per the process genome")) r.strict(`Transactional Shape ${name}: does not point to the process genome's split options`);
      if (!earlier && !DECIDED_BY_PROCESS.test(body) && !EXTERNAL_SIDE.test(body)) r.strict(`Transactional Shape ${name}: no 'Decided: per the process genome, Flow N.' line`);
      continue;
    }
    if (!/unit of work/i.test(body)) r.shape(`Transactional Shape ${name}: names no unit of work`);
    else if (!body.includes("**Unit of work:**")) r.strict(`Transactional Shape ${name}: no '**Unit of work:**' line`);
    const external = body.match(EXTERNAL_SIDE);
    const split = tableRows(body, "| Unit of work | Option |");
    const consumerOutside = Boolean(external && external[1].toLowerCase() === "consumer");
    if (!earlier) checkFlowLines(name, body, split, external, consumerOutside, entries, r);
    else {
      if (!external && !split.length) r.strict(`Transactional Shape ${name}: no Split options table and no 'outside this genome' line`);
      if (!body.includes("| Aspect | As-is |")) r.strict(`Transactional Shape ${name}: no As-is table`);
      if (!consumerOutside) {
        const rows = tableRows(body, "| Outcome |").filter((row) => row.length).map((row) => row[0]);
        for (const needed of ["Success", "Business exception", "System exception"]) if (!rows.includes(needed)) r.strict(`Transactional Shape ${name}: no '${needed}' outcome row`);
        for (const extra of rows.filter((x) => !OUTCOME_ROWS.has(x))) r.strict(`Transactional Shape ${name}: outcome row '${extra}' — a source's own results map to Success or a Business exception`);
        if (!statesRetryAndStop(body)) r.strict(`Transactional Shape ${name}: ${NO_RETRY_AND_STOP}`);
      }
    }
    if (!external) checkSplit(name, body, split, earlier, r);
  }
}

/** --shape: what the Transactional Shape of this genome must describe. */
function checkShapeAssertion(text, shape, flows, units, r) {
  const ts = sectionBody(text, "Transactional Shape");
  const stub = ts.trim().startsWith(STUB);
  if (shape === "stub") { if (!stub) r.core("Transactional Shape: expected the 'Not transactional' stub"); return; }
  if (stub) { r.core("Transactional Shape: expected flow blocks, found the stub"); return; }
  const [blocks] = effectiveFlows(ts);
  if (!blocks.length) { r.core("Transactional Shape: expected flows naming their unit of work, found none"); return; }
  if (flows !== null && blocks.length !== flows) r.core(`Transactional Shape: ${blocks.length} flow(s), expected ${flows}`);
  // the primary unit's line only: never the alternatives line or a table header, and whole words ('row', not 'throw')
  const unitLines = lines(ts).filter((l) => /^[*_\s>-]*unit of work\b/i.test(l)).join(" ");
  for (const tok of units) if (!new RegExp(`\\b${esc(tok)}s?\\b`, "i").test(unitLines)) r.core(`Transactional Shape: no 'Unit of work' line names '${tok}'`);
}

/** What a change genome's `Approved change` row names (approvedChangeItems), its Status table's or its Source Map's;
 * undefined for any other genome. */
function approvedChange(text) {
  const row = lines(sectionBody(text, "Source Map")).find((l) => /^\|\s*Approved change\s*\|/i.test(l));
  const cell = statusRows(text).get("approved change") ?? (row === undefined ? undefined : cells(row)[1] ?? "");
  return cell === undefined ? undefined : approvedChangeItems(cell);
}

const CHANGE_KINDS = ["changed", "new", "withdrawn", "rules", "criteria"];
const NUMBER_LIST = /^(?:changed|new|withdrawn|criteria) \d+(?:, \d+)*$/;
const RULE_LIST = new RegExp(String.raw`^rules ${RULE_ID_SHAPE.source}(?:, ${RULE_ID_SHAPE.source})*$`);
const RULE_IDS = new RegExp(RULE_ID_SHAPE.source, "g");

/**
 * What a change genome's `Approved change` cell names — `CR-3 (<design>): rules BR-02. component 2: changed 4, 7;
 * new 14; rules BR-03; criteria 5. component 3: withdrawn 9.` — as { own, groups, problems }: the items of the genome
 * carrying the row (every item of a component genome's), one group per component number, and what breaks the form.
 * Each item list is { changed, new, withdrawn, rules, criteria }; every number and ID a clause holds is read, in
 * form or not.
 */
export function approvedChangeItems(cell) {
  const items = () => Object.fromEntries(CHANGE_KINDS.map((kind) => [kind, []]));
  const out = { own: items(), groups: new Map(), problems: [] };
  const head = cell.match(/^\S+ \([^)]+\): (.*)$/);
  if (!head) {
    out.problems.push("it does not open with the change request's ID as one word and, in brackets, the file that states the change (its SDD, the folder of pages, or the ticket), `CR-3 (<path>): `, a change asked for in a message by its date, `2026-12-27 (the request): `");
    return out;
  }
  const parts = head[1].split(/\bcomponent (\d+):\s*/);
  const segments = [[null, parts[0]]];
  for (let i = 1; i < parts.length; i += 2) segments.push([parts[i], parts[i + 1]]);
  for (const [n, raw] of segments) {
    const segment = raw.trim();
    if (n === null && !segment) continue;
    const label = n === null ? "the items before the first group" : `the group of component ${n}`;
    if ((n !== null || segments.length > 1) && !segment.endsWith(".")) out.problems.push(`${label} does not end with a period`);
    if (n !== null && out.groups.has(n)) out.problems.push(`component ${n} has two groups`);
    const target = n === null ? out.own : out.groups.get(n) ?? items();
    if (n !== null) out.groups.set(n, target);
    for (const clause of segment.replace(/\.$/, "").split(";").map((c) => c.trim()).filter(Boolean)) {
      const kind = clause.split(" ")[0];
      if (kind === "rules") target.rules.push(...[...clause.matchAll(RULE_IDS)].map((m) => m[0]));
      else if (CHANGE_KINDS.includes(kind)) target[kind].push(...[...clause.matchAll(/\d+/g)].map((m) => m[0]));
      if ((kind === "rules" ? RULE_LIST : NUMBER_LIST).test(clause)) continue;
      out.problems.push(CHANGE_KINDS.includes(kind) ? `'${clause}' is not '${kind} ${kind === "rules" ? "BR-03, BR-11" : "4, 7"}'` : `'${clause}' is none of ${CHANGE_KINDS.join(", ")}`);
    }
  }
  return out;
}

/** core: the items one group of an `Approved change` row names are in the genome they belong to, as the build reads them. */
function checkChangeItems(items, text, where, r) {
  const [live, gone] = numberedEntries(sectionBody(text, "Workflow"));
  for (const n of [...items.changed, ...items.new]) {
    if (!live.has(n)) r.core(`Approved change names step ${n} of ${where}, which its Workflow ${gone.has(n) ? "withdraws" : "does not hold"}`);
  }
  for (const n of items.withdrawn) {
    if (!gone.has(n)) r.core(`Approved change withdraws step ${n} of ${where}, which its Workflow ${live.has(n) ? "still runs — write it 'N. Withdrawn: {why}.'" : "does not hold"}`);
  }
  const rules = definedRules(text);
  for (const id of items.rules) {
    if (!rules.has(id)) r.core(`Approved change names rule ${id} of ${where}, which its Business Rules do not define — write each rule the change adds or changes, with its ID`);
  }
  const [criteria, withdrawnCriteria] = numberedEntries(sectionBody(text, "Acceptance Criteria"));
  for (const n of items.criteria) {
    if (!criteria.has(n)) r.core(`Approved change names criterion ${n} of ${where}, which its Acceptance Criteria ${withdrawnCriteria.has(n) ? "withdraw" : "do not hold"} — name the live criteria the change adds or rewrites and those that check a changed step`);
  }
}

/**
 * A change genome's `Approved change` row is in its form (strict) and names only what its genomes hold (core): the build
 * builds the items it names and verifies the criteria it names. A process genome's row groups its components' items by
 * their numbers in the Components table (components: number → the genome holding the component: its own file, or the
 * process genome's); a component genome's names its own.
 */
function checkApprovedChange(change, text, r, components = null) {
  if (change === undefined) return;
  for (const problem of change.problems) {
    r.strict(`Approved change row: ${problem} — write it as \`<change request ID> (<SDD, pages folder or ticket path>): changed 4, 7; new 14; withdrawn 9; rules BR-03; criteria 5\`, a process genome's items in one \`component <n>: ….\` group per component`);
  }
  checkChangeItems(change.own, text, "this genome", r);
  if (components === null) {
    if (change.groups.size) r.strict("Approved change row: a component genome's row names its own items, in no 'component <n>:' group");
    return;
  }
  for (const [n, items] of change.groups) {
    const target = components.get(n);
    if (target === undefined) { r.core(`Approved change names component ${n}, which the Components table does not number`); continue; }
    if (!existsSync(target)) continue; // a linked genome missing on disk is a finding of its own
    try { checkChangeItems(items, read(target), `component ${n} (${baseName(target)})`, r); } catch (e) { if (!(e instanceof InputError)) throw e; }
  }
}

/** Whether a genome says that its Workflow holds the course only. */
const holdsCourseOnly = (text) => COURSE_ONLY.test(sectionBody(text, "Workflow").match(STEPS_LINE)?.[1] ?? "");
const isCourseTable = (header) => header.join("|") === COURSE_COLUMNS.join("|");

/** An extracted genome's step table: one row per Workflow step (core), reference-only cells (strict). In a change
 * genome (items: what its `Approved change` row names for this genome), a new step gets its row once it is built, and
 * a step the change withdraws keeps its row until then: the build removes its workflow through it. */
function checkStepsTable(text, r, withdrawn = false, items = undefined) {
  if (!sectionBody(text, "Source Map").trim()) return;
  const table = stepsTable(text);
  if (table === null) { if (!withdrawn) r.core("Source Map has no '### Steps' table pairing each Workflow step with its source objects"); return; }
  const [header, rows] = table;
  const course = isCourseTable(header) && holdsCourseOnly(text);
  if (!course && header.join("\u0000") !== STEPS_COLUMNS.join("\u0000")) r.strict(`step table columns are ${repr(header)}, expected Step, Source objects, Data sets, Captures, Notes`);
  const steps = workflowSteps(text);
  const added = new Set(items?.new), removed = new Set(items?.withdrawn);
  const keys = rows.map((row) => row[0]);
  const count = (k) => keys.filter((x) => x === k).length;
  for (const step of steps) {
    if (count(step) === 0 && added.has(step)) continue;
    if (count(step) !== 1) r.core(`step table: Workflow step ${step} has ${count(step)} rows, expected exactly one`);
  }
  for (const step of removed) {
    if (count(step) !== 1) r.core(`step table: step ${step}, which the Approved change withdraws, has ${count(step)} rows — keep its one row until the change is built: the build removes its workflow through it`);
  }
  const orphans = [...new Set(keys)].filter((k) => !steps.includes(k) && !removed.has(k)).sort((a, b) => a.length - b.length || (a < b ? -1 : a > b ? 1 : 0));
  for (const key of orphans) r.core(`step table: row '${key}' names no Workflow step — key a row by the step's number only`);
  for (let row of rows) {
    row = [...row, ...Array(Math.max(0, STEPS_COLUMNS.length - row.length)).fill("")];
    const [sources, prose] = references(row[1]);
    if (!sources.length) r.strict(`step table, step ${row[0]}: no source object`);
    if (course) {
      for (const part of prose) r.strict(`step table, step ${row[0]}: '${part.slice(0, 60)}' is not a reference — move it to Notes`);
      continue;
    }
    const [data, dataProse] = references(row[2]);
    for (const part of [...prose, ...dataProse]) r.strict(`step table, step ${row[0]}: '${part.slice(0, 60)}' is not a reference — move it to Notes`);
    if (!data.length && row[2].trim().toLowerCase() !== "none") r.strict(`step table, step ${row[0]}: Data sets is empty — write 'none' when no data set drives the step`);
    if (!/^\d+$/.test(row[3])) r.strict(`step table, step ${row[0]}: Captures '${row[3]}' is not a count`);
  }
}

// --- levels -------------------------------------------------------------------------------------

/** [link, component genome path, is a library, number] per row of a process genome's Components table. */
export function componentLinks(path, text) {
  const out = [];
  for (const row of tableRows(sectionBody(text, "Components"), "| #")) {
    const m = row.join(" | ").match(/\]\(([^)]+-genome\.md)\)/);
    if (m) out.push([m[1], resolvePath(dirname(path), m[1]), row.length > 2 && /\blibrary\b/i.test(row[2]), row[0]]);
  }
  return out;
}

/** strict: a case component (`uipath-maestro-case` in its skills table) beside a Case Management SDD — in its folder or the
 * one above, the SDD holding `### Case Metadata` (or the earlier `## Section 1: Case Definition`) — names that SDD as its build input, in
 * its Interface or its own `Designed in:` line. */
function checkCaseBuildInput(path, text, r) {
  if (!/uipath-maestro-case/.test(sectionBody(text, skillsSection(text)))) return;
  const here = dirname(resolvePath(path));
  const caseSdds = [here, dirname(here)].flatMap((dir) => {
    let names;
    try { names = readdirSync(dir); } catch { return []; }
    return names.filter((n) => /-sdd\.md$/i.test(n) && /^(?:## Section 1: Case Definition\b|### Case Metadata\s*$)/m.test(read(join(dir, n))));
  });
  if (!caseSdds.length) return;
  const named = sectionBody(text, "Interface") + (text.match(DESIGNED_IN)?.[0] ?? "");
  if (!caseSdds.some((n) => named.includes(n))) r.strict(`case component: Interface names no case SDD as its build input; name ${caseSdds[0]} (its path relative to the genome)`);
}

/** The steps of a Workflow: their floor and the numbers given twice (core), their names and the line that says where
 * they stand (strict). A withdrawn component keeps none, nor a criterion or a rule (core). */
function checkWorkflow(text, r, { withdrawn = false, library = false } = {}) {
  const workflow = sectionBody(text, "Workflow"), skills = skillsSection(text);
  const steps = (workflow.match(/^(?:\d+\.|[-*]) (?!Withdrawn:)\S/gm) ?? []).length; // top-level numbered or bulleted steps, none withdrawn
  for (const n of repeatedNumbers(workflow)) r.core(`workflow: step number ${n} is written twice — a number is one step's identity`);
  // a test component's steps are its cases and a library's its public workflows
  const exempt = library || /^\d+\. \*\*Test case:/m.test(workflow);
  const liveCriteria = lines(sectionBody(text, "Acceptance Criteria")).filter((l) => /^(?:[-*]|\d+\.) (?!Withdrawn:)\S/.test(l)).length;
  if (withdrawn) {
    if (steps) r.core(`${skills} is withdrawn and the Workflow keeps ${steps} steps: withdraw each in place, naming the step that now does its work`);
    if (liveCriteria) r.core(`${skills} is withdrawn and ${liveCriteria} acceptance criteria are not: withdraw each in place`);
    const [rules, tabled] = businessRules(text);
    const liveRules = rules.filter(([l]) => !/^[-*] Withdrawn:/.test(l)).length + tabled.size;
    if (liveRules) r.core(`${skills} is withdrawn and ${liveRules} business rules are not: withdraw each in place`);
  } else if (steps < CORE_FLOOR && !exempt) r.core(`workflow: ${steps} numbered steps, expected >= ${CORE_FLOOR}`);
  if ((workflow.match(/^\d+\. \*\*/gm) ?? []).length < steps) r.strict("workflow: steps not all in the '1. **Step name**' form");
  if (withdrawn || isEarlierLayout(text)) return;
  const stand = workflow.match(STEPS_LINE)?.[1].trim();
  if (stand === undefined) r.strict("workflow: no '**Steps:**' line — '**Steps:** in full', or '**Steps:** the course only; how each step is done stands in …'");
  else if (!STEPS_IN_FULL.test(stand) && !COURSE_ONLY.test(stand)) r.strict(`workflow: '**Steps:** ${stand}' is neither 'in full' nor 'the course only; how each step is done stands in …'`);
}

/** Configuration Questions holds something (core), a numbered list or the stub line (strict). */
function checkConfigurationQuestions(text, r) {
  const cq = sectionBody(text, "Configuration Questions");
  if (!cq.trim()) r.core("Configuration Questions section is empty");
  else if (!/^\d+\. /m.test(cq) && !cq.includes("no configuration needed")) r.strict("Configuration Questions: neither a numbered list of questions nor the stub line");
}

function checkComponent(path, a, partOf, shape = true, library = false, processEntries = null, changeItems = undefined) {
  const text = read(path);
  // a library is named so in its process genome's Components table, or in its own Transactional Shape stub
  library = library || /^Not transactional:[^\n]*\blibrar(y|ies)\b/i.test(sectionBody(text, "Transactional Shape").trim());
  const r = new Report(a.profile, a.shapeChecks === "gate", a.partNotes);
  const earlier = isEarlierLayout(text), skills = skillsSection(text);
  const withdrawn = withdrawnComponent(text);
  const standalone = !partOf && !text.includes("Part of:");
  const minCriteria = earlier ? MIN_CRITERIA_BY_COMPLEXITY[complexityOf(text)] ?? a.minCriteria ?? UNRATED_MIN_CRITERIA : a.minCriteria ?? CORE_FLOOR;
  const required = earlier ? EARLIER_COMPONENT_SECTIONS : requiredSections(GENOME_SECTIONS, !standalone);
  // a withdrawn component keeps every criterion withdrawn, so it has no floor
  checkCommon(path, text, "component", required, r, withdrawn ? 0 : minCriteria, withdrawn ? 0 : CORE_FLOOR);
  if (!earlier) checkLayout(text, GENOME_SECTIONS, !standalone, r);
  const pos = h2Positions(text);
  const bw = sectionPos(pos, "Build With"), wf = sectionPos(pos, "Workflow");
  if (bw !== null && wf !== null && bw > wf) r.core("Build With must precede Workflow");
  if (!withdrawn && !/uipath-[a-z-]+/.test(sectionBody(text, skills))) r.core(`${skills} names no skill`);
  checkCaseBuildInput(path, text, r);
  checkWorkflow(text, r, { withdrawn, library });
  checkConfigurationQuestions(text, r);
  checkOpenDecisions(text, r, processEntries);
  checkPlatformDependencies(path, text, "component", r);
  if (a.sourceMap.length) {
    const sm = sectionBody(text, "Source Map");
    if (!sm.trim()) r.core("missing or empty '## Source Map' section");
    for (const tok of a.sourceMap) if (!sm.includes(tok)) r.core(`Source Map does not mention '${tok}'`);
  }
  // what a change genome adds and withdraws: a standalone component's own row lists it, a component of a process its process genome's
  const change = approvedChange(text);
  checkStepsTable(text, r, withdrawn, standalone ? change?.own : changeItems);
  if (standalone) { checkSourceFramework(text, r); checkWrittenSdd(path, text, "component", r); checkApprovedChange(change, text, r); }
  else if (change !== undefined) r.strict("Approved change row in a component of a process: its items are a 'component <n>:' group of the process genome's row");
  if (partOf && !text.includes("Part of:")) r.strict("component inside a process genome lacks the 'Part of:' line");
  checkTransactional(text, "component", r, partOf);
  if (a.shape && shape) checkShapeAssertion(text, a.shape, a.flows, a.unit, r);
  for (const tok of a.expect) if (!text.toLowerCase().includes(tok.toLowerCase())) r.core(`expected token '${tok}' not found`);
  return r.errors.map((e) => `${baseName(path)}: ${e}`);
}

/** The numbers of the steps that a process genome in one file gives its library components, by their Steps cells. */
function librarySteps(text) {
  const [header, rows] = firstTable(sectionBody(text, "Components"));
  const at = header.findIndex((c) => c.toLowerCase() === "steps");
  const ranges = rows.filter((row) => /\blibrary\b/i.test(row[2] ?? "")).flatMap((row) => [...(row[at] ?? "").matchAll(/(\d+)(?:\s*[–-]\s*(\d+))?/g)]);
  return new Set(ranges.flatMap(([, from, to]) => Array.from({ length: Math.max(0, Number(to ?? from) - Number(from)) + 1 }, (_, i) => String(Number(from) + i))));
}

/** What a change's groups name of the components without a file of their own, with the process genome's own items. */
function itemsInFile(change, numbers) {
  const lists = [change.own, ...numbers.map((n) => change.groups.get(n)).filter(Boolean)];
  return Object.fromEntries(CHANGE_KINDS.map((kind) => [kind, lists.flatMap((items) => items[kind])]));
}

function checkProcess(path, a) {
  const text = read(path);
  const r = new Report(a.profile, a.shapeChecks === "gate", a.partNotes);
  const earlier = isEarlierLayout(text), pos = h2Positions(text), links = componentLinks(path, text);
  // one file holds every project's steps, unless the projects have files of their own
  const oneFile = !earlier && !links.length && (sectionPos(pos, "Workflow") !== null || sectionPos(pos, "Process Map") === null);
  const sections = layoutSections(!oneFile);
  // a process genome's criteria are end to end, so the earlier layout's floors by complexity are a component genome's alone
  checkCommon(path, text, "process", earlier ? EARLIER_PROCESS_SECTIONS : requiredSections(sections, false), r, CORE_FLOOR);
  if (!earlier) checkLayout(text, sections, false, r);
  const cp = sectionPos(pos, "Components"), pm = sectionPos(pos, "Process Map");
  if (earlier && cp !== null && pm !== null && cp > pm) r.core("Components must precede Process Map");
  const comp = sectionBody(text, "Components");
  // a component whose project is gone keeps its row, naming no skill
  const liveRows = lines(comp).filter((l) => l.startsWith("|") && l.includes("uipath-")).length;
  const withdrawnRows = tableRows(comp, "| #").filter((row) => /^Withdrawn: \S/.test((row[row.length - 1] ?? "").trim())).length;
  if (liveRows < 1 || liveRows + withdrawnRows < 2) r.core("Components table: fewer than 2 rows naming a skill");
  for (const s of a.skills) if (!new RegExp(`\\b${esc(s)}\\b`).test(comp)) r.core(`Components table lacks skill '${s}'`);
  for (const row of tableRows(comp, "| #")) {
    if (row.length > 2 && /\b(dispatcher|performer)\b/i.test(row[2])) r.strict(`Components: role word in the Type cell of '${row[1]}' — it reads the component type only`);
  }
  // a component whose project is gone: its row names no skill and ends `Withdrawn: …`, and its genome is withdrawn too
  for (const row of tableRows(comp, "| #")) {
    const rowWithdrawn = /^Withdrawn: \S/.test((row[row.length - 1] ?? "").trim());
    if (rowWithdrawn && row.some((c) => /uipath-[a-z-]+/.test(c))) r.strict(`Components: '${row[1]}' is withdrawn and still names a skill — write Skill '—'`);
    const link = row.join(" | ").match(/\]\(([^)]+-genome\.md)\)/)?.[1];
    const target = link && resolvePath(dirname(path), link);
    if (!target || !existsSync(target)) continue;
    const genomeWithdrawn = withdrawnComponent(read(target));
    if (rowWithdrawn && !genomeWithdrawn) r.strict(`Components: '${row[1]}' is withdrawn and its genome's ${skillsSection(read(target))} is not — write it as one 'Withdrawn:' line`);
    if (!rowWithdrawn && genomeWithdrawn) r.strict(`Components: the genome of '${row[1]}' is withdrawn and its row is not — end the row with 'Withdrawn: {where its work went}'`);
  }
  if (!links.length && !oneFile) r.core("Components table links no component genome");
  const own = tableRows(comp, "| #").filter((row) => !links.some(([, , , n]) => n === row[0])); // the components without a file of their own
  if (!earlier && links.length) for (const row of own) r.strict(`Components: '${row[1]}' links no file of its own and others do — every project of a genome has one, or none has`);
  const targets = links.map(([, t]) => posix(t).toLowerCase());
  const first = (i) => targets.indexOf(targets[i]) === i;
  for (const [link] of links.filter((_, i) => !first(i))) r.strict(`Components table links ${link} more than once`);
  // `<slug>-genome.md` sits beside its `<slug>-genome/` folder, never inside it — whatever the folder is spelled
  const slug = baseName(path).replace(/-genome\.md$/i, "");
  const home = dirname(resolvePath(path));
  const sameFolder = links.some(([, target]) => posix(dirname(target)).toLowerCase() === posix(home).toLowerCase());
  if (!oneFile && /-genome$/i.test(baseName(home)) && (sameFolder || baseName(home).toLowerCase() === `${slug}-genome`.toLowerCase())) {
    r.strict(`process genome sits inside its component folder ${baseName(home)}/; write it beside that folder`);
  }
  checkSourceFramework(text, r);
  checkWrittenSdd(path, text, "process", r);
  // the process genome's entries are named in its own text or in a component's (`process D3`)
  const namedByComponents = new Set();
  for (const [, target] of links) {
    if (!existsSync(target)) continue;
    try { for (const n of namedEntries(read(target), true)) namedByComponents.add(n); } catch (e) { if (!(e instanceof InputError)) throw e; }
  }
  checkOpenDecisions(text, r, null, namedByComponents, oneFile);
  checkPlatformDependencies(path, text, "process", r);
  const processEntries = openDecisions(text);
  const componentErrors = [];
  const change = approvedChange(text);
  if (oneFile) {
    checkWorkflow(text, r);
    checkConfigurationQuestions(text, r);
    checkCaseBuildInput(path, text, r);
    checkStepsTable(text, r, false, change && itemsInFile(change, own.map((row) => row[0])));
  }
  for (const [link, target, isLibrary, n] of links.filter((_, i) => first(i))) {
    if (!existsSync(target)) r.core(`linked component genome missing on disk: ${link}`);
    else {
      // one unreadable component file is one finding; the process genome and its other components are still checked
      try { componentErrors.push(...checkComponent(target, { ...a, expect: [], sourceMap: [] }, true, false, isLibrary, processEntries, change?.groups.get(n))); }
      catch (e) { if (!(e instanceof InputError)) throw e; r.core(e.message); }
    }
  }
  checkApprovedChange(change, text, r, new Map([...(earlier ? [] : own.map((row) => [row[0], path])), ...links.map(([, target, , n]) => [n, target])]));
  // two live components share at least one edge; one left beside a withdrawn one shares none. The template's layout may
  // have other tables under it, the fields of what several projects use
  const handoffs = sectionBody(text, "Handoffs");
  const edges = earlier ? Math.max(0, lines(handoffs).filter((l) => l.startsWith("|")).length - 2) : firstTable(handoffs)[1].length;
  if (!edges && liveRows >= 2) r.core(`Handoffs table: ${edges} rows, expected >= 1`);
  checkTransactional(text, "process", r);
  if (a.shape) checkShapeAssertion(text, a.shape, a.flows, a.unit, r);
  for (const tok of a.expect) if (!text.toLowerCase().includes(tok.toLowerCase())) r.core(`expected token '${tok}' not found`);
  return [...r.errors.map((e) => `${baseName(path)}: ${e}`), ...componentErrors];
}

/** [failures, notes] of every step table against the export's inventory. Ids are compared as text. Each genome is
 * [path, whether its steps are a library's: true, false or the Set of the steps that are]. */
export function checkExport(genomes, processes, recordsets) {
  const byId = new Map(processes.map((p) => [String(p.id), p]));
  const byName = new Map();
  for (const p of processes) {
    const key = p.name.toLowerCase();
    if (!byName.has(key)) byName.set(key, []);
    byName.get(key).push(p);
  }
  const data = new Map(recordsets.map((d) => [String(d.id), d]));
  const errors = [], notes = [], used = [];
  for (const [path, isLibrary] of genomes) {
    const table = existsSync(path) ? stepsTable(read(path)) : null;
    const inLibrary = (step) => (isLibrary instanceof Set ? isLibrary.has(step) : isLibrary);
    for (let row of table ? table[1] : []) {
      row = [...row, ...Array(Math.max(0, STEPS_COLUMNS.length - row.length)).fill("")];
      if (isCourseTable(table[0])) row[2] = "none"; // its third column is Notes
      const where = `${baseName(path)} step ${row[0]}`;
      const [sources] = references(row[1]);
      if (!sources.length) errors.push(`${where}: no source object`);
      for (const [name, ident] of sources) {
        const p = byId.get(ident ?? "");
        if (ident === null) errors.push(`${where}: \`${name}\` has no id — cite it as \`Name\` (id)`);
        else if (p === undefined) errors.push(`${where}: \`${name}\` (${ident}) is no process of the export${data.has(ident) ? " — it is a data set: move it to Data sets" : ""}`);
        else if (p.name.toLowerCase() !== name.toLowerCase()) errors.push(`${where}: id ${ident} is \`${p.name}\`, the row says \`${name}\``);
        else used.push([where, inLibrary(row[0]), p]);
      }
      for (const [name, ident] of references(row[2])[0]) {
        const d = data.get(ident ?? "");
        if (ident === null) errors.push(`${where}: data set \`${name}\` has no id — cite it as \`Name\` (id)`);
        else if (d === undefined) errors.push(`${where}: data set \`${name}\` (${ident}) is no data set of the export${byId.has(ident) ? " — it is a process: move it to Source objects" : ""}`);
        else if (d.drives === false) errors.push(`${where}: \`${name}\` (${ident}) drives nothing (a file the step writes, a URL) — name it in Notes`);
        else if (d.name.toLowerCase() !== name.toLowerCase() && !d.name.toLowerCase().endsWith(`::${name.toLowerCase()}`)) errors.push(`${where}: data set id ${ident} is \`${d.name}\`, the row says \`${name}\``);
      }
    }
  }
  // the built roots: every process a non-library step was built from, and what they call
  const roots = used.filter(([, lib]) => !lib).map(([, , p]) => String(p.id));
  const scope = new Set(roots.length ? roots : byId.keys());
  const frontier = [...scope];
  while (frontier.length) {
    for (const c of byId.get(frontier.pop())?.calls ?? []) {
      const callee = String(c.calleeId);
      if (!scope.has(callee)) { scope.add(callee); frontier.push(callee); }
    }
  }
  for (const [where, lib, p] of used) {
    if (lib && !scope.has(String(p.id))) {
      const twins = (byName.get(p.name.toLowerCase()) ?? []).map((q) => String(q.id)).filter((id) => scope.has(id));
      if (twins.length) errors.push(`${where}: \`${p.name}\` (${p.id}) is not reachable from the built roots; the copy they run is ${twins.join(", ")}`);
      else notes.push(`${where}: \`${p.name}\` (${p.id}) is a library workflow no built component calls`);
    }
  }
  return [errors, notes];
}

const baseName = (p) => posix(p).split("/").pop();

/** Files matching a path or a glob (`*`, `?`, `**`), absolute or relative to the working directory, sorted. */
function resolveGlob(pattern) {
  if (existsSync(pattern) || !/[*?[]/.test(pattern)) return existsSync(pattern) ? [pattern] : [];
  const toRe = (seg) => new RegExp(`^${seg.split("").map((c) => (c === "*" ? "[^/]*" : c === "?" ? "[^/]" : esc(c))).join("")}$`);
  const under = (base, name) => (!base || base.endsWith("/") ? base + name : `${base}/${name}`);
  const top = posix(pattern).match(/^(?:[A-Za-z]:)?\/*/)[0]; // `C:` alone is the drive's current folder, `C:/` its root
  let matches = [top];
  for (const seg of posix(pattern).slice(top.length).split("/").filter(Boolean)) {
    const next = [];
    for (const base of matches) {
      const dir = base || ".";
      if (seg === "**") {
        const walk = (d, rel) => {
          next.push(rel);
          for (const e of safeList(d)) if (e.isDirectory()) walk(join(d, e.name), under(rel, e.name));
        };
        walk(dir, base);
      } else if (/[*?]/.test(seg)) {
        const re = toRe(seg);
        for (const e of safeList(dir)) if (re.test(e.name)) next.push(under(base, e.name));
      } else next.push(under(base, seg));
    }
    matches = [...new Set(next)];
  }
  return matches.filter((m) => m && existsSync(m) && statSync(m).isFile()).sort();
}

function safeList(dir) {
  try { return readdirSync(dir, { withFileTypes: true }); } catch { return []; }
}

function checkTokens(paths, tokens, minimum, files) {
  const errors = [];
  if (files !== null && paths.length !== files) errors.push(`${paths.length} file(s) match, expected ${files}: ${paths.map(posix).join(", ") || "none"}`);
  const text = paths.map(read).join("\n");
  const missing = tokens.filter((t) => !text.includes(t));
  if (tokens.length && (tokens.length - missing.length) / tokens.length < minimum) {
    errors.push(`${tokens.length - missing.length}/${tokens.length} tokens found, expected >= ${Math.round(minimum * 100)}%; missing: ${missing.join(", ")}`);
  }
  return errors;
}

function loadInventory(path, what) {
  if (!existsSync(path)) throw new InputError(`${posix(path)}: the ${what} file does not exist`);
  let data;
  try { data = JSON.parse(decode(path)[1]); } catch (e) {
    if (e instanceof InputError) throw e;
    throw new InputError(`${posix(path)}: the ${what} is not valid JSON (${e.message})`);
  }
  if (!Array.isArray(data) || !data.every((x) => x && typeof x === "object" && "id" in x && "name" in x)) {
    throw new InputError(`${posix(path)}: the ${what} is a list of objects with 'id' and 'name' (regenerate it with the source guide's script)`);
  }
  return data;
}

const DESIGNED_IN = /^>\s*Designed in:\s*\[[^\]]*\]\((<[^>\n]+>|[^)]+)\)(?:[^\n]*?\bsdd-sha256\s+([0-9a-f]{64})\b)?/m;

// --- command line -------------------------------------------------------------------------------

const USAGE = "usage: check-genome.mjs {component,process,tokens} <genome> [options] | skills";
const HELP = `${USAGE}

  component|process <genome>  check a genome: [--profile core|strict] [--expect TOKEN ...] [--source-map TOKEN ...]
                              [--skills SKILL ...] [--shape transactional|stub] [--flows N] [--unit TOKEN ...]
                              [--shape-checks gate|advisory] [--min-criteria N]
                              [--processes <inventory.json> --recordsets <recordsets.json>] [--source-references] [--part]
  tokens <pattern>            --expect TOKEN ... [--min FRACTION] [--files N]
  skills                      JSON of the skill names a genome may cite

Options take '--flag value' or '--flag=value'. Exit 0 pass, 1 failures, 2 usage error.`;
const LIST = { "--expect": "expect", "--source-map": "sourceMap", "--skills": "skills", "--unit": "unit" };
const VALUE = {
  "--profile": ["profile", ["core", "strict"]], "--shape": ["shape", ["transactional", "stub"]],
  "--shape-checks": ["shapeChecks", ["gate", "advisory"]], "--flows": ["flows", "int"],
  "--min-criteria": ["minCriteria", "int"], "--min": ["min", "float"], "--files": ["files", "int"],
  "--processes": ["processes", "str"], "--recordsets": ["recordsets", "str"],
};

class UsageError extends Error {}

function parse(argv) {
  const a = { ...DEFAULTS, expect: [], sourceMap: [], skills: [], unit: [] };
  const positional = [];
  for (let i = 0; i < argv.length; i++) {
    let arg = argv[i], inline = null;
    const eq = arg.startsWith("--") ? arg.indexOf("=") : -1;
    if (eq > 2) [arg, inline] = [arg.slice(0, eq), arg.slice(eq + 1)];
    if (arg in LIST) {
      if (inline !== null) a[LIST[arg]].push(inline);
      else while (i + 1 < argv.length && !argv[i + 1].startsWith("-")) a[LIST[arg]].push(argv[++i]);
      if (!a[LIST[arg]].length) throw new UsageError(`argument ${arg}: expected at least one argument`);
    } else if (arg in VALUE) {
      const [key, kind] = VALUE[arg];
      if (inline === null && i + 1 >= argv.length) throw new UsageError(`argument ${arg}: expected one argument`);
      const value = inline ?? argv[++i];
      if (Array.isArray(kind) && !kind.includes(value)) throw new UsageError(`argument ${arg}: invalid choice: '${value}' (choose from ${kind.join(", ")})`);
      let number = null;
      if (kind === "int") {
        if (!/^[+-]?\d+$/.test(value.trim())) throw new UsageError(`argument ${arg}: invalid int value: '${value}'`);
        number = Number.parseInt(value, 10);
      } else if (kind === "float") {
        number = value.trim() === "" ? Number.NaN : Number(value);
        if (!Number.isFinite(number)) throw new UsageError(`argument ${arg}: invalid float value: '${value}'`);
      }
      a[key] = number ?? value;
    } else if (arg === "--source-references" && inline === null) {
      a.sourceReferences = true;
    } else if (arg === "--part" && inline === null) {
      a.partNotes = [];
    } else if (inline !== null) {
      throw new UsageError(`unrecognized arguments: ${argv[i]}`);
    } else if (arg.startsWith("-") && arg.length > 1) {
      throw new UsageError(`unrecognized arguments: ${arg}`);
    } else positional.push(arg);
  }
  if (positional.length !== 2) throw new UsageError("the following arguments are required: level, genome");
  if (!["component", "process", "tokens"].includes(positional[0])) throw new UsageError(`argument level: invalid choice: '${positional[0]}' (choose from component, process, tokens, skills)`);
  if (Boolean(a.processes) !== Boolean(a.recordsets)) throw new UsageError("--processes and --recordsets go together");
  [a.level, a.genome] = positional;
  return a;
}

export function main(argv = process.argv.slice(2), out = (s) => process.stdout.write(`${s}\n`)) {
  try {
    return run(argv, out);
  } catch (e) {
    if (!(e instanceof InputError)) throw e;
    out(`FAIL: ${e.message}`);
    return 1;
  }
}

function run(argv, out) {
  if (argv.includes("-h") || argv.includes("--help")) {
    out(HELP);
    return 0;
  }
  if (argv[0] === "skills") {
    out(JSON.stringify({ build: [...VALID_SKILLS].sort(), operate: [...OPERATE_SKILLS].sort() }, null, 2));
    return 0;
  }
  let a;
  try {
    a = parse(argv);
  } catch (e) {
    if (!(e instanceof UsageError)) throw e;
    process.stderr.write(`${USAGE}\ncheck-genome.mjs: error: ${e.message}\n`);
    return 2;
  }
  const paths = resolveGlob(a.genome);
  let errors, notes = [];
  if (a.level === "tokens") {
    errors = [...(paths.length ? [] : [`no file matches ${a.genome}`]), ...checkTokens(paths, a.expect, a.min, a.files)];
  } else if (paths.length !== 1) {
    errors = [`expected exactly one file matching ${a.genome}, found ${paths.length}: ${paths.map(posix).join(", ") || "none"}`];
  } else {
    errors = a.level === "component" ? checkComponent(paths[0], a, false) : checkProcess(paths[0], a);
    if (a.processes) {
      const linked = a.level === "process" ? componentLinks(paths[0], read(paths[0])).map(([, target, lib]) => [target, lib]) : [];
      const genomes = linked.length ? linked : [[paths[0], a.level === "process" && librarySteps(read(paths[0]))]];
      const [exportErrors, exportNotes] = checkExport(genomes, loadInventory(a.processes, "process inventory"), loadInventory(a.recordsets, "recordset list"));
      errors.push(...exportErrors);
      notes = exportNotes;
    }
    notes.push(...(a.partNotes ?? []));
  }
  if (!a.sourceReferences) for (const file of referring) errors.push(`${file}: holds references to its source reading ({@…}); source-reading.mjs close removes them`);
  for (const e of errors) out(`FAIL: ${e}`);
  for (const n of notes) out(`NOTE: ${n}`);
  if (!errors.length) out(`OK (${a.level !== "tokens" ? a.profile : "tokens"}): ${paths.map(posix).join(", ")}`);
  if (!errors.length && a.profile === "strict" && a.level !== "tokens") {
    const files = [paths[0], ...(a.level === "process" ? componentLinks(paths[0], read(paths[0])).map(([, target]) => target) : [])];
    const open = files.map((file) => [file, openQuestions(read(file))]).filter(([, list]) => list.length);
    const isUnapproved = /^not yet\b/i.test(statusRows(read(paths[0])).get("approved") ?? "");
    out(open.length ? `Not ready to build, open questions:\n${open.map(([file, list]) => `  ${baseName(file)}: ${list.join(", ")}`).join("\n")}` : a.level === "component" && /^>\s*Part of:/m.test(read(paths[0])) ? partVerdict(read(paths[0])) : isUnapproved ? "No open question; the user's approval is still to come." : "Ready to build: no open question.");
    const looked = files.reduce((n, file) => n + checkedAtBuild(read(file)), 0);
    if (looked) out(`The build checks ${looked} ${looked === 1 ? "reading" : "readings"} against the application.`);
  }
  return errors.length ? 1 : 0;
}

// Node names the module by its real path, the command line by the link the skill folder can be installed as
const entry = (() => { try { return pathToFileURL(realpathSync(process.argv[1])).href; } catch { return ""; } })();
if (import.meta.url === entry) process.exitCode = main();
