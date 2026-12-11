# Activate & Manage

Activate deployed solutions, uninstall deployments, and manage published solution packages.

Waiting deployment commands print progress to stderr (`--log-file` redirects it, `--log-level error` silences it) and leave stdout as the final envelope; see [progress while deploying](pack-and-deploy.md#step-4-deploy-to-orchestrator).

> For full option details on any command, use `--help` (e.g., `uip solution deploy activate --help`).

## When to Use

- Activating a deployment that was not auto-activated
- Moving an existing deployment to another published version of its package in place — newer, or older to step back (when a redeploy is blocked because the deployment already exists)
- Cleaning up old or failed deployments
- Managing published package versions in the solution feed
- Removing solutions from Studio Web

## Prerequisites

- Authenticated — verify with `uip login status`; if not logged in, ask the user to run `uip login` (it opens an interactive browser flow)
- Solution deployed (see [pack-and-deploy.md](pack-and-deploy.md))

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

---

## Step 1: Activate a Deployment

`solution deploy run` activates by default. Use `deploy activate` only when:
- the deploy was started with `--skip-activate`, or
- the previous activation failed (e.g. missing config) and you've fixed the cause and want to retry without redeploying.

Activation provisions all solution components (processes, queues, assets, etc.) in the target folder:

```bash
uip solution deploy activate "MyDeployment" --output json

# With custom polling
uip solution deploy activate "MyDeployment" --timeout 600 --poll-interval 10000 --output json
```

| Option | Description | Default |
|--------|-------------|---------|
| `<deployment-name>` | Name of the deployment to activate (required) | -- |
| `--timeout <seconds>` | Polling timeout | 360 |
| `--poll-interval <ms>` | Polling interval | 5000 |

Successful activation returns `Data.OrchestratorUrl` and, when the installed folder key is known, `Data.FolderUrl`; use these [deployment links](pack-and-deploy.md#open-the-deployment-in-orchestrator) to open the deployment.

## Step 2: Check Deployment Status

After activation (or any deployment operation), verify the state:

```bash
# By deployment name (preferred): the record's state, found across feeds
uip solution deploy status "MyDeployment" --output json

# By deployment key (from deploy list, or DeploymentKey from deploy run / deploy upgrade): same, and it says when the key is superseded
uip solution deploy status <deployment-key> --output json

# By pipeline deployment ID (returned by deploy run): progress and errors of that run
uip solution deploy status <pipeline-deployment-id> --output json

# Or list all deployments and inspect
uip solution deploy list --output json
```

With a deployment name or key the answer is `Code: SolutionDeployment` (the pipeline-id form keeps `Code: SolutionDeployStatus`, so `Code` tells the two `Data` shapes apart) and `Data: { DeploymentKey, Superseded, CurrentDeploymentKey, InstallDeploymentKey, Name, PackageName, PackageVersion, NewPackageVersionAvailable, Operation, OperationStatus, DeploymentStatus, ActivationStatus, Actions, PendingResources?, NextSteps? }`.
The state fields describe the **current** record of that deployment: `Superseded: true` means the key you passed belongs to an earlier record (every operation creates a new one) and `CurrentDeploymentKey` is the one to use from now on.
A name is never `Superseded`: it resolves to whatever record is current, and `DeploymentKey` equals `CurrentDeploymentKey`.
`DeploymentStatus` is the record's own status — `SuccessfulActivate` when the version runs, `SuccessfulInstall` when it is installed and waits — and every session can read it; `ActivationStatus` and `Actions` come from the deployment search, read only from this record's own row — an external app can read it on a server with the Pipelines deployment search, a user session everywhere.
`PendingResources` comes from the deployment's activation check, which an external app can read too on current servers; on older servers it needs a user session.
When the search has no row for the record, a current server still gives `ActivationStatus` (`NeedsSetupToActivate` or `ReadyToActivate`, from that same check) with `Actions: null`.
Otherwise — an older server, or a session that cannot read them — the answer is `ActivationStatus: null`, `Actions: null`, no `PendingResources`, and a `NextSteps` line saying why (never an empty `Actions` list, which would mean the service offers no action).
`NextSteps` is present exactly when the deployment is not live; `PendingResources` lists the resources that still need configuration (`Kind`, `Name`, `Type`), why (`Reason`, from the activation validation — `[CNS1072] You will need to authenticate this connection before proceeding further` for a connection; `null` when the server gives none), and where (`FolderPaths`, the Orchestrator folders the resource lives in; `null` when the server does not report them).
A key is looked up across every feed; on a server without that lookup, a key outside the tenant feed needs `--personal-workspace` or `--feed <name-or-key>`, as with `deploy list`.

**A feed that could not be searched is not a missing name.** Without a feed flag, `deploy status <name>`, `deploy activate`, `deploy uninstall` and `deploy delete` search the tenant feed, then your Personal Workspace, then each folder feed you can reach. They say "not found" (`ErrorCode: not_found`) only when every feed answered. When a feed could not be searched (feed service down or refusing the session, the feed list unreadable) and no other feed has the name, the failure names the feeds it could not search and its `ErrorCode` comes from that failure — `server_error`, `network_error`, `authentication_required`, `permission_denied`, … — never `not_found`. `Retry` follows it: `RetryLater` for an outage, `RetryWillNotFix` for a 401/403. Do not treat the name as wrong: do what `Instructions` say (log in again, fix the session's access, or retry later). To check one feed yourself, pass `--personal-workspace` or `--feed <name-or-key>`; when the feed list itself failed, only `--personal-workspace` helps, since `--feed` resolves through that list.

> The pipeline-id form reads the run against the **tenant** feed and takes no
> feed flag, so it cannot see a run in a Personal Workspace or a folder feed.
> For those, ask by deployment name, or use `uip solution deploy list
> --personal-workspace` / `--feed <name-or-key>`, which do scope. An external
> app gets `--feed` only from a server that passes the
> [feed check](#external-apps-and-folder-feeds), and never
> `--personal-workspace`.

### External apps and folder feeds

Every command that targets a folder feed checks an external-app (client-credentials) session first: `deploy list`, `deploy status`, `deploy config get`, `deploy run`, `deploy upgrade`, `deploy activate`, `deploy uninstall`, `deploy delete`, `publish`, `packages list` and `packages delete`. Before the first feed request the CLI asks the server once (a single-row search sent with the feed) and goes ahead only when the response echoes the feed header back. The server may ignore the feed on client-credentials requests, and then the command would run against the tenant feed: a read would answer with the tenant feed's rows, a write would create or change a tenant-feed deployment or package.

- **Echo missing, or the check refused:** the command is refused (`ErrorCode: permission_denied`, `Retry: RetryWillNotFix`) and sends no feed request. The check is a read, so the app also needs `Solutions.Deployments.Read` (`Solutions.Packages.Read` for `publish`, `packages` and `deploy config get`); the refusal names the scope when that is what failed.
- **No answer (no connection, timeout):** it decides nothing. The command fails `ErrorCode: network_error`, `Retry: RetryLater`, sends no feed request, and is worth retrying.
- **`--personal-workspace`** is always refused to an external app: an app has no Personal Workspace.
- A user session skips the check, and so does any request on the tenant feed. A session whose kind cannot be read from its token may read a feed but not write to it.

When refused, run the command with a user session, or drop the feed flag to use the tenant feed.

## Upgrade a Deployment In Place

When the package is **already deployed**, `deploy run` stops before installing and points you here. Under an external app (client-credentials) login it does not stop: it reports the existing deployment as a warning and deploys anyway, so a CI job that re-runs `deploy run` keeps working (on a server without the Pipelines deployment search the check is skipped, also with a warning). Re-running `deploy run` under the same `--name` would not add a second copy — the install is keyed on the name, so it updates that deployment in place with the configuration you pass. To move a deployment to another version while keeping the configuration already set on it, upgrade it in place (the same as the Orchestrator UI's "Upgrade" button). `deploy upgrade` does that from the CLI, so you don't have to open the UI:

```bash
# By key (the Key from `deploy list`): name, package and feed are read from
# the deployment, so nothing else is needed
uip solution deploy upgrade <DEPLOYMENT_KEY> --output json

# By name, to the newest published version (default), waiting for it to finish
uip solution deploy upgrade --name <DEPLOYMENT_NAME> --package-name <PACKAGE_NAME> --output json

# A specific version — the CI/CD form: no version lookup
uip solution deploy upgrade --name <DEPLOYMENT_NAME> --package-name <PACKAGE_NAME> \
  --version 2.0.0 --output json

# A deployment in your Personal Workspace feed
uip solution deploy upgrade --name <DEPLOYMENT_NAME> --package-name <PACKAGE_NAME> \
  --personal-workspace --output json

# Start it and return immediately
uip solution deploy upgrade --name <DEPLOYMENT_NAME> --package-name <PACKAGE_NAME> \
  --no-wait --output json

# Discard the pending draft a rejected attempt left behind, then upgrade
uip solution deploy upgrade <DEPLOYMENT_KEY> --version 2.0.0 --discard-draft --output json

# Change only the configuration: same version, edited config file
uip solution deploy upgrade <DEPLOYMENT_KEY> --version <DEPLOYED_VERSION> --config-file config.json --output json

# Replace the deployment's tags and business area with the upgrade (newer CLI builds)
uip solution deploy upgrade --name <DEPLOYMENT_NAME> --package-name <PACKAGE_NAME> \
  --tags critical region=EMEA --business-area Finance --output json

# Confirm the permanent deletion of resources the upgrade stops using (newer CLI builds)
uip solution deploy upgrade <DEPLOYMENT_KEY> --version 2.0.0 --acknowledge-permanent-deletion --output json
```

Find the deployment's key, name and package with `uip solution deploy list`. On success the output is `Code: SolutionDeployUpgrade`, `Data: { Status, Operation, DeploymentName, ToVersion, PipelineDeploymentId, DeploymentKey, DeploymentStatus, Actions, ActivationStatus, OrchestratorUrl, FolderUrl }`, plus `PendingResources` (each with its `Reason` and `FolderPaths`) and `NextSteps` when the deployment is not live; the key form adds `FromVersion` (the version left behind) and `InstallDeploymentKey` — the key that stays the same across upgrades, so a pipeline that comes back later should store that one, not `DeploymentKey`, which changes with every upgrade. `Status` is the pipeline run's terminal status — `DeploymentSucceeded` once the upgrade landed, or `Accepted` with `--no-wait` (where `Operation`, `DeploymentKey`, the state fields, and the links are absent, because no run has finished to report them). `DeploymentStatus` and `ActivationStatus` are the second axis: whether the new version **runs** (see below). `PipelineDeploymentId` is what `uip solution deploy status` reads. With `--discard-draft`, `DiscardedDraftKey` names the draft that was deleted first; it is absent when there was none. With `--acknowledge-permanent-deletion`, `PermanentlyDeletedResources` names each resource (`kind 'name'`) that was confirmed and deleted; it is absent otherwise.

Use the returned [deployment links](pack-and-deploy.md#open-the-deployment-in-orchestrator); `FolderUrl` is present only when the installed folder key is known.

`--tags` and `--business-area` **replace** the deployment's tag set (the
package version's own tags are added back); the server-version traps and the
lack of a CLI read-back are in
[Deployment metadata](pack-and-deploy.md#deployment-metadata-business-owner-tags-and-business-area).
The business owner is set at `deploy run` only. With the key form, give the
key **before** `--tags`: a variadic option swallows the arguments after it,
so `--tags a b <DEPLOYMENT_KEY>` reads the key as a third tag and the command
is refused for naming no deployment. When such an upgrade is refused (a
pending draft, the permanent-deletion confirmation), the retry command the
refusal prints carries the same `--tags` / `--business-area`, like
`--config-file` — run it as printed and the metadata write is kept.

On newer CLI builds a successful upgrade also checks that the deployment's folder can run the unattended jobs of the new version's RPA processes, test cases and MCP servers. It reports any missing runtime in `Data.Warnings` (also logged on stderr unless `--log-level` or `--log-file` says otherwise) and still exits as a success. Assign a machine to the folder instead of upgrading again — see [Folder runtime check](deploy-folder-runtimes.md).

**Behavior and limits:**

- The deployment's **existing configuration is preserved** — the server carries each unchanged resource's configuration forward and takes only changed specs from the new package, so an upgrade does not regenerate a credential asset's secret. Resources the new version adds are created. This is the reason to use `deploy upgrade` rather than uninstall-and-redeploy. The configuration is what the deploy and each `--config-file` upgrade set: an asset value edited after the deploy, in Orchestrator or with `uip or assets update`, is put back to the configuration's value by the next upgrade, a credential's rotated password included. Change a value through the configuration instead ([Change a live deployment's configuration](#change-a-live-deployments-configuration)); a value changed that way survives later upgrades that pass no file.
- **Both forms work from CI/CD.** The key form resolves the key through a Pipelines lookup that external apps (client-credentials) can call, so it needs neither `--package-name` nor `--personal-workspace`: name, package and feed come from the deployment itself, and a key stored before an earlier upgrade still resolves to the deployment's current generation — so pass either the `Key` from `deploy list` or an `InstallDeploymentKey` you stored; both reach the live deployment. The name form needs `--package-name` because nothing name-keyed in Pipelines reports the package; with `--version` as well it makes no version lookup. It does check the name exists first — the install route treats an unknown name as a fresh install, so a typo fails with `ErrorCode: not_found` instead of creating a deployment. On a server that predates the by-key lookup, a key answers `ErrorCode: not_found` and the message points at the name form.
- **An external app upgrades a Personal Workspace or folder-feed deployment only by key, and only on a server that passes the [feed check](#external-apps-and-folder-feeds).** Without the check the upgrade could run against the tenant feed and create a new deployment under the same name. The name form with `--personal-workspace` is always refused to an external app. Tenant-feed deployments work everywhere.
- **`Operation` is what tells you a version moved.** The install endpoint is unified, so asking for the version *already* deployed is a configuration change, not an upgrade. `Operation: "VersionChange"` means the version moved; `"ConfigurationChange"` means it did not and the configuration was re-applied instead. Read it rather than treating `DeploymentSucceeded` as proof of a new version — there is no pre-flight refusal: the name form makes no read that knows the deployed version, and the key form reports what the server did rather than second-guessing it (its `FromVersion` is there for the comparison if you want one).
- **The package is validated against the target before anything is installed.** The upgrade goes through the same Pipelines install as `deploy run`, which the server treats as an in-place upgrade when the deployment name already exists with the same package and a different version. Validation runs first, so a configuration the target rejects fails the command (exit `1`, `ErrorCode: invalid_argument`, `ValidationFailed` in `Message`) with the per-resource errors in `Instructions` and **the deployment still on its current version** — nothing is half-installed. Earlier CLI versions installed straight away and a late validation failure could strand the deployment in a state that offered only *Uninstall*.
- **A rejected attempt leaves a pending draft, and the draft owns the deployment until it is finished or discarded** — the same rule as the Orchestrator UI, which then offers only "continue editing" and "delete draft". The live version keeps running, but the next request for that deployment would reuse the draft rather than do what was asked. `Instructions` on the failure name the draft by its key. While it exists, `deploy upgrade` refuses the deployment before sending anything (`ErrorCode: invalid_argument`, naming the draft's key and the version it targets), with or without `--config-file`, because the server would re-run the rejected attempt in place of the upgrade. Two ways out:
  - **Drop the attempt:** once the cause is fixed, `deploy upgrade <deployment-or-draft-key> --discard-draft [--version <v>]` deletes the draft and upgrades the live version with its own configuration. It works from CI/CD by key; the name form finds the draft only with a user session. A draft still being validated cannot be discarded yet (`Retry: RetryLater`). On a server without the Pipelines discard endpoint the command says so and installs nothing — delete the draft in Orchestrator (Solutions → the deployment → Delete draft), then retry.
  - **Finish the attempt:** re-run the `deploy run` that failed, with the **same** `--package-version` and a corrected `--config-file` — the server re-validates the draft with the new file. Settings and resource links the file does not name keep the values the draft was rejected with, so name every one you mean to change.
  - A deployment whose *first* install never completed has nothing to upgrade: finish it with `deploy run`, or delete the draft in Orchestrator.
  - **Not for a draft that only awaits permanent-deletion consent** (next bullet): that one is neither fixed nor discarded but re-run with `--acknowledge-permanent-deletion`, and `--discard-draft` there means *upgrade with the deployment's current links*, which keeps the resources.
- **An upgrade that would permanently delete resources needs consent.** When the upgrade unlinks a queue or bucket that no other folder uses, Orchestrator deletes it with its data, and newer servers ask first (schedule error `4026`). Older servers ask instead when a link replaces a copy the deployment installed. Newer CLI builds then stop: `Upgrading '<name>' will permanently delete <n> resource(s) along with their data: <kind> '<name>', …` (`ErrorCode: invalid_argument`), the resources also in `Data.PermanentDeletionResources` (shape in [When a deploy would permanently delete resources](pack-and-deploy.md#when-a-deploy-would-permanently-delete-resources)), the deployment still on its version, and the attempt kept as a pending draft. Ask the user, then either:
  - **Confirm:** run the **same** `deploy upgrade` command with `--acknowledge-permanent-deletion` added. **Never** add `--discard-draft`, which deletes the draft that carries the configuration being confirmed and upgrades without it while still reporting success; the command refuses the two together on such a draft. With the flag, a pending draft of the same version that awaits this confirmation is re-run instead of refused as above; each listed resource is acknowledged, the upgrade runs once more within the same `--timeout`, and `PermanentlyDeletedResources` names what was deleted. A second refusal stops the command (no loop), and a refused acknowledgement (`Acknowledging the permanent deletion of … failed: …`) stops it before the second install. The flag has no effect with `--no-wait`, which never sees the run end: such a draft is refused as without it.
  - **Keep the resources:** `deploy upgrade <draft-key> --discard-draft [--version <v>]` without the flag, which upgrades with the deployment's current links, or re-link or share those resources in Orchestrator first.
  - On a CLI build without the flag the option is unknown; against a server that predates the confirmation, the upgrade never reaches a terminal status and the command reports its usual timeout (`did not finish within …s`, "It may still be running").
- By default the command **waits** for the install to reach a terminal state (`--timeout <seconds>`, default 300; `--poll-interval <ms>`, default 5000). Pass `--no-wait` to return as soon as the install is accepted.
- A failure reports the server's reason (for example `Solution folder not found` when the deployment's solution folder was deleted), not a bare status. The reason normally comes from the pipeline run itself; when the run record has already been recycled the CLI reads the deployment's validation result instead, and says `the server reported no reason.` only when the server genuinely gives none.
<!--skill-flavor:headless-sign-in-1:start-->
- **`Status: DeploymentSucceeded` does not mean the new version runs.** Read `DeploymentStatus` and `ActivationStatus` in the same output. `SuccessfulInstall` / `NeedsSetupToActivate` means the new version is installed but does not run until activation setup is completed in Orchestrator (Tenant > Solutions > Deployments; click **Activate deployment** on the deployment, which the UI shows as **Inactive (Needs setup)**) — typically an Integration Service connection whose configuration the upgrade could not carry over; `PendingResources` names it with the `Reason` the activation validation gives and the Orchestrator folders it lives in (`FolderPaths`), and `NextSteps` says what to do. On current servers this report is the same for an external app (CI/CD) as for a user session. The old version keeps running meanwhile. Do **not** run the upgrade again: the content is already there. Authenticating a connection in place is done in Orchestrator's Setup activation, or with `uip is connections edit <CONNECTION_ID>` (prints a sign-in link; a shell connection with basic, API key, personal access token or custom auth can sign in with no browser, see the next bullet), then `uip solution deploy upgrade <DEPLOYMENT_KEY> --version <DEPLOYED_VERSION>` to re-validate, and `uip solution deploy activate <DEPLOYMENT_NAME>`. To link the pending resources to existing ones instead (for example an authenticated connection), use the CLI: [Change a live deployment's configuration](#change-a-live-deployments-configuration). `deploy activate` is refused with `4007 … cannot be activated` until one of the two is done. Do not uninstall to relink: that throws the deployment's history away. `ReadyToActivate` / `Inactive` is different: run `uip solution deploy activate <deployment-name>`. A pipeline that ends at `ValidationFailed` while the record reports `SuccessfulInstall` is reported the same way — the install landed and the errors, which open `NextSteps`, come from the activation validation the pipeline runs after the install (measured on both `deploy run` and `deploy upgrade`) — not as a rejected attempt.
<!--skill-flavor:headless-sign-in-1:end-->
- **Any published version of the same package is a valid target.** Omit `--version` to take the newest (one extra lookup), or pass `--version <version>` for a specific one — including an older version, to step back. Requesting the version already deployed is not refused; it comes back as `Operation: "ConfigurationChange"` (see above) — unless a pending draft is in the way, which is refused whatever the version (see above), the one exception being a same-version draft that awaits permanent-deletion consent, which `--acknowledge-permanent-deletion` re-runs.
- **A key is one record, not the deployment.** `deploy run`, `deploy upgrade` and the Orchestrator wizard each create a new deployment record with its own key; `deploy list` shows the newest one, and `InstallDeploymentKey` is the one that never changes. A key from before an upgrade is *superseded*: `deploy upgrade <key>` resolves it to the deployment's current generation through the Pipelines lookup and upgrades that; on a server without the lookup, a user session's fallback reads the record's name and continues as the name form, so the version you ask for is what moves, and asking for the version already live is a `ConfigurationChange`. `deploy status <key>` answers `Superseded: true` with `CurrentDeploymentKey`. Store `InstallDeploymentKey`, or take the current key from `deploy list`.
<!--skill-flavor:headless-sign-in-2:start-->
- **A shell connection from a deploy needs a sign-in before activation.** For basic, API key, personal access token or custom auth, load the uipath-platform skill and sign it in with `uip is connections edit <connection-id> --auth-type <auth-type> --field <key>=env.NAME`. Ask the person which auth type the account uses. Run the command first with no `--field` to list the missing fields: when the key is wrong, a `Data.MissingFields` row named `authType` lists the allowed keys in `Hint`. Check `uip is connections edit --help` for `--field` first. Never ask for the secret in chat and never write it in the command: the person sets `NAME` in the agent's shell. After the sign-in, re-validate with `uip solution deploy upgrade <DEPLOYMENT_KEY> --version <DEPLOYED_VERSION>`. When `ActivationStatus` is `ReadyToActivate`, run `uip solution deploy activate <deployment-name>`. For an OAuth connector, click **Activate deployment** in Orchestrator.
<!--skill-flavor:headless-sign-in-2:end-->
- **An abandoned activation wizard has an exit.** Starting the wizard in Orchestrator and leaving it creates an `ActivationSetup` / `Draft` record on top (`Actions: [Install, Delete]`). `uip solution deploy delete <deployment-name> --yes` removes that record alone, so ask the user before you run it: it throws away the setup they started. The installed record is the head again, still `NeedsSetupToActivate`, folder and resources untouched. Finishing the wizard instead lands `ActivationSetup` / `Successful` / `Active`.
- The server decides what may be upgraded, and refuses synchronously — before any `PipelineDeploymentId` exists — when the deployment name does not exist, when it belongs to a different package than `--package-name`, when an operation is already in progress on it, when a pending draft for another version stands in the way (reported as the pending-draft refusal above), or when it is not in an upgradeable state. A deployment an **earlier CLI version** left in `ValidateError` (the late-validation state described above) is upgradeable on current Orchestrator, which is how you move it on; on an older Automation Solutions build it is refused, and uninstall-and-redeploy is the only way out. That loses the deployment's folder, resources and history, so take it only after the user agrees ([Step 3](#step-3-uninstall-a-deployment)).

### Change a live deployment's configuration

`deploy upgrade` takes `--config-file`, the same JSON / YAML file `deploy run --config-file` takes, and sends it with the install. With `--version` set to the deployed version nothing else moves: the result reads `Operation: "ConfigurationChange"` on the same deployment, history and `InstallDeploymentKey` kept.

```bash
uip solution deploy config get <PACKAGE_NAME> --package-version <DEPLOYED_VERSION> -d config.json --output json
uip solution deploy config link config.json <RESOURCE_NAME> --name <EXISTING_NAME> --folder-path <FOLDER_PATH>
# keep only the resources you change in config.json
uip solution deploy upgrade <DEPLOYMENT_KEY> --version <DEPLOYED_VERSION> --config-file config.json --output json
uip solution deploy activate <DEPLOYMENT_NAME> --output json
```

1. **Keep only the resources you change in the file.** Each resource the file names is applied as written, so a file straight from `config get` resets those resources to the package defaults (an empty required value, such as an asset's, is refused). A resource the file leaves out keeps its configured values ([Behavior and limits](#upgrade-a-deployment-in-place)).
2. **Always pin `--version`** to the deployed one, on `config get` and on `upgrade`. Without it, the upgrade moves to the newest published version.
3. Add the deployment's `--personal-workspace` / `--feed` to `config get` when it is not on the tenant feed.
4. A link keeps the copy the deployment installed unless it says `deleteInstalledCopy: true` (`config link --delete-installed-copy`); a link without the key is sent as `false`.
5. A rejected attempt leaves a pending draft. Fix the file, then run the `--discard-draft` command the refusal prints; it carries the same `--config-file` — and the same `--tags` / `--business-area` when they were passed.

## Step 3: Uninstall a Deployment

Remove a deployment, including all provisioned resources and the Orchestrator folder.

**Only when the user asks for it.** Uninstall a deployment only when the user asked for it to be removed. When it is your idea, or a CLI message suggests it (`deploy run` offers it when the package is already deployed), ask first. Name the deployment and say what goes: its Orchestrator folder, every resource it provisioned there with their data, and its history, since a later deploy under the same name starts a new deployment. There is no undo. The CLI requires `--yes`, but `--yes` is not the user's consent.

Uninstall is never a step toward changing a deployment. Use these instead:

| To | Run |
|---|---|
| Point a live deployment at other connections or resources, or change its settings | `deploy upgrade <key> --version <deployed-version> --config-file <file>` ([Change a live deployment's configuration](#change-a-live-deployments-configuration)) |
| Finish a deployment that is `NeedsSetupToActivate` | Setup activation in Orchestrator, or `uip is connections edit` for the connection, then `deploy upgrade` at the deployed version and `deploy activate` ([Behavior and limits](#upgrade-a-deployment-in-place)) |
| Move it to another version | `deploy upgrade` ([Upgrade a Deployment In Place](#upgrade-a-deployment-in-place)) |
| Get past `deploy run` refusing a package that is already deployed | `deploy upgrade` for that deployment, or `deploy run --yes` with a new `--name` for a second copy |
| Drop a pending draft on a live deployment | `deploy upgrade <key> --discard-draft` |

```bash
uip solution deploy uninstall "MyDeployment" --yes --output json

# With custom polling
uip solution deploy uninstall "MyDeployment" --yes --timeout 600 --poll-interval 10000 --output json

# Past uncompleted jobs and the permanent deletion of linked resources -- only with the user's consent
uip solution deploy uninstall "MyDeployment" --force --output json
```

| Option | Description | Default |
|--------|-------------|---------|
| `<deployment-name>` | Name of the deployment to uninstall (required) | -- |
| `-y, --yes` | Confirm the uninstall (required; the CLI never prompts) | -- |
| `--force` | Uninstall past uncompleted jobs and the permanent deletion of resources replaced by links (sends `forceUninstall: true`); implies `--yes`. See [When the uninstall is refused](#when-the-uninstall-is-refused) | off |
| `--timeout <seconds>` | Polling timeout | 360 |
| `--poll-interval <ms>` | Polling interval | 5000 |

This is destructive -- it removes the Orchestrator folder and all resources that were provisioned by the deployment.

### When the uninstall is refused

Orchestrator refuses an uninstall for two causes the caller may override. Both fail with `ErrorCode: invalid_argument` and `Retry: RetryWillNotFix` -- the consent is the flag, so retrying without it changes nothing:

- **Uncompleted jobs** in the deployment's folder (`[2824] Jobs are not in final state yet.`): `Message` "Uninstall failed with status: FailedUninstall: this deployment has uncompleted jobs; --force uninstalls anyway.", `Data.JobsNotInFinalState: true`.
- **Permanent deletion** of installed resources that were replaced by links: `Message` "...uninstalling it permanently deletes these resources and their data: Queue 'Invoices', ...", `Data.PermanentDeletionResources: [{ Key, Kind, Name }]`. On newer servers the refusal can come synchronously instead (HTTP 409, error `4026`, after an earlier attempt): `Message` "Deployment '<name>' was not uninstalled: ...", nothing ran.

`Data` also carries `DeploymentName` and `InstanceId`. Show the user the cause and the listed resources and ask. Only on explicit consent re-run with `--force` (no `--yes` needed): unfinished jobs are abandoned, and the listed resources are deleted with their data. Without consent, do not uninstall; for uncompleted jobs alone, letting them finish and running the command again without `--force` also works.

**Do not force a blocked uninstall.** When the validation also holds an error `--force` cannot skip, the failure does not offer `--force` and says `Retry: RetryLater`; the 409 form reads "Deployment '<name>' was not uninstalled: its Uninstall validation reports errors that --force cannot get past: [code] text"; after a `FailedUninstall` run the service's own reasons are printed instead. Resolve that error in Orchestrator, then run `deploy uninstall <name> --yes` again (it then asks for any confirmation on its own).

A CLI build that predates the flag rejects `--force` as an unknown option: update the CLI, or force-uninstall from the Orchestrator Solutions UI. Older servers already accept `forceUninstall` (the UI's force uninstall uses it).

### Then Delete the Deployment Record

Uninstall does not remove the deployment itself. It stays in `deploy list`, and Orchestrator refuses to uninstall it a second time. Ask before you remove it, as for the uninstall: `deploy delete` removes the record and its history (for a draft, the version and configuration it holds), and there is no undo. Remove it with:

```bash
uip solution deploy delete "MyDeployment" --yes --output json
```

The service offers one action per state, and `deploy list` reports which in `Actions`:

| Deployment state | `Actions` | What removes it |
|---|---|---|
| Installed | `SetupActivation, Uninstall, Upgrade` | `deploy uninstall` |
| Uninstalled | `Delete` | `deploy delete` |
| Never installed (`Draft`, e.g. a failed install) | `Install, Delete` | `deploy delete` |

So a full clean-up is two commands, and the two are never interchangeable. `deploy delete` reads the action list first: when the record lists actions but not `Delete` it refuses locally and names the command to run instead, so it cannot remove a live deployment's resources. A record that lists no actions at all is the exception — nothing is known about it, so the request goes to the server and the server decides.

**It works from CI/CD.** On a server with the Pipelines delete route, an external app (client-credentials) login can delete tenant-feed records, so a pipeline can clean up after its own uninstalls and failed installs. On an older server, a user session falls back to the previous route, and an external app is refused (`ErrorCode: permission_denied`, `Retry: RetryWillNotFix`) with nothing deleted: run that delete with a user session. A draft that is still being validated cannot be deleted yet (`Retry: RetryLater`); wait for its run to finish, then retry.

The leftover record does not block a redeploy of the same package, so the delete is housekeeping. Suggest it when a tenant is shared, where uninstalled and failed deployments otherwise accumulate in every `deploy list`, and run it once the user agrees.

## Step 4: List Published Packages

View all solution packages that have been published to the feed:

```bash
uip solution packages list --output json

# Paginate and sort
uip solution packages list --limit 20 --sort-by "Name" --sort-order "Ascending" --output json
uip solution packages list --limit 50 --offset 50 --output json   # page 2

# Filter by name (server-side substring match on the package name, case-insensitive)
uip solution packages list --name "Invoice" --output json
```

| Option | Description | Default |
|--------|-------------|---------|
| `--limit <n>` | Number of results to return | 50 |
| `--offset <n>` | Number of results to skip (page start) | 0 |
| `--name <pattern>` | Server-side substring match on the package name | -- |
| `--sort-by <field>` | Sort field | -- |
| `--sort-order <dir>` | `Ascending` or `Descending` | -- |

The response's `Pagination` block reports `Total` (all matches on the server) and `HasMore`. If `HasMore` is `true`, re-run with `--offset <previous offset + Returned>` to fetch the next page — a package missing from the first page is not necessarily absent. The list is tenant-scoped: packages published on another tenant of the same organization do not appear; check the active tenant with `uip login status`.

## Step 5: Download a Package Version

Download a published solution package .zip from the solution feed:

```bash
# Latest ready/active version, saved as ./MySolution.<version>.zip
uip solution packages download "MySolution" --output json

# Specific version, saved to a directory or full file path
uip solution packages download "MySolution" "1.0.0" --destination ./packages/ --output json
uip solution packages download "MySolution" --package-version "1.0.0" --destination ./packages/MySolution.1.0.0.zip --output json
```

Use `--destination <path>` for the local output file or directory. Reserve `--output json` for the CLI response format when you need to parse the command result.

On CLIs that report it, `Data.SolutionId` is the ID of the solution the package was packed from (the `.uipx` `SolutionId`). It is how a deployed package leads back to its source: when that solution is in Studio Web, `uip solution download <SolutionId> --extract` exports it. Find the package of a deployment with `uip solution deploy list` (`PackageName`, `PackageVersion`). A CLI that predates the field never reports it; a newer one leaves it out only when the archive carries no solution ID.

| Option | Description | Default |
|--------|-------------|---------|
| `<package-name>` | Published solution package name | -- |
| `[package-version]` | Package version to download | Latest ready/active version |
| `--package-version <version>` | Version selector alternative to the positional version | Latest ready/active version |
| `--destination <path>` | Local .zip file path or directory | Current directory |

## Step 6: Delete a Package Version

Remove a specific version of a published package from the solution feed:

```bash
uip solution packages delete "MySolution" "1.0.0" --yes --output json
```

Arguments: `<package-name> <package-version>`. This deletes only the specified version, not all versions of the package. `--yes` is required and never prompts: delete a version only when the user asks, never to get past a publish 409 ([Version Bumping](pack-and-deploy.md#version-bumping)).

## Step 7: Delete from Studio Web

Remove a solution from Studio Web (browser-based editor). This is separate from deployment management:

```bash
uip solution delete <solution-id> --output json
```

This removes the solution from Studio Web. It does **not** affect any deployed instances in Orchestrator.

---

## Complete Example

List deployments, uninstall an old one the user asked to remove, and clean up the published package version:

```bash
# List current deployments
uip solution deploy list --limit 20 --output json

# Uninstall the old deployment
uip solution deploy uninstall "MySolution-v1" --yes --output json

# Remove the record it leaves behind
uip solution deploy delete "MySolution-v1" --yes --output json

# Verify it was removed
uip solution deploy list --output json

# Clean up the old package version from the feed
uip solution packages list --output json
uip solution packages delete "MySolution" "1.0.0" --yes --output json
```

---

## Variations and Gotchas

### `deploy uninstall` vs `solution delete`

These are different operations targeting different systems:

| Command | What it removes | System |
|---------|----------------|--------|
| `deploy uninstall <name>` | Orchestrator folder, provisioned resources | Orchestrator |
| `deploy delete <name>` | The deployment left behind by an uninstall, a superseded version, or a failed install | Orchestrator |
| `solution delete <id>` | Solution project | Studio Web |

Uninstalling a deployment does not remove the package from the solution feed. Deleting from Studio Web does not affect Orchestrator deployments.

### Activation Provisions Components

Activation is not instant. It provisions processes, queues, assets, and other resources in the Orchestrator folder. The command polls until completion or timeout. For large solutions, consider increasing `--timeout`.

### `packages delete` Deletes One Version

`packages delete` takes both a name **and** a version. It deletes only that specific version. To remove all versions, you must delete each one individually.

### `packages download` Uses `--destination` for Files

`--output` is the global CLI response format flag (`json`, `table`, `yaml`, `plain`). For downloaded solution package files, use `--destination <path>` so commands can also keep `--output json` for parseable results.

### Uninstall is Destructive

`deploy uninstall` removes the Orchestrator folder and all resources inside it. There is no undo. Run it only when the user asked for that deployment to be removed, and verify the deployment name carefully before running this command. To change a deployment's connections or settings, use `deploy upgrade --config-file` at the deployed version instead ([Change a live deployment's configuration](#change-a-live-deployments-configuration)). `--force` goes further -- it abandons unfinished jobs and deletes resources replaced by links with their data -- so pass it only with the user's consent ([When the uninstall is refused](#when-the-uninstall-is-refused)).

### Polling Units

Same as `deploy run`: `--poll-interval` is in **milliseconds** (default 5000ms), `--timeout` is in **seconds** (default 360s).

---

## Related

- [pack-and-deploy.md](pack-and-deploy.md) -- Pack, publish, and deploy solutions
- [scenarios.md](scenarios.md) -- Multi-project recipes for resource-handling patterns
- [solution-overview.md](solution-overview.md) -- Solution overview and lifecycle
