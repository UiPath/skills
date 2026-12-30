# Published function

*Exact signatures, fields, and defaults: `publishedFunction()`.*

A **Function** is a small, single-purpose unit of code deployed to Orchestrator
as its own resource. `publishedFunction()` invokes one as a single step
(`uipath.core.function.<key>`, dispatched as
`Orchestrator.ExecuteFunctionAsync`).

Signature: `publishedFunction({ key, name, folderPath, inputs?, inputSchema?, returns? })`, or
`publishedFunction({ key, name, location: 'in-solution', projectId, inputs?, inputSchema?, returns? })`
for a coded function in the same solution (see [In the same solution](#in-the-same-solution)).

```ts
.step('echo', publishedFunction({
  key: '<FUNCTION_RELEASE_KEY>',
  name: 'acme-echo',
  folderPath: 'Shared/acme-echo',
  inputs: { message: input('message') },
  returns: { echoed: 'string' },
}))
.step('relay', script({ code: 'return $vars.echo.output.echoed;' }))
```

## At a glance

Run a deployed Orchestrator **Function** — a small unit of code published as its
own resource — as one step.

```ts
.step('echo', publishedFunction({ key: functionKey,
  name: 'acme-echo', folderPath: 'Shared/acme-echo',
  inputs: { message: input('message') }, returns: { echoed: 'string' } }))
```

A function is usually deployed into a folder of its OWN name — read `folderPath`
from the tenant rather than assuming `'Shared'`, since the binding's resourceKey
is `<folderPath>.<name>`.

## Identity

Three fields, none of them derivable:

- **`key`** — the function's GUID; it becomes the node type's suffix, so a wrong
  one emits a node the tenant cannot resolve. Find it with
  `uip maestro flow registry search "uipath.core.function"`. Registry reads are
  cached for 30 minutes: if the function is missing, run `registry pull --force`
  once and search again.
- **`name`** — the function's own name in Orchestrator.
- **`folderPath`** — the folder it is deployed in. **A function is usually
  deployed into a folder of its OWN name** (`'Shared/acme-echo'`, not
  `'Shared'`). The binding's `resourceKey` is `<folderPath>.<name>`, so
  assuming `'Shared'` points the dispatch at nothing while still validating.

Two steps on the same function share ONE binding pair, exactly as the other
published families do.

## In the same solution

A coded function that is a sibling project of the Flow, in the same solution,
is not published yet, so it has no folder. Write it with
`location: 'in-solution'` and `projectId` instead of `folderPath`:

```ts
.step('math', publishedFunction({
  key: localResourceKey,
  name: '<FunctionProject>',
  location: 'in-solution',
  projectId: localProjectKey,
  inputs: { invoice_amount: input('invoice_amount') },
  returns: { variance_pct: 'number', summary: 'string' },
}))
```

- **Where the two ids come from.**
<!--skill-flavor:function-sibling-register:start-->
  Register the sibling and refresh resources
  (`uip solution projects add`, then `uip solution resources refresh`), then
<!--skill-flavor:function-sibling-register:end-->
  run `uip maestro flow registry list --local --output json` from the Flow
  project directory. The generated
  `resources/solution_folder/process/function/<FunctionProject>.json` carries
  the same pair: `resource.key` → `key`, `resource.projectKey` → `projectId`.
  Never invent either; the full recipe is in
  [agent.md](agent.md#task-created-in-solution-coded-agent).
- **A coded agent can land under `process/function/` too** (see
  [agent.md](agent.md#task-created-in-solution-coded-agent)). Check the
  sibling's own `entry-points.json`: `entryPoints[0].type` is `"function"` for
  a coded function. If it is `"agent"`, use
  `agent({ location: 'in-solution', flavour: 'coded', … })`, not
  `publishedFunction()`: the wrong factory validates and dispatches the wrong
  service type.
- **`returns`** comes from the same `entry-points.json`:
  `entryPoints[0].output.properties`, each field's `type`. The resource file's
  `spec.entryPoints`
  holds the same schema as a JSON string. The rule in
  [Declaring what it returns](#declaring-what-it-returns) still applies.
- `check` refuses a `folderPath` beside `location: 'in-solution'` (`FUNCTION_LOCAL_HAS_FOLDER`): the in-solution binding's folder is `''`, filled in at deploy.
  Naming the sibling with `project: '<FunctionProject>'` instead of the two ids is not built in this preview.
  Set `projectId` on a step you author: Studio Web's Run node reads it to deploy the sibling first.

## Declaring what it returns

Declare `returns` for every field anything reads from the step's output. The
function's real output arguments live on the tenant and authoring is offline,
so `returns` is what makes `out('<step>', '<field>')` a declared read — nothing
here could tell a real field from a typo. `registry get uipath.core.function.<key>` shows what the
platform synthesizes for a deployed one.

To type an argument differently from its value (for example an object filled
from an expression), add `inputSchema`; keep one a decompiled step carries. See
[Orchestrator Processes](or-processes.md#argument-types-inputschema).

## Which family to reach for

| The deployed thing | Factory |
| --- | --- |
| A Function (a unit of code, its own resource) | `publishedFunction()` |
| A coded API workflow | `apiWorkflow()` |
| An RPA process | `rpaWorkflow()` |
| A Maestro process orchestration | `agenticProcess()` |

They share one emit path and differ only in service type and binding subtype, so
picking the wrong one produces a flow that validates and dispatches nothing.
Match the family the scenario names.

## Evidence boundary

Offline `check` and `validate` prove the node type, the binding pair and the declared
output schema. That the function exists, accepts those arguments, and returns
those fields is platform evidence — `.onError(...)` is supported for the
dispatch failing.
