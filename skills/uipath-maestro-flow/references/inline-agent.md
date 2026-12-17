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
  guardrails: [guardrails.builtin.promptInjection({ name: 'No injection',
    action: guardrails.action.block('Prompt injection detected') })] }))
```

`tools` also accepts `mcp`, `a2a`, `clientside`, `httpRequest`, and `function` kinds ([agent-resources.md](agent-resources.md#tool-kinds)); attach memory with the CLI, not `inlineAgent` ([agent-resources.md](agent-resources.md#memory)); use `escalation` with `variant: 'quick-form'` for an inline form ([agent-resources.md](agent-resources.md#escalation)). Set `mode: 'advanced'` to select the Advanced harness.

## Model and answer judgment

`returns` is the typed answer contract: prompts must make the requested decision explicit and describe every field ("Return a result conforming to the output schema. `<field>`: `<how to fill it>`.") and must not request JSON text, which makes the model pack its whole answer into one string field. Select a tenant-available model; run `uip agent model list`. Static checks validate wiring and output shape, not semantic quality.

## Context grounding

Context signature: `{ name, id, folderPath?, folderKey?, query?, retrievalMode?, resultCount?, threshold?, fileExtension? }`.

Resolve the tenant index. If you know its name, use `solution resources list` below.
<!--skill-flavor:cg-discover:start-->
Discover what exists with the `uip context-grounding` bridge, which reports every index with its folder.
<!--skill-flavor:cg-discover:end-->
To resolve an index, do not use `uip maestro flow registry` (node manifests), `uip maestro registry` (connector library), or `uip or folders list`.

```bash
uip solution resources list --kind Index --source remote --search "<index-name>" --output json
```

Map `Key` → `id`, `Name` → `name`, `Folder` → `folderPath`, and `FolderKey` → `folderKey`. `id` is the index GUID (`Key`), the resource node type's tail. `check` reports `FLOW_AGENT_CONTEXT_NO_ID` for blank or non-GUID `id`, and `compile` refuses it too (SDKs older than 6.88.2 spell it `AGENT_CONTEXT_NO_ID`). Give `folderPath`: the resource file has no index id, so type plus folder locates the index. Decompile entries may include `nodeId` / `source` / `label`; see [brownfield.md](brownfield.md). Omit them in new flows.

Local execution has no semantic retrieval service: answers are ungrounded even when wiring exists. Platform evidence must establish that the intended index was used and its retrieved knowledge influenced the answer.

<!--skill-flavor:cg-bridge:start-->
Activate the existing Python environment and run setup once before list/search; setup is the command itself, not a `setup --help` probe:

```bash
source .venv/bin/activate
uip context-grounding setup
uip context-grounding list --folder-path "<folder-path>" --format json
uip context-grounding search \
  --index-name "<index-name>" --query "<one bounded evidence query>" \
  --folder-path "<folder-path>" --limit 5 --format json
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

- Omit `folder` for a tenant-level entity. Without `--folder-path`, `prepare` searches every folder and records the entity only when exactly one matches.
- An entity the solution authors (`uip df entities create <Name> --local`): write `{ name: '<Name>' }` and, from the Flow project folder, run `uip maestro registry prepare --entity <Name> --resource-source local --output json`. `--resource-source local` records the solution's entity; without it, a tenant entity of the same name makes `prepare` refuse with `RESOURCE_AMBIGUOUS`. Do not look it up on the tenant. See [An entity the solution authors itself](data-fabric.md#an-entity-the-solution-authors-itself).
- `RESOURCE_UNRESOLVED`: no recorded row, or one older than 24 hours. Run the `prepare` command the message prints. For an entity the solution authors, add `--resource-source local` to it.
- `FLOW_AGENT_ENTITY_ROW_INCOMPLETE`: the row lacks a field the set needs, and the message names it: the entity type, the resource key (a solution entity) or the entity id (a tenant-level entity). The row predates `prepare` recording it, or `prepare` warned that it could not read the entity. Run the `prepare` the message prints. For an entity the solution authors, add `--resource-source local` to it.
- A federated entity (one that reads an external source) needs a value for each required input, or compile refuses with `FLOW_AGENT_ENTITY_INPUT_MISSING` naming them. A string is literal text, sent as written: `inputs: { account_id: '42' }`. A flow reference binds an agent input, which compile declares for you: `inputs: { account_id: input('accountId') }`. `FLOW_AGENT_ENTITY_INPUT_UNKNOWN` means the entity does not take that input. `FLOW_AGENT_ENTITY_INPUT_VARIABLE` means the reference is not a single one (compute the value in a script step and reference that), or the agent is a voice or conversational agent, which takes literal text only.
- Related entities are not added for you. List each entity the agent should reach; `uip df entities get <id> --output json` shows an entity's Relationship fields.
- `FLOW_AGENT_ENTITIES_TOO_MANY` (more than 5) and `FLOW_AGENT_ENTITY_DUPLICATE` are refused at compile. `items: []` compiles to an empty set, which is what the canvas saves before an entity is picked.
- `label` is the node's name on the canvas when it differs from `name`.

