# Subflow

*Exact signatures, fields, and defaults: `subflow()`.*

Subflow packages a child Flow authored in the same source file as one parent
step.

Signature: `subflow(childFlow, { childInput: expression, ... })`.

```ts
const child = flow('normalize').input({ raw: types.string })
  .output({ clean: types.string })
  .step('trim', script(trim, { returns: { clean: 'string' } }))
  .return({ clean: out('trim', 'clean') });          // no .build() on a child
export default flow('parent').input({ text: types.string }).output({ clean: types.string })
  .step('normalized', subflow(child, { raw: input('text') })).return({ clean: out('normalized', 'clean') }).build();

function trim($vars: FlowVars) { return { clean: String($vars.start.output.raw).trim() }; }
```

A child is declared with `const` ABOVE the flow that runs it and ends at `.return(...)`, with no `.build()`.
Read the child's own inputs with `input(...)` in an expression slot, or as `$vars.start.output.<name>` in a script function: the compiler renames the child's start node when it copies the child under the caller's step (the compiled `.flow` shows the name; it was `start2` here), so never hand-write the renamed name, which changes whenever the flow does.
A script body written as a string that splices `input(...)` with a ``js`` template cannot be read from a child (`check`: "is a read, which a later stage reads"): use the function form.
See [`manual-trigger.md`](manual-trigger.md).

Use a child for a meaningful contract or a unit of reuse, not as a speed
optimization or an arbitrary split. Local instrumentation observes the parent
step's data path; it does not turn that boundary into a separate deployed job.

Read a child output by its declared name — `out('reverse', 'reversed')`, never a bare
`out('reverse')`. The compiler serializes each call's body under top-level `subflows`.
The same child can be reused at any nesting depth; copied node ids and references
are re-keyed together so every call site remains isolated.

## At a glance

Run a child Flow authored in the same file as one parent step.

Use a child for a meaningful contract or reuse boundary, not arbitrary splitting or speed; children can be reused at any nesting depth.
Read a child's inputs with `input(...)` or `$vars.start.output.<name>`: the compiler renames its start node, so a bare `$vars.raw` is wrong.
