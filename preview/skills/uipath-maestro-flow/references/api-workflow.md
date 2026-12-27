# API Workflow

*Exact signatures, fields, and defaults: `apiWorkflow()`.*

Run a coded API workflow, deployed or a sibling in the same solution, as a
serverless Orchestrator job.

Signature: `apiWorkflow({ key, name, folderPath, inputs?, inputSchema?, returns? })`, or
`apiWorkflow({ key, name, location: 'in-solution', projectId, inputs?, inputSchema?, returns? })`
for an API workflow in the same solution (see [In the same solution](#in-the-same-solution)).
`key` is required (the end of the node type `uipath.core.api-workflow.<key>`); find it, and the argument names, as [Orchestrator Processes](or-processes.md#getting-the-inputs-and-outputs) says.
Orchestrator often leaves an API workflow's contract blank, so `prepare` prints `not recorded` for a side; then keep `returns`, as below.

```ts
.step('age', apiWorkflow({ key: '<WORKFLOW_RELEASE_KEY>', name: 'NameToAge', folderPath: 'Shared',
  inputs: { name: input('name') }, returns: { age: 'integer' } }))
```

## At a glance

Run a coded API workflow and wait for its job result.

Published workflow: confirm identity and exact argument casing on the tenant.
In-solution sibling: read them from the sibling project
([In the same solution](#in-the-same-solution)). `.onError(...)` is supported.

**Finding the key and the contract: [`or-processes.md`](or-processes.md#getting-the-inputs-and-outputs)**

## Tenant contract

For a published workflow, the key, name, and folder must describe one deployed
resource. Confirm its actual input/output names and casing from the tenant. See
[Orchestrator Processes](or-processes.md) and use the `Api` process type for the
shared, pagination-safe resource-discovery procedure.

`.onError(...)` is supported on API workflow steps. Choose a handler only when
the scenario wants recovery; otherwise a faulted job may need to fault the Flow.

To type an argument differently from its value (for example an object filled
from an expression), add `inputSchema`; keep one a decompiled step carries. See
[Orchestrator Processes](or-processes.md#argument-types-inputschema).

## In the same solution

An API workflow that is a sibling project of the Flow, in the same solution, is
not published yet, so it has no folder. Write it with `location: 'in-solution'`
and `projectId` instead of `folderPath`:

```ts
.step('notify', apiWorkflow({
  key: localResourceKey,
  name: '<ApiWorkflowProject>',
  location: 'in-solution',
  projectId: localProjectKey,
  inputs: { name: input('name') },
}))
```

- **Where the two ids come from.** Same recipe as an in-solution function
  ([published-function.md](published-function.md#in-the-same-solution)), with
  `process/api/` in place of `process/function/`:
  `resources/solution_folder/process/api/<ApiWorkflowProject>.json`,
  `resource.key` → `key`, `resource.projectKey` → `projectId`. Never invent
  either.
- **`inputs` and `returns`** come from the sibling's `Workflow.json`:
  `input.schema.document.properties` and `output.schema.document.properties`,
  each field's `type`. Its `entry-points.json` `input`/`output` may be `null`,
  so do not read them there. The sibling is not on the tenant yet; do not look
  it up there.
- `check` refuses a `folderPath` beside `location: 'in-solution'` (`APIWF_LOCAL_HAS_FOLDER`): the in-solution binding's folder is `''`, filled in at deploy.
  Naming the sibling with `project: '<ApiWorkflowProject>'` instead of the two ids is not built in this preview.
  Set `projectId` on a step you author: Studio Web's Run node reads it to deploy the sibling first.
- A decompiled in-solution step (folder `''`) comes back as
  `location: 'in-solution'`. Keep it that way when editing; never add a
  `folderPath`.

## Evidence boundary

Replay uses the authored contract. Live evidence should identify the real job,
its input arguments, completion status, and returned output. Job completion does
not by itself prove the coded workflow's business result is correct.
