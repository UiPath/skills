<<<<<<< preview
# Develop a Solution

Create a solution, add automation projects, and sync resource declarations.

> For full option details on any command, use `--help` (e.g., `uip solution projects add --help`).

## When to Use

- Starting a new multi-project automation from scratch
- Organizing existing projects into a single deployable unit
- Managing resource declarations across projects before packing

## Prerequisites

- Authenticated — verify with `uip login status` (required for remote resource lookup during `resources refresh` and for `upload`); if not logged in, ask the user to run `uip login` (interactive browser flow)
- Projects to add must contain `project.uiproj` or `project.json`

## Flow

```mermaid
graph LR
    A[solution init] --> B[project add / import]
    B --> C[resource refresh]
    C --> D[resource list]
    D --> G[resource get]
    D --> H[resource add / remove / edit]
    D --> E[upload]
    B --> F[project remove]
```

`refresh` does bulk reconciliation from `bindings_v2.json`. `add`, `remove`, and `edit` are the atomic, single-resource siblings — use them when you're mutating one resource at a time (a coding agent making a single change, scripted CI step, etc.) and don't want to re-scan the whole solution. `add` is idempotent (a re-run returns `Status: "Unchanged"`); `remove` fails cleanly with `Resource not found in solution` if the key is already gone; `edit` is the only command that mutates an existing resource — `refresh` never overwrites. `edit` takes the new values either from you (`--patch`) or from the cloud definition the resource was imported from (`--source remote`).

---

<!--skill-flavor:step-create-solution:start-->
## Step 1: Create a New Solution

```bash
uip solution init "InvoiceAutomation" --output json
```

Creates `InvoiceAutomation/InvoiceAutomation.uipx`. All projects must live inside this directory (or be imported into it).

> If the target folder already exists and is empty, `solution init` drops the `.uipx` inside without nesting or erroring. No need to pre-delete an empty target.

> If the target folder already holds a `.uipx`, the solution exists: do not run `solution init`. It reports success but overwrites the manifest with a new `SolutionId` and an empty `Projects` list. Add projects to the existing solution instead.
<!--skill-flavor:step-create-solution:end-->

## Step 2: Add Existing Projects

> **Prerequisite for Coded Function and Coded Agent projects:** before running `uip solution projects add`, run `uip function init` (Python Coded Functions) or `uip codedagent init` (LangGraph/LlamaIndex/OpenAI Agents) inside the project directory to generate `entry-points.json`. JS/TS Coded Functions have no `init` — their `uipath.json` functions map is the registration marker (`entry-points.json` is generated at pack). Registration without these creates an incomplete solution entry.

<!--skill-flavor:create-project-from-root:start-->
To create a Coded Function or Coded Agent project from the solution root, run `uip function new <NAME> -l py` or `uip codedagent new <NAME>` there — from a directory holding a `.uipx` both create `<NAME>/` — then `cd <NAME>` for `init`; a coded agent's `new` additionally needs its framework package in the active venv first (see `uipath-agents`).
<!--skill-flavor:create-project-from-root:end-->

Register a project that already lives inside the solution directory. An RPA project `uip rpa init` creates there is registered by its creation, unless `--skip-solution-registration` kept it out.

```bash
uip solution projects add ./InvoiceAutomation/Processor --output json

# With explicit solution file
uip solution projects add ./InvoiceAutomation/Reporter ./InvoiceAutomation/InvoiceAutomation.uipx --output json
```

The `.uipx` is auto-discovered by walking up from the project path if not specified. `Type` is auto-detected from `project.uiproj` / `project.json` — do not pass it.

A library is not a solution project: `projects add` refuses one with `A library cannot be a project inside a solution`. Pack and publish it on its own (`uip rpa pack`, then `uip rpa publish <NUPKG_PATH>`, which sends a library to the tenant Libraries feed), and the projects that use it take it as a NuGet dependency. To make the published library part of the solution, add it as a resource: `uip solution resources add --source remote --kind Library --name <LIBRARY_NAME> --output json`.

`add` is transactional: on success, both the `.uipx` entry and the matching `resources/solution_folder/{package,process}/<name>.json` files are created together; on failure, nothing is mutated.

**`Data.ResourcesPending: true` means the project is registered but its resources are not created yet.** Some project types (a coded app, for example) pick their resource template from a file only their own tool can read. `projects add` and `projects import` then register the project, warn, and name the tool to install. The resources arrive at the next `resources refresh`, `pack` or `upload`. For a coded app, run `uip tools install codedapp` first.

## Step 3: Import External Projects

Copy a project from outside the solution tree into the solution directory and register it.

```bash
uip solution projects import /path/to/ExternalProject --output json
```

Unlike `add`, `import` copies source files into the solution directory first, then registers the copy.

> **Three names can diverge after `import`.** The destination folder name is the basename of the source path. The `ProjectRelativePath` in `.uipx` matches the folder. The auto-generated package resource name is taken from the project metadata (e.g., `pyproject.toml [project].name` for Python coded agents) — which may differ from the folder. Rename the source directory to the intended project name **before** importing, or trace the relationship via the `projectKey` UUID inside the resource files.

## Step 4: Remove a Project

Unregister a project from the `.uipx` manifest and delete its package and process resource files under `resources/solution_folder/`. The project folder stays on disk; delete it yourself to remove the project entirely. Re-adding the same folder later works, but gives the project a new `Id` and new resource keys.

```bash
uip solution projects remove ./InvoiceAutomation/OldProject --output json
```

## Step 5: List Projects

Enumerate the projects registered in the local `.uipx` manifest. Reads only on-disk metadata — no backend call, so safe to use offline or in CI checks.

When the user asks to show or list registered projects, run this command. Reading the `.uipx` directly is useful as a follow-up verification step, but it is not a replacement for the CLI list surface.

```bash
# from inside the solution dir
uip solution projects list --output json

# or with an explicit solution folder
uip solution projects list --solution-folder ./InvoiceAutomation --output json
```

`Name` is read from each project's `project.uiproj`, falling back to the directory basename if the manifest is missing or unreadable. Empty solutions return `Data: []`.

## Step 6: List Resources

Show resources declared in the solution, available in Orchestrator, or both. Pass `--kind` to narrow to one resource kind. Run from inside the solution directory (default), or pass `--solution-folder <path>` to target another location.

```bash
# from inside the solution dir
uip solution resources list --kind Queue --output json
uip solution resources list --kind Process --source local --output json
uip solution resources list --kind Queue --search "Invoice" --output json

# explicit folder
uip solution resources list --kind App --solution-folder ./InvoiceAutomation --output json
```

| Option | Values | Default |
|--------|--------|---------|
| `--solution-folder <path>` | Path to solution root | Current working directory |
| `--kind <kind>` | `Queue`, `Asset`, `Bucket`, `Process`, `Connection`, `App`, `Index`, `Trigger`, `Entity`, `ChoiceSet` (any RCS kind) | All kinds |
| `--search <term>` | Name substring match | No filter |
| `--source <source>` | `all`, `local`, `remote` | `all` |
| `--login-validity <minutes>` | Minimum minutes left on token before refresh | `10` |

## Step 7: Refresh Resources

Re-scan all projects and sync resource declarations from their `bindings_v2.json` files. Refresh is the only way to reconcile a solution's local artefacts with cloud entities — run it after adding/importing projects or after editing `bindings_v2.json` to see what it imports and creates. `pack` and `upload` run the same sync before they bundle, so neither needs a refresh first.

```bash
# from inside the solution dir
uip solution resources refresh --output json

# explicit folder
uip solution resources refresh --solution-folder ./InvoiceAutomation --output json
```

