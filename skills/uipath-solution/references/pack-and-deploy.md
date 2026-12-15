# Pack & Deploy

Pack a solution into a deployable package, publish to the feed, and deploy to Orchestrator with optional configuration.

> For full option details on any command, use `--help` (e.g., `uip solution deploy run --help`).

## When to Use

- Deploying automations to staging or production environments
- CI/CD pipelines that pack, publish, and deploy on every merge
- Multi-environment promotion (dev -> staging -> production)

## Prerequisites

- Authenticated — verify with `uip login status`; if not logged in, ask the user to run `uip login` (it opens an interactive browser flow)
- Solution developed and ready to pack (see [develop-solution.md](develop-solution.md))
- Solution state verified — `.uipx` and `resources/solution_folder/` agree on the project set (see [develop-solution.md - Always verify state after every mutation](develop-solution.md#always-verify-state-after-every-mutation))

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

---

## Step 0 (Optional): Restore Dependencies

Resolve NuGet dependencies for every project in the solution, in place, using the authenticated session:

```bash
uip solution restore ./MySolution --output json
```

| Option | Description | Default |
|--------|-------------|---------|
| `<solution-path>` | Solution directory (containing a `.uipx`) or a `.uis` file (required) | -- |
| `--login-validity <minutes>` | Minimum minutes left on the access token before the CLI refreshes it before restore starts | 10 |
| `--nuget-sources-config-path <path>` | Local `NuGet.config` whose sources are added to the default ones | -- |
| `--feed-folder <name>` / `--exclude-configured-sources` | Add a folder feed or drop the built-in feeds — see [Dependency feeds](pack-build-guide.md#dependency-feeds) | -- |

`restore` resolves dependencies on disk and does **not** produce a package. It needs an authenticated session (`uip login`) to reach private Orchestrator feeds. `pack` already restores internally, so this step is an **optimization, not a requirement** — its value is in CI, where running `login → restore → pack` fails fast on a missing or unreachable feed before the heavier pack step runs. Skip it for a plain local pack.

## Step 1: Pack the Solution

Build a deployable .zip from a solution directory:

```bash
uip solution pack ./MySolution ./output --output json

# With explicit name and version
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
| `--dry-run` | Run the full pack pipeline against a temporary directory and discard the output — proves the solution packs without producing a package | off |

The output is a `.zip` file named `<name>_<version>.zip` — **underscore between name and version, not a dot** — written under `<output-path>/` (e.g., `MySolution_2.0.0.zip`). Don't guess the filename: read it from the command's `Data.Packages` field, or list `<output-path>/`. Run `solution resources refresh` first (from inside the solution dir, or with `--solution-folder <path>`) to ensure the solution's artefact files and debug overwrites are up to date — they're bundled into the package.

**A failed pack names the broken file in `Data.Projects`, not in `Message`.** Read it per project — fields in [Read `Data.Projects` on a failed pack](pack-build-guide.md#read-dataprojects-on-a-failed-pack).

**Controlling package sources.** Before using `--exclude-configured-sources`, read [Dependency feeds](pack-build-guide.md#dependency-feeds): bare, it can fail the restore of official activity packages. `pack`, `restore` and `cleanup` all take these options.

**Governance does not gate:** `pack` can exit `0` without the tenant policy — see [Governance does not gate a build](pack-build-guide.md#governance-does-not-gate-a-build).

**Coded apps are built by `pack`** (install, then the `build` script), on this machine. Before packing a solution the user did not write, tell them first. Git-ignore the `.uipath-build.json` it writes; see [Coded apps](pack-build-guide.md#coded-apps-pack-builds-them).

## Step 2: Publish to the Solution Feed

Upload the packed .zip so it appears in the UiPath solution feed:

```bash
uip solution publish ./output/MySolution_2.0.0.zip --output json

# Target a specific tenant
uip solution publish ./output/MySolution_2.0.0.zip --tenant "Production" --output json
```

After publishing, the package is visible via `uip solution packages list` and available for deployment.

<!--skill-flavor:publish-feed-discovery:start-->
### Publishing to a non-tenant feed

By default everything targets the **tenant** feed. A package can instead go to your
Personal Workspace or to a specific **folder feed**. Start by listing what you can
actually target — a raw folder key is not necessarily a publishable feed:

```bash
uip solution feeds list --output json
```

`Data` is a list of `{ Name, Key, Type, IsMyPersonalWorkspace }` where `Type` is
`Tenant`, `PersonalWorkspace`, or `Folder`. Only feeds in this list can be
targeted; passing anything else fails with *"is not an available publish
location"*. Personal Workspaces belonging to other users are filtered out even
when you can browse them.

Then target a feed with `--feed <name-or-key>` (accepts either the feed's name or
its folder key) or `--personal-workspace`:

```bash
# Publish into a folder feed
uip solution publish ./output/MySolution_2.0.0.zip --feed "Finance" --output json

# Publish into your own Personal Workspace
uip solution publish ./output/MySolution_2.0.0.zip --personal-workspace --output json
```
<!--skill-flavor:publish-feed-discovery:end-->

The same two flags scope the rest of the lifecycle, and they are **mutually
exclusive** everywhere:

| Command | What the flag scopes |
|---|---|
<!--skill-flavor:publish-feed-scope-row:start-->
| `uip solution publish --feed / --personal-workspace` | Which feed the package is uploaded to |
<!--skill-flavor:publish-feed-scope-row:end-->
| `uip solution deploy run --feed / --personal-workspace` | Which feed the package is deployed **from** |
| `uip solution deploy list --feed / --personal-workspace` | Which feed's deployments are listed |
| `uip solution packages list --feed / --personal-workspace` | Which feed's packages are listed |
| `uip solution packages delete --feed / --personal-workspace` | Which feed the version is deleted from |

**Deploy from the feed you published to.** A package published to a folder feed or
Personal Workspace is not in the tenant feed, so a plain `deploy run` cannot see
it — pass the same `--feed` / `--personal-workspace` there too. Likewise, omitting
the flag on `packages list` shows only tenant packages, which is the usual reason
a freshly published feed package looks missing.

`deploy run --feed` also accepts `--parent-folder-path` / `--parent-folder-key` to
pick **where inside** the feed's folder the deployment lands; without them it goes
to the feed folder itself.

## Step 3 (Alternative): Upload to Studio Web

If the goal is browser-based editing rather than deployment, use `upload` instead of `publish`:

```bash
uip solution upload ./MySolution --output json
```

This uploads to Studio Web for collaborative editing. It does **not** place the package on the solution feed and cannot be used with `deploy run`. If the `SolutionId` in `.uipx` already exists in Studio Web, `upload` overwrites that solution in place; otherwise it imports as new — see [develop-solution.md § `upload` decides import or overwrite from what the cloud holds](develop-solution.md#upload-decides-import-or-overwrite-from-what-the-cloud-holds) for the decision rules and snapshot recording.

<!--skill-flavor:upload-tabs:start-->
`upload` always lands the solution in Studio Web's **Cloud workspace** tab, not the Local tab. SW's Local tab is a separate registration for solutions whose source of truth is a tracked local folder — populated by SW-initiated flows (creating a solution from the SW UI, or downloading a cloud solution to local) or by Studio Desktop signing into the same tenant. `uip solution upload` does not address the Local tab. Authoring with `uip solution init` then `upload` produces a Cloud-tab solution; the local folder on disk has no live link to either tab afterward — edits in one place do not propagate to the other without a re-upload (Cloud) or a download (Local).
<!--skill-flavor:upload-tabs:end-->

## Step 4: Deploy to Orchestrator

Deploy the published package. By default this creates a new Orchestrator folder, provisions all solution resources, **and activates the deployment** in one call:

```bash
uip solution deploy run -n "InvoiceAutomation-v2" \
  --package-name "MySolution" --package-version "2.0.0" \
  --folder-name "MySolutionFolder" --output json
```

A successful run returns `Status: DeploymentSucceeded` and `ActivationStatus: SuccessfulActivate`, along with `DeploymentKey`, `PipelineDeploymentId`, `InstanceId`, and the [deployment links](#open-the-deployment-in-orchestrator) `OrchestratorUrl` / `FolderUrl` (when available). When a resource needs activation setup in Orchestrator (click **Activate deployment** on the deployment) before it can be activated — an Integration Service connection that must be authenticated, typically — the run is still `Result: Success`: the install landed, `ActivationStatus: NeedsSetupToActivate`, `PendingResources` names each resource with its `Reason` (`[CNS1072] You will need to authenticate this connection before proceeding further`) and its Orchestrator folders (`FolderPaths`, `null` when the server does not report them), and `NextSteps` gives the Orchestrator step. When the server already reports that state after the install, `deploy run` does not attempt the activation. Do **not** run the deploy again: the deployment exists. On such a run the pipeline itself can end at `ValidationFailed` **after** the install landed; the CLI still reports the deployment, keeps the pipeline's word in `Status`, adds `DeploymentStatus: SuccessfulInstall` to say the install landed, and opens `NextSteps` with the pipeline's errors, which come from the activation validation the pipeline runs after the install. Older CLI builds can report such a run as a failure ("Nothing was installed … pending draft") when they read it before the deployment record settled; `uip solution deploy status <name>` then shows `DeploymentStatus: SuccessfulInstall`, so do not deploy again or delete it. `ReadyToActivate` means the install landed and the activation did not run: `uip solution deploy activate <name>`. Any other refused activation is a failure with `Retry activation with: uip solution deploy activate <name>`.

This holds on **every** feed. A `--feed` or `--personal-workspace` deploy goes through the same Pipelines install as a tenant one, so it validates the package against the target before installing and waits for the run to reach a terminal state — it does not return early. A configuration the target rejects fails the command (exit `1`, `ErrorCode: invalid_argument`, `ValidationFailed` in `Message`) with the per-resource errors in `Instructions`, and nothing is provisioned — that is a `ValidationFailed` before the install; the one with `DeploymentStatus: SuccessfulInstall` is the landed case above, and a success. (`--wait` is still accepted and does nothing; older CLI versions needed it on those feeds.)

The rejected attempt stays behind as a **pending draft** under that `--name`, and its key is in `Instructions` — see [A deploy that stops in `Draft`](#a-deploy-that-stops-in-draft) for how to finish or drop it.

While `deploy run` waits, progress goes to **stderr**: one plain line per observed status change, plus a heartbeat after at least 30 seconds without an update. Lines include elapsed time and the server's pipeline, operation, deployment and activation statuses when the polled response carries them; there is no estimated percentage. The same progress appears for waiting `deploy upgrade`, `deploy activate` and `deploy uninstall`; `upgrade --no-wait` returns immediately. Terminals and CI both get plain lines. `--log-file` routes progress into the file instead of stderr; `--log-level error` silences progress. MCP `run_command` combines stdout and stderr in its text response, so use `--log-level error` when that combined response must contain only the result. **Stdout stays the same final envelope**, so parse stdout alone for `--output json` and keep stderr visible while waiting.

<!--skill-flavor:tests-upload:start-->
A Tests project rides in the solution package but gets no solution resource, so `deploy run` does not install it. Upload its package to the deployment folder's feed yourself — the `<SOLUTION>.Tests.<PROJECT>.<VERSION>.nupkg` under `files/` in the packed `.zip`. The upload is refused (`A testing project should contain at least one entry point.`) unless at least one of its test cases has `editingStatus` `Publishable` in `project.json`:

```bash
uip or packages upload "<TESTS_NUPKG_PATH>" --folder-path "<FOLDER_PATH>" --output json
```

`<FOLDER_PATH>` is the `Data.FolderPath` that `deploy run` returned. Orchestrator creates the testing process from the upload, so skip `uip or processes create`: it is refused (`A testing process already exists for this package`).
<!--skill-flavor:tests-upload:end-->

To skip auto-activation (legacy behaviour — leaves the deployment in `Inactive (Ready to activate)`):

```bash
uip solution deploy run … --skip-activate --output json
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

### Deployment metadata: business owner, tags and business area

On newer CLI builds, `deploy run` sets the deployment's business owner, tags and
business area in the same install, and `deploy upgrade` takes `--tags` and
`--business-area` the same way (see [Upgrade a Deployment In Place](activate-and-manage.md#upgrade-a-deployment-in-place)):

```bash
uip solution deploy run … \
  --business-owner-key <OWNER_IDENTITY_ID> --business-owner-name "<OWNER_DISPLAY_NAME>" \
  --tags critical region=EMEA --business-area Finance --output json
```

`…` stands for the required `deploy run` flags; the owner's Identity id and
display name come from `uip admin users list --search <text>`. Whether the
installed `uip` build has these options, its `--help` says: an older build
refuses them with `error: unknown option '--tags'`.

Rules that keep this from going wrong:

- **The server must run Automation Solutions 2026.10 or later — the release
  line right after 25.10 — and older servers fail in two different ways.**
  Before 25.10.3 the deploy is refused up front (`ErrorCode: not_supported`),
  naming the options to leave out. 25.10.3 and every later 25.10 patch
  **accept the deploy and silently drop these fields**: the install lands,
  nothing is tagged and no owner is set, and no error or warning says so. The
  CLI cannot read the server's version, so when in doubt treat the write as
  unverified and check in Orchestrator (next rule).
- **There is no read-back.** No CLI command shows the owner, the tags or the
  business area afterwards (`deploy list` and the by-key record carry none of
  them). Verify in Orchestrator (Solutions, the deployment); `Result: Success`
  proves the install landed, not that the metadata did.
- **`--tags` replaces the whole set** on an existing deployment — to add a tag,
  pass every tag the deployment should keep. The package version's own tags are
  added back on top: they are inherited on every install and upgrade.
- **The business area is a tag underneath.** `--business-area Finance` travels
  as the reserved platform tag `__uipath__solutions_deployment_business_area`
  with value `Finance` — the name the registry's business-area filter and groups
  read, so only this exact name counts. The flag takes one area; a deployment
  that belongs to several takes each as
  `--tags '__uipath__solutions_deployment_business_area=<area>'`. The tenant
  provisions default values (Finance, Human Resources, Information Technology,
  Legal, Sales and Marketing), but any value is accepted.
- **The owner is stored as given.** The server neither resolves an e-mail nor
  validates the id, and shows nothing for a key without a name — which is why
  the CLI requires both halves before sending anything.

### Open the deployment in Orchestrator

On successful `deploy run`, `Data.OrchestratorUrl` opens the deployment overview in Orchestrator's Solutions tab. `Data.FolderUrl` opens the automations page in the installed solution folder when its key is known. With `--log-level info`, the CLI also writes `Deployed: <OrchestratorUrl>` to stderr through the logger, or to the configured log file.

Use the returned links: they use the session's base URL, organization name and tenant name, and select the right tenant or folder feed. Browser routes are `orchestrator_/solutions-management` and `orchestrator_/folder-solutions-management`; `automationsolutions_` serves the API and remote module, and the deprecated `solutions_` route does not work. If the deployment key is unavailable, the link opens the feed's Solutions tab. A missing folder key omits `FolderUrl`; missing browser session coordinates or a URL construction error omit both links without changing the deploy result. If links are absent, direct the user to Orchestrator → Tenant (or the target folder feed) → Solutions → Deployments; never construct a URL by hand.

### A folder with no runtime for a process

On newer CLI builds, once the package is installed, `deploy run` and `deploy upgrade` check that the deployment's folder has a runtime for the unattended jobs of its RPA processes, test cases and MCP servers. A missing one is reported in `Data.Warnings`, and the deploy still exits as a success: do **not** deploy again, assign a machine to the folder. What is checked, the warning texts and the fix are in [Folder runtime check](deploy-folder-runtimes.md).

### A deploy that stops in `Draft`

`Draft` is where the server parks a deployment whose install never completed — nearly always because deploy-time validation rejected something (a virtual resource with no `value`, a resource conflict, a folder that no longer exists). Nothing advances it on its own, and it **cannot be activated**: `deploy activate` on it fails.

One narrow exception: a deployment that was *just* requested sits in `Draft` for a moment before the pipeline promotes it to `InProgress`, so a `Draft` read seconds after firing the command says nothing yet. What is never normal is a `Draft` that is still there after the command returned, or after a wait has ended.

`deploy run` waits for its run on every feed — tenant, `--personal-workspace` and `--feed` alike — so the failure itself carries the server's own reasons. `Message` is only `Deployment failed with status: …`; the detail is in **`Instructions`**, as `Validation: …`, `Conflicts: …`, `Schedule: …`, `Deployment: …` — read that field, it names the resource and the property — together with the draft's key. To look at the deployment afterwards, run `uip solution deploy list` **carrying the same feed flag** — `deploy list` is tenant-scoped when none is passed and does not show a Personal Workspace or folder-feed deployment at all, so a missing row there is not an answer:

```bash
uip solution deploy list --personal-workspace --output json
uip solution deploy list --feed "<name-or-key>" --output json
```

The server can also refuse the install request itself over one of the deployment's resources, with an HTTP 400 whose message names that resource — `A resource with kind: 'connection' and name: '…' already exists in the same location.` for two links to connections that share a name, `Property '<property>' is required.` for an empty required property — and it still keeps the attempt as a draft. `Instructions` then say to fix that resource in the `--config-file`, and name the draft or the command that lists it. Older CLI builds answer that 400 with a package hint instead (`Check package name/version with: uip solution packages list.`, or `Ensure the package was published …` on a feed) and do not mention the draft: the package is fine, so fix the resource and rerun with the same `--name` and `--package-version`. Each retry under a new name leaves one more draft; `uip solution deploy list --operation-status Draft --output json` (with the deploy's feed flag) lists them.

The fix is the deploy config, not a retry — rerunning the same command with the same config reproduces the same `Draft`. (One exception, a refusal that asks for consent rather than a fix: [When a deploy would permanently delete resources](#when-a-deploy-would-permanently-delete-resources).)

```bash
uip solution deploy config get "MySolution" -d config.json --output json

# fix what the validation named — set the missing value, or link to an existing resource
uip solution deploy config set config.json MyQueue maxNumberOfRetries 5
uip solution deploy config link config.json MyBucket --name "ExistingBucket" --folder-path "Shared"

uip solution deploy run -n "MyDeployment" \
  --package-name "MySolution" --package-version "2.0.0" \
  --folder-name "MySolutionFolder" --config-file config.json --output json
```

Rerun it with the **same** `--name` and `--package-version` as the attempt that failed — the server re-validates the draft with the new file. That holds for a draft left by an install and by an update of a live deployment alike, and the CLI's "already deployed" guard deliberately lets it through, because rerunning is the fix. Settings and resource links the file does not name keep the values the draft was rejected with, so name every one you mean to change.

While the draft exists it owns the deployment, as in the Orchestrator UI, which offers only "continue editing" and "delete draft". `deploy run` refuses any *other* version for that name before sending anything (`ErrorCode: invalid_argument`, naming the draft) — including the version already live, which the server would otherwise answer by installing the draft's version instead — and `deploy upgrade` refuses the deployment outright. To drop the attempt instead, discard the draft first: in Orchestrator (Delete draft), with `uip solution deploy delete <deployment-name> --yes` (see [Then Delete the Deployment Record](activate-and-manage.md#then-delete-the-deployment-record)), or, for an update of an existing deployment, `uip solution deploy upgrade <draft-key> --discard-draft --version <live-version>` (see [Upgrade a Deployment In Place](activate-and-manage.md#upgrade-a-deployment-in-place)). Under an external app that `deploy run` check only warns and the deploy goes ahead — the server then runs the draft and installs the draft's version — so from CI/CD ask only for the draft's version, or discard the draft first.

#### When a deploy would permanently delete resources

An in-place update under an existing `--name` can delete resources with their data. On newer servers that is a queue or bucket the update unlinks (`deploy config unlink`) when the solution folders were the last place it was shared: unsharing it deletes it in Orchestrator. Older servers, and tenants that do not run this check yet, ask instead when a link (`deploy config link`, `linkToResource`) replaces a copy the deployment already **installed**. Either way the server asks for confirmation first (schedule error `4026`), and newer CLI builds stop there instead of deploying. On an older server they stop this way only for a link that deletes its copy (`deleteInstalledCopy: true`); a link that keeps it is refused instead (see the end of this section):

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

`Message` names each resource as `kind 'name'`. Each `Data.PermanentDeletionResources` entry has the `Key` to acknowledge, the `Kind`, and the `Name` of the resource that gets deleted; `SolutionResource` is added only when the solution's own resource has a different name. Nothing was installed: the live version keeps running and the attempt stays as a pending draft. The config is not wrong, so there is nothing to fix in it; the question is whether the user wants those resources and their data gone. Ask, then take one of two ways out:

- **Confirm:** re-run the **same** command with `--acknowledge-permanent-deletion`. Same `--name`, same `--package-version`, same `--config-file`, so the server reuses the draft. The CLI acknowledges each listed resource, runs the identical install once more within the same `--timeout`, and the success output names what was deleted in `PermanentlyDeletedResources`. It never acknowledges a list it could not read, and if the server still asks after that one retry the command stops rather than loop (`The server still requires confirmation for '<name>' after acknowledging …`). An acknowledgement the server refuses fails (`Acknowledging the permanent deletion of <kind> '<name>' (<key>) failed: …`) before the second install. A `404` there means the server does not offer the acknowledge route yet, so confirm in Orchestrator instead.
- **Keep the resources:** keep them linked in the `--config-file` (`uip solution deploy config link <file> <resource> --name <existing> [--folder-path <path>]`), or share them into another folder in Orchestrator first, then re-run the same command without the flag. On an older server that asks about a link replacing an installed copy, remove that link (`uip solution deploy config unlink <file> <resource>`): such a server cannot keep the copy.

**On an older server, a link that keeps its copy is refused, not confirmed.** Such a server ignores `deleteInstalledCopy` and still asks to confirm deleting the copy. When the `--config-file` links that resource with `deleteInstalledCopy: false` (the default), `deploy run` stops with `Deploying '<DEPLOYMENT_NAME>' would permanently delete the installed copy of <kind> '<name>', along with its data, although the --config-file links it with deleteInstalledCopy: false (keep, the default): this server does not support keeping the installed copy…` (`ErrorCode: invalid_argument`, `Retry: RetryWillNotFix`). It never acknowledges, with or without `--acknowledge-permanent-deletion`. Nothing was installed, the attempt stays a pending draft, and `Data.PermanentDeletionResources` lists the resources as above. `Instructions` gives the exact commands. Ask the user, then:

- **Accept the deletion:** set it on the link (`uip solution deploy config link <file> <resource> --name <existing> --delete-installed-copy`), then re-run the same command with `--acknowledge-permanent-deletion`.
- **Keep the copy:** remove the link (`uip solution deploy config unlink <file> <resource>`), then re-run.

So on an older server the ordinary stop above happens only for a link with `deleteInstalledCopy: true`.

`-y, --yes` is not this consent: it only skips the already-deployed check. Nothing prompts. The same stop applies to `deploy upgrade` when it unlinks such a queue or bucket (older servers: when it links over an installed copy), and there the confirming re-run must not add `--discard-draft` — see [Upgrade a Deployment In Place](activate-and-manage.md#upgrade-a-deployment-in-place). The flag only exists on newer CLI builds; on an older one the option is unknown (check `uip solution deploy run --help`). Against a server that predates the confirmation, such a deploy never reaches a terminal status, and the CLI reports its usual timeout ("may still be in progress").

### A re-run under an existing deployment's name

The Pipelines install is keyed on the deployment name. `deploy run --yes` with the `--name` of a live deployment of the **same** package does not create a second copy: it re-applies that deployment's configuration (same version) or upgrades it (another version), in the folder it already has — so a separate copy needs a different `--name`, not just `--yes`. Two refusals are about the name itself, and neither means the package is missing from the feed, so do not answer them with a publish: `DeploymentAlreadyInProgress` (`Retry: RetryLater`) means an earlier run under that name has not finished — wait, follow it with `deploy list` under the same feed flag, then `deploy upgrade <deployment-key>` or pick another `--name`; `NameInUseByAnotherDeployment` means the name belongs to a deployment of another package — pick another `--name`. Any other install refusal on a Personal Workspace or folder feed usually is a package that was never published there (`uip solution publish <package> --personal-workspace` / `--feed <name-or-key>`).

### Solutions that carry an ontology

Name conflicts, the post-deploy check and install errors for a solution with an ontology: see [scenarios/ontology-solution.md](scenarios/ontology-solution.md).

## Step 5: Check Deployment Status

The `deploy run` command returns a pipeline deployment ID. Use it to check progress:

```bash
uip solution deploy status <pipeline-deployment-id> --output json
```

`deploy status` also accepts a **deployment name** or **key** (the `DeploymentKey` in the `deploy run` output, or a key from `deploy list`): it then reports the record's `OperationStatus`, `DeploymentStatus`, `ActivationStatus`, `Actions`, whether the key is `Superseded`, and, when the deployment is not live, `PendingResources` (each with its `Reason` and `FolderPaths`) and `NextSteps` — see [Check Deployment Status](activate-and-manage.md#step-2-check-deployment-status).

The CLI also falls back to the persistent `searchSearchDeployments22` record if the pipeline service has already recycled the in-flight tracking ID — so a deployment that finishes while the CLI is between polls is still surfaced as `DeploymentSucceeded` rather than a polling failure.

## Step 6: List Deployments

```bash
uip solution deploy list --output json
uip solution deploy list --folder-path "Shared" --limit 20 --sort-by "Name" --sort-order "Ascending" --output json
uip solution deploy list --limit 50 --offset 50 --output json   # page 2
```

Options: `--folder-path` / `--folder-key`, `--operation-status`, `--activation-status`, `--limit` (default 50), `--offset` (default 0), `--sort-by`, `--sort-order` (`Ascending`/`Descending`), plus `--feed` / `--personal-workspace`.

All filters run server-side, so `--limit`, `--offset` and `Pagination.Total` count matching deployments. When `Pagination.HasMore` is `true`, fetch the next page with `--offset <previous Offset + Returned>`.

**Folder filters match the folder a deployment was installed *into*:**

- `--folder-path` takes the folder's **full path** (`Shared/Finance`, not `Finance`); exact match, not case-sensitive.
- Subfolders are **not** included. List each subfolder with its own call.
- `--folder-key` takes the key of the row's `FolderPath` folder. A row's own `FolderKey` is the deployment's solution folder one level below it, so passing it to `--folder-key` matches nothing. Resolve the `FolderPath` folder's key (`uip or folders list --output json`) or use `--folder-path`.

---

## Configuration Workflow

The deploy config is a plain JSON file that lists every resource the package exposes, along with its default properties and an optional `linkToResource` directive. It controls two things at deploy time:

- **Per-resource properties** — queue retry count, retention periods, conflict-resolution behaviour, etc.
- **Link vs. install** — whether each resource is bound to an existing Orchestrator/Apps entity (`linkToResource` set) or provisioned fresh in the deployment folder (no `linkToResource`).
- **Coded app environment variables** — a coded app resource carries `environmentVariables`: dotenv text (`UIPATH_APPS_NAME=value`, one per line) the deployed app reads at runtime, seeded from the package's defaults. Set it with `deploy config set <file> <APP_RESOURCE> environmentVariables "<TEXT>"`. The deployment's text replaces the package defaults as a whole, so write the full set; an upgrade keeps the deployment's text, so a name a later version adds has to be added to the deployment by hand. Only `UIPATH_APPS_*` names are accepted, and the values are public to anyone who opens the app, so never put a secret there. Where the tenant does not have the feature, validation reports `Environment variables are not enabled for this tenant`; clear the field.

The CLI exposes `get` / `set` / `link` / `unlink` for the common edits, but the file is just JSON — you can also open it in an editor and modify any field directly. Pass the file to `deploy run --config-file <path>` to apply.

### File Structure

`deploy config get` writes a top-level `resources` array. Each entry looks like:

```jsonc
{
  "kind": "bucket",                                   // resource kind
  "name": "test",                                     // resource name in the solution
  "resourceKey": "19f344d2-...",                      // solution-resource key (cloud GUID for resources imported from RCS)
  "folderPaths": ["solution_folder"],                 // folders the resource lives in inside the solution
  "configuration": { /* kind-specific properties */ },
  "linkToResource": {                                 // optional — present only when linked
    "name": "ProductionBucket",
    "folderPath": "Shared/Production",
    "deleteInstalledCopy": false                      // false (default, also when omitted): keep the copy the previous version installed; true: delete it with its data. Applies to deploy run --config-file onto an existing deployment
  }
}
```

Only `linkToResource` toggles link vs. install. Everything else under `configuration` is forwarded to the resource at deploy time and can be edited freely — change retention periods, conflict-fixing actions, queue/process settings, or the kind-specific nested fields (e.g. an index's `storageBucketReference`, a process's `retentionBucketRef`) by writing to the JSON directly. Some `configuration` fields cross-reference other resources by `resourceKey`; when you edit link state on one resource, align those cross-refs on its dependents by hand if the topology changes.

### Fetch the Default Configuration

```bash
uip solution deploy config get "MySolution" -d config.json --output json

# For a specific version (latest is used if omitted)
uip solution deploy config get "MySolution" -d config.json --package-version "2.0.0" --output json
```

The fetched file already contains every resource with default values — no manual scaffolding required.

### Set a Resource Property

```bash
uip solution deploy config set config.json MyQueue maxNumberOfRetries 5
```

Arguments: `<config-file> <resource-name> <property> <value>`. Property names match the keys under `configuration` (visible in the file).

### Set a Property for All Resources

```bash
uip solution deploy config set config.json --all conflictFixingAction UseExisting
```

`--all` is restricted to `conflictFixingAction` — the field that controls what happens when a resource with the same name already exists in the target folder.

### Link to an Existing Orchestrator Resource

Add `linkToResource` so the deployment binds to an existing entity instead of creating a new one:

```bash
uip solution deploy config link config.json MyQueue \
  --name ProductionQueue --folder-path "Shared/Production"
```

Effect on the file: appends `linkToResource: { name, folderPath, deleteInstalledCopy }` to the matched resource entry (`deleteInstalledCopy` is explained below). The `--name` / `--folder-path` arguments must point to a real Orchestrator/Apps resource — the deployment fails if it doesn't exist. An `Entity` resource cannot be linked: the deploy refuses it (`Resource kind 'entity' does not support linking.`), so every deployment provisions a new, empty entity in its folder. Load its records after the deploy:

```bash
uip df records import "<ENTITY_ID>" --file "<CSV_PATH>" --folder-key "<FOLDER_KEY>" --output json
```

`<FOLDER_KEY>` is the deployment's `FolderKey` in `uip solution deploy list --output json`; `uip df entities list --folder-key "<FOLDER_KEY>" --output json` gives the entity's `Id`, and the CSV's header row names each field by its `DisplayName` from that listing — a field's `Name` is refused as `Invalid column header`.

When the same resource name appears multiple times in the config (different kinds), pass `resourceKey` instead of `name` to disambiguate. The CLI surfaces the available keys in the error message.

When the file is passed to `deploy run --config-file` for an existing deployment (a re-deploy under an existing `--name`), a link can replace a copy the previous version installed. The link decides what happens to that copy. Keeping it is the default; deleting it needs the flag:

```bash
uip solution deploy config link config.json MyQueue \
  --name ProductionQueue --delete-installed-copy
```

| Flag | Written to `linkToResource` | Installed copy when the link is deployed |
|---|---|---|
| (none) | `"deleteInstalledCopy": false` | Kept in its folder, no longer managed by the solution |
| `--keep-installed-copy` | `"deleteInstalledCopy": false` | Kept, as with no flag; states the default explicitly |
| `--delete-installed-copy` | `"deleteInstalledCopy": true` | Permanently deleted with its data |

The two flags cannot be combined (exit `3`, file unchanged). A first install has no installed copy, so the flags have no effect there; they apply when the file goes to `deploy run --config-file` or `deploy upgrade --config-file` for an existing deployment ([Change a live deployment's configuration](activate-and-manage.md#change-a-live-deployments-configuration)). `config link` replaces the whole link, so re-linking without a flag resets an earlier `--delete-installed-copy` to keep; `Data.LinkedTo.DeleteInstalledCopy` in the output shows what was written. `deploy run` also sends `false` for a link in the file with no `deleteInstalledCopy` key (hand-edited, or written by an older CLI), without changing the file. So deleting a copy always needs an explicit `--delete-installed-copy` or `"deleteInstalledCopy": true`. Newer servers do not ask for consent here, because the link is the choice. Older servers cannot keep the copy, see [When a deploy would permanently delete resources](#when-a-deploy-would-permanently-delete-resources).

Four refusals come from such links. Errors `5028` and `5002` stop the install call before anything runs: nothing is scheduled, but the attempt is kept as a pending draft, see [A deploy that stops in `Draft`](#a-deploy-that-stops-in-draft). `deploy run` reports `ErrorCode: invalid_argument`, `Retry: RetryWillNotFix`.

- **`'<name>' cannot be kept: it has the same name as the installed copy in the solution folder…` (error `5028`).** A kept copy already holds the name of the link's target. Two cases: this link keeps its own copy (the default) and its target has that copy's name, or another resource of the same kind keeps a copy with that name in the same folder. The second case fires even when this link deletes its own copy, so `--delete-installed-copy` on this link does not help there. A link keeps its copy by default, so a target with the copy's own name is refused until that link sets `--delete-installed-copy` or targets another name. Delete the copy that holds the name (`deploy config link <file> <resource> --name <existing> --delete-installed-copy` on the link that keeps it), or link a target with a different name, then re-run.
- **`A resource with kind: '<kind>' and name: '<name>' already exists in the same location.` (error `5002`).** Two names would match in the solution folder: a kept copy has the same name as another resource's name or link name, or two links point at targets with the same name. Names compare case-insensitively. Link a target with a different name, or stop keeping the copy (`--delete-installed-copy` on the link that keeps it), then re-run. A resource name set in the config file that another resource of that kind already uses there gets the same refusal: choose another name.
- **`ValidationFailed` with `A resource named '<X>' already exists in the solution folder…`.** Orchestrator's link name check on upgrade (not every tenant runs it yet): a resource in the solution folder already has the link target's name. Link a target with a different name, or rename or delete `<X>` in Orchestrator first, then re-run. The attempt is a normal draft, see [A deploy that stops in `Draft`](#a-deploy-that-stops-in-draft).
- **`Deploying '<name>' would permanently delete the installed copy of <kind> '<name>'… this server does not support keeping the installed copy…`.** An older server ignored the keep choice. `--acknowledge-permanent-deletion` does not get past it; the attempt is a pending draft. Set `--delete-installed-copy` on the link and confirm, or unlink to keep the copy, see [When a deploy would permanently delete resources](#when-a-deploy-would-permanently-delete-resources).

#### Link a connection that lives in a Personal Workspace

A connection made while building or debugging usually lives in the user's Personal Workspace, and only jobs that run as that workspace's owner can use it. Linking it to a deployment in another folder is accepted: the deploy and the activation succeed, and nothing reports a problem. Then each job that runs as anyone else (a robot account, a serverless robot, another user) fails when it calls the connector, with `404 Not Found. Missing instance <INSTANCE_ID> for user <USER_ID>` or `[Connection: <CONNECTION_ID>] was not found in any folder visible to this user`. A job that runs as the owner works, so one successful test job proves it only for the identity that ran it.

Before you link a `connection`, check the folder you are linking it to:

```bash
uip or folders get "<FOLDER_PATH>" --output json
```

`Data.FolderType: Personal` (`Data.IsPersonal: Yes`) is a Personal Workspace, usually named `<user>'s workspace`. An older CLI answers `Folder not found` for a Personal Workspace path, so treat that answer, for a folder the connection is listed in, as a Personal Workspace too. When the deployment is created under that same workspace (`--parent-folder-path` is the workspace), link it. Otherwise ask the user before you link. This holds on a first `deploy run`, and for a link meant to get past `[CNS1072] You will need to authenticate this connection` at activation (`PendingResources`).

In the question, name the connection, the workspace and the deployment's folder, say which jobs will fail, and offer:

| Option | How |
|---|---|
| Sign in a connection in the deployment's folder | Leave the resource unlinked (`deploy config unlink` if an earlier attempt linked it). The deploy creates the connection there and stops at `NeedsSetupToActivate` with `[CNS1072]`. The user signs it in through Orchestrator's Setup activation, or with `uip is connections edit <CONNECTION_ID>`, then `uip solution deploy upgrade <DEPLOYMENT_KEY> --version <DEPLOYED_VERSION>` and `uip solution deploy activate <DEPLOYMENT_NAME>` |
| Link a connection in a shared folder | `uip solution deploy config link <CONFIG_FILE> <RESOURCE_NAME> --name "<CONNECTION_NAME>" --folder-path "<SHARED_FOLDER_PATH>"`, when one the robot can use already exists there |
| Deploy into the workspace instead | `deploy run … --parent-folder-path "<WORKSPACE_PATH>"`: the deployment, its jobs and the connection share the workspace |
| Keep the workspace link | Only when the user confirms that every job of the deployment will run as them. Say that a robot account, a serverless robot or another user will get the errors above |

### Unlink a Resource

Remove the link so the resource is provisioned fresh in the deployment folder:

```bash
uip solution deploy config unlink config.json MyQueue
```

Effect on the file: deletes the `linkToResource` field. The unlink command requires a `linkToResource` to already exist — to start from a default-install config, simply leave (or never add) the field.

### Editing the Config File Directly

Every change the CLI makes is a small edit to the JSON, and the file isn't restricted to the fields `set` / `link` / `unlink` know about. Any property under `configuration`, any cross-reference (e.g. `storageBucketReference.key`), or any new top-level resource entry can be edited or added by hand when the built-in commands don't cover the case. Validate by running `deploy run --config-file <path>` — the deploy fails fast if a referenced resource doesn't exist.

### Deploy with Configuration

Pass the customized config file to `deploy run`:

```bash
uip solution deploy run -n "InvoiceAutomation-Prod" \
  --package-name "MySolution" --package-version "2.0.0" \
  --folder-name "ProdFolder" --parent-folder-path "Production" \
  --config-file config.json --output json
```

Without `--config-file`, the deployment uses package defaults. With `--config-file`, every resource is provisioned exactly as the file describes — fresh-install for any entry without `linkToResource`, bound for any entry with one.

Re-running under an existing `--name` updates that deployment in place. A link there to a resource the deployment already installed keeps the installed copy in its folder, unless the link sets `--delete-installed-copy` (see [Link to an Existing Orchestrator Resource](#link-to-an-existing-orchestrator-resource)). Unlinking a queue or bucket that no other folder uses deletes it, so the deploy stops for consent (`--acknowledge-permanent-deletion`). Older servers stop for consent on a link that deletes an installed copy instead, and refuse a link that keeps one. See [When a deploy would permanently delete resources](#when-a-deploy-would-permanently-delete-resources).

---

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

This job expects the repo to commit a frozen `.uipath/config.json`, so every run uses the same CLI and tools. Make the freeze once on a dev machine, inside the repo: `npm install -g @uipath/cli@<CLI_VERSION>`; if the repo has no `.uipath/config.json` yet, create an empty one (`mkdir -p .uipath && touch .uipath/config.json`) so the freeze goes to the repo and not to your home config; then install only the tools the job needs with `UIPATH_CLI_DISABLE_VERSION_SYNC=1 uip tools install <TOOL>` (here `solution`, plus the tool of each project type in the solution) and run `uip config freeze`; then commit `.uipath/config.json`. `uip config freeze --all` also works, but it pins every tool, and `uip update` then installs all of them on every run. Read the file before you commit it: everything in it goes into the repo. In a frozen repo, do **not** install the newest CLI (`npm install -g @uipath/cli` or `@latest`; `npm`'s `latest` tag for `@uipath/cli` can be a dev build): it is off the CLI pin, and every command except `uip update`, `uip config`, `uip tools list`, help and `uip --version` is refused until the CLI is back on its pin. Do not run `uip update --force` to get past a refusal: it updates past the freeze and rewrites the pins in `.uipath/config.json`. `uip update` installs no skills on a runner that has none, and this job needs none. One runner holds one freeze at a time: on a self-hosted runner, two jobs with other pins move the same global install. For details, run `uip config freeze --help` and `uip update --help`.

With no freeze in the repo, replace the three steps after checkout with one step: `npm install -g @uipath/cli@<CLI_VERSION>`, an exact version you chose.

---

## Environment Promotion

Pack once, then publish and deploy to each environment in sequence:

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

---

## Version Bumping

Always increment the version when republishing (patch for fixes, minor for features, major for breaking changes). The solution feed rejects duplicate name+version pairs.

**Publish 409 means the version is taken.** Publish the same package under a new version:

```bash
uip solution publish <PACKAGE_ZIP> --package-version <NEW_VERSION> --output json
```

`--package-version` rewrites the version inside a packed `.zip`. With the solution source at hand, you can instead pack again with `--version <NEW_VERSION>` and publish that package. Never delete the published version to reuse its number: deployments made from it depend on it ([Delete a Package Version](activate-and-manage.md#step-6-delete-a-package-version)).

---

## Variations and Gotchas

### `publish` vs `upload`

These are different commands with different destinations:

| Command | Destination | Purpose |
|---------|-------------|---------|
| `solution publish` | Solution feed | For deployment via `deploy run` |
| `solution upload` | Studio Web | For browser-based editing |

### `deploy run` Always Creates a New Folder

`--folder-name` specifies a folder to **create**, not an existing folder to deploy into. Use `--parent-folder-path` to set the parent folder where the new folder is created.

**Re-running with a name that is already taken does not fail and does not reuse the folder** — Orchestrator collision-renames the new one (`MySolution` → `MySolution 1`) and the deployment lands there. Repeated deploys therefore accumulate `MySolution 1`, `MySolution 2`, …

The CLI resolves the real folder and says so when it differs from what you asked for:

```json
{
  "FolderName": "MySolution 4",
  "FolderPath": "MySolution 4",
  "RequestedFolderName": "MySolution",
  "FolderNote": "Requested folder 'MySolution' already existed, so Orchestrator created 'MySolution 4' instead. ..."
}
```

`RequestedFolderName` and `FolderNote` appear **only** on a rename, so their presence is the signal to check. Always provision against `Data.FolderPath`, never against the name you passed.

**There is no way to deploy into a pre-existing folder.** The install API takes `solutionRootFolderName` — a name, not a folder key — so the target cannot be addressed. This matters when the folder you want already holds hand-provisioned assets, an IXP folder-deployment, or an assigned robot: the deployment will land somewhere else and runtime resolution then fails on the missing resources.

Two ways around it:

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

On `deploy run`, `--parent-folder-path` is the **parent** folder, not the deployment folder itself. The deployment folder is `--folder-name`, created inside `--parent-folder-path`. To produce a nested layout like `Shared/Nica/Solution`, pre-create `Shared/Nica` (or use a previous deploy to make it) and pass `--parent-folder-path "Shared/Nica" --folder-name "Solution"`.

### Config `link` Connects to Existing Resources

`config link` does not copy or move a resource. It writes a `linkToResource` directive that points the deployment at an existing Orchestrator/Apps resource instead of creating a new one. The linked resource must already exist in the specified folder when `deploy run` executes. When the file is passed to `deploy run --config-file` for an existing deployment, linking a resource the deployment already installed keeps that copy in its folder, unless the link carries `--delete-installed-copy` (see [Link to an Existing Orchestrator Resource](#link-to-an-existing-orchestrator-resource)). Older servers cannot keep the copy, see [When a deploy would permanently delete resources](#when-a-deploy-would-permanently-delete-resources).

### Cross-Resource References Don't Auto-Update

Some resources reference others through `configuration` fields (an index's `storageBucketReference.key` pointing at a bucket, a process's `retentionBucketRef`, etc.). `link` / `unlink` only touch the targeted resource — they do not rewrite cross-references on its dependents. When you change link state for a resource that other entries point at, open the config file and align the cross-reference fields by hand.

### Config `set --all` is Limited

The `--all` flag on `config set` only works with `conflictFixingAction`. It cannot be used to set arbitrary properties across all resources.

### `deploy list` Folder Filtering

`--folder-path` / `--folder-key` filter server-side on the folder the deployment was installed into: full path, no subfolders, and not the row's own `FolderKey`. An empty result usually means a short path, a subfolder, or the wrong key — see [Step 6](#step-6-list-deployments).

### Triggers Deploy Disabled

`deploy config get` writes an Integration Service event trigger with `enabled: false`, so `deploy run` creates it switched off. Check `enabled` on each trigger in the config, and turn it on before the deploy (or enable it in Orchestrator afterwards):

```bash
uip solution deploy config set config.json "<trigger-name>" enabled true
```

A trigger left off never fires, and nothing reports it as a failure.

### Units Mismatch

`--poll-interval` is in **milliseconds** (default 5000ms = 5s). `--timeout` is in **seconds** (default 360s = 6min). Do not confuse the two.

---

## Related

- [develop-solution.md](develop-solution.md) -- Create and structure a solution from scratch
- [scenarios.md](scenarios.md) -- Recipes for same-name resources, cross-refs, shared cloud entities, virtual assets at deploy
- [activate-and-manage.md](activate-and-manage.md) -- Activate deployments, uninstall, manage packages
