# Placeholder

*Exact signatures, fields, and defaults: `mock()`.*

A placeholder says that a real capability belongs at this point in the graph
but does not exist yet.

Signature: `mock()`.

```ts
.step('extractInvoice', mock())
.step('continueWithInput', script({
  code: 'return $vars.assumedInvoiceId;' }))
```

Use a real script when downstream work needs temporary fixed data; that script
has the same behavior locally and after deployment. A script is never a
stand-in for the capability itself (an extraction, an external service, a
connector action). Search first, as [SKILL.md, "Choose the node before
writing it"](../SKILL.md) says, and use the node it finds; for extraction, an
agent, or a process, run the search exactly as the family reference gives it
([`ixp.md`](ixp.md), [`agent.md`](agent.md)). Use a placeholder only when that
search comes back empty; it makes the missing capability visible. Do not use it
merely to disable a step or as the only work in a finished Flow. A [draft skeleton](draft-skeleton.md) is all `mock()` boxes by design.

A mock publishes nothing, and this build's `check` does not flag a later step that reads it: keep every read of a mock out of conditions and inputs,
and feed that step from a separate step, as in the example above;
never replace the mock with a script that fakes its output.
In a draft skeleton, route on an input or a `.var()` instead ([rule 6](draft-skeleton.md#what-a-skeleton-is)).

## At a glance

Mark where a real capability will be inserted later.

Use a script for local fixed data, never in place of a capability the request needs; use a placeholder only to expose a capability gap the search proved.

## Unknown node types

`mock()` is a deliberate placeholder — a node that stands in for work not yet
decided. It is NOT the way to carry a node the SDK has no factory for: it
compiles to `core.logic.mock`, so the original type is gone.

For that, use `rawNode({ nodeType, version, inputs?, outputs? })`. It carries
the definition the platform serves for that `nodeType@version`, so the node
keeps its identity and its inputs:

```ts
.step('exotic', rawNode({
  nodeType: 'uipath.exotic.thing', version: '2.1',
  inputs: { where: '=js:$vars.start.output.scope' },
}))
```

When authoring, omit `manifest`.
`check` and `compile` read the definition from the registry lock by `nodeType` + `version`.
When the lock lacks it they warn `NODE_TYPE_NO_DEFINITION` and the `fix` prints the command that fills it:
`uip maestro registry prepare <nodeType>` (`--definition <file>` with the saved output of `uip maestro flow registry get <nodeType> --output json` when the host cannot ask the tenant).
Use the version `registry get` shows.
If the resource was redeployed with a changed schema, the lock still holds the old definition: run `registry prepare <nodeType> --refresh`.

The `inputs` of a raw node are wire values, not builder values: an `input('x')` or `out('s')` in them is refused ("is a builder value, which a later stage reads").
Write a runtime expression as the wire string, for example `'=js:$vars.start.output.scope'`.

Never hand-write a `manifest`: it validates locally and fails on the tenant, which resolves the node against its own catalog.
A `manifest` that `decompile` emitted stays as written; it wins over the lock.

**Prefer a typed factory** whenever one exists: it carries the family's check
rules, its defaults and its output contract, none of which a raw node can know.

**Never for a connector.**
A `uipath.connector.*` node type written as a raw node keeps its inputs verbatim, so the emitted connector node has no `inputs.detail` and no connection binding: `uip maestro flow validate` only warns ("Connector is not configured") and the run can never reach Integration Service.
The situation that tempts it, a body field refused as an unknown input because the static definition does not carry it, is what `uip maestro registry prepare <key> --action <action> -f ...` exists for (add `-f tenantEntityName=<Entity>` for a Data Service operation); see the [parent-field loop](connector-params.md#schema-dynamic-operations-the-parent-field-loop).

`decompile` emits `rawNode(...)` for any node type it cannot name, hoisting the
manifest to a `const` beside the flow, so an unknown node keeps its type and
version through a round trip. So `mock()` in decompiled source means
the flow really contains a placeholder.
