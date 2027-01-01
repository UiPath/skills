# SARIF Triage Guide

Turn a migrator SARIF log into a status, summary table, and stop decisions. Run the summarizer first; use this guide for interpretation and unclassified rules.

## Run the summarizer

```bash
node "<SKILL_DIR>/scripts/summarize-sarif.mjs" "<PROJECT_DIR>/.upgrade/analyze-latest.sarif" --out "<PROJECT_DIR>/.upgrade/analyze-latest.md"
node "<SKILL_DIR>/scripts/summarize-sarif.mjs" "<PROJECT_DIR>/.upgrade" --json
```

It accepts a `.sarif` file or folder (selecting the newest `*.sarif`), handles UTF-8/UTF-16 input including PowerShell 5.1 redirection, skips stray lines before JSON, and applies SARIF's default `warning` when `level` is missing; treating it as `note` hides warnings. Node is always present where `uip` is installed.

stdout reports status, counts (migrated, left classic, needs attention, blockers), blockers, and needs-attention items grouped by reason and file; items are inline only when there are ten or fewer. It does not print one line per activity. `failed` without blockers and every `unknown` include `Reason:`. `Step failures` lists whole steps that threw at warning level (`Step failed: <Step> - <exception>`); the run continued without them, and an extension step there migrated nothing in that run.

`Left classic` counts UIA activities not migrated; they compile and run as classic, and `--out` lists them under `UIA not migrated`. `Needs attention` counts activities, including partially migrated activities, activity/property warnings (annotated `[PostMigration Action Required]` in XAML), unmigrated or warned productivity results, and per-file type issues. A finding often has a bare rule ID carrying prose and a suffixed ID carrying its reason; pair them as bare versus suffixed at any level. Both lines count per activity and share the header denominator. `By reason` sums above it only when one activity has several distinct reasons, which counts under each.

`--out <file>` writes the full per-item report and rule counts; it and the tool HTML report are drill-downs. `--json` prints the full classification, including `effectiveVersions` (per package, from → to, `unchanged: true` when the project already had the target or newer version, and `requested` plus `minimum` when the tool raised a lower request to its minimum; compare `UiPath.UIAutomation.Activities` with `<UIA_VERSION>`), `attention.byReason`, `attention.byFile`, `leftClassic` in the same shape, and `uia.migratedItems`: one `{file, activity, guid, type}` per rewritten activity, used by the runtime verification guide to attribute failures.

## SARIF shape the tool produces

| Path | Content |
|---|---|
| `runs[0].tool.driver.rules[]` | `id`, `shortDescription.text`, `fullDescription.text`, `defaultConfiguration.level`, `helpUri` |
| `runs[0].results[]` | `ruleId`, `level` (`error` / `warning` / `note`), `message.text`, `locations[0].physicalLocation.artifactLocation.uri` (workflow file), `properties` |
| `results[].properties` (extension results) | `sourceActivity`, `destinationActivity`, `activityType`, `activityGuid`, `propertyName` |
| `runs[0].properties.outputPath` | `<OUTPUT_DIR>` for `upgrade` runs |
| `runs[0].invocations[0]` | Start and end time; the `.log` file is attached as the stdout artifact |

## Status mapping

Derive status from results, never the exit code:

| Status | Condition |
|---|---|
| `failed` | Any `error`-level result without a file location: the tool's stop rule (project load, restore, assembly load, project copy, or core step throw, reported as rule `ERROR` with `Step failed: <Step> - <exception>`). Also any project-level stop condition an extension reports at warning level, or a log without validation results carrying error-level results. |
| `partial` | Anything listed by the summarizer, whatever the result levels: an activity left classic, partially migrated, or migrated with a warning; a needs-attention item (per-file issue, ignored restore issue, action required, productivity warning, or warning/error from an unknown rule on a workflow file); or a whole step throwing at warning level (rule `WARNING`, no file). The UIA extension reports unmigrated activities (`UIAUTOMATION-ACTIVITY-MIGRATION-ERROR-<Reason>`) at note or warning level. A warning in no list—such as a version raised to the tool minimum or an extension summary line—is informational and does not make the run partial. |
| `success` | Only informational results and nothing left to do. |
| `unknown` | No results, or no validation result and no `PROJECT-COPY` without an error-level result. The summarizer names one of three causes in `Reason:`: project without workflows; whole Validate step failure (`Step failed: ValidateWorkflowStep`); or a newer build reporting validation under unknown rule IDs, listed outside known families. Handle exactly like `failed`: stop and report the reason. It has not occurred in any recorded run. |

