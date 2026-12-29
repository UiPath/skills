# Queue Item

*Exact signatures, fields, and defaults: `queueItem()`.*

Create work on an Orchestrator queue, optionally waiting for another automation
to process it.

Signature:
`queueItem({ queue, folderPath, key?, item, priority?, reference?, deferDate?, dueDate?, wait?, returns? })`.

```ts
.step('enqueue', queueItem({ queue: 'Invoices', folderPath: 'Shared',
  key: queueKey, item: { InvoiceId: input('invoiceId') },
  reference: input('invoiceId'), wait: false }))
```

## At a glance

Create an Orchestrator queue item, optionally waiting for its consumer.

Check tenant uniqueness/schema settings; wait only when a consumer exists and its result is needed.

## Reading what the create returned

The node's output carries the Orchestrator record of the item it created — `Id`,
`Key`, `UniqueKey`, `Reference`, `Status` and the rest of the queue-item schema.
Read a field with `out('<step>', '<Field>')`; do NOT add a script step to
re-derive it, and do not invent a variable for the item:

```ts
.step('enqueue', queueItem({ queue: 'Invoices', folderPath: 'Shared',
  key: queueKey, item: { InvoiceId: input('invoiceId') } }))
.return({ itemKey: out('enqueue', 'Key') })
```

`out('enqueue', 'Key')` is the whole read. It serializes to
`$vars.enqueue.output.Key`, the spelling the runtime resolves. A `script()` step
that reads the node and republishes the key is longer and adds nothing.

## Act on an existing queue item

Four built-in nodes finish or remove items that are already on a queue. They
have no typed builder, so carry each with
[`rawNode`](placeholder.md#unknown-node-types) at version `1.0`. Do not search
for a connector or call Orchestrator over HTTP. Not every tenant serves them: if
`uip maestro registry prepare <nodeType> --refresh` does not find one, stop and
report that the tenant does not serve it. The table is each node's complete
input list.

| To | `nodeType` | `inputs` |
|---|---|---|
| Finish a transaction | `core.action.queue.set-transaction-status` | `transactionItem`, `status`: `'Successful'` or `'Failed'`; with `'Failed'` also `errorType`: `'BusinessException'` or `'ApplicationException'`, `errorReason`, `errorDetails?` |
| Show progress | `core.action.queue.set-transaction-progress` | `transactionItem`, `progress`: any text |
| Put it back for later | `core.action.queue.postpone-transaction-item` | `transactionItem`, `postponeDate`, `dueDate?`: both ISO 8601, `dueDate` not before `postponeDate` |
| Delete items | `core.action.queue.delete-items` | `items`: an array of queue items |

```ts
.step('reject', rawNode({
  nodeType: 'core.action.queue.set-transaction-status', version: '1.0',
  inputs: { transactionItem: '=js:$vars.start.output.transaction', status: 'Failed',
    errorType: 'BusinessException', errorReason: '=js:$vars.start.output.rejectReason' } }))
```

- **Copy the names and values exactly.** `validate` reports a missing required
  input, but passes a misspelled optional one (`reason`) and any `status` text.
- `transactionItem` is the whole queue item object, not its `Id`: the item also
  carries the folder its queue is in. The item must be in progress: one that a
  queue trigger delivered, or that the caller had already started. One that
  `queueItem()` just created is not, and no node starts it.
- **Delete does not check the status**: it also deletes items in progress or
  finished. Keep only the items whose `Status` is `New` before the delete. Each
  needs its `Id` and `RowVersion`, all from one folder.
- An empty list fails the delete, so guard it with a `.branch(...)` when the
  list, once filtered, can be empty.
- Delete returns the number deleted: read `out('<step>')`, with no field. The
  other three return nothing to read.
- `core.action.queue.get-items` (list items) and `core.action.queue.bulk-add`
  (add many) also exist. Do not carry them with `rawNode`: each names a queue,
  and `rawNode` does not bind it. `check` and `compile` pass, but the queue is
  left unresolved. Take the list as a flow input, add items with `queueItem()`,
  or report the gap. Leave a `rawNode` that `decompile` wrote for one as is:
  `merge` keeps its queue, `compile` alone drops it.

## Tenant settings

Queue-level settings are not present in source. A queue may require unique
references or enforce an item schema. Inspect it with
`uip or queues list --all-folders`; derive a required reference from run input
rather than using a constant that works only once.

## Whether to wait

Use `wait: true` only when the current Flow needs the consumer's result and a
real automation drains the queue. Otherwise enqueue and let a separate process
own consumption. For a waiting step, decide whether failed/abandoned processing
should be handled or should fault this Flow.

## Evidence boundary

Replay uses a synthesized item/result. Live mode creates a real item and, for a
wait, polls its real state. A green create proves the producer side only; a
green wait also depends on the external consumer and should preserve its item
key and terminal state as evidence.
