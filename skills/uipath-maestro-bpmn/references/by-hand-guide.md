# Building by hand

For what the scripts can't do: any change to an existing process other than adding steps, and the parts of a given design that pseudocode can't say. You edit `<Name>.bpmn.ts`, TypeScript that builds the process, and compile it to `<Name>.bpmn`.

## Rules

1. Edit `<Name>.bpmn.ts`, never the `.bpmn`: compiling overwrites edits made there.
2. Start from the source the script wrote, or decompile the `.bpmn`; never from an empty file. Leave its first line and its `.preserve(…)`, `.flowIds(…)` and `.metadata(…)` calls as they are: they hold what nothing else derives.
3. Fix every error `check` prints before you compile. It finds what `validate` accepts, such as a variable nothing declares. Write every expression as `=js:` ([exceptions](bpmn-runtime.md#variables-and-the-process-contract)).
4. Keep the user's layout. After changing an existing process run `refresh` and `validate`, and `format` without `--relayout` only when one of them reports `No diagrams found`, `MISSING_DI_SHAPE` or `MISSING_DI_EDGE`; then run both again. When the user asks to tidy the diagram, run `format --relayout`, then `refresh` and `validate`, and tell them it moved every shape they placed. When they only say it is hard to read, offer the relayout and wait. Never set coordinates by hand. If `format --help` has no `--relayout`, plain `format` lays out the whole diagram again and drops pools, lanes, colors and placement; tell the user, unless there was no diagram.
5. Retry a failing step with `retry` ([Retry](bpmn-runtime.md#events-and-timers)), never a drawn loop of gateways, timers or `.goto()`.
6. The process returns only what its end events map, and a step writes only a variable it owns ([Process contract](bpmn-runtime.md#variables-and-the-process-contract)).
7. Pick the element that starts something in Orchestrator by its `ProcessType`, not its name ([Orchestrator work](bpmn-runtime.md#http-and-orchestrator-work)). Another system for a step (Outlook to Gmail) changes its element and what it is connected to, not the rest of the process.
8. Fix each `validate` warning the process causes, once. If it is still printed, leave it, and tell the user what it means for them in their words. Never add a step or change a value only to silence one. `[(xml)] unknown attribute` is no problem.

## Copy a given design

An image, a diagram or an approved design document is copied exactly: every item is a step, every arrow a path, each rule stays on the step it names, and every stated default stays as it is. Never merge, drop or invent one. A step the design draws once and reaches from several paths is built once ([Structure by nesting](#structure-by-nesting)).

1. For an image, first [list what it shows](image-transcription-guide.md).
2. Write the design as pseudocode, one step per item in the design's own words, then model and connect it (steps [1](../SKILL.md#step-1-write-the-process-as-pseudocode) to [3](../SKILL.md#step-3-connect-the-steps)). A gap in the design is a question to the user. When nobody will answer, take the most literal reading and say which in one line after the message.
3. Compare `uip maestro bpmn check <Name>.bpmn.ts --graph` with the design, item by item and path by path.
4. Change by hand only what differs and pseudocode can't say, then [check and compile](#check-and-compile).

## Change an existing process

<!--skill-flavor:change-existing:start-->
```bash
uip maestro bpmn decompile <Project>/<Name>.bpmn -o <Name>.bpmn.ts --style nested
# edit <Name>.bpmn.ts
uip maestro bpmn check <Name>.bpmn.ts --source --baseline <Project>/<Name>.bpmn
uip maestro bpmn check <Name>.bpmn.ts --graph   # ~> marks an implied path
uip maestro bpmn merge <Name>.bpmn.ts --original <Project>/<Name>.bpmn
uip maestro bpmn refresh <Project> --output json
uip maestro bpmn validate <Project>/<Name>.bpmn --output json
```

`merge` keeps everything you didn't touch, layout included. `check --baseline` counts only errors your edit caused: fix those, and leave the `(pre-existing, not counted)` ones unless asked. Keep no other `.bpmn` in the workspace. Details: [Brownfield](bpmn-runtime.md#brownfield-editing).
<!--skill-flavor:change-existing:end-->

## Check and compile

<!--skill-flavor:check-and-compile:start-->
A new process the script made, after a change by hand:

```bash
node "<SKILL_DIR>/scripts/finish.mjs" --name <Name>
```

Run it from the folder that holds `<Name>.bpmn.ts`. It checks, compiles, lays out and validates the process, uploads it again when the script had uploaded it, and returns the message as `say` and `ask`. From then on every change is by hand: `model.mjs` won't rebuild it.

When the scripts can't run at all, because this `uip` has no `registry catalog`, tell the user to update it. To build without it, first look for a solution (`.uipx`) in, above or right below this folder. When there is one and the request doesn't name it, your whole reply is the `which solution` message, before any command below. Then:

```bash
uip maestro bpmn init <Name> --output json      # <Project> is Data.Path
uip maestro bpmn decompile <Project>/<Name>.bpmn -o <Name>.bpmn.ts --style nested
# write the steps into <Name>.bpmn.ts
uip maestro bpmn check <Name>.bpmn.ts --source
uip maestro bpmn check <Name>.bpmn.ts --graph
uip maestro bpmn compile <Name>.bpmn.ts -o <Project>/<Name>.bpmn
uip maestro bpmn format <Project>/<Name>.bpmn
uip maestro bpmn refresh <Project> --output json
uip maestro bpmn validate <Project>/<Name>.bpmn --output json
```

- `init` joins a solution (`.uipx`) in this folder or above it, else it makes `<Name>Solution`. Never create a solution over an existing one: that unregisters every project in it. For a new solution of another name, make it with the `uipath-solution` skill first, then run `init` inside it.
- When the user names the `.bpmn` path, pass its folder: `--path <FOLDER>`. `init` refuses a folder that already holds a project; ask before `--force`, which overwrites it.
- Keep `<Name>.bpmn.ts` at the workspace root, with no `package.json` beside it, and exactly one `<Name>.bpmn`, in the project.
- It needs `@uipath/maestro-builder-sdk` 6.136.0 or later, installed globally: `npm ls -g @uipath/maestro-builder-sdk`.
<!--skill-flavor:check-and-compile:end-->

`refresh` is part of every build: skipping it leaves `entry-points.json` naming a start event that is gone, and `validate` fails. For connector steps, run `check` and `compile` in the folder where `prepare` ran ([Connectors §3](connectors.md#3-the-loop-author--check--prepare--check--compile)).

## Find a resource

What a step uses has to exist in the tenant. These only read. Run them in one Bash call, with one or two words of the step's name as `<WORD>`:

| The step needs | Command |
|---|---|
| A process, agent, API workflow, function, case or flow | `uip solution resources list --kind Process --search "<WORD>" --output json`, then keep the rows of the right `Type`: `process`, `agent`, `api`, `function`, `CaseManagement`, `Flow`, `processOrchestration` |
| A queue | `uip solution resources list --kind Queue --search "<WORD>" --output json` |
| A business rule | `uip rules list --all-folders --limit 10000 --output json` |
| A Data Fabric entity | `uip df entities list --include-folders --output json`, and a `UiPath Data Fabric` connection |
| A connection | `uip is connections list --all-folders --output json`, matched on `ConnectorName`, never on the key: Slack's key contains `salesforce` |

Use a resource only when its name and folder show it does the step's work. A lookup that fails says nothing about what exists: tell the user you couldn't check. Which connection to take: [Connectors §3](connectors.md#3-the-loop-author--check--prepare--check--compile).

A step with nothing to use yet stays a plain `.task()` with its name. When the user wants the step kept ready for a process that doesn't exist yet, use the pair of bindings in [Work dispatch](bpmn-runtime.md#http-and-orchestrator-work).

## Parallel branches

`.fork()` goes on when every branch has arrived, once each. `check` and `validate` don't see a branch that never arrives, or arrives twice, and the process then waits forever. So in a branch:

- An early end stops the whole process: `.endEvent(id, { name, terminate: true })`, or `error: '<ErrorName>'` when a handler takes it, never both. Inside a `.subProcess()`, `terminate` ends only that part: end with an `error` and catch it on the sub-process.
- A deadline or error handler that goes on needs another step after it on the same branch, where it comes back. On the last step of a branch it has to end the process.
- `.goto()` stays inside its own branch.
- Repeat a whole fork by going to the step before it, never to the fork. A step right before a fork has no handler that goes on; put a plain step between.

In `check --graph`, `<fork>_join` may have no more `Incoming` than the fork has `Outgoing`.

## API index

<!--skill-flavor:api-index-location:start-->
Indexed in the INSTALLED PACKAGE, not here; `.d.ts` spans vary by build.

If `node_modules/@uipath/maestro-builder-sdk/dist/bpmn-api.md` exists, search the needed field, method, or shape (`outputVar`, `humanTask`, `HttpOpts`) and read only its row. Do not read `dist/**/*.d.ts` with that package; `check --source` reports wrong option names/types with line numbers. Use `dist/api-index.md` by exported symbol (`BpmnBuilder`) only when long-form `@remarks` or `@example` is needed.

Without `bpmn-api.md`, use `dist/api-members.md` by field/method and `dist/api-index.md` by exported symbol; match one name and read its complete declaration and doc comment, not either file end to end.
<!--skill-flavor:api-index-location:end-->

## Builder methods

| Surface | Builder/API | Reference | Example |
|---|---|---|---|
| Process/nested scopes | `bpmn`, `subProcess` | [Builders](#api-index) | `examples/NotifyChannel.bpmn.ts` |
| Variables/inputs/outputs | `vars`, `var`, `input`, `output`, `schemas`, `schema` | [Process contract](bpmn-runtime.md#variables-and-the-process-contract) | `examples/NotifyChannel.bpmn.ts` |
| Orchestrator assets (text, integer, boolean, secret, credential) | `asset`, `assetRef`; read only in an activity's inputs, never through the Orchestrator connector | [Assets](assets.md) | — |
| Node output | `outputs` (job builders) or `outputRows` (`.activity()`, `.scriptTask()`), not a process `.var()` | [Process contract](bpmn-runtime.md#variables-and-the-process-contract) | `examples/InvoiceApproval.bpmn.ts` |
| Imported state | `preserve` | [Process contract](bpmn-runtime.md#variables-and-the-process-contract) | `examples/InvoiceApproval.bpmn.ts` |
| Events | event methods | [Events](bpmn-runtime.md#events-and-timers) | `examples/NotifyChannel.bpmn.ts` |
| Activity error/timer/message | activity body `onError`, `onTimer`, `onMessage` | [ActivityBuilder](#api-index) | `examples/InvoiceEscalation.bpmn.ts` |
| Gateways | gateway methods | [GatewayOpts](#api-index) | `examples/NotifyChannel.bpmn.ts` |
| In-place decision/split/wait | `choose`, `fork`, `race`, `goto` | [ChooseArm](#api-index) | `examples/InvoiceEscalation.bpmn.ts` |
| Whole-scope safety net | `eventSubProcess` | [Event sub-process scope](bpmn-runtime.md#events-and-timers) | `examples/InvoiceEscalation.bpmn.ts` |
| Script/assignment (`scriptTask` computes: totals, counts, decisions; `task` only assigns) | `scriptTask`, `task` | [Script tasks](bpmn-runtime.md#script-tasks) | `examples/ContractRegistry.bpmn.ts` |
| HTTP | `http` | [HTTP](bpmn-runtime.md#http-and-orchestrator-work) | `examples/InvoiceEscalation.bpmn.ts` |
| Orchestrator jobs/queues | start/execute/queue methods | [Work dispatch](bpmn-runtime.md#http-and-orchestrator-work) | `examples/InvoiceApproval.bpmn.ts` |
| Business rule | `businessRule` | [Work dispatch](bpmn-runtime.md#http-and-orchestrator-work) | — |
| Human work; always inline form | `humanTask` | [Human tasks](bpmn-runtime.md#human-task-outcomes) | `examples/InvoiceEscalation.bpmn.ts` |
| Connectors/external work | `connector`, `externalAgent`, `externalWorkflow` | [Connectors](connectors.md) | `examples/NotifyChannel.bpmn.ts` |
| Connector event start/wait | `eventTrigger`, `waitForEvent` | [Connector events](connectors.md#6-connector-events) | — |
| Data Fabric | `dataService` | [Connections](bpmn-runtime.md#connectors-and-bindings) | `examples/ContractRegistry.bpmn.ts` |
| Any registry type, typed method or not | `activity` | [Registry extension types](bpmn-registry.md#registry-extension-types) | `examples/InvoiceApproval.bpmn.ts` |
| Metadata/package/layout | `metadata`, project metadata, `bpmn format` | [Contract metadata](bpmn-packaging.md#contract-metadata) | `examples/NotifyChannel.bpmn.ts` |
| Recurring shapes | `choose`, `race`, `subProcess` with `loop`, `eventSubProcess` | [Loops, waits, failures and queues](#loops-waits-failures-and-queues) | — |

## Structure by nesting

Use nesting wherever it expresses a relationship; it lowers to the same elements/flows as explicit methods, and `.sequenceFlow()` may be mixed freely. `examples/InvoiceEscalation.bpmn.ts` is a complete nested process; `examples/InvoiceApproval.bpmn.ts` is a 71-element import lifted by `bpmn decompile --style nested`, retaining seven explicit merge/fan-out flows. A short chain with a boundary timer and error, a `choose` and an error net: [Nested shape](minimal-shape.md#nested-shape).

- Declare a boundary event on its guarded activity in that activity's body; never write `attachedTo`. Interrupting paths rejoin after the activity; non-interrupting paths run beside it and must end with an end event, `.goto()`, or explicit flow. On a `.fork()` branch's last activity, the statement is the fork join; a failure handler must end with `.endEvent(<id>, { terminate: true })` or an error end, or add another branch statement; a plain end stalls the join ([Parallel branches](#parallel-branches)).
- `choose` arms require `when` or `otherwise: true`; fallback is the default flow; name no flow id, the SDK assigns one. Arms rejoin at the next statement, using `<id>_join` only when multiple arms reach it. Inside a `.fork()` branch an arm has more limits: [Parallel branches](#parallel-branches).
- Consecutive elements in arms/handlers run in order; branch with `choose`/`fork`/`race`, not a bare gateway, and jump with `.goto(id)`.
- An event sub-process guards its containing scope and catches what closer handlers did not; a boundary handler guards one activity. Put it inside a multi-instance sub-process to fail one iteration rather than the whole run. An error net's start captures the caught error by default into `vars.<net>_Error` (for `eventSubProcess('failures', { error: true }, …)`, `vars.failures_Error`), a JSON string read with `JSON.parse(vars.failures_Error)` ([Events and timers](bpmn-runtime.md#events-and-timers)). Each net id is unique; display names may be `Error`, but the default capture is never bare `vars.Error`. The `Error` spelling that IS fixed is the capture row's `source="=Error"`, the key the engine seeds the payload under, which the SDK writes for you. `errorVar` names the variable something else; `errorVar: false` omits the capture. Boundary handlers capture nothing by default; `errorVar` makes it readable as `=js:vars.<errorVar>.code`.
- `check` warns `NO_DEFAULT_FLOW` for an exclusive gateway whose flows are all conditioned; add `otherwise` or a default.
- Call `.flowMode('sequence')` before the first element to connect consecutive elements in scope; sub-processes inherit it and may override it. An explicit outgoing flow replaces the implied one; a bare gateway gets the implied incoming flow but no outgoing ones. Elements with no incoming flow or unfinished paths are refused at build.
- Write shared downstream steps once after `choose`; let reaching arms fall through; never repeat the step, or a decision after it, inside each arm. The repeated form passes `check`, `compile` and `validate`; it is the most common pattern error. If fall-through cannot reach it, name the join: `.exclusiveGateway(id)`, `.goto(id)` from every route, and `.sequenceFlow(id, next)`. A bare gateway's way out is never implied.
- After structural edits in a sequence scope, read `uip maestro bpmn check <Name>.bpmn.ts --graph` (inserting a line there changes the paths): `~>` means implied, `->` explicit, and `[NO INCOMING]`/`[NO OUTGOING]` mark gaps.

## Loops, waits, failures and queues

What `check`, `compile` and `validate` don't tell you about these. The code for a loop and a wait: [Loop over items](minimal-shape.md#loop-over-items), [Wait with a reminder and a deadline](minimal-shape.md#wait-with-a-reminder-and-a-deadline).

**Loops** (`loop` on a `.subProcess()`)

- Name the loop the way Studio Web does: `itemVar: 'iterator[0]'`, then `iterator[1]` for a loop inside it, by how deep it is. A loop beside it is `iterator[0]` again: a script in an `iterator[1]` with no `iterator[0]` around it fails. Read the item as `iterator[0].item` and its 1-based position as `iterator[0].loopCounter`.
- With any other `itemVar`, such as `'invoice'`, the outer key is that name and the inner key stays `item`: `iterator["invoice"]["item"]`. A looped task outside a looped sub-process reads `iterator.item`. A wrong read fails nothing: it gives `null`. Prove a loop on a real run with `debug-instances variables-all`.
- Items of a loop that is not `sequential` run side by side. Declare what they set on the loop's own builder, `(sp) => sp.flowMode('sequence').var('price', 'number').startEvent(…)`: on the process it is one variable, and they overwrite each other.
- A script sees only what it is passed: `inputs: { 'iterator[0]': '=iterator[0]' }`; in an inner loop pass the outer one too. `validate` then still warns that `iterator` is undefined; ignore that one.
- `loop` takes only `collection`, `itemVar`, `sequential` and `completion`, with no output list. To collect results, declare an `array` with default `[]` (a `jsonSchema` default doesn't arrive as a list) and append to it with `set`, as the last step of the body and in the body's failure handler. Do that only with `sequential: true`: items running at once overwrite each other's appends. When they must run at once, write one record per item to a store the user named and read them back after the loop. A Data Fabric query stops at 100 records unless `limit` says more, and the response is a bare array of records, `[]` when none.
- One item's failure ends the whole loop unless a failure handler sits directly inside the body.

**Waits** (`.race()`)

- Each arm starts with something that waits: `.receiveMessage()`, `.waitForEvent()`, or an `.intermediateCatchEvent()` with a timer or message.
- Going back to the race, as a reminder does with `.goto('<race id>')`, starts all its timers again. So a deadline beside a reminder is a date computed once before the race (`timer: { date: '=js:vars.dueAt' }`), never a duration.
- A date the process holds goes into a timer as `date: '=js:new Date(vars.dueAt).toISOString()'`.
- A schedule repeats one interval, so it cannot say "Monday to Friday". Start every day (`R/<START_TIMESTAMP>/P1D`), then `.choose()` on `[1,2,3,4,5].indexOf(new Date().getUTCDay()) >= 0` and end at once on the other days.
- A reply finds its waiting process only through a `reference` that went out with the request: `.receiveMessage(id, { message, reference })`. A plain message catch has none.
- When several arms write one variable, the first owns it through `outputVar` and the others write it with `updates` ([Variable owners](bpmn-runtime.md#variables-and-the-process-contract)).

**Failures** (`.eventSubProcess(id, { error: true }, …)`)

- It has no line in or out, and catches what fails in the part it sits in, nested parts included. It catches activities only, not a gateway whose condition fails.
- The process ends as Completed after it runs, not Faulted, so name its end event for what happened.
- It can't go back to the interrupted work. To carry on, use `onError` on the step.
- One for a known error (`error: { name, code }`) can sit beside the one for everything else, and is matched first.

**Queues**

- A process that handles queue items is started by the queue, one instance per item: no loop and no get-next step.
- Every way out first marks the item with `.activity(id, 'Orchestrator.SetTransactionStatus', …)` or `'Orchestrator.PostponeTransactionItem'`, the failure handler included. An unmarked item stays in progress in the queue.

**Shared steps and names**

- Never `.goto()` one activity from two places: `check` warns `FAKE_JOIN` and `validate` says nothing. Going back to a person's task to redo it is fine.
- Variables are one flat list, whatever part declares them. Two values need two names; a repeated id is refused (`DUPLICATE_DOCUMENT_ID`).

<!--skill-flavor:patterns-extra:start-->
<!--skill-flavor:patterns-extra:end-->
## What `check` reads

`check` reads the connector library and what `prepare` recorded, and names the command that closes each finding. `--library <dir>` and `--connectors-local <dir>` select them; `--connectors-local` defaults to `.flow-sdk/connectors-local/` under the current directory. `--library` defaults to `$FLOW_SDK_LIBRARY_JSON`, otherwise the `uip maestro registry pull` cache, not `uip maestro bpmn registry pull`. `check` reads bindings only with `--bindings`; `compile` reads them by default ([Connectors §3](connectors.md#3-the-loop-author--check--prepare--check--compile)).
