# Run Jobs

Upload packages, bind processes, start jobs, and monitor execution with logs, traces, healing data, and history.

> For full option details, run `uip or jobs start --help` (or the relevant command with `--help`).

## When to Use

- Deploy and run automations end-to-end
- Debug failed or faulted jobs
- Execute and verify CI/CD pipelines
- Monitor long-running unattended processes

## Prerequisites

- Verify authentication with `uip login status`; if not logged in, ask the user to run `uip login` (it opens an interactive browser flow).
- Before offering to run or schedule, verify the target folder and assigned machines with `uip or folders runtimes "<folder>" --output json` ([end-to-end-readiness-guide.md](end-to-end-readiness-guide.md)); see [setup-environment.md](setup-environment.md).
- Have a built `.nupkg` package ready.

## Flow

```mermaid
graph LR
    A[packages upload] --> B[processes create]
    B --> C[jobs start]
    C --> D[jobs logs]
    C --> E[traces spans get]
    C --> F[jobs healing-data]
    C --> G[jobs history]
```

## Step 1: Upload Package

```bash
uip or packages upload ./MyProcess.1.0.0.nupkg --output json
# Target a custom feed instead of the tenant default
uip or packages upload ./MyProcess.1.0.0.nupkg --feed-id <feed-key> --output json
```

Uploading to a personal workspace feed also creates its process. Look for it with `processes list` before Step 3; `processes create` would add a second process for the same package.

## Step 2: Inspect Package

For a folder-hierarchy feed, use `--feed-id <feed-key>` with `packages get`, `packages versions`, and `processes create`; otherwise they search the tenant feed and return empty / 404. (`processes create` no longer pre-checks the feed and succeeds in a folder feed regardless.)

```bash
uip or packages list --search "MyProcess" --output json
uip or packages versions <package-id> --output json
uip or packages entry-points "MyProcess:1.0.0" --output json
uip or packages get "MyProcess:1.0.0" --output json
uip or packages download "MyProcess:1.0.0" --destination ./MyProcess.1.0.0.nupkg --output json
```

Entry points identify executable workflows; multi-entry-point packages require `--entry-point` when creating a process. `packages get` accepts the `Id:Version` key returned by `packages list` / `packages versions`; `--all-fields` returns the raw DTO, including `tags`, `targetFramework`, and `isCompiled`.

#### Delete a Package Version

```bash
# Key format PackageId:Version. --yes is required; the CLI never prompts.
uip or packages delete "MyProcess:1.0.0" --yes --output json

# A version in a folder's own feed: name that folder (or pass --feed-id)
uip or packages delete "MyProcess:1.0.0" --folder-path "Production" --yes --output json
```

Use this, not a raw `DELETE odata/Processes(...)` call. It deletes one version; a key the feed does not hold also answers `Success`. For a solution package use `uip solution packages delete` instead.

Orchestrator refuses (`Context.httpStatus` 409) to delete a version that is still the current version of a process:

1. Read `Data.HeldBy` — each entry is a process, with the same fields as a `processes list` row (`Key`, `Name`, `FolderPath`, `FolderKey`). Move it to another version with `uip or processes update-version <Key> --package-version <version> --folder-key <FolderKey> --output json`, or remove it with `uip or processes delete <Key> --yes --output json`. A process that a solution deployment created belongs to that deployment, so uninstall the deployment instead. Then retry the delete.
2. No `HeldBy` (an older CLI, or the process is in a folder you cannot read tenant-wide): run `uip or processes list --folder-path <folder> --output json` in the folders that use this feed and look for `ProcessKey` = the package id with `ProcessVersion` = the version. Rerunning the delete with `--folder-path <that folder>` also lets the CLI look there.
3. If no process has it as its current version, a pending or running job still uses it: let the job finish or stop it with `uip or jobs stop`, then retry.

## Step 3: Create Process

Bind the package to a folder:

```bash
uip or processes list --folder-path "Production" --output json
uip or processes create --name "MyProcess" \
  --package-key "MyProcess" \
  --package-version "1.0.0" \
  --folder-path "Production" \
  --output json
```

