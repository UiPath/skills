# Process Tool Capability

Tools that call a runnable process — RPA workflows, agents, API workflows, agentic processes (process orchestration), or Maestro Flows. All process tools share the `$resourceType: "tool"` envelope; the `type` field selects the subtype.

For Integration Service connector tools (separate capability), see [../integration-service/integration-service.md](../integration-service/integration-service.md). For built-in tools that ship pre-built (e.g. `analyze-attachments`), see [../built-in-tools/built-in-tools.md](../built-in-tools/built-in-tools.md) — those use `type: "internal"` and need no solution-level files.

For tools the **client** executes rather than the server — user forms, host-app data or actions — see [../client-side-tools/client-side-tools.md](../client-side-tools/client-side-tools.md); those use `type: "clientSide"` and are **conversational agents only**.

## When to Use

- Agent needs to invoke an RPA process, another agent, an API workflow, an agentic process, or a Maestro Flow
- Target lives in the **same solution** (`Source: "Local"` from discovery) or is **already deployed in Orchestrator** (`Source: "Remote"`)

## Subtypes

| `type` (resource.json) | Calls | Process declaration directory | Schema flavor |
|---|---|---|---|
| `process` | RPA process (XAML) | `process/process/` | Raw .NET — `inputArgumentsSchema` / `outputArgumentsSchema` |
| `agent` | Low-code autonomous agent / coded agent | `process/agent/` | JSON Schema — `inputArgumentsSchemaV2` / `outputArgumentsSchemaV2` |
| `api` | API workflow | `process/api/` | JSON Schema — V2 fields |
| `processOrchestration` | Agentic process / process orchestration | `process/processOrchestration/` | JSON Schema — V2 fields |
| `flow` | Maestro Flow | `process/flow/` | JSON Schema — V2 fields (deployed Flow); the Flow's own variables (in-solution Flow project) — see [§ Maestro Flow as a Tool](#maestro-flow-as-a-tool) |

**Local and external resources follow the same flow.** Discovery, `resource.json` shape, validation, and refresh are identical. The only difference is the `location` value written into `resource.json`: `"solution"` for local (in-solution) resources, `"external"` for resources already deployed in Orchestrator.

## Discovery

Two `uip` calls — identity from `resource list`, full configuration from `resource get`.

### 1. Find the process

Two supported invocations — pick one based on where you're looking:

**Local (in-solution):**

```bash
uip solution resources list --solution-folder <SOLUTION_DIR> --source local --output json
```

