#!/usr/bin/env node
// summarize-sarif.mjs — classify a UiPath Activity Migrator SARIF log.
//
// Usage: node summarize-sarif.mjs <file.sarif | folder> [--out <file.md>] [--json]
//   folder      → the newest *.sarif inside it is used
//   --out FILE  → write the full per-item report (every list, rule counts) to FILE; stdout stays short
//   --json      → full classification as JSON instead of the Markdown summary
// stdout is a short summary: status, counts, blockers, and what needs attention grouped by reason
// and by file. Items are listed inline only when there are few (INLINE_LIMIT).
// Status: failed = the tool stopped the run (an error-level result with no file location, its own stop rule)
// or an extension reported a project-level blocker; unknown = no validation result found (a project without
// workflows, the Validate step failed as a whole, or a tool build with other validation rule ids); partial =
// anything listed as left classic, needing attention or a failed step; success = nothing listed.
// Levels: a result without `level` is a warning (SARIF default); the tool's SARIF library omits the default.
// A `failed` without blockers and every `unknown` carry a Reason line.
// Custom extensions (--custom-extension): listed from tool.extensions; their results, marked customExtension, are their own family.
// Input may be UTF-8 (with or without BOM) or UTF-16 (PowerShell 5.1 redirection).
// No dependencies. Node 18+.

import { readFileSync, readdirSync, statSync, writeFileSync } from 'node:fs';
import { join, basename } from 'node:path';

// Core (tool-owned) rule prefixes, used only to label the family in the output.
const CORE_PREFIXES = ['PROJECT-', 'XAML-', 'RESTORE-', 'ASSEMBLY-', 'REPAIR_', 'TYPE-', 'REFERENCES-', 'OBSOLETE-', 'WORKFLOW-'];
// Project-level stop conditions that extensions report below error level (the tool's own core
// failures need no list: any non-activity-scoped error is critical, see isCritical below).
const WARNING_LEVEL_BLOCKERS = new Set([
  'UIAUTOMATION-INVALID-UIA-PACKAGE', 'UIAUTOMATION-LANGUAGE-NOT-SUPPORTED',
  'UIAUTOMATION-PROJECT-SETTINGS-CONFIGURATION-NOT-SUPPORTED',
]);
// Per-file issues: reported, carried into verification, never fatal for the run.
const TYPE_ISSUES = new Set([
  'TYPE-MISSING', 'TYPE-CHECK', 'WORKFLOW-COMPILATION-ERROR', 'WORKFLOW-VALIDATION-ISSUE', 'REPAIR_LOCAL_ASSEMBLIES',
  'WORKFLOW-LOAD',
]);
// Step-execution rules, emitted when a step threw: `Step failed: <Step> - …` with no file when the whole step
// threw (ERROR stops the run, WARNING lets it continue without that step), `Error processing workflow …` with a
// file when one workflow's processing threw (the workflow is skipped from then on and copied unchanged).
const STEP_RULES = new Set(['ERROR', 'WARNING']);
// Restore results that stop the run at error level (isCritical) but arrive at warning level under
// --ignore-missing-dependencies: the run went on, and the workflows that use the package will not compile.
const RESTORE_ISSUES = new Set(['RESTORE-MISSING-PACKAGE', 'RESTORE-INCOMPATIBLE-PACKAGE', 'RESTORE-CUSTOM-LIBRARY-MIGRATION-REQUIRED']);
// Activity- or workflow-scoped extension rules: an error there means one activity was left classic, not a failed run.
const isActivityScoped = (id) => /^UIAUTOMATION-(ACTIVITY|WORKFLOW)-/.test(id) || id.endsWith('-ACTIVITY-MIGRATION') || id === 'UNSUPPORTED-MICROSOFT-ACTIVITY';
// The tool's own stop rule (UpgradeContext.HasCriticalError): an error-level result with no file location.
// A per-file error never stops the run; the workflow is skipped by the remaining steps and copied unchanged.
const isCritical = (id, lvl, file) => lvl === 'error' && !file && !isActivityScoped(id);
const ACTION_TAG = '[PostMigration Action Required]';
const INLINE_LIMIT = 10;
const MSG_LIMIT = 320;

