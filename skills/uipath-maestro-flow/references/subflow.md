# Subflow

*Exact signatures, fields, and defaults: `subflow()`.*

Subflow packages a child Flow authored in the same source file as one parent
step.

Signature: `subflow(childFlow, { childInput: expression, ... })`.

```ts
const child = flow('normalize').input({ raw: types.string })
  .output({ clean: types.string })
  .step('trim', script({ code: js`return ${input('raw')}.trim();`.js, returns: { clean: 'string' } }))
  .return({ clean: out('trim', 'clean') }).build();
export default flow('parent').input({ text: types.string }).output({ clean: types.string })
  .step('normalized', subflow(child, { raw: input('text') })).return({ clean: out('normalized', 'clean') }).build();
```

Read the child's own inputs with `input(...)`, not a hand-written `$vars.raw`. A
declared input is bound to the node that starts its flow, and a child's start
node is named after the CALLER — `<callerStepId>Start`. The script above emits
`return $vars.normalizedStart.output.raw.trim();`, so hand-writing the reference
would both be wrong and break the moment the parent step is renamed. See
[`manual-trigger.md`](manual-trigger.md).

## Parent values

Pass a parent value in as a child input. The child stays reusable, and `check`
verifies the binding.

A child can also read these by name, at any nesting depth:

- the output of a parent step that runs before the subflow: `out('prep', 'tag')`, or `$vars.prep.output.tag` in a script
- a parent `.var()`: `v('note')`, or `$vars.note` in a script

A flow that does this runs correctly, so do not rewrite an existing one only for
that. The child then works only under a parent that has that step or variable. An
older `@uipath/maestro-builder-sdk` reports the read as `UNKNOWN_REF` or
`EXPR_UNDECLARED_REF`, although it resolves at run time.

A parent INPUT does not resolve: `input('x')` in the child reads the child's own
start node.

## When to use a subflow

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
Read a child's inputs with `input(...)`: its start node is named `<callerStepId>Start`, so a bare `$vars.raw` is wrong.