`partial` is normal for a migration that did its job: present counts, not failure. The tool console is level-based and may call unmigrated activities success; the summarizer does not.

## Core rules: policy by category

Core rule sets change with the tool build; do not maintain a list. Interpret each rule using `fullDescription` in `tool.driver.rules` and `message.text`:

1. **Restore failures** (`RESTORE-MISSING-PACKAGE`, `RESTORE-INCOMPATIBLE-PACKAGE`, `RESTORE-CUSTOM-LIBRARY-MIGRATION-REQUIRED`): user-decision stop conditions in the SKILL.md Step 3 table.
2. **Error without file location**: the run stopped (project load, restore, assembly load, project copy, or core step throw, rule `ERROR` with `Step failed: <Step> - <exception>`). Status `failed`; show the message and `.log` path; stop.
3. **Per-file warning/error**: unresolved types, unrebuildable generated assemblies, unparseable/unloadable workflows, compilation/validation problems, or a workflow a step could not process (rule `ERROR` or `WARNING` with a file, message `Error processing workflow …`). Status `partial`; list each file and carry it into Step 5 verification. Such workflows were skipped by later steps, including activity migrators, and copied unchanged; report them as not migrated.
4. **Whole-step warning** (rule `WARNING`, `Step failed: <Step> - <exception>`, no file): the run continued without that step. For an extension, it migrated nothing in this run; report it under needs attention with its message, and do not infer from absent extension results that nothing needed migration.
5. **Notes**: framework flip, package moves (`RESTORE-PACKAGE-UPGRADE` and extensions' `*-PACKAGE-UPGRADE` / `*-PACKAGE-MIGRATION` rules), reference fixes, and validation success. Count them and include the package-version row only.

The summarizer applies these categories; its `status` and `blockers` already reflect them.

| Prefix | Extension | Guide |
|---|---|---|
| `UIAUTOMATION-*` | UI Automation | [packages/uia-guide.md § Hook 2](packages/uia-guide.md#hook-2--triage) |
| `<CLASSIC-ACTIVITY>-ACTIVITY-MIGRATION` (e.g. `SEND-EMAIL-ACTIVITY-MIGRATION`) | Mail, GSuite, Office 365 | [packages/mail-guide.md](packages/mail-guide.md), [packages/gsuite-guide.md](packages/gsuite-guide.md) |
| `MICROSOFT-*`, `UNSUPPORTED-MICROSOFT-ACTIVITY`, `ADD-OR-UPDATE-UIPATH-SYSTEM` | Microsoft.Activities.Extensions | [packages/microsoft-activities-guide.md](packages/microsoft-activities-guide.md) |

For Microsoft rules, the summarizer counts each `MICROSOFT-ACTIVITY-MIGRATION-SUCCESS` as migrated, each `UNSUPPORTED-MICROSOFT-ACTIVITY` as a needs-attention item named after the activity type in its message, and puts the two package notes on the `Packages:` line.

A result with `properties.customExtension: "<name>"` comes from an extension loaded with `--custom-extension`. The summarizer lists those rules under `## Custom extension rules` and the extensions on its `Custom extensions:` line; classify them by level, with the meaning their `shortDescription` gives ([custom-extension-guide.md § Reading its results](custom-extension-guide.md#reading-its-results)).

For an unknown rule, read `shortDescription` and `fullDescription` in `tool.driver.rules` and classify by level.

## Stop conditions

SKILL.md applies stop conditions: use the table in Step 3 after `analyze` and the paragraph in Step 4 after `upgrade`. Both key on this guide's `status`, `blockers`, `Reason:` line, and rule IDs. This guide adds no condition.

## What goes into the report

Use SKILL.md Step 6. This guide adds that the summarizer's short summary is report-ready (counts, by reason, by file, and inline items only when there are ten or fewer). Point to the `--out` file and tool HTML report for drill-down; never paste per-activity lists into chat for a project of any size.

## Reading results by hand

When the summarizer cannot run, run:

```bash
node -e "const s=JSON.parse(require('fs').readFileSync(process.argv[1],'utf8'));const c={};for(const r of s.runs[0].results){const k=r.ruleId+' ['+(r.level||'warning')+']';c[k]=(c[k]||0)+1}console.log(c)" "<PROJECT_DIR>/.upgrade/analyze-latest.sarif"
```

Never open the `.sarif` in the conversation unfiltered; large-project logs can be megabytes.