const args = process.argv.slice(2);
const wantJson = args.includes('--json');
let outFile = null;
let target = null;
for (let i = 0; i < args.length; i++) {
  if (args[i] === '--out') { outFile = args[++i] || null; continue; }
  if (args[i] === '--json') continue;
  if (!args[i].startsWith('--') && !target) target = args[i];
}
if (!target) {
  console.error('usage: node summarize-sarif.mjs <file.sarif | folder> [--out <file.md>] [--json]');
  process.exit(2);
}

function pickFile(p) {
  const st = statSync(p);
  if (!st.isDirectory()) return p;
  const files = readdirSync(p)
    .filter((f) => f.toLowerCase().endsWith('.sarif'))
    .map((f) => ({ f: join(p, f), m: statSync(join(p, f)).mtimeMs }))
    .sort((a, b) => b.m - a.m);
  if (!files.length) {
    console.error(`no .sarif files in ${p}`);
    process.exit(2);
  }
  return files[0].f;
}

function decode(buf) {
  if (buf.length >= 2 && buf[0] === 0xff && buf[1] === 0xfe) return buf.toString('utf16le', 2);
  if (buf.length >= 2 && buf[0] === 0xfe && buf[1] === 0xff) {
    const sw = Buffer.alloc(buf.length - 2);
    for (let i = 2; i + 1 < buf.length; i += 2) { sw[i - 2] = buf[i + 1]; sw[i - 1] = buf[i]; }
    return sw.toString('utf16le');
  }
  if (buf.length >= 3 && buf[0] === 0xef && buf[1] === 0xbb && buf[2] === 0xbf) return buf.toString('utf8', 3);
  return buf.toString('utf8');
}

function parseSarif(text) {
  try { return JSON.parse(text); } catch { /* fall through */ }
  const start = text.indexOf('{');
  const end = text.lastIndexOf('}');
  if (start < 0 || end <= start) throw new Error('no JSON object found');
  return JSON.parse(text.slice(start, end + 1));
}

const file = pickFile(target);
let sarif;
try {
  sarif = parseSarif(decode(readFileSync(file)));
} catch (e) {
  console.error(`cannot parse ${file}: ${e.message}`);
  process.exit(2);
}
// Through `uip rpa project migrate`, a uip failure (its FailureOutput JSON) can land in the redirected .sarif. It is
// no migrator log: report it as such rather than as a log without results.
if (sarif && sarif.Result === 'Failure' && !sarif.runs) {
  console.error(`failure reported by uip in ${file}: ${[sarif.Code, sarif.Message, sarif.Instructions].filter(Boolean).join(': ')}`);
  process.exit(2);
}

const run = (sarif.runs && sarif.runs[0]) || {};
const rules = new Map(((run.tool && run.tool.driver && run.tool.driver.rules) || []).map((r) => [r.id, r]));
const results = run.results || [];

