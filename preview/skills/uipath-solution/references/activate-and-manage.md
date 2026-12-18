# Activate & Manage

Activate, uninstall, upgrade, and delete deployments; manage published packages; and remove Studio Web solutions.

Waiting deployment commands print progress to stderr (`--log-file` redirects it, `--log-level error` silences it) and leave stdout as the final envelope; see [progress while deploying](pack-and-deploy.md#step-4-deploy-to-orchestrator). Run `--help` for full options, for example `uip solution deploy activate --help`.

## When to Use

- Activate a deployment not auto-activated; upgrade its package version when redeploy is blocked; clean up deployments.
- Manage published package versions and remove Studio Web solutions.

## Prerequisites

- Verify authentication with `uip login status`; if not logged in, ask the user to run `uip login` (it opens an interactive browser flow).
- The solution is deployed (see [pack-and-deploy.md](pack-and-deploy.md)).

## Flow

```mermaid
graph LR
    A[deploy activate] --> B[deploy status]
    C[deploy list] --> D[deploy uninstall]
    D --> H[deploy delete]
    C --> E[packages list]
    E --> F[packages delete]
    G[solution delete]
```

## Step 1: Activate a Deployment

`solution deploy run` activates by default. Run `deploy activate` only after `--skip-activate` or, after fixing the cause of a failed activation (for example missing configuration), to retry it without redeploying. Activation provisions all solution components (processes, queues, assets, etc.) in the target folder.

```bash
uip solution deploy activate "MyDeployment" --output json
uip solution deploy activate "MyDeployment" --timeout 600 --poll-interval 10000 --output json
```

| Option | Description | Default |
|--------|-------------|---------|
| `<deployment-name>` | Name of the deployment to activate (required) | -- |
| `--timeout <seconds>` | Polling timeout | 360 |
| `--poll-interval <ms>` | Polling interval | 5000 |

Success returns `Data.OrchestratorUrl` and, when the installed folder key is known, `Data.FolderUrl`; use these [deployment links](pack-and-deploy.md#open-the-deployment-in-orchestrator).

## Step 2: Check Deployment Status

After activation or any deployment operation, run:

```bash
uip solution deploy status "MyDeployment" --output json
uip solution deploy status <deployment-key> --output json
uip solution deploy status <pipeline-deployment-id> --output json
uip solution deploy list --output json
```

Prefer the name: it finds the current record across feeds. A key from `deploy list`, or `DeploymentKey` from `deploy run` / `deploy upgrade`, identifies a record and reports supersession. A pipeline deployment ID reports that run's progress and errors. Name/key responses use `Code: SolutionDeployment`; pipeline-ID responses use `Code: SolutionDeployStatus`, with different `Data` shapes. Name/key `Data` is `{ DeploymentKey, Superseded, CurrentDeploymentKey, InstallDeploymentKey, Name, PackageName, PackageVersion, NewPackageVersionAvailable, Operation, OperationStatus, DeploymentStatus, ActivationStatus, Actions, PendingResources?, NextSteps? }`.

State fields describe the current record. `Superseded: true` means the supplied key is earlier; use `CurrentDeploymentKey`. A name is never superseded and has `DeploymentKey` equal to `CurrentDeploymentKey`. `DeploymentStatus` is the record status: `SuccessfulActivate` when the version runs and `SuccessfulInstall` when installed but waiting, and every session can read it. `ActivationStatus` and `Actions` come from deployment search and are read only from that record's row: an external app can read them on a server with the Pipelines deployment search; a user session can read them everywhere. `PendingResources` comes from activation checking; external apps can read it on current servers, while older servers require a user session.

If search has no row, a current server still returns `ActivationStatus` (`NeedsSetupToActivate` or `ReadyToActivate`) and `Actions: null`. Otherwise (an older server, or a session that cannot read those fields) the answer is `ActivationStatus: null`, `Actions: null`, no `PendingResources`, and a `NextSteps` explanation. Never interpret an empty `Actions` list as unavailable: it means the service offers no action. `NextSteps` is present exactly when the deployment is not live. `PendingResources` lists the resources that still need configuration: `Kind`, `Name`, `Type`, `Reason` (including `[CNS1072] You will need to authenticate this connection before proceeding further` for a connection, or `null`), and `FolderPaths` (the Orchestrator folders the resource lives in, or `null`).

A key is looked up across every feed; on a server without that lookup, a key outside the tenant feed needs `--personal-workspace` or `--feed <name-or-key>`, as with `deploy list`.

**A feed that could not be searched is not a missing name.** Without a feed flag, `deploy status <name>`, `deploy activate`, `deploy uninstall`, and `deploy delete` search the tenant feed, then Personal Workspace, then reachable folder feeds. They say "not found" (`ErrorCode: not_found`) only when every feed answered. When a feed could not be searched (feed service down or refusing the session, the feed list unreadable) and no other feed has the name, the failure names the feeds it could not search and its `ErrorCode` comes from that failure (`server_error`, `network_error`, `authentication_required`, `permission_denied`, …), never `not_found`. `Retry` follows it: `RetryLater` for an outage, `RetryWillNotFix` for a 401/403. Do not treat the name as wrong: do what `Instructions` say (log in again, fix the session's access, or retry later). To check one feed, pass `--personal-workspace` or `--feed <name-or-key>`; if the feed list failed, only `--personal-workspace` helps because `--feed` resolves through that list.

The pipeline-ID form reads only the tenant feed and accepts no feed flag. For Personal Workspace or folder feeds, ask by name or run `uip solution deploy list --personal-workspace` / `--feed <name-or-key>`. An external app gets `--feed` only after the [feed check](#external-apps-and-folder-feeds), never `--personal-workspace`.

### External apps and folder feeds

Commands targeting folder feeds check an external-app (client-credentials) session before the first request: `deploy list`, `deploy status`, `deploy config get`, `deploy run`, `deploy upgrade`, `deploy activate`, `deploy uninstall`, `deploy delete`, `publish`, `packages list` and `packages delete`. The CLI sends one single-row search with the feed and proceeds only when the response echoes the feed header. If the server ignores the feed, the command would operate on the tenant feed; reads return tenant rows and writes create or change tenant-feed deployments or packages.

- **Echo missing, or the check refused:** the command is refused (`ErrorCode: permission_denied`, `Retry: RetryWillNotFix`) and sends no feed request. The check is a read, so the app also needs `Solutions.Deployments.Read` (`Solutions.Packages.Read` for `publish`, `packages` and `deploy config get`); the refusal names the scope when that is what failed.
- **No answer (no connection, timeout):** the command fails `ErrorCode: network_error`, `Retry: RetryLater`, sends no feed request, and is worth retrying.
- **`--personal-workspace`** is always refused to an external app: an app has no Personal Workspace.
- User sessions skip the check, as do tenant-feed requests. A session whose kind cannot be read from its token may read but not write a feed.

When refused, run with a user session or drop the feed flag for the tenant feed.

## Upgrade a Deployment In Place

When already deployed, `deploy run` normally stops and points here. Under client-credentials login it instead warns and deploys; on a server without the Pipelines deployment search it skips the check with a warning. Re-running `deploy run` with the same `--name` updates that name-keyed deployment in place rather than adding a copy. Run `deploy upgrade` to change package version while preserving configuration; it is the Orchestrator UI's Upgrade operation.

```bash
uip solution deploy upgrade <DEPLOYMENT_KEY> --output json
uip solution deploy upgrade --name <DEPLOYMENT_NAME> --package-name <PACKAGE_NAME> --output json
uip solution deploy upgrade --name <DEPLOYMENT_NAME> --package-name <PACKAGE_NAME> --version 2.0.0 --output json
uip solution deploy upgrade --name <DEPLOYMENT_NAME> --package-name <PACKAGE_NAME> --personal-workspace --output json
uip solution deploy upgrade --name <DEPLOYMENT_NAME> --package-name <PACKAGE_NAME> --no-wait --output json
uip solution deploy upgrade <DEPLOYMENT_KEY> --version 2.0.0 --discard-draft --output json
uip solution deploy upgrade <DEPLOYMENT_KEY> --version <DEPLOYED_VERSION> --config-file config.json --output json
uip solution deploy upgrade --name <DEPLOYMENT_NAME> --package-name <PACKAGE_NAME> --tags critical region=EMEA --business-area Finance --output json
uip solution deploy upgrade <DEPLOYMENT_KEY> --version 2.0.0 --acknowledge-permanent-deletion --output json
```

The key form reads name, package, and feed from the deployment. The name form requires `--package-name`; `--version` avoids version lookup. Find values with `uip solution deploy list`. Success returns `Code: SolutionDeployUpgrade`, `Data: { Status, Operation, DeploymentName, ToVersion, PipelineDeploymentId, DeploymentKey, DeploymentStatus, Actions, ActivationStatus, OrchestratorUrl, FolderUrl }`, plus `PendingResources` (`Reason`, `FolderPaths`) and `NextSteps` when not live. The key form adds `FromVersion` and `InstallDeploymentKey`; store `InstallDeploymentKey`, stable across upgrades, rather than `DeploymentKey`. `Status` is the pipeline terminal status: `DeploymentSucceeded`, or `Accepted` with `--no-wait`; with `Accepted`, `Operation`, `DeploymentKey`, state fields, and links are absent. `--discard-draft` adds `DiscardedDraftKey` when a draft was deleted. `--acknowledge-permanent-deletion` adds `PermanentlyDeletedResources` with each deleted resource (`kind 'name'`). Read `PipelineDeploymentId` with `uip solution deploy status`. Use returned [deployment links](pack-and-deploy.md#open-the-deployment-in-orchestrator); `FolderUrl` appears only when the installed folder key is known.

`--tags` and `--business-area` replace the deployment tag set; package-version tags are added back. Read [Deployment metadata](pack-and-deploy.md#deployment-metadata-business-owner-tags-and-business-area) for server traps and CLI read-back limits. The business owner is set only by `deploy run`. With key form, put the key before `--tags`; because the variadic option consumes following arguments, `--tags a b <DEPLOYMENT_KEY>` treats the key as a third tag and refuses the command. If refusal prints a retry command, run it as printed; it preserves `--tags`, `--business-area`, and `--config-file`.

Newer CLIs check whether the folder can run unattended jobs of new-version RPA processes, test cases, and MCP servers. Missing runtime appears in `Data.Warnings`, is logged on stderr unless `--log-level` or `--log-file` changes logging, and does not fail the upgrade. Assign a machine to the folder instead of upgrading again; see [Folder runtime check](deploy-folder-runtimes.md).

**Behavior and limits:**

- Preserve existing configuration: unchanged resource configuration is carried forward, changed specs come from the package, new resources are created, and credential secrets are not regenerated. A value edited after the deploy, in Orchestrator or with `uip or assets update`, is put back to the configuration's value by the next upgrade, a rotated credential password included. Change live values through [Change a live deployment's configuration](#change-a-live-deployments-configuration); those changes survive upgrades with no file.
- Both forms work from CI/CD. Key lookup through Pipelines works for external apps and accepts either a `deploy list` `Key` or stored `InstallDeploymentKey`; earlier keys resolve to the current generation. The name form requires `--package-name`, checks existence, and returns `ErrorCode: not_found` for an unknown name rather than creating one. On a server that predates the by-key lookup, a key answers `ErrorCode: not_found` and the message points at the name form.
- An external app may upgrade Personal Workspace or folder-feed deployments only by key and only on a server that passes the [feed check](#external-apps-and-folder-feeds). `--personal-workspace` with name form is always refused to an external app. Tenant-feed deployments work everywhere.
- `Operation: "VersionChange"` means the version moved; `Operation: "ConfigurationChange"` means it did not. Read `Operation`; `DeploymentSucceeded` alone does not prove a version change. The key form reports server behavior and includes `FromVersion`.
- **The package is validated against the target before anything is installed.** A rejected configuration exits `1`, with `ErrorCode: invalid_argument`, `ValidationFailed` in `Message`, per-resource errors in `Instructions`, and the deployment remains on its current version. Older CLIs could strand it in a late-validation state offering only *Uninstall*.
- A rejected attempt leaves a pending draft owning the deployment. The live version keeps running, but the next request for that deployment would reuse the draft rather than do what was asked. While it exists, `deploy upgrade` refuses the deployment before sending anything (`ErrorCode: invalid_argument`, naming the draft's key and the version it targets), with or without `--config-file`, because the server would re-run the rejected attempt in place of the upgrade. Two ways out:
  - **Drop the attempt:** once the cause is fixed, `deploy upgrade <deployment-or-draft-key> --discard-draft [--version <v>]` deletes the draft and upgrades the live version with its own configuration. It works by key in CI/CD, while name lookup requires a user session. A validating draft cannot be discarded (`Retry: RetryLater`). Without the Pipelines discard endpoint, delete the draft in Orchestrator (Solutions → deployment → Delete draft), then retry.
  - **Finish the attempt:** re-run the failed `deploy run` with the same `--package-version` and corrected `--config-file`; unspecified settings and resource links retain rejected draft values, so name every intended change.
  - A never-completed first install has nothing to upgrade: finish with `deploy run` or delete its draft in Orchestrator.
  - **Not for a draft that only awaits permanent-deletion consent** (next bullet): rerun with `--acknowledge-permanent-deletion`; `--discard-draft` there upgrades with current links and keeps resources.
- An upgrade that unlinks a queue or bucket no other folder uses: Orchestrator deletes it with its data, and newer servers ask first (schedule error `4026`). Older servers ask instead when a link replaces a copy the deployment installed. Newer CLI builds then stop with message `Upgrading '<name>' will permanently delete <n> resource(s) along with their data: <kind> '<name>', …`, `ErrorCode: invalid_argument`, `Data.PermanentDeletionResources` (shape in [When a deploy would permanently delete resources](pack-and-deploy.md#when-a-deploy-would-permanently-delete-resources)), current version unchanged, and a pending draft. Ask the user. To confirm, rerun the same command with `--acknowledge-permanent-deletion`. Never add `--discard-draft`, which deletes the draft that carries the configuration being confirmed and upgrades without it while still reporting success; the two are refused together for such a draft. The flag reruns a same-version consent draft, acknowledges each resource, runs within the same `--timeout`, and returns `PermanentlyDeletedResources`. A second refusal stops; failed acknowledgement (`Acknowledging the permanent deletion of … failed: …`) stops before the second install. The flag has no effect with `--no-wait`, which never sees completion; such a draft is refused. To keep resources, run `deploy upgrade <draft-key> --discard-draft [--version <v>]` without the flag, or relink/share them in Orchestrator first. On a CLI build without the flag the option is unknown; an older server never reaches terminal status and reports `did not finish within …s`, `It may still be running`.
- **Install fails after validation passed** (`DeploymentFailed` in `Message`): newer CLIs read the deployment record, so the result tells where it really is. When the record says the rollback failed too (`Operation: Rollback` / `OperationStatus: Failed`, or the run's `FailedRollback`), `Message` adds `, and its rollback failed` and, when they differ, `the server ran version <v>, not <requested>`. The deployment then sits at that version, inactive, and `deploy activate` is refused (`4007 … cannot be activated`). Follow the steps `Instructions` and `NextSteps` print, in order; `uip solution deploy status <DEPLOYMENT_NAME> --output json` prints the same steps later:
  1. When the failure names the resource (for example Apps' `A Coded App named '<title>' is already deployed in this folder`): link it at the version the record holds (`deploy config get … -d config.json`, `deploy config link …` — the folder path is the deployment's `FolderPath` in `uip solution deploy list` — then `deploy upgrade … --version <v> --config-file config.json`), or remove it from the solution and upgrade to a new version. Then `uip solution deploy activate <DEPLOYMENT_NAME>`.
  2. When it names none: find the cause (failed upgrade's error, or the deployment in Orchestrator), fix it, upgrade to a version that installs, then activate.
  3. Never run `deploy activate` alone here, and **never upgrade back to the version that was running to undo a failed upgrade**: the server re-runs the failed version, its rollback fails the same way, and the deployment is left inactive (SOL-9205).
- Wait by default using `--timeout <seconds>` (300) and `--poll-interval <ms>` (5000); use `--no-wait` to return when accepted.
- Report the server's failure reason, such as `Solution folder not found`, not a bare status. The CLI reads the pipeline run, or the deployment's validation result when the run record was recycled, and says `the server reported no reason.` only when the server genuinely gives none.
- `Status: DeploymentSucceeded` does not mean the new version runs. Read `DeploymentStatus` and `ActivationStatus`. `SuccessfulInstall` / `NeedsSetupToActivate` means installed but inactive; the old version keeps running. Complete setup in Orchestrator (Tenant > Solutions > Deployments; click **Activate deployment** on the deployment, which the UI shows as **Inactive (Needs setup)**), commonly by authenticating an Integration Service connection. `PendingResources` gives `Reason` and the Orchestrator folders it lives in (`FolderPaths`); `NextSteps` explains the action. On current servers external apps receive the same report. Do not re-run the upgrade: the content is already there. Authenticate with Orchestrator Setup activation or `uip is connections edit <CONNECTION_ID>` (prints a sign-in link), then run `uip solution deploy upgrade <DEPLOYMENT_KEY> --version <DEPLOYED_VERSION>` to re-validate, and `uip solution deploy activate <DEPLOYMENT_NAME>`. To relink existing resources, use [Change a live deployment's configuration](#change-a-live-deployments-configuration). `deploy activate` is refused with `4007 … cannot be activated` until setup or relinking. Do not uninstall to relink. `ReadyToActivate` / `Inactive` instead requires `uip solution deploy activate <deployment-name>`. A pipeline ending `ValidationFailed` while the record is `SuccessfulInstall` is reported as installed with activation errors, not as a rejected attempt.
- Any published version of the same package is valid, including older versions. Omitting `--version` selects newest; requesting the deployed version produces `ConfigurationChange`, except for a blocking draft (other than same-version permanent-deletion consent rerun).
- Each `deploy run`, `deploy upgrade`, and Orchestrator wizard creates a record/key. `deploy list` shows the newest; `InstallDeploymentKey` is stable. Old keys are superseded: key upgrade resolves current generation through Pipelines, while a server without lookup may use a user's name fallback. `deploy status <key>` returns `Superseded: true` and `CurrentDeploymentKey`.
- An abandoned activation wizard creates `ActivationSetup` / `Draft` with `Actions: [Install, Delete]`. Ask before running `uip solution deploy delete <deployment-name> --yes`; it removes only that setup record, restoring the installed record (`NeedsSetupToActivate`) without touching folder/resources. Completing the wizard produces `ActivationSetup` / `Successful` / `Active`.
- The server synchronously refuses nonexistent names, package mismatch, an in-progress operation, another-version pending draft, or a non-upgradeable state, before `PipelineDeploymentId`. A `ValidateError` left by an earlier CLI is upgradeable on current Orchestrator; older Automation Solutions builds refuse it, leaving uninstall-and-redeploy as the only path. That loses folder, resources, and history; obtain agreement first ([Step 3](#step-3-uninstall-a-deployment)).

### Change a live deployment's configuration

`deploy upgrade` accepts the same JSON/YAML file as `deploy run --config-file`. Pin the deployed version so only configuration changes and history/`InstallDeploymentKey` remain.

```bash
uip solution deploy config get <PACKAGE_NAME> --package-version <DEPLOYED_VERSION> -d config.json --output json
uip solution deploy config link config.json <RESOURCE_NAME> --name <EXISTING_NAME> --folder-path <FOLDER_PATH>
uip solution deploy upgrade <DEPLOYMENT_KEY> --version <DEPLOYED_VERSION> --config-file config.json --output json
uip solution deploy activate <DEPLOYMENT_NAME> --output json
```

1. Keep only changed resources in the file. Named resources apply as written; a raw `config get` file resets them to package defaults and an empty required value, such as an asset's, is refused. Omitted resources retain configured values ([Behavior and limits](#upgrade-a-deployment-in-place)).
2. Always pin `--version` to the deployed version on `config get` and `upgrade`; otherwise upgrade selects newest.
3. Add `--personal-workspace` / `--feed` to `config get` for non-tenant deployments.
4. A link retains the installed copy unless `deleteInstalledCopy: true` (`config link --delete-installed-copy`); absent key is sent as `false`.
5. For a rejected attempt, fix the file and run the printed `--discard-draft` command; retain its `--config-file`, `--tags`, and `--business-area`.

## Step 3: Uninstall a Deployment

Uninstall removes the deployment's Orchestrator folder, every provisioned resource and its data, and history. Run it **only when the user asks**; a CLI suggestion and `--yes` are not consent. Name the deployment and consequences, explain that there is no undo, and verify the name.

Do not uninstall to change a deployment:

| Goal | Run |
|---|---|
| Change connections/resources/settings | `deploy upgrade <key> --version <deployed-version> --config-file <file>` ([Change a live deployment's configuration](#change-a-live-deployments-configuration)) |
| Finish `NeedsSetupToActivate` | Setup activation, or `uip is connections edit`, then `deploy upgrade` at deployed version and `deploy activate` ([Behavior and limits](#upgrade-a-deployment-in-place)) |
| Change version | `deploy upgrade` ([Upgrade a Deployment In Place](#upgrade-a-deployment-in-place)) |
| Get past `deploy run` refusal for an existing package | `deploy upgrade`, or `deploy run --yes` with a new `--name` for a second copy |
| Drop a pending draft on a live deployment | `deploy upgrade <key> --discard-draft` |

```bash
uip solution deploy uninstall "MyDeployment" --yes --output json
uip solution deploy uninstall "MyDeployment" --yes --timeout 600 --poll-interval 10000 --output json
uip solution deploy uninstall "MyDeployment" --force --output json
```

| Option | Description | Default |
|--------|-------------|---------|
| `<deployment-name>` | Name of the deployment to uninstall (required) | -- |
| `-y, --yes` | Confirm the uninstall (required; the CLI never prompts) | -- |
| `--force` | Uninstall past uncompleted jobs and the permanent deletion of resources replaced by links (sends `forceUninstall: true`); implies `--yes`. See [When the uninstall is refused](#when-the-uninstall-is-refused) | off |
| `--timeout <seconds>` | Polling timeout | 360 |
| `--poll-interval <ms>` | Polling interval | 5000 |

Use `--force` only with the user's explicit consent.

### When the uninstall is refused

Both overridable causes return `ErrorCode: invalid_argument` and `Retry: RetryWillNotFix`; retrying without consent changes nothing:

- Uncompleted jobs: `[2824] Jobs are not in final state yet.`, `Message` `Uninstall failed with status: FailedUninstall: this deployment has uncompleted jobs; --force uninstalls anyway.`, `Data.JobsNotInFinalState: true`.
- Permanent deletion of installed resources replaced by links: `Message` `...uninstalling it permanently deletes these resources and their data: Queue 'Invoices', ...`, `Data.PermanentDeletionResources: [{ Key, Kind, Name }]`. Newer servers may refuse synchronously with HTTP 409, error `4026`, `Message` `Deployment '<name>' was not uninstalled: ...`, with nothing run.

`Data` also includes `DeploymentName` and `InstanceId`. Show causes/resources and ask. Only with explicit consent rerun `--force` (no `--yes` needed): abandon unfinished jobs and delete listed resources/data. Without consent, do not uninstall; for jobs alone, let them finish and retry without `--force`.

Do not force a blocked uninstall when validation contains an error `--force` cannot bypass. The failure omits the force offer and returns `Retry: RetryLater`; the 409 form says `Deployment '<name>' was not uninstalled: its Uninstall validation reports errors that --force cannot get past: [code] text`, while a `FailedUninstall` run prints service reasons. Resolve it in Orchestrator, then run `deploy uninstall <name> --yes`; it will request any remaining confirmation. A CLI predating `--force` rejects it as unknown: update the CLI or force-uninstall in the Orchestrator Solutions UI. Older servers accept `forceUninstall`.

### Then Delete the Deployment Record

Uninstall leaves the record in `deploy list`; Orchestrator refuses a second uninstall. Ask before running `deploy delete`: it removes the record and history (including a draft's version/configuration), with no undo.

```bash
uip solution deploy delete "MyDeployment" --yes --output json
```

| Deployment state | `Actions` | Removal |
|---|---|---|
| Installed | `SetupActivation, Uninstall, Upgrade` | `deploy uninstall` |
| Uninstalled | `Delete` | `deploy delete` |
| Never installed (`Draft`, e.g. failed install) | `Install, Delete` | `deploy delete` |

The operations are not interchangeable. `deploy delete` reads `Actions`; if actions exist without `Delete`, it refuses locally and names the required command. If no actions exist, it sends the request and the server decides.

This works from CI/CD on a server with the Pipelines delete route for tenant-feed records. On older servers, user sessions use the fallback; external apps are refused with `ErrorCode: permission_denied`, `Retry: RetryWillNotFix`, and nothing is deleted: run that delete with a user session. A validating draft cannot be deleted (`Retry: RetryLater`); wait for its run to finish, then retry. The leftover record does not block a redeploy of the same package, so deleting it is housekeeping; suggest it for shared tenants; run it once the user agrees.

## Step 4: List Published Packages

```bash
uip solution packages list --output json
uip solution packages list --limit 20 --sort-by "Name" --sort-order "Ascending" --output json
uip solution packages list --limit 50 --offset 50 --output json
uip solution packages list --name "Invoice" --output json
```

| Option | Description | Default |
|--------|-------------|---------|
| `--limit <n>` | Number of results to return | 50 |
| `--offset <n>` | Number of results to skip (page start) | 0 |
| `--name <pattern>` | Server-side substring match on the package name | -- |
| `--sort-by <field>` | Sort field | -- |
| `--sort-order <dir>` | `Ascending` or `Descending` | -- |

`--name` is case-insensitive. `Pagination` reports `Total` and `HasMore`; when true, rerun with `--offset <previous offset + Returned>` — a package missing from the first page is not necessarily absent. Results are tenant-scoped (packages published on another tenant of the same organization do not appear); verify the active tenant with `uip login status`.

## Step 5: Download a Package Version

```bash
uip solution packages download "MySolution" --output json
uip solution packages download "MySolution" "1.0.0" --destination ./packages/ --output json
uip solution packages download "MySolution" --package-version "1.0.0" --destination ./packages/MySolution.1.0.0.zip --output json
```

| Option | Description | Default |
|--------|-------------|---------|
| `<package-name>` | Published solution package name | -- |
| `[package-version]` | Package version to download | Latest ready/active version |
| `--package-version <version>` | Version selector alternative to the positional version | Latest ready/active version |
| `--destination <path>` | Local .zip file path or directory | Current directory |

Use `--destination <path>` for the downloaded file; `--output json` formats only the CLI response. Without `--destination`, it saves to the current directory as `./<package-name>.<version>.zip` (e.g. `./MySolution.<version>.zip`). `Data.SolutionId`, when supported and present in the archive, identifies the solution it was packed from; when that solution is in Studio Web, `uip solution download <SolutionId> --extract` exports it. Find deployment package values with `uip solution deploy list`. Older CLIs omit the field, as do archives without a solution ID.

## Step 6: Delete a Package Version

```bash
uip solution packages delete "MySolution" "1.0.0" --yes --output json
```

Arguments are `<package-name> <package-version>`. This deletes only that version. `--yes` is required and never prompts; delete only when the user asks, never to bypass a publish 409 ([Version Bumping](pack-and-deploy.md#version-bumping)).

## Step 7: Delete from Studio Web

```bash
uip solution delete <solution-id> --output json
```

This removes the Studio Web solution only and does not affect Orchestrator deployments.

## Complete Example

List deployments, uninstall an old one the user asked to remove, and clean up the published package version:

```bash
uip solution deploy list --limit 20 --output json
uip solution deploy uninstall "MySolution-v1" --yes --output json
uip solution deploy delete "MySolution-v1" --yes --output json
# Verify it was removed
uip solution deploy list --output json
uip solution packages list --output json
uip solution packages delete "MySolution" "1.0.0" --yes --output json
```

## Variations and Gotchas

### `deploy uninstall` vs `solution delete`

| Command | What it removes | System |
|---------|----------------|--------|
| `deploy uninstall <name>` | Orchestrator folder, provisioned resources | Orchestrator |
| `deploy delete <name>` | The deployment left behind by an uninstall, a superseded version, or a failed install | Orchestrator |
| `solution delete <id>` | Solution project | Studio Web |

Uninstall does not remove feed packages; Studio Web deletion does not affect deployments.

### Activation Provisions Components

Activation provisions processes, queues, assets, and other folder resources and polls until completion or timeout; for large solutions, consider increasing `--timeout`.

### `packages delete` Deletes One Version

`packages delete` takes a name **and** a version and deletes only that version. To remove all versions, delete each one individually.

### `packages download` Uses `--destination` for Files

`--output` is the global response-format flag (`json`, `table`, `yaml`, `plain`). Use `--destination <path>` for downloaded package files.

### Uninstall is Destructive

`deploy uninstall` removes the Orchestrator folder and resources with no undo; run only after user request and verify the name. Change settings with `deploy upgrade --config-file` at the deployed version ([Change a live deployment's configuration](#change-a-live-deployments-configuration)). `--force` abandons unfinished jobs and deletes link-replaced resources/data; require consent ([When the uninstall is refused](#when-the-uninstall-is-refused)).

### Polling Units

`--poll-interval` is milliseconds (default 5000ms); `--timeout` is seconds (default 360s), as with `deploy run`.

## Related

- [pack-and-deploy.md](pack-and-deploy.md) -- Pack, publish, and deploy solutions
- [scenarios.md](scenarios.md) -- Multi-project recipes for resource-handling patterns
- [solution-overview.md](solution-overview.md) -- Solution overview and lifecycle
