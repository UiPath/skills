# Agent resource families

*Exact signatures, fields, and defaults: `inlineAgent()`. Prompting and inputs: [inline-agent.md](inline-agent.md).*

Inline-agent capabilities are ARTIFACT nodes on handles, not control-flow steps: tools on `tool`, a context index on `context`, and escalation on `escalation`.
Author each on `inlineAgent`; the compiler emits its node and edge.
`voiceAgent` and `conversationalAgent` accept only `context` of these in this preview; see [Voice and conversational agents](#voice-and-conversational-agents).
Context index: [inline-agent.md](inline-agent.md#context-grounding).

```ts
.step('triage', inlineAgent({
  model: 'gpt-5.4', systemPrompt: '…', userPrompt: '…',
  tools: [
    { kind: 'builtin', tool: 'summarize' },
    { kind: 'function', key: '<FUNCTION_RELEASE_KEY>', name: 'acme-echo', folderPath: 'Shared/acme-echo' },
  ],
  escalation: [{ name: 'Confirm', app: { key: '<APP_RESOURCE_KEY>', name: 'Confirm', folderPath: 'Shared/Approvals' } }],
}))
```

## Tool kinds

| Kind | What it is | Identity you must supply | Built in this preview |
| --- | --- | --- | --- |
| `builtin` | Platform tool | `tool: 'summarize'` or `'batchtransform'` | yes; `analyzefiles` is not written yet |
| `connector` | Integration Service operation | `connector` + `operation`, and `connection` + `folder` by name; see [inline-agent.md](inline-agent.md#tools) | yes, once the lock holds the operation |
| `process` / `api` / `flow` / `maestro` / `agent` / `function` | Deployed resource or sibling project | `key` + `name` + `folderPath` (`'solution_folder'` for a sibling); see [inline-agent.md](inline-agent.md#tools) | yes |
| `ixp` | Published IxP project | `projectId` + `name` | no |
| `mcp` | MCP server's tools | `name` + `key` + `slug` | no |
| `a2a` | Remote agent delegation | `name` + `key` + `slug` | no |
| `clientside` | Tool the calling application runs | `name` plus `inputs`/`returns` | no |
| `httpRequest` | Built-in HTTP tool | nothing | no |

For a kind that is not built, `check` and `compile` refuse the step: "its family answered not-implemented for inline-agent.tools.mcp: … is a tool of the kind mcp, which is not written yet".
Do not work round it with `rawNode`.
Use what is built: an HTTP call becomes an `http()` step before or after the agent, and a remote agent or an MCP-backed capability is reached through a process or agent the inline agent can start (the `process`, `api`, `agent` kinds).
A client-side tool has no equivalent in this preview: tell the user.

For the per-instance resource kinds the node TYPE is minted from the supplied identity (`uipath.agent.resource.tool.<kind>.<key>`); a wrong key emits an unresolvable node.
Read identities from the tenant.
Put each tool node's definition in the lock, as `check` says: `uip maestro registry prepare uipath.agent.resource.tool.function.<key>` (`check` warns `NODE_TYPE_NO_DEFINITION` until then).

## Escalation

The built variant is app-backed: `escalation: [{ name, app: { key, name, folderPath } }]`, naming the deployed Action Center app that owns the form.
`folderPath` is its Orchestrator folder (`'Shared/Approvals'`).
`variant: 'quick-form'` (a form inline in the escalation) is not built: `check` says the quick-form escalation "is not authorable on a tenant and is not written yet".
For an inline form, put a `hitl()` step with `fields` after the agent instead ([hitl.md](hitl.md)).

## Memory

`inlineAgent` takes no `memory` in this preview: `check` answers that the option "is not written yet: no stored node or example has one, and the memory space is behind a tenant flag".
An agent with memory is created in the designer.
Do not write `memory`; no `agent.json` is written for an inline agent, so there is nothing to attach a memory space to from the command line.

## Evidence boundary

Every resource here is tenant data, runtime behavior, or both.
No local rung calls a remote agent or asks a client application to run a tool.
`check` and offline `validate` prove minted node types, correct-handle wiring, and declared contracts; resource existence and returned values require platform evidence.

## Voice and conversational agents

- **Only `context` is built.** `voiceAgent` and `conversationalAgent` accept `context`; `tools`, `escalation` and `entities` are refused ("not written yet"), and `conversationalAgent` also refuses `guardrails`.
  A voice or chat agent that needs a tool starts one from a step before or after it.
- **A context index needs `id`.** Each `context` row takes the index GUID as `id` (the tail of the resource node type); a row without it is refused ("has no id, or an id that is not a GUID").
  Put the context node's definition in the lock with `registry prepare` as `check` says.
- **A voice agent's context** is also written as a `resource.json` beside the voice agent's `agent.json` ([voice.md](voice.md)).
