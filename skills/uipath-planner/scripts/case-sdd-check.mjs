#!/usr/bin/env node
// Mechanical check of a written Case Management SDD (assets/templates/case-sdd-template.md), run before the
// Conformance Checklist walk (references/design/sdd-writing-guide.md Step 4 item 8) and after a draft finalization
// (references/design/case-sdd-conformance-guide.md, FINALIZING a draft).
//
// Usage: node case-sdd-check.mjs <NAME>.md          a final SDD, or one written without a draft
//        node case-sdd-check.mjs --draft <NAME>.draft.md   a draft: the title, the stage and variable headings and one block per stage only
// A final SDD is on the template's twelve chapters (`## 1. Solution Overview` … `## 12. Next Steps`, in order); a draft
// may still be on the earlier `## Section 1: Case Definition` … `## Section 4: Integrations` layout.
// Exit 0 and "OK" when: the first line is `# SDD — <Case Name>`; the template's required headings exist; every
// stage block holds **Type:**, **Design Rationale:**, Entry and Exit Conditions and a Tasks table; every task block
// holds **Type:**, **Activation Mode:**, **Design Rationale:**, **Entry Condition:** and **Task envelope**; every
// **Type:** is `Stage` or one of the 17 task types, written bare; **Stage Kind:** is primary or secondary; no stage,
// task or SLA title holds a ':'; every § SLA Response Map row follows the template's cell rules and closes both ways
// with the SDD's `sla-status-change(...)` rows; § Personas has the template's six cells, Scope Case or Stages and only the
// template's permission keys; an action task's **HITL Implementation:** is `Action App: <title>`, never another task's;
// a task's Activation Mode is the same in its Tasks table row and its block; every value a condition compares a
// Case Variable with is one its Default, a button, an Outputs row or a row of the decision table a business-rule task
// runs writes; every decision table row can match (no FIRST row sits below a row that covers it) and no UNIQUE row
// overlaps another; every decision table output is read; an external Case Identifier
// is never filled from a trigger's own event id. Exit 1 with one FAIL line per defect.
import { existsSync, readFileSync } from "node:fs";

const TASK_TYPES = new Set([
  "action", "agent", "rpa", "process", "api-workflow", "function", "business-rule", "execute-connector-activity",
  "wait-for-connector", "wait-for-timer", "case-management", "http-request", "flow-process", "external-agent",
  "external-workflow", "document-extraction", "script",
]);
const MEANT = { "connector-activity": "execute-connector-activity", "connector-trigger": "wait-for-connector", "wait-for-event": "wait-for-connector" };
const CHAPTERS = [
  "## 1. Solution Overview", "## 2. Design Decisions", "## 3. Solution Flow", "## 4. Business Rules", "## 5. Data",
  "## 6. People and Human Tasks", "## 7. Systems and Integrations", "## 8. Exceptions and Error Handling",
  "## 9. Running the Solution", "## 10. Testing and Acceptance", "## 11. Build Specification", "## 12. Next Steps",
];
const HEADINGS = [
  "## Table of Contents", ...CHAPTERS, "### Case Metadata", "### Case Triggers", "### Case Exit Conditions",
  "### Case Variables", "### Personas", "### Process App Views",
];
const EARLIER = ["## Section 1: Case Definition", "## Section 2: Stages & Tasks"];
const STAGE_MARKERS = ["**Type:**", "**Design Rationale:**", "#### Stage Entry Conditions", "#### Stage Exit Conditions", "#### Tasks"];
const TASK_MARKERS = ["**Type:**", "**Activation Mode:**", "**Design Rationale:**", "**Entry Condition:**", "**Task envelope**"];
const PROC = ["Process / Agent / RPA / API Workflow Task Detail", "**Resolved Resource:**"];
const CONN = ["Connector Task Detail", "**Connector:**", "**Resolved Resource:**"];
const DETAIL = {
  action: ["Action Task Detail", "**HITL Implementation:**"],
  "wait-for-connector": ["Connector Task Detail", "**Connector:**", "**Trigger / Event:**"],
  "execute-connector-activity": CONN, "external-agent": CONN, "external-workflow": CONN,
  "wait-for-timer": ["Timer Task Detail", "**Timer Configuration:**", "**Duration:**", "**Timer:**"],
  "case-management": ["Child Case Task Detail", "**Child Case:**"],
  "http-request": ["HTTP Request Task Detail", "**Method:**", "**URL:**"],
  script: ["Script Task Detail", "```js", "```javascript"],
  "document-extraction": ["Document Extraction Task Detail", "**IXP Deployment:**", "**Model Name:**"],
  process: PROC, agent: PROC, rpa: PROC, "api-workflow": PROC, function: PROC, "business-rule": PROC, "flow-process": PROC,
};
// legal rules per gate (the case schema's rule types)
const GATE = {
  "stage-entry": ["case-entered", "selected-stage-completed", "selected-stage-exited", "wait-for-connector", "user-selected-stage", "sla-status-change", "api-event"],
  "task-entry": ["current-stage-entered", "selected-tasks-completed", "wait-for-connector", "adhoc", "runs-sequentially", "sla-status-change", "api-event"],
  "stage-complete": ["required-tasks-completed", "wait-for-connector", "api-event"],
  "stage-exit": ["selected-tasks-completed", "wait-for-connector", "api-event"],
  "case-complete": ["required-stages-completed", "wait-for-connector", "api-event"],
  "case-exit": ["selected-stage-completed", "selected-stage-exited", "wait-for-connector", "api-event"],
};
const RESPONSES = new Set(["notify-only", "start-task", "enter-stage", "exit-stage", "exit-case"]);
const STAGE = /^###\s+(Stage\s+\d+|Secondary Stage|Exception Stage):\s*(.*?)\s*$/gm;
const TASK = /^#####\s+Task\s+S?\d+\.\d+:\s*(.+?)\s*$/gm;
const strip = (name) => name.replace(/_\([^)]*\)_\s*$/, "").replace(/\s*\([^)]*\)\s*$/, "").trim();
const dash = (c) => ["", "-", "—", "–", "n/a", "na"].includes(c.trim().replace(/^[`*]+|[`*]+$/g, "").toLowerCase());
const cellsOf = (line) => line.trim().replace(/^\||\|$/g, "").split("|").map((c) => c.trim().replace(/^[`*]+|[`*]+$/g, ""));

