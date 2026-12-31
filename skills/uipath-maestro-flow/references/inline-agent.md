# Inline Agent

*Exact signatures, fields, and defaults: `inlineAgent()`.*

An inline agent is defined in this Flow project and may use tenant context, callable tools, and human escalation.

Signature: `inlineAgent({ model, systemPrompt, userPrompt, inputs?, returns?, source?, temperature?, maxTokenPerResponse?, modelMaxTokens?, maxIterations?, mode?, guardrails?, context?, entities?, tools?, escalation? })`.

## At a glance

Define an autonomous agent with optional resources.

```ts
.step('triage', inlineAgent({ model: 'gpt-5.4', systemPrompt: 'Return a result conforming to the output schema. category: billing | technical | account.',
  userPrompt: 'Classify {{input.body}}', inputs: { body: input('body') },
  returns: { category: 'string' },
  guardrails: [{ id: 'no-pii', $guardrailType: 'custom', name: 'Block PII', selector: { scopes: ['Agent'] },
    enabledForEvals: true, action: { $actionType: 'block', reason: 'PII detected' },
    rules: [{ $ruleType: 'always', applyTo: 'inputAndOutput' }] }] }))
```

`tools` also accepts `mcp`, `a2a`, `clientside`, `httpRequest`, and `function` kinds ([agent-resources.md](agent-resources.md#tool-kinds)); attach memory with the CLI, not `inlineAgent` ([agent-resources.md](agent-resources.md#memory)); use `escalation` with `variant: 'quick-form'` for an inline form. Set `mode: 'advanced'` to select the advanced harness ([Advanced harness](#advanced-harness)).

## Model and answer judgment

`returns` is the typed answer contract: prompts must make the requested decision explicit and describe every field ("Return a result conforming to the output schema. `<field>`: `<how to fill it>`.") and must not request JSON text, which makes the model pack its whole answer into one string field. Select a tenant-available model; run `uip agent model list`. Static checks validate wiring and output shape, not semantic quality.

A `returns` field is required when written as a bare type (`category: 'string'`); write `{ type: 'string', required: false }` for an output the agent may leave out. A lone `content` output is always required: `required: false` there has no effect and `check` warns `INLINE_AGENT_OPTIONAL_CONTENT`.

## Organization limits

An organization's policy can cap an agent's iterations, tokens per response and temperature, restrict its models, or require human escalation. Studio Web refuses to publish a flow whose agent breaks the policy, and a plain `validate` does not look at it. Validate a flow that has an inline or conversational agent with `--governance`, which runs the plain checks too:

```bash
uip maestro flow validate <Name>.flow --governance --output json
```

- `GOVERNANCE_…_EXCEEDED` names the field and its limit. Set the field within the limit in `.flow.ts`, compile or merge again, revalidate, and tell the user the limit and the new value. An unset field can break a limit too: `maxIterations` counts as 25 and `maxTokenPerResponse` as 16384.
- The check always takes `maxIterations` as 25 for a conversational agent, or an inline agent whose node holds only `source`: the real value is only in `agent.json`. On that finding, set `maxIterations` in `.flow.ts` within the reported limit, even if it was unset, compile or merge again, and confirm `settings.maxIterations` in `agent.json`. Then stop: the finding stays, but Studio Web reads the real value. Tell the user both. With no finding, a value above 25 was not checked.
- `MODEL_NOT_AVAILABLE`: pick a model from `uip agent model list`.
- `GOVERNANCE_HITL_REQUIRED`: the agent needs an [escalation](#human-escalation) or, for an inline agent only, a guardrail whose action is `escalate`. Ask the user which one and who reviews; do not invent a recipient.
- `Could not fetch governance data: <reason>`: nothing was checked, not even the flow. Retry once if the reason is temporary (a 5xx, `fetch failed`), even if the output says not to. If it still fails, validate without the flag, and tell the user the organization's policy was not checked and the reason. A 401 while signed in usually means an external application, which the service refuses.
- Voice agents are skipped, so `Valid` says nothing about them.

## Context grounding

Context signature: `{ name, id, folderPath?, folderKey?, query?, retrievalMode?, resultCount?, threshold?, fileExtension? }`.

Resolve the tenant index. If you know its name, use `solution resources list` below.
<!--skill-flavor:cg-discover:start-->
Discover what exists with the `uip context-grounding` bridge, which reports every index with its folder.
<!--skill-flavor:cg-discover:end-->
To resolve an index, do not use `uip maestro flow registry` (node manifests), `uip maestro registry` (connector library), or `uip or folders list`.

```bash
uip solution resources list --kind Index --source remote --search '<index-name>' --output json
```

Map `Key` → `id`, `Name` → `name`, `Folder` → `folderPath`, and `FolderKey` → `folderKey`. `id` is the index GUID (`Key`), the resource node type's tail. `check` reports `FLOW_AGENT_CONTEXT_NO_ID` for blank or non-GUID `id`, and `compile` refuses it too (SDKs older than 6.88.2 spell it `AGENT_CONTEXT_NO_ID`). Give `folderPath`: the resource file has no index id, so type plus folder locates the index. Decompile entries may include `nodeId` / `source` / `label`; see [brownfield.md](brownfield.md). Omit them in new flows.

Local execution has no semantic retrieval service: answers are ungrounded even when wiring exists. Platform evidence must establish that the intended index was used and its retrieved knowledge influenced the answer.

<!--skill-flavor:cg-bridge:start-->
Activate the existing Python environment and run setup once before list/search; setup is the command itself, not a `setup --help` probe:

```bash
source .venv/bin/activate
uip context-grounding setup
uip context-grounding list --folder-path '<folder-path>' --format json
uip context-grounding search \
  --index-name '<index-name>' --query '<one bounded evidence query>' \
  --folder-path '<folder-path>' --limit 5 --format json
```

Use `--folder-key` instead of `--folder-path` when that is the known identity. The delegated command uses `--format json`, not the outer CLI's `--output json` spelling. One search answering the grounding claim is enough; do not repeat paraphrases solely for confidence.
<!--skill-flavor:cg-bridge:end-->

## Data Fabric entities

Entities signature: `{ description?, items: [{ name, folder?, inputs? }], name?, label?, referenceKey? }`. One entity set per agent, at most 5 entities.

```ts
entities: {
  description: 'Look up tickets and the customers who raised them.',
  items: [{ name: 'Ticket', folder: 'Shared' }, { name: 'Customer', folder: 'Shared' }],
}
```

This gives the agent structured records to query. To read or write records in a flow step, use the Data Fabric steps instead ([data-fabric.md](data-fabric.md)).

Record each entity before `compile`; `check` prints the `prepare` to run. Compile makes no network call and resolves an item from the row `prepare` wrote.

```bash
uip maestro registry prepare --entity Ticket --folder-path Shared --output json
```

- An agent reads entities in a folder or in the solution only. A tenant-level entity (one in no folder) is refused: `FLOW_AGENT_ENTITY_TENANT_LEVEL` at compile, `AGENT_ENTITY_SET_INVALID` at `flow validate`. Use an entity that is in a folder; a flow step can still read a tenant-level one ([data-fabric.md](data-fabric.md)). If the user named a tenant-level entity, stop and tell them; do not pick another entity.
- Without `--folder-path`, `prepare` searches every folder and records the entity only when exactly one matches.
- An entity the solution authors (`uip df entities create <Name> --local`): write `{ name: '<Name>' }` and, from the Flow project folder, run `uip maestro registry prepare --entity <Name> --resource-source local --output json`. `--resource-source local` records the solution's entity; without it, a tenant entity of the same name makes `prepare` refuse with `RESOURCE_AMBIGUOUS`. Do not look it up on the tenant. See [An entity the solution authors itself](data-fabric.md#an-entity-the-solution-authors-itself).
- `RESOURCE_UNRESOLVED`: no recorded row, or one older than 24 hours. Run the `prepare` command the message prints. For an entity the solution authors, add `--resource-source local` to it.
- `FLOW_AGENT_ENTITY_ROW_INCOMPLETE`: the row lacks a field the set needs, and the message names it: the entity type or the resource key (a solution entity). The row predates `prepare` recording it, or `prepare` warned that it could not read the entity. Run the `prepare` the message prints. For an entity the solution authors, add `--resource-source local` to it.
- A federated entity (one that reads an external source) needs a value for each required input, or compile refuses with `FLOW_AGENT_ENTITY_INPUT_MISSING` naming them. A string is literal text, sent as written: `inputs: { account_id: '42' }`. A flow reference binds an agent input, which compile declares for you: `inputs: { account_id: input('accountId') }`. `FLOW_AGENT_ENTITY_INPUT_UNKNOWN` means the entity does not take that input. `FLOW_AGENT_ENTITY_INPUT_VARIABLE` means the reference is not a single one (compute the value in a script step and reference that), or the agent is a voice or conversational agent, which takes literal text only.
- Related entities are not added for you. List each entity the agent should reach; `uip df entities get <id> --output json` shows an entity's Relationship fields.
- `FLOW_AGENT_ENTITIES_TOO_MANY` (more than 5) and `FLOW_AGENT_ENTITY_DUPLICATE` are refused at compile. `items: []` compiles to an empty set, which is what the canvas saves before an entity is picked.
- `label` is the node's name on the canvas when it differs from `name`.

Compile writes one resource node on the agent's `context` handle and `<source>/resources/<id>/resource.json` holding the entities; a current SDK also writes them on the node (`entitySet`), so change them in `.flow.ts`, never in `resource.json`. `uip maestro flow validate` and `uip maestro flow pack` read that file and refuse a broken set with `AGENT_ENTITY_SET_INVALID`.

Decompile writes each item with its keys (`{ name, id, folderId, ... }`) and may add `label`, `referenceKey`, `nodeId` and `source`; see [brownfield.md](brownfield.md). Keep them when editing a decompiled flow; write `{ name, folder }` in new flows.

Local execution has no Data Fabric to query: it proves the wiring, not that the agent read a record.

## Tools

Tool signatures:

- `{ kind: 'builtin', tool: 'analyzefiles' | 'summarize' | 'batchtransform', ... }`
- `{ kind: 'connector', connector, operation, connection, folder, version?, object?, name?, description? }`
- `{ kind: 'process' | 'agent' | 'api' | 'flow' | 'maestro' | 'function', key, name, folderPath, description?, inputs?, returns? }`
- `{ kind: 'ixp', projectId, name, description?, versionTag?, attachment? }`

Each `inputs` entry of a `process` / `agent` / `api` / `flow` / `maestro` / `function` tool is a bare type, which the model fills, or names one source, as the canvas's argument menu does:

```ts
inputs: {
  title:     'string',                                      // the model fills it
  notes:     { type: 'string', prompt: 'Any extra notes' }, // the model fills it, guided
  accountId: { type: 'string', value: '12345' },            // fixed; the model never sets it
  topic:     { type: 'string', variable: input('topic') },  // bound to a flow variable
}
```

A current SDK writes the tool's settings on its tool node too: description, schemas, and each argument's source. Studio Web and `uip maestro flow pack` and `debug` rebuild the tool's `resource.json` from that node, so change a tool in `.flow.ts`, never in its `resource.json`. Do not name an argument like a tool node input (`source`, `id`, `description`, `inputSchema`, `outputSchema`, `referenceKey`, `properties`, `folderPath`, `isEnabled`): compile leaves it off the node, the argument loses its value, and `check` warns with `FLOW_AGENT_TOOL_ARGUMENT_NODE_KEY`. Rename it.

For a deployed tool, copy `folderPath` exactly from the `folderPath` binding `default` that `uip maestro flow registry get` prints, often `<parent folder>/<ToolName>`; never shorten it to the parent folder.

For a sibling project, a `process` / `agent` / `api` / `flow` / `maestro` / `function` tool uses `key` = `resource.key` from `resources/solution_folder/process/*/<Project>.json` (the tail of its `uip maestro flow registry list --local` tool type) and `folderPath: 'solution_folder'`. A `ProcessOrchestration` project (folder `processOrchestration`, tool type `…tool.processorchestration.*`) is `kind: 'maestro'`, never `'process'`; every other kind is its tool type's namespace. A tool has no `location` or `projectId`. Declare it on `inlineAgent` so compile writes its `resource.json`.

A connector tool needs `connection` and `folder`, with `bindings.json` labels resolved like `connector()`'s (see [bindings.md](bindings.md)). Missing either produces `FLOW_AGENT_TOOL_CONNECTOR_NO_CONNECTION` from `check` (`INLINE_AGENT_TOOL_CONNECTOR_NO_CONNECTION` on SDKs older than 6.88.2). Write the
labels on the tool, then run
`uip maestro registry prepare <connector-key> --action <operation>`: it reads the
tool's `connection` / `folder` from the source and writes both entries under them.

A connector tool's `description` overrides the text the model is told the tool does; otherwise the library's operation description is used.

A tool is invoked by the model, not by a control-flow edge. Local execution skips tool resources, proving wiring but not invocation. A live test needs a tool-specific side effect or returned witness.

## Human escalation

Escalation signature: `{ name, description?, app: { key, name, folderPath?, inputs?, outputs? }, recipients?, outcomes?, taskTitle?, priority?, labels? }`.

Whether and when to escalate is model judgment; completion also requires a deployed app and a human. Local execution proves only resource and contract wiring. Live evidence must show the task, reviewer outcome, and resumed-agent behavior.

## Live-evidence limit

Headless local live mode calls a real model but substitutes a reachable model and remains ungrounded: it has no tenant tool loop or human escalation. Treat it as evidence that a real prompt produced the declared shape. Product debug is evidence for the configured model and cloud resources.

Compile emits the node plus a stable `<source>/agent.json` sidecar. Prompt variables use `{{input.<name>}}`; `inputs` binds those names to flow references and `returns` declares what the agent hands back. A current SDK writes the node with its prompts, model and settings on it, as Studio Web does, and the runtime, pack and debug build the agent from the node: change the agent in `.flow.ts` and recompile, never in `agent.json` or `resources/`. `uip agent refresh`, `validate` and the other commands that read the folder refuse such an agent with `not_supported`.

## Guardrails

`guardrails` is Agent Builder's own array, carried on the node and sidecar. Each rail is `$guardrailType: 'custom'` (with `rules`) or `'builtInValidator'` (with `validatorType` + `validatorParameters`), plus `id`, `name`, `selector: { scopes: ['Agent'|'Llm'|'Tool'] }`, an `action` (`block` with a reason, `filter` over fields, or `log` with a severity), and `enabledForEvals`.

Custom rules are `$ruleType: 'word' | 'number' | 'boolean'` over a field selector, or `'always'`. A rail without scopes or with an empty rules array can never fire; `check` rejects both. File-capable built-in validators take an extra `validatorParameters` entry `{ $parameterType: 'enum', id: 'detectionScope', value: 'Text' | 'Files' | 'Both' }`, determining whether the validator reads text, run files, or both. Inline agents inherit standalone low-code behavior unchanged; the sidecar is a projected `agent.json`. Scope coverage, caps, and recipes live in the low-code guardrails files guide of [/uipath:uipath-agents](/uipath:uipath-agents).

Guardrail behavior is runtime-side; offline rungs prove only emitted shape.

## Advanced harness

`mode: 'standard' | 'advanced'` selects the harness and is written to the node's `mode` and the sidecar's `settings.mode`; it does not change the node's version. The advanced harness gives the agent a file workspace, subagents (`task`), and optional JavaScript (`eval`).

<!--skill-flavor:advanced-harness-sdk-version:start-->
**`mode` on `conversationalAgent` and the `FLOW_AGENT_ADVANCED_GUARDRAILS` check need an `@uipath/maestro-builder-sdk` that has them;** `mode` on `inlineAgent` needs no upgrade. Check that `grep -rlw FLOW_AGENT_ADVANCED_GUARDRAILS` on the installed SDK's `dist` finds a file; an SDK without it refuses `mode` on `conversationalAgent` at compile (`FLOW_UNKNOWN_OPTION`) and does not report guardrails on an advanced agent. If it finds nothing, upgrade the copy in use: in a workspace with its own `node_modules` copy (used before the global one), else the global one. If it still finds nothing, leave `mode` off `conversationalAgent`, and tell the user advanced mode on a conversational agent cannot be set from source with this SDK yet.
<!--skill-flavor:advanced-harness-sdk-version:end-->

1. **Set `mode: 'advanced'` only when the request asks for an advanced agent.** On a tenant without advanced agents the run fails at start with "Advanced Mode is not enabled". If you see that error, drop `mode` and tell the user.
2. **No `guardrails` on an advanced agent.** The run fails at start; `check` reports the pair (`FLOW_AGENT_ADVANCED_GUARDRAILS`).
3. **Memory spaces do not apply.** An advanced agent ignores a memory space attached with `uip agent memory add`. Its workspace (`/memory/`) lasts one job, or one conversation for a conversational agent, so it is not memory across runs.

Harness behavior is runtime-side; offline rungs prove only emitted shape.
