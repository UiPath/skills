# Agent resource families

*Exact signatures, fields, and defaults: `inlineAgent()`. Prompting, inputs and the sidecar: [inline-agent.md](inline-agent.md).*

Inline-agent capabilities are ARTIFACT nodes on handles, not control-flow steps: tools on `tool`, a context index on `context`, and escalation on `escalation`. Author each on `inlineAgent`; the compiler emits its node and edge. `voiceAgent` and `conversationalAgent` accept the same `tools`, `context`, and `escalation` options under [voice and conversational agents](#voice-and-conversational-agents); only inline agents have `memory`. Context index: [inline-agent.md](inline-agent.md#context-grounding).

```ts
.step('triage', inlineAgent({
  model: 'gpt-5.4', systemPrompt: '…', userPrompt: '…',
  tools: [
    { kind: 'mcp', name: 'Ticket MCP', key: '<guid>', slug: 'ticket-mcp', folderPath: 'Shared' },
    { kind: 'a2a', name: 'Research Agent', key: '<guid>', slug: 'research-agent' },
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
| `mcp` | MCP server's tools | `name` + `key`; `slug` is what the runtime resolves |
| `a2a` | Remote agent delegation | `name` + `key` + required `slug` |
| `clientside` | Calling application runs it | `name` plus `inputs`/`returns`, or whole-JSON-schema `inputSchema`/`outputSchema` (property descriptions, `items`, `required`); not both |
| `httpRequest` | Built-in HTTP tool | nothing; see below |

For `mcp`, `a2a`, and per-instance resource kinds, the node TYPE is minted from supplied identity (`…tool.mcp.<name-slug>.<key-slug>`); a wrong key emits an unresolvable node. Read identities from the tenant.

**HTTP fields are three-way.** Each of `url`, `method`, `headers`, `params`, `body`, and `timeout` is FIXED (give a value) or MODEL-filled at call time (omit it, preserving the definition's prompt-mode default and field description). Fix scenario-pinned fields and leave the rest; fixing all defeats the tool's purpose, while fixing none gives no constraints.

**Client-side tools declare only a CONTRACT.** The flow declares the name and input/output contract; the calling application implements it and dispatches on the name. Nothing local runs it.

## Escalation

The default variant is app-backed: `app: { key, name, folderPath }`, naming the deployed Action Center app that owns the form. `folderPath` is its Orchestrator folder (`'Shared/Approvals'`); omit it for an app shipped in this solution, and compile writes `'solution_folder'`. `variant: 'quick-form'` puts the form INLINE: provide `fields` (the same rows as a human task) and no `app`. `check` refuses either mixed form.

## Memory

**Before declaring a memory space, check the agent's `.flow` node.** If it has `inputs.systemPrompt` or `inputs.userPrompt` (as a current SDK compile or Studio Web save does), skip the commands below. Attach the space in Studio Web, which adds a `uipath.agent.resource.memory.*` node. If that is unavailable, stop and report that the CLI cannot attach memory to this agent.

Do not pass `memory` to `inlineAgent`. The SDK rejects it with `AGENT_MEMORY_NOT_AUTHORABLE`.

**Shell nodes only.** Find the space, declare it in the solution, then attach it to the sidecar after the last `compile`. `add` attaches only an existing space; an empty list means stop and report it. `--field` takes a sidecar `inputSchema` key, e.g. `start__output__userQuestion`. `<MEMORY_SPACE_NAME>` and `<MEMORY_SPACE_FOLDER>` are the list row's `Name` and `Folder`.

If `uip agent memory add` returns `not_supported`, skip `refresh` too. Use Studio Web as above or stop and report the limitation.

```bash
uip solution resources list --source remote --kind MemorySpace --search '<MEMORY_SPACE_NAME>' --output json
<!--skill-flavor:memory-space-declare:start-->
# declare it in "<Solution>": a remote MemorySpace "<MEMORY_SPACE_NAME>" in folder
# "<MEMORY_SPACE_FOLDER>", with the uipath-solution skill
<!--skill-flavor:memory-space-declare:end-->
uip agent memory add '<FeatureName>' --memory-space '<MEMORY_SPACE_NAME>' \
  --folder-path '<MEMORY_SPACE_FOLDER>' --field <inputSchema-key>=1 \
  --path '<Solution>/<Name>/<source>' --output json
uip agent refresh '<Solution>/<Name>/<source>' --inline-in-flow \
  --bindings-target '<Solution>/<Name>/bindings_v2.json' --output json
```

If `memory add` reports `SolutionResource.Status: NotDeclared`, declare the space as above, then run `memory add` again. Check threshold, result count, and search mode with `uip agent memory add --help`. Do not add items: real runs add them after deploy (`uip agent memory item add --help`).

## Evidence boundary

Every resource here is tenant data, runtime behavior, or both. No local rung calls an MCP server, delegates to a remote agent, or asks a client application to run a tool. Offline `validate` proves minted node types, correct-handle wiring, and declared contracts; resource existence and returned values require platform evidence.

## Voice and conversational agents

<!--skill-flavor:voice-conversational-resources-sdk-version:start-->
**Needs `@uipath/maestro-builder-sdk` 6.88.2 or later.** Older SDKs accept these options without findings and compile no tool, context, or escalation nodes. Upgrade the copy in use: in a workspace with its own `node_modules` copy (used before the global one), else the global one.
<!--skill-flavor:voice-conversational-resources-sdk-version:end-->

- **`check` codes.** All three agents share the inline rules under `FLOW_AGENT_TOOL_*`, `FLOW_AGENT_ESCALATION_*`, `FLOW_AGENT_RESOURCE_*`, and `FLOW_AGENT_CONTEXT_*`; messages name the kind (`Voice agent step "a" …`). SDKs older than 6.88.2 use `INLINE_AGENT_TOOL_*`, `INLINE_AGENT_ESCALATION_*`, `INLINE_AGENT_RESOURCE_*`, and `AGENT_CONTEXT_*` for an inline agent.
- **Voice definitions.** Compile writes each resource definition with the voice agent as an allowed source, as the designer does; built-in tools and app escalation therefore use version 1.2.
- **Revision pins.** Studio Web moves built-in tools and escalations to newer revisions when it opens a flow. Decompile keeps such a revision as the resource's `version` pin: built-in tools 1.1 or 1.2 (`batchtransform` 1.2 only; `summarize` and `analyzefiles` also 1.3), quick-form escalation 1.2 or 1.3, app escalation 1.1 to 1.3. Voice agent takes 1.2 or later. Keep the pin; compile writes that revision back. Escalation pins and 1.3 need SDK 6.127.1 or later; older SDKs leave a `TODO` for them. `analyzefiles` 1.3 needs an SDK newer than 6.141.14.
- **Decompile gaps.** These receive a `TODO` for their edge: connector tools; HTTP request tools other than 1.0; and any built-in tool or escalation at a revision its agent cannot take. Recompiling that source drops the tool or escalation. Do not recompile such a flow from decompiled source; edit the `.flow` instead.
