# Tool Behavior Guide

Facts about the Activity Migrator not stated by `--help` or product documentation, from source and live runs. They apply to both `<MIGRATOR>` forms (Step 0): `uip rpa project migrate` (runs in Helm and passes arguments, stdout, stderr, and exit code unchanged) and standalone `UiPath.Upgrade.exe`. The installed build is authoritative; run:

```bash
<MIGRATOR> analyze --help
```

Core options appear first, then one block per active extension. An absent flag does not exist in that build: do not pass it and say so in the report.

## Option binding

- Core options (`--project-path`, `--output-path`, `--output-format`, `--orchestrator-*`, `--enabled-extensions`) accept `--name value` and `--name=value`.
- Pass extension options as `--name=value`, accepted by every extension. UIA binds only this way: `--uia-package-version 25.10.39` parses but is silently ignored (the default remains; `UIAUTOMATION-PACKAGE-UPGRADE` names it), whereas `--uia-package-version=25.10.39` binds. Mail and GSuite options also accept space-separated form (measured on 25.10.1: `--config`, `--mail-o365-package-version`, `--gsuite-package-version`); `--gsuite-config` could not be observed either way on a scope-based project (see the GSuite guide, Hook 3).

## Exit code

`0` means success, partial success, or failure: step exceptions, including a crashed core step, are caught and written to SARIF as rule `ERROR` or `WARNING`, message `Step failed: <Step> - <exception>`, and the log is still printed. Non-zero means the command never ran, the command line was rejected, or startup crashed; stdout has no log and stderr has the one-line cause. A refused `--custom-extension` is such a case: exit 1, one `Custom extension …` line per refusal on stderr, and no log on stdout ([custom-extension-guide.md § When it is refused](custom-extension-guide.md#when-it-is-refused)). Through `uip`, a `uip` failure (for example, Helm not found) also exits 1 and emits a JSON object with `"Result":"Failure"` on stdout or stderr. Determine status from SARIF results (see [sarif-triage-guide.md](sarif-triage-guide.md)).

## Output streams

- `--output-format sarif`: stdout is SARIF 2.1.0, sometimes preceded by extension `info:` lines. Redirect it to a file: the summarizer skips leading lines, but raw JSON parsing does not. Console logging is suppressed and no browser opens; HTML is still written. Under `uip`, the SARIF run's `htmlReport` property is its `file:///` link.
- `--output-format console` (default): writes a text summary and HTML. Under `uip`, it prints the report's `file:///` link and opens the browser only with `--open-report` (`bulk`: combined report); standalone always opens it. Never use console output from the agent.
- stderr is normally empty; it carries command-line validation errors and startup-crash `Error: <message>` lines, the two cases with no stdout log. Steps 3 and 4 redirect it to `analyze-latest.err` / `upgrade-latest.err` in `.upgrade` for background-run retrieval.

## The `.upgrade` folder

Every run, including `analyze`, creates `.upgrade` inside the source project. Each run contains `<project-name>-<UpgradeId>.sarif`, `<project-name>-<UpgradeId>.html`, and `project-<UpgradeId>.log`, where `UpgradeId` is a per-run GUID. The skill additionally creates `analyze-latest.sarif` and `upgrade-latest.sarif` by redirecting stdout there. The folder is never copied to the output project.

## Output folder

- `upgrade` writes to `--output-path`, default `<PROJECT_DIR>_Upgraded`.
- The tool does not empty the output first: it copies files with overwrite, so files absent from the current source (deleted workflows, old screenshots) remain. Use a nonexistent folder, or ask before deleting an old one (Step 1).
- A rerun from the unchanged source into the same folder gives the same result as a fresh folder.
- Output is the source tree minus `.settings` and `.upgrade`; workflows are re-serialized from the migrated object model and `project.json` is saved with new framework and dependency versions. A workflow the pipeline cannot load is copied unchanged with a warning.

## Package versions during restore

- Extension pins run before restore and replace dependencies with exact `[x.y.z]` versions.
- Other non-Windows-compatible dependencies move to the smallest compatible `major.minor` above the current version, using the highest patch; the tool does not chase the newest line.
- An unavailable pinned version produces `RESTORE-MISSING-PACKAGE`.
- Without `--orchestrator-url`, `uip rpa project migrate` uses tenant library feeds from the `uip login` session for `analyze`, `upgrade`, and `bulk`; the token travels in the environment, never the command line. Standalone, or `uip` without a login session, falls back to the local Studio or Robot connection. With the URL, use a PAT or confidential external application with `OR.Execution.Read`.
- The feeds are resolved once per command. `bulk` resolves them before its first project and hands them to every per-project run, so credentials are exchanged once and never reach a per-project command line; explicit credentials that fail stop `bulk` before the first project.
- If not logged in under `uip rpa project migrate`, the tool warns once and every `RESTORE-MISSING-PACKAGE` note says the user is not logged in and should run `uip login`. Ask the user to run `uip login`, then rerun the same command; never collect credentials.
- A NuGet feed that does not answer (unreachable, 401, 403) is reported once as a warning naming it, and is not searched again. `bulk` checks the configured feeds once, before its first project, and its projects search only the ones that answered.

## Orchestrator hand-off template

Secrets never pass through the agent (Critical Rule 6). Hand the user the complete command with placeholders:

```bash
<MIGRATOR> analyze --project-path "<PROJECT_DIR>" --output-format sarif --orchestrator-url "https://cloud.uipath.com/<ORG>" --orchestrator-tenant "<TENANT>" --orchestrator-pat "<PAT>" > "<PROJECT_DIR>/.upgrade/analyze-latest.sarif"
```

When `<MIGRATOR>` is `uip rpa project migrate`, prefer environment variables so the PAT stays off the command line, shell history, and process list. Set:

```powershell
$env:UIPATH_ORCHESTRATOR_URL = "https://cloud.uipath.com/<ORG>"; $env:UIPATH_ORCHESTRATOR_TENANT = "<TENANT>"; $env:UIPATH_ORCHESTRATOR_PAT = "<PAT>"
<MIGRATOR> analyze --project-path "<PROJECT_DIR>" --output-format sarif > "<PROJECT_DIR>/.upgrade/analyze-latest.sarif"
```

## Extensions

- Extensions load from `Extensions/<Name>/` beside the executable and are enabled by default. A custom extension loads only from a `--custom-extension` path; the three options below then treat it like a built-in one, by its `Name` ([custom-extension-guide.md](custom-extension-guide.md)). `--enabled-extensions`, `--disabled-extensions`, and `--disable-all-extensions` are mutually exclusive; do not filter unless a package guide says so.
- UIAutomation has no conversion rules: it loads the migration service in the target UIAutomation package, so migration depends on the pinned package version, not the tool build.
- Extension activity migrators run after workflows load into the object model; package pins run before restore; the UIAutomation finalizer runs after project copy and writes `<OUTPUT_DIR>/.screenshots/`.

## bulk

```bash
<MIGRATOR> bulk --path "<ROOT>" --command analyze
node "<SKILL_DIR>/scripts/summarize-sarif.mjs" "<ROOT>/repository-analyze-results.sarif"
```

- `bulk` accepts only `--path`, `--command analyze|upgrade`, `--verbose`, upgrade-only `--output-path` (each project goes to `<OUTPUT>/<project-folder-name>`), `--orchestrator-*`, the three extension-management options, and `--custom-extension`. It rejects `--output-format` and all extension options such as `--uia-package-version`; children use built-in extension defaults, so bulk cannot choose the target UIAutomation version.
- stdout is a text log, not SARIF. Children run internally with `--output-format sarif`; `bulk` merges logs into `<ROOT>/repository-<command>-results.sarif` and an HTML twin, while each project retains its `.upgrade/` folder. Read the merged `.sarif` with the summarizer.
- There is no dependency ordering: a consumer before its library fails restore. Use `bulk` with `analyze` to survey a repository; run `upgrade` per project, libraries first. Per-project upgrade restores the ability to pass `--uia-package-version=`.