Compile writes one resource node on the agent's `context` handle and `<source>/resources/<id>/resource.json` holding the entities. `uip maestro flow validate` and `uip maestro flow pack` read that file and refuse a broken set with `AGENT_ENTITY_SET_INVALID`.

Decompile writes each item with its keys (`{ name, id, folderId, ... }`) and may add `label`, `referenceKey`, `nodeId` and `source`; see [brownfield.md](brownfield.md). Keep them when editing a decompiled flow; write `{ name, folder }` in new flows.

Local execution has no Data Fabric to query: it proves the wiring, not that the agent read a record.

## Tools

Tool signatures:

- `{ kind: 'builtin', tool: 'analyzefiles' | 'summarize' | 'batchtransform', ... }`
- `{ kind: 'connector', connector, operation, connection, folder, version?, object?, name?, description? }`
- `{ kind: 'process' | 'agent' | 'api' | 'flow' | 'maestro', key, name, folderPath, inputs?, returns? }`
- `{ kind: 'ixp', projectId, name, description?, versionTag?, attachment? }`

For a deployed tool, copy `folderPath` exactly from the `folderPath` binding `default` that `uip maestro flow registry get` prints, often `<parent folder>/<ToolName>`; never shorten it to the parent folder.

For a sibling project, a `process` / `agent` / `api` / `flow` / `maestro` / `function` tool uses `key` = `resource.key` from `resources/solution_folder/process/*/<Project>.json` (the tail of its `uip maestro flow registry list --local` tool type) and `folderPath: 'solution_folder'`. A `ProcessOrchestration` project (folder `processOrchestration`, tool type `…tool.processorchestration.*`) is `kind: 'maestro'`, never `'process'`; every other kind is its tool type's namespace. A tool has no `location` or `projectId`. Declare it on `inlineAgent` so compile writes its `resource.json`.

A connector tool needs `connection` and `folder`, with `bindings.json` labels resolved like `connector()`'s (see [bindings.md](bindings.md)). Missing either produces `FLOW_AGENT_TOOL_CONNECTOR_NO_CONNECTION` from `check` (`INLINE_AGENT_TOOL_CONNECTOR_NO_CONNECTION` on SDKs older than 6.88.2). Write the
labels on the tool, then run
`uip maestro registry prepare <connector-key> --action <operation>`: it reads the
tool's `connection` / `folder` from the source and writes both entries under them.

A connector tool's `description` overrides the text the model is told the tool does; otherwise the library's operation description is used.

A tool is invoked by the model, not by a control-flow edge. Local execution skips tool resources, proving wiring but not invocation. A live test needs a tool-specific side effect or returned witness.

## Human escalation