| Option | Description |
|---|---|
| `--entry-point <path>` | Required for multi-entry-point packages. |
| `--auto-update` / `--no-auto-update` | Auto-pick the latest package version on deploy. |
| `--job-priority <Low\|Normal\|High>` | Default priority; CLI maps Low=25, Normal=45, High=65 to `SpecificPriorityValue`, which the API uses. |
| `--specific-priority <1-100>` | Numeric override, mutually exclusive with `--job-priority`; orders jobs within a bucket. |
| `--robot-size <Small\|Standard\|Medium\|Large>` | Cloud serverless size; omit for `Automatic` (stored as no size). Also supported by `processes update`. |
| `--input-arguments <json>` | Default arguments, merged with per-job inputs. |
| `--environment-variables <pairs>` | Newline-separated `KEY=VALUE` pairs, not JSON; merged with per-job variables. |
| `--tags <list>` | Comma-separated filter tags. |
| `--hidden-for-attended` / `--visible-for-attended` | Toggle attended-user visibility. |
| `--auto-create-triggers` / `--no-auto-create-triggers` | Auto-create connected triggers on deploy. |
| `--retention-period <days>` + `--retention-action <Delete\|Archive\|None>` (+ `--retention-bucket <bucket-key>`) | Job retention; period is 1-180 (client-validated); `Archive` requires `--retention-bucket`. |
| `--stale-retention-period <days>` + `--stale-retention-action <Delete\|Archive\|None>` (+ `--stale-retention-bucket <bucket-key>`) | Stale-job retention; `Archive` requires bucket and explicit period; Delete/None default to 180 days; a period without an action is rejected. |

For archiving, pass bucket keys (GUIDs): run `uip or buckets list --folder-path <folder> --output json` and use `Key`. `--retention-bucket` also accepts a legacy numeric id; `--stale-retention-bucket` does not. The bucket must be in or shared to the process folder or Orchestrator returns `404 Bucket does not exist`. On update, omitted retention flags preserve stored values; changing Archive to Delete/None clears the bucket automatically.

Select runtime kind (`Unattended`, `Headless`, `NonProduction`, `AgentService`, or `Serverless`) per job with `jobs start --runtime-type`, not on the process.

### Inspect / Edit / Roll back / Delete Processes

```bash
uip or processes get <process-key-guid> --output json
uip or processes resources <process-key-guid> --output json
uip or processes update <process-key-guid> --description "Updated description" --output json
uip or processes update <process-key-guid> --environment-variables $'API_HOST=api.example.com\nRETRIES=3' --output json
uip or processes update <process-key-guid> --environment-variables '' --output json
uip or processes update <process-key-guid> --robot-size Large --output json
uip or processes version-history <process-key-guid> --output json
uip or processes update-version <process-key-guid> --package-version 1.0.2 --output json
uip or processes rollback <process-key-guid> --output json
uip or processes delete <process-key-guid> --yes --output json
```

`processes get` gets one process by key (cross-folder; resolved through the release lookup). `processes update` has the create flags except name/package-key/package-version, plus `--healing-agent` / `--no-healing-agent`. Environment variables remain newline-separated `KEY=VALUE`, not JSON; pass `''` to clear them (the CLI sends a bare newline because an empty body means leave unchanged). A process created some other way — a solution deploy always lands on Automatic — can be resized here without the UI. Omit `--robot-size` to preserve it; no value resets it to `Automatic`. `processes delete` deletes the process (release); package itself stays in the feed. `processes update-version --package-version` pins a specific package version (typically used to roll back after a regression); `processes rollback` rolls back to the previous version recorded in version-history.

Run `processes resources` before `jobs start`. Each package-declared resource row (Queue, Asset, Bucket, Connection, Process, EventTrigger, HttpTrigger, Entity, MCPServer, IXP, ProcessExecutionSettings, ...) has `ResourceName`, `FolderPath`, `ResourceId`, and `ValidationResult`: `Success` means present, `NotFound` means missing and `ValidationError` explains why, and `Unknown` means not folder-validated (connections, execution settings). Filter broken rows with `--output-filter "[?ValidationResult=='NotFound']"`. These fields describe what the package declares, and stay on those defaults even when the release rebinds the resource somewhere else. Rebinding is reported with `IsOverwritten`, `OverwriteName`, `OverwriteEntityId`, `OverwriteFolderId` (they name the target Orchestrator resolved), and raw lowercase `OverwriteProperties` pairs (`name`, `folderPath`); find rows with `--output-filter "[?IsOverwritten]"`. So a row can read `FolderPath: Dev/Apps` with `OverwriteProperties.folderPath: Prod/Apps`; the second is what the job will bind to. Validation remains against package defaults, so `Success` does not prove the overwrite target exists — check `OverwriteProperties` yourself when a job fails to bind.

`processes update` maps `ReleaseDto` to `UiRelease` server-side, so hand-built bodies with missing fields null them (`tags`, `arguments`, `videoRecordingSettings`, `targetFramework`, `robotSize`, `resourceOverwrites`, `remoteControlAccess`, `targetRuntime`, `publisherLicense`, etc.). The CLI spreads `currentRelease` before applying overrides.