// SARIF 2.1.0 §3.27.10: a result without `level` takes its rule's defaultConfiguration.level, and without that it is
// `warning`. The tool's SARIF library omits both when they equal that default, so every warning arrives with no level.
const levelOf = (r) => r.level || (rules.get(r.ruleId) && rules.get(r.ruleId).defaultConfiguration && rules.get(r.ruleId).defaultConfiguration.level) || 'warning';
const fileOf = (r) => {
  const loc = r.locations && r.locations[0] && r.locations[0].physicalLocation && r.locations[0].physicalLocation.artifactLocation;
  return (loc && (loc.uri || loc.description)) || '';
};
const msgOf = (r) => {
  const m = (r.message && (r.message.text || r.message.markdown)) || '';
  return m.length > MSG_LIMIT ? m.slice(0, MSG_LIMIT) + '…' : m;
};
const propsOf = (r) => r.properties || {};
// A custom extension (--custom-extension): the migrator stamps each result of its steps with its name.
const customOf = (r) => (typeof propsOf(r).customExtension === 'string' && propsOf(r).customExtension) || '';
const activityOf = (r) => {
  const p = propsOf(r);
  // The Microsoft.Activities.Extensions extension stamps no activity properties; its unsupported-activity
  // result names the activity type in the message only ("Found N instance(s) of unsupported activity X").
  return p.sourceActivity || p.activityType || p.destinationActivity || (msgOf(r).match(/unsupported activity (\S+)/) || [])[1] || '';
};
const familyOf = (id) => {
  if (!id) return 'other';
  if (STEP_RULES.has(id)) return 'step';
  if (id.startsWith('UIAUTOMATION-')) return 'uia';
  // Microsoft.Activities.Extensions extension: one …-SUCCESS result per rewritten activity, one UNSUPPORTED-… error per
  // unsupported activity type (the workflow is then copied unchanged), one namespace note per file, two package notes.
  if (id === 'MICROSOFT-ACTIVITY-MIGRATION-SUCCESS' || id === 'UNSUPPORTED-MICROSOFT-ACTIVITY') return 'productivity';
  if (id === 'MICROSOFT-ACTIVITIES-EXTENSIONS-PACKAGE-REMOVAL' || id === 'ADD-OR-UPDATE-UIPATH-SYSTEM') return 'package';
  if (id === 'MICROSOFT-NAMESPACE-UPDATE') return 'core';
  // Mail and GSuite extensions: the config-file load note and the extension's own summary line (no file; arrives
  // without a level). Project-level information, never a finding.
  if (id === 'LOAD-USER-CONFIGURATION' || id === 'GENERAL-REPORTING') return 'core';
  if (id.endsWith('-ACTIVITY-MIGRATION')) return 'productivity';
  if (id.endsWith('-PACKAGE-UPGRADE') || id.endsWith('-PACKAGE-MIGRATION')) return 'package';
  if (CORE_PREFIXES.some((p) => id.startsWith(p))) return 'core';
  return 'other';
};

const byRule = {};
const byLevel = { error: 0, warning: 0, note: 0 };
const byFamily = {};
const blockers = [];
const packages = [];
const effectiveVersions = {};
const unparsedPackages = [];
// Message shapes of the tool's core and the UIA extension that state a dependency change. Each feeds one entry per
// package into `effectiveVersions` and the `Packages:` line; a message no shape matches stays on the line verbatim.
const PACKAGE_SHAPES = [
  // "Updated package 'X' from 'a' to 'b'." / "Upgraded package 'X' from version 'a' to compatible .NET Core version 'b'"
  { re: /package '([^']+)' from (?:version )?'([^']+)' to (?:compatible \.NET Core version )?'([^']+)'/i, fields: (m) => [m[1], { from: m[2], to: m[3] }] },
  // "Using existing project version 'a' for 'X'.Update is not needed." — the project already holds the target or a newer version
  { re: /Using existing project version '([^']+)' for '([^']+)'/i, fields: (m) => [m[2], { from: m[1], to: m[1], unchanged: true }] },
  // "Cannot use version 'r' for 'X'. Minimum required version is 'm'. Using minimum version." — the request was below the
  // tool's minimum and raised to it; the "Updated package" note that follows carries the resulting `to`
  { re: /Cannot use version '([^']+)' for '([^']+)'\. Minimum required version is '([^']+)'/i, fields: (m) => [m[2], { requested: m[1], minimum: m[3] }] },
];
function recordPackage(message) {
  for (const shape of PACKAGE_SHAPES) {
    const m = message.match(shape.re);
    if (!m) continue;
    const [pkg, fields] = shape.fields(m);
    effectiveVersions[pkg] = { ...effectiveVersions[pkg], ...fields };
    return true;
  }
  return false;
}
function pkgEntry([pkg, v]) {
  if (v.unchanged) return `${pkg} ${v.to} (unchanged)`;
  const raised = v.requested && v.minimum ? `requested ${v.requested}, raised to the tool minimum ${v.minimum}` : '';
  if (v.to) return `${pkg} ${v.from} → ${v.to}${raised ? ` (${raised})` : ''}`;
  // The raise warning arrived without the "Updated package" note that normally follows it.
  return `${pkg} ${raised || `requested ${v.requested}`}`;
}
const typeIssues = [];
const stepFailures = [];
const actionRequired = [];
const uia = { migrated: 0, migratedByType: {}, migratedItems: [], notMigrated: [], partial: [], warnings: [], workflow: [] };
const productivity = { migrated: 0, notMigrated: [], warnings: [] };
let frameworkChanged = false;
let hasCriticalError = false;
let sawValidation = false;

