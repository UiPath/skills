# Agentic Process

*Exact signatures, fields, and defaults: `agenticProcess()`.*

Invoke a deployed Maestro agentic process.

Signature: `agenticProcess({ key, name, folderPath?, location?, projectId?, inputs?, inputSchema?, returns? })`
`key` is required (the end of the node type); `folderPath` is expected for a published process; a sibling project of the same solution takes `location: 'in-solution'` and `projectId` instead ([below](#in-solution-sibling)).
Find the key and the argument names as [Orchestrator Processes](or-processes.md#getting-the-inputs-and-outputs) says.

```ts
.step('intake',
  agenticProcess({
    key: '<PROCESS_RELEASE_KEY>',
    name: 'ProcurementProcess',
    folderPath: 'Shared',
    inputs: { productId: 1 },
  }))
```

See [Orchestrator Processes](or-processes.md) and use the `ProcessOrchestration`, `CaseManagement`, and/or `Flow` process types to locate an agentic process and determine its contract.

## At a glance

Run a deployed Maestro agentic process synchronously.

Signature: `agenticProcess({ key, name, folderPath?, location?, projectId?, inputs?, inputSchema?, returns?, form?, completion? })`.

```ts
.step('intake', agenticProcess({ key: processKey, name: 'ProcurementProcess',
  folderPath: 'Shared', inputs: { productId: 1 } }))
```

Confirm identity and argument names live; declared outputs may still be null;
`.onError(...)` is supported. `form: 'bpmn' | 'flow' | 'case'` picks the published
form; `completion: 'fire-and-forget'` waits for nothing — details below.

**Finding the key and the contract: [`or-processes.md`](or-processes.md#getting-the-inputs-and-outputs)**

## General

- Declared outputs can be returned as `null`

## Forms and fire-and-forget completion

One `agenticProcess()` covers all three published forms; `form` selects the
wire identity: `'bpmn'` (default — Maestro BPMN process orchestration),
`'flow'` (published Maestro Flow), `'case'` (Case Management process).

`completion: 'fire-and-forget'` dispatches the process and continues
immediately: `returns` is forbidden, the step publishes no output (reading
`$vars.<step>.output` is a check error), and only dispatch failures route
through `.onError(...)`. Local replay treats it as dispatch-only.

```ts
.step('launchReview', agenticProcess({ key: reviewKey, name: 'ClaimsReview',
  folderPath: 'Shared', form: 'flow', completion: 'fire-and-forget',
  inputs: { claimId: input('claimId') } }))
```

To type an argument differently from its value (for example an object filled
from an expression), add `inputSchema`; keep one a decompiled step carries. See
[Orchestrator Processes](or-processes.md#argument-types-inputschema).

## In-solution sibling

To call a sibling project of the SAME solution — for example another Flow,
with `form: 'flow'` — set `location: 'in-solution'` and `projectId`, and omit
`folderPath`:

```ts
.step('notify', agenticProcess({ key: localResourceKey, name: 'Notifier',
  form: 'flow', location: 'in-solution', projectId: localProjectKey,
  inputs: { message: input('who') }, returns: { echoed: 'string' } }))
```

- **Where the two ids come from.**
<!--skill-flavor:agentic-sibling-register:start-->
  Register the sibling and refresh resources
  (`uip solution projects add`, then `uip solution resources refresh`), then
<!--skill-flavor:agentic-sibling-register:end-->
  run `uip maestro flow registry list --local --output json` from the Flow
  project directory. The generated
  `resources/solution_folder/process/<type>/<Project>.json` carries the same
  pair: `resource.key` → `key`, `resource.projectKey` → `projectId`. Glob for
  the file (`process/*/<Project>.json`) rather than guessing `<type>`, and
  never invent either id; the full recipe is in
  [agent.md](agent.md#task-created-in-solution-coded-agent).
- **No `folderPath`.** The sibling has no folder until the solution is
  deployed.
- **Inputs and returns are yours to declare**, using the sibling's own
  argument names and casing; `uip maestro flow registry get --local` shows
  them when the sibling's manifest lists them.

`check` refuses a `folderPath` beside `location: 'in-solution'` (`AGENTIC_LOCAL_HAS_FOLDER`; drop it, or drop `location` to call the published copy), a `form` that is none of `'bpmn'`, `'flow'`, `'case'` (`AGENTIC_FORM_UNKNOWN`), an input called `fireAndForget` (`AGENTIC_RESERVED_INPUT`), and `returns` beside `completion: 'fire-and-forget'` (`FIRE_AND_FORGET_RETURNS`).
Naming the sibling with `project: '<Project>'` instead of the two ids is not built in this preview; read both ids from the resource file.
Set `projectId` on a step you author: Studio Web's Run node reads it to deploy the sibling first.
