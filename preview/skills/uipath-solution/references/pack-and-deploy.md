<<<<<<< preview
# Pack & Deploy

Pack a solution, publish it to a feed, and deploy it to Orchestrator with optional configuration. For full option details on any command, use `--help` (e.g., `uip solution deploy run --help`).

## When to Use

- Deploy to staging or production.
- Run CI/CD pack, publish, and deploy pipelines.
- Promote dev → staging → production.

## Prerequisites

- Verify authentication with `uip login status`; if needed, ask the user to run `uip login` (interactive browser flow).
- Have a solution ready; see [develop-solution.md](develop-solution.md).
- Verify `.uipx` and `resources/solution_folder/` agree on the project set; see [develop-solution.md - Always verify state after every mutation](develop-solution.md#always-verify-state-after-every-mutation).

## Flow

```mermaid
graph LR
    R["(optional)<br/>solution restore"] --> A[solution pack]
    A --> B[solution publish]
    B --> C[deploy config get]
    C --> D[config set / link]
    D --> E["deploy run<br/>(auto-activate by default)"]
    B --> E
    E --> F[deploy status]
    E --> G[deploy list]
    E -->|--skip-activate| H[deploy activate]
```

## Step 0 (Optional): Restore Dependencies

Run:

```bash
uip solution restore ./MySolution --output json
```

| Option | Description | Default |
|--------|-------------|---------|
| `<solution-path>` | Solution directory (containing a `.uipx`) or a `.uis` file (required) | -- |
| `--login-validity <minutes>` | Minimum minutes left on the access token before the CLI refreshes it before restore starts | 10 |
| `--nuget-sources-config-path <path>` | Local `NuGet.config` whose sources are added to the default ones | -- |
| `--feed-folder <name>` / `--exclude-configured-sources` | Add a folder feed or drop the built-in feeds — see [Dependency feeds](pack-build-guide.md#dependency-feeds) | -- |

Restore resolves dependencies in place, produces no package, and needs `uip login` for private feeds. `pack` restores internally; use restore in CI to fail fast on unavailable feeds. Skip it for a plain local pack.

## Step 1: Pack the Solution

Run:

```bash
uip solution pack ./MySolution ./output --output json
uip solution pack ./MySolution ./output --name "MySolution" --version "2.0.0" --output json
```

| Option | Description | Default |
|--------|-------------|---------|
| `<solution-path>` | Directory containing a `.uipx` or `.uis` file (required) | -- |
| `<output-path>` | Directory where the .zip will be written (required unless `--dry-run`) | -- |
| `--name <name>` | Override the package name. Renames the solution archive only; member package ids keep the `.uipx` name ([Member package ids](pack-build-guide.md#member-package-ids)) | Solution folder name (or `.uis` file name) |
| `--version <version>` | Set the package version | `1.0.0` |
| `--nuget-sources-config-path <path>` | Local `NuGet.config` whose sources are added to the default ones | -- |
| `--feed-folder <name>` / `--exclude-configured-sources` | Add a folder feed or drop the built-in feeds — see [Dependency feeds](pack-build-guide.md#dependency-feeds) | -- |
| `--skip-analyze` / `--ignored-rules` / `--governance-file-path` / `--governance-product` | Workflow analyzer and governance — see [Workflow analyzer and governance](pack-build-guide.md#workflow-analyzer-and-governance) | Analyzer on |
| `--skip-build` | Pack each coded app's existing build output instead of building it — see [Coded apps](pack-build-guide.md#coded-apps-pack-builds-them) | Build |
| `--signing-certificate-path <path>` | Sign each project `.nupkg` — see [Package signing](pack-build-guide.md#package-signing) | Unsigned |
| `--author <author>` | Set the package author on every member | The member's own, else `UiPath` |
| `--description <text>` | Set the package description on every member | The member's own, else `Created by UiPath` |
| `--package-format <format>` | Layout of the solution `.zip`: `classic` or `unified` — see [Package format](pack-build-guide.md#package-format). A `--project` pack refuses it | `unified` |
| `--dry-run` | Run the full pack pipeline against a temporary directory and discard the output — proves the solution packs without producing a package | off |

Output is `<output-path>/<name>_<version>.zip` (underscore, not dot); read the filename from `Data.Packages` or list `<output-path>`. Pack runs the same resource sync as `solution resources refresh` before it bundles, so no refresh is needed first; run refresh only to see what pack will import or create. On failure, read the broken file from `Data.Projects`, not `Message`; see [Read `Data.Projects` on a failed pack](pack-build-guide.md#read-dataprojects-on-a-failed-pack). Before `--exclude-configured-sources`, read [Dependency feeds](pack-build-guide.md#dependency-feeds): bare use can block official activity-package restore; `pack`, `restore`, and `cleanup` accept these options. Governance does not gate a build: pack can exit `0` without tenant policy; see [Governance does not gate a build](pack-build-guide.md#governance-does-not-gate-a-build).

`pack` builds coded apps on this machine (install, then `build`). Before packing a solution the user did not write, tell them first; git-ignore `.uipath-build.json`; see [Coded apps](pack-build-guide.md#coded-apps-pack-builds-them).

## Step 2: Publish to the Solution Feed

Run:

```bash
uip solution publish ./output/MySolution_2.0.0.zip --output json
uip solution publish ./output/MySolution_2.0.0.zip --tenant "Production" --output json
```

The package appears in `uip solution packages list` and is deployable.

<!--skill-flavor:publish-feed-discovery:start-->
### Publishing to a non-tenant feed

The default is the tenant feed. To target a Personal Workspace or folder feed, run:

```bash
uip solution feeds list --output json
```

`Data` is a list of `{ Name, Key, Type, IsMyPersonalWorkspace }`; `Type` is `Tenant`, `PersonalWorkspace`, or `Folder`. Use only listed feeds; other values fail with `is not an available publish location`. Other users' Personal Workspaces are filtered out. Publish with `--feed <name-or-key>` (name or folder key) or `--personal-workspace`:

```bash
uip solution publish ./output/MySolution_2.0.0.zip --feed "Finance" --output json
uip solution publish ./output/MySolution_2.0.0.zip --personal-workspace --output json
```
<!--skill-flavor:publish-feed-discovery:end-->

`--feed` and `--personal-workspace` are mutually exclusive:

| Command | Scope |
|---|---|
<!--skill-flavor:publish-feed-scope-row:start-->
| `uip solution publish --feed / --personal-workspace` | Upload feed |
<!--skill-flavor:publish-feed-scope-row:end-->
| `uip solution deploy run --feed / --personal-workspace` | Feed deployed from |
| `uip solution deploy list --feed / --personal-workspace` | Feed whose deployments are listed |
| `uip solution packages list --feed / --personal-workspace` | Feed whose packages are listed |
| `uip solution packages delete --feed / --personal-workspace` | Feed from which the version is deleted |

Deploy from the publishing feed: folder-feed or Personal Workspace packages are invisible to plain `deploy run`, and unscoped `packages list` shows only tenant packages. `deploy run --feed` also accepts `--parent-folder-path` / `--parent-folder-key` to select where deployment lands; without them it lands in the feed folder.

## Step 3 (Alternative): Upload to Studio Web

For browser editing, run instead:

```bash
uip solution upload ./MySolution --output json
```

`upload` targets Studio Web, not the solution feed, and cannot be used with `deploy run`. If `.uipx`'s `SolutionId` exists in Studio Web, it overwrites it; otherwise it imports a new solution. See [develop-solution.md § `upload` decides import or overwrite from what the cloud holds](develop-solution.md#upload-decides-import-or-overwrite-from-what-the-cloud-holds).

<!--skill-flavor:upload-tabs:start-->
`upload` always targets Studio Web's **Cloud workspace** tab, not Local. Local is a separate registration populated by Studio Web flows or Studio Desktop signing into the same tenant. `uip solution upload` does not address Local. `uip solution init` then `upload` creates a Cloud-tab solution; the disk folder has no live link afterward, so edits require re-upload (Cloud) or download (Local).
<!--skill-flavor:upload-tabs:end-->

## Step 4: Deploy to Orchestrator

By default, `deploy run` creates a folder, provisions resources, and activates:

```bash
uip solution deploy run -n "InvoiceAutomation-v2" \
  --package-name "MySolution" --package-version "2.0.0" \
  --folder-name "MySolutionFolder" --output json
```

Key options:

| Option | Description | Default |
|--------|-------------|---------|
| `-n, --name <name>` | Deployment name (required) | -- |
| `--package-name <name>` | Published solution package name (required) | -- |
| `--package-version <version>` | Package version to deploy (required) | -- |
| `--folder-name <name>` | New Orchestrator folder to create (required). Always creates; a taken name is collision-renamed, never reused — see [`deploy run` Always Creates a New Folder](#deploy-run-always-creates-a-new-folder) | -- |
| `--parent-folder-path <path>` | Parent folder under which the new folder is created | -- |
| `--parent-folder-key <key>` | Parent folder key (GUID, alternative to `--parent-folder-path`) | -- |
| `--config-file <path>` | Configuration file from `deploy config get` | -- |
| `--skip-activate` | Skip the post-deploy activation; leaves the deployment in `Inactive (Ready to activate)` | (off — auto-activate) |
| `--tags <tags...>` | Deployment tags, space-separated, each `name` or `name=value`. **Replaces** the tags of an existing deployment with this `--name`; a new deployment also inherits the package version's tags. Newer CLI builds — see [Deployment metadata](#deployment-metadata-business-owner-tags-and-business-area) | -- |
| `--business-area <value>` | Business area the registry groups the deployment under (e.g. `Finance`); sent as a deployment tag beside `--tags`. Newer CLI builds — see [Deployment metadata](#deployment-metadata-business-owner-tags-and-business-area) | -- |
| `--business-owner-key <id>`, `--business-owner-name <name>` | Business owner shown on the deployment: an organization user's Identity id and display name, both required together (find them with `uip admin users list --search <text>`). Newer CLI builds — see [Deployment metadata](#deployment-metadata-business-owner-tags-and-business-area) | -- |
| `--acknowledge-permanent-deletion` | Confirm that resources this deploy stops using are deleted with their data: a queue or bucket it unlinks that no other folder uses (older servers: an installed copy a link deletes, `deleteInstalledCopy: true`). Newer CLI builds only. See [When a deploy would permanently delete resources](#when-a-deploy-would-permanently-delete-resources) | (off — the deploy stops and lists them) |
| `--timeout <seconds>` | Polling timeout, applied per phase (deploy and, when not skipped, activate) | 360 |
| `--poll-interval <ms>` | Polling interval used during both phases | 5000 |
| `--login-validity <minutes>` | Minimum minutes left on the access token before the CLI proactively refreshes it before the deploy starts. Useful for long deploys close to token expiry. | 10 |
| `-t, --tenant <name>` | Tenant override | Current tenant |

A success has `Status: DeploymentSucceeded`, `ActivationStatus: SuccessfulActivate`, along with `DeploymentKey`, `PipelineDeploymentId`, `InstanceId`, and `OrchestratorUrl` / `FolderUrl` (when available). `NeedsSetupToActivate` is still `Result: Success`: `PendingResources` names resources, `Reason` is `[CNS1072] You will need to authenticate this connection before proceeding further`, `FolderPaths` is its Orchestrator folders (`null` when the server does not report them), and `NextSteps` gives the Orchestrator action. Do not deploy again. For `ReadyToActivate`, run `uip solution deploy activate <name>`. Any other refused activation is failure and includes `Retry activation with: uip solution deploy activate <name>`.

If activation validation fails after install, the pipeline may be `ValidationFailed` while `DeploymentStatus: SuccessfulInstall`; `Status` retains pipeline status, `NextSteps` contains errors, and deployment is successful. Older CLIs may say `Nothing was installed … pending draft` before settling; run `uip solution deploy status <name>`, confirm `DeploymentStatus: SuccessfulInstall`, and do not redeploy or delete.

This applies to every feed. A target-rejected configuration fails with exit `1`, `ErrorCode: invalid_argument`, `ValidationFailed` in `Message`, and per-resource errors in `Instructions`; nothing is provisioned. That is a `ValidationFailed` before the install; the one with `DeploymentStatus: SuccessfulInstall` (above) landed and is a success. `--wait` is accepted and does nothing (older CLIs needed it on those feeds). The rejected attempt remains a pending draft under `--name`, with its key in `Instructions`; see [A deploy that stops in `Draft`](#a-deploy-that-stops-in-draft).

Waiting prints plain stderr lines for each observed status change plus a heartbeat after at least 30 seconds without an update; lines include elapsed time and returned pipeline, operation, deployment, and activation statuses, with no percentage. This also applies to waiting `deploy upgrade`, `deploy activate`, and `deploy uninstall`; `upgrade --no-wait` returns immediately. `--log-file` routes progress to a file; `--log-level error` silences it. MCP `run_command` combines streams, so run with `--log-level error` when only the result is wanted. Stdout remains the final envelope: parse stdout alone for `--output json` and keep stderr visible.

<!--skill-flavor:tests-upload:start-->
A Tests project is packaged but is not a solution resource, so `deploy run` does not install it. Upload `<SOLUTION>.Tests.<PROJECT>.<VERSION>.nupkg` from `files/` in the packed `.zip` to the deployment folder feed:

```bash
uip or packages upload "<TESTS_NUPKG_PATH>" --folder-path '<FOLDER_PATH>' --output json
```

`<FOLDER_PATH>` is returned in `Data.FolderPath`. Upload is refused with `A testing project should contain at least one entry point.` unless a test case has `editingStatus` `Publishable` in `project.json`. Orchestrator creates the testing process; do not run `uip or processes create`, which is refused with `A testing process already exists for this package`.
<!--skill-flavor:tests-upload:end-->

To skip auto-activation (legacy behaviour — leaves the deployment in `Inactive (Ready to activate)`):

```bash
uip solution deploy run … --skip-activate --output json
```

### Deployment metadata: business owner, tags and business area

Newer CLIs support metadata on `deploy run`; `deploy upgrade` supports `--tags` and `--business-area`; see [Upgrade a Deployment In Place](activate-and-manage.md#upgrade-a-deployment-in-place):

```bash
uip solution deploy run … \
  --business-owner-key <OWNER_IDENTITY_ID> --business-owner-name '<OWNER_DISPLAY_NAME>' \
  --tags critical region=EMEA --business-area Finance --output json
```

`…` stands for the required `deploy run` flags. Run `uip solution deploy run --help`; older CLIs reject `--tags` with `error: unknown option '--tags'`. The server must run Automation Solutions 2026.10 or later (the release line after 25.10). Before 25.10.3 deploy is refused with `ErrorCode: not_supported`; 25.10.3 and later 25.10 patches accept but silently drop metadata. The CLI cannot read server version; verify in Orchestrator. There is no CLI read-back: `deploy list` and by-key records omit owner, tags, and business area; `Result: Success` proves only installation. Verify in Orchestrator Solutions/deployment.

`--tags` replaces the complete set; pass retained tags, then package-version tags are added back on top: they are inherited on every install and upgrade. `--business-area Finance` sends reserved tag `__uipath__solutions_deployment_business_area=Finance`; multiple areas require `--tags '__uipath__solutions_deployment_business_area=<area>'`. Default tenant values are Finance, Human Resources, Information Technology, Legal, Sales and Marketing, but any value is accepted. The owner is stored as supplied; the server neither resolves email nor validates the id and shows nothing for a key without a name.

### Open the deployment in Orchestrator

Use `Data.OrchestratorUrl` for the deployment overview and `Data.FolderUrl` for the installed folder automations page. With `--log-level info`, the CLI logs `Deployed: <OrchestratorUrl>` to stderr or the configured log file. Links use session base URL, organization, tenant, and correct tenant/folder feed. Browser routes are `orchestrator_/solutions-management` and `orchestrator_/folder-solutions-management`; `automationsolutions_` serves API/module, while deprecated `solutions_` does not work. If the deployment key is unavailable, the link opens the feed's Solutions tab. Missing folder key omits `FolderUrl`; missing session coordinates or URL errors omit both without changing result. If absent, direct the user to Orchestrator → Tenant or target folder feed → Solutions → Deployments; never construct a URL by hand.

### A folder with no runtime for a process

Newer CLIs check after install that the deployment folder has a runtime for unattended jobs of RPA processes, test cases, and MCP servers. A missing runtime appears in `Data.Warnings` while deploy succeeds: do not redeploy; assign a machine to the folder. See [Folder runtime check](deploy-folder-runtimes.md).

The CLI does not check who the jobs run as. Without a robot account or a user with unattended rights in the folder, unattended jobs are refused although the deploy reports success. After a deploy to a folder outside a Personal Workspace, run the check in [Who the jobs run as](deploy-folder-runtimes.md#who-the-jobs-run-as) before you say the automation is ready.

### A deploy that stops in `Draft`

`Draft` means installation never completed, usually because validation rejected a virtual resource without `value`, a conflict, or a missing folder. Nothing advances it on its own, and it cannot be activated: `deploy activate` fails. It may briefly be `Draft` before `InProgress`; one remaining after command return or wait is abnormal.

`Message` is only `Deployment failed with status: …`; read reasons in `Instructions`: entries are `Validation: …`, `Conflicts: …`, `Schedule: …`, and `Deployment: …`, with resource/property and draft key. `deploy run` waits on tenant, Personal Workspace, and folder feeds. List with the same feed flag — `deploy list` is tenant-scoped when none is passed and does not show a Personal Workspace or folder-feed deployment at all, so a missing row there is not an answer:

```bash
uip solution deploy list --personal-workspace --output json
uip solution deploy list --feed "<name-or-key>" --output json
```

HTTP 400 may report duplicate connection names (`A resource with kind: 'connection' and name: '…' already exists in the same location.`) or missing required property (`Property '<property>' is required.`) while retaining a draft. `Instructions` identifies fixes; older CLIs may give package hints (`Check package name/version with: uip solution packages list.` or `Ensure the package was published …`). The package is fine: fix the resource and rerun with the same `--name` and `--package-version`. Each new name leaves another draft; list with `uip solution deploy list --operation-status Draft --output json` and the feed flag.

Fix configuration, not the retry — rerunning the same command with the same config reproduces the same `Draft`. (One exception, a refusal that asks for consent rather than a fix: [When a deploy would permanently delete resources](#when-a-deploy-would-permanently-delete-resources).)

```bash
uip solution deploy config get "MySolution" -d config.json --output json
# fix what the validation named — set the missing value, or link to an existing resource
uip solution deploy config set config.json MyQueue maxNumberOfRetries 5
uip solution deploy config link config.json MyBucket --name "ExistingBucket" --folder-path "Shared"
uip solution deploy run -n "MyDeployment" \
  --package-name "MySolution" --package-version "2.0.0" \
  --folder-name "MySolutionFolder" --config-file config.json --output json
```

Rerun with the same `--name` and `--package-version`; the server revalidates the draft. This also applies to failed installs and live-deployment updates. Unnamed settings and links retain rejected values, so name every intended change. A draft owns the deployment: another version, including the live version, is refused with `ErrorCode: invalid_argument`, and `deploy upgrade` refuses it. To drop the attempt instead, discard the draft first: delete it in Orchestrator (Delete draft), with `uip solution deploy delete <deployment-name> --yes` (see [Then Delete the Deployment Record](activate-and-manage.md#then-delete-the-deployment-record)), or, for an update of an existing deployment, `uip solution deploy upgrade <draft-key> --discard-draft --version <live-version>` (see [Upgrade a Deployment In Place](activate-and-manage.md#upgrade-a-deployment-in-place)). Under an external app that `deploy run` check only warns and the deploy goes ahead — the server then runs the draft and installs the draft's version — so from CI/CD ask only for the draft's version, or discard the draft first.

#### When a deploy would permanently delete resources

An in-place update can delete an unshared queue or bucket when `deploy config unlink` removes its last folder sharing. Older servers, and tenants that do not run this check yet, instead ask when `deploy config link` replaces an installed copy. The server uses schedule error `4026`; newer CLIs stop for confirmation, while older servers stop only when `deleteInstalledCopy: true` and refuse a keep request:

```json
{
  "Result": "Failure",
  "Message": "Deploying '<DEPLOYMENT_NAME>' will permanently delete 1 resource(s) along with their data: queue '<QUEUE_NAME>'. The deployment stops using them and nothing else holds them: a queue or bucket it unlinks that no other folder uses, or, on older servers, an installed copy a link replaces.",
  "Instructions": "Nothing was installed; the attempt is kept as a pending draft (<DRAFT_KEY>). To confirm the deletion, re-run the same command with --acknowledge-permanent-deletion. To keep the resources instead, keep those resources linked in the --config-file (uip solution deploy config link <file> <resource> --name <existing> [--folder-path <path>]), or share them into another folder in Orchestrator first, then re-run. On an older server that still asks for a link that replaces an installed copy, remove the link instead (uip solution deploy config unlink <file> <resource>).",
  "ErrorCode": "invalid_argument",
  "Retry": "RetryWillNotFix",
  "Data": {
    "PipelineDeploymentId": "<PIPELINE_DEPLOYMENT_ID>",
    "DeploymentKey": "<DRAFT_KEY>",
    "PermanentDeletionResources": [{ "Key": "<RESOURCE_KEY>", "Kind": "queue", "Name": "<QUEUE_NAME>", "SolutionResource": "<SOLUTION_RESOURCE_NAME>" }]
  }
}
```

`Message` names each resource as `kind 'name'`. Each `Data.PermanentDeletionResources` entry has the `Key` to acknowledge, the `Kind`, and the `Name` of the resource that gets deleted; `SolutionResource` is added only when the solution's own resource has a different name. Nothing is installed and the live version continues. The config is not wrong, so there is nothing to fix in it; ask the user whether those resources and their data should go, then:

Confirm by rerunning the same command with `--acknowledge-permanent-deletion`, preserving `--name`, `--package-version`, and `--config-file`. The CLI acknowledges each listed resource and retries once within the same `--timeout`; success reports `PermanentlyDeletedResources`. It never acknowledges unreadable lists and stops rather than looping (`The server still requires confirmation for '<name>' after acknowledging …`). A refused acknowledgement fails before installation (`Acknowledging the permanent deletion of <kind> '<name>' (<key>) failed: …`); `404` means the route is unavailable, so confirm in Orchestrator instead.

To keep resources, keep them linked or share them into another folder, then rerun without the flag:

```bash
uip solution deploy config link <file> <resource> --name <existing> [--folder-path <path>]
```

On an older server that asks about a link replacing an installed copy, remove that link instead (`uip solution deploy config unlink <file> <resource>`): such a server cannot keep the copy.

On older servers, a link with `deleteInstalledCopy: false` is refused, never acknowledged, with `ErrorCode: invalid_argument`, `Retry: RetryWillNotFix`, the message `Deploying '<DEPLOYMENT_NAME>' would permanently delete the installed copy of <kind> '<name>', along with its data, although the --config-file links it with deleteInstalledCopy: false (keep, the default): this server does not support keeping the installed copy…`, a pending draft, and `Data.PermanentDeletionResources`. Ask the user, then: to accept, run `uip solution deploy config link <file> <resource> --name <existing> --delete-installed-copy`, then rerun with `--acknowledge-permanent-deletion`; to keep, remove the link with `uip solution deploy config unlink <file> <resource>`, then rerun. `-y, --yes` is unrelated: it only skips the already-deployed check. The consent stop above applies to `deploy upgrade` when it unlinks such a queue or bucket (older servers: when it links over an installed copy), whose confirming retry must not add `--discard-draft`; see [Upgrade a Deployment In Place](activate-and-manage.md#upgrade-a-deployment-in-place). The acknowledgement flag exists only on newer CLIs; check `uip solution deploy run --help`. Against servers predating confirmation, such a deploy never reaches terminal status and the CLI reports the usual timeout (`may still be in progress`).

### A re-run under an existing deployment's name

The Pipelines install is keyed by deployment name. `deploy run --yes` with the `--name` of a live deployment of the **same** package reapplies its configuration (same version) or upgrades it (another version) in its existing folder; choose another `--name` for a separate copy. `DeploymentAlreadyInProgress` with `Retry: RetryLater` means wait, then use `deploy list` with the same feed flag and follow with `deploy upgrade <deployment-key>` or choose another name. `NameInUseByAnotherDeployment` means another package owns the name; choose another. Neither means the package is missing from the feed; do not answer them with a publish. Other Personal Workspace/folder-feed refusal usually means the package was not published there; run `uip solution publish <package> --personal-workspace` or `uip solution publish <package> --feed <name-or-key>`.

### Solutions that carry an ontology

See [scenarios/ontology-solution.md](scenarios/ontology-solution.md) for name conflicts, post-deploy checks, and install errors.

## Step 5: Check Deployment Status

Run:

```bash
uip solution deploy status <pipeline-deployment-id> --output json
```

`deploy status` also accepts deployment name or key (`DeploymentKey` or a key from `deploy list`) and reports `OperationStatus`, `DeploymentStatus`, `ActivationStatus`, `Actions`, `Superseded`, and, when not live, `PendingResources` with `Reason` and `FolderPaths`, plus `NextSteps`; see [Check Deployment Status](activate-and-manage.md#step-2-check-deployment-status). If the pipeline tracking id was recycled, the CLI falls back to persistent `searchSearchDeployments22`, surfacing `DeploymentSucceeded` rather than a polling failure.

## Step 6: List Deployments

```bash
uip solution deploy list --output json
uip solution deploy list --folder-path "Shared" --limit 20 --sort-by "Name" --sort-order "Ascending" --output json
uip solution deploy list --limit 50 --offset 50 --output json
```

Options include `--folder-path` / `--folder-key`, `--operation-status`, `--activation-status`, `--limit` (default `50`), `--offset` (default `0`), `--sort-by`, `--sort-order` (`Ascending`/`Descending`), `--feed`, and `--personal-workspace`. Filters are server-side; `--limit`, `--offset`, and `Pagination.Total` count matches. If `Pagination.HasMore` is `true`, use `--offset <previous Offset + Returned>`.

Folder filters target the installation folder: `--folder-path` requires full path (`Shared/Finance`, not `Finance`), exact and case-insensitive, without subfolders; list each subfolder separately. `--folder-key` is the key of the `FolderPath` folder, not the row's `FolderKey`; resolve it with `uip or folders list --output json`.

## Configuration Workflow

The config is JSON describing resources, defaults, and optional `linkToResource`. Use `get`, `set`, `link`, and `unlink` for the common edits, but the file is just JSON — you can also open it in an editor and modify any field directly; pass it with `deploy run --config-file <path>`.

**Coded app environment variables:** coded app resource carries `environmentVariables` — dotenv text (`UIPATH_APPS_NAME=value`, one per line) deployed app reads at runtime, seeded from package defaults. Set with `deploy config set <file> <APP_RESOURCE> environmentVariables "<TEXT>"`. Deployment's text replaces package defaults as a whole, so write full set; upgrade keeps deployment's text, so a name a later version adds must be added to deployment by hand. Only `UIPATH_APPS_*` names accepted; values are public to anyone who opens the app, so never put a secret there. Where tenant lacks the feature, validation reports `Environment variables are not enabled for this tenant`; clear the field.

### File Structure

`deploy config get` writes a top-level `resources` array. Entries contain `kind`, `name`, `resourceKey`, `folderPaths`, `configuration`, and optional `linkToResource`:

```jsonc
{
  "kind": "bucket",
  "name": "test",
  "resourceKey": "19f344d2-...",                      // solution-resource key (cloud GUID for resources imported from RCS)
  "folderPaths": ["solution_folder"],                 // folders the resource lives in inside the solution
  "configuration": { /* kind-specific properties */ },
  "linkToResource": {
    "name": "ProductionBucket",
    "folderPath": "Shared/Production",
    "deleteInstalledCopy": false
  }
}
```

Only `linkToResource` changes link versus install. Everything else under `configuration` is forwarded to the resource at deploy time and can be edited freely, including nested fields (an index's `storageBucketReference`, a process's `retentionBucketRef`); align dependent `resourceKey` references manually when topology changes. `deleteInstalledCopy` defaults to `false`; `true` deletes a replaced installed copy with its data.

### Fetch the Default Configuration

```bash
uip solution deploy config get "MySolution" -d config.json --output json

# For a specific version (latest is used if omitted)
uip solution deploy config get "MySolution" -d config.json --package-version "2.0.0" --output json
```

The file includes all resources and defaults.

### Set a Resource Property

```bash
uip solution deploy config set config.json MyQueue maxNumberOfRetries 5
```

Arguments are `<config-file> <resource-name> <property> <value>`; properties are keys under `configuration`.

### Set a Property for All Resources

```bash
uip solution deploy config set config.json --all conflictFixingAction UseExisting
```

`--all` works only with `conflictFixingAction`.

### Link to an Existing Orchestrator Resource

```bash
uip solution deploy config link config.json MyQueue \
  --name ProductionQueue --folder-path "Shared/Production"
```

The target must exist. Entity resources cannot be linked (`Resource kind 'entity' does not support linking.`), so every deployment provisions a new, empty entity in its folder. Import its records after the deploy:

```bash
uip df entities list --folder-key "<FOLDER_KEY>" --output json
uip df records import "<ENTITY_ID>" --file "<CSV_PATH>" --folder-key "<FOLDER_KEY>" --output json
```

`<FOLDER_KEY>` is the deployment `FolderKey` from `uip solution deploy list --output json`; `uip df entities list` gives the entity's `Id`, and the CSV's header row names each field by its `DisplayName` from that listing — a field's `Name` is refused as `Invalid column header`.

When the same resource name appears multiple times in the config (different kinds), pass `resourceKey` instead of `name` to disambiguate. The CLI surfaces the available keys in the error message.

For an existing deployment, linking keeps the installed copy by default or deletes it with:

```bash
uip solution deploy config link config.json MyQueue \
  --name ProductionQueue --delete-installed-copy
```

| Flag | Written to `linkToResource` | Installed copy when the link is deployed |
|---|---|---|
| (none) | `"deleteInstalledCopy": false` | Kept in its folder, no longer managed by the solution |
| `--keep-installed-copy` | `"deleteInstalledCopy": false` | Kept, as with no flag; states the default explicitly |
| `--delete-installed-copy` | `"deleteInstalledCopy": true` | Delete with data |

The two flags cannot combine (exit `3`, file unchanged); they affect existing deployments only. Relinking without a flag resets deletion to keep; `Data.LinkedTo.DeleteInstalledCopy` reports the written value. A missing key is sent as `false` without changing the file. Newer servers do not ask consent for an explicit link choice; older behavior is in [When a deploy would permanently delete resources](#when-a-deploy-would-permanently-delete-resources).

Four link refusals; `5028` and `5002` stop before installation but retain a pending draft with `ErrorCode: invalid_argument`, `Retry: RetryWillNotFix` (see [A deploy that stops in `Draft`](#a-deploy-that-stops-in-draft)):

- **Error `5028`** (`'<name>' cannot be kept: it has the same name as the installed copy in the solution folder…`): a kept copy already holds the link target's name — this link keeps its own copy and targets its name, or another same-kind resource keeps a copy with that name in the same folder. The second case fires even when this link deletes its own copy, so `--delete-installed-copy` on this link does not help there. Delete the copy that holds the name (`deploy config link <file> <resource> --name <existing> --delete-installed-copy` on the link that keeps it), or link a target with a different name, then rerun.
- **Error `5002`** (`A resource with kind: '<kind>' and name: '<name>' already exists in the same location.`): a kept copy shares another resource's name or link name, or two links target the same name; names are case-insensitive. Link a target with a different name, or stop keeping the copy (`--delete-installed-copy` on the link that keeps it), then rerun. A config-file resource name another same-kind resource already uses there gets the same refusal: choose another name.
- **`ValidationFailed`** with `A resource named '<X>' already exists in the solution folder…`: link a target with a different name, or rename or delete `<X>` in Orchestrator first, then rerun; the attempt is a normal draft.
- **Older-server keep refusal** (`…this server does not support keeping the installed copy…`): `--acknowledge-permanent-deletion` does not get past it. Set `--delete-installed-copy` on the link and confirm, or unlink to keep the copy; see [When a deploy would permanently delete resources](#when-a-deploy-would-permanently-delete-resources).

### Unlink a Resource

Run:

```bash
uip solution deploy config unlink config.json MyQueue
```

This removes `linkToResource`; it requires an existing link. To use default installation, omit the field.

### Editing the Config File Directly

Any `configuration` property, cross-reference, or top-level resource entry can be edited or added by hand when the built-in commands don't cover the case. Validate with `deploy run --config-file <path>`; referenced-resource failures are detected before installation.

### Deploy with Configuration

```bash
uip solution deploy run -n "InvoiceAutomation-Prod" \
  --package-name "MySolution" --package-version "2.0.0" \
  --folder-name "ProdFolder" --parent-folder-path "Production" \
  --config-file config.json --output json
```

Without `--config-file`, package defaults apply. With it, entries without `linkToResource` are provisioned and entries with one are bound. Re-running an existing name updates in place; unlinking an unshared queue or bucket requires `--acknowledge-permanent-deletion`, and older servers cannot keep replaced copies. See [When a deploy would permanently delete resources](#when-a-deploy-would-permanently-delete-resources).

## CI/CD Example (GitHub Actions)

```yaml
name: Deploy UiPath Solution
on:
  push:
    branches: [main]
jobs:
  deploy:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - run: |   # install the CLI the repo's freeze pins; fails the job when the file is missing or versions.cli is not an exact version
          CLI_PIN=$(node -p "let v; try { v = JSON.parse(require('fs').readFileSync('.uipath/config.json', 'utf8').replace(/^\uFEFF/, '')).versions?.cli; } catch {} if (typeof v !== 'string' || !/^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)(-(0|[1-9]\d*|\d*[A-Za-z-][0-9A-Za-z-]*)(\.(0|[1-9]\d*|\d*[A-Za-z-][0-9A-Za-z-]*))*)?$/.test(v)) { console.error('versions.cli in .uipath/config.json is missing or not an exact version'); process.exit(1); } v") || exit 1
          npm install -g "@uipath/cli@$CLI_PIN"
      - run: uip --version 2>&1 | grep "frozen at"   # fails when the pinned CLI is too old to read the freeze
      - run: uip update   # puts each pinned tool on its pin; exits 1 when the CLI or a pinned tool stays off its pin
      - run: uip login --client-id "${{ secrets.UIPATH_CLIENT_ID }}" --client-secret "${{ secrets.UIPATH_CLIENT_SECRET }}" --tenant "${{ secrets.UIPATH_TENANT }}" --output json
      - run: uip solution restore ./MySolution --output json   # optional: fail fast on a missing feed before pack
      - run: uip solution pack ./MySolution ./output --version "1.0.${{ github.run_number }}" --output json
      - run: uip solution publish ./output/MySolution_*.zip --output json
      - run: uip solution deploy run -n "MySolution-${{ github.run_number }}" --package-name "MySolution" --package-version "1.0.${{ github.run_number }}" --folder-name "MySolution" --config-file deploy-config.json --output json
```

Commit a frozen `.uipath/config.json`. Make the freeze once on a dev machine, inside the repo: run `npm install -g @uipath/cli@<CLI_VERSION>`; if the repo has no `.uipath/config.json` yet, create an empty one (`mkdir -p .uipath && touch .uipath/config.json`) so the freeze goes to the repo and not to your home config; install only the tools the job needs with `UIPATH_CLI_DISABLE_VERSION_SYNC=1 uip tools install <TOOL>` (here `solution`, plus the tool of each project type in the solution); run `uip config freeze`; and commit it. `uip config freeze --all` also works, but it pins every tool, and `uip update` then installs all of them on every run. Read the file before you commit it: everything in it goes into the repo. In a frozen repo, do not install the newest CLI (`npm install -g @uipath/cli` or `@latest`; `npm`'s `latest` tag for `@uipath/cli` can be a dev build); commands except `uip update`, `uip config`, `uip tools list`, help, and `uip --version` are refused off-pin. Do not run `uip update --force` to get past a refusal: it updates past the freeze and rewrites the pins. `uip update` installs no skills on a runner that has none, and this job needs none; one self-hosted runner supports one freeze at a time. Run `uip config freeze --help` and `uip update --help` for details. Without a freeze, replace the three post-checkout setup steps with `npm install -g @uipath/cli@<CLI_VERSION>`, an exact version you chose.

## Environment Promotion

Pack once, then publish/deploy sequentially:

```bash
uip solution pack ./MySolution ./output --version "1.2.0" --output json

# Staging
uip login tenant set "Staging" --output json
uip solution publish ./output/MySolution_1.2.0.zip --output json
uip solution deploy run -n "MySolution-Staging" --package-name "MySolution" --package-version "1.2.0" \
  --folder-name "MySolution" --config-file staging-config.json --output json

# Production (after validation)
uip login tenant set "Production" --output json
uip solution publish ./output/MySolution_1.2.0.zip --output json
uip solution deploy run -n "MySolution-Prod" --package-name "MySolution" --package-version "1.2.0" \
  --folder-name "MySolution" --config-file production-config.json --output json
```

## Version Bumping

Increment version for every republish: patch for fixes, minor for features, major for breaking changes. The feed rejects duplicate name+version; a publish 409 means the version is taken:

```bash
uip solution publish <PACKAGE_ZIP> --package-version <NEW_VERSION> --output json
```

`--package-version` rewrites the packed zip; alternatively repack with `--version <NEW_VERSION>`. Never delete a published version to reuse its number; deployments depend on it; see [Delete a Package Version](activate-and-manage.md#step-6-delete-a-package-version).

## Variations and Gotchas

### `publish` vs `upload`

| Command | Destination | Purpose |
|---|---|---|
| `solution publish` | Solution feed | Deployment via `deploy run` |
| `solution upload` | Studio Web | Browser editing |

### `deploy run` Always Creates a New Folder

`--folder-name` creates a folder and `--parent-folder-path` is its parent. A taken name is collision-renamed (`MySolution 1`, `MySolution 2`, etc.). The CLI reports the real folder when it differs:

```json
{
  "FolderName": "MySolution 4",
  "FolderPath": "MySolution 4",
  "RequestedFolderName": "MySolution",
  "FolderNote": "Requested folder 'MySolution' already existed, so Orchestrator created 'MySolution 4' instead. ..."
}
```

`RequestedFolderName` and `FolderNote` appear only on a rename; their presence signals renaming. Always use `Data.FolderPath`.

There is no deployment into a pre-existing folder: the API accepts `solutionRootFolderName`, not a folder key. This matters when the folder you want already holds hand-provisioned assets, an IXP folder-deployment, or an assigned robot: the deployment will land somewhere else and runtime resolution then fails on the missing resources. Two ways around it:

```bash
# A. Let deploy create the folder FIRST, then provision into it.
uip solution deploy run --name my-deployment --package-name my-package \
  --package-version 1.0.0 --folder-name MySolution --output json
# → read Data.FolderPath from the response, then create the
#   assets, folder-deploy IXP, and assign the robot into THAT folder.

# B. Skip solution deploy and bind each piece into the existing folder.
uip or packages upload ./piece.nupkg --output json
uip or processes create --package-key <id> --package-version <ver> \
  --folder-key <existing-folder-key> --output json
```

Option A is preferred — it keeps the solution deployment intact. Option B loses the solution grouping, so use it only when the folder's existing contents cannot be recreated.

### `--parent-folder-path` is the Parent

For `Shared/Nica/Solution`, pre-create `Shared/Nica` or create it through a prior deploy, then run `--parent-folder-path "Shared/Nica" --folder-name "Solution"`.

### Config `link` Connects to Existing Resources

`config link` neither copies nor moves; it writes `linkToResource`, and the target must already exist in the specified folder when `deploy run` executes. Existing-deployment replacement keeps the installed copy unless `--delete-installed-copy`; older behavior is in [When a deploy would permanently delete resources](#when-a-deploy-would-permanently-delete-resources).

### Cross-Resource References Don't Auto-Update

`link` and `unlink` change only the targeted resource. Align dependent fields such as `storageBucketReference.key` and `retentionBucketRef` manually.

### Config `set --all` is Limited

`--all` works only with `conflictFixingAction`.

### `deploy list` Folder Filtering

Filters are server-side on the installed-into folder: full path, no subfolders, and not the row's own `FolderKey`; see [Step 6](#step-6-list-deployments).

### Triggers Deploy Disabled

`deploy config get` writes Integration Service event triggers with `enabled: false`. Check `enabled` on each trigger in the config, and turn it on before the deploy (or enable it in Orchestrator afterwards):

```bash
uip solution deploy config set config.json '<trigger-name>' enabled true
```

A disabled trigger never fires and is not reported as failure.

### Units Mismatch

`--poll-interval` is milliseconds (default `5000ms = 5s`); `--timeout` is seconds (default `360s = 6min`).

## Related

- [develop-solution.md](develop-solution.md) -- Create and structure a solution from scratch
- [scenarios.md](scenarios.md) -- Recipes for same-name resources, cross-refs, shared cloud entities, virtual assets at deploy
- [activate-and-manage.md](activate-and-manage.md) -- Activate deployments, uninstall, manage packages
=======
# Pack & Deploy

Pack a solution, publish it to a feed, and deploy it to Orchestrator with optional configuration. For full option details on any command, use `--help` (e.g., `uip solution deploy run --help`).

## When to Use

- Deploy to staging or production.
- Run CI/CD pack, publish, and deploy pipelines.
- Promote dev → staging → production.

## Prerequisites

- Verify authentication with `uip login status`; if needed, ask the user to run `uip login` (interactive browser flow).
- Have a solution ready; see [develop-solution.md](develop-solution.md).
- Verify `.uipx` and `resources/solution_folder/` agree on the project set; see [develop-solution.md - Always verify state after every mutation](develop-solution.md#always-verify-state-after-every-mutation).

## Flow

```mermaid
graph LR
    R["(optional)<br/>solution restore"] --> A[solution pack]
    A --> B[solution publish]
    B --> C[deploy config get]
    C --> D[config set / link]
    D --> E["deploy run<br/>(auto-activate by default)"]
    B --> E
    E --> F[deploy status]
    E --> G[deploy list]
    E -->|--skip-activate| H[deploy activate]
```

## Step 0 (Optional): Restore Dependencies

Run:

```bash
uip solution restore ./MySolution --output json
```

| Option | Description | Default |
|--------|-------------|---------|
| `<solution-path>` | Solution directory (containing a `.uipx`) or a `.uis` file (required) | -- |
| `--login-validity <minutes>` | Minimum minutes left on the access token before the CLI refreshes it before restore starts | 10 |
| `--nuget-sources-config-path <path>` | Local `NuGet.config` whose sources are added to the default ones | -- |
| `--feed-folder <name>` / `--exclude-configured-sources` | Add a folder feed or drop the built-in feeds — see [Dependency feeds](pack-build-guide.md#dependency-feeds) | -- |

Restore resolves dependencies in place, produces no package, and needs `uip login` for private feeds. `pack` restores internally; use restore in CI to fail fast on unavailable feeds. Skip it for a plain local pack.

## Step 1: Pack the Solution

Run:

```bash
uip solution pack ./MySolution ./output --output json
uip solution pack ./MySolution ./output --name "MySolution" --version "2.0.0" --output json
```

| Option | Description | Default |
|--------|-------------|---------|
| `<solution-path>` | Directory containing a `.uipx` or `.uis` file (required) | -- |
| `<output-path>` | Directory where the .zip will be written (required unless `--dry-run`) | -- |
| `--name <name>` | Override the package name. Renames the solution archive only; member package ids keep the `.uipx` name ([Member package ids](pack-build-guide.md#member-package-ids)) | Solution folder name (or `.uis` file name) |
| `--version <version>` | Set the package version | `1.0.0` |
| `--nuget-sources-config-path <path>` | Local `NuGet.config` whose sources are added to the default ones | -- |
| `--feed-folder <name>` / `--exclude-configured-sources` | Add a folder feed or drop the built-in feeds — see [Dependency feeds](pack-build-guide.md#dependency-feeds) | -- |
| `--skip-analyze` / `--ignored-rules` / `--governance-file-path` / `--governance-product` | Workflow analyzer and governance — see [Workflow analyzer and governance](pack-build-guide.md#workflow-analyzer-and-governance) | Analyzer on |
| `--skip-build` | Pack each coded app's existing build output instead of building it — see [Coded apps](pack-build-guide.md#coded-apps-pack-builds-them) | Build |
| `--signing-certificate-path <path>` | Sign each project `.nupkg` — see [Package signing](pack-build-guide.md#package-signing) | Unsigned |
| `--author <author>` | Set the package author on every member | The member's own, else `UiPath` |
| `--description <text>` | Set the package description on every member | The member's own, else `Created by UiPath` |
| `--package-format <format>` | Layout of the solution `.zip`: `classic` or `unified` — see [Package format](pack-build-guide.md#package-format). A `--project` pack refuses it | `unified` |
| `--dry-run` | Run the full pack pipeline against a temporary directory and discard the output — proves the solution packs without producing a package | off |

Output is `<output-path>/<name>_<version>.zip` (underscore, not dot); read the filename from `Data.Packages` or list `<output-path>`. Pack runs the same resource sync as `solution resources refresh` before it bundles, so no refresh is needed first; run refresh only to see what pack will import or create. On failure, read the broken file from `Data.Projects`, not `Message`; see [Read `Data.Projects` on a failed pack](pack-build-guide.md#read-dataprojects-on-a-failed-pack). Before `--exclude-configured-sources`, read [Dependency feeds](pack-build-guide.md#dependency-feeds): bare use can block official activity-package restore; `pack`, `restore`, and `cleanup` accept these options. Governance does not gate a build: pack can exit `0` without tenant policy; see [Governance does not gate a build](pack-build-guide.md#governance-does-not-gate-a-build).

`pack` builds coded apps on this machine (install, then `build`). Before packing a solution the user did not write, tell them first; git-ignore `.uipath-build.json`; see [Coded apps](pack-build-guide.md#coded-apps-pack-builds-them).

## Step 2: Publish to the Solution Feed

Run:

```bash
uip solution publish ./output/MySolution_2.0.0.zip --output json
uip solution publish ./output/MySolution_2.0.0.zip --tenant "Production" --output json
```

The package appears in `uip solution packages list` and is deployable.

<!--skill-flavor:publish-feed-discovery:start-->
### Publishing to a non-tenant feed

The default is the tenant feed. To target a Personal Workspace or folder feed, run:

```bash
uip solution feeds list --output json
```

`Data` is a list of `{ Name, Key, Type, IsMyPersonalWorkspace }`; `Type` is `Tenant`, `PersonalWorkspace`, or `Folder`. Use only listed feeds; other values fail with `is not an available publish location`. Other users' Personal Workspaces are filtered out. Publish with `--feed <name-or-key>` (name or folder key) or `--personal-workspace`:

```bash
uip solution publish ./output/MySolution_2.0.0.zip --feed "Finance" --output json
uip solution publish ./output/MySolution_2.0.0.zip --personal-workspace --output json
```
<!--skill-flavor:publish-feed-discovery:end-->

`--feed` and `--personal-workspace` are mutually exclusive:

| Command | Scope |
|---|---|
<!--skill-flavor:publish-feed-scope-row:start-->
| `uip solution publish --feed / --personal-workspace` | Upload feed |
<!--skill-flavor:publish-feed-scope-row:end-->
| `uip solution deploy run --feed / --personal-workspace` | Feed deployed from |
| `uip solution deploy list --feed / --personal-workspace` | Feed whose deployments are listed |
| `uip solution packages list --feed / --personal-workspace` | Feed whose packages are listed |
| `uip solution packages delete --feed / --personal-workspace` | Feed from which the version is deleted |

Deploy from the publishing feed: folder-feed or Personal Workspace packages are invisible to plain `deploy run`, and unscoped `packages list` shows only tenant packages. `deploy run --feed` also accepts `--parent-folder-path` / `--parent-folder-key` to select where deployment lands; without them it lands in the feed folder.

## Step 3 (Alternative): Upload to Studio Web

For browser editing, run instead:

```bash
uip solution upload ./MySolution --output json
```

`upload` targets Studio Web, not the solution feed, and cannot be used with `deploy run`. If `.uipx`'s `SolutionId` exists in Studio Web, it overwrites it; otherwise it imports a new solution. See [develop-solution.md § `upload` decides import or overwrite from what the cloud holds](develop-solution.md#upload-decides-import-or-overwrite-from-what-the-cloud-holds).

<!--skill-flavor:upload-tabs:start-->
`upload` always targets Studio Web's **Cloud workspace** tab, not Local. Local is a separate registration populated by Studio Web flows or Studio Desktop signing into the same tenant. `uip solution upload` does not address Local. `uip solution init` then `upload` creates a Cloud-tab solution; the disk folder has no live link afterward, so edits require re-upload (Cloud) or download (Local).
<!--skill-flavor:upload-tabs:end-->

## Step 4: Deploy to Orchestrator

By default, `deploy run` creates a folder, provisions resources, and activates:

```bash
uip solution deploy run -n "InvoiceAutomation-v2" \
  --package-name "MySolution" --package-version "2.0.0" \
  --folder-name "MySolutionFolder" --output json
```

Key options:

| Option | Description | Default |
|--------|-------------|---------|
| `-n, --name <name>` | Deployment name (required) | -- |
| `--package-name <name>` | Published solution package name (required) | -- |
| `--package-version <version>` | Package version to deploy (required) | -- |
| `--folder-name <name>` | New Orchestrator folder to create (required). Always creates; a taken name is collision-renamed, never reused — see [`deploy run` Always Creates a New Folder](#deploy-run-always-creates-a-new-folder) | -- |
| `--parent-folder-path <path>` | Parent folder under which the new folder is created | -- |
| `--parent-folder-key <key>` | Parent folder key (GUID, alternative to `--parent-folder-path`) | -- |
| `--config-file <path>` | Configuration file from `deploy config get` | -- |
| `--skip-activate` | Skip the post-deploy activation; leaves the deployment in `Inactive (Ready to activate)` | (off — auto-activate) |
| `--tags <tags...>` | Deployment tags, space-separated, each `name` or `name=value`. **Replaces** the tags of an existing deployment with this `--name`; a new deployment also inherits the package version's tags. Newer CLI builds — see [Deployment metadata](#deployment-metadata-business-owner-tags-and-business-area) | -- |
| `--business-area <value>` | Business area the registry groups the deployment under (e.g. `Finance`); sent as a deployment tag beside `--tags`. Newer CLI builds — see [Deployment metadata](#deployment-metadata-business-owner-tags-and-business-area) | -- |
| `--business-owner-key <id>`, `--business-owner-name <name>` | Business owner shown on the deployment: an organization user's Identity id and display name, both required together (find them with `uip admin users list --search <text>`). Newer CLI builds — see [Deployment metadata](#deployment-metadata-business-owner-tags-and-business-area) | -- |
| `--acknowledge-permanent-deletion` | Confirm that resources this deploy stops using are deleted with their data: a queue or bucket it unlinks that no other folder uses (older servers: an installed copy a link deletes, `deleteInstalledCopy: true`). Newer CLI builds only. See [When a deploy would permanently delete resources](#when-a-deploy-would-permanently-delete-resources) | (off — the deploy stops and lists them) |
| `--timeout <seconds>` | Polling timeout, applied per phase (deploy and, when not skipped, activate) | 360 |
| `--poll-interval <ms>` | Polling interval used during both phases | 5000 |
| `--login-validity <minutes>` | Minimum minutes left on the access token before the CLI proactively refreshes it before the deploy starts. Useful for long deploys close to token expiry. | 10 |
| `-t, --tenant <name>` | Tenant override | Current tenant |

A success has `Status: DeploymentSucceeded`, `ActivationStatus: SuccessfulActivate`, along with `DeploymentKey`, `PipelineDeploymentId`, `InstanceId`, and `OrchestratorUrl` / `FolderUrl` (when available). `NeedsSetupToActivate` is still `Result: Success`: `PendingResources` names resources, `Reason` is `[CNS1072] You will need to authenticate this connection before proceeding further`, `FolderPaths` is its Orchestrator folders (`null` when the server does not report them), and `NextSteps` gives the Orchestrator action. Do not deploy again. For `ReadyToActivate`, run `uip solution deploy activate <name>`. Any other refused activation is failure and includes `Retry activation with: uip solution deploy activate <name>`.

If activation validation fails after install, the pipeline may be `ValidationFailed` while `DeploymentStatus: SuccessfulInstall`; `Status` retains pipeline status, `NextSteps` contains errors, and deployment is successful. Older CLIs may say `Nothing was installed … pending draft` before settling; run `uip solution deploy status <name>`, confirm `DeploymentStatus: SuccessfulInstall`, and do not redeploy or delete.

This applies to every feed. A target-rejected configuration fails with exit `1`, `ErrorCode: invalid_argument`, `ValidationFailed` in `Message`, and per-resource errors in `Instructions`; nothing is provisioned. That is a `ValidationFailed` before the install; the one with `DeploymentStatus: SuccessfulInstall` (above) landed and is a success. `--wait` is accepted and does nothing (older CLIs needed it on those feeds). The rejected attempt remains a pending draft under `--name`, with its key in `Instructions`; see [A deploy that stops in `Draft`](#a-deploy-that-stops-in-draft).

Waiting prints plain stderr lines for each observed status change plus a heartbeat after at least 30 seconds without an update; lines include elapsed time and returned pipeline, operation, deployment, and activation statuses, with no percentage. This also applies to waiting `deploy upgrade`, `deploy activate`, and `deploy uninstall`; `upgrade --no-wait` returns immediately. `--log-file` routes progress to a file; `--log-level error` silences it. MCP `run_command` combines streams, so run with `--log-level error` when only the result is wanted. Stdout remains the final envelope: parse stdout alone for `--output json` and keep stderr visible.

<!--skill-flavor:tests-upload:start-->
A Tests project is packaged but is not a solution resource, so `deploy run` does not install it. Upload `<SOLUTION>.Tests.<PROJECT>.<VERSION>.nupkg` from `files/` in the packed `.zip` to the deployment folder feed:

```bash
uip or packages upload "<TESTS_NUPKG_PATH>" --folder-path '<FOLDER_PATH>' --output json
```

`<FOLDER_PATH>` is returned in `Data.FolderPath`. Upload is refused with `A testing project should contain at least one entry point.` unless a test case has `editingStatus` `Publishable` in `project.json`. Orchestrator creates the testing process; do not run `uip or processes create`, which is refused with `A testing process already exists for this package`.
<!--skill-flavor:tests-upload:end-->

To skip auto-activation (legacy behaviour — leaves the deployment in `Inactive (Ready to activate)`):

```bash
uip solution deploy run … --skip-activate --output json
```

### Deployment metadata: business owner, tags and business area

Newer CLIs support metadata on `deploy run`; `deploy upgrade` supports `--tags` and `--business-area`; see [Upgrade a Deployment In Place](activate-and-manage.md#upgrade-a-deployment-in-place):

```bash
uip solution deploy run … \
  --business-owner-key <OWNER_IDENTITY_ID> --business-owner-name '<OWNER_DISPLAY_NAME>' \
  --tags critical region=EMEA --business-area Finance --output json
```

`…` stands for the required `deploy run` flags. Run `uip solution deploy run --help`; older CLIs reject `--tags` with `error: unknown option '--tags'`. The server must run Automation Solutions 2026.10 or later (the release line after 25.10). Before 25.10.3 deploy is refused with `ErrorCode: not_supported`; 25.10.3 and later 25.10 patches accept but silently drop metadata. The CLI cannot read server version; verify in Orchestrator. There is no CLI read-back: `deploy list` and by-key records omit owner, tags, and business area; `Result: Success` proves only installation. Verify in Orchestrator Solutions/deployment.

`--tags` replaces the complete set; pass retained tags, then package-version tags are added back on top: they are inherited on every install and upgrade. `--business-area Finance` sends reserved tag `__uipath__solutions_deployment_business_area=Finance`; multiple areas require `--tags '__uipath__solutions_deployment_business_area=<area>'`. Default tenant values are Finance, Human Resources, Information Technology, Legal, Sales and Marketing, but any value is accepted. The owner is stored as supplied; the server neither resolves email nor validates the id and shows nothing for a key without a name.

### Open the deployment in Orchestrator

Use `Data.OrchestratorUrl` for the deployment overview and `Data.FolderUrl` for the installed folder automations page. With `--log-level info`, the CLI logs `Deployed: <OrchestratorUrl>` to stderr or the configured log file. Links use session base URL, organization, tenant, and correct tenant/folder feed. Browser routes are `orchestrator_/solutions-management` and `orchestrator_/folder-solutions-management`; `automationsolutions_` serves API/module, while deprecated `solutions_` does not work. If the deployment key is unavailable, the link opens the feed's Solutions tab. Missing folder key omits `FolderUrl`; missing session coordinates or URL errors omit both without changing result. If absent, direct the user to Orchestrator → Tenant or target folder feed → Solutions → Deployments; never construct a URL by hand.

### A folder with no runtime for a process

Newer CLIs check after install that the deployment folder has a runtime for unattended jobs of RPA processes, test cases, and MCP servers. A missing runtime appears in `Data.Warnings` while deploy succeeds: do not redeploy; assign a machine to the folder. See [Folder runtime check](deploy-folder-runtimes.md).

The CLI does not check who the jobs run as. Without a robot account or a user with unattended rights in the folder, unattended jobs are refused although the deploy reports success. After a deploy to a folder outside a Personal Workspace, when a trigger or `jobs start` will run its processes unattended, run the check in [Who the jobs run as](deploy-folder-runtimes.md#who-the-jobs-run-as) before you say the automation is ready.

### A deploy that stops in `Draft`

`Draft` means installation never completed, usually because validation rejected a virtual resource without `value`, a conflict, or a missing folder. Nothing advances it on its own, and it cannot be activated: `deploy activate` fails. It may briefly be `Draft` before `InProgress`; one remaining after command return or wait is abnormal.

`Message` is only `Deployment failed with status: …`; read reasons in `Instructions`: entries are `Validation: …`, `Conflicts: …`, `Schedule: …`, and `Deployment: …`, with resource/property and draft key. `deploy run` waits on tenant, Personal Workspace, and folder feeds. List with the same feed flag — `deploy list` is tenant-scoped when none is passed and does not show a Personal Workspace or folder-feed deployment at all, so a missing row there is not an answer:

```bash
uip solution deploy list --personal-workspace --output json
uip solution deploy list --feed "<name-or-key>" --output json
```

HTTP 400 may report duplicate connection names (`A resource with kind: 'connection' and name: '…' already exists in the same location.`) or missing required property (`Property '<property>' is required.`) while retaining a draft. `Instructions` identifies fixes; older CLIs may give package hints (`Check package name/version with: uip solution packages list.` or `Ensure the package was published …`). The package is fine: fix the resource and rerun with the same `--name` and `--package-version`. Each new name leaves another draft; list with `uip solution deploy list --operation-status Draft --output json` and the feed flag.

Fix configuration, not the retry — rerunning the same command with the same config reproduces the same `Draft`. (One exception, a refusal that asks for consent rather than a fix: [When a deploy would permanently delete resources](#when-a-deploy-would-permanently-delete-resources).)

```bash
uip solution deploy config get "MySolution" -d config.json --output json
# fix what the validation named — set the missing value, or link to an existing resource
uip solution deploy config set config.json MyQueue maxNumberOfRetries 5
uip solution deploy config link config.json MyBucket --name "ExistingBucket" --folder-path "Shared"
uip solution deploy run -n "MyDeployment" \
  --package-name "MySolution" --package-version "2.0.0" \
  --folder-name "MySolutionFolder" --config-file config.json --output json
```

Rerun with the same `--name` and `--package-version`; the server revalidates the draft. This also applies to failed installs and live-deployment updates. Unnamed settings and links retain rejected values, so name every intended change. A draft owns the deployment: another version, including the live version, is refused with `ErrorCode: invalid_argument`, and `deploy upgrade` refuses it. To drop the attempt instead, discard the draft first: delete it in Orchestrator (Delete draft), with `uip solution deploy delete <deployment-name> --yes` (see [Then Delete the Deployment Record](activate-and-manage.md#then-delete-the-deployment-record)), or, for an update of an existing deployment, `uip solution deploy upgrade <draft-key> --discard-draft --version <live-version>` (see [Upgrade a Deployment In Place](activate-and-manage.md#upgrade-a-deployment-in-place)). Under an external app that `deploy run` check only warns and the deploy goes ahead — the server then runs the draft and installs the draft's version — so from CI/CD ask only for the draft's version, or discard the draft first.

#### When a deploy would permanently delete resources

An in-place update can delete an unshared queue or bucket when `deploy config unlink` removes its last folder sharing. Older servers, and tenants that do not run this check yet, instead ask when `deploy config link` replaces an installed copy. The server uses schedule error `4026`; newer CLIs stop for confirmation, while older servers stop only when `deleteInstalledCopy: true` and refuse a keep request:

```json
{
  "Result": "Failure",
  "Message": "Deploying '<DEPLOYMENT_NAME>' will permanently delete 1 resource(s) along with their data: queue '<QUEUE_NAME>'. The deployment stops using them and nothing else holds them: a queue or bucket it unlinks that no other folder uses, or, on older servers, an installed copy a link replaces.",
  "Instructions": "Nothing was installed; the attempt is kept as a pending draft (<DRAFT_KEY>). To confirm the deletion, re-run the same command with --acknowledge-permanent-deletion. To keep the resources instead, keep those resources linked in the --config-file (uip solution deploy config link <file> <resource> --name <existing> [--folder-path <path>]), or share them into another folder in Orchestrator first, then re-run. On an older server that still asks for a link that replaces an installed copy, remove the link instead (uip solution deploy config unlink <file> <resource>).",
  "ErrorCode": "invalid_argument",
  "Retry": "RetryWillNotFix",
  "Data": {
    "PipelineDeploymentId": "<PIPELINE_DEPLOYMENT_ID>",
    "DeploymentKey": "<DRAFT_KEY>",
    "PermanentDeletionResources": [{ "Key": "<RESOURCE_KEY>", "Kind": "queue", "Name": "<QUEUE_NAME>", "SolutionResource": "<SOLUTION_RESOURCE_NAME>" }]
  }
}
```

`Message` names each resource as `kind 'name'`. Each `Data.PermanentDeletionResources` entry has the `Key` to acknowledge, the `Kind`, and the `Name` of the resource that gets deleted; `SolutionResource` is added only when the solution's own resource has a different name. Nothing is installed and the live version continues. The config is not wrong, so there is nothing to fix in it; ask the user whether those resources and their data should go, then:

Confirm by rerunning the same command with `--acknowledge-permanent-deletion`, preserving `--name`, `--package-version`, and `--config-file`. The CLI acknowledges each listed resource and retries once within the same `--timeout`; success reports `PermanentlyDeletedResources`. It never acknowledges unreadable lists and stops rather than looping (`The server still requires confirmation for '<name>' after acknowledging …`). A refused acknowledgement fails before installation (`Acknowledging the permanent deletion of <kind> '<name>' (<key>) failed: …`); `404` means the route is unavailable, so confirm in Orchestrator instead.

To keep resources, keep them linked or share them into another folder, then rerun without the flag:

```bash
uip solution deploy config link <file> <resource> --name <existing> [--folder-path <path>]
```

On an older server that asks about a link replacing an installed copy, remove that link instead (`uip solution deploy config unlink <file> <resource>`): such a server cannot keep the copy.

On older servers, a link with `deleteInstalledCopy: false` is refused, never acknowledged, with `ErrorCode: invalid_argument`, `Retry: RetryWillNotFix`, the message `Deploying '<DEPLOYMENT_NAME>' would permanently delete the installed copy of <kind> '<name>', along with its data, although the --config-file links it with deleteInstalledCopy: false (keep, the default): this server does not support keeping the installed copy…`, a pending draft, and `Data.PermanentDeletionResources`. Ask the user, then: to accept, run `uip solution deploy config link <file> <resource> --name <existing> --delete-installed-copy`, then rerun with `--acknowledge-permanent-deletion`; to keep, remove the link with `uip solution deploy config unlink <file> <resource>`, then rerun. `-y, --yes` is unrelated: it only skips the already-deployed check. The consent stop above applies to `deploy upgrade` when it unlinks such a queue or bucket (older servers: when it links over an installed copy), whose confirming retry must not add `--discard-draft`; see [Upgrade a Deployment In Place](activate-and-manage.md#upgrade-a-deployment-in-place). The acknowledgement flag exists only on newer CLIs; check `uip solution deploy run --help`. Against servers predating confirmation, such a deploy never reaches terminal status and the CLI reports the usual timeout (`may still be in progress`).

### A re-run under an existing deployment's name

The Pipelines install is keyed by deployment name. `deploy run --yes` with the `--name` of a live deployment of the **same** package reapplies its configuration (same version) or upgrades it (another version) in its existing folder; choose another `--name` for a separate copy. `DeploymentAlreadyInProgress` with `Retry: RetryLater` means wait, then use `deploy list` with the same feed flag and follow with `deploy upgrade <deployment-key>` or choose another name. `NameInUseByAnotherDeployment` means another package owns the name; choose another. Neither means the package is missing from the feed; do not answer them with a publish. Other Personal Workspace/folder-feed refusal usually means the package was not published there; run `uip solution publish <package> --personal-workspace` or `uip solution publish <package> --feed <name-or-key>`.

### Solutions that carry an ontology

See [scenarios/ontology-solution.md](scenarios/ontology-solution.md) for name conflicts, post-deploy checks, and install errors.

## Step 5: Check Deployment Status

Run:

```bash
uip solution deploy status <pipeline-deployment-id> --output json
```

`deploy status` also accepts deployment name or key (`DeploymentKey` or a key from `deploy list`) and reports `OperationStatus`, `DeploymentStatus`, `ActivationStatus`, `Actions`, `Superseded`, and, when not live, `PendingResources` with `Reason` and `FolderPaths`, plus `NextSteps`; see [Check Deployment Status](activate-and-manage.md#step-2-check-deployment-status). If the pipeline tracking id was recycled, the CLI falls back to persistent `searchSearchDeployments22`, surfacing `DeploymentSucceeded` rather than a polling failure.

## Step 6: List Deployments

```bash
uip solution deploy list --output json
uip solution deploy list --folder-path "Shared" --limit 20 --sort-by "Name" --sort-order "Ascending" --output json
uip solution deploy list --limit 50 --offset 50 --output json
```

Options include `--folder-path` / `--folder-key`, `--operation-status`, `--activation-status`, `--limit` (default `50`), `--offset` (default `0`), `--sort-by`, `--sort-order` (`Ascending`/`Descending`), `--feed`, and `--personal-workspace`. Filters are server-side; `--limit`, `--offset`, and `Pagination.Total` count matches. If `Pagination.HasMore` is `true`, use `--offset <previous Offset + Returned>`.

Folder filters target the installation folder: `--folder-path` requires full path (`Shared/Finance`, not `Finance`), exact and case-insensitive, without subfolders; list each subfolder separately. `--folder-key` is the key of the `FolderPath` folder, not the row's `FolderKey`; resolve it with `uip or folders list --output json`.

## Configuration Workflow

The config is JSON describing resources, defaults, and optional `linkToResource`. Use `get`, `set`, `link`, and `unlink` for the common edits, but the file is just JSON — you can also open it in an editor and modify any field directly; pass it with `deploy run --config-file <path>`.

**Coded app environment variables:** coded app resource carries `environmentVariables` — dotenv text (`UIPATH_APPS_NAME=value`, one per line) deployed app reads at runtime, seeded from package defaults. Set with `deploy config set <file> <APP_RESOURCE> environmentVariables "<TEXT>"`. Deployment's text replaces package defaults as a whole, so write full set; upgrade keeps deployment's text, so a name a later version adds must be added to deployment by hand. Only `UIPATH_APPS_*` names accepted; values are public to anyone who opens the app, so never put a secret there. Where tenant lacks the feature, validation reports `Environment variables are not enabled for this tenant`; clear the field.

### File Structure

`deploy config get` writes a top-level `resources` array. Entries contain `kind`, `name`, `resourceKey`, `folderPaths`, `configuration`, and optional `linkToResource`:

```jsonc
{
  "kind": "bucket",
  "name": "test",
  "resourceKey": "19f344d2-...",                      // solution-resource key (cloud GUID for resources imported from RCS)
  "folderPaths": ["solution_folder"],                 // folders the resource lives in inside the solution
  "configuration": { /* kind-specific properties */ },
  "linkToResource": {
    "name": "ProductionBucket",
    "folderPath": "Shared/Production",
    "deleteInstalledCopy": false
  }
}
```

Only `linkToResource` changes link versus install. Everything else under `configuration` is forwarded to the resource at deploy time and can be edited freely, including nested fields (an index's `storageBucketReference`, a process's `retentionBucketRef`); align dependent `resourceKey` references manually when topology changes. `deleteInstalledCopy` defaults to `false`; `true` deletes a replaced installed copy with its data.

### Fetch the Default Configuration

```bash
uip solution deploy config get "MySolution" -d config.json --output json

# For a specific version (latest is used if omitted)
uip solution deploy config get "MySolution" -d config.json --package-version "2.0.0" --output json
```

The file includes all resources and defaults.

### Set a Resource Property

```bash
uip solution deploy config set config.json MyQueue maxNumberOfRetries 5
```

Arguments are `<config-file> <resource-name> <property> <value>`; properties are keys under `configuration`.

### Set a Property for All Resources

```bash
uip solution deploy config set config.json --all conflictFixingAction UseExisting
```

`--all` works only with `conflictFixingAction`.

### Link to an Existing Orchestrator Resource

```bash
uip solution deploy config link config.json MyQueue \
  --name ProductionQueue --folder-path "Shared/Production"
```

The target must exist. Entity resources cannot be linked (`Resource kind 'entity' does not support linking.`), so every deployment provisions a new, empty entity in its folder. Import its records after the deploy:

```bash
uip df entities list --folder-key "<FOLDER_KEY>" --output json
uip df records import "<ENTITY_ID>" --file "<CSV_PATH>" --folder-key "<FOLDER_KEY>" --output json
```

`<FOLDER_KEY>` is the deployment `FolderKey` from `uip solution deploy list --output json`; `uip df entities list` gives the entity's `Id`, and the CSV's header row names each field by its `DisplayName` from that listing — a field's `Name` is refused as `Invalid column header`.

When the same resource name appears multiple times in the config (different kinds), pass `resourceKey` instead of `name` to disambiguate. The CLI surfaces the available keys in the error message.

For an existing deployment, linking keeps the installed copy by default or deletes it with:

```bash
uip solution deploy config link config.json MyQueue \
  --name ProductionQueue --delete-installed-copy
```

| Flag | Written to `linkToResource` | Installed copy when the link is deployed |
|---|---|---|
| (none) | `"deleteInstalledCopy": false` | Kept in its folder, no longer managed by the solution |
| `--keep-installed-copy` | `"deleteInstalledCopy": false` | Kept, as with no flag; states the default explicitly |
| `--delete-installed-copy` | `"deleteInstalledCopy": true` | Delete with data |

The two flags cannot combine (exit `3`, file unchanged); they affect existing deployments only. Relinking without a flag resets deletion to keep; `Data.LinkedTo.DeleteInstalledCopy` reports the written value. A missing key is sent as `false` without changing the file. Newer servers do not ask consent for an explicit link choice; older behavior is in [When a deploy would permanently delete resources](#when-a-deploy-would-permanently-delete-resources).

Four link refusals; `5028` and `5002` stop before installation but retain a pending draft with `ErrorCode: invalid_argument`, `Retry: RetryWillNotFix` (see [A deploy that stops in `Draft`](#a-deploy-that-stops-in-draft)):

- **Error `5028`** (`'<name>' cannot be kept: it has the same name as the installed copy in the solution folder…`): a kept copy already holds the link target's name — this link keeps its own copy and targets its name, or another same-kind resource keeps a copy with that name in the same folder. The second case fires even when this link deletes its own copy, so `--delete-installed-copy` on this link does not help there. Delete the copy that holds the name (`deploy config link <file> <resource> --name <existing> --delete-installed-copy` on the link that keeps it), or link a target with a different name, then rerun.
- **Error `5002`** (`A resource with kind: '<kind>' and name: '<name>' already exists in the same location.`): a kept copy shares another resource's name or link name, or two links target the same name; names are case-insensitive. Link a target with a different name, or stop keeping the copy (`--delete-installed-copy` on the link that keeps it), then rerun. A config-file resource name another same-kind resource already uses there gets the same refusal: choose another name.
- **`ValidationFailed`** with `A resource named '<X>' already exists in the solution folder…`: link a target with a different name, or rename or delete `<X>` in Orchestrator first, then rerun; the attempt is a normal draft.
- **Older-server keep refusal** (`…this server does not support keeping the installed copy…`): `--acknowledge-permanent-deletion` does not get past it. Set `--delete-installed-copy` on the link and confirm, or unlink to keep the copy; see [When a deploy would permanently delete resources](#when-a-deploy-would-permanently-delete-resources).

### Unlink a Resource

Run:

```bash
uip solution deploy config unlink config.json MyQueue
```

This removes `linkToResource`; it requires an existing link. To use default installation, omit the field.

### Editing the Config File Directly

Any `configuration` property, cross-reference, or top-level resource entry can be edited or added by hand when the built-in commands don't cover the case. Validate with `deploy run --config-file <path>`; referenced-resource failures are detected before installation.

### Deploy with Configuration

```bash
uip solution deploy run -n "InvoiceAutomation-Prod" \
  --package-name "MySolution" --package-version "2.0.0" \
  --folder-name "ProdFolder" --parent-folder-path "Production" \
  --config-file config.json --output json
```

Without `--config-file`, package defaults apply. With it, entries without `linkToResource` are provisioned and entries with one are bound. Re-running an existing name updates in place; unlinking an unshared queue or bucket requires `--acknowledge-permanent-deletion`, and older servers cannot keep replaced copies. See [When a deploy would permanently delete resources](#when-a-deploy-would-permanently-delete-resources).

## CI/CD Example (GitHub Actions)

```yaml
name: Deploy UiPath Solution
on:
  push:
    branches: [main]
jobs:
  deploy:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - run: |   # install the CLI the repo's freeze pins; fails the job when the file is missing or versions.cli is not an exact version
          CLI_PIN=$(node -p "let v; try { v = JSON.parse(require('fs').readFileSync('.uipath/config.json', 'utf8').replace(/^\uFEFF/, '')).versions?.cli; } catch {} if (typeof v !== 'string' || !/^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)(-(0|[1-9]\d*|\d*[A-Za-z-][0-9A-Za-z-]*)(\.(0|[1-9]\d*|\d*[A-Za-z-][0-9A-Za-z-]*))*)?$/.test(v)) { console.error('versions.cli in .uipath/config.json is missing or not an exact version'); process.exit(1); } v") || exit 1
          npm install -g "@uipath/cli@$CLI_PIN"
      - run: uip --version 2>&1 | grep "frozen at"   # fails when the pinned CLI is too old to read the freeze
      - run: uip update   # puts each pinned tool on its pin; exits 1 when the CLI or a pinned tool stays off its pin
      - run: uip login --client-id "${{ secrets.UIPATH_CLIENT_ID }}" --client-secret "${{ secrets.UIPATH_CLIENT_SECRET }}" --tenant "${{ secrets.UIPATH_TENANT }}" --output json
      - run: uip solution restore ./MySolution --output json   # optional: fail fast on a missing feed before pack
      - run: uip solution pack ./MySolution ./output --version "1.0.${{ github.run_number }}" --output json
      - run: uip solution publish ./output/MySolution_*.zip --output json
      - run: uip solution deploy run -n "MySolution-${{ github.run_number }}" --package-name "MySolution" --package-version "1.0.${{ github.run_number }}" --folder-name "MySolution" --config-file deploy-config.json --output json
```

Commit a frozen `.uipath/config.json`. Make the freeze once on a dev machine, inside the repo: run `npm install -g @uipath/cli@<CLI_VERSION>`; if the repo has no `.uipath/config.json` yet, create an empty one (`mkdir -p .uipath && touch .uipath/config.json`) so the freeze goes to the repo and not to your home config; install only the tools the job needs with `UIPATH_CLI_DISABLE_VERSION_SYNC=1 uip tools install <TOOL>` (here `solution`, plus the tool of each project type in the solution); run `uip config freeze`; and commit it. `uip config freeze --all` also works, but it pins every tool, and `uip update` then installs all of them on every run. Read the file before you commit it: everything in it goes into the repo. In a frozen repo, do not install the newest CLI (`npm install -g @uipath/cli` or `@latest`; `npm`'s `latest` tag for `@uipath/cli` can be a dev build); commands except `uip update`, `uip config`, `uip tools list`, help, and `uip --version` are refused off-pin. Do not run `uip update --force` to get past a refusal: it updates past the freeze and rewrites the pins. `uip update` installs no skills on a runner that has none, and this job needs none; one self-hosted runner supports one freeze at a time. Run `uip config freeze --help` and `uip update --help` for details. Without a freeze, replace the three post-checkout setup steps with `npm install -g @uipath/cli@<CLI_VERSION>`, an exact version you chose.

## Environment Promotion

Pack once, then publish/deploy sequentially:

```bash
uip solution pack ./MySolution ./output --version "1.2.0" --output json

# Staging
uip login tenant set "Staging" --output json
uip solution publish ./output/MySolution_1.2.0.zip --output json
uip solution deploy run -n "MySolution-Staging" --package-name "MySolution" --package-version "1.2.0" \
  --folder-name "MySolution" --config-file staging-config.json --output json

# Production (after validation)
uip login tenant set "Production" --output json
uip solution publish ./output/MySolution_1.2.0.zip --output json
uip solution deploy run -n "MySolution-Prod" --package-name "MySolution" --package-version "1.2.0" \
  --folder-name "MySolution" --config-file production-config.json --output json
```

## Version Bumping

Increment version for every republish: patch for fixes, minor for features, major for breaking changes. The feed rejects duplicate name+version; a publish 409 means the version is taken:

```bash
uip solution publish <PACKAGE_ZIP> --package-version <NEW_VERSION> --output json
```

`--package-version` rewrites the packed zip; alternatively repack with `--version <NEW_VERSION>`. Never delete a published version to reuse its number; deployments depend on it; see [Delete a Package Version](activate-and-manage.md#step-6-delete-a-package-version).

## Variations and Gotchas

### `publish` vs `upload`

| Command | Destination | Purpose |
|---|---|---|
| `solution publish` | Solution feed | Deployment via `deploy run` |
| `solution upload` | Studio Web | Browser editing |

### `deploy run` Always Creates a New Folder

`--folder-name` creates a folder and `--parent-folder-path` is its parent. A taken name is collision-renamed (`MySolution 1`, `MySolution 2`, etc.). The CLI reports the real folder when it differs:

```json
{
  "FolderName": "MySolution 4",
  "FolderPath": "MySolution 4",
  "RequestedFolderName": "MySolution",
  "FolderNote": "Requested folder 'MySolution' already existed, so Orchestrator created 'MySolution 4' instead. ..."
}
```

`RequestedFolderName` and `FolderNote` appear only on a rename; their presence signals renaming. Always use `Data.FolderPath`.

There is no deployment into a pre-existing folder: the API accepts `solutionRootFolderName`, not a folder key. This matters when the folder you want already holds hand-provisioned assets, an IXP folder-deployment, or an assigned robot: the deployment will land somewhere else and runtime resolution then fails on the missing resources. Two ways around it:

```bash
# A. Let deploy create the folder FIRST, then provision into it.
uip solution deploy run --name my-deployment --package-name my-package \
  --package-version 1.0.0 --folder-name MySolution --output json
# → read Data.FolderPath from the response, then create the
#   assets, folder-deploy IXP, and assign the robot into THAT folder.

# B. Skip solution deploy and bind each piece into the existing folder.
uip or packages upload ./piece.nupkg --output json
uip or processes create --package-key <id> --package-version <ver> \
  --folder-key <existing-folder-key> --output json
```

Option A is preferred — it keeps the solution deployment intact. Option B loses the solution grouping, so use it only when the folder's existing contents cannot be recreated.

### `--parent-folder-path` is the Parent

For `Shared/Nica/Solution`, pre-create `Shared/Nica` or create it through a prior deploy, then run `--parent-folder-path "Shared/Nica" --folder-name "Solution"`.

### Config `link` Connects to Existing Resources

`config link` neither copies nor moves; it writes `linkToResource`, and the target must already exist in the specified folder when `deploy run` executes. Existing-deployment replacement keeps the installed copy unless `--delete-installed-copy`; older behavior is in [When a deploy would permanently delete resources](#when-a-deploy-would-permanently-delete-resources).

### Cross-Resource References Don't Auto-Update

`link` and `unlink` change only the targeted resource. Align dependent fields such as `storageBucketReference.key` and `retentionBucketRef` manually.

### Config `set --all` is Limited

`--all` works only with `conflictFixingAction`.

### `deploy list` Folder Filtering

Filters are server-side on the installed-into folder: full path, no subfolders, and not the row's own `FolderKey`; see [Step 6](#step-6-list-deployments).

### Triggers Deploy Disabled

`deploy config get` writes Integration Service event triggers with `enabled: false`. Check `enabled` on each trigger in the config, and turn it on before the deploy (or enable it in Orchestrator afterwards):

```bash
uip solution deploy config set config.json '<trigger-name>' enabled true
```

A disabled trigger never fires and is not reported as failure.

### Units Mismatch

`--poll-interval` is milliseconds (default `5000ms = 5s`); `--timeout` is seconds (default `360s = 6min`).

## Related

- [develop-solution.md](develop-solution.md) -- Create and structure a solution from scratch
- [scenarios.md](scenarios.md) -- Recipes for same-name resources, cross-refs, shared cloud entities, virtual assets at deploy
- [activate-and-manage.md](activate-and-manage.md) -- Activate deployments, uninstall, manage packages
>>>>>>> main
