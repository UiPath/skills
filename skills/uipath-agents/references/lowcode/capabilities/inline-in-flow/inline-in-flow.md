# Inline Agent in a Flow

Walkthrough for embedding a low-code autonomous agent directly inside a flow project. The agent lives as a UUID-named subdirectory inside the flow project and is published with the parent flow.

Flow authoring itself is the responsibility of the `uipath-maestro-flow` skill — this file covers only the inline-agent side (creating the agent subdirectory, configuring it, and the shape of the `uipath.agent.autonomous` flow node that references it).

<!--skill-flavor:flow-sdk-inline-agent-gate:start-->
**Builder-SDK Flow projects (`.flow.ts`) — the default:** the agent is one `inlineAgent({...})` step in `<Name>.flow.ts`, and `compile` emits the flow node and the `<source>/agent.json` sidecar — see [inline-agent.md](../../../../../uipath-maestro-flow/references/inline-agent.md). The directory, `agent.json` and node JSON steps below apply to a JSON-authored `.flow`.

<!--skill-flavor:flow-sdk-inline-agent-gate:end-->
## Which file is the source

A `uipath.agent.autonomous` node that carries `inputs.systemPrompt` or `inputs.userPrompt` is the agent's source. A Studio Web canvas save writes them, and so does a current builder-SDK compile. A flow compiled by an older SDK has a shell node, with the prompts only in `agent.json`.

- For a node with prompts, the runtime reads the node before `agent.json`, so an `agent.json` edit does not reach the agent, and `uip maestro flow pack` and `debug` rebuild `<projectId>/` from the node, overwriting it.
- A newer `uip` refuses such an agent with `not_supported` in the `uip agent` commands that read or write its folder: `refresh`, `validate`, `debug`, `review`, `tool list`, `memory add`/`list`/`remove` and `eval run start`. Follow the error's `Instructions` (a flow command or Studio Web). `init`, `model`, `guardrails`, `memory item *` and eval set and evaluator editing still work.
- Make the change in `.flow.ts` on the `inlineAgent({...})` step instead: compile it, or for a canvas-saved flow decompile and merge, which carries it onto the node; see [inline-agent.md](../../../../../uipath-maestro-flow/references/inline-agent.md).
- A shell node keeps `agent.json` as the source. The manual steps below write one.
- Tool nodes follow their agent. A process, agent, API, flow, Process Orchestration or function tool node of an agent with prompts carries the tool's settings, and pack and debug rebuild its `resources/<RES_UUID>/resource.json` from that node: change the tool in `.flow.ts` too.

## When to Use

- Agent is tightly coupled to this specific flow
- No need for separate versioning, evaluation, or reuse across flows
- Fastest to set up — no separate agent project required

## Standalone vs Inline

| Aspect | Standalone | Inline |
|--------|-----------|--------|
| Location | Own project in solution | Subdirectory inside flow project, named by projectId (UUID) |
| Files | agent.json, entry-points.json, project.uiproj, flow-layout.json, evals/ | agent.json, flow-layout.json (`{}`), evals/eval-sets/ (empty), features/, resources/ |
| Lifecycle | Independent publish | Published with parent flow |
| Best for | Agent runs on its own or is referenced externally | Agent is a step within a flow |

## Inline Agent Directory Structure

An inline agent lives in a subdirectory named after its `projectId` (a UUID). It contains `agent.json`, an empty `flow-layout.json`, and empty scaffold directories:

```
<FlowProject>/
├── <FlowName>.flow
├── project.uiproj              # Flow's project file
├── <projectId-uuid>/           # Inline agent subdirectory (UUID as folder name) ← inputs.source points here
│   ├── agent.json              # Agent definition (same schema as standalone — see ../../agent-definition.md)
│   ├── flow-layout.json        # Empty: {}
│   ├── evals/
│   │   └── eval-sets/          # Empty (no evaluators for inline agents)
│   ├── features/               # Empty
│   └── resources/              # Agent resources (tools, contexts, escalations)
└── ...
```

### Key differences from standalone agent

- **Folder name** is the agent's `projectId` UUID, not a human-readable name
- **`flow-layout.json`** is an empty JSON object `{}`
- **No `entry-points.json`** — the flow handles entry points
- **No `project.uiproj`** — governed by the parent flow project
- **`evals/`** contains only the `eval-sets/` subdirectory (empty) — no evaluators
- Has a root-level `guardrails: []` field
- No `metadata.targetRuntime`

