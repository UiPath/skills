# Tool Behavior Guide

Facts about the Activity Migrator that neither `--help` nor the product documentation states, learned from the tool's source and from live runs. They hold for both forms of `<MIGRATOR>` (Step 0): `uip rpa project migrate`, which runs the migrator inside Helm and hands it its arguments, stdout, stderr and exit code unchanged, and the standalone `UiPath.Upgrade.exe`. For the list of commands and flags, the installed build is the only authority:

```bash
<MIGRATOR> analyze --help
```

Core options come first, then one block per active extension. A flag named anywhere in this skill but missing from that output does not exist in this build: do not pass it, and say so in the report.

## Option binding

- Core options (`--project-path`, `--output-path`, `--output-format`, `--orchestrator-*`, `--enabled-extensions`) accept both `--name value` and `--name=value`.
- Extension options: pass them as `--name=value`, the one form every extension accepts. The UIA options bind only that way: `--uia-package-version 25.10.39` parses without error and is silently ignored (the default stays; the symptom is the `UIAUTOMATION-PACKAGE-UPGRADE` message naming the default version), `--uia-package-version=25.10.39` binds. The Mail and GSuite options also bind space-separated (measured on 25.10.1: `--config`, `--mail-o365-package-version`, `--gsuite-package-version`); `--gsuite-config` could not be observed either way on a scope-based project (see the GSuite guide, Hook 3).

## Exit code