On license-slots tenants, changing `--robot-size` on update returns HTTP `400`, `'RobotSize' is not editable.` (`ErrorCode 1024`, `FieldNotEditable`) only when the value actually changes to a non-null size; unrelated updates that echo the current non-null size are allowed. The Orchestrator UI hides the field there.

## Step 4: Start Job

Use the process key from `uip or processes list`:

```bash
uip or jobs start <process-key> --folder-path "Production" --output json
uip or jobs start <process-key> --folder-path "Production" \
  --input-arguments '{"invoiceId": "INV-001", "amount": 1500}' \
  --wait-for-completion --timeout 600 \
  --output json
```

- `--input-arguments <json>` and `--input-file <path>` are mutually exclusive. The former is a client-validated JSON object; the latter uploads `InputFile`.
- Classic `StartJob` serialized input/output arguments are capped at 10,240 characters; oversized output is silently dropped and the workflow receives `null` while the job remains Successful. `StartAgentJob` is not subject to the same cap in practice; Robot 2025.10.1+ removes it. For large payloads, use a storage bucket / queue item reference or upgrade the Robot.
- `--attachment <[name=]path>` uploads repeatable attachments. Pair with `--attachment-id <guid>` to reuse one. Attachments do not fill file arguments; pass `{"<ARGUMENT>": {"ID": "<ATTACHMENT_ID>", "FullName": "<FILE_NAME>"}}` in `--input-arguments` with `--attachment-id <ATTACHMENT_ID>`.
- `--runtime-type <type>` accepts `Unattended`, `Headless`, `NonProduction`, `AgentService`, or `Serverless`.
- `--strategy <strategy>` accepts `ModernJobsCount` (default, paired with `--jobs-count`), `All` (every available robot), `Specific` (users in `--user-keys`; requires it and forbids `--jobs-count` and `--machine-keys`), or `JobsCount`. `Specific` validation is client-side; `--jobs-count` must be a whole number greater than 0.
- `--user-keys <guids>` / `--machine-keys <guids>` are comma-separated GUIDs. With `ModernJobsCount` they restrict candidates; with `Specific`, `--user-keys` is required and `--machine-keys` is refused.
- `--healing-agent` enables Autopilot for Robots for this job regardless of the process setting.
- `--reference <text>` attaches a free-form external correlation reference.
- `--environment-variables <pairs>` accepts newline-separated `KEY=VALUE`, not JSON; it merges over folder/process values and rejects malformed lines before submission.
- `--run-as-me` uses the caller identity instead of an unattended robot account.
- `--wait-for-completion` with `--timeout <seconds>` (default 300) and `--poll-interval <seconds>` (default 5) polls to a terminal state.
- With `--wait-for-completion`, the CLI downloads `OutputFile` to `--output-dir <path>`; use `--no-download` to opt out.
- `--job-priority <Low|Normal|High>` sets runtime queue priority.

## Step 5: Monitor Job

```bash
uip or jobs get <job-key> --output json
uip or jobs list --state Running --folder-path "Production" --output json
uip or jobs list --process-name "MyProcess" --folder-path "Production" --output json
uip or jobs list --all-folders --state Faulted --output json
```

`jobs get` is cross-folder. `jobs list` requires `--folder-path`, `--folder-key`, or `--all-folders`; a bare list is rejected. (Older CLI versions listed tenant-wide by default; pass `--all-folders` for that behavior.) Pass `--folder-path` or `--folder-key` to `jobs get` to require the job to be in that folder; if the job is not in that folder, it fails with `not_found` naming the folder. `jobs list` reads live records; use the **uipath-insights** skill for historical failure counts, success rates, and trends.

## Step 6: Get Logs

```bash
uip or jobs logs <job-key> --output json
uip or jobs logs <job-key> --level Error --output json
uip or jobs logs <job-key> --export --destination ./logs.csv
```

`--level` accepts `Trace`, `Debug`, `Info`, `Warn`, `Error`, and `Fatal`; rows use the same names. `--level Warning` is accepted for `Warn`. An older `uip` rejects `Warn` and `Debug`, returning HTTP 400 `Invalid OData query options` for `--level Warning`; with such a `uip`, omit `--level`, use `--limit 1000` (default 50), filter rows whose `Level` is `Warn`, and increment `--offset` by 1000 if the job logged more.

Logs are newest first. Automation Cloud returns at most 1000 per request, so the CLI reads a larger `--limit` 1000 at a time. Older `uip` rejects limits above 1000 there with HTTP 400 `Invalid OData query options`; standalone Orchestrator leaves `Pagination.Limits.Enabled` off by default, so an older `uip` reads any `--limit` there in one request. On Automation Cloud with an older `uip`, keep `--limit 1000` and step `--offset` by 1000. On Automation Cloud, `--offset` plus `--limit` cannot pass 10000, returning HTTP 400 `Depth of pagination is limited in Elasticsearch`; only the newest 10000 matching entries are reachable.

