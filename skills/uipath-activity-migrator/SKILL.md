---
name: uipath-activity-migrator
description: "UiPath Activity Migrator — migrate Windows-Legacy RPA projects (`targetFramework: Legacy`, classic `ui:` activities) to the Windows framework and rewrite UiPath's own classic activities into their modern UiPath counterparts with `uip rpa project migrate`/`UiPath.Upgrade.exe`. Windows only. Third-party or custom packages are not rewritten, only version-moved. Acquires the tool, resolves the target UIAutomation line, runs analyze then upgrade into a sibling folder, verifies with `uip rpa build`, triages the SARIF. Classic UI Automation→modern UIA, Outlook classic→Microsoft 365, GSuite classic→modern, Microsoft.Activities.Extensions→Invoke Code. Also the post-migration fix for migrated projects whose expression-selector targets fail or silently report not-found. Authoring or editing Legacy `.xaml`→uipath-rpa. Migration-readiness review without running the tool→uipath-review. Post-migration failures with neither marker nor annotation→uipath-troubleshoot. Maestro `instance migrate`→the Maestro skills."
when_to_use: "User says 'migrate activities', 'migrate UiPath activities', 'classic UiPath activities to modern', 'migrate this project', 'upgrade from Windows-Legacy', 'convert classic to modern activities', 'modernize this workflow', 'run the Activity Migrator', 'UiPath.Upgrade.exe', 'legacy to Windows', 'activity migration report', 'post migration fix', 'check always returns false after migration', 'could not find the UI element after migration'. NOT for `uip solution deploy upgrade`."
---

# UiPath Activity Migrator

Drive Activity Migrator end to end: acquire, analyze, upgrade, verify, and report. It moves Windows-Legacy projects to Windows and rewrites classic UiPath activities to modern equivalents; third-party and custom packages are only moved to a Windows-compatible version by restore. It runs without Studio, on Windows only: through `uip rpa project migrate` (Helm), else as the public archive's `UiPath.Upgrade.exe`, which requires the .NET Desktop Runtime targeted by its build.

<!--skill-flavor:host-availability-extra:start-->

<!--skill-flavor:host-availability-extra:end-->