for (const r of results) {
  const id = r.ruleId || '';
  const lvl = levelOf(r);
  // A custom extension's own rules form one family; a step failure stays a step failure whoever owns the step.
  const fam = customOf(r) && !STEP_RULES.has(id) ? 'custom' : familyOf(id);
  byLevel[lvl] = (byLevel[lvl] || 0) + 1;
  byRule[id] = byRule[id] || { level: lvl, count: 0, ...(fam === 'custom' ? { extension: customOf(r) } : {}) };
  byRule[id].count += 1;
  byFamily[fam] = byFamily[fam] || { error: 0, warning: 0, note: 0 };
  byFamily[fam][lvl] = (byFamily[fam][lvl] || 0) + 1;

  // Reason suffix of an extension rule id, e.g. UIAUTOMATION-ACTIVITY-MIGRATION-WARNING-VariableSelector → VariableSelector.
  // A bare outcome (…-MIGRATION-ERROR with no suffix) gets a plain label; the message carries the detail.
  const reasonMatch = id.match(/-(?:ERROR|WARNING|INFO)-(.+)$/);
  const bareOutcome = id.match(/-MIGRATION-(ERROR|WARNING|PARTIAL)$/);
  let reason = '';
  if (reasonMatch) reason = reasonMatch[1];
  else if (bareOutcome && bareOutcome[1] === 'WARNING') {
    // Message shape: "<display name> - Type: <type> migrated with warnings in N ms. Warnings: Property: <path> - <text>. <more>"
    // The grouping label is the first sentence of <text>, which is templated and therefore identical across activities.
    const body = (msgOf(r).match(/(?:Warnings|Errors):\s*(?:Property:\s*\S+\s*-\s*)?([\s\S]+)/) || [])[1] || msgOf(r);
    reason = (body.split(/(?<=[.!?])\s/)[0] || 'warning').replace(/[.!?]$/, '').trim().slice(0, 110);
  }
  else if (bareOutcome) reason = { ERROR: 'not migrated', PARTIAL: 'partial' }[bareOutcome[1]];
  if (fam === 'step') reason = 'step failed';
  const entry = { rule: id, extension: customOf(r), level: lvl, file: fileOf(r), activity: activityOf(r), guid: propsOf(r).activityGuid || '', property: propsOf(r).propertyName || '', reason, bare: Boolean(bareOutcome), outcome: (bareOutcome || reasonMatch ? (id.match(/-(ERROR|WARNING|PARTIAL|INFO)(?:-|$)/) || [])[1] : '') || '', message: msgOf(r) };

  const critical = isCritical(id, lvl, entry.file);
  if (critical) hasCriticalError = true;
  if (id.startsWith('WORKFLOW-VALIDATION') || id === 'WORKFLOW-COMPILATION-ERROR') sawValidation = true;
  if (id === 'PROJECT-FRAMEWORK-UPDATE') frameworkChanged = true;
  if (id === 'RESTORE-PACKAGE-UPGRADE' || id.endsWith('-PACKAGE-UPGRADE') || id.endsWith('-PACKAGE-MIGRATION')
    || id === 'MICROSOFT-ACTIVITIES-EXTENSIONS-PACKAGE-REMOVAL' || id === 'ADD-OR-UPDATE-UIPATH-SYSTEM') {
    packages.push(entry.message);
    if (!recordPackage(entry.message)) unparsedPackages.push(entry.message);
  }
  if (critical || WARNING_LEVEL_BLOCKERS.has(id)) blockers.push(entry);
  // Per-file issues: the type/load/compile/validation rules at warning or error, plus any workflow a step could
  // not process (a step rule, or any other non-activity error, carrying a file). The run continued without them.
  // Also: a restore issue the user chose to ignore (project-level, warning), and any non-note result of an unknown
  // rule that names a workflow: it is about that file and above note level, so it needs a look. A custom
  // extension's rules count the same way: its author chose the level.
  const perFileIssue = lvl !== 'note' && !critical && (TYPE_ISSUES.has(id) || RESTORE_ISSUES.has(id)
    || (entry.file && (fam === 'step' || fam === 'other' || fam === 'custom' || (lvl === 'error' && fam !== 'uia' && fam !== 'productivity' && !isActivityScoped(id)))));
  if (perFileIssue) typeIssues.push(entry);
  // A whole step that threw at warning level: the run went on without it. An extension step here means that
  // extension migrated nothing; not a blocker, but the first thing to read after the status line.
  if (fam === 'step' && !entry.file && !critical) stepFailures.push(entry);
  if (entry.message.includes(ACTION_TAG)) actionRequired.push(entry);

  if (fam === 'uia') {
    if (/^UIAUTOMATION-ACTIVITY-.+-MIGRATION-SUCCESS$/.test(id)) {
      uia.migrated += 1;
      // destinationActivity in the SARIF is the migrated activity's display name (kept equal to the
      // source), not its modern type; the modern type is only visible in the output XAML.
      const fullType = propsOf(r).activityType || id.replace(/^UIAUTOMATION-ACTIVITY-/, '').replace(/-MIGRATION-SUCCESS$/, '');
      const type = fullType.split('.').pop();
      uia.migratedByType[type] = (uia.migratedByType[type] || 0) + 1;
      // Ledger for the runtime check: which activities the tool rewrote, so a failing run can be attributed.
      uia.migratedItems.push({ file: entry.file, activity: entry.activity, guid: entry.guid, type });
    } else if (id.startsWith('UIAUTOMATION-ACTIVITY-MIGRATION-ERROR')) {
      uia.notMigrated.push(entry);
    } else if (id === 'UIAUTOMATION-ACTIVITY-MIGRATION-PARTIAL') {
      uia.partial.push(entry);
    } else if (id.startsWith('UIAUTOMATION-ACTIVITY-MIGRATION-WARNING')) {
      uia.warnings.push(entry);
    } else if (id.startsWith('UIAUTOMATION-ACTIVITY-PROPERTY-MIGRATION-')) {
      uia.warnings.push(entry);
    } else if (id.startsWith('UIAUTOMATION-WORKFLOW-')) {
      uia.workflow.push(entry);
    }
  } else if (fam === 'productivity') {
    // One result per activity carries the outcome. error = not migrated, the classic activity left in place (Mail: the
    // Outlook trigger; Microsoft.Activities.Extensions: one unsupported activity type, its workflow copied unchanged);
    // it lands under needs attention: the UIA extension reports its leftovers at note or warning level as benign (they
    // compile and run as classic, which is what the left-classic count is reserved for), whereas these extensions report
    // theirs at error level and count them as failed, and the Mail and Microsoft guides require them named in the
    // report. Anything else = rewritten; a result
    // carrying [PostMigration Action Required] (25.10.1 emits these at note level) or a warning-level caveat is counted
    // as migrated AND as needing attention, like a UIA activity with a warning. Decided 2026-10-21 (kept over the tool's
    // own GENERAL-REPORTING split into "successful" and "partially successful"): migrated equals the number of modern
    // activities in the output and the per-file SARIF counts the tests grade; the caveat lives under needs attention.
    if (lvl === 'error') productivity.notMigrated.push(entry);
    else {
      productivity.migrated += 1;
      if (lvl === 'warning') productivity.warnings.push(entry);
    }
  }
}

