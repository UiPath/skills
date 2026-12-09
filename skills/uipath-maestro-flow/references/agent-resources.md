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
  escalation: [{ variant: 'quick-form', name: 'Confirm', outcomes: ['Approve', { name: 'Reject', then: 'end' }],
    recipients: ['reviewer@example.com'],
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

An escalation gives the agent's case to a person and waits for their outcome. Two variants, each a node on the agent's `escalation` handle:

| Variant | Give | Form the reviewer sees |
| --- | --- | --- |
| Action app (default) | `app` | The deployed Action Center app's |
| Quick form | `variant: 'quick-form'` and `fields`, no `app` | Inline: the rows of a [human task](hitl.md) form |

`check` refuses either mixed form. Compile writes each escalation as Studio Web writes the same configuration: action app at revision 1.3, quick form at 1.4, on every agent kind, plus a `resource.json` built as the canvas builds it. `version` pins an older revision: action app `'1.0'` to `'1.3'`, quick form `'1.0'` to `'1.4'`, and 1.2 or later on a voice agent. Keep a pin decompile printed; do not add one.

<!--skill-flavor:escalation-sdk-version:start-->
**Needs an SDK whose `dist/api-index.md` lists `EscalationMemory`.** Older SDKs accept every option below with no finding, but compile the action app at 1.1, drop `memory`, write typed recipients wrong, and write a `{ name, then }` outcome as `[object Object]`. Upgrade the copy in use: run `npm install @uipath/maestro-builder-sdk@latest` in a workspace with its own `node_modules` copy (used before the global one), else run `npm install -g @uipath/maestro-builder-sdk@latest`. If it still does not list `EscalationMemory`, give only `name`, `description`, `app: { key, name, folderPath, inputs, outputs }` or a quick form's `fields`, email-string `recipients`, string `outcomes`, `taskTitle`, `priority` and `labels`, and tell the user the other options need a newer SDK.
<!--skill-flavor:escalation-sdk-version:end-->

### Action app

```ts
.step('review', inlineAgent({
  model: 'gpt-5.4', systemPrompt: '…', userPrompt: 'Invoice {{input.invoiceId}}',
  inputs: { invoiceId: input('invoiceId') },
  escalation: [{
    name: 'InvoiceReview',
    description: 'Escalate an invoice over the approval limit',
    app: {
      key: '<APP_KEY>', name: 'InvoiceApproval', folderPath: 'Shared/Approvals', version: 2,
      inputs: {
        type: 'object',
        properties: { InvoiceId: { type: 'string' }, Amount: { type: 'number' }, DueDate: { type: 'string', format: 'date-time' } },
        required: ['InvoiceId'],
      },
      outputs: { Approved: 'boolean', Comment: 'string' },
      dotnetTypes: { inputs: { Amount: 'System.Decimal', DueDate: 'System.DateTime' } },
      inputDescriptions: { InvoiceId: 'The invoice number, as on the PDF' },
    },
    recipients: [{ kind: 'group', id: '<GROUP_ID>', displayName: 'Finance' }],
    outcomes: ['Approve', { name: 'Reject', then: 'end' }],
    taskTitle: 'Review invoice {{input.invoiceId}}',
    priority: 'high', labels: ['finance'], actionableNotifications: true,
    memory: { similarity: 0.9, fields: [{ name: 'Amount', weight: 0.7 }, { name: 'InvoiceId', weight: 0.3 }] },
  }],
}))
```

Resolve `key`, `name`, folder and argument names from one tenant resource, as for a [human task's app](hitl.md#action-app-inputs-and-answers). The app's settings are those Studio Web's app picker records:

- `folderPath`: the app's Orchestrator folder (`'Shared/Approvals'`). Omit it for an app shipped in this solution: compile writes `'solution_folder'`, the `Folder` that `uip solution resources list` reports for it.
- `inputs` / `outputs`: a flat map of field types (`{ InvoiceId: 'string' }`), or a JSON Schema with an object root for what a flat map cannot say: a required argument, a list (`{ type: 'array', items: { type: 'string' } }`), a date (`{ type: 'string', format: 'date-time' }`). Compile writes either as given.
- `version`: the app's deploy version, a whole number other than 0. Omit it for 1. The picker writes `-1` for an app whose version is not a number.
- `dotnetTypes`: the .NET type of each argument, by side. An unlisted argument gets its JSON type's mapping (`System.String`, `System.Double`, `System.Int32`, `System.Boolean`, else `System.Object`).
- `inputDescriptions`: a description per input, as Studio Web's Inputs panel edits them. Nothing reads them at run time, and Studio Web clears them when it opens compiled output.
- An app with none of `inputs`, `outputs`, `version` and `dotnetTypes`, on an escalation with no `outcomes`, is an app the tenant serves without a schema (a workflow action app): compile writes only its name, key and folder. Give `inputs: {}` for an app with a schema that takes no input.

### Quick form

```ts
escalation: [{
  variant: 'quick-form', name: 'ClaimReview',
  fields: [
    { id: 'reason', type: 'string', direction: 'input', description: 'Why the claim needs a review' },
    { id: 'claim', type: 'string', direction: 'input', value: out('prepare', 'claimRef') },
    { id: 'currency', type: 'string', direction: 'input', value: 'EUR' },
    { id: 'approved', type: 'boolean', direction: 'output', required: true },
  ],
  outcomes: ['Approve', { name: 'Send back', then: 'end', extra: { outcomeType: 'Negative' } }],
  formExtra: { title: 'Claim review' },
  recipients: ['claims-lead@example.com'],
  taskTitle: 'Review claim {{input.claimId}}',
}]
```

Here `prepare` is a script step that returns `{ claimRef }`, and the agent's `inputs` declare `claimId`. `fields` are the rows of a [human task](hitl.md) form. A field the agent hands the reviewer (`direction: 'input'`) or asks them to correct (`'inOut'`) takes one of:

- no `value`: the model fills the field when it escalates, prompted by its `description` (`reason`);
- a reference, `out()` or `input()` (`claim`): it becomes an agent input named by its flat name (`prepare__output__claimRef`), which the form reads. Compute an expression in a script step and bind that step's output: compile refuses a computed value (`INLINE_AGENT_COMPOSITE_INPUT`);
- a literal of the field's type, `'EUR'`, `42` or `true` (`currency`).

A field with a `value` takes no `description`. Each outcome also takes `id` (defaults to a slug of the name), `primary` (defaults to the first outcome only) and `extra`, the row keys the SDK has no option for, such as `outcomeType` (`'Positive'`, `'Negative'` or `'Neutral'`). `then` is always what the agent does; `extra.action` (`'Continue'` or `'End'`) is the row's own action when Studio Web's Outcome behavior panel overrides it. `formExtra` carries the form's own keys the same way, such as `title`; never `schemaId`, `fields` or `outcomes`. Studio Web's form editor drops a key it does not know the next time a user edits the form.

### Shared settings

- `recipients`: who gets the task. A string is an email address. A typed recipient is `{ kind: 'email', address }`, `{ kind: 'user', id, displayName }`, `{ kind: 'group', id, displayName }`, `{ kind: 'groupName', name }`, `{ kind: 'emailAsset', asset, folderPath? }` or `{ kind: 'groupNameAsset', asset, folderPath? }`. The runtime assigns the task to the first recipient only: give one, and a group to reach several people. Give at least one recipient that is not an asset: `uip maestro flow validate` refuses an escalation with none (`ESCALATION_RECIPIENT_REQUIRED`). An asset with no `folderPath` is written with `folderPath: ''`.
- `outcomes`: what the reviewer can pick, in order. A string continues the agent. `{ name, then: 'end' }` stops it with `TERMINATION_ESCALATION_REJECTED`, a user-category error.
- `taskTitle`: fixed text with the agent's `{{input.<name>}}` placeholders, as its prompts take them. Read an asset as Studio Web's title editor inserts one, `'Ticket for {{ $assets.<alias> }}'`: compile names it `$agent.assets__<alias>` and declares that agent input. Do not use an `Expr` title: the agent runtime does not evaluate it.
- `priority`: `'low'`, `'medium'` (default), `'high'` or `'critical'`.
- `labels`: text labels on the task.
- `actionableNotifications`: send the task as an actionable notification. Default `false`.
- `memory`: [escalation memory](#escalation-memory).

### Escalation memory

With `memory`, the agent first looks for a memorized answer to a similar escalation, and memorizes each new answer.

```ts
memory: { fields: ['InvoiceId', 'Amount'] }
memory: { similarity: 0.9, fields: [{ name: 'Amount', weight: 0.7 }, { name: 'InvoiceId', weight: 0.3 }] }
memory: { enabled: false, similarity: 0.65, searchMode: 'semantic', fields: ['claim'] }
```

- `fields`: the inputs that decide what is similar: an action app's input names, or a quick form's `input` and `inOut` field keys. Each is a name or `{ name, weight }`. Weights are fractions that add up to 1; names alone share equally what the weighted fields leave.
- `similarity`: 0 to 1, default 0.8. `searchMode`: `'hybrid'` (default) or `'semantic'`.
- `enabled`: default `true`. `false` turns memory off and keeps the other settings, as Studio Web does.
- Needs revision 1.3 or later: never pin an older `version` with `memory`.

Escalation memories are kept in the agent's memory space, and the agent's own `memory` is not authorable ([Memory](#memory)). So `check` warns `FLOW_AGENT_ESCALATION_MEMORY_NO_AGENT_MEMORY` on every escalation with memory on: expected, not a failure. Report it to the user. For escalation memory to keep answers, the agent needs a memory space: attach one as [Memory](#memory) shows.

### Escalation codes

All are `FLOW_AGENT_ESCALATION_<CODE>`. A code found by compile is refused by `compile` and reported by `check` as an error.

| Code | Found by | Cause → fix |
| --- | --- | --- |
| `NO_RECIPIENT` | `check` warning | No recipient; `validate` refuses it. Add one. |
| `RECIPIENTS_MULTIPLE` | `check` warning | The runtime assigns the first only. Give one; a group reaches several people. |
| `RECIPIENT_ASSET` | `check` warning | Only asset recipients: Studio Web cannot edit them, and `validate` refuses them. Add an email, user, group or group name. |
| `RECIPIENT_ASSET_FOLDERS` | `check` warning | One asset name read from two folders resolves to one asset. Give each folder's asset its own name. |
| `RECIPIENT_INVALID` | `check` error | A malformed or empty recipient (`id: ''`). Fill each key its kind needs. |
| `RECIPIENT_KIND` | compile | A `kind` outside the six. Use one of the [shared settings'](#shared-settings) kinds. |
| `OUTCOME_DUPLICATE` | `check` error | Two outcomes of one name, or quick-form rows of one `id`. Rename one. |
| `OUTCOME_INVALID` | compile | Neither a name nor `{ name, then }`, or a `then` other than `'continue'` and `'end'`. |
| `OUTCOME_OPTION` | compile | `id`, `primary` or `extra` on an action app's outcome: the app defines its outcomes. Keep `name` and `then`. |
| `PRIORITY` | compile | Not one of the four priorities. Omit it for `'medium'`. |
| `TITLE_EXPRESSION` | `check` warning | An `Expr` title. Write fixed text with `{{input.<name>}}`. |
| `TITLE_ASSET_PATH` | `check` warning | An asset's property (`$assets.<alias>.Username`) or an alias with `__`: Studio Web refuses both at publish. Read the whole asset, by an alias without `__`. |
| `TITLE_ASSET_CONFLICT` | compile | A variable or node named `assets`, or starting `assets__`, takes the asset's input name. Rename it. |
| `APP_VERSION` | compile | `app.version` is 0 or a fraction. Omit it for 1. |
| `APP_SCHEMA_INVALID` | `check` error | `inputs` / `outputs` the storage schema refuses: a property `type` outside the seven JSON types, or a root key it drops. Use a flat map, or only JSON types. |
| `APP_INPUT_UNKNOWN` | `check` warning | `inputDescriptions` for an input the app does not declare. Fix the name, or drop it. |
| `APP_SETTING_INVALID` | compile | `dotnetTypes` or `inputDescriptions` not text by argument name. |
| `FIELD_VALUE_INVALID` | compile | A `value` on an output field, one with no text form, a number or boolean on a field of another type, or one naming the field's own id. Omit it for the model to fill the field. |
| `FIELD_VALUE_AND_PROMPT` | `check` error | A shown field with a `value` and a `description`. Drop one. |
| `FIELD_KEY_DUPLICATE` | `check` error | Two fields of one key on one side of the form; an `inOut` field counts on both. |
| `FORM_INVALID` | `check` error | An `extra` or `formExtra` value Studio Web's form editor refuses: an `outcomeType` outside the three, a `title` that is not text. |
| `FORM_EXTRA_INVALID` | compile | `formExtra` sets `schemaId`, `fields` or `outcomes`, or is on an action app. |
| `NO_FIELDS` | `check` error | A quick form with neither `fields` nor `outcomes`. Add what the reviewer answers. |
| `MEMORY_INVALID` | compile | An unknown key, a `searchMode` other than the two, or a field that is neither a name nor `{ name, weight }`. |
| `MEMORY_SETTING_INVALID` | `check` error | Similarity outside 0 to 1, a weight outside (0, 1], weights that do not add up to 1, or a field named twice; on or off. |
| `MEMORY_NO_FIELDS` | `check` error | Memory on with no `fields`. Name the inputs, or set `enabled: false`. |
| `MEMORY_FIELD_UNKNOWN` | `check` error | Memory on, matching on a field that is not one of the escalation's inputs. Name an app input, or a quick form's `input` / `inOut` key. |
| `MEMORY_NO_AGENT_MEMORY` | `check` warning | Memory on; the agent has no `memory`. Expected: see [escalation memory](#escalation-memory). |
| `VERSION` | compile | A revision pin its agent cannot take (the message lists those it can), or `memory` on a pin below 1.3. Drop the pin. |

A title placeholder naming no declared input is `INLINE_AGENT_UNDECLARED_PLACEHOLDER`, as in a prompt.

### What compile owns, and what source cannot say

Compile owns each escalation's `resource.json`: an escalation removed from the source loses it, and its app's row in `bindings_v2.json`, on the next compile, unless another `.flow` beside it still references it. Editing a saved flow: [below](#editing-a-saved-escalation).

Deliberate, or not supported yet:

- **A title asset's binding.** The run reads `$assets.<alias>` through the flow's `bindings` pair `asset_<alias>` / `asset_<alias>_folderPath`, which Studio Web declares when the asset is picked in the title editor. Compile does not write that pair. For a new asset title, tell the user to insert the asset on the canvas.
- **Agent memory.** `check` refuses the agent's own `memory` (`AGENT_MEMORY_NOT_AUTHORABLE`); attach it with the CLI ([Memory](#memory)).
- **Out of scope:** Validation Station tasks, more than one channel, recipient types the six kinds do not cover, and guardrail policies on an escalation. Decompile reports each.

### Editing a saved escalation

Decompile prints each escalation Studio Web saved as an `escalation` entry, read from the copy the canvas reads: the node when the agent carries its own configuration, else its `resource.json`. It takes the action app at 1.0 to 1.3, the quick form at 1.0 to 1.4, and the legacy `uipath.agent.resource.escalation` node, read as the variant its `inputs.type` names. It pins `version` below compile's default. SDKs whose `dist/api-index.md` does not list `EscalationMemory` read only quick form 1.2 and 1.3 and action app 1.1 to 1.3, and leave a `TODO` for the others ([decompile gaps](#voice-and-conversational-agents)).

Edit an escalation in [the safe project loop](brownfield.md#the-safe-project-loop): decompile, edit the entry, `check --source --baseline`, merge. Merge names what it carried:

```text
flow-merge: wrote <source-uuid>/resources/<dir>/resource.json (carries channels[0].priority)
flow-merge: wrote <source-uuid>/resources/<new-dir>/resource.json (carries added resource)
```

What comes back:

- A title variable becomes an `{{input.<name>}}` placeholder named by its flat name, and the agent declares that input. A conversational agent declares none, so there it stays text, reported. An asset stays `{{ $assets.<alias> }}`.
- The app's `inputs` / `outputs` print as a flat map when that is exactly what they lower to, else as the JSON Schema; `dotnetTypes` only where they differ from the derived types.
- A quick-form field's binding becomes its `value`. A binding with code in it (the form editor's Expression mode) stays in the field's `extra`, which compile writes back.
- Escalation memory becomes `memory`, each weight as Studio Web stored it: `0.30000000000000004` stays. Leave it.

A value an option cannot carry prints `flow-decompile: warning: escalation "<name>" on agent "<agent>": …`; `--strict` makes each an error, except the label:

| On the canvas | Decompile | A fresh `compile` | `flow merge` onto the saved file |
| --- | --- | --- | --- |
| Node label other than the default | Warning, even under `--strict` | Labels the node with the escalation's name | Keeps the label |
| Description (`display.subLabel`), icon color (`display.color`) | Warning; error under `--strict` | Drops them | Keeps them |
| Escalation disabled | Warning; error under `--strict` | Writes it enabled | Keeps it disabled, an edit to it included |
| Quick form's `schemaId`, memory row ids | Not carried, no report | Writes derived ids | Keeps the `schemaId` |
| Flow `bindings` pair `asset_<alias>` / `asset_<alias>_folderPath` of a title asset | No report | Drops it | Keeps it, with a `flow-merge: warning: the round trip drops the binding row for asset …` that `--strict` does not refuse |
| More than one channel, a Validation Station, an assignee type Studio Web does not offer, guardrail policies | Warning; error under `--strict` | Writes only the first channel, a plain escalation, no such assignee, no policies | Keeps them while you edit other nodes. An edit to that escalation rewrites its `resource.json` as compile does: a second channel is dropped with no merge warning, even under `--strict` |

So always merge onto the saved file; never install a fresh compile of a decompiled escalation. Make no source edit to an escalation decompile reported in the last row: tell the user to make that change on the canvas. An agent whose memory space was attached on the canvas does not merge at all: [brownfield.md](brownfield.md#inline-agent-escalations).

Whether and when to escalate is model judgment: [inline-agent.md](inline-agent.md#human-escalation).

## Memory

Do not give `inlineAgent` a `memory`; `check` refuses it (`AGENT_MEMORY_NOT_AUTHORABLE`). An escalation's own `memory` is authorable: [escalation memory](#escalation-memory). Find the space, declare it in the solution, then attach it to the sidecar after the last `compile`. `add` attaches only an existing space; an empty list means stop and report it. `--field` takes a sidecar `inputSchema` key, e.g. `start__output__userQuestion`. `<MEMORY_SPACE_NAME>` and `<MEMORY_SPACE_FOLDER>` are the list row's `Name` and `Folder`:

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
- **Voice definitions.** Compile writes each resource definition with the voice agent as an allowed source, as the designer does; built-in tools therefore use version 1.2. Escalations use the revisions they use on every agent kind ([Escalation](#escalation)).
- **Revision pins.** Studio Web moves built-in tools and escalations to newer revisions when it opens a flow. Decompile keeps such a revision as the resource's `version` pin: built-in tools 1.1 or 1.2 (`batchtransform` 1.2 only; `summarize` also 1.3), an escalation below compile's default (action app 1.0 to 1.2, quick form 1.0 to 1.3). Voice agent takes 1.2 or later. Keep the pin; compile writes that revision back. Escalation pins need SDK 6.127.1 or later, and SDKs whose `dist/api-index.md` does not list `EscalationMemory` read only quick form 1.2 and 1.3 and action app 1.1 to 1.3; they leave a `TODO` for the others.
- **Voice escalations.** Studio Web's voice agent has no escalation handle, so no voice escalation can be compared with a canvas save. Compile writes it as on the other kinds.
- **No agent `memory`.** Voice and conversational agents take no `memory`, so escalation memory on warns `FLOW_AGENT_ESCALATION_MEMORY_NO_AGENT_MEMORY` and has nowhere to keep answers. Leave `memory` out, or set `enabled: false`.
- **Conversational escalations.** A conversational agent declares no inputs. A `{{input.<name>}}` in its escalation title is an error (`INLINE_AGENT_UNDECLARED_PLACEHOLDER`): write the title as fixed text. A quick-form field's reference `value` writes the form's binding but no agent input for it, and whether the run fills that field is not established: prefer no `value`, so the model fills the field.
- **Decompile gaps.** These receive a `TODO` for their edge: connector tools; HTTP request tools other than 1.0; `analyzefiles` at 1.3; and any built-in tool or escalation at a revision its agent cannot take. Recompiling that source drops the tool or escalation. Do not recompile such a flow from decompiled source; edit the `.flow` instead.