> **Read referenced files in full.** Before `analyze`, read the whole package guide for every classic package used by the project (see [Package Routing](#package-routing)); guides add flags, config, triage, and post-migration steps unknown to the core workflow.

`<SKILL_DIR>` contains SKILL.md; `<PROJECT_DIR>` is the absolute folder containing `project.json`; `<OUTPUT_DIR>` is the absolute migrated sibling, `<PROJECT_DIR>_Upgraded` by default. `uip rpa` rejects relative paths.

## When to Use This Skill

- User wants to **migrate**, **upgrade**, **convert**, or **modernize** a Windows-Legacy project or its classic UiPath activities
- User wants classic UiPath **UI Automation** activities rewritten as their modern counterparts
- User wants to **run the Activity Migrator** or mentions `UiPath.Upgrade.exe`
- User wants a **migration dry run** or **migration report** produced by the tool (`analyze`)
- User wants classic **Outlook** mail, classic **GSuite**, or **Microsoft.Activities.Extensions** activities migrated
- User wants a **post-migration fix** for an already-migrated project: expression-selector targets that fail at runtime or silently report not-found, or `[PostMigration Action Required]` annotations. The skill owns the failure while the failing target or an enclosing construct carries one of three signals: the `.ToStringWithDelimiter()` marker, a `[PostMigration Action Required]` line, or a `by uipath-activity-migrator` line (Rule 12); otherwise uipath-troubleshoot does

Do not use for Legacy authoring/editing (uipath-rpa, Legacy mode), non-tool readiness review (uipath-review), migrated failures lacking those signals (uipath-troubleshoot), `uip solution deploy upgrade`, or Maestro `instance migrate`.

## Critical Rules

1. **Windows only.** Check the OS before anything else. On macOS or Linux, stop and tell the user to run the migration from a Windows machine that holds the project.
2. **Never run the tool in console mode.** Always pass `--output-format sarif` and redirect stdout to a file. Console mode prints no machine-readable result, and the archive's build opens the HTML report in the browser. Pass `--open-report`, which opens it, only when the user asks to see the report. Diagnostic runs too: read the SARIF, the `.err` file and the `project-<id>.log` under `<PROJECT_DIR>/.upgrade`, never a console or `-v` rerun.
3. **Never trust the exit code.** The tool exits 0 whether the migration succeeded, partially succeeded, or failed. Status comes only from the SARIF results, classified per [sarif-triage-guide.md](references/sarif-triage-guide.md).
4. **Analyze before upgrade, every time.** Run `analyze`, triage it, and only then run `upgrade`. When the analyze triage shows no stop condition, proceed to `upgrade` without asking, unless the user asked only for an analysis, a report or a plan: then stop after the triage, present the findings with the proposed treatment of each needs-attention item, and run `upgrade` only on the user's go. Any request whose deliverable is information rather than a migrated project counts as that: analysis, report, plan, dry run, "can this be migrated", "what would change"; when the wording leaves it open, ask one yes/no before `upgrade`. Rule 13 governs a treatment the user chooses there. One exception: a Step 4 rerun that the build guide or a package guide prescribes with an added flag reuses the Step 3 analyze; it counts as one build-fix iteration (Rule 10).
5. **Never write into the source project.** `upgrade` writes to a fresh sibling folder. Never point `--output-path` at `<PROJECT_DIR>`, never copy the output back over the source, never delete the source, and never edit a file in it, `project.json` included. This holds for every source project the task touches, including a library's source project. Two folders inside the source are the only exception: `.upgrade/`, which holds the tool's reports and the logs, summaries and config files this skill's steps write there, and `.local/`, the tool's restore cache.
6. **Never pass secrets through the agent.** Do not type `--orchestrator-pat` or `--orchestrator-application-secret` values yourself. When a tenant feed is required, rely on the `uip login` session or the local Studio or Robot connection; if neither serves it, hand the user the complete command with `<PLACEHOLDER>` values to run themselves.
7. **Resolve the target UIAutomation package line explicitly.** When the project uses `UiPath.UIAutomation.Activities`, resolve the latest stable patch of a release line per [Step 2](#step-2--resolve-the-target-package-line) and pass it as `--uia-package-version=<UIA_VERSION>`. Extension options bind only in the `--name=value` form; the space-separated form parses without error and is silently ignored. Accept the tool default only when the feed is unreachable, and say so in the report. The target version is settled before the migration runs; the skill never edits package versions on the output afterwards to reach it.
8. **Verify with the modern CLI.** Migration is not done until `uip rpa build` passes on `<OUTPUT_DIR>`, or the remaining errors are reported as needs-attention items after the bounded fix loop in [build-verification-guide.md](references/build-verification-guide.md). Every `uip rpa` command this skill runs unsets `UIPATH_STUDIO_PID` in its shell's syntax: bash, the Bash tool on Windows included, prefixes `env -u UIPATH_STUDIO_PID`; PowerShell puts `$env:UIPATH_STUDIO_PID = $null;` before `uip` in the same command, since a separate tool call is a new process. Neither form works in the other shell, and an empty string does not unset it. A subagent brief passes this rule on with the commands, so the subagent writes its own shell's form; never drop it. [runtime-verification-guide.md](references/runtime-verification-guide.md) says why.
9. **Libraries first.** When analyze reports `RESTORE-CUSTOM-LIBRARY-MIGRATION-REQUIRED`, stop. Tell the user to migrate and publish that library to the feed before migrating this project. The tool cannot order dependencies.
10. **Bounded loops.** At most 3 build-fix iterations in Step 5. Then report what remains.
11. **Never run the migrated project unasked.** The runtime check of Step 6 runs only after the user answers yes to its one question. An earlier explicit request to run the migrated project, given in the same task, counts as that yes, and the question is then not asked. Every fix and every rerun after it happens only through the runtime guide's fix and rerun loop, each behind one yes/no; outside that loop the check only observes. It runs in the headless Studio, never in the Studio the user has open (Rule 8).
12. **Mark every edit.** Every construct the skill edits or adds outside the tool, in the post-migration fix guide, the build loop, the runtime loop, a plan treatment or an edit delegated to the RPA authoring skill, carries the annotation line `Remediated by uipath-activity-migrator on <YYYY-MM-DD>: <what changed>` in its `sap2010:Annotation.AnnotationText` attribute, never in an XML comment, which Studio drops on save. It replaces the matching `[PostMigration Action Required]` line when there is one and is added as a new annotation otherwise; when the edit removes a construct, the construct that takes its place carries the line. Write it as part of the edit itself, so an undone fix loses it with the backup restore and a standing fix keeps it whatever happens next. One exception: a construct whose only edit is the fix guide's rewrite of an annotation line to `Verified healthy by uipath-activity-migrator` carries that line as its mark and gets no Remediated line. A later failure at a construct carrying either line is this skill's to diagnose.
13. **Plan-mode treatments.** When the user asked for a plan (Rule 4), the treatment their go names is the edit, even when it differs from the one proposed, and the go is its yes: it goes through the runtime guide's fix and rerun loop as a `requested` fix, edit 1, applied before the first run when the go names everything it needs ([Step 5a](#step-5a--apply-a-plan-chosen-treatment-before-the-run)) and right after the run that supplies a missing name otherwise. A proposal leaves open any name only a run can reveal, such as the exception an activity actually throws ("retype the Catch to the exception the run reports"); it never guesses one, and a treatment no run informs is reported as a needs-attention item. The plan names the remaining steps as this file names them, upgrade, build, the opt-in runtime check with `uip rpa run`, and never calls any of them a debug run or a debug session.
14. **Sources.** A name or fact a proposal or an edit needs beyond the two projects' files, the run log and this skill's guides comes from two places only: the packages the latest analyze or upgrade run resolved, read as documentation and file names under `%USERPROFILE%\.nuget\packages\<package>\<version>\` for `<UIA_VERSION>` and the versions in that run's `.local/AllDependencies.json` (`<PROJECT_DIR>/.local/` after analyze, `<OUTPUT_DIR>/.local/` after upgrade); and the one page a `[PostMigration Action Required]` annotation on the construct links, that page alone and nothing it links to. Never another cached version, never the web beyond that page, never the contents of a binary, never a program written to read assembly metadata. Validate and build confirm every name an edit introduces, so a candidate is enough to propose. This holds from the first proposal, a plan treatment included.
15. **Never download the tool unasked.** It guards only the archive fallback: `uip` downloads nothing. The acquisition script fetches `UiPath.Upgrade.exe` only on `--install` (or `--force`), and the skill passes that flag only after the user chose the download in Step 0's install question, asked once per task when the script reports `missing`. An earlier explicit request in the same task to download or install the tool counts as that choice, and so does the user's go to a re-download after a `verify-failed` result; the question is then not asked. Never pass the flag on your own to get past a `missing`, `offline-missing` or `verify-failed` result, and never set `UIPATH_ACTIVITY_MIGRATOR_OFFLINE`, `UIPATH_ACTIVITY_MIGRATOR_URL` or `UIPATH_ACTIVITY_MIGRATOR_DIR` beyond the value the user named: those variables carry a decision of the user or their administrator.

## Workflow

**Fix-only entry.** When the user asks to fix or scan an already-migrated project, or reports a UI failure in one, do not use the steps below. Grep XAML for `ToStringWithDelimiter`, `PostMigration Action Required`, and `by uipath-activity-migrator`. If the failing construct and ancestors have none, or a project-wide request has no file with any signal, hand it to uipath-troubleshoot with that result: do not build or run. Otherwise run [uia-post-migration-fix-guide.md](references/uia-post-migration-fix-guide.md) with that project as `<MIGRATED_DIR>`, build using [build-verification-guide.md](references/build-verification-guide.md), offer runtime verification using [runtime-verification-guide.md](references/runtime-verification-guide.md) with `<MIGRATED_DIR>` as `<OUTPUT_DIR>`, and report once in the fix guide's Output shape. Do not resolve versions, run package hooks, or use the Step 6 template.

### Step 0 — Preflight and acquire the tool

Run the acquisition script with `node` (works in Bash and PowerShell):

```bash
node "<SKILL_DIR>/scripts/ensure-migrator.mjs"
```

It first tries `uip rpa project migrate version` (Helm; no download/runtime check), then archive `UiPath.Upgrade.exe` (without a flag it only verifies a cached copy; it never downloads, Rule 15). Its final stdout line is one JSON object. Allow at least 10 minutes because the first `uip` call after a CLI update copies Helm. Other shell commands assume Git Bash; only Rule 8 has a PowerShell form. If the user named the tool folder, set `UIPATH_ACTIVITY_MIGRATOR_DIR` on this command from the first run.

Apply this result list:

- `ok`, user-named folder, `source` other than `env`: the variable was missing; rerun with it and apply this list again.
- `ok`, `source: uip`: `<MIGRATOR>` = `env -u UIPATH_STUDIO_PID uip rpa project migrate` (Rule 8; PowerShell: `$env:UIPATH_STUDIO_PID = $null; uip rpa project migrate`, same command); record `version`.
- `ok`, other `source`: archive; `<MIGRATOR>` is the `command` field in double quotes; record `version`. If `update: true`, say once that a newer build exists and rerunning with `--install` installs it; do not ask/install.
- `missing`: neither `uip` (see `uipMessage`) nor an archive copy has the tool; ask the install question in [acquisition-guide.md § Install question](references/acquisition-guide.md#install-question) once and follow that section.
- `error`, `code: not-windows` (from `uip` or the script): apply Rule 1 and stop.
- `error`, `code: runtime-missing`: archive only; relay the script message naming the fix and stop.
- `error`, `code: offline-missing`: the machine is configured never to download. Relay the message and manual steps from [acquisition-guide.md § Manual placement](references/acquisition-guide.md#manual-placement); do not offer download; stop.
- `error`, `code: download-failed`: relay the message with each downloader error and manual steps from [acquisition-guide.md § Manual placement](references/acquisition-guide.md#manual-placement); stop.
- `error` with `env`: archive only; prefix its assignment, unaltered, to this script and every later `<MIGRATOR>` command (PowerShell: `$env:<NAME> = '<value>';` in the same command), then rerun.
- Any other `error`: show `message` and stop.

Relay any `uipMessage` with an error; fixing `uip` ([§ Helm through uip](references/acquisition-guide.md#helm-through-uip)) makes the archive unnecessary. Read this build's flags once for Steps 3–4:

```bash
<MIGRATOR> analyze --help
```

Only the flags it lists exist: pass a guide-named flag only when listed; its absence is not a finding, a note or a report item. A flag the help lists but no guide names may be used only when its help directly addresses a problem this run has shown (a specific SARIF result or build error), as `--name=value`, and must be reported. Never one that changes what migrates or which extensions run; those are passed only on the user's request. Help does not define option binding, exit codes, streams, or folders; see [tool-behavior-guide.md](references/tool-behavior-guide.md). Tell the user in one line the version, whether it runs as `uip` (Helm) or the exe path, and any `uipMessage`.

### Step 1 — Discover the project

1. Resolve `<PROJECT_DIR>` as the folder containing `project.json`; if several exist under the working directory, ask which unless named. For several user-named or bulk projects, run Steps 2–5 one at a time, libraries first, then one Step 6 multi-project report. For "migrate everything in this repo," see [tool-behavior-guide.md § bulk](references/tool-behavior-guide.md#bulk).
2. Read `project.json`; record `targetFramework`, `expressionLanguage`, and `dependencies`. `Legacy` or absent is primary; `Windows` projects still qualify when they hold classic activities; tell the user the framework step will be a no-op.
3. Match dependencies to [Package Routing](#package-routing) and read every matching guide in full.
4. Set `<OUTPUT_DIR>` to the user's choice or `<PROJECT_DIR>_Upgraded`. If it exists, ask whether to delete it or use a different name; never silently reuse because the tool merges into it.
5. If under git, run `git status --short`, mention uncommitted changes, and do not commit/stash. Tool-created `.upgrade/` and `.local/` become untracked; mention that.

### Step 2 — Resolve the target package line

Only for `UiPath.UIAutomation.Activities`; rationale/details: [packages/uia-guide.md § Resolve the target line](references/packages/uia-guide.md#resolve-the-target-line).

1. If the user named a line or version ("migrate to 26.10", "use 25.10.40"), resolve that and skip the question. Reject versions below [uia-guide.md § Version gates](references/packages/uia-guide.md#version-gates)' minimum, state the minimum, and ask for another; Step 3 enforces it too.
2. Otherwise use the official UiPath NuGet feed; no project/login is needed. Do not use `uip rpa packages versions` because its headless Studio host cannot open Legacy projects:

   ```bash
   node "<SKILL_DIR>/scripts/resolve-package-lines.mjs" --package UiPath.UIAutomation.Activities --min 25.10.21
   ```

   It returns the two newest LTS (`<year>.10`) lines at highest stable patch; newest is `recommended`.
3. Ask once with `AskUserQuestion`, newest first and `(Recommended)`, options `<line>.x → <version>`. Say once that a package version runs only on Studio and robots at or above the minimum its release notes list, so the older line is the safe pick when the fleet is behind. The project's `studioVersion` field is not a signal: it records the Studio that last saved the Legacy project. If deferred, use recommended.
4. On script `error` (feed unreachable), pass no version and do not ask; use the tool default reported in Step 3 and append `(tool default, feed unreachable)` to the report version.

Record `<UIA_VERSION>`.

### Step 3 — Analyze

Build `<PACKAGE_FLAGS>` from every Step 1 guide's Hook 1, then run:

```bash
mkdir -p "<PROJECT_DIR>/.upgrade"
<MIGRATOR> analyze --project-path "<PROJECT_DIR>" --uia-package-version=<UIA_VERSION> --output-format sarif <PACKAGE_FLAGS> > "<PROJECT_DIR>/.upgrade/analyze-latest.sarif" 2> "<PROJECT_DIR>/.upgrade/analyze-latest.err"
node "<SKILL_DIR>/scripts/summarize-sarif.mjs" "<PROJECT_DIR>/.upgrade/analyze-latest.sarif" --out "<PROJECT_DIR>/.upgrade/analyze-latest.md"
```

Omit `--uia-package-version` with no UIA dependency or tool-default fallback; never pass an empty value. Show the summarizer short summary as-is (status, counts, blockers, `Reason:` for failed-without-blockers/unknown, step failures, and needs attention by reason/file); it writes the full report to `--out`.

Read the `UiPath.UIAutomation.Activities` entry on the summarizer's `Packages:` line. Its `to` value, the version after `→` or the one marked `(unchanged)`, is what `<OUTPUT_DIR>/project.json` will hold. Decide by what the entry says, first matching row wins:

| `Packages:` entry | Meaning | Action |
|---|---|---|
| `to` equals `<UIA_VERSION>` | The flag bound | Continue |
| Step 2 fell back, no flag was passed | Tool default | Set `<UIA_VERSION>` to the `to` value now; the report line carries "(tool default, feed unreachable)" |
| `(requested <UIA_VERSION>, raised to the tool minimum <Y>)` | The tool refused the version and used its minimum | Tell the user `<UIA_VERSION>` cannot be used and `<Y>` is the lowest possible; ask whether to migrate to `<Y>` or abort. On yes, `<UIA_VERSION>` is `<Y>` from here on; the analyze results already describe that version, so no rerun is needed. Never compensate by editing package versions on the output afterwards |
| `<Y> (unchanged)` with `<Y>` above `<UIA_VERSION>` | The project already holds a newer version; the tool keeps it | Set `<UIA_VERSION>` to `<Y>` and say so in the report |
| `to` differs from `<UIA_VERSION>` and nothing above applies | The flag did not bind, almost always the space-separated form (`--uia-package-version 25.10.39`), which the tool accepts and ignores | Fix the command to the `=` form and rerun analyze |

Then apply the stop conditions:

| Analyze outcome | Action |
|---|---|
| No stop condition | Continue to Step 4 without asking. When the user asked only for an analysis, a report or a plan (Rule 4), stop here instead: present the summary with the proposed treatment of each needs-attention item, and continue to Step 4 only on the user's go. A treatment the user chose there that edits the output follows Rule 13. |
| `RESTORE-MISSING-PACKAGE` / `RESTORE-INCOMPATIBLE-PACKAGE` | Stop. Explain which package, offer the Orchestrator-feed command with placeholders (Rule 6) or `--ignore-missing-dependencies` with its consequences. Rerun analyze after the user acts. |
| `RESTORE-CUSTOM-LIBRARY-MIGRATION-REQUIRED` | Rule 9. Stop. |
| Package guide stop condition | Follow the guide. |
| Summarizer exits 2 (`cannot parse`, `no .sarif files`, `failure reported by uip`) | The tool wrote no log: it died or rejected the command line. On `failure reported by uip`, the migrator never ran: rerun Step 0. Otherwise read `<PROJECT_DIR>/.upgrade/analyze-latest.err` and the exit code, fix the cause, rerun analyze. A crash is not yours to fix: stop and report it with the `.err` content. |
| `status: failed` or `status: unknown` for any other reason | Stop. Show the blockers or the `Reason:` line and the `.upgrade` log path. Never continue to Step 4. |

### Step 4 — Upgrade

Use the same flags as analyze plus output:

```bash
<MIGRATOR> upgrade --project-path "<PROJECT_DIR>" --output-path "<OUTPUT_DIR>" --uia-package-version=<UIA_VERSION> --output-format sarif <PACKAGE_FLAGS> > "<PROJECT_DIR>/.upgrade/upgrade-latest.sarif" 2> "<PROJECT_DIR>/.upgrade/upgrade-latest.err"
node "<SKILL_DIR>/scripts/summarize-sarif.mjs" "<PROJECT_DIR>/.upgrade/upgrade-latest.sarif" --out "<PROJECT_DIR>/.upgrade/upgrade-latest.md"
```

Confirm `<OUTPUT_DIR>/project.json` exists and `targetFramework` is `Windows`. On `failure reported by uip`, rerun Step 0. If parsing fails or status is `failed`/`unknown`, report and stop; output may be partial, so a rerun starts with Step 1 item 4's question. Do not retry with different flags unless a package guide says so.

### Step 5 — Verify

Follow [build-verification-guide.md](references/build-verification-guide.md); use absolute `<OUTPUT_DIR>`, never `.`:

```bash
env -u UIPATH_STUDIO_PID uip rpa build "<OUTPUT_DIR>" --output json
```

On pass continue. On failure validate offending files, fix per the guide, and rebuild for at most 3 iterations (Rule 10). A package guide may require Step 4 with an extra flag instead of a hand fix. If `uip` is unavailable, skip verification and say so prominently in the report.

### Step 5a — Apply a plan-chosen treatment before the run

Only when the plan's go named a treatment the output can carry before any run (Rule 13); a treatment that needs a name the run reveals waits for Step 6's run and enters the loop there. Before touching the file:

1. Open [runtime-verification-guide.md § Fix and rerun loop](references/runtime-verification-guide.md#fix-and-rerun-loop): the treatment is its row (a), edit 1, source `requested`.
2. Back the file up to `<PROJECT_DIR>/.upgrade/runtime-fixes/1/<relative path>` as that loop's step 3 says.
3. An edit that adds or replaces an activity or changes control flow is authoring: it goes to the RPA authoring skill's subagent with the brief the loop's Limits sub-step defines, and comes back checked as that sub-step says. Any other edit is made directly.
4. Validate and build with the loop's step 3 commands. Nothing runs here; the run is Step 6's.

### Step 6 — Post-migration and report

1. Run every matching package guide's Hook 3 (annotations, delegated fixes, manual follow-ups).
2. A treatment the plan's go named that needed nothing from the run was applied in Step 5a. When [runtime-verification-guide.md](references/runtime-verification-guide.md) permits, ask the runtime check's one yes/no (default no; do not propose a time limit). On yes, run as directed, attribute failures by its table, offer its fix/rerun loop for migration-related failures, and fill the Runtime check block.
3. Report once after the runtime answer and all run/fix loops. Include only actionable decisions:
   1. Success is one counts line. Detail exists only for what needs attention, grouped, never one line per activity, and only under Needs attention; never repeat it elsewhere.
   2. `<L>` is summarizer left-classic count. Left-classic activities are not defects: they are only the `<L>` count and entries in the full list. Never name them anywhere in the report (not under Needs attention, not in Next steps, not after the last block).
   3. `<M>` is built in this order:
      1. Start with the summarizer's needs-attention items.
      2. Remove items whose report key (file + tool-reported DisplayName; generated cards use wrapped child, not card) matches a fix-guide `fixed`/`healthy` finding, one item per finding, never per annotation line rewritten; a finding that matches no item removes nothing. Fixed items appear under Fixes applied; healthy items nowhere.
      3. Add open Hook 3 items and unfixed Step 5 errors.
      4. Add open defects from skill edits.
      `<M>` is never below zero; derive reason/file lines from remaining items.
   4. `<status>` is copied from the summarizer. Promote `partial` to `success` only when both `<L>` and `<M>` are zero. If `<L>` > 0 keep `partial`; never promote `failed`/`unknown`.
   5. State only tool/build findings: no runtime speculation, mechanics, change table, checked-and-left-alone items, or validation restatement. Name a replacement only when the tool names it.
   6. Use exactly these blocks and nothing else: no lead-in line, no sentence between blocks, no closing paragraph, whatever it explains.

```markdown
## Migration result: <status>
<N> activities migrated, <L> left classic, <M> need attention, build <passed|failed|not verified>. Output: <OUTPUT_DIR>. UIAutomation <from> → <UIA_VERSION>.   <- append " (tool default, feed unreachable)" after the version when Step 2 fell back
Full list: <PROJECT_DIR>/.upgrade/upgrade-latest.md · Tool report: <PROJECT_DIR>/.upgrade/<name>-<id>.html   <- only when L + M > 0; left-classic activities still run as classic and are listed there

### Needs attention (<M>)            <- only when M > 0
- By reason: <reason> ×<n>, <reason> ×<n>
- By file: <file> (<n>), <file> (<n>), … <k> more files
<items inline only when M ≤ 10: - <file>: <activity> — <what to do>>

### Fixes applied (<F>)              <- only when the post-migration fix or runtime loop edited the output
- <file>: <activity> — <what was changed>   <- one line per construct changed, no sub-bullets; constructs one confirmation covered share the fix number; loop fixes end with (fix <n>, fix guide | annotation | hypothesis | requested)
- <k> annotations rewritten to Verified healthy (no structural change)   <- one line, only when k > 0

### Runtime check                    <- only when the user said yes
<Passed in <duration> | Passed on run <n> after <k> <fix or fixes> | Failed at <file>: <activity> — <exception type>: <first line of message>, after <k> <fix or fixes>, <u> undone | Stopped at <last logged step> | Not started: <reason>>   <- this line only; no workflow output
- <migration-related | not migration-related>: <why>. <what to do>     <- only when failed

### Next steps                       <- these lines only; when runtime check did not run, one line saying so and why (declined, build failed, `uip` missing, routing, library); never restate Needs attention
- Open <OUTPUT_DIR> with Studio 2024.10 or later and run the main workflow once in Debug.   <- drop the Debug clause when runtime check passed
- <package-specific runtime prerequisites, only when a package guide lists one>
```

For several projects, repeat the result, status, Full list, Needs attention, Fixes applied, and Runtime check per project in migration order, with the project folder name on the heading, `## Migration result: <project>: <status>`. Close with one `### Next steps`; its Studio line names every `<OUTPUT_DIR>`, and each applicable package line appears once.

## Package Routing

Use only `project.json` dependencies; do not pre-scan XAML. Each guide has Hook 1 (flags/config), Hook 2 (extension SARIF triage), and Hook 3 (post-migration). Adding a package requires one guide with all three hooks and one row.

| Dependency in `project.json` | Extension name (`--help`) | Guide |
|---|---|---|
| `UiPath.UIAutomation.Activities` | `UiAutomationActivities` | [packages/uia-guide.md](references/packages/uia-guide.md) |
| `UiPath.Mail.Activities` | `MailActivities` | [packages/mail-guide.md](references/packages/mail-guide.md) |
| `UiPath.GSuite.Activities` | `GSuiteActivities` | [packages/gsuite-guide.md](references/packages/gsuite-guide.md) |
| `Microsoft.Activities.Extensions`, `Microsoft.Activities` | `MicrosoftActivitiesExtension` | [packages/microsoft-activities-guide.md](references/packages/microsoft-activities-guide.md) |

Framework flip, restore, reference fixing, and type checking are core for every project.

## Reference Navigation

| File | Read when |
|---|---|
| [acquisition-guide.md](references/acquisition-guide.md) | Step 0 reports `missing`/fails, machine is offline/behind proxy/administrator-managed, or user asks tool location/update |
| [tool-behavior-guide.md](references/tool-behavior-guide.md) | Help cannot establish option binding, exit code, streams, `.upgrade`/output folders, restore selection, Orchestrator hand-off, or `bulk` |
| [sarif-triage-guide.md](references/sarif-triage-guide.md) | Every analyze/upgrade: status mapping, core rule IDs, summarizer |
| [build-verification-guide.md](references/build-verification-guide.md) | Step 5 build/validate loop, warnings, fix policy |
| [runtime-verification-guide.md](references/runtime-verification-guide.md) | Step 6 opt-in run, verdict/attribution, baseline, fix/rerun loop |
| [uia-post-migration-fix-guide.md](references/uia-post-migration-fix-guide.md) | `.ToStringWithDelimiter()` markers (UIA Hook 3) or post-migration fix request on an already-migrated project |
| [packages/uia-guide.md](references/packages/uia-guide.md) | `UiPath.UIAutomation.Activities` dependency |
| [packages/mail-guide.md](references/packages/mail-guide.md) | `UiPath.Mail.Activities` dependency |
| [packages/gsuite-guide.md](references/packages/gsuite-guide.md) | classic `UiPath.GSuite.Activities` dependency |
| [packages/microsoft-activities-guide.md](references/packages/microsoft-activities-guide.md) | `Microsoft.Activities.Extensions` or `Microsoft.Activities` dependency |
| `scripts/ensure-migrator.mjs` | Step 0 |
| `scripts/summarize-sarif.mjs` | Steps 3–4; Node script, no dependencies |
| `scripts/resolve-package-lines.mjs` | Step 2/package guides; official-feed release lines, no project/login |

## Anti-patterns

- Downloading or updating `UiPath.Upgrade.exe` without the user's choice in the install question (Rule 15)
- Running `<MIGRATOR>` without `--output-format sarif`, or reading its exit code as a verdict
- Running `upgrade` without an `analyze` triage first, or pointing `--output-path` at the source project
- Pasting a PAT or client secret into a command line
- Hand-converting classic activities in XAML instead of letting the tool do it, or "finishing" activities the tool left classic by rewriting them blind
- Reworking or "improving" a selector that carries the `.ToStringWithDelimiter()` marker instead of running the post-migration fix procedure; the defect is structural and the rewrite destroys the variable binding
- Accepting the tool's default UIAutomation version when the feed was reachable
- Passing an extension option space-separated (`--uia-package-version 25.10.39`); only `--uia-package-version=25.10.39` binds
- Raising the UIAutomation package on the migrated output with `uip rpa packages install` to reach the requested line instead of fixing the flag or asking the user
- Resolving package versions with `uip rpa packages versions` against a Legacy project; the headless Studio host cannot open it
- Pre-scanning the XAML for classic activities (`grep` on `<ui:` prefixes) before or after `analyze`; the SARIF is the only complete inventory, and the `ui:` prefix also covers System and Excel activities
- Skipping the package guides and passing no package flags for a project that uses Outlook classic or GSuite classic activities
- Declaring success because `upgrade` finished, without `uip rpa build` on the output
- Reporting `build passed` before `uip rpa build` returned its JSON, for instance when the host handed a long-running command back before it finished
- Running the migrated project without the user's yes, or repairing and rerunning outside the runtime guide's fix and rerun loop; every fix and every rerun sits behind one yes/no. The runtime check's other anti-patterns are in [runtime-verification-guide.md § Anti-patterns](references/runtime-verification-guide.md#anti-patterns), read with that guide
- Editing the SARIF summary by hand instead of rerunning the summarizer after a rerun
- Researching a fix on the web, in a cached package version the project did not resolve, or by reading binaries; the resolved packages' docs and the annotation's own page are the only sources (Rule 14)
- Padding the report with checks that found nothing, a classic-to-modern mapping table, or guesses about how the migrated activities will behave at runtime. Typical offenders: "both edited files validate with 0 errors", "left alone (valid cross-window probes)", "the project now mixes two package lines", "the framework step was a no-op", a closing paragraph that names the activities left classic and explains why they stayed classic