// Status keys off rule IDs as well as levels: the UIA extension reports unmigrated
// activities at note or warning level, so a level-only reading would call them success.
// Workflow-scoped UIA results above note level are about a whole file the extension could not treat as usual;
// they need a look like any per-file issue.
const uiaWorkflowIssues = uia.workflow.filter((e) => e.level !== 'note');
const leftovers = uia.notMigrated.length + uia.partial.length + uia.warnings.length + uiaWorkflowIssues.length + productivity.notMigrated.length + productivity.warnings.length + actionRequired.length + typeIssues.length + stepFailures.length;
let status;
let statusReason = '';
if (hasCriticalError || blockers.length > 0) status = 'failed';
else if (results.length === 0) {
  status = 'unknown';
  statusReason = 'the log has no results: the tool reported nothing, as for a project without workflows';
} else if (!sawValidation && !results.some((r) => (r.ruleId || '') === 'PROJECT-COPY')) {
  // Validation reports once per workflow it reached; a completed run always carries that or a project copy.
  const why = stepFailures.length
    ? `a step failed as a whole (${stepFailures.map((e) => e.message).join('; ')})`
    : 'a project without workflows, one whose every workflow failed earlier, or a tool build that reports validation under other rule ids, listed below under rules outside the known families';
  status = byLevel.error > 0 ? 'failed' : 'unknown';
  statusReason = `validation never reported: ${why}${byLevel.error > 0 ? `; ${byLevel.error} error-level result(s) explain it, see the per-file issues` : ''}`;
} else if (leftovers > 0) status = 'partial';
// Every error and every file-scoped warning is in one of the lists above or in blockers. A warning that lands in no
// list is project-level information (a version raised to the tool minimum, an extension's summary line) and does not
// make the run partial.
else status = 'success';