`<SOLUTION_DIR>` is the folder containing the `.uipx`. Empty `Data` for a process the user says is in the solution means the wrong folder — see [../../project-lifecycle.md § Resource Discovery](../../project-lifecycle.md#resource-discovery). Never fall back to `--source remote` for it.

**Remote (Orchestrator / RCS):**

```bash
uip solution resources list --source remote --kind Process --search "<NAME>" --output json
```

> **`--kind` and `--search` only work with `--source remote`.** With `--source local` or `--source all` (default), both flags must be omitted — list everything and filter `.Data[]` client-side by `Kind` and `Name`.

Response wrapper: `{Result, Code: "ResourceList", Data: [...]}` — parse `.Data[]`.

`--source` selects where the resource lives:

- `local` — resources already in the solution. No `--kind` / `--search`.
- `remote` — only Orchestrator / RCS. Supports `--kind` / `--search`.
- `all` (default) — both local and remote. No `--kind` / `--search`.

The row's `Source` field (`"Local"` or `"Remote"`) determines the `location` value for `resource.json`.

Per entry:

| Field | Use as |
|-------|--------|
| `Source` | `"Local"` → `location: "solution"`. `"Remote"` → `location: "external"`. |
| `Key` | Release Key GUID. Used as `referenceKey` in the agent resource and as the argument to step 2. |
| `Name` | Process display name → `properties.processName` and binding `name`. |
| `Kind` | `"Process"` on remote rows, `"process"` on local rows — compare case-insensitively. |
| `Type` | Maps 1:1 to the agent resource `type`: `"process"` / `"agent"` / `"api"` / `"processOrchestration"` / `"flow"`. A deployed Maestro Flow returns `"Flow"` (capital F) — write `"flow"` in `resource.json`. |
| `Folder` | Literal folder path → `properties.folderPath` and binding `folderPath`. Local resources typically return `"solution_folder"` (their declared folder in the solution); external resources return the literal Orchestrator folder (e.g., `"Shared/Sales"`). Refresh resolves RCS by `(name, folderPath)`, so this disambiguates same-named processes. |
| `FolderKey` | Folder GUID. Refresh handles folder resolution; you don't pass it yourself. |

When the same `Name` repeats in one folder, pick by `Key`.

### 2. Get the resource configuration

```bash
uip solution resources get <KEY> --output json
```

Response wrapper: `{Result, Code: "ResourceConfiguration", Data: {...}}`. `Data` is the solution-level resource declaration.

#### `Data.spec` — process declaration

`uip solution resources get` prints these keys in PascalCase (`Data.Spec.Type`, `Data.Spec.InputArgumentsSchemaV2`); the solution-level declaration file on disk uses camelCase (`spec.type`, `spec.inputArgumentsSchemaV2`). Match the keys below case-insensitively.

| Field | Use as |
|-------|--------|
| `name` | Display name. |
| `type` | PascalCase here (`Process` / `Agent` / `Api` / `ProcessOrchestration` / `Flow`); lowercase the first letter when copying into the agent-level `resource.json` (`ProcessOrchestration` → `processOrchestration`). |
| `package.name` / `package.key` | Package identity. Refresh writes the package decl from this. |
| `entryPointUniqueId` / `entryPointName` | Entry point IDs. Refresh embeds these in the solution-level decl. |
| `inputArgumentsSchemaV2` | JSON Schema string (Agent / API / Agentic / deployed Flow). Parse → agent-level `inputSchema`. |
| `outputArgumentsSchemaV2` | JSON Schema string. Parse → agent-level `outputSchema`. |
| `inputArgumentsSchema` / `outputArgumentsSchema` | Raw .NET type arrays for RPA. Map .NET types to JSON Schema per [solution-files.md § How to Get the Values](solution-files.md#how-to-get-the-values). |
| `entryPoints` | Already-serialized JSON array string. Refresh writes it verbatim. |
| RPA-only spec: `jobPriority`, `jobRecording`, `duration`, `frequency`, `quality`, `remoteControlAccess`, `targetFrameworkValue` | Refresh copies into the RPA decl. |
| Agent-only spec: `agentMemory`, `targetRuntime`, `environmentVariables` | Refresh copies into the agent decl. |

If both V2 and raw schemas are absent, the deployed process truly has no arguments — leave the agent-level schemas as empty objects.

#### Optional: `--include-dependencies`

```bash
uip solution resources get <KEY> --include-dependencies --output json
```

Wrapper changes to `Code: "ResourceConfigurations"` with `Data.resources[]` containing the process plus each dependency (the package, `kind: "package"`).

## Tool resource.json Shape

**Path:** `<AGENT_NAME>/resources/{ToolName}/resource.json`

```jsonc
{
  "$resourceType": "tool",
  "name": "MyProcess",
  "description": "What this tool does (shown to LLM for tool selection)",
  "location": "external",       // "solution" if Source: "Local", "external" if Source: "Remote"
  "type": "process",            // "process" | "agent" | "api" | "processOrchestration" | "flow"
  "inputSchema": {
    "type": "object",
    "properties": { "param1": { "type": "string" } },
    "required": ["param1"]
  },
  "outputSchema": {
    "type": "object",
    "properties": { "result": { "type": "string" } }
  },
  "settings": {},
  "guardrail": {
    "policies": []              // Must always be present and empty — required for backward-compatible solution loading
  },
  "properties": {
    "processName": "MyProcess",
    "folderPath": "Shared/Sales",     // Literal Folder from `resource list`. Local: typically "solution_folder". External: literal Orchestrator folder.
    "exampleCalls": []                // Required
  },
  "id": "<uuid>",               // Stable; generate once, never change
  "referenceKey": "<release-key-guid>", // Lowercase `Key` GUID from `resource list`
  "isEnabled": true,
  "argumentProperties": {}
}
```

**Only `location` differs between local and external tools.** All other fields follow the same rules:

| Field | Source | Same rule for local & external |
|---|---|---|
| `type` | `Type` from `resource list`, copied as returned — except `Flow` → `flow` | yes |
| `referenceKey` | lowercase `Key` GUID from `resource list` | yes |
| `properties.folderPath` | literal `Folder` from `resource list` | yes |
| `properties.exampleCalls` | required (can be `[]`) | yes |
| `inputSchema` / `outputSchema` | parsed from `Data.spec.inputArgumentsSchemaV2` / `outputArgumentsSchemaV2` (or .NET-mapped raw schemas for RPA). Local projects (`Source: "Local"`) return neither — parse the `Data.Spec.EntryPoints` JSON string and use the matching `entryPoints[].input` / `.output` (same content as the project's `entry-points.json`). See [Copy the process schema exactly](#copy-the-process-schema-exactly). A local Flow project has no `EntryPoints` either — build its schemas per [§ Maestro Flow as a Tool](#maestro-flow-as-a-tool) | yes |

### Copy the process schema exactly

Copy the process's `input` / `output` schemas into the tool's `inputSchema` / `outputSchema` verbatim — same properties, types, `$ref`s, `definitions`, and `required` lists. Do not add, remove, or rename properties, and do not add or change `required` (an output schema with no `required` stays without one). Only `description` text may be added or edited. The template above shows a `required` list only as an example; take it from the process, not from the template.

## Maestro Flow as a Tool

`type: "flow"` uses the same envelope, discovery commands, and refresh steps as the other subtypes. What differs:

| | Deployed Flow (`Source: "Remote"`) | Flow project in the same solution (`Source: "Local"`) |
|---|---|---|
| `resources list` row | `Kind: "Process"`, `Type: "Flow"` | `Kind: "process"`, `Type: "flow"`, `Folder: "solution_folder"` |
| `type` in `resource.json` | `"flow"` | `"flow"` |
| Input / output contract | `Data.Spec.InputArgumentsSchemaV2` / `Data.Spec.OutputArgumentsSchemaV2` from `resources get` | Not in `Data.Spec` — for a Flow project it carries no schema and no entry-point fields. Read the Flow's variables instead (below) |
| `uip solution resources refresh` writes | `resources/solution_folder/process/flow/<Name>.json` (`resource.type: "flow"`, `spec.type: "Flow"`), `resources/solution_folder/package/<PackageName>.json`, and the `debug_overwrites.json` entry | Nothing new — `process/flow/<Name>.json` and `package/<Name>.json` already exist from the Flow project's registration with the solution |

**Deployed Flow.** `Data.Spec.EntryPoints` lists the Flow's trigger entry point plus one entry per inline agent inside the Flow. Take the tool contract from the top-level `InputArgumentsSchemaV2` / `OutputArgumentsSchemaV2` — they describe the entry point named by `Data.Spec.EntryPointName` — not from an inline-agent entry.

**Flow project in the same solution.** The tool starts the Flow's **default entry point**: the trigger node with `inputs.isDefaultEntryPoint: true` in the `.flow` file's `nodes[]`, or the first trigger node when none is marked. Read the Flow's variables from `variables.globals[]` in the `.flow` file (read-only — changing the Flow belongs to the `uipath-maestro-flow` skill). The packed default entry point takes and returns only these:

| Variable | Goes in |
|---|---|
| `direction: "in"` with `triggerNodeId` = the default entry point's trigger node | `inputSchema.properties.<id>` |
| `direction: "in"` with `triggerNodeId` = another trigger node | Neither — input of a different entry point |
| `direction: "in"` without `triggerNodeId` | Neither — dropped when the Flow is packed |
| `direction: "out"` | `outputSchema.properties.<id>` |
| `direction: "inout"` | Neither — internal Flow state |

Build each property from the variable's `type`:

| `type` | Property |
|---|---|
| `string`, `number`, `integer`, `boolean` | `{ "type": "<type>", "description": "<description>" }`. Any other scalar type → `"type": "string"` |
| `object`, `array` | When the variable has a `schema`, the property is that `schema` — its `properties` / `items` included — without the `$schema` key, plus the `description`; a nested `"type": "file"` becomes the `job-attachment` `$ref` (last row). No `schema` → `{ "type": "<type>", "description": "<description>" }` |
| `jsonSchema` | The property is the variable's `body` (a JSON Schema), without the `$schema` key. Never write `"type": "jsonSchema"` |
| `file` | `{ "$ref": "#/definitions/job-attachment" }` plus the `job-attachment` definition ([agent-definition.md § File Attachments](../../agent-definition.md#file-attachments-job-attachment)) |

Each schema is `{ "type": "object", "properties": { … } }` with no top-level `required` list — the packed entry point has none. No matching variable → `{ "type": "object", "properties": {} }`. These schemas are built, not copied, so [Copy the process schema exactly](#copy-the-process-schema-exactly) does not apply to them.

**The Flow must end when it fails.** Maestro keeps a faulted Flow run open for a retry, so its job stays `Running` and the agent stays `Suspended` with no error and no timeout. Check before adding a Flow as a tool:

- **Flow project in the same solution:** each step that can fail has an error path to an End that fills an `error` output. The path can be the step's own, or that of the sub-flow or loop that contains it. If one is missing, tell the user the agent can hang. Changing the Flow belongs to the `uipath-maestro-flow` skill, and changing one the user did not ask you to touch needs their OK.
- **Deployed Flow:** its steps are not visible here. If its outputs have no `error`, or nobody can confirm how it handles failures, tell the user the agent may hang.

When the Flow has an `error` output, tell the agent in its system prompt to report it when it is not empty.

**An agent that is already waiting** resumes when the faulted run is retried and finishes, or is canceled. Find the run by the deployed Flow's process key (`Key` in `uip or processes list`), and match its start time to the agent's job:

```bash
uip maestro flow instances list --status Faulted --process-key "<PROCESS_KEY>" --folder-path "<FOLDER_PATH>" --output json
uip maestro flow instances incidents "<INSTANCE_ID>" --folder-path "<FOLDER_PATH>" --output json
```

Read why it faulted, then name the run to the user and get their OK for one of these. Retry only when the cause is gone; canceling ends the run for good:

```bash
uip maestro flow instances retry "<INSTANCE_ID>" --folder-path "<FOLDER_PATH>" --output json
uip maestro flow instances cancel "<INSTANCE_ID>" --folder-path "<FOLDER_PATH>" --output json
```

**Write `"type": "flow"` in lowercase.** Copying the remote row's `Type: "Flow"` verbatim fails `uip agent validate` with `resource.json: Invalid input`.

> Agent Builder offers Flows in its tool picker only on tenants where the Flow tool is enabled. A Flow missing from the picker is not a reason to change the resource: the `resource.json` shape, `uip agent validate`, and `uip solution resources refresh` do not depend on the picker.

## Solution-Level Files

**Auto-generated by `uip agent refresh` + the solution's resource refresh.** After creating the agent-level `resource.json`:

1. Run `uip agent refresh` — regenerates `entry-points.json` and `bindings_v2.json` with a `resource: "process"` binding.
2. Run `uip agent validate` — read-only check. Fails with `AgentValidationOutdated` if refresh is needed.
<!--skill-flavor:process-refresh-step:start-->
3. Refresh the solution's resources with the `uipath-solution` skill — for each Process binding, looks up the matching resource (in RCS for remote, in the solution for local) and writes:
<!--skill-flavor:process-refresh-step:end-->
   - `resources/solution_folder/process/<type_dir>/<ToolName>.json` (declaration)
   - `resources/solution_folder/package/<PackageName>.json` (package declaration)
   - an entry in `userProfile/<userId>/debug_overwrites.json` with real `folderKey`, `folderFullyQualifiedName`, and `folderPath` so Studio Web can resolve the process at runtime. An entry missing `folderFullyQualifiedName` or `folderPath` will cause "Could not find process for tool '<name>'" — refresh from current uipcli populates both correctly.

For in-solution agents already registered with the parent solution — auto-registered by `uip agent init` (when run from inside a solution directory; verify via `Data.SolutionRegistration.Status` = `Registered` / `AlreadyRegistered`) or by the register hand-off to the `uipath-solution` skill — the package + process declarations are pre-existing; refresh resolves the binding against them.

**Type-to-directory mapping for process declarations:**

| `Data.spec.type` (from `resource get`) | Agent resource `type` | `spec.type` | Process declaration directory |
|---|---|---|---|
| `Process` | `process` | `Process` | `process/process/` |
| `Agent` | `agent` | `Agent` | `process/agent/` |
| `Api` | `api` | `Api` | `process/api/` |
| `ProcessOrchestration` | `processOrchestration` | `ProcessOrchestration` | `process/processOrchestration/` |
| `Flow` | `flow` | `Flow` | `process/flow/` |

**Hand-authoring fallback** — when refresh cannot run (offline, missing RCS match, custom deployment), see [solution-files.md](solution-files.md) for the full Templates A (RPA) and B (Agent / API / Agentic), package declaration, and debug_overwrites templates. Maestro Flow declarations have no hand-authoring template — only refresh writes them. If refresh cannot run for a Flow tool, stop and tell the user it is required; do not adapt Template B.

## Walkthrough

```bash
# 1. Scaffold solution + agent per [project-lifecycle.md § End-to-End Example](../../project-lifecycle.md#end-to-end-example--new-standalone-agent).

# 2. Discover the process
# Remote: --kind / --search supported server-side.
uip solution resources list --source remote --kind Process --search "<NAME>" --output json
# Local: --kind and --search NOT supported — list, then filter .Data[] client-side.
uip solution resources list --solution-folder <SOLUTION_DIR> --source local --output json
# Parse .Data[]. Each entry: Source, Key, Name, Kind, Type, Folder, FolderKey.
# Source: "Local" → location: "solution". "Remote" → location: "external".
# Use Key as referenceKey, Name as processName, Type for the agent-level type
# (copied as returned, except a deployed Maestro Flow's "Flow" → "flow"),
# Folder as properties.folderPath.

# 3. Pull the full configuration
uip solution resources get <KEY> --output json
# Parse .Data.spec for:
#   inputArgumentsSchemaV2 / outputArgumentsSchemaV2  → JSON Schema strings (Agent / API / Agentic / deployed Flow)
#   inputArgumentsSchema   / outputArgumentsSchema    → raw .NET arrays (RPA)
#   EntryPoints (Local projects)                      → JSON string; entryPoints[].input / .output
#   (Local Flow project: no schema fields — see § Maestro Flow as a Tool)
#   package.name / package.key, entryPointUniqueId / entryPointName
```

Then create the agent-level resource file at `<AGENT_NAME>/resources/<TOOL_NAME>/resource.json` per § Tool resource.json Shape. Set `location` from the row's `Source`, `type` from `Type` (`Flow` → `flow`), `folderPath` from `Folder`, `referenceKey` from `Key`, schemas from `Data.spec.inputArgumentsSchemaV2` / `outputArgumentsSchemaV2` (or raw .NET arrays for RPA, or `Data.Spec.EntryPoints` for Local projects), copied exactly per [Copy the process schema exactly](#copy-the-process-schema-exactly). For a local Flow project, build the schemas from the Flow's variables per [§ Maestro Flow as a Tool](#maestro-flow-as-a-tool).

```bash
# 4. Configure agent.json (system prompt, model, schemas)

# 5. Refresh — regenerates entry-points.json and bindings_v2.json.
uip agent refresh "<AGENT_NAME>" --output json

# 6. Validate — read-only check.
uip agent validate "<AGENT_NAME>" --output json

# 7. Refresh solution resources — resolves each Process binding and produces
#    `resources/solution_folder/process/<type>/<Name>.json`,
#    `resources/solution_folder/package/<PackageName>.json`, and an entry in
#    `userProfile/<userId>/debug_overwrites.json`. No hand-authoring needed.
<!--skill-flavor:process-refresh-command:start-->
# refresh the solution's resources with the uipath-solution skill
<!--skill-flavor:process-refresh-command:end-->
# 8. Upload (bundles the solution directory itself)
uip solution upload . --output json
```

## Multi-Agent Solution Example

When two agent projects in the same solution call each other (parent-tool topology), use the unified flow with a `--source local` discovery:

```bash
# 1. Scaffold the solution per project-lifecycle.md.
# 2. Add a second agent. When run from inside the solution directory,
#    `uip agent init` auto-registers the project with the parent `.uipx`
#    (confirm via `Data.SolutionRegistration.Status` in the response).
<!--skill-flavor:process-register-tool-agent:start-->
#    Then register the agent project with the uipath-solution skill, even when
#    init already registered it, so the solution skill can record it; skip it
#    for `OptedOut` (`--skip-solution-registration` was passed on purpose).
uip agent init "ToolAgent" --output json
# register the agent project ToolAgent with the uipath-solution skill
<!--skill-flavor:process-register-tool-agent:end-->
# Registration creates resources/solution_folder/package/ToolAgent.json and
# resources/solution_folder/process/agent/ToolAgent.json automatically.

# 3. From ParentAgent, add ToolAgent as a tool — discovery via the unified flow.
# `--source local` accepts neither --kind nor --search; list then filter client-side.
uip solution resources list --solution-folder <SOLUTION_DIR> --source local --output json
# Pick the row with Kind "process" (case-insensitive) and Name="ToolAgent", then:
uip solution resources get <KEY> --output json
# Then create ParentAgent/resources/ToolAgent/resource.json with location: "solution".

# 4. Refresh and validate both agents, then bundle/upload as usual.
uip agent refresh  ParentAgent --output json
uip agent validate ParentAgent --output json
uip agent refresh  ToolAgent --output json
uip agent validate ToolAgent --output json
```

UUID cross-references between `SolutionStorage.Projects[].ProjectId`, `package/<ToolAgent>.json.projectKey`, and `process/agent/<ToolAgent>.json.projectKey` are auto-managed by project registration (`uip agent init` auto-registration, or the register hand-off to the `uipath-solution` skill) and `uip agent refresh` — do not hand-edit. See [../../solution-resources.md](../../solution-resources.md) § UUID Cross-References.

## Gotchas

See [../../critical-rules/critical-rules.md](../../critical-rules/critical-rules.md) Critical Rules 11, 12, 13. Anti-patterns 7, 8, 18, and 24 also apply. For `type: "flow"`, [§ Maestro Flow as a Tool](#maestro-flow-as-a-tool) applies on top.

## References

- [solution-files.md](solution-files.md) — hand-authored Templates A/B + package + debug_overwrites + How to Get the Values
- [../../solution-resources.md](../../solution-resources.md) § Refresh Mechanics, § UUID Cross-References
- [../../project-lifecycle.md](../../project-lifecycle.md) § Resource Discovery
- [../../agent-definition.md](../../agent-definition.md) § Resources Convention
