# Publish and Link Automation to Test Manager

End-to-end pipeline: take a UiPath project's coded `[TestCase]` (or any test entry point), get it on Orchestrator, and bind it to a Test Manager test case so it can be executed from Test Manager. Each step lives in a different `uip` subdomain — this guide stitches them together.

## Pipeline

```
uip rpa pack            → .nupkg
uip or packages upload  → package on Orchestrator feed
uip or folders list -n <folder-name> --all  → folder UUID (the 'Key' value)
uip tm testcases list-automations  → test entry point name (the --test-name value)
uip tm testcases link-automation   → test case is bound
uip tm testcases run  / testsets run  → run
uip tm wait              → block until terminal
```

## Prerequisites

- Logged in: `uip login status --output json`. If not, `uip login`.
- Project builds clean: `uip rpa build "<PROJECT_DIR>" --output json` returns `Result: "Success"`.
- Test case exists in Test Manager: `uip tm testcases list --project-key <PROJECT_KEY> --output json`. Capture the `ObjKey` (e.g. `DEMO:1`) — it is the `--test-case-key` value.

## Step 1 — Pack

```bash
uip rpa pack "<PROJECT_DIR>" "<OUTPUT_DIR>" --output json
```

Both arguments are positional — there is no `--project-dir` / `--project-path` flag here. For the other flags, run the command with `--help` (the `uipath-rpa` skill covers packing). Capture `OutputPath` from the JSON output — that's the `.nupkg` to upload.

## Step 2 — Upload to Orchestrator

```bash
uip or packages upload "<NUPKG_PATH>" --output json
```

Capture the returned `Id` (the package name) and `Version` from the JSON output. Both are needed downstream.

## Step 3 — Find the Orchestrator folder

`link-automation` requires `--folder-key <UUID>` (NOT `--folder-path`). Discover it:

```bash
uip or folders list -n <folder-name> --all --output json
```

Filter for the folder that owns the package. The `Key` field is the UUID.

> Use `--type <folder type> ` option to include folders of type personal, solution or standard.

## Step 4 — Find the test entry point name

A single package can expose multiple test entry points (one per `[TestCase]` method or test workflow). `link-automation` needs the exact `--test-name`. Discover it:

```bash
uip tm testcases list-automations --project-key <PROJECT_KEY> --folder-key <FOLDER_UUID> --output json
```

Optional filter: `--package-name <PACKAGE_ID>` (case-insensitive substring) when many packages live in the same folder. Pick the row whose `PackageName` matches the `Id` from Step 2 and note its `TestName`. Each row also carries a `PackageEntryPointId` — pass it to `--entry-point-id` in Step 5 to bind by id instead of by name.

## Step 5 — Link the automation

```bash
uip tm testcases link-automation \
  --project-key <PROJECT_KEY> \
  --test-case-key <TEST_CASE_KEY> \
  --folder-key <FOLDER_UUID> \
  --package-name <PACKAGE_ID> \
  --test-name <TEST_NAME> \
  --output json
```

The output should show `Result: "Linked"`. `link-automation` is idempotent on the `(test-case-key, package-name, test-name)` triple — re-running with the same triple replaces the previous link.

**Alternative — link by id.** In addition to the required `--test-name`, pass `--entry-point-id <PackageEntryPointId>` (from Step 4) to bind by id. `--test-name` stays required but is ignored (the label is taken from the entry point) — pass the name shown in `list-automations`.

```bash
uip tm testcases link-automation \
  --project-key <PROJECT_KEY> \
  --test-case-key <TEST_CASE_KEY> \
  --folder-key <FOLDER_UUID> \
  --package-name <PACKAGE_ID> \
  --test-name <TEST_NAME> \
  --entry-point-id <PACKAGE_ENTRY_POINT_ID> \
  --output json
```

## Step 6 — Run

Two run modes — pick one:

**Single test case** — uses `--test-case-id <UUID>`, NOT `--test-case-key`. Get the UUID from `uip tm testcases list --output json` (`Id` field):

```bash
uip tm testcases run --project-key <PROJECT_KEY> --test-case-id <TEST_CASE_UUID> --name <EXECUTION_NAME> --execution-type automated --output json
```

**Whole test set** — uses `--test-set-key`:

```bash
uip tm testsets run --test-set-key <TEST_SET_KEY> --execution-type automated --output json
```

Capture the returned `ExecutionId`.

Start the run without a robot or runtime pre-check: Test Manager queues it, and a missing robot shows in the run's status, not as a reason to stop. `uip or folders runtimes` reports `Serverless` / `ServerlessTestAutomation` with `Connected: 0` and `Available: 0` while idle — serverless robots start per job, so `Total` ≥ 1 is enough. Never pause to ask whether to run when the user asked for the run.

## Step 7 — Wait for terminal status (only when asked)

A request to trigger or start a run is done once `ExecutionId` is returned: report it and stop. Wait only when the user asked for the run's result, and keep `--timeout <SECONDS>` below your shell's command time limit so the call returns:

```bash
uip tm wait --execution-id <EXECUTION_ID> --project-key <PROJECT_KEY> --timeout <SECONDS> --output json
```

An automated run stays `Pending` until a robot serving the folder picks it up, so `wait` can use its whole `--timeout`. Exit 2 (`Timed out after <N>s`) means report the run as not finished (SKILL.md Rule 10 (b)). `--timeout 0` means no timeout; never pass it from an agent shell. The output `Status` is `Passed` / `Failed` / `Cancelled` when the call returns.

For result download, attachment download, and report generation: see [/uipath:uipath-test SKILL.md § Result, Attachment, Report Commands](../SKILL.md).

## Common pitfalls

- **`--test-case-id` (UUID) vs `--test-case-key` (`PROJECT_KEY:NUMBER`) vs `--test-case-keys` (plural, comma-separated).** Use `--test-case-key` for `update`, `delete`, `link-automation`, `unlink-automation`, `list-testsets`. Use `--test-case-id` for `run`, `steps list`, `list-result-history`. Use `--test-case-keys` (plural) for the bulk-association verbs `testcases add` / `testcases remove`. They are NOT interchangeable.
- **Wrong folder identifier.** `link-automation` requires the UUID. A folder name or path passed in `--folder-key` fails silently with "folder not found" or links to the wrong folder.
- **Re-uploading the same package version.** Orchestrator rejects duplicates. Bump `--package-version` (or `project.json` `projectVersion`) on every change.
- **Linking before upload.** `link-automation` does not validate the package exists on Orchestrator at link time — it only validates at run time. A stale `--package-name` value silently links to nothing and the next run fails with `package not found`. Always discover via `list-automations` (Step 4) before linking.
- **Trying `uip tm testcases link` (no suffix).** The command is `link-automation`. Same for `unlink-automation`. See [/uipath:uipath-test § Anti-patterns](../SKILL.md#anti-patterns).
- **Using the old singular names (`testcase`, `testset`, `execution`).** They were renamed to plural. See [/uipath:uipath-test § Anti-patterns](../SKILL.md#anti-patterns).