// Two report sets. "Left classic": UIA activities the tool did not migrate; they compile and run as
// classic, so the report carries them as a count and the --out file holds the inventory. "Needs attention":
// everything that needs a human decision or hand: partial migrations, activity/property warnings (they
// become [PostMigration Action Required] annotations in the XAML), productivity results left unmigrated or
// warned, action-required items, and per-file type issues. One SARIF result may sit in several lists; dedupe.
// The tool stamps every result about one activity with the same activityGuid; the display name is the fallback.
const activityKey = (e) => `${e.file}::${e.guid || e.activity || e.rule}`;
// An activity left classic may also carry property-level results that hold its reason; every result about
// such an activity goes to its left-classic slot, so the activity is counted once and keeps its reason.
const leftClassicKeys = new Set(uia.notMigrated.map(activityKey));
// A whole step that threw (stepFailures) is a needs-attention item too: an extension step there migrated nothing,
// and a report that promoted the run to success on an empty attention list would hide it.
const flagged = [...new Set([
  ...uia.notMigrated, ...uia.partial, ...uia.warnings, ...uiaWorkflowIssues, ...productivity.notMigrated, ...productivity.warnings,
  ...actionRequired, ...typeIssues, ...stepFailures,
])];
const leftClassicResults = flagged.filter((e) => leftClassicKeys.has(activityKey(e)));
const attentionResults = flagged.filter((e) => !leftClassicKeys.has(activityKey(e)));
const countBy = (items, keyFn) => {
  const m = new Map();
  for (const it of items) { const k = keyFn(it); m.set(k, (m.get(k) || 0) + 1); }
  return [...m.entries()].sort((a, b) => b[1] - a[1]);
};
// Headline counts are per activity: an activity with an activity-level and a property-level result is one item.
// The tool emits two results per finding: an activity-level one with a bare rule id carrying the prose,
// and a property-level one carrying the reason suffix. Group per activity; a bare result is the prose
// companion of a suffixed result with the same outcome and adds no reason of its own. It keeps its label
// only when it is the sole result for that activity.
const groupByActivity = (results) => {
  const map = new Map();
  for (const e of results) {
    const key = activityKey(e);
    const slot = map.get(key) || { file: e.file, activity: e.activity, reasons: [], bareByOutcome: {}, suffixedOutcomes: new Set(), messages: [] };
    if (e.bare) slot.bareByOutcome[e.outcome] = e.reason || e.rule;
    else {
      slot.suffixedOutcomes.add(e.outcome);
      if (!slot.reasons.includes(e.reason || e.rule)) slot.reasons.push(e.reason || e.rule);
    }
    if (e.message && !slot.messages.includes(e.message)) slot.messages.push(e.message);
    map.set(key, slot);
  }
  for (const slot of map.values()) {
    for (const [outcome, label] of Object.entries(slot.bareByOutcome)) if (!slot.suffixedOutcomes.has(outcome) && !slot.reasons.includes(label)) slot.reasons.push(label);
    delete slot.bareByOutcome;
    delete slot.suffixedOutcomes;
  }
  return map;
};
const leftClassic = [...groupByActivity(leftClassicResults).values()];
const attention = [...groupByActivity(attentionResults).values()];
// Per activity, one count per distinct reason: sums to the activity count unless an activity has several reasons.
const leftClassicByReason = countBy(leftClassic.flatMap((a) => a.reasons), (x) => x);
const leftClassicByFile = countBy(leftClassic, (e) => e.file || '(project)');
const attentionByReason = countBy(attention.flatMap((a) => a.reasons), (x) => x);
const attentionByFile = countBy(attention, (e) => e.file || '(project)');
const migratedTotal = uia.migrated + productivity.migrated;
const unknownRules = Object.entries(byRule).filter(([id, v]) => !v.extension && familyOf(id) === 'other');
// Custom extensions that ran (tool.extensions), and the rules their steps reported under.
const customExtensions = ((run.tool && run.tool.extensions) || [])
  .filter((c) => c && c.properties && c.properties.customExtension === true)
  .map((c) => ({ name: c.name || '', version: c.version || '', assembly: c.properties.assembly || '' }));