| Field | Meaning |
|-------|---------|
| `Created` | New local skeletons created (resource didn't exist in cloud) |
| `Imported` | Cloud resources imported into the solution (artefact files written + linked) |
| `Skipped` | Resources already tracked in the solution |
| `Warnings` | Bindings that couldn't be resolved (logged for follow-up) |

Refresh pulls in any choice set a Data Fabric `Entity` references automatically as a dependency of the entity — don't add it separately.

Refresh declares only what a binding names. An asset whose name a workflow reads from configuration at run time (a key in a REFramework config file) has no binding, so refresh never declares it; import it with `uip solution resources add --source remote --kind Asset --name <ASSET_NAME> --folder-path <FOLDER_PATH> --output json` ([Step 9](#step-9-add-a-resource-atomically)).

### What `refresh` actually does

> **`Result: Success` does not mean every binding was synced.** A `bindings_v2.json` that is not valid JSON fails the refresh (`Invalid bindings file … not valid JSON`). But a row with an unknown or missing `resource` kind is skipped with only a `[WARN] Skipping unsupported binding type` line on stderr, and a row with no `name` is skipped with no line at all; `Data.Warnings` stays empty and `pack` / `upload` pass (UiPath/cli#6873). A binding whose name matches resources in several folders, none in the binding's folder, is logged `Marking unresolved` on stderr and then created as a new local resource (`Created: 1`), again with empty `Warnings` (UiPath/cli#6874). Capture stderr and read its `[WARN]` lines, and treat a count lower than the bindings on disk as a refresh failure.

Steps performed during refresh:

1. **Discover bindings** — reads `bindings_v2.json` at each project's root (solution root copy is also read for agent projects).

   `uip rpa build` writes an RPA project's root `bindings_v2.json`. Without a build since the last workflow change, refresh reads old bindings or none: build each RPA project, then refresh.
2. **Discover cloud GUIDs** — for agent projects, supplements bindings with `<project>/resources/<X>/resource.json` files. These carry a `referenceKey` (GUID) for tools/escalations/contexts that the agent depends on; the GUID is the unambiguous cloud identity (binding names alone aren't unique across folders).
3. **Reconcile in-solution projects (`.uipx`)** — generates project artefact files (`process/<type>/`, `package/`) from SDK templates. Internal to the solution; no debug overwrite written.
4. **Sync external references** — for each cloud resource the solution depends on, calls Orchestrator/Apps APIs and writes:
   - The artefact files under `resources/solution_folder/<kind>/...`
   - A user-scoped debug overwrite at `userProfile/<userId>/debug_overwrites.json` linking the local skeleton to the cloud entity (key + folder + FQN). Studio Web's runtime needs the FQN populated to resolve "configured folder" lookups.

### A Flow's bindings come from its `.flow`

A Flow project declares its bindings in its `.flow` file, including bindings used only by subflow nodes. `uip maestro flow nodes create` / `delete` / `configure` also keep a derived `bindings_v2.json` beside the `.flow`, but `resources refresh`, `pack` and `upload` **ignore that file, even after a hand edit**. To change what a Flow binds, edit the `.flow` or run `uip maestro flow nodes configure`.

- The `.flow` and every `$ref` chunk it pulls in must resolve inside the Flow's project folder (symlinks included). An outside source or chunk: refresh warns and adds no bindings; pack and upload stop. Move shared chunks into the project.
- An unreadable `.flow` never falls back to an older binding file: refresh warns, pack and upload stop. Fix the named `.flow`, then retry.
- A Flow project with no `.flow` may author `bindings_v2.json` instead; refresh reads it.

### Refresh never removes a resource

Delete the task or node that bound a process or app and its declaration stays in the solution, and deploy still provisions it. When every project's bindings were read, `refresh`, `pack` and `upload` warn about each process or app no binding names and no other resource depends on:

```
process "<name>" is declared in the solution but no project binds it, and deploy still provisions it. If nothing needs it, remove it: uip solution resources remove <key>
```

(`Data.Warnings` for refresh; stderr for all three.) Nothing is deleted for you. Run `uip solution resources remove <key> --output json` when the resource is no longer needed. A project's own resources and other kinds (queues, assets, …) are not checked.

### A failed Resource Catalog lookup is not a "not found"

`resources refresh`, `pack`, `upload`, `projects add` and `projects import` look each binding up in the Resource Catalog. When the lookup fails — 401/403, the catalog unreachable or throttling, or (on `pack`) no login — **nothing is created for the binding**: a local stub would deploy as a new, empty resource instead of the cloud one. A binding the solution already holds keeps its resource.

| Command | On a failed lookup |
|---|---|
| `resources refresh` | Exits `0`; what it could not check is in `Data.Warnings` |
| `projects add` / `import` | Logs a warning |
| `pack`, `upload` | Fail when a binding the solution does **not** hold could not be resolved: `permission_denied` (`RetryWillNotFix`) for a refused login; `server_error` / `rate_limited` (`RetryLater`) for an outage or throttling; `authentication_required` with no login (`pack` only) |

Read refresh's `Data.Warnings` before trusting a `Result: Success`. A case role is provisioned from the project's own files and never looked up, so a solution whose only unresolved bindings are case roles packs with no login.

**CI on an external app:** the catalog may refuse the app's login. Run `uip solution resources refresh --output json` under a user login, commit the solution's `resources/` folder, and let the pipeline's `pack` use them as they are.

### App resources

When an agent's escalation channel (`channels[].properties.resourceKey`) points to an Action Center App, refresh imports four artefact files:

```
resources/solution_folder/app/<subType>/<AppName>.json
resources/solution_folder/appVersion/<AppVersionTitle>.json
resources/solution_folder/package/<AppVersionTitle>.json
resources/solution_folder/process/webApp/<AppName>.json
```

Plus debug overwrites for the App and its codeBehindProcess. The App's `spec.version` must match the cloud Apps service `semVersion` (current published) — otherwise Studio Web's Health Analyzer flags "App is no longer available".

### Folder disambiguation

When a name (e.g. `orders` queue) exists in multiple cloud folders, refresh prefers the folder declared in the binding's `folderPath`. Without a folder hint and multiple matches, refresh marks the binding unresolved and emits a warning rather than picking one silently.

The placeholder `solution_folder` (and `.`) in a binding's folder field means "no folder" / tenant scope — they're not real cloud folders.

### Repointing a connection leaves the old resource behind

Repointing a connector activity to a *different* connection (a different connection GUID) does **not** update the existing connection resource in place. Refresh is import-only, so it imports the new connection as a new resource and leaves the old one alone. Because both carry the same connection display name, the newcomer gets suffixed:

```
resources/solution_folder/connection/<connector>/<name>.json      # old GUID — now unreferenced
resources/solution_folder/connection/<connector>/<name>_1.json    # new GUID
```

`bindings_v2.json` cleanly references only the new GUID, but both resources stay in `resources list` and in `userProfile/<uid>/debug_overwrites.json`, and every subsequent refresh reports `Imported: 1` for the new one.

**Clean it up yourself** — refresh will not, by design:

```bash
# find the key of the resource for the old connection
uip solution resources list --output json

uip solution resources remove <old-resource-key> --solution-folder <dir> --output json
```

This is intentional. Refresh never removes resources, so it cannot silently drop something you added on purpose. The trade-off is that a repoint needs one manual `remove`.

> A connection can be `Enabled` and pingable and still not be importable: the Resource Catalog is indexed per folder, so `refresh` may warn `Connection <guid> not found in Resource Catalog in the required folder "<folder>"` and import nothing. Membership in `uip is connections list` does not guarantee a connection is refresh-resolvable from a given `folderPath`.

> For single-resource mutations that don't need a full project scan, see [Step 9: Add a Resource Atomically](#step-9-add-a-resource-atomically), [Step 10: Remove a Resource](#step-10-remove-a-resource), and [Step 11: Edit a Resource](#step-11-edit-a-resource). `refresh` and these solve different problems — `refresh` reconciles every binding in every project (and **never overwrites** a resource already in the solution); `add`/`remove`/`edit` operate on one resource at a time. To change an existing resource's spec, `edit` is the only path — `refresh` won't. That includes picking up a change made **in the cloud** after the import: see [Step 11a](#step-11a-pull-a-changed-cloud-definition---source-remote).

## Step 8: Get a Single Resource Configuration

Fetch the full configuration (`spec`, `apiVersion`, `isOverridable`, `resourceOverwrite`) for a specific resource by key. Useful when you need the resolved server state for a binding — e.g., constructing a deploy override, resolving an entry-point ID, inspecting a connection's authentication mode.

```bash
# from inside the solution dir
uip solution resources get <resource-key> --output json

# explicit folder + transitive deps
uip solution resources get <resource-key> --solution-folder ./InvoiceAutomation --include-dependencies --output json
```

| Option | Purpose |
|--------|---------|
| `--solution-folder <path>` | Solution root (default cwd) |
| `--include-dependencies` | Return the resource **plus** every dependency configuration in one shot |
| `--login-validity <minutes>` | Minimum minutes left on token before refresh (default `10`) |

### How resolution works

`get` accepts any key from `solution resources list` — local or remote — and dispatches accordingly:

1. **Local first** — calls SDK `getConfigurationAsync(key)`, which reads `resources/solution_folder/**/<resource>.json` and returns the design-time spec (plus any debug overwrite). This is what's bundled at pack time. Output is a subset of the cloud spec — good enough for most planning work.
2. **Fallback to RCS + FPS** — if the key isn't in the local solution, the CLI scans the resource catalog (`searchFolderEntities`) for it. On match, it builds a `ResourceReferenceModel` and calls the SDK's `IImportResourceHelper.exportResourceAsync` (the same workhorse `refresh` uses). The returned `ResourceDefinition` is mapped to the same `ResourceConfiguration` shape, so callers get a uniform output regardless of source.
3. **No match anywhere** → exits with `Failure` and `Resource '<key>' was not found in the solution or in the resource catalog`.

### Local vs remote spec — they're not identical

The local file is what `refresh` (and `solution projects add`) wrote to disk: a declarative subset of the cloud entity. The remote (FPS) spec includes server-resolved fields the local can't have:

| Field | Local | Remote (FPS) |
|-------|-------|--------------|
| `name`, `package`, basic metadata | ✅ | ✅ |
| `apiVersion` | ✅ | ✅ |
| `entryPointUniqueId` / `entryPoints` | ❌ usually `null` | ✅ assigned by the server at deploy |
| `inputArgumentsSchemaV2` / `outputArgumentsSchemaV2` | ❌ | ✅ |
| `agentMemory`, `targetRuntime`, `environmentVariables` | ❌ | ✅ runtime defaults |

If you need the full server spec for a resource that's already in the solution (e.g., for a deploy override), `--include-dependencies` paired with manual inspection of the dependency graph is one option; the cleaner path is `resources edit <key> --source remote --force`, which pulls the current cloud definition in place ([Step 11a](#step-11a-pull-a-changed-cloud-definition---source-remote)). Deleting the local file and re-running `refresh` also works but discards every local edit rather than the ones you were shown.

### Why `solution resources list` and `get` aren't symmetric

`list --source remote` returns entities from RCS that are **visible to your user** — including ones not bound to this solution. `get` is solution-context-aware: it considers anything in your `.uipx`'s solution_folder as "local", and falls back to RCS for everything else. A key shown by `list --source remote` that isn't bound to the solution will resolve via the FPS fallback.

## Step 9: Add a Resource Atomically

Add a single resource to the solution without touching `bindings_v2.json` or re-scanning every project. Two modes:

- `--source local` — create a *virtual stub*: a local-only resource record under `resources/solution_folder/<kind>/<name>.json` with no Orchestrator counterpart, to be provisioned at deploy time. Useful for new queues / assets / buckets that ship with the solution, and for a connection authenticated after deployment ([Virtualizable vs non-virtualizable](#virtualizable-vs-non-virtualizable-resources)).
- `--source remote` — import an existing Orchestrator resource into the solution via RCS lookup.

`--source` is required, no default — pick the path explicitly. The command is idempotent: a second identical call returns `Status: "Unchanged"` instead of mutating, both on the local path (matched on `(kind, name, folder)`, suffix-aware so `name_<N>` siblings re-match) and the remote path (matched on resource key, case-insensitive).

```bash
# Create a local virtual queue (no auth required)
uip solution resources add --source local --kind Queue --name InvoiceQueue --output json

# Local asset with explicit subtype
uip solution resources add --source local --kind Asset --name ApiKey --type Text --output json

# Import an existing remote queue (folder disambiguates same-name resources)
uip solution resources add --source remote --kind Queue --name InvoiceQueue --folder-path Sales/CRM --output json

# Import a Data Fabric entity created in Orchestrator's Shared folder via `uip df entities create`
uip solution resources add --source remote --kind Entity --name Customer --folder-path Shared --output json

# Import the choice set referenced by that entity's CHOICE_SET_SINGLE field
uip solution resources add --source remote --kind ChoiceSet --name CustomerStatus --folder-path Shared --output json

# Skip RCS lookup if you already know the cloud key
uip solution resources add --source remote --kind Queue --name InvoiceQueue \
    --cloud-key 8f3a1b2c-1234-4abc-9def-0123456789ab --output json
```

| Option | Values | Default |
|--------|--------|---------|
| `--source <source>` | `local`, `remote` | **required** |
| `--kind <kind>` | Any kind RCS indexes (e.g. Queue, Asset, Bucket, Process, Connection, App, Index, Trigger, Entity, ChoiceSet). Case-insensitive lookup; trimmed and lowerFirstChar-applied before persistence | **required** |
| `--name <name>` | Resource name (max 256 chars; path separators, control chars, and `: * ? " < > |` are rejected). Per-kind Orchestrator limits are stricter — queues cap at 50. Optional with `--cloud-key`, which takes the cloud name; if passed there it must match that name (case-insensitive), or the add fails with `invalid_argument` naming the real one | **required**, except with `--cloud-key` |
| `--type <type>` | Resource subtype, case-insensitive (asset: `Text`/`Integer`/`Bool`/`Credential`/`Secret` or `stringAsset`/`integerAsset`/`booleanAsset`/`credentialAsset`/`secretAsset`; connection: connector type). Refused for a kind with no subtypes (Queue) and for a subtype the kind lacks (`Instructions` lists the valid ones). `--type ""` is refused for every kind — omit the option instead. On `--source remote` it must match the resource's own type: it only narrows same-name matches and never changes what is imported; omitted, the type comes from the match | None |
| `--folder-path <path>` | Orchestrator folder for remote lookup. **Not valid with `--source local`** — virtual stubs live under the solution folder | None |
| `--cloud-key <guid>` | Skip RCS search, import this exact resource key. Only valid with `--source remote`; must be a GUID | None |
| `--solution-folder <path>` | Path to solution root (must directly contain a `.uipx`) | Current working directory |
| `--login-validity <minutes>` | Minimum minutes left on token before refresh. Only used on `--source remote`; `--source local` is offline | `10` |

### Output

```json
{
  "Result": "Success",
  "Code": "ResourceAdded",
  "Data": {
    "Key": "8f3a1b2c-...",
    "Kind": "queue",
    "Type": null,
    "Name": "InvoiceQueue",
    "Folder": "solution_folder",
    "FolderKey": "5c2d61f4-...",
    "Source": "local",
    "Status": "Added"
  }
}
```

`Status` is `"Added"` (newly created), `"Unchanged"` (the resource is already in the solution) or `"Updated"` (a remote import of a new resource that also changed resources already in the solution: their dependency links, or hidden resources). `add` never re-imports a resource already in the solution, even when its cloud definition changed: pull that change with [Step 11a](#step-11a-pull-a-changed-cloud-definition---source-remote). For local stubs `Folder` is always `solution_folder` and `Source` is `"local"`; for remote imports, the resource lands locally under `solution_folder` regardless of which cloud folder it came from (debug overwrites carry the cloud-folder context for deploy).

A local stub starts from the kind's defaults: a queue has automatic retry on, `maxNumberOfRetries: 1` and `enforceUniqueReference: false`; an asset has an empty value, which deploy refuses until a value is set or an existing asset linked ([Local virtual asset § What happens at deploy](scenarios/virtual-resource.md#what-happens-at-deploy)). When the design needs other values, set them with [`resources edit`](#step-11-edit-a-resource) right after `add`.

### `--source local` does not check the kind

Only queues, assets, buckets and connections can be virtual (created by the deploy); a connection is created as its `authenticationType` says ([Virtualizable vs non-virtualizable](#virtualizable-vs-non-virtualizable-resources)). Processes, apps, indexes and entities must already exist. `resources add --source local` does **not** enforce this: it prints `Result: Success` and writes a stub for any kind, and the deploy fails later. Catch it early:

- Refresh does not check a stub `add --source local` wrote: it skips one that covers a binding, and an unbound process or app gets only the unused-declaration warning. Its `Link it before deploy: uip solution deploy config link <file> "<name>" --name <existing-name>` warning comes only for a stub refresh mints itself from a binding the Resource Catalog lacks: link that resource at deploy with `deploy config link` ([Link to an Existing Orchestrator Resource](pack-and-deploy.md#link-to-an-existing-orchestrator-resource)), or import it with `--source remote`. A connection never gets that warning: a declared connection gets `Connection <key> not found in Resource Catalog`, expected until the deploy creates it.
- A local connection's stub needs an `authenticationType`, a `connectorKey` and a `pollingInterval` before deploy accepts it; a stub from an older CLI lacks them, and the rule for spotting and patching one is in [Virtualizable vs non-virtualizable](#virtualizable-vs-non-virtualizable-resources).
- For a kind Orchestrator owns, confirm the target exists first: `uip solution resources list --source remote --kind <kind> --output json`.

Adding a name that already exists locally with a different `--type` fails; it does not return the existing resource.

### Coded projects (TypeScript or Python SDK)

A coded app or coded agent reaches a solution resource only when it is also declared in the project's `uipath_resources.ts` / `uipath_resources.py`; pack and push derive `bindings_v2.json` from that file.
<!--skill-flavor:coded-project-declarations:start-->
Run `uip <codedapp|function|codedagent> resources add <NAME> --kind <asset|bucket|queue|process|entity|connection> [--folder-path <FOLDER_PATH> | --skip-verify] --output json` (the tool that owns the project) from the folder holding `package.json` / `pyproject.toml`, or pass `--project-path <PROJECT_DIR>`. It writes the declaration and adds the resource to the solution, together with the resources it depends on; `--skip-verify` skips the tenant lookup for a resource the solution creates. A declaration written by hand works too: `uip solution pack` and `uip solution upload` add every declared resource the solution does not list yet. Both need `uip` 1.207.0 or newer. `uip solution resources add` alone leaves the code without a binding.
<!--skill-flavor:coded-project-declarations:end-->

### Data Fabric kinds

**Folder-scoped `Entity` / `ChoiceSet`** — standard solution-resource flow. Create with `uip df entities create --folder-key <key>` (or `uip df choice-sets create`), then `uip solution resources add --source remote --kind Entity --name <name> --folder-path <folder>`. Pack, publish, deploy, upgrade all work like any other resource. A repeated import returns `Unchanged`; it never overwrites. To pull a changed cloud definition, see [Step 11a](#step-11a-pull-a-changed-cloud-definition---source-remote).

**A federated entity's connection:** `uip solution resources add --source remote --kind Connection --name <CONNECTION> --folder-path <FOLDER>`, where `<FOLDER>` holds the connection.

**Tenant-scoped `Entity` / `ChoiceSet`** (created without `--folder-key`) — NOT a solution resource. Reference the entity from the workflow via a DataService activity; the referencing runtime resolves it. Flow (Maestro `.flow`) and API workflows (`process:api`) use the DataService connector activity and are fully CLI-packable end-to-end (no special bundle in the nupkg).
<!--skill-flavor:tenant-df-rpa:start-->
RPA (XAML) workflows use strongly-typed DataService activities: install the entities into the project (`uip rpa data-fabric-entities install --add "<ENTITY_NAME>" --project-dir "<PROJECT_DIR>" --output json`), and `uip solution pack` packs their generated types into the project's package; the deployed process reads the tenant entity.
<!--skill-flavor:tenant-df-rpa:end-->
In all cases, do not run `uip solution resources add` for tenant-scoped DF, and **the destination tenant must already have the same entity at tenant scope with matching schema** (name + fields + SQL types) — the solution does NOT provision it.

> **Do not hand-write `configurations/default/configuration.json`.** `uip df entities get` returns `fieldDataType`-shaped fields — pack and publish succeed silently; upgrade fails with per-field `EntityConflict`. Only `uip solution resources add --source remote` writes the shape the deploy validator accepts.

### Ambiguous remote match

When `--source remote` is given without `--cloud-key` and the RCS search returns multiple resources with the same `(kind, name)`, `add` does **not** guess — it emits a structured error listing every candidate (with its folder, subtype, and key) inline so an agent can re-call without a separate `resources list`:

```json
{
  "Result": "Failure",
  "Message": "Ambiguous match: 2 remote resources matching kind=connection name=orders@example.com",
  "Instructions": "Candidates (disambiguate with --cloud-key <key>; --folder-path only helps when they are in different folders):\n  - Folder=Shared  Type=uipath-google-gmail  Key=8f3a1b2c-...\n  - Folder=Shared  Type=uipath-google-drive  Key=21a07d4e-..."
}
```

Two cases produce this:

- **Same name across different folders** — resolve with `--folder-path <one-of-the-candidates>` *or* `--cloud-key <one-of-the-keys>`.
- **Same name *and* folder, different subtype** (e.g. a `uipath-google-gmail` and a `uipath-google-drive` connection both named `orders@example.com` in the same folder). `--folder-path` can't separate these — only `--cloud-key` will. The `Type` column in each candidate tells them apart.

### `--cloud-key` that can't be resolved

`--cloud-key` skips the name search and looks the resource up by key to recover its source folder (the folder context is required — without it the deploy-time FPS export of connection/app resources fails). If the key resolves to nothing — wrong key, a resource not visible to your user, or (when `--folder-path` is also given) a resource that isn't in that folder — `add` fails clearly instead of importing a folderless resource:

```json
{
  "Result": "Failure",
  "Message": "No remote resource found with key 8f3a1b2c-... in folder \"Sales/CRM\"",
  "Instructions": "Verify the key via 'uip solution resources list --source remote' (and that --folder-path, if given, matches the resource's folder)."
}
```

Distinguish this from a **transient lookup failure**: if the Orchestrator search itself errors (RCS/API outage), `add` reports a separate `"Failed to look up the resource in Orchestrator by key"` instead of the not-found message above. Treat that one as retry-able; treat `"No remote resource found with key …"` as a key/folder to fix.

An *already-imported* key is not an error — the idempotency check runs first, so re-adding it returns `Status: "Unchanged"`. On a successful by-key import the resource's subtype is taken from the match automatically (same as the name-search path); a `--type` passed there must match it.

### How it relates to `refresh`

| Mechanism | When to use | Behavior |
|---|---|---|
| `resources refresh` | A `bindings_v2.json` was edited (by Studio Web, Maestro Flow/Case scaffolds, `maestro flow new`) and you need to reconcile all projects | Scans every project's bindings, creates / imports for everything new, suffixes name collisions across folders |
| `resources add` | One specific resource that's not driven by a binding (CI provisioning a queue, an agent that knows exactly what it wants to import) | Single resource, idempotent, no project scan |

`add` does **not** mutate any `bindings_v2.json`. If a binding references this resource, you still need the binding file to be present — `add` just creates the solution-level artefact so deploy validation passes.

## Step 10: Remove a Resource

Delete a single resource from the solution by key. Purely local: no auth round-trip, no `bindings_v2.json` mutation.

```bash
uip solution resources remove 8f3a1b2c-1234-4abc-9def-0123456789ab --output json

# explicit folder
uip solution resources remove 8f3a1b2c-... --solution-folder ./InvoiceAutomation --output json
```

`<resource-key>` is positional and required: a GUID for imported cloud resources, or a compound key such as `MyFunction.api.MyFunction.1:1.0.0` for package resources. Pass the `Key` that `resources list --source local` prints.

`remove` refuses three kinds of resource (exit `1`, `ErrorCode: invalid_argument`); retrying the same key never helps:

| Refused | Do instead |
|---|---|
| A project's own resource (`DeletingProjectArtefactResourceIsNotAllowed`) | Remove the project: `uip solution projects remove <PROJECT_PATH>` |
| A resource another resource still references, such as a `package` declaration a resource pins | Remove the referencing resources first; a `package` declaration goes with the resource that pins it |
| A hidden resource the solution manages (`DeletingHiddenResourceIsNotAllowed`) | Leave it: the solution removes it with the resource that uses it, and no command removes it on its own |

For a coded app, `resources remove` alone does not stick: the next `resources refresh` or `pack` adds the resource back from the app's `source/uipath_resources.ts`. Delete its `resource.<kind>(...)` call there too.

| Option | Values | Default |
|--------|--------|---------|
| `--solution-folder <path>` | Path to solution root (must directly contain a `.uipx`) | Current working directory |

### Output

```json
{
  "Result": "Success",
  "Code": "ResourceRemoved",
  "Data": {
    "Key": "8f3a1b2c-...",
    "Kind": "queue",
    "Name": "InvoiceQueue",
    "Folder": "solution_folder"
  }
}
```

If the key isn't in the local solution, the command exits with `Failure` and `Resource not found in solution` — there's no fallback to remote (unlike `resources get`). Use `resources list --source local` to confirm what's actually tracked.

> Removing a resource does **not** delete the binding in any `bindings_v2.json` that still references it. The next `resources refresh` will re-import it. To make a removal stick, either fix the binding through the owning product (Maestro Flow / Case, Studio Web, agent code) or remove the project from the solution first.

## Step 11: Edit a Resource

Change a resource's `spec` properties by key. This is the only command that mutates an existing resource — `refresh` is import-only (it skips resources already in the solution, never overwrites them). Two sources for the new values: `--patch` (you supply them, below) and `--source remote` (the cloud definition supplies them, [Step 11a](#step-11a-pull-a-changed-cloud-definition---source-remote)). Repointing a binding to a different connection is not an edit either: refresh imports the new one and leaves the old behind for you to `remove` — see [Repointing a connection leaves the old resource behind](#repointing-a-connection-leaves-the-old-resource-behind).

```bash
# Patch a single spec property
uip solution resources edit <resource-key> --patch '{"maxNumberOfRetries":5}' --output json

# Patch several properties from a JSON object
uip solution resources edit <resource-key> --patch '{"acceptAutomaticallyRetry":false,"retentionPeriod":14}' --output json

# Read the patch from stdin (pipeline-friendly)
echo '{"slaInHours":"4"}' | uip solution resources edit <resource-key> --patch - --output json
```

| Option | Values | Default |
|--------|--------|---------|
| `<resource-key>` | Solution resource key (GUID, positional) — discover via `resources list --source local` | **required** |
| `--patch <json\|->` | JSON object of spec property → value; `-` reads the JSON from stdin | **required** unless `--source remote` |
| `--source <local\|remote>` | Where the new values come from. `local` uses `--patch`; `remote` pulls the cloud definition | `local` |
| `--force` | With `--source remote`, actually write. Without it the command only reports the drift | off |
| `--solution-folder <path>` | Path to solution root (must directly contain a `.uipx`) | Current working directory |

`--patch` is the only input. Purely local — no auth round-trip (a secret-property edit may need login; that surfaces as an SDK error if so). **Why no `--set k=v` shortcut?** Scalar coercion was ambiguous on numeric-looking strings (`--set slaInHours=2` would have become number `2`, but Queue's schema requires string `"2"`). JSON is unambiguous: the agent decides the type, the SDK gets exactly what was emitted.

### What the SDK enforces (and silently ignores)

`edit` is a thin wrapper over the SDK's `updateConfigurationAsync`, which classifies each property against kind metadata and **merges into `resource.spec`**:

- **Unknown / reference / read-only** properties are **silently skipped** — passing them is not an error, but nothing changes. (This is how the SDK enforces "don't hand-edit `*Reference` fields".)
- **Identity fields** (`key`, `kind`, `type`, `apiVersion`, `dependencies`, `folders`) are top-level, not `spec` — structurally unreachable through `edit`.
- **Secret** properties are stored via the secret-upsert path (you pass the value, the SDK keeps a key).
- **Name** is editable (renames the resource) with duplicate-name protection — supersedes the old "rename is Studio-Web-only" guidance.
- Merge is **top-level spec replacement**, not deep merge: `--patch '{"obj":{...}}'` replaces the whole `obj`.

### Output

```json
{
  "Result": "Success",
  "Code": "ResourceEdited",
  "Data": {
    "key": "8f3a1b2c-...",
    "spec": { "name": "InvoiceQueue", "maxNumberOfRetries": 5 },
    "locks": [],
    "apiVersion": "orchestrator.uipath.com/v1"
  }
}
```

`Data` is the SDK's `ResourceConfiguration` — the **same shape `resources get` returns**, so `get`↔`edit` round-trips cleanly: `resources get <key> --output json`, mutate the JSON, feed it back via `--patch`. If you need a before/after diff, run `get` first.

## Step 11a: Pull a changed cloud definition (`--source remote`)

The case this exists for: you imported an entity, queue or asset, then changed it **in Orchestrator or Data Fabric** — added a field, changed a setting. `refresh` will not pick it up. It reports the resource under `Skipped` and says so in `Status`, because overwriting on every re-scan would wipe local edits (a rename you made before deployment, a patched retry count). `edit --source remote` is the explicit override.

```bash
# 1. What would change? Writes nothing.
uip solution resources edit <resource-key> --source remote --output json

# 2. Apply it.
uip solution resources edit <resource-key> --source remote --force --output json
```

**Step 1 exits `1`, on purpose.** When the local and cloud definitions differ it reports a failure, not a success:

```json
{
  "Result": "Failure",
  "ErrorCode": "invalid_argument",
  "Message": "2 properties differ from the cloud definition: description, fields",
  "Instructions": "Overwriting discards the local values of those properties. Re-run with --force to apply: uip solution resources edit <key> --source remote --force"
}
```

A script that forgot `--force` must not read "nothing was written" as "done". When there is no drift it exits `0` with `Code: ResourceRemoteDrift` and `Data.Changed: []`.

With `--force` it writes and reports what it replaced:

```json
{
  "Result": "Success",
  "Code": "ResourceEdited",
  "Data": {
    "key": "8f3a1b2c-...",
    "Changed": ["description", "fields"],
    "Applied": true,
    "Status": "Overwrote 2 properties with the cloud definition"
  }
}
```

**`--force` is destructive** — the local value of every listed property is gone. Run step 1 first and read `Changed`.

Four ways it refuses:

| Situation | Message |
|---|---|
| `--patch` passed with `--source remote` | `--patch cannot be combined with --source remote` — two sources for the same spec would race |
| `--force` passed without `--source remote` | `--force only applies to --source remote` |
| No cloud reference recorded for the resource | `Resource has no cloud definition to sync from`. Two causes: it has no cloud counterpart (a `--source local` stub, a project's own artefact resource), **or** the reference belongs to another user or tenant — it lives in `userProfile/<your-user-id>/debug_overwrites.json` and is not shared, so a teammate who cloned the solution hits this for a resource that *was* imported. Fix the second case with `resources add --source remote` to record a reference for yourself |
| The cloud definition can't be read for the comparison | `Could not read the cloud definition to compare against` — it does **not** report "no drift" on evidence it doesn't have. Check the resource still exists in the cloud, or pass `--force` |

> This replaces the old remove-and-re-add workaround. `resources remove <key>` followed by `refresh` still works, but it drops every local edit rather than the ones you were shown, and it needs the binding to still exist.

## Debug or Run the Solution

**Debugging is not deploying.** To debug, run or test a solution, run its lead project (the one the user names, or the one that starts the process and calls the others) with that project type's debug command, after a refresh:

```bash
uip solution resources refresh --output json
uip maestro flow debug <PROJECT_DIR>                                   # Flow
uip maestro case debug <PROJECT_DIR>                                   # Case
uip agent debug <PROJECT_DIR>                                          # Agent
uip rpa debug start --file-path <FILE> --project-dir <PROJECT_DIR>    # RPA
```

Flow, case and agent debugs upload to Studio Web and run in your Personal Workspace by default; the flow and case upload overwrites the Studio Web solution whose `SolutionId` the `.uipx` holds, so confirm with the user before debugging a solution downloaded from Studio Web. `rpa debug start` runs on this machine, in headless Studio by default (`--remote`: the configured unattended robot), so confirm with the user before running the workflows of a solution they did not write. None of them publishes a package or creates a deployment or folder. Use `pack` → `publish` → `deploy run` only when the user means to deploy.

## Step 12: Upload to Studio Web

Upload the solution for browser-based editing. Accepts a directory, `.uipx` file, or `.uis` archive.

```bash
uip solution upload ./InvoiceAutomation --output json
```

The CLI probes Studio Web for the bundled `SolutionId` and picks the operation itself, so the same command serves the first upload and every one after it. `Data.Action` reports which ran — `"Imported"` or `"Overwritten"`. See [`upload` decides import or overwrite from what the cloud holds](#upload-decides-import-or-overwrite-from-what-the-cloud-holds) for the decision rules, snapshot recording, and failure modes.

| Flag | Purpose | Default |
|------|---------|---------|
| `--no-snapshot` | Skip recording the restorable pre-overwrite version. Overwrite only | Version recorded |
| `--force` | Assert the solution exists and overwrite it without the probe. Not normally needed; fails `not_found` when the cloud solution is gone | Probe runs |
| `--login-validity <minutes>` | Minimum minutes left on token before refresh | `10` |

The bundle leaves out `.venv/`, `node_modules/`, `__pycache__/`, `.git/`, `.local/` and `.env*` files on its own. To leave more out, add a `.uipignore` file with `.gitignore` syntax — at the solution root (patterns relative to the solution) or inside a project next to its `project.uiproj` (patterns relative to that project, applying to it only):

```gitignore
# build output and logs anywhere in the solution
dist/
*.log
!important.log
# one project's generated code
MyAgent/generated/
```

A pattern that would drop a project the `.uipx` lists is refused with `ErrorCode: invalid_argument` — take the project out with `uip solution projects remove` instead. `uip codedapp push` reads the same `.uipignore`; `uip solution pack` does not.

### When Studio Web refuses the upload

| Failure | Cause | Fix |
|---|---|---|
| 401 or 403 whose `Instructions` name `invalid_token` | Studio Web rejected the token itself: expired, or issued for another environment or audience | Logging in again is worth one try (in CI, mint a new client-credentials token). Confirm the token was issued for the organization being called. If the same refusal comes back, treat it as the next row |
| Any other 401 or 403 | The token is valid and not allowed to do this in Studio Web, so logging in again mints the same token and fails the same way. `ErrorCode` is `permission_denied`, except a user's 401, which keeps `authentication_required`; it is still not a login problem | Do not log in again. Read `Instructions`. For an external app, check its Studio Web (`StudioWebS2S`) grants, not only the Orchestrator and Solutions ones; for a user, check Studio Web access in the tenant. Confirm you are logged into the organization and tenant the solution belongs to |
| HTTP 500 with `Context.ErrorCode: 20039` (`Path contains invalid characters`) on a `.uis` upload | A file inside a project folder has a control character or one of `: * ? " < > |` in its name; Studio Web does not say which | Retrying fails the same way. Rename the file, or upload the solution directory instead — the CLI then names the file (`invalid_argument`) before sending anything. `.uipignore` can also leave it out |

A `SolutionId` from another tenant is not a 401/403: Studio Web answers 404 for an id the session cannot see. `upload` then imports it as a new solution (from a directory, it writes the new id to the `.uipx`); with `--force` it fails `ErrorCode: not_found` instead.

> A project's target framework (platform) is fixed at creation and **cannot be mutated** — re-uploading or editing configuration will not change it. To target a different platform (e.g., Windows → Cross-platform), **recreate the project** with the correct target framework and upload that.

## Step 13: Delete from Studio Web

Remove a solution from Studio Web by its UUID (returned by `upload`).

```bash
uip solution delete <solution-id> --output json
```

Deletes the Studio Web copy only -- local files and published packages are not affected.

---

## Complete Example

<!--skill-flavor:e2e-lead-in:start-->
Create a solution with two projects, sync resources, and verify:
<!--skill-flavor:e2e-lead-in:end-->

<!--skill-flavor:e2e-create-and-add:start-->
```bash
# 1. Create the solution
uip solution init "InvoiceAutomation" --output json

# 2. Add projects (already inside the solution directory)
uip solution projects add ./InvoiceAutomation/Processor --output json
uip solution projects add ./InvoiceAutomation/Reporter --output json

# 3. Move into the solution dir so subsequent commands default --solution-folder
cd ./InvoiceAutomation

# 4. Sync resource declarations from project bindings
uip solution resources refresh --output json
<!--skill-flavor:e2e-create-and-add:end-->

# 5. Verify resources are tracked (per kind)
uip solution resources list --kind Process --source local --output json
uip solution resources list --kind Queue --source local --output json

# 6. Inspect one resource's full configuration (local + RCS fallback)
uip solution resources get <resource-key> --output json
```

---

## Field-tested gotchas

Durable CLI behaviors that have caught agents in practice. Treat each as a hard rule.

### Always verify state after every mutation

`add`, `remove`, and `refresh` can succeed in stdout but fail (or partially fail) on disk. After every mutation:

```bash
# 1. What does .uipx claim?
cat ./MySolution/MySolution.uipx | grep -A 2 ProjectRelativePath

# 2. What resource files actually exist?
ls -1 ./MySolution/resources/solution_folder/package/
ls -1 ./MySolution/resources/solution_folder/process/

# 3. The two sets MUST agree by name. If not, the solution is corrupt.
```

Steps 1–3 verify *project* mutations (`projects add`/`remove`, `refresh`). For *resource* mutations (`resources add`/`remove`) the relevant files live under other `resources/solution_folder/<kind>/` subtrees (`queue/`, `asset/`, `bucket/`, …), so verify at the resource level instead:

```bash
uip solution resources list --source local --output json
```

If `.uipx` and `resources/solution_folder/` disagree, follow the recovery procedure in the matching gotcha below.

### `bindings.json` vs `bindings_v2.json` — different files, different schemas

| File | Created by | Read by |
|---|---|---|
| `bindings.json` | `uipath init` (coded agent) | the agent at runtime |
| `bindings_v2.json` | `uip maestro flow new`, Maestro Case scaffold, `uip rpa build`, Studio Web (mirrors agent bindings up to solution root) | `uip solution resources refresh` |

Copying `bindings.json` → `bindings_v2.json` does **not** work — the schemas differ, and `resources refresh` will silently fail (see [`resources refresh` reports success for a binding it skipped](#resources-refresh-reports-success-for-a-binding-it-skipped)). Naive hand-authoring or copy-paste from `bindings.json` produces the opaque error `TypeError: Cannot read properties of undefined (reading 'toLowerCase')`. When a project's tooling already manages `bindings_v2.json` (Flow / Case / agent solutions), edit through that product's commands rather than the file directly, then run `resources refresh` to reconcile.

### `resources refresh` reports success for a binding it skipped

See [Step 7](#step-7-refresh-resources). Always capture stderr and read its `[WARN]` lines: a skipped or ambiguous binding row is reported there, not in `Data.Warnings` (UiPath/cli#6873, UiPath/cli#6874).

---

## Variations and Gotchas

### `add` vs `import`

| | `projects add` | `projects import` |
|-|----------------|-------------------|
| Project location | Must already be inside the solution directory | Can be anywhere on disk |
| File handling | Registers only (no file copy) | Copies into solution tree, then registers |
| Use case | Project created inside the solution | Bringing in an external project |

### `remove` does not delete files

`projects remove` unregisters from `.uipx` but leaves the project directory intact. Delete files manually if needed.

### `resources refresh` is the sync mechanism

Adding a project does not automatically sync its resources. The refresh scans all registered projects for `bindings_v2.json`, creates solution resources for untracked bindings, imports from Orchestrator when a match exists, and skips already-tracked bindings.

### Virtualizable vs non-virtualizable resources

| Virtualizable | Non-virtualizable |
|---------------|-------------------|
| Queue, Asset, Bucket, Connection | Process, App |
| Can exist as local placeholders (created at deploy time) | Must reference an existing Orchestrator/Apps resource |

If a non-virtualizable resource isn't found in cloud, refresh emits a warning and the deployment will fail until the resource is provisioned (or the binding is fixed/removed).

A connection is declared locally with its `authenticationType`: `AuthenticateAfterDeployment` for one a person signs in to after deploying; with `ConfigurableByUsers` the deploy creates no connection and the deployment activates. `add --source local` writes `AuthenticateAfterDeployment`, the `--type` as `connectorKey` and `pollingInterval: 1`, which deploy accepts as is. An older CLI wrote an empty `authenticationType` and `connectorKey` and no `pollingInterval`, which deploy refuses before install (`[CNS1055]`, `[CNS1059]`, `[CNS1039]`), leaving a pending draft. **If the stub's `spec.authenticationType` is `""`, run the `edit` below before deploying.** `refresh` and `pack` also warn `connection "<name>" has no …, and deploy refuses it` with the `resources edit` command that sets the missing values. On a new stub, run the `edit` only to change `authenticationType`, set `connectorVersion` or change `pollingInterval`. `<RESOURCE_KEY>` is `Data.Key` from `add`; `<CONNECTOR_VERSION>` is `Data[0].Version` from `uip is connectors metadata <CONNECTOR_KEY> --output json`, which needs no connection of that connector; a version the connector lacks fails the install (`[CNS1056] Unexpected error creating connection`). `connectorName` is read-only and stays `""` until the deploy fills it:

```bash
uip solution resources add --source local --kind Connection --type <CONNECTOR_KEY> --name <CONNECTION_NAME> --output json
# Only for a stub whose spec.authenticationType is "", or to change the values add wrote:
uip solution resources edit <RESOURCE_KEY> --patch '{"authenticationType":"AuthenticateAfterDeployment","connectorKey":"<CONNECTOR_KEY>","connectorVersion":"<CONNECTOR_VERSION>","pollingInterval":5}' --output json
```

A project that uses it takes `<RESOURCE_KEY>` as its connection ID and a folder key beside it, for which `Data.FolderKey` from `add` serves; a case rule bound with no folder key faults at start (`102010`, `Value cannot be null. (Parameter 'Folder')`). `refresh` then warns `Connection <key> not found in Resource Catalog` and counts it under none of `Created`, `Imported` and `Skipped`, which is expected for a connection that does not exist yet. The deploy creates an `AuthenticateAfterDeployment` connection, unauthenticated, in the deployment's folder, so the deployment ends `NeedsSetupToActivate` (`[CNS1072]`); a person's sign-in to the connection alone does not activate it ([Pack and Deploy § Step 4](pack-and-deploy.md#step-4-deploy-to-orchestrator)).

### `bindings_v2.json` locations

Studio Web writes bindings in two places depending on project type:
- `<project>/bindings_v2.json` — for flow / RPA projects
- Solution root `bindings_v2.json` — added for agent projects (Studio Web mirrors them up)

Refresh reads both. Don't hand-edit these — they're regenerated whenever Studio Web saves the project.

### Per-user debug overwrites

`userProfile/<userId>/debug_overwrites.json` is per-user state (the `userId` is your UiPath user GUID). Refresh writes only your own entries; another user opening the bundled solution would have separate entries. The bundle (`.uis`) carries `userProfile/` for everyone who ran refresh; Studio Web picks the active user's at runtime.

### `upload` decides import or overwrite from what the cloud holds

The `SolutionId` in `.uipx` determines identity. Before uploading, the CLI probes Studio Web for that id:

- **Cloud has no solution with that id** → imported as new. This is the freshly `solution init`-ed flow. Studio Web assigns its own `SolutionId` — it never honors the one in the archive — so the CLI repoints the local `.uipx` to the assigned id and reports the rewrite under `Data.LocalSolutionIdUpdated` (`Path`, `From`, `To`). That link is what makes the next upload an update rather than a second cloud solution. The file is written only when the id actually changed.
- **Cloud already has that id** → overwritten in place under the same id. The solution's Studio Web version history is **kept** — history rows key on the solution id, which does not change. The contents being replaced are recorded first as a restorable version (`Data.SnapshotCreated: true`), so an overwrite is recoverable. The local `.uipx` is not touched.

The probe covers the whole organization. Studio Web solutions do not belong to a tenant, so switching tenants with `uip login tenant set` does not change which solution an upload overwrites.

`--no-snapshot` suppresses that recording. Anything edited **in Studio Web** since the last upload is then lost with no way back; local files are never affected.

`--force` asserts that the solution exists — it is not a request to replace history. Not normally needed: a plain upload overwrites an existing cloud solution on its own. Use it when the probe cannot run, since the probe needs read access to the solution. When that solution is gone, the upload fails with `ErrorCode: not_found` (exit 1, `Retry: RetryWillNotFix`) rather than importing a duplicate. With no `SolutionId` bundled it changes nothing: the upload imports as new.

A direct `.uis` upload has no local `.uipx` to read, so the CLI takes the `SolutionId` out of the archive (`SolutionStorage.json`, root `.uipx` as fallback, GUID-shaped values only). Re-uploading a `.uis` produced by `uip solution download` therefore updates the solution it came from instead of minting a `"<name> 1"` copy each time. An archive carrying no usable id imports as new.

<!--skill-flavor:upload-as-new:start-->
To upload as an unrelated new cloud solution rather than overwriting, for example a second copy of a solution in the same org, scaffold a fresh solution with `uip solution init`, or replace the `SolutionId` in the local `.uipx` with a fresh GUID and re-run `upload` — removing the field entirely fails `.uipx` validation.
<!--skill-flavor:upload-as-new:end-->

### `delete` uses the solution UUID, not the name

Get the UUID from `upload` output or Studio Web -- the name string is not accepted.

### `.uipx` auto-discovery

When `[solution-file]` is omitted, the CLI walks up from the project path looking for a single `.uipx` file. If multiple `.uipx` files exist in the same directory, specify which one explicitly.

### `--solution-folder` defaults to cwd

`resources list / refresh / get / add / remove / edit` default `--solution-folder` to the current working directory. Run them from inside the solution dir for the shortest invocation (`uip solution resources list`) or pass `--solution-folder <path>` explicitly.

### `add` / `remove` / `edit` / `refresh` require a `.uipx` manifest in the target folder

Unlike `resources get` and `list` (which fall back to RCS when local state is missing), the write commands refuse to operate on a directory that doesn't directly contain a `.uipx`. This prevents `--solution-folder /tmp` from silently writing stray resource files anywhere on disk. If you see `<path> is not a UiPath solution (no .uipx manifest found)`, you're pointed at the wrong directory.

### `resources get` for cross-folder inspection

Because `get` falls back to RCS + FPS export when the key isn't local, it works as a quick way to fetch the full server spec for any resource your tenant exposes — even ones that aren't yet bound to this solution. Pair with `solution resources list --kind <kind> --source remote` to discover keys.

---

## Cheat sheet

| Want to... | Command | Watch for |
|---|---|---|
<!--skill-flavor:cheat-create-row:start-->
| Create a fresh solution | `uip solution init <name>` | Accepts an existing empty directory; drops `.uipx` inside |
<!--skill-flavor:cheat-create-row:end-->
| Add a project already in the solution dir | `uip solution projects add ./<dir>` | Transactional — `.uipx` and `resources/solution_folder/{package,process}/` agree on success |
| Pull in an external project | `uip solution projects import <path>` | Rename source folder first to avoid 3-name divergence |
| Remove a project | `uip solution projects remove ./<dir>` | Deletes its package and process resource files; the project folder stays |
| Sync resource bindings | `uip solution resources refresh --solution-folder <solution-dir>` | **Read stderr `[WARN]` lines**; a count lower than the bindings on disk is a failure ([Step 7](#step-7-refresh-resources)) |
| Add a virtual queue / asset / bucket | `uip solution resources add --source local --kind <kind> --name <name>` | Offline-friendly; idempotent (re-run returns `Status: "Unchanged"`) |
| Import an existing remote resource | `uip solution resources add --source remote --kind <kind> --name <name> --folder-path <folder>` | On ambiguous match, the error lists every candidate with its key — pick one and re-call |
| Remove a single resource | `uip solution resources remove <resource-key>` | Purely local — no auth; doesn't touch `bindings_v2.json`, next `refresh` re-imports if a binding still references it |
| Edit a resource's spec | `uip solution resources edit <resource-key> --patch '{...}'` | Only command that mutates an existing resource; unknown/reference/read-only props are silently ignored. JSON is the only input — types preserved verbatim |
| List resources | `uip solution resources list --solution-folder <solution-dir> --source local` | Good sanity check after any mutation; add `--kind <kind>` to narrow to one resource kind |
| Pack | `uip solution pack <solution-dir> <output-dir>` | See [pack-and-deploy.md](pack-and-deploy.md) for full pack/publish/deploy flow |

---

## Related

- [Pack & Deploy](pack-and-deploy.md) -- Next step: pack, publish, and deploy the solution
- [Scenarios](scenarios.md) -- Multi-project recipes: same-name across folders, cross-ref intra-solution, shared cloud resources, virtual assets
- [solution-overview.md](solution-overview.md) -- Solution tool overview and full command tree
=======
# Develop a Solution

Create a solution, add automation projects, and sync resource declarations.

> For full option details on any command, use `--help` (e.g., `uip solution projects add --help`).

## When to Use

- Starting a new multi-project automation from scratch
- Organizing existing projects into a single deployable unit
- Managing resource declarations across projects before packing

## Prerequisites

- Authenticated — verify with `uip login status` (required for remote resource lookup during `resources refresh` and for `upload`); if not logged in, ask the user to run `uip login` (interactive browser flow)
- Projects to add must contain `project.uiproj` or `project.json`

## Flow

```mermaid
graph LR
    A[solution init] --> B[project add / import]
    B --> C[resource refresh]
    C --> D[resource list]
    D --> G[resource get]
    D --> H[resource add / remove / edit]
    D --> E[upload]
    B --> F[project remove]
```

`refresh` does bulk reconciliation from `bindings_v2.json`. `add`, `remove`, and `edit` are the atomic, single-resource siblings — use them when you're mutating one resource at a time (a coding agent making a single change, scripted CI step, etc.) and don't want to re-scan the whole solution. `add` is idempotent (a re-run returns `Status: "Unchanged"`); `remove` fails cleanly with `Resource not found in solution` if the key is already gone; `edit` is the only command that mutates an existing resource — `refresh` never overwrites. `edit` takes the new values either from you (`--patch`) or from the cloud definition the resource was imported from (`--source remote`).

---

<!--skill-flavor:step-create-solution:start-->
## Step 1: Create a New Solution

```bash
uip solution init "InvoiceAutomation" --output json
```

Creates `InvoiceAutomation/InvoiceAutomation.uipx`. All projects must live inside this directory (or be imported into it).

> If the target folder already exists and is empty, `solution init` drops the `.uipx` inside without nesting or erroring. No need to pre-delete an empty target.

> If the target folder already holds a `.uipx`, the solution exists: do not run `solution init`. It reports success but overwrites the manifest with a new `SolutionId` and an empty `Projects` list. Add projects to the existing solution instead.
<!--skill-flavor:step-create-solution:end-->

## Step 2: Add Existing Projects

> **Prerequisite for Coded Function and Coded Agent projects:** before running `uip solution projects add`, run `uip function init` (Python Coded Functions) or `uip codedagent init` (LangGraph/LlamaIndex/OpenAI Agents) inside the project directory to generate `entry-points.json`. JS/TS Coded Functions have no `init` — their `uipath.json` functions map is the registration marker (`entry-points.json` is generated at pack). Registration without these creates an incomplete solution entry.

<!--skill-flavor:create-project-from-root:start-->
To create a Coded Function or Coded Agent project from the solution root, run `uip function new <NAME> -l py` or `uip codedagent new <NAME>` there — from a directory holding a `.uipx` both create `<NAME>/` — then `cd <NAME>` for `init`; a coded agent's `new` additionally needs its framework package in the active venv first (see `uipath-agents`).
<!--skill-flavor:create-project-from-root:end-->

Register a project that already lives inside the solution directory. An RPA project `uip rpa init` creates there is registered by its creation, unless `--skip-solution-registration` kept it out.

```bash
uip solution projects add ./InvoiceAutomation/Processor --output json

# With explicit solution file
uip solution projects add ./InvoiceAutomation/Reporter ./InvoiceAutomation/InvoiceAutomation.uipx --output json
```

The `.uipx` is auto-discovered by walking up from the project path if not specified. `Type` is auto-detected from `project.uiproj` / `project.json` — do not pass it.

A library is not a solution project: `projects add` refuses one with `A library cannot be a project inside a solution`. Pack and publish it on its own (`uip rpa pack`, then `uip rpa publish <NUPKG_PATH>`, which sends a library to the tenant Libraries feed), and the projects that use it take it as a NuGet dependency. To make the published library part of the solution, add it as a resource: `uip solution resources add --source remote --kind Library --name <LIBRARY_NAME> --output json`.

`add` is transactional: on success, both the `.uipx` entry and the matching `resources/solution_folder/{package,process}/<name>.json` files are created together; on failure, nothing is mutated.

**`Data.ResourcesPending: true` means the project is registered but its resources are not created yet.** Some project types (a coded app, for example) pick their resource template from a file only their own tool can read. `projects add` and `projects import` then register the project, warn, and name the tool to install. The resources arrive at the next `resources refresh`, `pack` or `upload`. For a coded app, run `uip tools install codedapp` first.

## Step 3: Import External Projects

Copy a project from outside the solution tree into the solution directory and register it.

```bash
uip solution projects import /path/to/ExternalProject --output json
```

Unlike `add`, `import` copies source files into the solution directory first, then registers the copy.

> **Three names can diverge after `import`.** The destination folder name is the basename of the source path. The `ProjectRelativePath` in `.uipx` matches the folder. The auto-generated package resource name is taken from the project metadata (e.g., `pyproject.toml [project].name` for Python coded agents) — which may differ from the folder. Rename the source directory to the intended project name **before** importing, or trace the relationship via the `projectKey` UUID inside the resource files.

## Step 4: Remove a Project

Unregister a project from the `.uipx` manifest and delete its package and process resource files under `resources/solution_folder/`. The project folder stays on disk; delete it yourself to remove the project entirely. Re-adding the same folder later works, but gives the project a new `Id` and new resource keys.

```bash
uip solution projects remove ./InvoiceAutomation/OldProject --output json
```

## Step 5: List Projects

Enumerate the projects registered in the local `.uipx` manifest. Reads only on-disk metadata — no backend call, so safe to use offline or in CI checks.

When the user asks to show or list registered projects, run this command. Reading the `.uipx` directly is useful as a follow-up verification step, but it is not a replacement for the CLI list surface.

```bash
# from inside the solution dir
uip solution projects list --output json

# or with an explicit solution folder
uip solution projects list --solution-folder ./InvoiceAutomation --output json
```

`Name` is read from each project's `project.uiproj`, falling back to the directory basename if the manifest is missing or unreadable. Empty solutions return `Data: []`.

## Step 6: List Resources

Show resources declared in the solution, available in Orchestrator, or both. Pass `--kind` to narrow to one resource kind. Run from inside the solution directory (default), or pass `--solution-folder <path>` to target another location.

```bash
# from inside the solution dir
uip solution resources list --kind Queue --output json
uip solution resources list --kind Process --source local --output json
uip solution resources list --kind Queue --search "Invoice" --output json

# explicit folder
uip solution resources list --kind App --solution-folder ./InvoiceAutomation --output json
```

| Option | Values | Default |
|--------|--------|---------|
| `--solution-folder <path>` | Path to solution root | Current working directory |
| `--kind <kind>` | `Queue`, `Asset`, `Bucket`, `Process`, `Connection`, `App`, `Index`, `Trigger`, `Entity`, `ChoiceSet` (any RCS kind) | All kinds |
| `--search <term>` | Name substring match | No filter |
| `--source <source>` | `all`, `local`, `remote` | `all` |
| `--login-validity <minutes>` | Minimum minutes left on token before refresh | `10` |

## Step 7: Refresh Resources

Re-scan all projects and sync resource declarations from their `bindings_v2.json` files. Refresh is the only way to reconcile a solution's local artefacts with cloud entities — run it after adding/importing projects or after editing `bindings_v2.json` to see what it imports and creates. `pack` and `upload` run the same sync before they bundle, so neither needs a refresh first.

```bash
# from inside the solution dir
uip solution resources refresh --output json

# explicit folder
uip solution resources refresh --solution-folder ./InvoiceAutomation --output json
```

| Field | Meaning |
|-------|---------|
| `Created` | New local skeletons created (resource didn't exist in cloud) |
| `Imported` | Cloud resources imported into the solution (artefact files written + linked) |
| `Skipped` | Resources already tracked in the solution |
| `Warnings` | Bindings that couldn't be resolved (logged for follow-up) |

Refresh pulls in any choice set a Data Fabric `Entity` references automatically as a dependency of the entity — don't add it separately.

Refresh declares only what a binding names. An asset whose name a workflow reads from configuration at run time (a key in a REFramework config file) has no binding, so refresh never declares it; import it with `uip solution resources add --source remote --kind Asset --name <ASSET_NAME> --folder-path <FOLDER_PATH> --output json` ([Step 9](#step-9-add-a-resource-atomically)).

### What `refresh` actually does

> **`Result: Success` does not mean every binding was synced.** A `bindings_v2.json` that is not valid JSON fails the refresh (`Invalid bindings file … not valid JSON`). But a row with an unknown or missing `resource` kind is skipped with only a `[WARN] Skipping unsupported binding type` line on stderr, and a row with no `name` is skipped with no line at all; `Data.Warnings` stays empty and `pack` / `upload` pass (UiPath/cli#6873). A binding whose name matches resources in several folders, none in the binding's folder, is logged `Marking unresolved` on stderr and then created as a new local resource (`Created: 1`), again with empty `Warnings` (UiPath/cli#6874). Capture stderr and read its `[WARN]` lines, and treat a count lower than the bindings on disk as a refresh failure.

Steps performed during refresh:

1. **Discover bindings** — reads `bindings_v2.json` at each project's root (solution root copy is also read for agent projects).

   `uip rpa build` writes an RPA project's root `bindings_v2.json`. Without a build since the last workflow change, refresh reads old bindings or none: build each RPA project, then refresh.
2. **Discover cloud GUIDs** — for agent projects, supplements bindings with `<project>/resources/<X>/resource.json` files. These carry a `referenceKey` (GUID) for tools/escalations/contexts that the agent depends on; the GUID is the unambiguous cloud identity (binding names alone aren't unique across folders).
3. **Reconcile in-solution projects (`.uipx`)** — generates project artefact files (`process/<type>/`, `package/`) from SDK templates. Internal to the solution; no debug overwrite written.
4. **Sync external references** — for each cloud resource the solution depends on, calls Orchestrator/Apps APIs and writes:
   - The artefact files under `resources/solution_folder/<kind>/...`
   - A user-scoped debug overwrite at `userProfile/<userId>/debug_overwrites.json` linking the local skeleton to the cloud entity (key + folder + FQN). Studio Web's runtime needs the FQN populated to resolve "configured folder" lookups.

### A Flow's bindings come from its `.flow`

A Flow project declares its bindings in its `.flow` file, including bindings used only by subflow nodes. `uip maestro flow nodes create` / `delete` / `configure` also keep a derived `bindings_v2.json` beside the `.flow`, but `resources refresh`, `pack` and `upload` **ignore that file, even after a hand edit**. To change what a Flow binds, edit the `.flow` or run `uip maestro flow nodes configure`.

- The `.flow` and every `$ref` chunk it pulls in must resolve inside the Flow's project folder (symlinks included). An outside source or chunk: refresh warns and adds no bindings; pack and upload stop. Move shared chunks into the project.
- An unreadable `.flow` never falls back to an older binding file: refresh warns, pack and upload stop. Fix the named `.flow`, then retry.
- A Flow project with no `.flow` may author `bindings_v2.json` instead; refresh reads it.

### Refresh never removes a resource

Delete the task or node that bound a process or app and its declaration stays in the solution, and deploy still provisions it. When every project's bindings were read, `refresh`, `pack` and `upload` warn about each process or app no binding names and no other resource depends on:

```
process "<name>" is declared in the solution but no project binds it, and deploy still provisions it. If nothing needs it, remove it: uip solution resources remove <key>
```

(`Data.Warnings` for refresh; stderr for all three.) Nothing is deleted for you. Run `uip solution resources remove <key> --output json` when the resource is no longer needed. A project's own resources and other kinds (queues, assets, …) are not checked.

### A failed Resource Catalog lookup is not a "not found"

`resources refresh`, `pack`, `upload`, `projects add` and `projects import` look each binding up in the Resource Catalog. When the lookup fails — 401/403, the catalog unreachable or throttling, or (on `pack`) no login — **nothing is created for the binding**: a local stub would deploy as a new, empty resource instead of the cloud one. A binding the solution already holds keeps its resource.

| Command | On a failed lookup |
|---|---|
| `resources refresh` | Exits `0`; what it could not check is in `Data.Warnings` |
| `projects add` / `import` | Logs a warning |
| `pack`, `upload` | Fail when a binding the solution does **not** hold could not be resolved: `permission_denied` (`RetryWillNotFix`) for a refused login; `server_error` / `rate_limited` (`RetryLater`) for an outage or throttling; `authentication_required` with no login (`pack` only) |

Read refresh's `Data.Warnings` before trusting a `Result: Success`. A case role is provisioned from the project's own files and never looked up, so a solution whose only unresolved bindings are case roles packs with no login.

**CI on an external app:** the catalog may refuse the app's login. Run `uip solution resources refresh --output json` under a user login, commit the solution's `resources/` folder, and let the pipeline's `pack` use them as they are.

### App resources

When an agent's escalation channel (`channels[].properties.resourceKey`) points to an Action Center App, refresh imports four artefact files:

```
resources/solution_folder/app/<subType>/<AppName>.json
resources/solution_folder/appVersion/<AppVersionTitle>.json
resources/solution_folder/package/<AppVersionTitle>.json
resources/solution_folder/process/webApp/<AppName>.json
```

Plus debug overwrites for the App and its codeBehindProcess. The App's `spec.version` must match the cloud Apps service `semVersion` (current published) — otherwise Studio Web's Health Analyzer flags "App is no longer available".

### Folder disambiguation

When a name (e.g. `orders` queue) exists in multiple cloud folders, refresh prefers the folder declared in the binding's `folderPath`. Without a folder hint and multiple matches, refresh marks the binding unresolved and emits a warning rather than picking one silently.

The placeholder `solution_folder` (and `.`) in a binding's folder field means "no folder" / tenant scope — they're not real cloud folders.

### Repointing a connection leaves the old resource behind

Repointing a connector activity to a *different* connection (a different connection GUID) does **not** update the existing connection resource in place. Refresh is import-only, so it imports the new connection as a new resource and leaves the old one alone. Because both carry the same connection display name, the newcomer gets suffixed:

```
resources/solution_folder/connection/<connector>/<name>.json      # old GUID — now unreferenced
resources/solution_folder/connection/<connector>/<name>_1.json    # new GUID
```

`bindings_v2.json` cleanly references only the new GUID, but both resources stay in `resources list` and in `userProfile/<uid>/debug_overwrites.json`, and every subsequent refresh reports `Imported: 1` for the new one.

**Clean it up yourself** — refresh will not, by design:

```bash
# find the key of the resource for the old connection
uip solution resources list --output json

uip solution resources remove <old-resource-key> --solution-folder <dir> --output json
```

This is intentional. Refresh never removes resources, so it cannot silently drop something you added on purpose. The trade-off is that a repoint needs one manual `remove`.

> A connection can be `Enabled` and pingable and still not be importable: the Resource Catalog is indexed per folder, so `refresh` may warn `Connection <guid> not found in Resource Catalog in the required folder "<folder>"` and import nothing. Membership in `uip is connections list` does not guarantee a connection is refresh-resolvable from a given `folderPath`.

> For single-resource mutations that don't need a full project scan, see [Step 9: Add a Resource Atomically](#step-9-add-a-resource-atomically), [Step 10: Remove a Resource](#step-10-remove-a-resource), and [Step 11: Edit a Resource](#step-11-edit-a-resource). `refresh` and these solve different problems — `refresh` reconciles every binding in every project (and **never overwrites** a resource already in the solution); `add`/`remove`/`edit` operate on one resource at a time. To change an existing resource's spec, `edit` is the only path — `refresh` won't. That includes picking up a change made **in the cloud** after the import: see [Step 11a](#step-11a-pull-a-changed-cloud-definition---source-remote).

## Step 8: Get a Single Resource Configuration

Fetch the full configuration (`spec`, `apiVersion`, `isOverridable`, `resourceOverwrite`) for a specific resource by key. Useful when you need the resolved server state for a binding — e.g., constructing a deploy override, resolving an entry-point ID, inspecting a connection's authentication mode.

```bash
# from inside the solution dir
uip solution resources get <resource-key> --output json

# explicit folder + transitive deps
uip solution resources get <resource-key> --solution-folder ./InvoiceAutomation --include-dependencies --output json
```

| Option | Purpose |
|--------|---------|
| `--solution-folder <path>` | Solution root (default cwd) |
| `--include-dependencies` | Return the resource **plus** every dependency configuration in one shot |
| `--login-validity <minutes>` | Minimum minutes left on token before refresh (default `10`) |

### How resolution works

`get` accepts any key from `solution resources list` — local or remote — and dispatches accordingly:

1. **Local first** — calls SDK `getConfigurationAsync(key)`, which reads `resources/solution_folder/**/<resource>.json` and returns the design-time spec (plus any debug overwrite). This is what's bundled at pack time. Output is a subset of the cloud spec — good enough for most planning work.
2. **Fallback to RCS + FPS** — if the key isn't in the local solution, the CLI scans the resource catalog (`searchFolderEntities`) for it. On match, it builds a `ResourceReferenceModel` and calls the SDK's `IImportResourceHelper.exportResourceAsync` (the same workhorse `refresh` uses). The returned `ResourceDefinition` is mapped to the same `ResourceConfiguration` shape, so callers get a uniform output regardless of source.
3. **No match anywhere** → exits with `Failure` and `Resource '<key>' was not found in the solution or in the resource catalog`.

### Local vs remote spec — they're not identical

The local file is what `refresh` (and `solution projects add`) wrote to disk: a declarative subset of the cloud entity. The remote (FPS) spec includes server-resolved fields the local can't have:

| Field | Local | Remote (FPS) |
|-------|-------|--------------|
| `name`, `package`, basic metadata | ✅ | ✅ |
| `apiVersion` | ✅ | ✅ |
| `entryPointUniqueId` / `entryPoints` | ❌ usually `null` | ✅ assigned by the server at deploy |
| `inputArgumentsSchemaV2` / `outputArgumentsSchemaV2` | ❌ | ✅ |
| `agentMemory`, `targetRuntime`, `environmentVariables` | ❌ | ✅ runtime defaults |

If you need the full server spec for a resource that's already in the solution (e.g., for a deploy override), `--include-dependencies` paired with manual inspection of the dependency graph is one option; the cleaner path is `resources edit <key> --source remote --force`, which pulls the current cloud definition in place ([Step 11a](#step-11a-pull-a-changed-cloud-definition---source-remote)). Deleting the local file and re-running `refresh` also works but discards every local edit rather than the ones you were shown.

### Why `solution resources list` and `get` aren't symmetric

`list --source remote` returns entities from RCS that are **visible to your user** — including ones not bound to this solution. `get` is solution-context-aware: it considers anything in your `.uipx`'s solution_folder as "local", and falls back to RCS for everything else. A key shown by `list --source remote` that isn't bound to the solution will resolve via the FPS fallback.

## Step 9: Add a Resource Atomically

Add a single resource to the solution without touching `bindings_v2.json` or re-scanning every project. Two modes:

- `--source local` — create a *virtual stub*: a local-only resource record under `resources/solution_folder/<kind>/<name>.json` with no Orchestrator counterpart, to be provisioned at deploy time. Useful for new queues / assets / buckets that ship with the solution, and for a connection authenticated after deployment ([Virtualizable vs non-virtualizable](#virtualizable-vs-non-virtualizable-resources)).
- `--source remote` — import an existing Orchestrator resource into the solution via RCS lookup.

`--source` is required, no default — pick the path explicitly. The command is idempotent: a second identical call returns `Status: "Unchanged"` instead of mutating, both on the local path (matched on `(kind, name, folder)`, suffix-aware so `name_<N>` siblings re-match) and the remote path (matched on resource key, case-insensitive).

```bash
# Create a local virtual queue (no auth required)
uip solution resources add --source local --kind Queue --name InvoiceQueue --output json

# Local asset with explicit subtype
uip solution resources add --source local --kind Asset --name ApiKey --type Text --output json

# Import an existing remote queue (folder disambiguates same-name resources)
uip solution resources add --source remote --kind Queue --name InvoiceQueue --folder-path Sales/CRM --output json

# Import a Data Fabric entity created in Orchestrator's Shared folder via `uip df entities create`
uip solution resources add --source remote --kind Entity --name Customer --folder-path Shared --output json

# Import the choice set referenced by that entity's CHOICE_SET_SINGLE field
uip solution resources add --source remote --kind ChoiceSet --name CustomerStatus --folder-path Shared --output json

# Skip RCS lookup if you already know the cloud key
uip solution resources add --source remote --kind Queue --name InvoiceQueue \
    --cloud-key 8f3a1b2c-1234-4abc-9def-0123456789ab --output json
```

| Option | Values | Default |
|--------|--------|---------|
| `--source <source>` | `local`, `remote` | **required** |
| `--kind <kind>` | Any kind RCS indexes (e.g. Queue, Asset, Bucket, Process, Connection, App, Index, Trigger, Entity, ChoiceSet). Case-insensitive lookup; trimmed and lowerFirstChar-applied before persistence | **required** |
| `--name <name>` | Resource name (max 256 chars; path separators, control chars, and `: * ? " < > |` are rejected). Per-kind Orchestrator limits are stricter — queues cap at 50. Optional with `--cloud-key`, which takes the cloud name; if passed there it must match that name (case-insensitive), or the add fails with `invalid_argument` naming the real one | **required**, except with `--cloud-key` |
| `--type <type>` | Resource subtype, case-insensitive (asset: `Text`/`Integer`/`Bool`/`Credential`/`Secret` or `stringAsset`/`integerAsset`/`booleanAsset`/`credentialAsset`/`secretAsset`; connection: connector type). Refused for a kind with no subtypes (Queue) and for a subtype the kind lacks (`Instructions` lists the valid ones). `--type ""` is refused for every kind — omit the option instead. On `--source remote` it must match the resource's own type: it only narrows same-name matches and never changes what is imported; omitted, the type comes from the match | None |
| `--folder-path <path>` | Orchestrator folder for remote lookup. **Not valid with `--source local`** — virtual stubs live under the solution folder | None |
| `--cloud-key <guid>` | Skip RCS search, import this exact resource key. Only valid with `--source remote`; must be a GUID | None |
| `--solution-folder <path>` | Path to solution root (must directly contain a `.uipx`) | Current working directory |
| `--login-validity <minutes>` | Minimum minutes left on token before refresh. Only used on `--source remote`; `--source local` is offline | `10` |

### Output

```json
{
  "Result": "Success",
  "Code": "ResourceAdded",
  "Data": {
    "Key": "8f3a1b2c-...",
    "Kind": "queue",
    "Type": null,
    "Name": "InvoiceQueue",
    "Folder": "solution_folder",
    "FolderKey": "5c2d61f4-...",
    "Source": "local",
    "Status": "Added"
  }
}
```

`Status` is `"Added"` (newly created), `"Unchanged"` (the resource is already in the solution) or `"Updated"` (a remote import of a new resource that also changed resources already in the solution: their dependency links, or hidden resources). `add` never re-imports a resource already in the solution, even when its cloud definition changed: pull that change with [Step 11a](#step-11a-pull-a-changed-cloud-definition---source-remote). For local stubs `Folder` is always `solution_folder` and `Source` is `"local"`; for remote imports, the resource lands locally under `solution_folder` regardless of which cloud folder it came from (debug overwrites carry the cloud-folder context for deploy).

A local stub starts from the kind's defaults: a queue has automatic retry on, `maxNumberOfRetries: 1` and `enforceUniqueReference: false`; an asset has an empty value, which deploy refuses until a value is set or an existing asset linked ([Local virtual asset § What happens at deploy](scenarios/virtual-resource.md#what-happens-at-deploy)). When the design needs other values, set them with [`resources edit`](#step-11-edit-a-resource) right after `add`.

### `--source local` does not check the kind

Only queues, assets, buckets and connections can be virtual (created by the deploy); a connection is created as its `authenticationType` says ([Virtualizable vs non-virtualizable](#virtualizable-vs-non-virtualizable-resources)). Processes, apps, indexes and entities must already exist. `resources add --source local` does **not** enforce this: it prints `Result: Success` and writes a stub for any kind, and the deploy fails later. Catch it early:

- Refresh does not check a stub `add --source local` wrote: it skips one that covers a binding, and an unbound process or app gets only the unused-declaration warning. Its `Link it before deploy: uip solution deploy config link <file> "<name>" --name <existing-name>` warning comes only for a stub refresh mints itself from a binding the Resource Catalog lacks: link that resource at deploy with `deploy config link` ([Link to an Existing Orchestrator Resource](pack-and-deploy.md#link-to-an-existing-orchestrator-resource)), or import it with `--source remote`. A connection never gets that warning: a declared connection gets `Connection <key> not found in Resource Catalog`, expected until the deploy creates it.
- A local connection's stub needs an `authenticationType`, a `connectorKey` and a `pollingInterval` before deploy accepts it; a stub from an older CLI lacks them, and the rule for spotting and patching one is in [Virtualizable vs non-virtualizable](#virtualizable-vs-non-virtualizable-resources).
- For a kind Orchestrator owns, confirm the target exists first: `uip solution resources list --source remote --kind <kind> --output json`.

Adding a name that already exists locally with a different `--type` fails; it does not return the existing resource.

### Coded projects (TypeScript or Python SDK)

A coded app or coded agent reaches a solution resource only when it is also declared in the project's `uipath_resources.ts` / `uipath_resources.py`; pack and push derive `bindings_v2.json` from that file.
<!--skill-flavor:coded-project-declarations:start-->
Run `uip <codedapp|function|codedagent> resources add <NAME> --kind <asset|bucket|queue|process|entity|connection> [--folder-path <FOLDER_PATH> | --skip-verify] --output json` (the tool that owns the project) from the folder holding `package.json` / `pyproject.toml`, or pass `--project-path <PROJECT_DIR>`. It writes the declaration and adds the resource to the solution, together with the resources it depends on; `--skip-verify` skips the tenant lookup for a resource the solution creates. A declaration written by hand works too: `uip solution pack` and `uip solution upload` add every declared resource the solution does not list yet. Both need `uip` 1.207.0 or newer. `uip solution resources add` alone leaves the code without a binding.
<!--skill-flavor:coded-project-declarations:end-->

### Data Fabric kinds

**Folder-scoped `Entity` / `ChoiceSet`** — standard solution-resource flow. Create with `uip df entities create --folder-key <key>` (or `uip df choice-sets create`), then `uip solution resources add --source remote --kind Entity --name <name> --folder-path <folder>`. Pack, publish, deploy, upgrade all work like any other resource. A repeated import returns `Unchanged`; it never overwrites. To pull a changed cloud definition, see [Step 11a](#step-11a-pull-a-changed-cloud-definition---source-remote).

**A federated entity's connection:** `uip solution resources add --source remote --kind Connection --name <CONNECTION> --folder-path <FOLDER>`, where `<FOLDER>` holds the connection.

**Tenant-scoped `Entity` / `ChoiceSet`** (created without `--folder-key`) — NOT a solution resource. Reference the entity from the workflow via a DataService activity; the referencing runtime resolves it. Flow (Maestro `.flow`) and API workflows (`process:api`) use the DataService connector activity and are fully CLI-packable end-to-end (no special bundle in the nupkg).
<!--skill-flavor:tenant-df-rpa:start-->
RPA (XAML) workflows use strongly-typed DataService activities: install the entities into the project (`uip rpa data-fabric-entities install --add "<ENTITY_NAME>" --project-dir "<PROJECT_DIR>" --output json`), and `uip solution pack` packs their generated types into the project's package; the deployed process reads the tenant entity.
<!--skill-flavor:tenant-df-rpa:end-->
In all cases, do not run `uip solution resources add` for tenant-scoped DF, and **the destination tenant must already have the same entity at tenant scope with matching schema** (name + fields + SQL types) — the solution does NOT provision it.

> **Do not hand-write `configurations/default/configuration.json`.** `uip df entities get` returns `fieldDataType`-shaped fields — pack and publish succeed silently; upgrade fails with per-field `EntityConflict`. Only `uip solution resources add --source remote` writes the shape the deploy validator accepts.

### Ambiguous remote match

When `--source remote` is given without `--cloud-key` and the RCS search returns multiple resources with the same `(kind, name)`, `add` does **not** guess — it emits a structured error listing every candidate (with its folder, subtype, and key) inline so an agent can re-call without a separate `resources list`:

```json
{
  "Result": "Failure",
  "Message": "Ambiguous match: 2 remote resources matching kind=connection name=orders@example.com",
  "Instructions": "Candidates (disambiguate with --cloud-key <key>; --folder-path only helps when they are in different folders):\n  - Folder=Shared  Type=uipath-google-gmail  Key=8f3a1b2c-...\n  - Folder=Shared  Type=uipath-google-drive  Key=21a07d4e-..."
}
```

Two cases produce this:

- **Same name across different folders** — resolve with `--folder-path <one-of-the-candidates>` *or* `--cloud-key <one-of-the-keys>`.
- **Same name *and* folder, different subtype** (e.g. a `uipath-google-gmail` and a `uipath-google-drive` connection both named `orders@example.com` in the same folder). `--folder-path` can't separate these — only `--cloud-key` will. The `Type` column in each candidate tells them apart.

### `--cloud-key` that can't be resolved

`--cloud-key` skips the name search and looks the resource up by key to recover its source folder (the folder context is required — without it the deploy-time FPS export of connection/app resources fails). If the key resolves to nothing — wrong key, a resource not visible to your user, or (when `--folder-path` is also given) a resource that isn't in that folder — `add` fails clearly instead of importing a folderless resource:

```json
{
  "Result": "Failure",
  "Message": "No remote resource found with key 8f3a1b2c-... in folder \"Sales/CRM\"",
  "Instructions": "Verify the key via 'uip solution resources list --source remote' (and that --folder-path, if given, matches the resource's folder)."
}
```

Distinguish this from a **transient lookup failure**: if the Orchestrator search itself errors (RCS/API outage), `add` reports a separate `"Failed to look up the resource in Orchestrator by key"` instead of the not-found message above. Treat that one as retry-able; treat `"No remote resource found with key …"` as a key/folder to fix.

An *already-imported* key is not an error — the idempotency check runs first, so re-adding it returns `Status: "Unchanged"`. On a successful by-key import the resource's subtype is taken from the match automatically (same as the name-search path); a `--type` passed there must match it.

### How it relates to `refresh`

| Mechanism | When to use | Behavior |
|---|---|---|
| `resources refresh` | A `bindings_v2.json` was edited (by Studio Web, Maestro Flow/Case scaffolds, `maestro flow new`) and you need to reconcile all projects | Scans every project's bindings, creates / imports for everything new, suffixes name collisions across folders |
| `resources add` | One specific resource that's not driven by a binding (CI provisioning a queue, an agent that knows exactly what it wants to import) | Single resource, idempotent, no project scan |

`add` does **not** mutate any `bindings_v2.json`. If a binding references this resource, you still need the binding file to be present — `add` just creates the solution-level artefact so deploy validation passes.

## Step 10: Remove a Resource

Delete a single resource from the solution by key. Purely local: no auth round-trip, no `bindings_v2.json` mutation.

```bash
uip solution resources remove 8f3a1b2c-1234-4abc-9def-0123456789ab --output json

# explicit folder
uip solution resources remove 8f3a1b2c-... --solution-folder ./InvoiceAutomation --output json
```

`<resource-key>` is positional and required: a GUID for imported cloud resources, or a compound key such as `MyFunction.api.MyFunction.1:1.0.0` for package resources. Pass the `Key` that `resources list --source local` prints.

`remove` refuses three kinds of resource (exit `1`, `ErrorCode: invalid_argument`); retrying the same key never helps:

| Refused | Do instead |
|---|---|
| A project's own resource (`DeletingProjectArtefactResourceIsNotAllowed`) | Remove the project: `uip solution projects remove <PROJECT_PATH>` |
| A resource another resource still references, such as a `package` declaration a resource pins | Remove the referencing resources first; a `package` declaration goes with the resource that pins it |
| A hidden resource the solution manages (`DeletingHiddenResourceIsNotAllowed`) | Leave it: the solution removes it with the resource that uses it, and no command removes it on its own |

For a coded app, `resources remove` alone does not stick: the next `resources refresh` or `pack` adds the resource back from the app's `source/uipath_resources.ts`. Delete its `resource.<kind>(...)` call there too.

| Option | Values | Default |
|--------|--------|---------|
| `--solution-folder <path>` | Path to solution root (must directly contain a `.uipx`) | Current working directory |

### Output

```json
{
  "Result": "Success",
  "Code": "ResourceRemoved",
  "Data": {
    "Key": "8f3a1b2c-...",
    "Kind": "queue",
    "Name": "InvoiceQueue",
    "Folder": "solution_folder"
  }
}
```

If the key isn't in the local solution, the command exits with `Failure` and `Resource not found in solution` — there's no fallback to remote (unlike `resources get`). Use `resources list --source local` to confirm what's actually tracked.

> Removing a resource does **not** delete the binding in any `bindings_v2.json` that still references it. The next `resources refresh` will re-import it. To make a removal stick, either fix the binding through the owning product (Maestro Flow / Case, Studio Web, agent code) or remove the project from the solution first.

## Step 11: Edit a Resource

Change a resource's `spec` properties by key. This is the only command that mutates an existing resource — `refresh` is import-only (it skips resources already in the solution, never overwrites them). Two sources for the new values: `--patch` (you supply them, below) and `--source remote` (the cloud definition supplies them, [Step 11a](#step-11a-pull-a-changed-cloud-definition---source-remote)). Repointing a binding to a different connection is not an edit either: refresh imports the new one and leaves the old behind for you to `remove` — see [Repointing a connection leaves the old resource behind](#repointing-a-connection-leaves-the-old-resource-behind).

```bash
# Patch a single spec property
uip solution resources edit <resource-key> --patch '{"maxNumberOfRetries":5}' --output json

# Patch several properties from a JSON object
uip solution resources edit <resource-key> --patch '{"acceptAutomaticallyRetry":false,"retentionPeriod":14}' --output json

# Read the patch from stdin (pipeline-friendly)
echo '{"slaInHours":"4"}' | uip solution resources edit <resource-key> --patch - --output json
```

| Option | Values | Default |
|--------|--------|---------|
| `<resource-key>` | Solution resource key (GUID, positional) — discover via `resources list --source local` | **required** |
| `--patch <json\|->` | JSON object of spec property → value; `-` reads the JSON from stdin | **required** unless `--source remote` |
| `--source <local\|remote>` | Where the new values come from. `local` uses `--patch`; `remote` pulls the cloud definition | `local` |
| `--force` | With `--source remote`, actually write. Without it the command only reports the drift | off |
| `--solution-folder <path>` | Path to solution root (must directly contain a `.uipx`) | Current working directory |

`--patch` is the only input. Purely local — no auth round-trip (a secret-property edit may need login; that surfaces as an SDK error if so). **Why no `--set k=v` shortcut?** Scalar coercion was ambiguous on numeric-looking strings (`--set slaInHours=2` would have become number `2`, but Queue's schema requires string `"2"`). JSON is unambiguous: the agent decides the type, the SDK gets exactly what was emitted.

### What the SDK enforces (and silently ignores)

`edit` is a thin wrapper over the SDK's `updateConfigurationAsync`, which classifies each property against kind metadata and **merges into `resource.spec`**:

- **Unknown / reference / read-only** properties are **silently skipped** — passing them is not an error, but nothing changes. (This is how the SDK enforces "don't hand-edit `*Reference` fields".)
- **Identity fields** (`key`, `kind`, `type`, `apiVersion`, `dependencies`, `folders`) are top-level, not `spec` — structurally unreachable through `edit`.
- **Secret** properties are stored via the secret-upsert path (you pass the value, the SDK keeps a key).
- **Name** is editable (renames the resource) with duplicate-name protection — supersedes the old "rename is Studio-Web-only" guidance.
- Merge is **top-level spec replacement**, not deep merge: `--patch '{"obj":{...}}'` replaces the whole `obj`.

### Output

```json
{
  "Result": "Success",
  "Code": "ResourceEdited",
  "Data": {
    "key": "8f3a1b2c-...",
    "spec": { "name": "InvoiceQueue", "maxNumberOfRetries": 5 },
    "locks": [],
    "apiVersion": "orchestrator.uipath.com/v1"
  }
}
```

`Data` is the SDK's `ResourceConfiguration` — the **same shape `resources get` returns**, so `get`↔`edit` round-trips cleanly: `resources get <key> --output json`, mutate the JSON, feed it back via `--patch`. If you need a before/after diff, run `get` first.

## Step 11a: Pull a changed cloud definition (`--source remote`)

The case this exists for: you imported an entity, queue or asset, then changed it **in Orchestrator or Data Fabric** — added a field, changed a setting. `refresh` will not pick it up. It reports the resource under `Skipped` and says so in `Status`, because overwriting on every re-scan would wipe local edits (a rename you made before deployment, a patched retry count). `edit --source remote` is the explicit override.

```bash
# 1. What would change? Writes nothing.
uip solution resources edit <resource-key> --source remote --output json

# 2. Apply it.
uip solution resources edit <resource-key> --source remote --force --output json
```

**Step 1 exits `1`, on purpose.** When the local and cloud definitions differ it reports a failure, not a success:

```json
{
  "Result": "Failure",
  "ErrorCode": "invalid_argument",
  "Message": "2 properties differ from the cloud definition: description, fields",
  "Instructions": "Overwriting discards the local values of those properties. Re-run with --force to apply: uip solution resources edit <key> --source remote --force"
}
```

A script that forgot `--force` must not read "nothing was written" as "done". When there is no drift it exits `0` with `Code: ResourceRemoteDrift` and `Data.Changed: []`.

With `--force` it writes and reports what it replaced:

```json
{
  "Result": "Success",
  "Code": "ResourceEdited",
  "Data": {
    "key": "8f3a1b2c-...",
    "Changed": ["description", "fields"],
    "Applied": true,
    "Status": "Overwrote 2 properties with the cloud definition"
  }
}
```

**`--force` is destructive** — the local value of every listed property is gone. Run step 1 first and read `Changed`.

Four ways it refuses:

| Situation | Message |
|---|---|
| `--patch` passed with `--source remote` | `--patch cannot be combined with --source remote` — two sources for the same spec would race |
| `--force` passed without `--source remote` | `--force only applies to --source remote` |
| No cloud reference recorded for the resource | `Resource has no cloud definition to sync from`. Two causes: it has no cloud counterpart (a `--source local` stub, a project's own artefact resource), **or** the reference belongs to another user or tenant — it lives in `userProfile/<your-user-id>/debug_overwrites.json` and is not shared, so a teammate who cloned the solution hits this for a resource that *was* imported. Fix the second case with `resources add --source remote` to record a reference for yourself |
| The cloud definition can't be read for the comparison | `Could not read the cloud definition to compare against` — it does **not** report "no drift" on evidence it doesn't have. Check the resource still exists in the cloud, or pass `--force` |

> This replaces the old remove-and-re-add workaround. `resources remove <key>` followed by `refresh` still works, but it drops every local edit rather than the ones you were shown, and it needs the binding to still exist.

## Debug or Run the Solution

**Debugging is not deploying.** To debug, run or test a solution, run its lead project (the one the user names, or the one that starts the process and calls the others) with that project type's debug command, after a refresh:

```bash
uip solution resources refresh --output json
uip maestro flow debug <PROJECT_DIR>                                   # Flow
uip maestro case debug <PROJECT_DIR>                                   # Case
uip agent debug <PROJECT_DIR>                                          # Agent
uip rpa debug start --file-path <FILE> --project-dir <PROJECT_DIR>    # RPA
```

Flow, case and agent debugs upload to Studio Web and run in your Personal Workspace by default; the flow and case upload overwrites the Studio Web solution whose `SolutionId` the `.uipx` holds, so confirm with the user before debugging a solution downloaded from Studio Web. `rpa debug start` runs on this machine, in headless Studio by default (`--remote`: the configured unattended robot), so confirm with the user before running the workflows of a solution they did not write. None of them publishes a package or creates a deployment or folder. Use `pack` → `publish` → `deploy run` only when the user means to deploy.

## Step 12: Upload to Studio Web

Upload the solution for browser-based editing. Accepts a directory, `.uipx` file, or `.uis` archive.

```bash
uip solution upload ./InvoiceAutomation --output json
```

The CLI probes Studio Web for the bundled `SolutionId` and picks the operation itself, so the same command serves the first upload and every one after it. `Data.Action` reports which ran — `"Imported"` or `"Overwritten"`. See [`upload` decides import or overwrite from what the cloud holds](#upload-decides-import-or-overwrite-from-what-the-cloud-holds) for the decision rules, snapshot recording, and failure modes.

| Flag | Purpose | Default |
|------|---------|---------|
| `--no-snapshot` | Skip recording the restorable pre-overwrite version. Overwrite only | Version recorded |
| `--force` | Assert the solution exists and overwrite it without the probe. Not normally needed; fails `not_found` when the cloud solution is gone | Probe runs |
| `--login-validity <minutes>` | Minimum minutes left on token before refresh | `10` |

The bundle leaves out `.venv/`, `node_modules/`, `__pycache__/`, `.git/`, `.local/` and `.env*` files on its own. To leave more out, add a `.uipignore` file with `.gitignore` syntax — at the solution root (patterns relative to the solution) or inside a project next to its `project.uiproj` (patterns relative to that project, applying to it only):

```gitignore
# build output and logs anywhere in the solution
dist/
*.log
!important.log
# one project's generated code
MyAgent/generated/
```

A pattern that would drop a project the `.uipx` lists is refused with `ErrorCode: invalid_argument` — take the project out with `uip solution projects remove` instead. `uip codedapp push` reads the same `.uipignore`; `uip solution pack` does not.

### When Studio Web refuses the upload

| Failure | Cause | Fix |
|---|---|---|
| 401 or 403 whose `Instructions` name `invalid_token` | Studio Web rejected the token itself: expired, or issued for another environment or audience | Logging in again is worth one try (in CI, mint a new client-credentials token). Confirm the token was issued for the organization being called. If the same refusal comes back, treat it as the next row |
| Any other 401 or 403 | The token is valid and not allowed to do this in Studio Web, so logging in again mints the same token and fails the same way. `ErrorCode` is `permission_denied`, except a user's 401, which keeps `authentication_required`; it is still not a login problem | Do not log in again. Read `Instructions`. For an external app, check its Studio Web (`StudioWebS2S`) grants, not only the Orchestrator and Solutions ones; for a user, check Studio Web access in the tenant. Confirm you are logged into the organization and tenant the solution belongs to |
| HTTP 500 with `Context.ErrorCode: 20039` (`Path contains invalid characters`) on a `.uis` upload | A file inside a project folder has a control character or one of `: * ? " < > |` in its name; Studio Web does not say which | Retrying fails the same way. Rename the file, or upload the solution directory instead — the CLI then names the file (`invalid_argument`) before sending anything. `.uipignore` can also leave it out |
| HTTP 500 with `Context.ErrorCode: 20039` (`This type of project has no import functionality implemented`) | The solution holds an Entity (Data Fabric) project and this Studio Web does not import that type yet. No file name is wrong, even if `Instructions` says so | Retrying fails the same way. `pack` / `publish` / `deploy run` still work. To keep uploading or debugging, follow the `uipath-platform` skill (Data Fabric, solution entities, Shipping) |

A `SolutionId` from another tenant is not a 401/403: Studio Web answers 404 for an id the session cannot see. `upload` then imports it as a new solution (from a directory, it writes the new id to the `.uipx`); with `--force` it fails `ErrorCode: not_found` instead.

> A project's target framework (platform) is fixed at creation and **cannot be mutated** — re-uploading or editing configuration will not change it. To target a different platform (e.g., Windows → Cross-platform), **recreate the project** with the correct target framework and upload that.

## Step 13: Delete from Studio Web

Remove a solution from Studio Web by its UUID (returned by `upload`).

```bash
uip solution delete <solution-id> --output json
```

Deletes the Studio Web copy only -- local files and published packages are not affected.

---

## Complete Example

<!--skill-flavor:e2e-lead-in:start-->
Create a solution with two projects, sync resources, and verify:
<!--skill-flavor:e2e-lead-in:end-->

<!--skill-flavor:e2e-create-and-add:start-->
```bash
# 1. Create the solution
uip solution init "InvoiceAutomation" --output json

# 2. Add projects (already inside the solution directory)
uip solution projects add ./InvoiceAutomation/Processor --output json
uip solution projects add ./InvoiceAutomation/Reporter --output json

# 3. Move into the solution dir so subsequent commands default --solution-folder
cd ./InvoiceAutomation

# 4. Sync resource declarations from project bindings
uip solution resources refresh --output json
<!--skill-flavor:e2e-create-and-add:end-->

# 5. Verify resources are tracked (per kind)
uip solution resources list --kind Process --source local --output json
uip solution resources list --kind Queue --source local --output json

# 6. Inspect one resource's full configuration (local + RCS fallback)
uip solution resources get <resource-key> --output json
```

---

## Field-tested gotchas

Durable CLI behaviors that have caught agents in practice. Treat each as a hard rule.

### Always verify state after every mutation

`add`, `remove`, and `refresh` can succeed in stdout but fail (or partially fail) on disk. After every mutation:

```bash
# 1. What does .uipx claim?
cat ./MySolution/MySolution.uipx | grep -A 2 ProjectRelativePath

# 2. What resource files actually exist?
ls -1 ./MySolution/resources/solution_folder/package/
ls -1 ./MySolution/resources/solution_folder/process/

# 3. The two sets MUST agree by name. If not, the solution is corrupt.
```

Steps 1–3 verify *project* mutations (`projects add`/`remove`, `refresh`). For *resource* mutations (`resources add`/`remove`) the relevant files live under other `resources/solution_folder/<kind>/` subtrees (`queue/`, `asset/`, `bucket/`, …), so verify at the resource level instead:

```bash
uip solution resources list --source local --output json
```

If `.uipx` and `resources/solution_folder/` disagree, follow the recovery procedure in the matching gotcha below.

### `bindings.json` vs `bindings_v2.json` — different files, different schemas

| File | Created by | Read by |
|---|---|---|
| `bindings.json` | `uipath init` (coded agent) | the agent at runtime |
| `bindings_v2.json` | `uip maestro flow new`, Maestro Case scaffold, `uip rpa build`, Studio Web (mirrors agent bindings up to solution root) | `uip solution resources refresh` |

Copying `bindings.json` → `bindings_v2.json` does **not** work — the schemas differ, and `resources refresh` will silently fail (see [`resources refresh` reports success for a binding it skipped](#resources-refresh-reports-success-for-a-binding-it-skipped)). Naive hand-authoring or copy-paste from `bindings.json` produces the opaque error `TypeError: Cannot read properties of undefined (reading 'toLowerCase')`. When a project's tooling already manages `bindings_v2.json` (Flow / Case / agent solutions), edit through that product's commands rather than the file directly, then run `resources refresh` to reconcile.

### `resources refresh` reports success for a binding it skipped

See [Step 7](#step-7-refresh-resources). Always capture stderr and read its `[WARN]` lines: a skipped or ambiguous binding row is reported there, not in `Data.Warnings` (UiPath/cli#6873, UiPath/cli#6874).

---

## Variations and Gotchas

### `add` vs `import`

| | `projects add` | `projects import` |
|-|----------------|-------------------|
| Project location | Must already be inside the solution directory | Can be anywhere on disk |
| File handling | Registers only (no file copy) | Copies into solution tree, then registers |
| Use case | Project created inside the solution | Bringing in an external project |

### `remove` does not delete files

`projects remove` unregisters from `.uipx` but leaves the project directory intact. Delete files manually if needed.

### `resources refresh` is the sync mechanism

Adding a project does not automatically sync its resources. The refresh scans all registered projects for `bindings_v2.json`, creates solution resources for untracked bindings, imports from Orchestrator when a match exists, and skips already-tracked bindings.

### Virtualizable vs non-virtualizable resources

| Virtualizable | Non-virtualizable |
|---------------|-------------------|
| Queue, Asset, Bucket, Connection | Process, App |
| Can exist as local placeholders (created at deploy time) | Must reference an existing Orchestrator/Apps resource |

If a non-virtualizable resource isn't found in cloud, refresh emits a warning and the deployment will fail until the resource is provisioned (or the binding is fixed/removed).

A connection is declared locally with its `authenticationType`: `AuthenticateAfterDeployment` for one a person signs in to after deploying; with `ConfigurableByUsers` the deploy creates no connection and the deployment activates. `add --source local` writes `AuthenticateAfterDeployment`, the `--type` as `connectorKey` and `pollingInterval: 1`, which deploy accepts as is. An older CLI wrote an empty `authenticationType` and `connectorKey` and no `pollingInterval`, which deploy refuses before install (`[CNS1055]`, `[CNS1059]`, `[CNS1039]`), leaving a pending draft. **If the stub's `spec.authenticationType` is `""`, run the `edit` below before deploying.** `refresh` and `pack` also warn `connection "<name>" has no …, and deploy refuses it` with the `resources edit` command that sets the missing values. On a new stub, run the `edit` only to change `authenticationType`, set `connectorVersion` or change `pollingInterval`. `<RESOURCE_KEY>` is `Data.Key` from `add`; `<CONNECTOR_VERSION>` is `Data[0].Version` from `uip is connectors metadata <CONNECTOR_KEY> --output json`, which needs no connection of that connector; a version the connector lacks fails the install (`[CNS1056] Unexpected error creating connection`). `connectorName` is read-only and stays `""` until the deploy fills it:

```bash
uip solution resources add --source local --kind Connection --type <CONNECTOR_KEY> --name <CONNECTION_NAME> --output json
# Only for a stub whose spec.authenticationType is "", or to change the values add wrote:
uip solution resources edit <RESOURCE_KEY> --patch '{"authenticationType":"AuthenticateAfterDeployment","connectorKey":"<CONNECTOR_KEY>","connectorVersion":"<CONNECTOR_VERSION>","pollingInterval":5}' --output json
```

A project that uses it takes `<RESOURCE_KEY>` as its connection ID and a folder key beside it, for which `Data.FolderKey` from `add` serves; a case rule bound with no folder key faults at start (`102010`, `Value cannot be null. (Parameter 'Folder')`). `refresh` then warns `Connection <key> not found in Resource Catalog` and counts it under none of `Created`, `Imported` and `Skipped`, which is expected for a connection that does not exist yet. The deploy creates an `AuthenticateAfterDeployment` connection, unauthenticated, in the deployment's folder, so the deployment ends `NeedsSetupToActivate` (`[CNS1072]`); a person's sign-in to the connection alone does not activate it ([Pack and Deploy § Step 4](pack-and-deploy.md#step-4-deploy-to-orchestrator)).

### `bindings_v2.json` locations

Studio Web writes bindings in two places depending on project type:
- `<project>/bindings_v2.json` — for flow / RPA projects
- Solution root `bindings_v2.json` — added for agent projects (Studio Web mirrors them up)

Refresh reads both. Don't hand-edit these — they're regenerated whenever Studio Web saves the project.

### Per-user debug overwrites

`userProfile/<userId>/debug_overwrites.json` is per-user state (the `userId` is your UiPath user GUID). Refresh writes only your own entries; another user opening the bundled solution would have separate entries. The bundle (`.uis`) carries `userProfile/` for everyone who ran refresh; Studio Web picks the active user's at runtime.

### `upload` decides import or overwrite from what the cloud holds

The `SolutionId` in `.uipx` determines identity. Before uploading, the CLI probes Studio Web for that id:

- **Cloud has no solution with that id** → imported as new. This is the freshly `solution init`-ed flow. Studio Web assigns its own `SolutionId` — it never honors the one in the archive — so the CLI repoints the local `.uipx` to the assigned id and reports the rewrite under `Data.LocalSolutionIdUpdated` (`Path`, `From`, `To`). That link is what makes the next upload an update rather than a second cloud solution. The file is written only when the id actually changed.
- **Cloud already has that id** → overwritten in place under the same id. The solution's Studio Web version history is **kept** — history rows key on the solution id, which does not change. The contents being replaced are recorded first as a restorable version (`Data.SnapshotCreated: true`), so an overwrite is recoverable. The local `.uipx` is not touched.

The probe covers the whole organization. Studio Web solutions do not belong to a tenant, so switching tenants with `uip login tenant set` does not change which solution an upload overwrites.

`--no-snapshot` suppresses that recording. Anything edited **in Studio Web** since the last upload is then lost with no way back; local files are never affected.

`--force` asserts that the solution exists — it is not a request to replace history. Not normally needed: a plain upload overwrites an existing cloud solution on its own. Use it when the probe cannot run, since the probe needs read access to the solution. When that solution is gone, the upload fails with `ErrorCode: not_found` (exit 1, `Retry: RetryWillNotFix`) rather than importing a duplicate. With no `SolutionId` bundled it changes nothing: the upload imports as new.

A direct `.uis` upload has no local `.uipx` to read, so the CLI takes the `SolutionId` out of the archive (`SolutionStorage.json`, root `.uipx` as fallback, GUID-shaped values only). Re-uploading a `.uis` produced by `uip solution download` therefore updates the solution it came from instead of minting a `"<name> 1"` copy each time. An archive carrying no usable id imports as new.

<!--skill-flavor:upload-as-new:start-->
To upload as an unrelated new cloud solution rather than overwriting, for example a second copy of a solution in the same org, scaffold a fresh solution with `uip solution init`, or replace the `SolutionId` in the local `.uipx` with a fresh GUID and re-run `upload` — removing the field entirely fails `.uipx` validation.
<!--skill-flavor:upload-as-new:end-->

### `delete` uses the solution UUID, not the name

Get the UUID from `upload` output or Studio Web -- the name string is not accepted.

### `.uipx` auto-discovery

When `[solution-file]` is omitted, the CLI walks up from the project path looking for a single `.uipx` file. If multiple `.uipx` files exist in the same directory, specify which one explicitly.

### `--solution-folder` defaults to cwd

`resources list / refresh / get / add / remove / edit` default `--solution-folder` to the current working directory. Run them from inside the solution dir for the shortest invocation (`uip solution resources list`) or pass `--solution-folder <path>` explicitly.

### `add` / `remove` / `edit` / `refresh` require a `.uipx` manifest in the target folder

Unlike `resources get` and `list` (which fall back to RCS when local state is missing), the write commands refuse to operate on a directory that doesn't directly contain a `.uipx`. This prevents `--solution-folder /tmp` from silently writing stray resource files anywhere on disk. If you see `<path> is not a UiPath solution (no .uipx manifest found)`, you're pointed at the wrong directory.

### `resources get` for cross-folder inspection

Because `get` falls back to RCS + FPS export when the key isn't local, it works as a quick way to fetch the full server spec for any resource your tenant exposes — even ones that aren't yet bound to this solution. Pair with `solution resources list --kind <kind> --source remote` to discover keys.

---

## Cheat sheet

| Want to... | Command | Watch for |
|---|---|---|
<!--skill-flavor:cheat-create-row:start-->
| Create a fresh solution | `uip solution init <name>` | Accepts an existing empty directory; drops `.uipx` inside |
<!--skill-flavor:cheat-create-row:end-->
| Add a project already in the solution dir | `uip solution projects add ./<dir>` | Transactional — `.uipx` and `resources/solution_folder/{package,process}/` agree on success |
| Pull in an external project | `uip solution projects import <path>` | Rename source folder first to avoid 3-name divergence |
| Remove a project | `uip solution projects remove ./<dir>` | Deletes its package and process resource files; the project folder stays |
| Sync resource bindings | `uip solution resources refresh --solution-folder <solution-dir>` | **Read stderr `[WARN]` lines**; a count lower than the bindings on disk is a failure ([Step 7](#step-7-refresh-resources)) |
| Add a virtual queue / asset / bucket | `uip solution resources add --source local --kind <kind> --name <name>` | Offline-friendly; idempotent (re-run returns `Status: "Unchanged"`) |
| Import an existing remote resource | `uip solution resources add --source remote --kind <kind> --name <name> --folder-path <folder>` | On ambiguous match, the error lists every candidate with its key — pick one and re-call |
| Remove a single resource | `uip solution resources remove <resource-key>` | Purely local — no auth; doesn't touch `bindings_v2.json`, next `refresh` re-imports if a binding still references it |
| Edit a resource's spec | `uip solution resources edit <resource-key> --patch '{...}'` | Only command that mutates an existing resource; unknown/reference/read-only props are silently ignored. JSON is the only input — types preserved verbatim |
| List resources | `uip solution resources list --solution-folder <solution-dir> --source local` | Good sanity check after any mutation; add `--kind <kind>` to narrow to one resource kind |
| Pack | `uip solution pack <solution-dir> <output-dir>` | See [pack-and-deploy.md](pack-and-deploy.md) for full pack/publish/deploy flow |

---

## Related

- [Pack & Deploy](pack-and-deploy.md) -- Next step: pack, publish, and deploy the solution
- [Scenarios](scenarios.md) -- Multi-project recipes: same-name across folders, cross-ref intra-solution, shared cloud resources, virtual assets
- [solution-overview.md](solution-overview.md) -- Solution tool overview and full command tree
>>>>>>> main
