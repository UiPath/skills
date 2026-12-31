# Inline Agent

*Exact signatures, fields, and defaults: `inlineAgent()`.*

An inline agent is defined in this Flow project and may use tenant context, callable tools, and human escalation.

Signature: `inlineAgent({ model, systemPrompt, userPrompt, inputs?, returns?, source?, temperature?, maxTokenPerResponse?, modelMaxTokens?, maxIterations?, mode?, context?, tools?, escalation? })`.
The prompts, model and run settings live on the node; no `agent.json` is written for an inline agent.
`guardrails`, `memory` and `entities` are not built in this preview ([below](#not-built-in-this-preview)).

## At a glance

Define an autonomous agent with optional resources.

```ts
.step('triage', inlineAgent({ model: 'gpt-5.4', systemPrompt: 'Return a result conforming to the output schema. category: billing | technical | account.',
  userPrompt: 'Classify {{input.body}}', inputs: { body: input('body') },
  returns: { category: 'string' } }))
```

`tools` accepts the `builtin`, `connector`, `process`, `api`, `flow`, `maestro`, `agent` and `function` kinds ([agent-resources.md](agent-resources.md#tool-kinds)); the `mcp`, `a2a`, `clientside`, `httpRequest` and `ixp` kinds are not built. Use `escalation` with an `app` for a human form (a `quick-form` escalation is not built). Set `mode: 'advanced'` to select the advanced harness ([Advanced harness](#advanced-harness)).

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
uip solution resources list --kind Index --source remote --search '<index-name>' --output json
```

Map `Key` → `id`, `Name` → `name`, `Folder` → `folderPath`, and `FolderKey` → `folderKey`. `id` is the index GUID (`Key`), the resource node type's tail. `check` refuses a blank or non-GUID `id` (`INLINE_AGENT_CONTEXT_NO_ID`), and `compile` refuses it too. Give `folderPath`: the resource file has no index id, so type plus folder locates the index. Decompile entries may include `nodeId` / `source` / `label`; see [brownfield.md](brownfield.md). Omit them in new flows.

Local execution has no semantic retrieval service: answers are ungrounded even when wiring exists. Platform evidence must establish that the intended index was used and its retrieved knowledge influenced the answer.

<!--skill-flavor:cg-bridge:start-->
Activate the existing Python environment, which must have the `uipath` package (`pip install --upgrade uipath`), and run setup once before list/search; setup is the command itself, not a `setup --help` probe:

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

## Not built in this preview

`entities` (a Data Fabric entity set on the agent), `guardrails`, and `memory` are not options of `inlineAgent` here: `check` answers that `entities` is not an option, and that `guardrails` and `memory` are "not written yet".
Do not write them, and do not carry them over from an old source.
To read or write records, use the Data Fabric steps in the flow ([data-fabric.md](data-fabric.md)); to guard an agent's input or output, validate it in a `script()` or `switch` step.

## Tools

Tool signatures:

- `{ kind: 'builtin', tool: 'summarize' | 'batchtransform', ... }` (`analyzefiles` is not written yet)
- `{ kind: 'connector', connector, operation, connection, folder, version?, object?, name?, description? }`
- `{ kind: 'process' | 'agent' | 'api' | 'flow' | 'maestro' | 'function', key, name, folderPath, inputs?, returns? }`

For a deployed tool, copy `folderPath` exactly from the `folderPath` binding `default` that `uip maestro flow registry get` prints, often `<parent folder>/<ToolName>`; never shorten it to the parent folder.

For a sibling project, a `process` / `agent` / `api` / `flow` / `maestro` / `function` tool uses `key` = `resource.key` from `resources/solution_folder/process/*/<Project>.json` (the tail of its `uip maestro flow registry list --local` tool type) and `folderPath: 'solution_folder'`. A `ProcessOrchestration` project (folder `processOrchestration`, tool type `…tool.processorchestration.*`) is `kind: 'maestro'`, never `'process'`; every other kind is its tool type's namespace. A tool has no `location` or `projectId`. Declare it on `inlineAgent` so compile writes its `resource.json`.

A connector tool names the connection and its folder as `connector()` does: `connection` is the connection's name and `folder` its folder, as the tenant spells them ([connector-params.md](connector-params.md)). `check` does not refuse a connector tool with neither, so give both. Until `registry prepare` has answered them, `check` prints the command to run (`LEDGER_ROW_MISSING`), and the tool node's own definition needs `registry prepare uipath.agent.resource.tool.connector.<connector-key>.<operation>` as well as the operation's (`NODE_TYPE_NO_DEFINITION`).

A connector tool's `description` overrides the text the model is told the tool does; otherwise the operation's description is used.

A tool is invoked by the model, not by a control-flow edge. Local execution skips tool resources, proving wiring but not invocation. A live test needs a tool-specific side effect or returned witness.

## Human escalation

Escalation signature: `{ name, description?, app: { key, name, folderPath?, inputs?, outputs? }, recipients?, outcomes?, taskTitle?, priority?, labels? }`. A `variant: 'quick-form'` escalation is not built.

Whether and when to escalate is model judgment; completion also requires a deployed app and a human. Local execution proves only resource and contract wiring. Live evidence must show the task, reviewer outcome, and resumed-agent behavior.

## Live-evidence limit

Headless local live mode calls a real model but substitutes a reachable model and remains ungrounded: it has no tenant tool loop or human escalation. Treat it as evidence that a real prompt produced the declared shape. Product debug is evidence for the configured model and cloud resources.

Prompt variables use `{{input.<name>}}`; `inputs` binds those names to flow references and `returns` declares what the agent hands back. A value under `inputs` is bound to `input()`, `out()`, `v()` or an expression, not a plain text or number.

## Advanced harness

`mode: 'standard' | 'advanced'` selects the harness and is written to the node's `mode` input; it does not change the node's version. The advanced harness gives the agent a file workspace, subagents (`task`), and optional JavaScript (`eval`).

1. **Set `mode: 'advanced'` only when the request asks for an advanced agent.** On a tenant without advanced agents the run fails at start with "Advanced Mode is not enabled". If you see that error, drop `mode` and tell the user.
2. **Memory spaces do not apply.** An advanced agent's workspace (`/memory/`) lasts one job, or one conversation for a conversational agent, so it is not memory across runs.

Harness behavior is runtime-side; offline rungs prove only emitted shape.