const draftMode = process.argv.includes("--draft");
const path = process.argv.slice(2).find((a) => a !== "--draft");
if (!path) { console.error("usage: node case-sdd-check.mjs [--draft] <NAME>.md"); process.exit(2); }
if (!existsSync(path)) { console.log(`FAIL: ${path} not found`); process.exit(1); }
const text = readFileSync(path, "utf8").replace(/\r/g, "");
const fails = [];
const at = (h) => text.search(new RegExp(`^${h.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}\\s*$`, "m"));
const has = (h) => at(h) >= 0;
const earlier = EARLIER.some(has);
// a chapter ends at the next '## ' heading, or at the end of the document
const chapterEnd = (from) => {
  const nl = text.indexOf("\n", from);
  const m = nl < 0 ? null : /^## /m.exec(text.slice(nl + 1));
  return m ? nl + 1 + m.index : text.length;
};
// a stage block ends at the next heading of level 1-3: the next stage, or the section after the last one
const blockEnd = (from) => {
  const nl = text.indexOf("\n", from);
  const m = nl < 0 ? null : /^#{1,3} /m.exec(text.slice(nl + 1));
  return m ? nl + 1 + m.index : text.length;
};

if (!/^# SDD — \S/.test(text.trimStart())) fails.push("first line is not '# SDD — <Case Name>'");
if (draftMode) {
  // a draft carries less detail per block, never fewer blocks: the template's sections and one heading per stage
  const want = earlier ? [...EARLIER, "### Case Variables"] : ["## 1. Solution Overview", "## 3. Solution Flow", "### Case Variables"];
  for (const h of want) if (!has(h)) fails.push(`missing heading '${h}'`);
  const n = [...text.matchAll(STAGE)].length;
  if (!n) fails.push("no '### Stage <N>: <Name>' block — each primary stage is its own block, each lane a '### Secondary Stage: <Name>' block");
  if (/^###\s+\d+\.\s/m.test(text)) fails.push("a stage heading reads '### <N>. <Name>' — write '### Stage <N>: <Name>'");
  if (fails.length) { for (const f of fails) console.log(`FAIL: ${f}`); process.exit(1); }
  console.log(`OK (draft): ${n} stage blocks on the template's sections`);
  process.exit(0);
}
if (earlier) fails.push("the SDD is on the earlier '## Section N:' layout — move each section, whole, under the template's twelve chapters (case-sdd-template.md)");
for (const h of HEADINGS) if (!has(h)) fails.push(`missing heading '${h}'`);
const order = CHAPTERS.map(at);
if (order.every((p) => p >= 0) && order.some((p, i) => i && p < order[i - 1])) fails.push(`the chapters are out of order — write them as the template does: ${CHAPTERS.map((c) => c.slice(3)).join(", ")}`);
const FAMILIES = ["Integration Service Connectors", "API Workflows", "Agents", "Processes & RPA", "Business Rules", "Child Cases", "External Agents"];
// the family search and the `> None.` fallback read §7 alone: document-wide, a family
// heading or a `> None.` anywhere else in the SDD answers for §7 and the check passes empty
const integrations = at("## 7. Systems and Integrations");
if (integrations >= 0) {
  const section = text.slice(integrations, chapterEnd(integrations));
  const inSection = (h) => new RegExp(`^${h.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}\\s*$`, "m").test(section);
  if (!FAMILIES.some((f) => inSection(`### ${f}`)) && !section.includes("> None.")) {
    fails.push(`§7 has none of its family headings (${FAMILIES.map((f) => `### ${f}`).join(", ")}) and no '> None.'`);
  }
}

// stage and task blocks
const stages = [...text.matchAll(STAGE)];
if (!stages.length) fails.push("no '### Stage <N>:' or '### Secondary Stage:' block");
stages.forEach((s) => {
  const block = text.slice(s.index, blockEnd(s.index));
  const name = strip(s[2]);
  if (name.includes(":")) fails.push(`stage name '${name}' holds a ':'`);
  for (const m of STAGE_MARKERS) if (!block.includes(m)) fails.push(`stage '${name}': missing ${m}`);
  const tasks = [...block.matchAll(TASK)];
  if (!tasks.length) fails.push(`stage '${name}': no '##### Task <S>.<T>: <Name>' block`);
  tasks.forEach((t, j) => {
    const tb = block.slice(t.index, j + 1 < tasks.length ? tasks[j + 1].index : block.length);
    const tn = strip(t[1]);
    if (tn.includes(":")) fails.push(`task name '${tn}' holds a ':'`);
    for (const m of TASK_MARKERS) if (!tb.includes(m)) fails.push(`task '${tn}': missing ${m}`);
    const ty = tb.match(/^\*\*Type:\*\*\s*`?([a-z-]+)/m)?.[1];
    const detail = ty && DETAIL[ty];
    if (detail && !detail.some((m) => tb.includes(m))) fails.push(`task '${tn}': a ${ty} task needs its type detail block — '###### ${detail[0]}' (case-sdd-task-details-template.md), six hashes: a shorter heading splits the task block`);
  });
});

// an action task whose Tasks row names a persona is that persona's work: its Recipient is never `—`
const personas = new Set((text.match(/^### Personas\s*\n([\s\S]*?)(?=^#{2,3} )/m)?.[1] ?? "").split("\n")
  .filter((l) => /^\|/.test(l) && !/^\|\s*-/.test(l)).slice(1).map((l) => l.split("|")[1].trim().replace(/`/g, "")).filter(Boolean));
const personaOf = new Map();
for (const table of text.match(/^\|[^\n]*\bTask Name\b[^\n]*\bPersona\b[^\n]*\|\n(?:\|[^\n]*\|\n?)+/gm) ?? []) {
  const rows = table.trim().split("\n").map((r) => r.split("|").slice(1, -1).map((c) => c.trim()));
  const ni = rows[0].indexOf("Task Name"), pi = rows[0].indexOf("Persona");
  for (const r of rows.slice(2)) if (r[ni] && r[pi]) personaOf.set(strip(r[ni].replace(/`/g, "")), r[pi].replace(/`/g, ""));
}
for (const b of text.split(/^(?=#{3,5} )/m)) {
  const t = b.split("\n")[0].match(/^#####\s+Task\s+S?\d+\.\d+:\s*(.+?)\s*$/);
  if (!t || !/^\*\*Type:\*\*\s*action\b/m.test(b)) continue;
  const p = personaOf.get(strip(t[1]));
  const rc = b.match(/^\*\*Recipient:\*\*\s*(.*?)\s*$/m);
  if (p && personas.has(p) && rc && dash(rc[1])) fails.push(`task '${strip(t[1])}': Persona ${p}, Recipient — (write **Recipient:** Role:${p})`);
}

// § Personas: the template's six columns, Scope Case or Stages, Permissions from the template's key set
{
  const KEYS = new Set(["View", "Create", "Edit", "Close", "Reopen", "Assign", "ManageSLA", "RunAdhocTasks", "SelectStage",
    "ViewSummary", "LogsView", "TasksView", "TasksCreate", "TasksEdit", "TasksDelete", "TaskAssignmentView",
    "TaskAssignmentCreate", "TaskAssignmentEdit", "TaskAssignmentDelete", "TaskSelfAssignmentCreate",
    "TaskSelfAssignmentEdit", "TaskSelfAssignmentDelete"]);
  const STAGE_KEYS = new Set(["View", "Assign", "ManageSLA", "RunAdhocTasks"]);
  const block = text.match(/^### Personas\s*\n([\s\S]*?)(?=^#{2,3} |(?![\s\S]))/m)?.[1] ?? "";
  const lines = block.split("\n").map((l) => l.trim()).filter((l) => l.startsWith("|") && !/^\|[\s|:-]+\|$/.test(l));
  const want = "| Persona | Scope | Stages | Permissions | Description | Notes |";
  if (lines.length && lines[0].replace(/\s+/g, " ") !== want) {
    fails.push(`Personas header is '${lines[0]}' — write the template's '${want}' and re-render every row into its six cells`);
  } else {
    for (const l of lines.slice(1)) {
      const c = l.replace(/^\||\|$/g, "").split("|").map((x) => x.trim());
      const who = c[0]?.replace(/`/g, "") || "?";
      if (c.length !== 6) { fails.push(`persona '${who}': ${c.length} cells, the header 6`); continue; }
      if (c[0].startsWith("<")) continue; // the template's own placeholder row
      if (c[1] !== "Case" && c[1] !== "Stages") fails.push(`persona '${who}': Scope '${c[1]}' — write Case (every stage, Stages —) or Stages`);
      const bad = c[3].split(",").map((k) => k.trim()).filter((k) => k && !dash(k) && !KEYS.has(k));
      if (bad.length) fails.push(`persona '${who}': Permissions ${bad.join(", ")} not a template permission key — task work comes from each task's Recipient, so drop it (Reassign → Assign) and keep the prose in Notes`);
      const wide = c[1] === "Stages" ? c[3].split(",").map((k) => k.trim()).filter((k) => KEYS.has(k) && !STAGE_KEYS.has(k)) : [];
      if (wide.length) fails.push(`persona '${who}': a Stages persona holds only View, Assign, ManageSLA, RunAdhocTasks — not ${wide.join(", ")}`);
    }
  }
}

// action tasks: the HITL cell is `Action App: <title>` and the title is never another task's
{
  const blocks = text.split(/^(?=#{3,5} )/m)
    .map((b) => ({ b, h: b.split("\n")[0].match(/^#####\s+Task\s+S?\d+\.\d+:\s*(.+?)\s*$/) }))
    .filter((x) => x.h)
    .map(({ b, h }) => ({ b, name: strip(h[1]), id: h[1].match(/\(`?(t\d+)`?\)/)?.[1] }));
  const names = new Set(blocks.map((x) => x.name));
  for (const { b, name, id } of blocks) {
    const cell = b.match(/^\*\*HITL Implementation:\*\*\s*(.*?)\s*$/m)?.[1];
    if (cell == null) continue;
    if (!/^Action App:/.test(cell)) { fails.push(`task '${name}': **HITL Implementation:** ${cell} — the only form is 'Action App: <title>', the title of the app this task's persona uses`); continue; }
    const title = cell.replace(/^Action App:\s*/, "");
    const ids = [...title.matchAll(/\(`?(t\d+)`?\)/g)].map((m) => m[1]).filter((x) => x !== id);
    const other = strip(title.replace(/\s+Action App\s*$/i, "").replace(/\s*\(`?t\d+`?\)/g, ""));
    if (ids.length || (other !== name && names.has(other))) {
      fails.push(`task '${name}': **HITL Implementation:** names another task's Action App (${title}) — write the title of the app this task's persona uses, or 'Action App: ${name}'`);
    }
  }
}

// Activation Mode: a Tasks table cell and its task block's **Activation Mode:** line say the same literal
{
  const modeOf = new Map();
  for (const table of text.match(/^\|[^\n]*\bTask Name\b[^\n]*\bActivation Mode\b[^\n]*\|\n(?:\|[^\n]*\|\n?)+/gm) ?? []) {
    const rows = table.trim().split("\n").map((r) => r.split("|").slice(1, -1).map((c) => c.trim().replace(/`/g, "")));
    const ni = rows[0].indexOf("Task Name"), ai = rows[0].indexOf("Activation Mode");
    for (const r of rows.slice(2)) if (r[ni] && r[ai]) modeOf.set(strip(r[ni]), r[ai]);
  }
  for (const b of text.split(/^(?=#{3,5} )/m)) {
    const t = b.split("\n")[0].match(/^#####\s+Task\s+S?\d+\.\d+:\s*(.+?)\s*$/);
    const m = t && b.match(/^\*\*Activation Mode:\*\*\s*`?([^`\s]+)/m);
    if (!m) continue;
    const row = modeOf.get(strip(t[1]));
    const lit = (s) => s.toLowerCase().match(/[a-z-]+/)?.[0] ?? "";
    if (row && lit(row) !== lit(m[1])) fails.push(`task '${strip(t[1])}': Tasks table Activation Mode '${row}', task block '${m[1]}' — one literal in both (a task that starts after another is never parallel)`);
  }
}

// **Type:** values: written bare, no backticks or prose — the build reads the token as written
for (const [, t] of text.matchAll(/^\*\*Type:\*\*\s*(\S+)/gm)) {
  if (t === "Stage" || t === "ExceptionStage" || TASK_TYPES.has(t)) continue;
  const key = t.replace(/[`*]/g, "").toLowerCase().replace(/[\s_]+/g, "-");
  const meant = MEANT[key] ?? (TASK_TYPES.has(key) || key === "stage" ? key : null);
  fails.push(`**Type:** ${t} is not 'Stage' or one of the ${TASK_TYPES.size} task types${meant ? ` — write it bare: **Type:** ${meant === "stage" ? "Stage" : meant}` : " (a secondary stage is **Type:** Stage with **Stage Kind:** secondary)"}`);
}
for (const [, k] of text.matchAll(/^\*\*Stage Kind:\*\*\s*(\S+)/gm)) {
  if (k !== "primary" && k !== "secondary") fails.push(`**Stage Kind:** ${k} — write primary or secondary, bare`);
}
for (const [, title] of text.matchAll(/^\|\s*SLA Title\s*\|\s*([^|]*)\|/gim)) {
  const v = strip(title);
  if (!v || dash(v)) fails.push("an SLA Title cell is empty");
  else if (v.includes(":")) fails.push(`SLA title '${v}' holds a ':'`);
}

// § SLA Response Map
const mapAt = text.search(/^#{2,4}\s+.*SLA Response Map/m);
const calls = [];
for (const line of text.split("\n")) {
  const c = line.match(/sla-status-change\s*\(([^)]*)\)/i);
  if (!c || !line.trim().startsWith("|")) continue;
  const cells = cellsOf(line);
  const yn = [...cells].reverse().find((x) => /^(yes|no)$/i.test(x)) ?? "";
  calls.push({ args: c[1].trim(), interrupting: yn.toLowerCase() });
}
const rows = [];
if (mapAt >= 0) {
  let header = null;
  for (const line of text.slice(mapAt).split("\n").slice(1)) {
    const s = line.trim();
    if (/^#{2,4}\s+\S/.test(s)) break;
    if (!s.startsWith("|") || /^\|[\s|:-]+\|$/.test(s)) continue;
    const cells = cellsOf(s);
    if (!header) {
      header = cells.map((c) => c.toLowerCase());
      const want = ["scope", "sla", "status", "response", "target", "interrupting", "rationale"];
      if (header.join("|") !== want.join("|")) {
        fails.push(`SLA Response Map header is '| ${cells.join(" | ")} |' — write the template's '| Scope | SLA | Status | Response | Target | Interrupting | Rationale |'`);
        break;
      }
      continue;
    }
    if (cells.length !== header.length) { fails.push(`SLA Response Map row '${cells.slice(0, 3).join(" / ")}' has ${cells.length} cells, its header ${header.length}`); continue; }
    const row = Object.fromEntries(header.map((h, i) => [h, cells[i]]));
    if ((row.response ?? "").includes("<")) continue; // the template's own placeholder row
    rows.push(row);
  }
} else if (calls.length || /^#### Stage SLA\s*$/m.test(text) || /^\|\s*Case-Level SLA\s*\|\s*\d/im.test(text)) {
  fails.push("an SLA exists and the SDD has no '### SLA Response Map' table");
}
for (const r of rows) {
  const label = `${r.scope} / ${r.sla} / ${r.status}`;
  const resp = (r.response ?? "").toLowerCase();
  if ([r.sla, r.status, r.response].every((c) => dash(c ?? ""))) {
    fails.push(`SLA Response Map row '${label}': a scope with no SLA gets no row — delete it`);
    continue;
  }
  if (!RESPONSES.has(resp)) { fails.push(`SLA Response Map row '${label}': Response '${r.response}' is not one of ${[...RESPONSES].join(", ")}`); continue; }
  if (!/^(at-risk|breached)$/i.test(r.status ?? "")) fails.push(`SLA Response Map row '${label}': Status is At-Risk or Breached`);
  if (resp === "notify-only") {
    if (!dash(r.target ?? "")) fails.push(`SLA Response Map row '${label}': notify-only takes Target — (who is notified goes in the SLA block's Notify: cell)`);
    if (!dash(r.interrupting ?? "")) fails.push(`SLA Response Map row '${label}': notify-only takes Interrupting —`);
    continue;
  }
  if (dash(r.target ?? "")) fails.push(`SLA Response Map row '${label}': ${resp} names its Target`);
  if (resp === "start-task") {
    if (!dash(r.interrupting ?? "")) fails.push(`SLA Response Map row '${label}': start-task takes Interrupting — (it is the task's own task-entry row, which interrupts nothing; No would mean stage re-entry)`);
  } else if (!/^(yes|no)$/i.test(r.interrupting ?? "")) {
    fails.push(`SLA Response Map row '${label}': ${resp} takes Interrupting Yes or No`);
  }
}
const graph = rows.filter((r) => /^(start-task|enter-stage)$/i.test(r.response ?? ""));
if (graph.length && !calls.length) fails.push(`${graph.length} start-task / enter-stage SLA Response Map row(s) and no sla-status-change(...) entry row in the SDD`);
for (const { args, interrupting } of calls) {
  const [target = "", title = ""] = args.split(",").map((p) => p.trim().replace(/^["']|["']$/g, ""));
  const titled = graph.filter((r) => (r.sla ?? "").trim() === title);
  if (!titled.length) { fails.push(`sla-status-change(${args}): no start-task / enter-stage SLA Response Map row has SLA '${title}'`); continue; }
  const scoped = titled.filter((r) => {
    const sc = strip((r.scope ?? "").replace(/`/g, "")).toLowerCase();
    return target.toLowerCase() === "root" ? /^case(\s*:\s*(root|case))?$/.test(sc) : sc.replace(/^stage\s*:\s*/, "") === target.toLowerCase() && sc.startsWith("stage");
  });
  if (!scoped.length) { fails.push(`sla-status-change(${args}): the map rows for '${title}' are scoped ${titled.map((r) => r.scope).join(", ")} — scope the row to the call's target (root → case, a stage → stage: <name>)`); continue; }
  if (!interrupting) {
    if (scoped.some((r) => /^enter-stage$/i.test(r.response))) fails.push(`the Stage Entry Conditions row for sla-status-change(${args}) has no Yes/No Interrupting cell`);
    continue;
  }
  const declared = scoped.map((r) => (r.interrupting ?? "").toLowerCase());
  if (!declared.includes(interrupting)) fails.push(`sla-status-change(${args}): the entry row says Interrupting ${interrupting}, the SLA Response Map ${declared.join("/")}`);
}

// SLA durations and Variable SLA Rules rows: a conditional row carries its expression (and, on a stage, a title)
{
  let mode = null, titles = new Set();
  const duration = (n, unit, at) => {
    const c = Number(n);
    if (Number.isNaN(c)) return;
    if (c <= 0) fails.push(`${at}: an SLA count is positive`);
    if (unit.trim().toLowerCase() === "min" && (c < 15 || c > 1000)) fails.push(`${at}: an SLA in minutes lies within 15–1000`);
  };
  text.split("\n").forEach((line, i) => {
    const s = line.trim(), at = `line ${i + 1}`;
    if (s === "#### Stage SLA") { mode = "stage-sla"; return; }
    if (s === "### Variable SLA Rules") { mode = "var"; titles = new Set(); return; }
    if (s === "##### Stage Variable SLA Rules") { mode = "stage-var"; titles = new Set(); return; }
    if (s.startsWith("#")) { mode = null; return; }
    const cs = s.match(/^\|\s*Case-Level SLA\s*\|\s*([0-9]+(?:\.[0-9]+)?)\s+([A-Za-z]+)/i);
    if (cs) duration(cs[1], cs[2], at);
    if (!s.startsWith("|")) return;
    const c = s.replace(/^\||\|$/g, "").split("|").map((x) => x.trim());
    if (mode === "stage-sla" && c.length >= 2 && /^\d+(\.\d+)?$/.test(c[0])) duration(c[0], c[1], at);
    if ((mode === "var" || mode === "stage-var") && c.length >= 3 && /^\d+(\.\d+)?$/.test(c[1])) {
      duration(c[1], c[2], at);
      if (dash(c[0].replace(/^["']|["']$/g, ""))) fails.push(`${at}: a Variable SLA Rules row has no expression — a time-based SLA has no such row: delete it (the table reads '> None.')`);
      if (mode === "stage-var") {
        const title = strip((c[3] ?? "").replace(/^["']|["']$/g, ""));
        if (!title || dash(title)) fails.push(`${at}: a Stage Variable SLA Rules row has no Display Name`);
        else if (titles.has(title)) fails.push(`${at}: Display Name '${title}' repeats in its table`);
        else titles.add(title);
        if (title.includes(":")) fails.push(`${at}: Display Name '${title}' holds a ':'`);
      }
    }
  });
}

// § Case Variables: every =vars.<name> is declared, and every consumed variable is produced
const declared = new Map();
for (const m of text.matchAll(/^\|\s*`?([A-Za-z]\w*)`?\s*\|\s*(In|Out|Variable)\s*\|\s*[^|]*\|\s*([^|]*?)\s*\|\s*[^|]*\|\s*([^|]*?)\s*\|/gm)) {
  declared.set(m[1], { cat: m[2], trig: m[3].trim(), def: m[4].trim() });
}
if (!declared.size) fails.push("no § Case Variables rows '| <name> | In / Out / Variable | <type> | <source trigger> | <source field> | <default> | <description> |'");
const refs = new Set([...text.matchAll(/=vars\.([A-Za-z]\w*)/g)].map((m) => m[1]));
refs.delete("X");
const undeclared = [...refs].filter((r) => !declared.has(r)).sort();
if (declared.size && undeclared.length) fails.push(`=vars not declared in § Case Variables: ${undeclared.join(", ")} — add each row, or point the expression at the declared name`);
const produced = new Set([...text.matchAll(/->\s*([A-Za-z]\w*)/g), ...text.matchAll(/\b([A-Za-z]\w*)\s*=\s*(?!=)/g)].map((m) => m[1]));
const unproduced = [...refs].filter((r) => { const v = declared.get(r); return v && v.cat !== "In" && !v.def && !v.trig && !produced.has(r); }).sort();
if (unproduced.length) fails.push(`variable(s) consumed but never produced: ${unproduced.join(", ")} — give each a source trigger, a default, or a task output '-> <name>'`);

// the Case Identifier is the business item's key, never a trigger's own event id (case-product-guide.md § Triggers):
// each event would open a case of its own
{
  const source = text.match(/^\|\s*Case Identifier\s*\|\s*Type:\s*`?external`?[^|]*?Source:\s*([^|]*)\|/m)?.[1] ?? "";
  const EVENT_ID = /\b(?:event|message|msg|notification|trigger)\.id\b|\b(?:event|message|msg|notification|trigger)_?id\b|\.(?:eventId|messageId)\b/i;
  for (const [, name] of source.matchAll(/vars\.([A-Za-z]\w*)/g)) {
    const row = text.match(new RegExp(`^\\|\\s*\`?${name}\`?\\s*\\|\\s*(?:In|Out|Variable)\\s*\\|[^|]*\\|[^|]*\\|\\s*([^|]*?)\\s*\\|`, "m"));
    if (row && EVENT_ID.test(row[1])) fails.push(`Case Identifier: ${name} is filled from a trigger's own event id (${row[1].trim().slice(0, 60)}) — every event then opens a case of its own; read the business key each trigger's payload carries (an order or claim number), and make a later event for an open case a wait inside it (case-product-guide.md § Triggers)`);
  }
}

// §10 Extraction and Intake Tests (sdd-writing-guide.md § Step 2, §10): a design with an extraction model tests the
// model on sample documents against an accuracy target; a design a trigger hands a file tests its intake, five scenarios
{
  const body = text.replace(/<!--[\s\S]*?-->/g, "");
  const tableOf = (h) => {
    const block = body.match(new RegExp(`^### ${h}[^\\n]*\\n([\\s\\S]*?)(?=^#{1,3} |(?![\\s\\S]))`, "m"))?.[1];
    if (block == null) return null;
    return block.split("\n").map((l) => l.trim()).filter((l) => l.startsWith("|") && !/^\|[\s|:-]+\|$/.test(l)).slice(1)
      .map(cellsOf).filter((c) => c[0] && !c[0].startsWith("<"));
  };
  const model = /^\*\*Type:\*\*\s*`?document-extraction\b/m.test(body) || (tableOf("IXP / Document Understanding Models") ?? []).length > 0;
  const delivered = [...body.matchAll(/^\|\s*`?([A-Za-z]\w*)`?\s*\|\s*(?:In|Out|Variable)\s*\|\s*`?file`?\s*\|\s*([^|]*?)\s*\|/gim)]
    .filter((m) => /\bT\d+\b/.test(m[2])).map((m) => m[1]);
  const tests = tableOf("Extraction and Intake Tests");
  const why = [model && "an extraction model", delivered.length && `a file its trigger delivers (${delivered.join(", ")})`].filter(Boolean).join(" and ");
  if (why && !tests) {
    fails.push(`§10 has no '### Extraction and Intake Tests' table and the design has ${why} — add the template's table (case-sdd-template.md §10)`);
  } else if (tests) {
    const filled = (c) => c != null && !dash(c) && !c.startsWith("<");
    if (model && !tests.some((c) => /^model accuracy/i.test(c[0]) && filled(c[2]) && filled(c[3]))) {
      fails.push("Extraction and Intake Tests: no 'Model accuracy' row with its Setup (the sample documents and who supplies them) and its Expected Outcome (the accuracy each field must reach, as the source states it) — one row per document class; no samples or no target is an [SME REVIEW] item written in that cell, never a percentage the design picks");
    }
    if (delivered.length) {
      const said = tests.filter((c) => !/^model accuracy/i.test(c[0])).map((c) => `${c[0]} ${c[2] ?? ""}`.toLowerCase());
      const SCENARIOS = [
        ["Several attachments", (s) => /several|multiple|more than one/.test(s)],
        ["File type it does not read", (s) => /type|format/.test(s) && /not|unsupported|unreadable/.test(s)],
        ["Automatic reply", (s) => /automatic reply|auto-?reply|bounce|out[- ]of[- ]office/.test(s)],
        ["Nothing to process", (s) => /nothing to process|no file|no attachment|empty|blank/.test(s)],
        ["Download or save fails", (s) => /download|save|fetch/.test(s) && /fail|cannot|error/.test(s)],
      ];
      const missing = SCENARIOS.filter(([, hit]) => !said.some(hit)).map(([n]) => n);
      if (missing.length) fails.push(`Extraction and Intake Tests: no intake row for ${missing.join(", ")} — a trigger delivers a file, so keep the template's five intake rows, each with its expected outcome`);
    }
  }
}

// decision tables (business-rules-guide.md § 2a): `#### DT<n>` blocks. Per table: its hit policy, the values each
// output takes in its rows (an output column '→ <name>', or an Outputs cell '<name> = "<value>"'), the outputs a row
// computes without a literal, the names it outputs and reads, and each row's input cells.
const decisionTables = [];
{
  const lines = text.split("\n");
  const raw = (line) => line.trim().replace(/^\||\|$/g, "").split("|").map((c) => c.trim());
  const NOT_INPUT = /^(#|rule|rules|test case|test cases|notes?|description|outputs?|input conditions?|conditions?)$/i;
  for (let i = 0; i < lines.length; i++) {
    const h = lines[i].match(/^(#{3,5})\s+(DT\d+)\b/);
    if (!h) continue;
    const t = { id: h[2], first: false, writes: new Map(), computed: new Set(), outputs: new Set(), reads: new Set(), rows: [], from: i, to: lines.length };
    const write = (name, value) => { t.outputs.add(name); if (!t.writes.has(name)) t.writes.set(name, new Set()); t.writes.get(name).add(value); };
    let header = null;
    for (let j = i + 1; j < lines.length; j++) {
      const s = lines[j].trim();
      const hd = s.match(/^(#{1,6})\s/);
      if (hd && hd[1].length <= h[1].length) { t.to = j; break; }
      if (/^\*\*Hit policy:\*\*\s*`?FIRST\b/i.test(s)) t.first = true;
      const names = s.match(/^\*\*(?:Typed )?(Inputs?|Outputs?):\*\*\s*(.*)$/i);
      if (names) for (const m of names[2].matchAll(/`([A-Za-z]\w*)`/g)) (/^in/i.test(names[1]) ? t.reads : t.outputs).add(m[1]);
      if (!s.startsWith("|")) { header = null; continue; }
      if (/^\|[\s|:-]+\|$/.test(s)) continue;
      const cells = raw(s);
      if (!header) {
        header = cells.map((c) => {
          const out = c.match(/^(?:→|->)\s*`?([A-Za-z]\w*)/);
          if (out) return { out: out[1] };
          if (/^outputs?$/i.test(c)) return { outputs: true };
          if (/^(input conditions?|conditions?)$/i.test(c)) return { condition: true };
          if (NOT_INPUT.test(c)) return {};
          const name = c.replace(/[`*]/g, "").trim();
          if (/^[A-Za-z]\w*$/.test(name)) t.reads.add(name);
          return { input: name };
        });
        continue;
      }
      const row = { n: cells[0], inputs: [], terms: null, out: [] };
      cells.forEach((cell, k) => {
        const col = header[k] ?? {};
        if (col.out || col.outputs) row.out.push(cell.replace(/\s+/g, " "));
        if (col.out) {
          if (dash(cell)) return;
          const literal = cell.replace(/^`|`$/g, "").match(/^"([^"]*)"$|^([A-Za-z][\w .-]*)$/);
          if (literal && !t.reads.has(literal[2])) write(col.out, literal[1] ?? literal[2]);
          else { t.outputs.add(col.out); t.computed.add(col.out); }
        } else if (col.outputs) {
          for (const m of cell.matchAll(/`?([A-Za-z]\w*)`?\s*=(?!=)\s*`?("([^"]*)"|[^;`]+)/g)) {
            if (m[3] != null || /^(true|false|-?\d[\d.]*)$/.test(m[2].trim())) write(m[1], m[3] ?? m[2].trim());
            else { t.outputs.add(m[1]); t.computed.add(m[1]); }
          }
          for (const m of cell.matchAll(/`([A-Za-z]\w*)`/g)) t.outputs.add(m[1]);
        } else if (col.input !== undefined) row.inputs.push(cell);
        else if (col.condition) {
          // a condition written as backticked terms joined by 'and' is read whole; any other words leave it unread
          const terms = [...cell.matchAll(/`([^`]+)`/g)].map((m) => m[1].replace(/\s+/g, " ").trim());
          for (const term of terms) { const name = term.match(/^([A-Za-z]\w*)/)?.[1]; if (name) t.reads.add(name); }
          const rest = cell.replace(/`[^`]+`/g, "").replace(/\band\b/gi, "").replace(/[\s,;.]+/g, "");
          row.terms = dash(cell) ? [] : rest === "" && terms.length ? terms : null;
        }
      });
      t.rows.push(row);
    }
    decisionTables.push(t);
    i = t.to - 1;
  }
  // a row an earlier row covers: every input it matches, the earlier row matches too (cells and terms compared as
  // written). Under FIRST only a covered row with another outcome is a defect: one that repeats it loses nothing.
  const covers = (a, b) => (a.inputs.length
    ? a.inputs.length === b.inputs.length && a.inputs.every((cell, k) => dash(cell) || cell === b.inputs[k])
    : a.terms != null && b.terms != null && a.terms.every((term) => b.terms.includes(term)));
  for (const t of decisionTables) {
    t.rows.forEach((b, j) => {
      const a = t.rows.slice(0, j).find((earlier) => (t.first
        ? covers(earlier, b) && earlier.out.join("|") !== b.out.join("|")
        : covers(earlier, b) || covers(b, earlier)));
      if (!a) return;
      if (t.first) fails.push(`${t.id} row ${b.n} never matches: row ${a.n} above it matches every input it does, and the hit policy is FIRST — put the exception above the row that catches it, or narrow row ${a.n} (business-rules-guide.md § 2a)`);
      else fails.push(`${t.id} rows ${a.n} and ${b.n} both match every input row ${covers(a, b) ? b.n : a.n} matches — UNIQUE rows never overlap: narrow one, or make the order the rule with FIRST and the exception above (business-rules-guide.md § 2a)`);
    });
  }
}

// value closure: a value a condition compares a declared variable with is one something writes. Writers of a
// value: the variable's Default, a button's Maps To, an Outputs row '<name> = …' holding it, or a row of a decision
// table whose output a business-rule task maps to it ('| <output> | -> <name> |'). A producer whose values the SDD
// cannot list (an In argument, a trigger field, a '-> <name>' of a task that is neither an action task nor a
// business-rule task whose table is in this SDD, a computed '<name> = …' with no literal) leaves the variable
// unchecked; an action task's form field '-> <name>' names no value, so it is no writer of one.
const ruleFed = new Map(); // case variable -> the decision output a business-rule task maps to it
const ruleTasks = new Set(); // the display names of the business-rule tasks
// a condition on one task's output, referenced directly: vars.$xref('<Stage>','<Task>','<output>') === "<value>"
const XREF = /\bvars\.\$xref\(\s*(["'])([^"']*)\1\s*,\s*(["'])([^"']*)\3\s*,\s*(["'])([^"']*)\5\s*\)/g;
{
  const written = new Map(), open = new Set();
  const literals = (s) => [...s.matchAll(/(["'])([^"']*)\1/g)].map((m) => m[2]);
  for (const [name, v] of declared) {
    if (v.cat === "In" || v.trig) open.add(name);
    if (v.def) written.set(name, new Set([v.def.replace(/^[`"']+|[`"']+$/g, "")]));
  }
  let type = null, taskName = null;
  for (const line of text.split("\n")) {
    const s = line.trim();
    if (/^#{1,5}\s/.test(s)) { type = null; taskName = s.match(/^#####\s+Task\s+S?\d+\.\d+:\s*(.+?)\s*$/)?.[1] ?? null; continue; }
    const ty = s.match(/^\*\*Type:\*\*\s*`?([A-Za-z-]+)/);
    if (ty) { type = ty[1]; if (type === "business-rule" && taskName) ruleTasks.add(strip(taskName)); continue; }
    if (!s.startsWith("|")) continue;
    let previous = "";
    for (const cell of s.replace(/^\||\|$/g, "").split("|").map((c) => c.trim().replace(/^`|`$/g, ""))) {
      const extract = cell.match(/^->\s*([A-Za-z]\w*)$/);
      if (extract && type === "business-rule") { ruleFed.set(extract[1], previous.replace(/[`*]/g, "")); continue; }
      if (extract) { if (type !== "action") open.add(extract[1]); continue; }
      previous = cell;
      const set = cell.match(/^([A-Za-z]\w*)\s*=(?!=)\s*(.+)$/);
      if (!set) continue;
      const values = literals(set[2]);
      if (!values.length) { open.add(set[1]); continue; }
      if (!written.has(set[1])) written.set(set[1], new Set());
      for (const v of values) written.get(set[1]).add(v);
    }
  }
  // a business-rule output takes the values the rows of its decision table give it; with no table here, it is open
  const decidedBy = new Map();
  for (const [name, output] of ruleFed) {
    const tables = decisionTables.filter((t) => [output, name].some((o) => t.writes.has(o) || t.computed.has(o)));
    if (!tables.length || tables.some((t) => [output, name].some((o) => t.computed.has(o)))) { open.add(name); continue; }
    if (!written.has(name)) written.set(name, new Set());
    for (const t of tables) for (const o of [output, name]) for (const v of t.writes.get(o) ?? []) written.get(name).add(v);
    decidedBy.set(name, tables.map((t) => t.id).join(", "));
  }
  const unwritten = new Map();
  for (const m of text.matchAll(/\bvars\.([A-Za-z]\w*)\s*[!=]==?\s*(["'])([^"']+)\2/g)) {
    const [, name, , value] = m;
    if (!declared.has(name) || open.has(name) || written.get(name)?.has(value)) continue;
    if (!unwritten.has(name)) unwritten.set(name, new Set());
    unwritten.get(name).add(value);
  }
  // a business-rule task's output referenced directly takes the values its decision table's rows give
  for (const m of text.matchAll(new RegExp(String.raw`${XREF.source}\s*[!=]==?\s*(["'])([^"']+)\7`, "g"))) {
    const [task, output, value] = [strip(m[4]), m[6], m[8]];
    if (!ruleTasks.has(task)) continue;
    const tables = decisionTables.filter((t) => t.writes.has(output) || t.computed.has(output));
    if (!tables.length || tables.some((t) => t.computed.has(output))) continue;
    if (tables.some((t) => t.writes.get(output).has(value))) continue;
    const name = `${task}.${output}`;
    decidedBy.set(name, tables.map((t) => t.id).join(", "));
    if (!unwritten.has(name)) unwritten.set(name, new Set());
    unwritten.get(name).add(value);
  }
  for (const [name, values] of unwritten) {
    const list = [...values].map((v) => `"${v}"`).join(", ");
    if (decidedBy.has(name)) {
      fails.push(`${name}: a condition compares it with ${list} and no row of ${decidedBy.get(name)}, the decision that sets it, gives ${values.size > 1 ? "those values" : "that value"} — add the row the source states (an exception row above the ordinary one under FIRST); a route that waits on it never fires`);
      continue;
    }
    fails.push(`${name}: a condition compares it with ${list} and nothing writes ${values.size > 1 ? "those values" : "that value"} — the task that decides or receives the outcome sets it: a button's Maps To, or an Outputs row '${name} = "<value>"' (an action task's form field '-> ${name}' names no value); a route that waits on it never fires`);
  }
}

// every decision table output is read: a business-rule task maps it to a Case Variable ('| <output> | -> <name> |'),
// a condition or binding reads it (vars.<name>), or another decision table takes it as an input
{
  const read = new Set([...text.matchAll(/\bvars\.([A-Za-z]\w*)/g)].map((m) => m[1]));
  for (const m of text.matchAll(XREF)) read.add(m[6]);
  for (const m of text.matchAll(/<-\s*"[^"]*"\."[^"]*"\.([A-Za-z]\w*)/g)) read.add(m[1]);
  for (const [name, output] of ruleFed) { read.add(output); read.add(name); }
  for (const t of decisionTables) {
    const others = new Set(decisionTables.filter((o) => o !== t).flatMap((o) => [...o.reads]));
    const unread = [...t.outputs].filter((o) => !read.has(o) && !others.has(o) && !/^rules?Version$/i.test(o));
    if (unread.length && (ruleFed.size || ruleTasks.size)) fails.push(`${t.id} decides ${unread.join(", ")} and nothing reads ${unread.length > 1 ? "them" : "it"} — map each to the Case Variable the step that needs it reads, in the business-rule task's Outputs ('| <output> | -> <variable> |'), or drop the output; a rule whose result nothing reads changes nothing (business-rules-guide.md § 2a)`);
  }
}

// gates: each WHEN is legal for its table; secondary stages interrupt; the case can complete
let gate = null, cur = null, marksIdx = -1, etIdx = -1;
const stageInfo = new Map();
for (const line of text.split("\n")) {
  const s = line.trim();
  const st = s.match(/^###\s+(Stage \d+|Exception Stage|Secondary Stage):\s*(.*)/);
  if (st) { cur = st[2].replace(/\(.*/, "").trim(); stageInfo.set(cur, { sec: !st[1].startsWith("Stage"), exits: new Set(), interrupting: null, rtc: new Set() }); gate = null; continue; }
  if (/^#{1,3}\s/.test(s)) cur = null; // any other section ends the stage block
  if (/^\*\*Stage Kind:\*\*\s*`?secondary/i.test(s) && cur) { stageInfo.get(cur).sec = true; continue; }
  if (s.startsWith("### Case Exit Conditions")) { gate = "case-exit"; continue; }
  if (s.startsWith("####") && s.includes("Entry Conditions")) { gate = "stage-entry"; continue; }
  if (s.startsWith("####") && s.includes("Exit Conditions")) { gate = "stage-exit"; continue; }
  if (s.startsWith("**Entry Condition")) { gate = "task-entry"; continue; }
  const im = s.match(/^\*\*Interrupting:\*\*\s*(Yes|No)/);
  if (im) { if (cur) stageInfo.get(cur).interrupting = im[1]; gate = null; continue; }
  if (s.startsWith("#") || s === "---" || s.startsWith("**")) { gate = null; continue; }
  if (!gate || !s.startsWith("|")) continue;
  const cells = s.replace(/^\||\|$/g, "").split("|").map((c) => c.trim());
  if (cells[0] === "WHEN") {
    const h = cells.map((c) => c.toLowerCase());
    marksIdx = h.findIndex((x) => x.startsWith("marks"));
    etIdx = h.findIndex((x) => x.includes("exit type"));
    continue;
  }
  if (!cells[0] || /^[-: ]+$/.test(cells[0])) continue;
  const rule = cells[0].match(/^`?\s*([a-z][a-z]+(?:-[a-z]+)*)/)?.[1];
  if (!rule) continue;
  const where = cur ?? "case";
  let g = gate;
  if (gate === "stage-exit" || gate === "case-exit") {
    const marks = (marksIdx >= 0 && marksIdx < cells.length ? cells[marksIdx] : cells.at(-1)).toLowerCase().startsWith("yes");
    if (marks) g = gate === "stage-exit" ? "stage-complete" : "case-complete";
    if (gate === "stage-exit") {
      const et = etIdx >= 0 && etIdx < cells.length ? cells[etIdx] : cells.length >= 4 ? cells.at(-2) : null;
      if (et != null && cur) stageInfo.get(cur).exits.add(et);
      if (marks && rule === "required-tasks-completed" && cur) {
        const cond = (cells[1] ?? "").replace(/^[—-]$/, "");
        const seen = stageInfo.get(cur).rtc;
        if (seen.has(cond)) fails.push(`${where}: two required-tasks-completed rows with the same IF mark the stage complete — keep one and change its Exit Type (e.g. to wait-for-user) instead of adding a second`);
        seen.add(cond);
      }
      if (et && !["exit-only", "wait-for-user", "return-to-origin"].includes(et)) fails.push(`${where}: exit type '${et}' is none of exit-only, wait-for-user, return-to-origin`);
      if (et === "return-to-origin" && !(marks && ["required-tasks-completed", "wait-for-connector"].includes(rule))) fails.push(`${where}: a return-to-origin exit is required-tasks-completed or wait-for-connector with Marks Stage Complete Yes`);
    }
  }
  if (!GATE[g].includes(rule)) fails.push(`${where}: '${rule}' is not a legal ${g.replace("-", " ")} rule — legal: ${GATE[g].join(", ")}`);
}
for (const [name, info] of stageInfo) {
  if (!info.sec) continue;
  if (!info.interrupting) fails.push(`secondary stage '${name}': no '**Interrupting:** Yes' line under its heading`);
  else if (info.exits.has("return-to-origin") && info.interrupting !== "Yes") fails.push(`secondary stage '${name}' returns to its origin, so it is '**Interrupting:** Yes'`);
}
if (!text.includes("required-stages-completed")) fails.push("no required-stages-completed row in § Case Exit Conditions — the case can never complete");

// a `file` Case Variable has a path to a reader (sdd-writing-guide.md § Writing Rules rule 11): a task takes it as an
// input, and § Build Assumptions holds the row that the reader can open it
{
  const body = text.replace(/<!--[\s\S]*?-->/g, "");
  const files = [...body.matchAll(/^\|\s*`?([A-Za-z]\w*)`?\s*\|\s*(?:In|Out|Variable)\s*\|\s*`?file`?\s*\|/gim)].map((m) => m[1]);
  const unread = files.filter((f) => !new RegExp(`vars\\.${f}\\b`).test(body));
  if (unread.length) fails.push(`file variable(s) no task reads: ${unread.join(", ")} — give the step that reads each an Inputs row '| <input> | file | =vars.<name> |' (an agent: a file input and a tool that reads files), or drop the variable; the text of the message alone is never the input when the content is in the file`);
  const block = body.match(/^### Build Assumptions[^\n]*\n([\s\S]*?)(?=^#{1,3} |(?![\s\S]))/m)?.[1] ?? "";
  const relied = block.split("\n").map((l) => l.trim()).filter((l) => l.startsWith("|") && !/^\|[\s|:-]+\|$/.test(l)).slice(1)
    .map((l) => cellsOf(l)[1] ?? "").filter((c) => c && !c.startsWith("<"));
  const covers = (c) => files.some((f) => new RegExp(`\\b${f}\\b`).test(c)) || (/\b(files?|attachments?|documents?|fax(es)?|pdfs?)\b/i.test(c) && /\b(open|read|access|reach|fetch)/i.test(c));
  if (files.length && !relied.some(covers)) fails.push(`§ Build Assumptions has no row for the file the design reads (${files.join(", ")}) — add 'the identity <reader> runs as can open the file where it was saved', its fallback the step inside the run that fetches and attaches it`);
}

if (fails.length) {
  for (const f of fails) console.log(`FAIL: ${f}`);
  process.exit(1);
}
console.log(`OK: ${stages.length} stages, template markers present, task types valid, ${rows.length} SLA Response Map rows closed both ways`);
