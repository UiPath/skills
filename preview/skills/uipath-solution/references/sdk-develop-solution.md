# Develop a Solution (SDK route)

**Short version:** on the SDK route you create and change a solution through its solution file ([SDK route](sdk-route.md), [Solution file and commands](solution-file-guide.md)). This page is the SDK route's copy of [Develop a Solution](develop-solution.md), the CLI route's step guide: it keeps that page's headings and is kept in step with it, with the steps `apply` and `check` took over replaced by notes. This page holds what is left for you to type or to know:

- the resource kinds the file cannot create (index, entity, choice set, trigger, app), and what to know about **connections**;
- the read-only `uip solution` commands (list, get);
- Studio Web upload, delete and debug;
- the engine behaviour `apply` and `build` still produce, because they run the same `uip solution` commands.

The `Step N` headings keep the names of the CLI route's page, so the two stay comparable. Each one says what replaced it: the solution file, then `solution-sdk apply` or `build`.

> For full option details on any command, use `--help` (e.g., `uip solution projects add --help`).

## Members `apply` cannot create

`apply` scaffolds Flow, Case and BPMN members, the only types the solution file lists. Any other type (RPA, agent, coded agent, coded function, API workflow, AppV2 coded app) is foreign: create it inside the solution folder with its own tool, which registers it (`uip rpa init`, `uip agent init`, `uip codedapp init`), or register an existing folder with `uip solution projects add` (`projects import` for one outside the folder). Do not list it in the file: `check` refuses it (`SOLUTION_MEMBER_FOREIGN`). `apply` then shows it as `= project <Name> (<Type>; not managed by the solution file)` and never removes it ([Foreign members](sdk-route.md#foreign-members)). A Flow, Case or BPMN project outside the folder: copy it in first, then list it (the CLI generation's `projects import` did the copy).

## Step 2: Add Existing Projects

> **Prerequisite for Coded Function and Coded Agent projects:** these are foreign members, so you register them yourself with `uip solution projects add`, not through the solution file. Before you do, run `uip function init` (Python Coded Functions) or `uip codedagent init` (LangGraph/LlamaIndex/OpenAI Agents) inside the project directory to generate `entry-points.json`. JS/TS Coded Functions have no `init` — their `uipath.json` functions map is the registration marker (`entry-points.json` is generated at pack). Registration without these creates an incomplete solution entry.

<!--skill-flavor:create-project-from-root:start-->
To create a Coded Function or Coded Agent project from the solution root, run `uip function new <NAME> -l py` or `uip codedagent new <NAME>` there — from a directory holding a `.uipx` both create `<NAME>/` — then `cd <NAME>` for `init`; a coded agent's `new` additionally needs its framework package in the active venv first (see `uipath-agents`).
<!--skill-flavor:create-project-from-root:end-->

Register a project that already lives inside the solution directory: list a Flow, Case or BPMN project in `.projects()`; register any other type with `uip solution projects add ./<ProjectDir> <Solution>.uipx --output json`. An RPA project `uip rpa init` creates there is registered by its creation, unless `--skip-solution-registration` kept it out; the solution file does not list it either way.

A library is not a solution project: `projects add` refuses one with `A library cannot be a project inside a solution`. Pack and publish it on its own (`uip rpa pack`, then `uip rpa publish <NUPKG_PATH>`, which sends a library to the tenant Libraries feed), and the projects that use it take it as a NuGet dependency. To make the published library part of the solution, declare `remote.library(<LIBRARY_NAME>)`. `check` refuses a library member (`SOLUTION_LIBRARY_MEMBER`).

`add` is transactional: on success, both the `.uipx` entry and the matching `resources/solution_folder/{package,process}/<name>.json` files are created together; on failure, nothing is mutated.

**`Data.ResourcesPending: true` means the project is registered but its resources are not created yet.** Some project types (a coded app, for example) pick their resource template from a file only their own tool can read. `projects add` and `projects import` then register the project, warn, and name the tool to install. The resources arrive at the next `resources refresh`, `pack` or `upload`. For a coded app, run `uip tools install codedapp` first.

## Step 3: Import External Projects

A member must sit inside the solution folder. To bring in a Flow, Case or BPMN project from elsewhere, copy its folder in, then list it. `apply` registers it with `projects add`. A foreign project (RPA, agent, coded app, …) is imported with `uip solution projects import <path> --output json`, which copies and registers it; the file does not list it.

> **Three names can diverge after `import`.** The destination folder name is the basename of the source path. The `ProjectRelativePath` in `.uipx` matches the folder. The auto-generated package resource name is taken from the project metadata (e.g., `pyproject.toml [project].name` for Python coded agents) — which may differ from the folder. Rename the source directory to the intended project name **before** copying it in, or trace the relationship via the `projectKey` UUID inside the resource files.

## Step 4: Remove a Project

Delete the member's line and run `apply`: it prints `- project <Name>` and runs `uip solution projects remove`, which deletes the member's package and process resource files. A member no `apply` declared (for example after `decompile`) is `?`; it goes only with `--prune`, and only when the user asked. Neither deletes the project folder: delete it yourself if the user wants it gone. The CLI cannot remove a solution's last project (`SOLUTION_LAST_PROJECT`). A foreign project (`= project` in the plan) is never removed by `apply`: run `uip solution projects remove ./<ProjectDir> --output json`.

## Read-only commands

`apply` reads the files, not these commands. Run them when the user asks to see what the solution holds (Critical Rule 7 in [SKILL.md](../SKILL.md#critical-rules)).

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

It needs a login, even for `--source local`.

## Step 7: Refresh Resources

`build` and `apply` run refresh last, print what it created or imported, and exit 1 when it fails or warns, or when a member's queue, asset or bucket binding left no resource file ([Read an apply plan](apply-plan-guide.md#example-refresh-lines-logged-in)). These engine facts still hold:

Refresh pulls in any choice set a Data Fabric `Entity` references automatically as a dependency of the entity — don't add it separately.

- **Refresh is import-only.** It never overwrites a resource already in the solution. A changed cloud definition comes in only through [Step 11a](#step-11a-pull-a-changed-cloud-definition---source-remote).
- **Refresh declares only what a binding names.** An asset whose name a workflow reads from configuration at run time (a key in a REFramework config file) has no binding, so refresh never declares it. Declare it in the solution file as `remote.asset('<ASSET_NAME>', { folderPath: '<FOLDER_PATH>' })` ([Step 9](#step-9-add-a-resource-atomically)).

Refresh reads `bindings_v2.json` at each project's root (solution root copy is also read for agent projects).

`uip rpa build` writes an RPA project's root `bindings_v2.json`. Without a build since the last workflow change, refresh reads old bindings or none: build each RPA project with `uip rpa build`, then run `build` or `apply`.

### A Flow's bindings come from its `.flow`

A Flow project declares its bindings in its `.flow` file, including bindings used only by subflow nodes. `uip maestro flow nodes create` / `delete` / `configure` also keep a derived `bindings_v2.json` beside the `.flow`, but `resources refresh`, `pack` and `upload` **ignore that file, even after a hand edit**. To change what a Flow binds, edit the `.flow` or run `uip maestro flow nodes configure`.

- The `.flow` and every `$ref` chunk it pulls in must resolve inside the Flow's project folder (symlinks included). An outside source or chunk: refresh warns and adds no bindings; pack and upload stop. Move shared chunks into the project.
- An unreadable `.flow` never falls back to an older binding file: refresh warns, pack and upload stop. Fix the named `.flow`, then retry.
- A Flow project with no `.flow` may author `bindings_v2.json` instead; refresh reads it.

`build` compiles the members before its final refresh, so a Flow's `.flow` is current when refresh reads it.

### Refresh never removes a resource

Delete the task or node that bound a resource and its declaration stays on disk, and deploy still provisions it. `apply` prints it as `? resource … (not declared, and no member binds it; deploy still provisions it; --prune removes it)`, and removes it only with `--prune`.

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

A binding to a resource in another folder imports a **copy**. Deploy installs it in the deployment folder, the solution's processes use it, and later changes to the original never reach it. Newer CLIs list each import a run makes in `Data.ImportedResources` (`Kind`, `Type`, `Name`, `Key`, `Folder`, `Version`, `Linkable`) on `resources refresh`, `pack`, `upload`, `projects add` / `import`, with one `Data.Warnings` line each (also on stderr). A later run that imports nothing lists nothing.

With `Linkable: false`, the copy is the only option. If the user wants the original and `Linkable` is `true`, follow the warning's commands. Pass the imported resource's `Name` as the positional argument and the original name to `--name`. In this example, the solution already has a `Billing` resource, so it imports `Billing` from `Shared` as `Billing_1`.

```bash
uip solution deploy config get <package-name> -d config.json
uip solution deploy config link config.json 'Billing_1' --name 'Billing' --folder-path 'Shared'
```

For a new deployment, pass `--config-file config.json` to `deploy run`. For an upgrade, **keep only the resource being changed** in the file before passing `--config-file config.json` to `deploy upgrade`. Every resource left in the file is applied as written.

### Repointing a connection leaves the old resource behind

Repointing a connector activity to a *different* connection (a different connection GUID) does **not** update the existing connection resource in place. Refresh is import-only, so it imports the new connection as a new resource and leaves the old one alone. Because both carry the same connection display name, the newcomer gets suffixed:

```
resources/solution_folder/connection/<connector>/<name>.json      # old GUID — now unreferenced
resources/solution_folder/connection/<connector>/<name>_1.json    # new GUID
```

`bindings_v2.json` cleanly references only the new GUID, but both resources stay in `resources list` and in `userProfile/<uid>/debug_overwrites.json`, and every subsequent refresh reports `Imported: 1` for the new one.

`apply` cannot clean this up for you: a connection is not a kind `--prune` removes. Remove the old one yourself, then drop its `connection()` or `rawResource()` line if the file declared it:

```bash
# find the key of the resource for the old connection
uip solution resources list --output json

uip solution resources remove <old-resource-key> --solution-folder <dir> --output json
```

This is intentional. Refresh never removes resources, so it cannot silently drop something you added on purpose. The trade-off is that a repoint needs one manual `remove`.

Until then, a deploy config link on the old `<name>` reaches no process: a connection link applies only through a process whose connection binding carries that resource's key, and the binding now carries `<name>_1`'s. Deploy still reports `Success`. Link `<name>_1`, or remove `<name>` and repoint as above. Newer CLIs warn in both places:

- `resources refresh` (in `Data.Warnings`) and `pack` (on stderr), on every full refresh while both exist: `The project's connection (key <KEY>) is "<name>_1" in the solution, not "<name>" … a deploy config link on it reaches no process.` Do what it says.
- `deploy run` / `deploy upgrade` with `--config-file`, after the deploy (in `Data.Warnings` and on stderr): `The deploy did not apply the link of connection '<name>' …`. The deploy is not undone; fix the solution, then pack, publish and upgrade. Read the connection a process uses with `uip or processes get <PROCESS_KEY> --folder-path <FOLDER_PATH> --all-fields --output json` (`ResourceOverwrites`).

> A connection can be `Enabled` and pingable and still not be importable: the Resource Catalog is indexed per folder, so `refresh` may warn `Connection <guid> not found in Resource Catalog in the required folder "<folder>"` and import nothing. Membership in `uip is connections list` does not guarantee a connection is refresh-resolvable from a given `folderPath`.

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

Declare it in `.resources(…)`, then `solution-sdk apply`: `queue()`, `asset()` or `bucket()` for a new local one, `remote.<kind>()` to import a cloud one no member binds. A kind with no constructor: [Resource kinds the file cannot create](#resource-kinds-the-file-cannot-create). A local stub starts from the kind's defaults; state the fields you need in the constructor and `apply` patches them right after `add`.

## Resource kinds the file cannot create

Constructors cover local queues, assets, buckets and connections; `remote.*` covers cloud queues, assets, buckets, processes and libraries no member binds. Any other kind (index, entity, choice set, trigger, app): create it with `uip solution resources add`, then declare it as `rawResource({ kind, name, … })` so `apply` counts it as declared, not `?`. `apply` never adds, edits or prunes a `rawResource` file.

**A connection is `connection()`, not `uip solution resources add`.** With a solution file, declare a connection a person signs in to after deploying like this, and `apply` creates it and patches the stub:

```ts
connection('SlackConn', { connectorKey: 'uipath-salesforce-slack', connectorVersion: '<CONNECTOR_VERSION>' }),
```

```bash
solution-sdk apply Billing.solution.ts --dry-run --no-refresh   # + resource  Connection/SlackConn (new, local: resources add, then edit …)
solution-sdk apply Billing.solution.ts
```

On `uip` 1.207.0 (its `solution-tool` 1.207.0) the stub `resources add` writes has an empty `authenticationType` and `connectorKey`, even with `--type`; deploy refuses it. Read the stub's `spec` rather than trust a CLI version. `apply` patches it for a `connection()`, and `check`, `apply` and `validate` report `SOLUTION_CONNECTION_NOT_DEPLOYABLE` for one nothing patches. The options and rules are in [Solution file and commands § `connection()`](solution-file-guide.md#connection-a-connection-the-deploy-creates). The [Virtualizable vs non-virtualizable](#virtualizable-vs-non-virtualizable-resources) rule, from the CLI generation, is for a solution with no solution file.

### `--source local` does not check the kind

Only queues, assets, buckets and connections can be virtual (created by the deploy); a connection is created as its `authenticationType` says ([Virtualizable vs non-virtualizable](#virtualizable-vs-non-virtualizable-resources)). Processes, apps, indexes and entities must already exist. `resources add --source local` does **not** enforce this: it prints `Result: Success` and writes a stub for any kind, and the deploy fails later. Catch it early:

- Refresh does not check a stub `add --source local` wrote: it skips one that covers a binding, and an unbound process or app gets only the unused-declaration warning. For a binding the Resource Catalog lacks, refresh warns `<kind> "<name>" not found in Resource Catalog.` (older CLIs: `not found in Orchestrator.`) and then, by kind:
  - **Kind deploy can create or link** (process, queue, asset, bucket, …): writes a stub; when the kind is linkable it adds `Link it before deploy: uip solution deploy config link <file> '<name>' --name <existing-name>`. Link that resource at deploy with `deploy config link` ([Link to an Existing Orchestrator Resource](pack-and-deploy.md#link-to-an-existing-orchestrator-resource)), or import it with `--source remote`.
  - **Kind deploy can neither create nor link** (an app binding without a type, appVersion, trigger, entity, …): newer CLIs write nothing and add `Not added: …`; deploy succeeds without it. Do not create a local stub for it. Check whether the catalog lists it yet (`uip solution resources list --kind <kind> --source remote --search '<name>' --output json`) and refresh again once it does. A stub an older refresh already wrote gets `Resource in the solution: … Remove it: uip solution resources remove '<key>'`; remove it before pack.
  - A connection never gets these: a declared connection gets `Connection <key> not found in Resource Catalog`, expected until the deploy creates it.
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

Declare what you imported this way with `rawResource()` too; `decompile` writes the exact form.

### Ambiguous remote match

`remote.*` imports refuse an ambiguous name with the CLI's candidate list; give `folderPath`. For a kind you import yourself (a connection, an entity), the CLI's own rules apply.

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

## Step 10: Remove a Resource

Delete it from `.resources(…)` and run `apply` (`- resource`, `resources remove <key>`). A resource no `apply` declared shows as `?`, and goes only with `--prune`. Two things undo a removal on the next refresh:

For a coded app, `resources remove` alone does not stick: the next `resources refresh` or `pack` adds the resource back from the app's `source/uipath_resources.ts`. Delete its `resource.<kind>(...)` call there too.

> Removing a resource does **not** delete the binding in any `bindings_v2.json` that still references it. The next `resources refresh` will re-import it. To make a removal stick, either fix the binding through the owning product (Maestro Flow / Case, Studio Web, agent code) or remove the project from the solution first.

## Step 11: Edit a Resource

Change the option in `.resources(…)` and run `apply` (`~ resource`). `apply` patches only the fields you state, re-reads the file and fails when a field did not land: `resources edit` reports `Success` for a property the kind does not accept (UiPath/cli#6714). An option the kind does not have fails when the file loads. A subtype cannot change (`SOLUTION_RESOURCE_TYPE_CHANGED`).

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

**With a solution file:** if the file states a field the pull changed (for example `queue('Q', { maxNumberOfRetries: 3 })`), the next `apply` plans `~` and patches it back. Update the file to the pulled value first. A field the file does not state is never compared.

## Debug or Run the Solution

**Debugging is not deploying.** To debug, run or test a solution, run its lead project (the one the user names, or the one that starts the process and calls the others) with that project type's debug command, after a `build`:

```bash
solution-sdk build <Name>.solution.ts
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

A pattern that would drop a project the `.uipx` lists is refused with `ErrorCode: invalid_argument` — take the project out of the solution file and `apply` instead. `uip codedapp push` reads the same `.uipignore`; `uip solution pack` does not.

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

## Field-tested gotchas

Durable CLI behaviors that have caught agents in practice. Treat each as a hard rule.

### Always verify state after every mutation

`apply` re-reads `.uipx` and the resource files after each command it runs and fails when the result is not what it planned. Still read its plan and its `ok` lines.

After a command you typed yourself (a `resources add` or `edit` for a `rawResource` kind), open the resource file and check the fields, or verify at the resource level:

```bash
uip solution resources list --source local --output json
```

### `bindings.json` vs `bindings_v2.json` — different files, different schemas

| File | Created by | Read by |
|---|---|---|
| `bindings.json` | `uipath init` (coded agent) | the agent at runtime |
| `bindings_v2.json` | `uip maestro flow new`, Maestro Case scaffold, `uip rpa build`, Studio Web (mirrors agent bindings up to solution root) | `uip solution resources refresh` |

Copying `bindings.json` → `bindings_v2.json` does **not** work — the schemas differ, and `resources refresh` will silently fail (`apply` catches it only for a queue, asset or bucket row that did not end as a resource file). Naive hand-authoring or copy-paste from `bindings.json` produces the opaque error `TypeError: Cannot read properties of undefined (reading 'toLowerCase')`. When a project's tooling already manages `bindings_v2.json` (Flow / Case / agent solutions), edit through that product's commands rather than the file directly, then run `solution-sdk build` to reconcile.

---

## Variations and Gotchas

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

### Per-user debug overwrites

`userProfile/<userId>/debug_overwrites.json` is per-user state (the `userId` is your UiPath user GUID). Refresh writes only your own entries; another user opening the bundled solution would have separate entries. The bundle (`.uis`) carries `userProfile/` for everyone who ran refresh; Studio Web picks the active user's at runtime.

The cloud folder of an import is recorded only there. That is how `apply` and `decompile` recognise a `remote.*` import, and why a teammate's clone has no entry for your imports.

### `upload` decides import or overwrite from what the cloud holds

The `SolutionId` in `.uipx` determines identity. Before uploading, the CLI probes Studio Web for that id:

- **Cloud has no solution with that id** → imported as new. This is the freshly `solution init`-ed flow. Studio Web assigns its own `SolutionId` — it never honors the one in the archive — so the CLI repoints the local `.uipx` to the assigned id and reports the rewrite under `Data.LocalSolutionIdUpdated` (`Path`, `From`, `To`). That link is what makes the next upload an update rather than a second cloud solution. The file is written only when the id actually changed.
- **Cloud already has that id** → overwritten in place under the same id. The solution's Studio Web version history is **kept** — history rows key on the solution id, which does not change. The contents being replaced are recorded first as a restorable version (`Data.SnapshotCreated: true`), so an overwrite is recoverable. The local `.uipx` is not touched.

The probe covers the whole organization. Studio Web solutions do not belong to a tenant, so switching tenants with `uip login tenant set` does not change which solution an upload overwrites.

`--no-snapshot` suppresses that recording. Anything edited **in Studio Web** since the last upload is then lost with no way back; local files are never affected.

`--force` asserts that the solution exists — it is not a request to replace history. Not normally needed: a plain upload overwrites an existing cloud solution on its own. Use it when the probe cannot run, since the probe needs read access to the solution. When that solution is gone, the upload fails with `ErrorCode: not_found` (exit 1, `Retry: RetryWillNotFix`) rather than importing a duplicate. With no `SolutionId` bundled it changes nothing: the upload imports as new.

A direct `.uis` upload has no local `.uipx` to read, so the CLI takes the `SolutionId` out of the archive (`SolutionStorage.json`, root `.uipx` as fallback, GUID-shaped values only). Re-uploading a `.uis` produced by `uip solution download` therefore updates the solution it came from instead of minting a `"<name> 1"` copy each time. An archive carrying no usable id imports as new.

<!--skill-flavor:upload-as-new:start-->
To upload as an unrelated new cloud solution rather than overwriting, for example a second copy of a solution in the same org, start a new solution file in a new folder, or replace the `SolutionId` in the local `.uipx` with a fresh GUID and re-run `upload` — removing the field entirely fails `.uipx` validation.
<!--skill-flavor:upload-as-new:end-->

After an upload that imported the solution (`Data.LocalSolutionIdUpdated`), `check` reports `SOLUTION_ID_MISMATCH` with the new id: copy it into `solution(…, { id })`.

### `delete` uses the solution UUID, not the name

Get the UUID from `upload` output or Studio Web -- the name string is not accepted.

---

## Related

- [Pack and deploy](pack-and-deploy.md): next step, pack, publish and deploy the solution
- [Scenarios](scenarios.md): deploy-side failures and edge cases
- [Solution overview](solution-overview.md): what a solution is and the files on disk