`--export` writes CSV rather than terminal output; combine it with `--destination` or `-d`. Logs are cross-folder; optional `--folder-path` / `--folder-key` require the job to be in that folder. Export calls RobotLogs Export, spending a tenant-shared quota of 100 requests per day. For diagnosis, run `--output json` (optionally `--level Error`); export only when the user requests CSV. See [api-limits.md](api-limits.md).

## Step 7: Get Traces

```bash
uip traces spans get --job-key <job-key> --output json
```

Traces exist only for Autopilot or Agent-capable processes. Pass a trace id positionally when available; traces are cross-folder. See [traces.md](../traces/traces.md). `uip or jobs traces` is removed: it parses, prints a pointer to the command above, and exits non-zero; replace it in scripts.

For published-agent output, trajectory, or tool-use evaluation, load [`uipath-agents`](/uipath:uipath-agents); commands are under `uip eval` (formerly `uip or eval`).

## Step 8: Get Healing Data

```bash
uip or jobs healing-data <job-key> -d ./healing-data.zip
```

The ZIP contains Autopilot self-healing screenshots and UI metadata.

## Step 9: Job History

```bash
uip or jobs history <job-key> --output json
```

This shows state transitions and timestamps.

## Step 10: Stop, Restart, Resume

```bash
uip or jobs stop <job-key> --strategy SoftStop --output json
uip or jobs stop <job-key> --strategy Kill --output json
uip or jobs restart <job-key> --output json
uip or jobs resume <job-key> --input-arguments '{"approved": true}' --output json
```

`SoftStop` is best-effort; activities ignoring the cancellation token may finish. `Kill` force-kills. Restart any finished outcome (faulted, stopped, or successful) and expect the same `{ Jobs: [...] }` shape as `jobs start`. Resume suspended jobs with new input. Jobs are immutable audit records; there is no `jobs delete`; retention ages them out.

## Step 11: Manage Processes

Use `uip or processes update`, `uip or processes update-version`, and `uip or processes rollback` after deployment. To record manual time per item, volume, and employee cost for Orchestrator's Business ROI page, use `uip or process-roi`; see [business-roi.md](business-roi.md).
```bash
# Update to a newer package version
uip or processes update-version <process-key> --output json
```

## Complete Example

```bash
# Upload -> create process -> start job -> check logs
uip or packages upload ./InvoiceProcessor.1.0.0.nupkg --output json
uip or packages entry-points "InvoiceProcessor:1.0.0" --output json

uip or processes create --name "InvoiceProcessor" \
  --package-key "InvoiceProcessor" --package-version "1.0.0" \
  --folder-path "Finance" --job-priority Normal \
  --output json

uip or jobs start <process-key> --folder-path "Finance" \
  --input-arguments '{"batchDate": "2026-04-22"}' \
  --wait-for-completion --timeout 600 --output json

uip or jobs logs <job-key> --level Error --output json
```

## Variations and Gotchas

### "Process" vs "Release"

The CLI's process is the Orchestrator API's `Release`; `ReleaseKey` is the process key from `uip or processes list`.

### Process Key vs Package Key

| Key | Source | Format |
|-----|--------|--------|
| Process key | `uip or processes list` | GUID |
| Package key | `uip or packages list` | String ID |
| Package download key | `uip or packages download` | `PackageId:Version` |

### Job States

`Pending -> Running -> Successful`, with `Running -> Faulted`, `Running -> Stopped`, or `Running -> Suspended` (awaiting input). `Successful`, `Faulted`, and `Stopped` are final and immutable.

### Wait and Input Behavior

`--wait-for-completion` polls every `--poll-interval` (default 5s) until final state or `--timeout` (default 300s). `--input-arguments` accepts JSON and `--input-file` reads a path. If JSON exceeds 10K characters, the CLI automatically offloads it to an InputFile (server-side). Run `uip or packages entry-points` to discover argument names and types.

### Cross-Folder Commands

These resolve the folder from the job key and need no `--folder-path`: `uip or jobs get <key>`, `uip or jobs logs <key>`, `uip or jobs history <key>`, and `uip or jobs healing-data <key>`.

### Package Download

Use the `PackageId:Version` format:

```bash
uip or packages download "MyProcess:1.0.0" --destination ./packages/ --output json
```

## Related

- [setup-environment.md](setup-environment.md) — Folder creation, machine assignment, user setup
- [traces.md](../traces/traces.md) — Deep-dive into LLM/agentic traces and spans
- Resources (assets, queues, buckets, triggers, webhooks, libraries) → [resources.md](resources.md)
