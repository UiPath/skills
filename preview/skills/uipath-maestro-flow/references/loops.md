# Loops

Run a body once per collection member: `.loop(name, collection, bodyFn, options?)`. Keep per-item dispatch and decisions in the body. Write values needed after the loop to a `.var()` via a body step's `{ updates }`; parallel results differ (`parallel: true` in [Loop options](#loop-options)).

Loops are sequential by default (`parallel: false`). In the body, read `$vars.<loop>.currentItem` and `$vars.<loop>.currentIteration`, or `v('<loop>.currentItem')` from the builder. The item is named after the LOOP, never the collection: there is no `$vars.item`, `$vars.currentItem`, or `$vars.<collection>`; a branch or step deciding on the item names the loop, so loop `eachIssue` reads `$vars.eachIssue.currentItem.priority`, never `$vars.item.priority`, which resolves to nothing and takes the false arm on every iteration without erroring. A one-armed branch (rest of the iteration in its yes arm) skips the rest of one iteration without terminating the run: when its condition is false, that iteration completes and the loop advances. A non-2xx HTTP result fails its step and faults the loop; end an `.onError()` handler on that step with `.continue()` to skip that item ([Loop options](#loop-options)).

`currentIndex` is not an output of the loop: `check` refuses a read of it (`OUTPUT_FIELD_UNDECLARED`, listing `collection`, `currentItem`, `currentIteration`, `error`, `output`); use `currentIteration - 1` for a 0-based index. Do not rely on `currentIteration`'s exact base: 2.4 documents 1-based, but local `flow-debug` currently reads 0 for the first item and the cloud runtime is unverified ([flow-builder-sdk#874](https://github.com/UiPath/flow-builder-sdk/issues/874)). If the result depends on the number, confirm it with a live `uip maestro flow debug` run ([ask first](operate.md#debug--a-real-end-to-end-run)).

## At a glance

Every `.loop()` emits `core.logic.loop` 2.4. Body writes use `{ updates }`, never a mutation node. Read `$vars.<loop>.currentItem` and `$vars.<loop>.currentIteration`, not legacy `currentIndex`. Options are `parallel: true`, `completionCondition` (checked after each iteration), `body.break()` (exits the loop), and `body.continue()` (advances to the next item).

## Loop options

`.loop()` emits the 2.4 definition with inner `start`/`continue`/`break` handles, matching the registry and designer.
The legacy 1.0.0 loop (`{ version: '1.0.0' }`) cannot be wired in this build unless the flow carries its definition: `check` refuses it, asking for a version that has one or `.definitions()`; do not edit a 1.0.0 loop you find in a decompiled flow, and say so in the report.
A `retry` option on a loop or a do-while is not built: `check` refuses it ("not implemented on a loop or a do-while; remove it, or put it on a step inside the body"), so put `retry` on a step in the body.
`parallel: true` runs iterations concurrently; read the next bullets before using it.

- On every loop, sequential or parallel, do not read `$vars.<loop>.output` when the body has an HTTP step: a deployed run gives a `null` entry for each pass whose HTTP step succeeded, and `flow debug` drops the HTTP step from each entry. A step that did not run in a pass carries the previous pass's value. Collect each pass in an `array` `.var()` instead, appending from the body step's `{ updates }`: `.var('rows', types.array, [])` and ``{ updates: { rows: js`$vars.rows.concat([$vars.call.output.body])` } }``. A sequential loop appends safely. A parallel loop with an HTTP body step has no safe result path (next bullet): run it sequentially.
- `parallel: true` runs iterations concurrently. Their `{ updates }` writes overwrite one another in no fixed order, so a `.var()` updated by all iterations retains only some writes. Read script results after the loop from `$vars.<loop>.output` instead, when every body step is a script that runs in every pass: one entry per item in collection order, each `{ <bodyStep>: { output } }`. Do not use parallel when a body step reads `currentItem`; iterations do not isolate it (30 items produced 26 distinct values, run `Completed`, no warning), so run that loop sequentially.
- `completionCondition` is checked after each iteration and stops the loop when true.
- `body.break()` exits the whole loop from inside an arm; its path is terminal, like `.terminate()` but loop-scoped, and automatically shows the loop's `breakEnabled` handle.
- `body.continue()` advances to the next iteration from an arm or `.onError()` handler through the loop's continue handle; its path is terminal. Without it, a handler inside the body ends the whole run on its own End. Do not use `.stepToRef('<the loop>')`: it re-enters from the outer input and restarts the loop.

```ts
.loop('each', input('items'), (body) => body
  .step('call', http({ url: 'https://api.example.test/items', method: 'POST', managed: true }))
  .onError((h) => h
    .step('logFailure', script({ code: 'return "logged";' }))
    .continue()))
```

```ts
.var('found', types.string, '')
.loop('scan', input('items'), (body) => body
  .step('probe', script({ code: 'return $vars.scan.currentItem;', returns: 'object' }),
    { updates: { found: js`$vars.probe.output.id` } })
  .branch('hit', js`$vars.probe.output.score > 90`, (t) => t.break()),
  { completionCondition: js`$vars.found !== ""` })
```

## Do while

`.doWhile(name, condition, bodyFn, { label?, limit?, breakEnabled? })` runs the body, then repeats while the condition is true; the condition is checked AFTER each pass, so the body always runs at least once (`core.logic.dowhile`). The container publishes no data output: write results to a `.var()` inside the body with `{ updates }`. `limit` caps iterations at 1–10,000; blank means the platform default of 10,000. `body.break()` and `body.continue()` work exactly as in `.loop()`. A body-step failure can route to `.onError()` after `.doWhile(...)`, as with `.loop()` ([error-handling.md](error-handling.md)).

```ts
.var('page', types.number, 1)
.doWhile('paginate', js`$vars.fetch.output.body.hasNextPage === true`, (body) => body
  .step('fetch', http({ url: tmpl`https://api.example.test/items?page=${v('page')}`,
    method: 'GET', managed: true, returns: { hasNextPage: 'boolean' } }),
    { updates: { page: js`$vars.page + 1` } }),
  { limit: 50 })
```