const customRules = Object.entries(byRule).filter(([, v]) => v.extension);
const customLine = customExtensions.map((c) => `${c.name} ${c.version}`.trim()).join(', ');
const customRuleLine = ([id, v]) => `- ${id} [${v.level}] ×${v.count} (${v.extension})`;

const summary = {
  file,
  status,
  reason: statusReason || null,
  outputPath: (run.properties && run.properties.outputPath) || null,
  totals: { results: results.length, ...byLevel, migrated: migratedTotal, leftClassic: leftClassic.length, attention: attention.length, attentionResults: attentionResults.length },
  frameworkChanged,
  packages,
  effectiveVersions,
  blockers,
  leftClassic: { total: leftClassic.length, results: leftClassicResults.length, byReason: Object.fromEntries(leftClassicByReason), byFile: Object.fromEntries(leftClassicByFile), items: leftClassic },
  attention: { total: attention.length, results: attentionResults.length, byReason: Object.fromEntries(attentionByReason), byFile: Object.fromEntries(attentionByFile), items: attention },
  byFamily,
  uia,
  productivity,
  typeIssues,
  stepFailures,
  actionRequired,
  unknownRules: Object.fromEntries(unknownRules),
  customExtensions,
  customRules: Object.fromEntries(customRules),
  byRule,
  files: [...new Set(results.map(fileOf).filter(Boolean))].sort(),
};

if (wantJson) {
  console.log(JSON.stringify(summary, null, 2));
  process.exit(0);
}

const loc = (e) => `${e.file || '(project)'}${e.activity ? ': ' + e.activity : ''}${e.property ? ' / ' + e.property : ''}`;
const itemLine = (e) => `- ${loc(e)} — ${e.reason || e.rule}${e.message ? ': ' + e.message : ''}`;
const pkgLine = [...Object.entries(effectiveVersions).map(pkgEntry), ...unparsedPackages].join('; ');