Escalation signature: `{ name, description?, version?, app: { key, name, folderPath?, inputs?, outputs?, version?, dotnetTypes?, inputDescriptions? }, recipients?, outcomes?, taskTitle?, priority?, labels?, actionableNotifications?, memory? }`, or for a quick form `{ variant: 'quick-form', name, description?, version?, fields, formExtra?, recipients?, outcomes?, taskTitle?, priority?, labels?, actionableNotifications?, memory? }`. Settings, examples, codes and the SDK version they need: [agent-resources.md](agent-resources.md#escalation).

Whether and when to escalate is model judgment; completion also requires a deployed app and a human. Local execution proves only resource and contract wiring. Live evidence must show the task, reviewer outcome, and resumed-agent behavior.

## Live-evidence limit

Headless local live mode calls a real model but substitutes a reachable model and remains ungrounded: it has no tenant tool loop or human escalation. Treat it as evidence that a real prompt produced the declared shape. Product debug is evidence for the configured model and cloud resources.

Compile emits the node plus a stable `<source>/agent.json` sidecar. Prompt variables use `{{input.<name>}}`; `inputs` binds those names to flow references and `returns` declares what the agent hands back.

## Guardrails

`guardrails` is Agent Builder's own array, carried on the node and sidecar. Build each rail with the `guardrails` constructors, imported beside `inlineAgent`. Leave `id` out: compile derives a stable one per rail.

<!--skill-flavor:guardrail-sdk-version:start-->
**Needs an SDK whose `dist/api-index.md` lists `BuiltinGuardrailBuilders`.** Older SDKs do not export `guardrails`, and their `check` rejects both a rail with no `id` and an `escalate` action. Upgrade the copy in use: run `npm install @uipath/maestro-builder-sdk@latest` in a workspace with its own `node_modules` copy (used before the global one), else run `npm install -g @uipath/maestro-builder-sdk@latest`. If it still does not list `BuiltinGuardrailBuilders`, write each rail as a plain object (below) with an `id`, use no `escalate`, and tell the user the constructors need a newer SDK.
<!--skill-flavor:guardrail-sdk-version:end-->

- `guardrails.builtin.<validator>({ name, scopes, tools?, action, description?, enabledForEvals?, detectionScope?, …settings })`, one per platform validator: `pii` (`entities: { Email: 0.5 }`), `promptInjection` (`threshold?`), `harmfulContent` (`categories: { Hate: 2 }`), `intellectualProperty` (`entities: ['Text']`), `userPromptAttacks`, `llmAsJudge` (`rule`, `model`), `sentiment` (`sentiments: { Negative: 0.5 }`), `classifier` (`questions` or `customQuestions`, `model`, `modelVendor`). `scopes` is `'Agent' | 'Llm' | 'Tool'`; `promptInjection`, `userPromptAttacks` and `sentiment` run on the LLM only and default to `['Llm']`. `detectionScope: 'Text' | 'Files' | 'Both'` picks whether a file-capable validator reads text, run files, or both. Exact options: the SDK's `BuiltinGuardrailBuilders`.
- `guardrails.custom({ name, tools, rules, action })`: rules over a tool call's input or output, `$ruleType: 'word' | 'number' | 'boolean'` over a field selector, or `'always'`; it trips when every rule holds. The runtime runs a custom rail on tools only, so it writes `scopes: ['Tool']` itself.
- Actions: `guardrails.action.block(reason)`, `log('Info' | 'Warning' | 'Error')`, `filter(fields)` (custom rails only), and `escalate({ app: { key, name, folderPath?, version? }, recipient })`.

`tools` names the step's tools by their `name`; a rail at `'Tool'` watches only those. `escalate` opens an Action Center task and holds the run until a person answers. `recipient` is one recipient as an escalation takes it: an email string or a typed `{ kind, … }` ([agent-resources.md](agent-resources.md#escalation)). Leave `folderPath` out for an app in this solution (compile writes `'solution_folder'`); `version` defaults to `0`. Compile binds the app, and an asset recipient's asset, in `bindings_v2.json`.

```ts
guardrails: [
  guardrails.builtin.pii({ name: 'No contact details', scopes: ['Agent'], entities: { Email: 0.5, PhoneNumber: 0.5 },
    action: guardrails.action.escalate({ app: { key: '<APP_KEY>', name: 'ReviewApp', folderPath: 'Shared' },
      recipient: { kind: 'groupName', name: 'Reviewers' } }) }),
  guardrails.custom({ name: 'No passwords to the mailer', tools: ['SendEmail'],
    rules: [{ $ruleType: 'word', fieldSelector: { $selectorType: 'all' }, operator: 'contains', value: 'password' }],
    action: guardrails.action.block('The email held a password') }),
],
```

A plain object is still taken as written, for a validator with no constructor: `$guardrailType: 'custom'` (with `rules`) or `'builtInValidator'` (with `validatorType` + `validatorParameters`), plus `name`, `selector: { scopes, matchNames? }`, `action` and `enabledForEvals`. Decompile prints each rail as the call that rebuilds it exactly, else as the object, and an `id` only where it is not the derived one (a Studio Web id). Keep both as printed.

A constructor throws `GUARDRAIL_CONSTRUCTOR_CALL` when the flow loads only for a call no value could mean: an option it does not have, a wrong type, a non-JSON value. Everything else is `check`'s, for constructed and plain rails alike; each `GUARDRAIL_*` message names the rail and the fix. The ones that need a decision:

- `GUARDRAIL_SCOPE_UNSUPPORTED`: a custom rail at `'Agent'` or `'Llm'` stops the agent from starting. Use `guardrails.custom` with `tools`, or a built-in validator.
- `GUARDRAIL_TOOL_UNKNOWN`: a `tools` name the step does not attach.
- `GUARDRAIL_DUP_NAME`: two rails the runtime would name alike. Rename one.
- `GUARDRAIL_VALIDATOR_UNKNOWN`, `GUARDRAIL_PARAMETER_UNKNOWN`, `GUARDRAIL_VALUE_UNKNOWN`: warnings; the SDK's copy of the platform's validator table lacks the value. Keep a value Studio Web wrote; otherwise use one the table lists.

Inline agents inherit standalone low-code behavior unchanged; the sidecar is a projected `agent.json`. Scope coverage, caps, and recipes live in the low-code guardrails files guide of [/uipath:uipath-agents](/uipath:uipath-agents).

## Harness mode

`mode: 'standard' | 'advanced'` selects the harness; naming it selects the node's 1.3 definition (omitting it keeps 1.2 byte-identically) and sets the sidecar's `settings.mode`. Guardrail/harness behavior is runtime-side; offline rungs prove only emitted shape.