## Creating an Inline Agent

### Option A: CLI command (recommended)

```bash
uip agent init "<FlowProjectDir>" --inline-in-flow --output json
```

This generates a UUID for the `projectId`, creates the subdirectory `<FlowProjectDir>/<uuid>/`, and scaffolds `agent.json`, `flow-layout.json`, and empty directories.

> The scaffold sets `settings.model: "gpt-4o-2024-11-20"` (stale) and empty prompts. **Override the model** (`uip agent model list` → [model-selection-guide.md](../../model-selection-guide.md)) and write robust prompts ([prompting/agent-prompting-guide.md](../../prompting/agent-prompting-guide.md)) before validating.

### Option B: Manual creation

#### Step 1: Start with an existing flow project

The flow project must already exist.

#### Step 2: Generate a UUID and create the agent subdirectory

Generate a unique UUID (e.g., `5029c8a8-799b-426a-803f-c4ec75255439`). Create a directory with that UUID as the name inside the flow project.

#### Step 3: Create agent.json

For a shell node only; a node with prompts is the source instead ([§ Which file is the source](#which-file-is-the-source)).

Same schema as a standalone agent (see [../../agent-definition.md](../../agent-definition.md)), with these conventions:
- `projectId` matches the folder name UUID
- `inputSchema.properties`: one `<triggerNodeId>__output__<global>` key per flow input — **mandatory**. See [§ Wiring Flow Inputs Into an Inline Agent](#wiring-flow-inputs-into-an-inline-agent-required).
- `messages[].content`: reference inputs as `{{input.<triggerNodeId>__output__<global>}}` (the `input.` form). Then run `uip agent refresh` to regenerate `contentTokens` from `content` — don't hand-author them. See [§ Wiring Flow Inputs Into an Inline Agent](#wiring-flow-inputs-into-an-inline-agent-required).
- `guardrails: []` at root level — can be populated with guardrail objects. See [../guardrails/guardrails.md](../guardrails/guardrails.md)
- No `metadata.targetRuntime` field

Example:
```json
{
  "version": "1.1.0",
  "settings": {
    "model": "anthropic.claude-sonnet-4-6",
    "maxTokens": 16384,
    "temperature": 0,
    "engine": "basic-v2",
    "maxIterations": 25,
    "mode": "standard"
  },
  "inputSchema": { "type": "object", "properties": {} },
  "outputSchema": {
    "type": "object",
    "properties": {
      "content": { "type": "string", "description": "Output content" }
    }
  },
  "metadata": {
    "storageVersion": "50.0.0",
    "isConversational": false,
    "showProjectCreationExperience": false
  },
  "type": "lowCode",
  "guardrails": [],
  "messages": [
    { "role": "system", "content": "", "contentTokens": [] },
    { "role": "user", "content": "", "contentTokens": [] }
  ],
  "projectId": "5029c8a8-799b-426a-803f-c4ec75255439"
}
```

#### Step 4: Create flow-layout.json

```json
{}
```

#### Step 5: Create empty directories

```
evals/eval-sets/
features/
resources/
```

## Advanced Inline Agent

An inline agent runs on the advanced harness when its `agent.json` has `settings.mode: "advanced"`. Rules: [../../agent-definition.md](../../agent-definition.md) § Advanced Agents. Guardrails allowed: see [../guardrails/guardrails.md](../guardrails/guardrails.md) § Advanced Agents. Attach no memory space.

- **Builder-SDK flow (`.flow.ts`):** set `mode: 'advanced'` on `inlineAgent()`; `compile` writes the sidecar. Guardrails there need the SDK check in [inline-agent.md](../../../../../uipath-maestro-flow/references/inline-agent.md#advanced-harness).
- **JSON `.flow`:** edit `settings` in `<FlowProjectDir>/<projectId>/agent.json` directly, then refresh and validate as below.

## Wiring Flow Inputs Into an Inline Agent (required)

**The CLI does not derive the input wiring** — you author it; `refresh` only regenerates `contentTokens` from `content` (it does not fill `inputSchema` or `agentInputVariables`). `flow validate` *does* catch a prompt↔schema mismatch (a `{{input.K}}` that's malformed or names a key not in `inputSchema`), but **not** a missing/wrong node `agentInputVariables` binding — that delivery gap surfaces only at `flow debug`.

This skill authors the **`agent.json` side** (flatten rule: `$vars.<trigger>.output.<var>` → `<trigger>__output__<var>`):
- `inputSchema.properties` — one `<trigger>__output__<var>` key per input (mandatory; binds the delivered `JobArguments` into the agent's `input`). Empty schema → the agent sees the literal `input.<key>` token even when the value arrived.
- `messages[].content` — reference each input as `{{input.<trigger>__output__<var>}}` (the `input.` form, **not** `$vars`), plus a real system prompt. `content` is the source of truth; run `uip agent refresh` to generate the matching `contentTokens` from it (don't hand-author them).

```json
"inputSchema": { "properties": {
  "start__output__disputeSummary": { "type": "string", "description": "Bound from $vars.start.output.disputeSummary" }
} },
"messages": [{ "role": "user",
  "content": "Write a billing resolution email for this dispute:\n{{input.start__output__disputeSummary}}" }]
```

<!--skill-flavor:flow-sdk-prompt-wiring:start-->
The **flow side** is authored through the `uipath-maestro-flow` skill. In a builder-SDK (`.flow.ts`) project it is one `inlineAgent({ ..., userPrompt: '… {{input.<name>}} …', inputs: { <name>: <flow expression> } })` step: `compile` emits the node, its input bindings and the `agent.json` sidecar, so none of that is written by hand — see [inline-agent.md](../../../../../uipath-maestro-flow/references/inline-agent.md).
<!--skill-flavor:flow-sdk-prompt-wiring:end-->

## Refresh and Validate Inline Agent

```bash
uip agent refresh "<FlowProjectDir>/<projectId>" --inline-in-flow --output json
uip agent validate "<FlowProjectDir>/<projectId>" --inline-in-flow --output json
```

`--inline-in-flow` skips the `entry-points.json` / `project.uiproj` checks. In inline mode `refresh` regenerates `messages[].contentTokens` (from `content`) and `bindings_v2.json` — **not** `entry-points.json` (standalone only). `validate` is read-only (it flags `contentTokens` drift but doesn't repair it — fix by re-running `refresh`).

<!--skill-flavor:flow-sdk-inline-agent-debug:start-->
**Verify with a real run:** the end-to-end check (run `uip maestro flow debug` and confirm the agent resolves its input rather than echoing the literal `{{input.<name>}}` token) is owned by the `uipath-maestro-flow` skill — see [operate.md](../../../../../uipath-maestro-flow/references/operate.md).
<!--skill-flavor:flow-sdk-inline-agent-debug:end-->

For inline agents with external capabilities (tools, contexts, memory spaces, or escalations), pass `--bindings-target` to **`refresh`** after all flow graph edits:

```bash
uip agent refresh "<FlowProjectDir>/<projectId>" --inline-in-flow \
  --bindings-target "<FlowProjectDir>/bindings_v2.json" --output json
```

`--bindings-target` propagates the inline agent's bindings (process, connection, index, memorySpace, app, etc.) into the flow project's `bindings_v2.json`. This is required for `uip solution resources refresh` to discover the bindings and create solution-level resource files. Never hand-edit `bindings_v2.json`.

<!--skill-flavor:flow-sdk-inline-agent-ordering:start-->
> **Builder-SDK Flow projects (`.flow.ts`):** the `inlineAgent({...})` step in `<Name>.flow.ts` IS the flow node, and `compile` emits it, its edges and the `<source>/agent.json` sidecar — see [inline-agent.md](../../../../../uipath-maestro-flow/references/inline-agent.md). Nothing is added to the compiled `.flow` by hand; the ordering rule below applies to a JSON-authored `.flow`.
<!--skill-flavor:flow-sdk-inline-agent-ordering:end-->

## Flow Wiring

<!--skill-flavor:flow-sdk-inline-agent-wiring:start-->
In a builder-SDK (`.flow.ts`) project, hand the agent's intent to the `uipath-maestro-flow` skill: it authors one `inlineAgent({...})` step and compiles, and that emits the `uipath.agent.autonomous` node and its edges. See [inline-agent.md](../../../../../uipath-maestro-flow/references/inline-agent.md).

The node JSON in § Flow Node Structure below is the compiled shape — for reading an emitted `.flow`, never for writing one.
<!--skill-flavor:flow-sdk-inline-agent-wiring:end-->

## Inline-in-Flow Resource Paths

Inline-agent resources — `tool`, `context`, `escalation` — share one path convention. Memory spaces are features, not `resources/` files.

- For a node with prompts ([§ Which file is the source](#which-file-is-the-source)), a newer `uip` refuses `memory add`, `list` and `remove` with `not_supported`. Attach the memory space in Studio Web, which adds a `uipath.agent.resource.memory.*` node; if that is not an option, stop and report it.
- For a shell node, add memory spaces with `uip agent memory add ... --path <FlowProjectDir>/<projectId>` and see [../memory/memory.md](../memory/memory.md).

**Path:** `<FlowProjectDir>/<projectId>/resources/<RES_UUID>/resource.json`

`<RES_UUID>` is a fresh UUID. It MUST match (a) the resource node's `inputs.source` in the flow and (b) the `id` field inside `resource.json`. The resource directory name is the UUID — never the human-readable resource name. Human-readable folder names are the standalone-agent convention; inline agents always use UUIDs.

Resource body shape is identical to the standalone-agent docs — only the folder name differs:
- Tools (`process` / `agent` / `api` / `processOrchestration` / `flow`): [../process/process.md](../process/process.md) § Subtypes and § Tool resource.json Shape. Discovery is identical (`uip solution resources list` + `uip solution resources get`); subtype is selected by the `type` field.
- Context index: [../context/index.md](../context/index.md) § Agent-Level Resource Shape.
- Escalation: [../escalation/escalation.md](../escalation/escalation.md) § Agent-Level Resource.

### Tool-specific notes

- **`location`**: Follows the same rule as standalone agents — set `"solution"` when the row from `uip solution resources list` has `Source: "Local"`, set `"external"` when `Source: "Remote"`. See [../process/process.md](../process/process.md) and [../../critical-rules/critical-rules.md](../../critical-rules/critical-rules.md) Rule 12.
- **`properties.folderPath`**: Must be the **literal folder path from discovery** (e.g., `"Shared/Sales"`) — do **not** leave it empty. An empty `folderPath` prevents `uip solution resources refresh` from resolving the tool at runtime.
- **`inputSchema.properties`**: Must include `"guardrails": { "type": "array" }` alongside the tool arguments — the runtime expects it.
- **All fields from the template in [../process/process.md](../process/process.md) are required** — especially `$resourceType: "tool"`, `guardrail`, `properties.processName`, `properties.exampleCalls`, `isEnabled`, and `argumentProperties`. A `resource.json` missing `$resourceType` will not be recognized by `uip agent validate` (the tool reports `"resources": 0`); `uip agent refresh` will then write an empty `bindings_v2.json`.

## Flow Node Structure

### Node type

| Node type | Description |
|-----------|-------------|
| `uipath.agent.autonomous` | Autonomous reasoning agent embedded in the flow |

### `.flow` node JSON

```jsonc
{
  "id": "autonomousAgent1",
  "type": "uipath.agent.autonomous",
  "typeVersion": "1.0",
  "display": { "label": "Autonomous Agent" },
  "inputs": {
    "source": "<projectId-uuid>",        // UUID linking to the inline agent directory
    "agentInputVariables": [],
    "agentOutputVariables": [
      { "id": "content", "type": "string" }
    ]
  },
  "outputs": {
    "output": {
      "type": "object",
      "description": "Agent response",
      "source": "=result.response",
      "var": "output"
    },
    "error": {
      "type": "object",
      "description": "Error information if the node fails",
      "source": "=Error",
      "var": "error"
    }
  }
}
```

**Critical fields:**
- `inputs.source` — The inline agent's `projectId` UUID. Must match the subdirectory name and `agent.json.projectId` inside the flow project. The definition still declares `model.source: true`, but flow-core hoists that identity field onto `inputs.source` for the `uipath.agent.autonomous` node instance.
<!--skill-flavor:flow-sdk-inline-agent-prompts:start-->
- `inputs.systemPrompt` / `inputs.userPrompt` — in a builder-SDK project, set the prompts with `inlineAgent({ systemPrompt, userPrompt })`; `compile` emits the node and its `agent.json` sidecar from them, so edit neither by hand. See [inline-agent.md](../../../../../uipath-maestro-flow/references/inline-agent.md).
<!--skill-flavor:flow-sdk-inline-agent-prompts:end-->
- `definitions[]` — The `uipath.agent.autonomous` definition copied from the flow registry supplies `model.serviceType: "Orchestrator.StartInlineAgentJob"`, BPMN type, version, and context. Do not copy those fields into the node instance.
- No node instance `model` block — the inline-agent source lives at `inputs.source`.

Resource nodes use the same `inputs.source` pattern as the autonomous agent — no instance `model` block. The `type` follows the per-kind patterns in § Resource nodes below — `uipath.agent.resource.tool.{process|agent|api|processorchestration|flow}.<release-key>`, where `<release-key>` is the resource's release-key GUID returned by `uip solution resources list`:

```jsonc
{
  "id": "agentTool1",
  "type": "uipath.agent.resource.tool.<kind>.<release-key>",
  "typeVersion": "<DEFINITION_VERSION>",
  "display": { "label": "<ToolName>" },
  "inputs": {
    "source": "<RES_UUID>"
  }
}
```

The definition declares `model.source: true`; flow-core hoists that identity field onto the node instance as `inputs.source` (same hoisting rule as `uipath.agent.autonomous`). The same shape applies to `uipath.agent.resource.escalation.*` and `uipath.agent.resource.context.*` nodes.

### Handles

| Handle | Position | Allowed connections |
|--------|----------|---------------------|
| `escalation` | top | `uipath.agent.resource.escalation.*` |
| `context` | bottom | `uipath.agent.resource.context.*` |
| `tool` | bottom | `uipath.agent.resource.tool.*` |
| `input` | left | Previous flow node |
| `success` | right | Next flow node |
| `error` | right | Error handler (when enabled) |

### Resource nodes (tools, contexts, escalations)

Resources are separate canvas nodes wired to the agent via artifact handle edges:

```jsonc
// Edge connecting tool to agent:
// sourceNodeId: "autonomousAgent1", sourcePort: "tool"
// targetNodeId: "agentTool1", targetPort: "input"
```

| Resource type | Node type pattern |
|--------------|-------------------|
| RPA process | `uipath.agent.resource.tool.process.<release-key>` |
| Agent-as-tool | `uipath.agent.resource.tool.agent.<release-key>` |
| API workflow | `uipath.agent.resource.tool.api.<release-key>` |
| Maestro Flow | `uipath.agent.resource.tool.flow.<release-key>` |
| Process Orchestration | `uipath.agent.resource.tool.processorchestration.<release-key>` |
| Function | `uipath.agent.resource.tool.function.<release-key>` |
| Built-in tool | `uipath.agent.resource.tool.builtin.<tool-name>` |
| IS connector | `uipath.agent.resource.tool.connector` |
| Semantic index | `uipath.agent.resource.context.index.<index-name>.<index-id>` |
| Escalation | `uipath.agent.resource.escalation.<variant>` (e.g. `.coded-action-app`; discover with `uip maestro flow registry search "escalation"`) |
| Memory space | `uipath.agent.resource.memory.*` canvas node, backed by `features/<FeatureName>/feature.json` from `uip agent memory` |

`<release-key>` is the resource's release-key GUID from `uip solution resources list` (the row's `Key` field). The five process-tool kinds share the same registry-discovery flow and the same `resource.json` shape — only the prefix in front of `<release-key>` and the `type` field in `resource.json` differ. See [../process/process.md](../process/process.md) § Subtypes.

## Walkthrough — End-to-End

```bash
# 1. Ensure solution and flow project exist
# (use uipath-maestro-flow skill to create them, or start from existing)

# 2. Scaffold the inline agent inside the flow project
uip agent init "<FlowProjectDir>" --inline-in-flow --output json
# Returns the generated projectId (UUID) and path

# 3. Edit the agent.json inside <FlowProjectDir>/<projectId>/
#    (shell node only; a node with prompts: edit inlineAgent in .flow.ts, § Which file is the source)
# - Set system prompt in messages[0].content + rebuild contentTokens
# - Set model in settings.model
# - Configure outputSchema if needed

# 4. Add tools to <FlowProjectDir>/<projectId>/resources/ (optional)
# See § Inline-in-Flow Resource Paths above for the exact format

# 5. Hand off to the uipath-maestro-flow skill to add the
#    uipath.agent.autonomous node (inputs.source = <projectId>),
#    tool resource nodes, and wire all edges (input/success/tool).
#    Do NOT run uip maestro flow commands from this skill —
#    Critical Rule 15.

# 6. Refresh — regenerates entry-points.json and bindings_v2.json,
#    and (with --bindings-target) propagates capability bindings into the flow
#    project's bindings_v2.json so resource refresh can discover them.
#    MUST run AFTER flow graph edits (step 5).
uip agent refresh "<FlowProjectDir>/<projectId>" --inline-in-flow \
  --bindings-target "<FlowProjectDir>/bindings_v2.json" --output json

# 7. Validate the inline agent (read-only check).
uip agent validate "<FlowProjectDir>/<projectId>" --inline-in-flow --output json

# 8. Refresh solution resources and upload
<!--skill-flavor:inline-refresh-command:start-->
# refresh the solution's resources with the uipath-solution skill
<!--skill-flavor:inline-refresh-command:end-->
```

## What Happens at Pack Time

`flow-workbench` extracts inline agents during `uip solution upload` / `uip solution pack`:

1. Reads the inline agent directory referenced by `inputs.source` UUID
2. Collects connected resource nodes via artifact handles
3. Packages the `AgentDefinition` from the inline agent's `agent.json`
4. Writes into package:

```
content/
├── process.bpmn
├── operate.json            # contentType: "Flow"
├── entry-points.json       # type: "processorchestration"
├── bindings_v2.json
└── agents/
    └── <agentProjectId>/
        ├── agent.json      # Extracted AgentDefinition
        └── .agent-builder/
            ├── agent.json  # Execution model
            └── bindings.json
```

## Node Type Quick Reference

```
uipath.agent.autonomous                                        ← Inline agent node

uipath.agent.resource.tool.process.<release-key>               ← Tool: RPA process
uipath.agent.resource.tool.agent.<release-key>                 ← Tool: agent
uipath.agent.resource.tool.api.<release-key>                   ← Tool: API workflow
uipath.agent.resource.tool.flow.<release-key>                  ← Tool: Maestro Flow
uipath.agent.resource.tool.processorchestration.<release-key>  ← Tool: process orchestration
uipath.agent.resource.tool.connector                           ← Tool: IS connector
uipath.agent.resource.tool.builtin.<tool-name>                 ← Tool: built-in
uipath.agent.resource.context.index.<index-name>.<index-id>    ← Context: semantic index
uipath.agent.resource.escalation.<variant>                     ← Escalation: HITL (e.g. .coded-action-app)
uipath.agent.resource.memory.*                                 ← Memory space canvas node; feature file lives under features/
```

## BPMN Execution Engine Notes

- **Inline agents**: `ServiceTask` with `serviceType: "Orchestrator.StartInlineAgentJob"`. The agent definition is read from the inline agent directory (`inputs.source` UUID) and executed in-process.

The execution is asynchronous. The flow pauses at the agent node and resumes when the agent job completes.

## Gotchas

See [../../critical-rules/autonomous-critical-rules.md](../../critical-rules/autonomous-critical-rules.md) Critical Rule 1. The skill explicitly defers flow authoring to `uipath-maestro-flow` — it does not invoke that skill automatically ([../../critical-rules/critical-rules.md](../../critical-rules/critical-rules.md) Critical Rule 15).

<!--skill-flavor:flow-sdk-inline-agent-bindings:start-->
**Capability bindings must be propagated to the flow project's `bindings_v2.json`.** Only project-level bindings are scanned by `uip solution resources refresh`. Pass `--bindings-target <FlowProjectDir>/bindings_v2.json` to `uip agent refresh --inline-in-flow` — refresh is the command that writes the bindings. Without project-level propagation, Studio Web debug can fail because no solution-level resource file is created for the external capability.

Run the final `uip agent refresh --inline-in-flow --bindings-target …` as the **last step** before the solution's resource refresh (the `uipath-solution` skill), after all flow graph edits are complete. See the [Walkthrough](#walkthrough--end-to-end) for the correct sequence.
<!--skill-flavor:flow-sdk-inline-agent-bindings:end-->

## References

- [../../agent-definition.md](../../agent-definition.md) — agent.json schema (same as standalone, with the inline-specific differences listed above)
- [../../critical-rules/autonomous-critical-rules.md](../../critical-rules/autonomous-critical-rules.md) Critical Rule 1