`0` for success, partial success, and failure alike: every exception inside a step, a crashed core step included, is caught and written into the SARIF as a result (rule `ERROR` or `WARNING`, message `Step failed: <Step> - <exception>`), and the log is still printed. Non-zero only when the command never ran, a rejected command line or a startup crash; then stdout holds no log and the one-line cause is on stderr. A refused `--custom-extension` is the same case: exit 1, one `Custom extension …` line per refusal on stderr, and the help text, not a log, on stdout ([custom-extension-guide.md § When it is refused](custom-extension-guide.md#when-it-is-refused)). Through `uip`, a failure of `uip` itself (Helm not found) also exits 1, with a JSON object holding `"Result":"Failure"` on stdout or stderr. Status comes from the SARIF results (see [sarif-triage-guide.md](sarif-triage-guide.md)).

## Output streams

- `--output-format sarif`: stdout is the SARIF 2.1.0 log, sometimes preceded by stray `info:` lines from extension steps. Redirect it to a file; the summarizer skips the leading lines, a raw JSON parse does not. Console logging is otherwise suppressed and no browser opens. The HTML report is still written; under `uip` the SARIF run's `htmlReport` property is its `file:///` link.
- `--output-format console` (the default): a text summary and the HTML report. Under `uip` the tool prints the report's `file:///` link and opens the browser only with `--open-report` (`bulk`: the combined report); the standalone archive opens it every time. Never use console output from the agent.
- stderr: normally empty. It carries the command-line validation errors and the `Error: <message>` line of a startup crash, the two cases where stdout holds no log at all. Steps 3 and 4 redirect it to `analyze-latest.err` / `upgrade-latest.err` in `.upgrade` so it survives a background run and can be read after the fact.

## The `.upgrade` folder

Created inside the source project on every run, `analyze` included. Files per run: `<project-name>-<UpgradeId>.sarif`, `<project-name>-<UpgradeId>.html`, `project-<UpgradeId>.log`; the `UpgradeId` is a per-run GUID. The skill adds `analyze-latest.sarif` and `upgrade-latest.sarif` by redirecting stdout there. The folder is never copied to the output project.

## Output folder

- `upgrade` writes to `--output-path`, default `<PROJECT_DIR>_Upgraded`.
- The tool never empties the output folder first. It copies file by file with overwrite, so when `MyProj_Upgraded` already exists from an earlier run, files that the current source no longer has (a deleted workflow, old screenshots) survive next to the new output. Use a folder that does not exist yet, or ask the user before deleting the old one (Step 1).
- A rerun from the unchanged source into the same folder gives the same result as a fresh folder.
- Contents: the source tree minus `.settings` and `.upgrade`, each workflow re-serialized from the migrated object model, `project.json` saved with the new framework and dependency versions. A workflow the pipeline could not load is copied unchanged with a warning.

## Package versions during restore

- Extension package pins run before restore and replace the dependency with an exact `[x.y.z]`.
- Every other dependency that is not Windows-compatible moves to the smallest compatible `major.minor` above its current version, highest patch. The tool does not chase the newest line.
- A pinned version that no reachable feed serves surfaces as `RESTORE-MISSING-PACKAGE`.
- Tenant feeds: without `--orchestrator-url`, `uip rpa project migrate` uses the tenant library feeds of the `uip login` session, for `analyze`, `upgrade` and `bulk` alike; the token travels in the environment, never on the command line. The standalone tool, or a run with no `uip login` session, falls back to the local Studio or Robot connection. With the URL, it needs a PAT or a confidential external application with `OR.Execution.Read`.
- The feeds are resolved once per command. `bulk` resolves them before its first project and hands them to every per-project run, so credentials are exchanged once and never reach a per-project command line; explicit credentials that fail stop `bulk` before the first project.
- Not logged in under `uip rpa project migrate`: the tool warns once, and every `RESTORE-MISSING-PACKAGE` note says the user is not logged in and should run `uip login`. Ask the user to run `uip login` themselves, then rerun the same command; never collect credentials for them.
- A NuGet feed that does not answer (unreachable, 401, 403) is reported once as a warning naming it, and is not searched again. `bulk` checks the configured feeds once, before its first project, and its projects search only the ones that answered.

## Orchestrator hand-off template

Secrets never pass through the agent (Critical Rule 6). Hand the user the complete command with placeholders:

```bash
<MIGRATOR> analyze --project-path "<PROJECT_DIR>" --output-format sarif --orchestrator-url "https://cloud.uipath.com/<ORG>" --orchestrator-tenant "<TENANT>" --orchestrator-pat "<PAT>" > "<PROJECT_DIR>/.upgrade/analyze-latest.sarif"
```

When `<MIGRATOR>` is `uip rpa project migrate`, prefer the form that keeps the PAT off the command line, the shell history and the process list: each `--orchestrator-*` option it is not given is read from an environment variable.

```powershell
$env:UIPATH_ORCHESTRATOR_URL = "https://cloud.uipath.com/<ORG>"; $env:UIPATH_ORCHESTRATOR_TENANT = "<TENANT>"; $env:UIPATH_ORCHESTRATOR_PAT = "<PAT>"
<MIGRATOR> analyze --project-path "<PROJECT_DIR>" --output-format sarif > "<PROJECT_DIR>/.upgrade/analyze-latest.sarif"
```

## Extensions

- Loaded from `Extensions/<Name>/` next to the executable; all discovered extensions are enabled by default. A custom extension is loaded only from a `--custom-extension` path and is then treated like a built-in one by the three options below, by its `Name` ([custom-extension-guide.md](custom-extension-guide.md)). `--enabled-extensions`, `--disabled-extensions`, and `--disable-all-extensions` are mutually exclusive; do not filter unless a package guide says so.
- The UIAutomation extension holds no conversion rules. It loads the migration service shipped inside the target UIAutomation package, so what migrates depends on the pinned package version, not on the tool build.
- Extension activity migrators run after workflows load into the object model; package pins run before restore; the UIAutomation finalizer runs after the project copy and writes `<OUTPUT_DIR>/.screenshots/`.

## bulk

```bash
<MIGRATOR> bulk --path "<ROOT>" --command analyze
node "<SKILL_DIR>/scripts/summarize-sarif.mjs" "<ROOT>/repository-analyze-results.sarif"
```

- `bulk` has its own, smaller option set: `--path`, `--command analyze|upgrade`, `--verbose`, `--output-path` (upgrade only; each project lands in `<OUTPUT>/<project-folder-name>`), the `--orchestrator-*` options, the three extension-management options, and `--custom-extension`. It rejects `--output-format` and every extension option such as `--uia-package-version`; children run with the extensions' built-in defaults, so the target UIAutomation version cannot be chosen in bulk mode.
- Its stdout is a text log, not SARIF. Children are started with `--output-format sarif` internally; `bulk` merges their logs into `<ROOT>/repository-<command>-results.sarif` plus an HTML twin, and each project still gets its own `.upgrade/` folder. Read the merged `.sarif` with the summarizer.
- No dependency ordering: a consumer migrated before its library fails restore. Use `bulk` with `analyze` to survey a repository; run `upgrade` per project, libraries first, which also restores the ability to pass `--uia-package-version=`.