// --- short summary (stdout) --------------------------------------------------
const out = [];
out.push(`# Migration summary — ${basename(file)}`);
out.push('');
out.push(`Status: **${status}** | ${migratedTotal} activities migrated | ${leftClassic.length} left classic | ${attention.length} need attention | ${blockers.length} blockers${summary.outputPath ? ` | Output: ${summary.outputPath}` : ''}`);
if (frameworkChanged) out.push('Framework: Legacy → Windows');
if (pkgLine) out.push(`Packages: ${pkgLine}`);
if (customLine) out.push(`Custom extensions: ${customLine}`);
if (statusReason) out.push(`Reason: ${statusReason}`);
if (leftClassic.length) out.push(`Left classic (${leftClassic.length}): still run as classic; listed under "UIA not migrated" in ${outFile || 'the --out file'}`);
if (blockers.length) {
  out.push('', `## Blockers (${blockers.length})`);
  for (const b of blockers) out.push(`- **${b.rule}** — ${b.message}${b.file ? ` (${b.file})` : ''}`);
}
if (stepFailures.length) {
  out.push('', `## Step failures (${stepFailures.length}): the run continued without these steps`);
  for (const s of stepFailures) out.push(`- ${s.message}`);
}
if (attention.length) {
  out.push('', `## Needs attention (${attention.length})`);
  out.push(`- By reason: ${attentionByReason.map(([k, n]) => `${k} ×${n}`).join(', ')}`);
  out.push(`- By file: ${attentionByFile.slice(0, 5).map(([k, n]) => `${k} (${n})`).join(', ')}${attentionByFile.length > 5 ? `, … ${attentionByFile.length - 5} more files` : ''}`);
  if (attention.length <= INLINE_LIMIT) { for (const a of attention) out.push(`- ${a.file || '(project)'}${a.activity ? ': ' + a.activity : ''} — ${a.reasons.join('; ')}${a.messages[0] ? ': ' + a.messages[0] : ''}`); }
  else out.push(outFile ? `- Full list: ${outFile}` : '- Full list: rerun with --out <file.md>');
}
if (customRules.length) {
  out.push('', '## Custom extension rules (read their descriptions in tool.driver.rules)');
  for (const rule of customRules) out.push(customRuleLine(rule));
}
if (unknownRules.length) {
  out.push('', '## Rules outside the known families (read their descriptions in tool.driver.rules)');
  for (const [id, v] of unknownRules) out.push(`- ${id} [${v.level}] ×${v.count}`);
}
console.log(out.join('\n'));

// --- full report (file) --------------------------------------------------------
if (outFile) {
  const md = [];
  const section = (title, items, fmt) => {
    if (!items.length) return;
    md.push('', `## ${title} (${items.length})`);
    for (const it of items) md.push(fmt(it));
  };
  md.push(`# Migration report — ${basename(file)}`, '');
  md.push(`Status: **${status}** | ${migratedTotal} activities migrated | ${leftClassic.length} left classic | ${attention.length} need attention | ${blockers.length} blockers${summary.outputPath ? ` | Output: ${summary.outputPath}` : ''}`);
  if (frameworkChanged) md.push('Framework: Legacy → Windows');
  if (pkgLine) md.push(`Packages: ${pkgLine}`);
  if (customLine) md.push(`Custom extensions: ${customLine}`);
  if (statusReason) md.push(`Reason: ${statusReason}`);
  if (Object.keys(uia.migratedByType).length) md.push(`Migrated by classic type: ${Object.entries(uia.migratedByType).map(([t, n]) => `${t} ×${n}`).join(', ')}`);
  section('Blockers', blockers, (e) => `- **${e.rule}** — ${e.message}${e.file ? ` (${e.file})` : ''}`);
  section('Step failures (run continued without the step)', stepFailures, (e) => `- ${e.message}`);
  section('UIA not migrated', uia.notMigrated, itemLine);
  section('UIA partial', uia.partial, itemLine);
  section('Manual action required', actionRequired, itemLine);
  section('Per-file issues (type, load, parse, compile, validation, step)', typeIssues, itemLine);
  section('Productivity not migrated', productivity.notMigrated, itemLine);
  section('Productivity warnings', productivity.warnings, itemLine);
  section('UIA warnings (activity and property), informational', uia.warnings.filter((e) => !e.message.includes(ACTION_TAG)), itemLine);
  section('UIA workflow-level', uia.workflow, (e) => `- ${e.file || '(project)'} — ${e.rule}: ${e.message}`);
  section('Custom extension rules (read their descriptions in tool.driver.rules)', customRules, customRuleLine);
  section('Rules outside the known families (read their descriptions in tool.driver.rules)', unknownRules, ([id, v]) => `- ${id} [${v.level}] ×${v.count}`);
  md.push('', '## Rule counts', '| Rule | Level | Count |', '|---|---|---|');
  for (const [id, v] of Object.entries(byRule).sort((a, b) => b[1].count - a[1].count)) md.push(`| ${id} | ${v.level} | ${v.count} |`);
  writeFileSync(outFile, md.join('\n') + '\n', 'utf8');
}
