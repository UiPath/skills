# Agent resource families

*Exact signatures, fields, and defaults: `inlineAgent()`. Prompting, inputs and the sidecar: [inline-agent.md](inline-agent.md).*

Inline-agent capabilities are ARTIFACT nodes on handles, not control-flow steps: tools on `tool`, a context index on `context`, and escalation on `escalation`. Author each on `inlineAgent`; the compiler emits its node and edge. `voiceAgent` and `conversationalAgent` accept the same `tools`, `context`, and `escalation` options under [voice and conversational agents](#voice-and-conversational-agents); only inline agents have `memory`. Context index: [inline-agent.md](inline-agent.md#context-grounding).

```ts
.step('triage', inlineAgent({
  model: 'gpt-5.4', systemPrompt: '…', userPrompt: '…',
  tools: [
    { kind: 'mcp', name: 'Ticket MCP', key: '<guid>', slug: 'ticket-mcp', folderPath: 'Shared' },
    { kind: 'a2a', name: 'Research Agent', key: '<guid>', slug: 'research-agent' },
    { kind: 'conversationalAgent', key: '<guid>', name: 'Support Agent', folderPath: 'Shared' },
    { kind: 'clientside', name: 'pickFile', inputs: { prompt: 'string' }, returns: { path: 'string' } },
    { kind: 'httpRequest', url: 'https://api.example.test/items', method: 'GET' },
    { kind: 'function', key: '<guid>', name: 'acme-echo', folderPath: 'Shared/acme-echo' },
  ],
  escalation: [{ variant: 'quick-form', name: 'Confirm', outcomes: ['Approve', 'Reject'],
    fields: [{ id: 'approved', type: 'boolean', direction: 'output' }] }],
}))
```

## Tool kinds

| Kind | What it is | Identity you must supply |
| --- | --- | --- |
| `builtin` | Platform tool (`summarize`, `analyzefiles`, `batchtransform`) | tool name |
| `connector` | Integration Service operation | `connector` + `operation` (needs a library), `connection` + `folder` (`bindings.json` labels); see [inline-agent.md](inline-agent.md#tools) |
| `process` / `api` / `flow` / `maestro` / `agent` / `function` | Deployed resource or sibling project | `key` (GUID) + `name` + `folderPath` (`'solution_folder'` for a sibling); see [inline-agent.md](inline-agent.md#tools) |
| `ixp` | Published IxP project | `projectId` + `name` |
| `mcp` | MCP server's tools | `name` + `key` + required `slug`; see [MCP tools](#mcp-tools) |
| `a2a` | Remote agent delegation | `name` + `key` + required `slug` |
| `conversationalAgent` | UiPath conversational agent, talked to over A2A | `key` (GUID) + `name` (its process) + `folderPath`; see [Conversational agent tools](#conversational-agent-tools) |
| `clientside` | Calling application runs it | `name` plus `inputs`/`returns`, or whole-JSON-schema `inputSchema`/`outputSchema` (property descriptions, `items`, `required`); not both |
| `httpRequest` | Built-in HTTP tool | nothing; see below |

For `mcp`, `a2a`, and per-instance resource kinds, the node TYPE is minted from supplied identity (`…tool.mcp.<name-slug>.<key-slug>`); a wrong key emits an unresolvable node. Read identities from the tenant.

**HTTP fields are three-way.** Each of `url`, `method`, `headers`, `params`, `body`, and `timeout` is FIXED (give a value) or MODEL-filled at call time (omit it, preserving the definition's prompt-mode default and field description). Fix scenario-pinned fields and leave the rest; fixing all defeats the tool's purpose, while fixing none gives no constraints.

**Client-side tools declare only a CONTRACT.** The flow declares the name and input/output contract; the calling application implements it and dispatches on the name. Nothing local runs it.

### MCP tools

Read the server's identity, declare it in the solution, then list its tools:

```bash
uip solution resources list --source remote --kind McpServer --search "<SERVER_NAME>" --output json
uip solution resources add --source remote --kind McpServer --name "<SERVER_NAME>"   --folder-path "<SERVER_FOLDER>" --solution-folder "<Solution>" --output json
uip agenthub mcp list --folder-path "<SERVER_FOLDER>" --name "<SERVER_NAME>" --output json
uip agenthub mcp-tools list --mcp <SLUG> --folder-path "<SERVER_FOLDER>" --output json
```

Map the `resources list` row: `Key` → `key`, `Name` → `name`, `Folder` → `folderPath`, `FolderKey` → `folderKey`, `Type` → `mcpType`. `Slug` from `mcp list` → `slug`. Each `mcp-tools list` row gives a `selectedTools` entry: `Name`, `Description`, and `InputSchema` parsed from its JSON string. Compile writes the agent's MCP `resource.json` from `selectedTools`; the runtime builds the agent's tools from that file. Without the `resources add`, deploy has no server to bind. `slug` is required: `check` reports an MCP tool without one (`FLOW_AGENT_TOOL_MCP_INCOMPLETE`), and compile writes no `resource.json` or binding for it, so the agent gets no tool from the server.

`mcpType` is the server subtype: `command`, `remote`, `coded`, `swagger`, `uiPath` or `platform` (any case). `check` warns on another value (`FLOW_AGENT_TOOL_MCP_TYPE_UNKNOWN`): the platform cannot bind it.

`discoveryMode` sets which server tools the agent sees:

| Mode | Agent sees | Default when |
| --- | --- | --- |
| `{ type: 'cached', refreshSchemaBeforeCall?: boolean }` | exactly `selectedTools`; schema re-read before each call unless `refreshSchemaBeforeCall: false` | `selectedTools` names a tool |
| `{ type: 'dynamic', allowAll?: boolean }` | server's tools listed at run time; all unless `allowAll: false` | no `selectedTools` |

1. Give `selectedTools` rows as the server's catalog lists them: `name` required; `description`, `inputSchema`, `outputSchema` optional. Read them from the tenant; never invent a schema.
2. Fix or bind an argument with `argumentProperties`, keyed by JSONPath: `{ "$['title']": { variant: 'static', value: 'Bug' } }` fixes it; `{ variant: 'argument', argumentPath: '$vars.<path>' }` binds it to a flow variable. Model fills arguments with no entry.
3. `toolCatalog` defaults to `selectedTools`. Set it only to keep a wider catalog than the selection, as a canvas-saved flow carries it.
4. Never set `cached` with no `selectedTools`: agent gets nothing to call (`check`: `FLOW_AGENT_TOOL_MCP_CACHED_NO_TOOLS`). Omit `discoveryMode` for the default.
5. `type` is `cached` or `dynamic`, exact case. Compile refuses any other value (`FLOW_AGENT_TOOL_MCP_DISCOVERY_MODE_UNKNOWN`): it would run under the default mode, not the one written.

Decompile prints back every setting compile writes that differs from its default; keep them when editing.

### Conversational agent tools

`kind: 'conversationalAgent'` lets the agent hold a conversation with a deployed UiPath conversational agent (node type `…tool.conversational-a2a.<key>`). Do not use `kind: 'agent'` for one: that starts a job and waits for output; a conversational agent has no request/response contract. Tool takes one `message` and answers in conversation.

| Field | Meaning |
| --- | --- |
| `key` | agent's GUID; non-GUID → `FLOW_AGENT_TOOL_KEY_NOT_GUID` |
| `name` + `folderPath` | agent's process and Orchestrator folder; compile binds them like a process tool; blank → `FLOW_AGENT_TOOL_NO_RESOURCE_ID` |
| `toolName` | name model calls tool by; defaults to `name` |
| `description` | what model reads to decide when to talk to it |
| `allowMultipleConversations` | `true` → several conversations (`conversationMode: 'multiple'`); default one |
| `cachedAgentCard` | agent's A2A card, when known |
| `referenceKey` | agent's solution resource key, for an agent in the same solution; decompile prints it back, keep it |

Studio Web shows this tool only behind feature flag `canvas.nodes.agent-tool-conversational-a2a`. Older SDKs refuse the kind at compile.

## Escalation

The default variant is app-backed: `app: { key, name, folderPath }`, naming the deployed Action Center app that owns the form. `folderPath` is its Orchestrator folder (`'Shared/Approvals'`); omit it for an app shipped in this solution, and compile writes `'solution_folder'`. `variant: 'quick-form'` puts the form INLINE: provide `fields` (the same rows as a human task) and no `app`. `check` refuses either mixed form.

## Memory

Do not give `inlineAgent` a `memory`; `check` refuses it (`AGENT_MEMORY_NOT_AUTHORABLE`). Find the space, declare it in the solution, then attach it to the sidecar after the last `compile`. `add` attaches only an existing space; an empty list means stop and report it. `--field` takes a sidecar `inputSchema` key, e.g. `start__output__userQuestion`. `<MEMORY_SPACE_NAME>` and `<MEMORY_SPACE_FOLDER>` are the list row's `Name` and `Folder`:

```bash
uip solution resources list --source remote --kind MemorySpace --search "<MEMORY_SPACE_NAME>" --output json
uip solution resources add --source remote --kind MemorySpace --name "<MEMORY_SPACE_NAME>" \
  --folder-path "<MEMORY_SPACE_FOLDER>" --solution-folder "<Solution>" --output json
uip agent memory add <FeatureName> --memory-space "<MEMORY_SPACE_NAME>" \
  --folder-path "<MEMORY_SPACE_FOLDER>" --field <inputSchema-key>=1 \
  --path "<Solution>/<Name>/<source>" --output json
uip agent refresh "<Solution>/<Name>/<source>" --inline-in-flow \
  --bindings-target "<Solution>/<Name>/bindings_v2.json" --output json
```

If `memory add` reports `SolutionResource.Status: NotDeclared`, run the `resources add` line, then run `memory add` again. Check threshold, result count, and search mode with `uip agent memory add --help`. Do not add items: real runs add them after deploy (`uip agent memory item add --help`).

## Evidence boundary

Every resource here is tenant data, runtime behavior, or both. No local rung calls an MCP server, delegates to a remote agent, or asks a client application to run a tool. Offline `validate` proves minted node types, correct-handle wiring, and declared contracts; resource existence and returned values require platform evidence.

## Voice and conversational agents

<!--skill-flavor:voice-conversational-resources-sdk-version:start-->
**Needs `@uipath/maestro-builder-sdk` 6.88.2 or later.** Older SDKs accept these options without findings and compile no tool, context, or escalation nodes. Upgrade the copy in use: run `npm install
@uipath/maestro-builder-sdk@latest` in a workspace with its own `node_modules` copy (used before the global one), else run `npm install -g @uipath/maestro-builder-sdk@latest`.
<!--skill-flavor:voice-conversational-resources-sdk-version:end-->

- **`check` codes.** All three agents share the inline rules under `FLOW_AGENT_TOOL_*`, `FLOW_AGENT_ESCALATION_*`, `FLOW_AGENT_RESOURCE_*`, and `FLOW_AGENT_CONTEXT_*`; messages name the kind (`Voice agent step "a" …`). SDKs older than 6.88.2 use `INLINE_AGENT_TOOL_*`, `INLINE_AGENT_ESCALATION_*`, `INLINE_AGENT_RESOURCE_*`, and `AGENT_CONTEXT_*` for an inline agent.
- **Voice definitions.** Compile writes each resource definition with the voice agent as an allowed source, as the designer does; built-in tools and app escalation therefore use version 1.2.
- **Revision pins.** Studio Web moves built-in tools and escalations to newer revisions when it opens a flow. Decompile keeps such a revision as the resource's `version` pin: built-in tools 1.1 or 1.2 (`batchtransform` 1.2 only; `summarize` also 1.3), quick-form escalation 1.2 or 1.3, app escalation 1.1 to 1.3. Voice agent takes 1.2 or later. Keep the pin; compile writes that revision back. Escalation pins and 1.3 need SDK 6.127.1 or later; older SDKs leave a `TODO` for them.
- **Decompile gaps.** These receive a `TODO` for their edge: connector tools; HTTP request tools other than 1.0; `analyzefiles` at 1.3; and any built-in tool or escalation at a revision its agent cannot take. Recompiling that source drops the tool or escalation. Do not recompile such a flow from decompiled source; edit the `.flow` instead.
