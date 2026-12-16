# Build Verification Guide

Step 5. The migrated project is Windows: use the modern RPA CLI. Build verification proves compilation; runtime verification is Step 6, [runtime-verification-guide.md](runtime-verification-guide.md).

## Prerequisites

- `uip` CLI installed and logged in (`uip login status --output json`). Without it, skip verification and state in the report that the output was not built.
- Use an absolute `<OUTPUT_DIR>`; `uip rpa` cannot open a relative path.
- The first `uip rpa` call starts a headless Studio host and may take 30–90 s; do not treat this as a hang.

## Build

```bash
env -u UIPATH_STUDIO_PID uip rpa build "<OUTPUT_DIR>" --output json
```

The build compiles every workflow, applies project-scope analyzer rules, and restores packages. Read JSON `Result`; if the host returns before completion, wait for the result.

| Result | Required action |
|---|---|
| Success, no errors | Verified. Continue to Step 6 |
| Success with `[WARN]` lines | Verified. Apply the two rules under [Build warnings](#build-warnings) below |
| `Retry: RetryLater`, another WorkflowCompiler holds the project | A build on this output is still running, usually one the host handed back early. Wait for that command to return and read its result; with no handle on it, wait 15 s and rerun this build, at most 4 times. If still `RetryLater` after the last attempt, put `build not verified` on the status line. This is not a fix-loop iteration. |
| Fails in `Restoring nuget packages` with `SharedAppConfiguration` and `String '<value>' was not recognized as a valid Boolean` | The headless Studio host crashed on the user's `UIPATH_TELEMETRY_DISABLED`; the project is not at fault. Rerun this and every later `uip rpa` command with `UIPATH_TELEMETRY_DISABLED=true` after Rule 8's prefix: `env -u UIPATH_STUDIO_PID UIPATH_TELEMETRY_DISABLED=true uip rpa ...`; use `=false` when the value was `0`, `no` or `off`. Never unset it. This is not a fix-loop iteration. |
| Errors | Enter the fix loop. |

## Build warnings

Warnings are Workflow Analyzer output whose set depends on Studio, project analyzer configuration, and package rules:

1. A warning quoting a `[PostMigration Action Required]` annotation or `Migration not implemented` is the migrator's finding surfaced by the analyzer (rule `ST-AMG-001` on recent Studio versions). It is already a needs-attention item; do not report it twice. Its absence means nothing, and its presence never replaces each package guide's Hook 3 annotation listing: build output is never the inventory.
2. Mention every other warning once, do not fix it, and never gate delivery on warnings.

## Package versions are not edited here

Do not change dependency versions during verification. The target UIAutomation version is settled in Step 2; handle mismatches in Step 3, never by editing the output. Client maintenance of package versions is not a report item.

## Fix loop

Run at most 3 iterations. For each:

1. Take the first failing file from build output and validate only it:

   ```bash
   env -u UIPATH_STUDIO_PID uip rpa validate --project-dir "<OUTPUT_DIR>" --file-path "<REL_XAML>" --min-severity error --output json
   ```

   Keep `--min-severity error`; migrated projects commonly have pre-existing warnings.

2. Classify the error:

   | Error pattern | Cause and action |
   |---|---|
   | `CS0104` / `BC30561` ambiguous `SelectorStrategy` | Classic and modern enums with the same name are imported. Do not hand-fix. Rerun Step 4 into the same `<OUTPUT_DIR>` with `--uia-fix-selector-strategy=true` added to the same flags. The rerun reuses the Step 3 analyze (Rule 4 names it as the exception) and counts as one iteration. Fix-only entry: no Step 4 ran, so mark needs attention. |
   | Missing package type reported as `TYPE-MISSING` or `RESTORE-INCOMPATIBLE-PACKAGE` | The package has no Windows version. Mark needs attention, report the activities, and do not stub them. |
   | Expression compile error in an unchanged expression (`BC30451`, `CS0103` on a variable) | Legacy-only API or implicit `mscorlib` type. Fix: the equivalent modern .NET Windows-framework API; keep the change minimal. |
   | Error inside an activity the migrator generated (Assign, Sequence, Application Card) | Migration defect. Mark needs attention with the activity name; do not blindly rewrite the generated construct. |
   | Anything else | Unknown. Ask one yes/no question stating what would change, in which file and activity, and why it should clear the error. On yes, that one targeted fix is handed over and counts one iteration; on no, mark it needs attention. |

3. Hand the fix over (SKILL.md Rule 15). The brief: the file's validate errors from step 1 and the one to fix, with its failing construct; the fix as intent and constraints, never XAML mechanics; no classic activity is reintroduced; the edited construct carries its SKILL.md Rule 12 mark. A fix that comes back not applied is a needs-attention item.
4. Rebuild.

After 3 iterations, or when a fix would change what the migrator produced beyond the failing construct, stop and list the remaining errors per file as needs-attention items. The migration then goes on to Step 6 with `build failed` on the status line: Hook 3 still runs, since its annotations and the fix guide are what the manual follow-up needs, and the runtime check is not offered.
