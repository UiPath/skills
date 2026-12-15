# Manual Trigger

The manual trigger is the default start node. It represents an on-demand call
from a person, test, API, or parent automation; there is no factory call.

Signature: omit `.trigger(...)` and declare caller values with `.input(...)`.
Pass `.trigger(manual(), { updates })` only when the default root needs its own
variable rows ([below](#other-variable-updates-on-a-trigger)).

```ts
export default flow('lookup').input({ id: types.string }).output({ value: types.string })
  .step('read', script({ code: 'return $vars.start.output.id;' }))
  .return({ value: out('read') }).build();
```

Choose this trigger only when something will supply each run's inputs. A local
run is a valid execution of that contract, but it does not prove that any
external caller or deployment integration exists.

A flow's declared inputs are published as the trigger node's OUTPUT, so
`input('name')` reads `$vars.start.output.name` — `out('start', 'name')` is the
same reference spelled the long way. Do not read an input as a bare `$vars.name`.
It resolves only by accident — a manual trigger also emits a process-level copy of
each input — and is null under any other trigger. The designer reports it as
"Property 'name' does not exist", and `check`, `compile` and `uip maestro flow
validate` all refuse it. `$vars.name` is the spelling for a `.var()` or an output.

This holds for EVERY trigger kind, not just the manual one. A declared input is
bound to whichever node starts the flow (that binding is the `triggerNodeId` on
the emitted variable), so an `onEvent(...)` flow reads its inputs through its
trigger too. The difference is only in what ELSE is there: an event trigger's
output carries the connector's payload alongside the declared inputs, so
`$vars.start.output.subject` and `$vars.start.output.queueName` can both be
live references on the same node.

The node's id is `start` by default and is addressable. Rename it with
`.triggerId('intake')` and every input reference follows
(`$vars.intake.output.name`).

Inside a `subflow` body the same form addresses the CHILD's own start node,
which the compiler renames when it copies the child — `input()` and the script
function form's `$vars.start.output.<name>` follow it, so this matters only if
you hand-write a `$vars.…` string in a child script string.

## At a glance

The default start node accepts on-demand caller input; omit `.trigger(...)`.

Signature: `flow(id).input({...}).step(...).build()`.

Choose it when a caller, test, or another process should start each run.

## Multiple entry points

A flow may have more than one root. `.trigger()` / `.input()` stay the DEFAULT
root unless an entry point says `default: true`;
`.entryPoint(id, trigger, { inputs?, version?, updates?, default? }, prefixFn?)` adds another
— its own trigger node, its own scoped inputs (read them with
`entryInput('<id>', '<name>')`, i.e. `$vars.<id>.output.<name>`), and an
optional prefix that runs before the root joins the first shared step. A prefix
that ends terminally (or hands off with `.stepToRef(...)`) joins nothing.

`{ default: true }` on one `.entryPoint()` makes that root the default
(`isDefaultEntryPoint`) instead of `.trigger()`. `.trigger()` keeps its id, its
inputs and every `input()` read. Decompile writes it when the `.flow` has a root
named `start` and marks a different root as the default, for instance a trigger
added to the `.flow` outside the SDK source. A `.flow` with no root named
`start` opens with its marked root as `.trigger()` and needs no `default`. Keep
the option when you edit the source. Keep the option when you
edit a decompiled source: without it, `.trigger()` becomes the default and the
flow starts from a different trigger.

Every root's inputs need their own names. Inputs, outputs and vars share one
namespace, `uip maestro flow validate` refuses two globals with the same id even
on different triggers, and each entry point's caller-facing input is keyed by
that id. So two roots cannot both take `amount`; `check` refuses it ("has the same name as an input of the flow; rename one of them").

<!--skill-flavor:manual-trigger-entry-point:start-->
To run a root other than the default, pass `--entry-point <id>` (the `id` you
gave `.entryPoint`; the default root's trigger is `start` unless the flow sets
`.triggerId(...)`) to `uip maestro flow debug` or `uip maestro flow process run`.
<!--skill-flavor:manual-trigger-entry-point:end-->

### One input, whichever root fired: a variable and `{ updates }`

`{ shared: '<var>' }` on an input is not built in this preview: `check` refuses it ("the input has a format or a shared key, which no wire member holds"), and so does a decompiled source that holds it.
To hand the shared body "the input, whichever root started the run", declare one `.var()` and let each root copy its own input into it with the trigger's `{ updates }`:

```ts
export default flow('refund-intake')
  .input({ amount: types.number })                                  // default root
  .var('refundAmount', types.number)
  .trigger(manual(), { updates: { refundAmount: input('amount') } })
  .entryPoint('review', manual(), {
    inputs: { reviewedAmount: types.number },                       // second root
    updates: { refundAmount: entryInput('review', 'reviewedAmount') },
  })
  .output({ summary: types.string })
  .step('summarize', script(summarize, { returns: 'string' }))      // shared body
  .return({ summary: out('summarize') })
  .build();

function summarize($vars: FlowVars) { return 'refund of ' + $vars.refundAmount; }
```

- **The copy is one row per root on its TRIGGER node**, in `variables.variableUpdates[<triggerId>]`: `start` gets `refundAmount ← $vars.start.output.amount` and `review` gets `refundAmount ← $vars.review.output.reviewedAmount`.
- **The copy runs before that root's prefix**, so a prefix can read `$vars.refundAmount` too.
- **Read it as a var:** `v('refundAmount')` in an Expr slot, `$vars.refundAmount` in script code.
- **A root that feeds nothing** leaves the variable at its default, or null.
- `.trigger(manual(), { updates })` is needed on the default root only to carry its own copy; without it the default root's input stays a plain `input('amount')` read.

### Other variable updates on a trigger

`.trigger(spec, { updates })` and `.entryPoint(id, spec, { updates })` write
rows on that root's trigger node. The rows run when the root fires, in the order written, and can read what the trigger
published. For instance, take a field of the payload and keep the variable's
own value when the field is missing:

```ts
flow('investigate')
  .input({ payload: types.object })
  .var('doc', types.object)
  .trigger(manual(), { updates: { doc: js`${input('payload')}.document ?? ${v('doc')}` } })
```

This writes `doc ← $vars.start.output.payload.document ?? $vars.doc` under
`variableUpdates.start`. `check` judges the targets as it does a step's
(`UPDATE_INPUT_READONLY`, `UPDATE_UNKNOWN_VAR`). A subflow child's
`.trigger(manual(), { updates })` writes the rows on its Start node.

### Reshaping per root: a prefix

When a root's input needs *reshaping* before the body can use it (a lookup, a
default, a different shape), not a plain copy, give that root a prefix. The
prefix runs on that root only, then joins the first shared step:

```ts
flow('order-intake')
  .input({ order: types.object })                       // default (manual) root
  .entryPoint('nightly', scheduled({ every: 'R/P1D' }), {
    inputs: { batchDate: types.string },
  }, (b) => b.step('loadBatch', script({
    code: 'return { note: $vars.nightly.output.batchDate };', returns: 'object' }))
    .stepToRef('normalize'))                            // join the shared body
  .step('normalize', script({ code: 'return 1;' }))     // shared body
```

A prefix does not join the shared body by itself in this build: end it with `.stepToRef('<first shared step>')`, as above. Without that edge `check` warns that the path does not end (`PATH_STOPS`) and the root's run stops after the prefix.
The two combine: trigger `{ updates }` copy what is the same on every root, and a prefix
reshapes the rest.
