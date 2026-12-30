---
name: uipath-maestro-flow
description: "UiPath Maestro Flow (`.flow` / `.flow.ts`): annotate Extract document test documents or ground truth in Studio Web, including teammate conflicts; build, edit, run, debug, fix, or evaluate flows (UiPath Flow / Maestro Automate). TypeScript builder SDK (`@uipath/maestro-builder-sdk`): nodes, triggers, schedules, connectors, document extraction (published IXP models, or the Extract document node with an inline taxonomy), inline agents, HITL, chat/voice flows, connection names, brownfield edits, and the check/compile/validate loop. Operate: upload, publish, deploy, debug a real run, trigger a process, job status/traces, pause/resume/cancel/retry an instance. Diagnose: incidents, runtime variables, validate/run mismatches. Evaluate: eval sets, evaluators, simulations, eval runs. Case plans (`caseplan.case` / `caseplan.json`)→uipath-maestro-case; BPMN (`.bpmn`, `.bpmn.ts`)→uipath-maestro-bpmn. For raw IXP labelling or prompt tuning outside a Flow→uipath-ixp; standalone agents→uipath-agents; C#/XAML→uipath-rpa."
allowed-tools: Bash, Read, Write, Edit, Glob, Grep, AskUserQuestion
---

<!-- PREVIEW FORK of skills/uipath-maestro-flow, for the version 7 preview of @uipath/maestro-builder-sdk. Edit here; the promoted skill is under skills/. -->

# UiPath Flow — TypeScript Builder SDK

UiPath Flow uses `@uipath/maestro-builder-sdk` to build type-safe graphs compiled to executable Flow JSON; existing Flow JSON can be decompiled for editing.

## Critical Rules

1. **Before writing or editing any flow source, read [`references/author.md`](references/author.md) in full.** It contains separately numbered critical rules, the scope gate, and the required completion report.
2. Before writing a node, read its `Reference` in [Supported node types](#supported-node-types), including signature, example, and hazards.
3. Choose every node from a registry search, never a brand name; name connections and folders by their real names ([registry loop](references/registry-loop.md)). A [draft skeleton](#draft-first) searches nothing.
4. Ask when the request leaves a finite decision open, including an input value, range, or combination no stated rule covers; never fold it into a stated value. When the request says no one will answer (headless, CI), use the most defensible stated value and list it under Open questions as **[REQUIRED]**. *Build it* after a draft gate asks nothing.
5. Handle an error only when the request specifies what should happen.
6. Never re-run `flow debug` to inspect a failed run.
7. Simulate every side-effecting component before an eval set; never `solution upload` in an eval workflow without asking.
8. Run the final pass with the workspace's selected [Lifecycle](#lifecycle) loop after the last edit.

## Documents and evals

New extraction uses a [published IXP model](references/ixp.md). `dynamicExtract()` requires explicit opt-in, not "extract invoice fields" or `Available` ([gate](references/extract-document-node.md)).

**Extract document annotations:** read [evaluate.md](references/evaluate.md) first; keep the requested project/solution/node. Before every upload, including conflict retries, require a successful `--dry-run` of the same edits. Never use IXP labelling.

## Project layout

<!--skill-flavor:sdk-project-layout:start-->
Install the preview of `@uipath/maestro-builder-sdk` 7 (`npm install -g @uipath/maestro-builder-sdk@alpha`) globally, unless present: [`references/CLI-LOOP.md`](references/CLI-LOOP.md#installing-the-package). Examples are in `examples/`; routed details are in `references/`.

A Flow source is `.flow-sdk/<Name>.flow.ts` under `<Solution>/<Name>/`; compiled `<Name>.flow` is not in `.flow-sdk/`. The SDK work directory `.flow-sdk/` holds the source, `compiled.json` (what the last compile wrote), and `registry/` (the lock of definitions and the ledger of resolved names: [registry-loop.md](references/registry-loop.md)); each project has its own. There is no `bindings.json`, `connectors/`, `connectors-local/`, or `resources.json`. Studio Web does not read `.flow-sdk/`, and `uip solution pack`/`upload` and `flow debug` omit it. Run SDK verbs (`flow check`, `compile`, `decompile`, `merge`, `registry ...`) from `<Solution>/<Name>/`, using `( cd "<Solution>/<Name>" && ... )` when your shell does not keep its directory between commands; other commands run from the workspace root. Every `.flow-sdk/` path is project-relative.

A source is read, never run: builder chains, constants, small helpers, and `map` over static values work; code that computes at load time is refused by name.

Scaffold first, seed from the scaffold, and emit into it; `compile -o` writes onto the scaffold stub and onto its own last output. `<Solution>` and `<Name>` come from the request: one name given for both ("inside a solution of the same name"), or only the Flow's, serves both. Preserve `<Solution>` exactly, including spaces; normalize `<Name>` to letters, numbers, `_`, and `-` (`Headcount report form` → `HeadcountReportForm`).

Before `uip solution init`, run `find . -maxdepth 2 -name '*.uipx'`. If solutions exist and a user can answer, ask which one (one option per solution, then "Create a new solution", then "Something else") and scaffold only after the answer; never silently create another. Headless: use the named solution, otherwise the only existing one, otherwise create one named above, and record the choice in the final response.

**A new automation is a new solution.** Maestro Automate shows one automation per solution, so a Flow added beside another project there is hidden. When the request asks for a new automation ("build a new automation", "another flow") and names no existing solution, put "Create a new solution" first in the question and mark it recommended; headless, create a new solution, never the only existing one. Create it beside existing solutions, never inside one: if the working directory holds a `.uipx`, run `init` from its parent.

```bash
uip solution init '<Solution>'
( cd '<Solution>' && uip maestro flow init '<Name>' --sdk-source )
# edit <Solution>/<Name>/.flow-sdk/<Name>.flow.ts, then run the Lifecycle loop below
```

Do not hand-write the skeleton. `--sdk-source` decompiles the trigger-only artifact into `.flow-sdk/<Name>.flow.ts` (its first line is the stamp: keep it), creates the folder, and preserves the product-assigned flow id/name; a hand-written `flow('<name>')` invents an id. The first `compile -o` overwrites the stub. `init` answering "already exists and is not empty. Use --force to overwrite" means it exists: never pass `--force`; edit it. An Extract document node is `dynamicExtract()` ([`references/document-pipeline.md`](references/document-pipeline.md)).

When the request names **Maestro Automate** as the product, run `( cd '<Solution>' && uip maestro flow init <Name> --automate --sdk-source )`; bare "automate invoice intake" means a plain Flow. Nothing after `init` changes: it writes `runtimeOptions.profile` to `operate.json` and a `.maestro_automate` marker; `compile -o` rewrites only `.flow`, so both survive.

When `<Solution>/<Name>/` existed before this turn, skip `init`; edit its `<Name>.flow` via [Editing an existing flow](#editing-an-existing-flow): `compile -o` onto a `.flow` that changed since its last write is refused, and names `merge` and `--force`. Keep `.flow-sdk/<Name>.flow.ts`, the `<Name>` directory, and `<Name>.flow` aligned. Exactly one `<Name>.flow` may exist at `<Solution>/<Name>/<Name>.flow`, never at the workspace root.

**Install the preview once per machine;** skip it when already installed, and see [`references/CLI-LOOP.md`](references/CLI-LOOP.md#installing-the-package) for the checks, the API reference files, and failure handling.
<!--skill-flavor:sdk-project-layout:end-->

<!--skill-flavor:sdk-connector-discovery:start-->
For an external service or data (weather, Slack, a REST API), choose the node before writing it: run `uip maestro registry search '<brand or service name>'`, unless the request names the transport itself ("over HTTP, not a connector" means `http()`). A hit is a connector; `"total": 0` means `http()`, after [No connector](references/http.md#no-connector) (not for an external agent: see the table; not for a tenant's own `custom-…` connector, which the library never holds: [`references/connector-params.md`](references/connector-params.md#a-tenants-own-connector)). `search` asks the Flow registry of the project, and the optional connector library first when one is cached. For capabilities outside the connector catalog (agent/process), run the family's `uip maestro flow registry search` ([`references/agent.md`](references/agent.md)). For document extraction, default to a published IXP model ([`references/ixp.md`](references/ixp.md)); use the Extract document node only when named or already present ([`references/extract-document-node.md`](references/extract-document-node.md)). Never replace such a step with fixed-value `script()`; `mock()` only marks a capability the search proved absent.

Tenant facts live in `.flow-sdk/registry/`, filled by `uip maestro registry prepare` ([`references/registry-loop.md`](references/registry-loop.md)). A connection is named by its real connection name and folder; an unanswered name compiles to a placeholder and `check` prints the exact `prepare` command. After `prepare <node type>`, `uip maestro registry describe <node type>` prints the operation's page, and its example compiles.

### The connector loop: author → check → run each `fix` → check → compile

Authoring never waits on `prepare`: after search selects the node, no further discovery command precedes the source; write from the task's words: intended fields, `lookup()` tokens for ids, and `{ object: '<name-as-the-task-said-it>' }` for a generic operation. Then run `uip maestro flow check .flow-sdk/<Name>.flow.ts`.

`check` prints a `fix` line for every actionable finding: the lock entry a node type lacks (`CONNECTOR_NOT_IN_LIBRARY`, `NODE_TYPE_NO_DEFINITION`), the connection row (`LEDGER_ROW_MISSING`), an unresolved lookup (`LOOKUP_UNRESOLVED`), an unprepared object (`CONNECTOR_OBJECT_UNPREPARED`), a parent-field list (`FIELDS_UNPREPARED`). Run each printed command, then `check` again and `compile`. `CONNECTOR_OBJECT_REQUIRED` and `CONNECTOR_OBJECT_NOT_GENERIC` require source fixes, not prepares: [connector-params.md](references/connector-params.md#author-first-check-names-every-prepare-you-owe). Schema-dynamic operations (dependent dropdowns, `-f <parent>=<value>`): [`references/connector-params.md`](references/connector-params.md#schema-dynamic-operations-the-parent-field-loop).
<!--skill-flavor:sdk-connector-discovery:end-->

### Hello world Flow

```ts
import { flow, script, input, out, types } from '@uipath/maestro-builder-sdk';
export default flow('hello').name('Hello')
  .input({ name: types.string }).output({ greeting: types.string })
  .step('greet', script({ code: 'return `Hello ${$vars.start.output.name}`;' }))
  .return({ greeting: out('greet') });
```

## Lifecycle

<!--skill-flavor:sdk-lifecycle:start-->
Choose one loop before any build command; never mix loops or use one as the other's probe:

- **Product-CLI loop (emit-only):** use when product validate/debug evidence is requested or the workspace is emit-only: a `package.json` with `{ "flowSdk": { "emitOnly": true } }` (product-runtime eval sets it), or `FLOW_SDK_EMIT_ONLY=1`. Scaffold first ([Project layout](#project-layout)).
- **Local gates:** otherwise, run source `check`, `compile`, and `validate`: [`references/CLI-LOOP.md`](references/CLI-LOOP.md#local-authoring-hard-gates).

`uip maestro flow` delegates to the installed SDK. Emit-only is project-scoped: the nearest upward `package.json` declaring `flowSdk.emitOnly` decides it; a nested file without `flowSdk` inherits, and `emitOnly: false` opts out. In emit-only mode `flow check` refuses (`EMIT_ONLY_CHECK_REFUSED`) and product `validate` verifies structure. A new flow's pass is emit, required artifact bindings, then validate:

```bash
( cd '<Solution>/<Name>' && uip maestro flow compile .flow-sdk/<Name>.flow.ts -o <Name>.flow )
uip maestro flow validate '<Solution>/<Name>/<Name>.flow' --output json
# Stated runtime claim; ask per references/operate.md
( cd '<Solution>' && uip solution resources refresh --solution-folder . --output json )
( cd '<Solution>' && uip maestro flow debug '<Name>' --log-level error \
  --output-filter "{status:finalStatus,instance:instanceId,url:studioWebUrl,failed:elementExecutions[?status!='Completed'].{id:elementId,status:status},<Out>:variables.globals.<Out>,incidents:incidents}" \
  --output json )
```

`<Out>` means each declared `out` variable, never all of `variables.globals`. Re-run from `compile` after the last source edit or `registry prepare`. Valid means top-level `Result` plus `Data.Status: "Valid"`; treat `Data.Warnings` as failures except the reviewed shared-connection advisory and `err()` diagnostics. Runtime evidence requires `Completed`, expected globals, and empty `failed`; an exit code alone is insufficient. Debug inputs, attachments, other projections, and incidents per [`references/CLI-LOOP.md`](references/CLI-LOOP.md#refresh-debug-and-preserve-evidence).
<!--skill-flavor:sdk-lifecycle:end-->

## Editing an existing flow

<!--skill-flavor:sdk-editing:start-->
Preserve supplied source, step names, and unaffected wiring. Insert a step by moving the old edge through it, not by creating a second path. Unless source was supplied, freshly decompile the `.flow`, edit narrowly, and merge back. A supplied source is never decompiled over: [its loop](references/brownfield.md#a-supplied-source).

`decompile` stamps the source's first line; `merge` reads it, checks that the `.flow` is still the one the source came from, and writes the merged flow over it. `compile -o` onto a `.flow` changed since its last write is refused and names `merge` and `--force`. An unedited merge is the identity.

```bash
uip maestro flow decompile <Name>.flow -o .flow-sdk/<Name>.flow.ts
# edit .flow-sdk/<Name>.flow.ts narrowly; keep its first line; give each added step an at() entry in .layout()
uip maestro flow check .flow-sdk/<Name>.flow.ts           # fix each (edited) error; the stamp names the original
uip maestro flow merge .flow-sdk/<Name>.flow.ts --original <Name>.flow
```

Only `merge` writes the `.flow`; a refusal writes nothing. Validate as in [Lifecycle](#lifecycle); on failure, fix the source, `check` and `merge` again (it is restamped). `MERGE_ORIGINAL_CHANGED` or `SOURCE_HAS_EDITS`: [the stamp](references/brownfield.md#the-stamp-and-when-merge-refuses).
**True-brownfield procedure:** **[`references/brownfield.md`](references/brownfield.md)**.
<!--skill-flavor:sdk-editing:end-->

## Draft first

A request for a draft or the shape first (*outline it*, *sketch it*, *show me the shape*, or host plan mode) gets a `mock()` skeleton and stops at an approval gate: read **[`references/draft-skeleton.md`](references/draft-skeleton.md)**.
It gates even when the request describes the whole flow. Leaning words (*a rough version*) gate unless the request says to build the whole flow. A step named "draft" is not draft mode. Else build.
The validated file is the deliverable, never a diagram in chat.
<!--skill-flavor:draft-upload-summary:start-->
Unless the request forbids upload, a skeleton in a solution this run created is uploaded to Studio Web, and the gate reply carries its link.
<!--skill-flavor:draft-upload-summary:end-->
The turn ends with [`gate-reply-template.md`](references/gate-reply-template.md); *Build it* ends with the final report.

## Builder frame

Use `flow(id)`, declarations, nodes, and `.return(...)`; a source ends with its last builder call. The SDK still accepts a trailing `.build()` from an older source and ignores it, and `decompile` does not print it. The `start` step is the manual trigger's default name and carries the flow's inputs; outputs return to the caller only on success.

- `.var(name, types.*, default?)` declares state written/read by multiple steps; `.input` and `.output` are the caller contract. A step writes a var with `{ updates: { name: <expr> } }`. Inputs, outputs and vars allow only `types.string`, `types.number`, `types.boolean`, `types.object`, `types.array`, and `types.file`; `float`, `double`, `date`, `datetime`, and `jsonSchema` are refused: [variable types](references/author.md#variable-types). Orchestrator assets are not built in this preview (no `.asset()`/`asset()`): never read one through the Orchestrator connector; report it under Open questions.
- `.return(...)` ends a PATH; `.terminate(...)` ends the RUN. In a `.parallel` arm, terminate aborts sibling arms, while return lets them continue.
- **Expressions are how a step names something that is not a literal:** `input(name)` flow input; `v(name)` flow variable; `out(step, path?)` whole or field result; `err(step, field?)` failed-step error envelope only inside its handler; `ran(step)` whether a step ran; `lit(value)` a constant, where a raw value would be ambiguous; ``js`…` `` / ``tmpl`…` `` an authored expression/string. When arms converge, prefer one shared continuation over duplicating work per arm; `ran` tells it whether the value it wants was produced.
- **Not built in this preview** (say so and use the stated alternative; never paper over it): `shared` and `format` on an input; Orchestrator assets (`.asset()`); a folder-scoped Data Fabric entity (use a tenant-level name); inline agent tool kinds `mcp`, `a2a`, `clientside`, and `httpRequest`, agent memory, and guardrails; retry or a time limit on a loop; `project:` on an in-solution step (a published process step takes its `key` from `registry search`, and `key` is required); `voiceAgent` tools, escalation and entities; everything of a `conversationalAgent` except `context`; the inline-agent `ixp` and `analyzefiles` tools; an in-solution HITL app and `document-validation`; arms that join at a step instead of a Merge; the designer's filter tree for a literal connector filter (write the filter with `tmpl`); `--graph` on `check`.

## API index

<!--skill-flavor:sdk-api-index:start-->
**Every signature, option shape and field is indexed in the installed `@uipath/maestro-builder-sdk` package** (its folder: [CLI-LOOP](references/CLI-LOOP.md#where-the-api-reference-is)), not this guide; paths are relative to the package root:

| you have | look in | a row gives |
|---|---|---|
| a field or method — `outcomePorts`, `stepToList` | `dist/api-members.md` | declaring shape and declaration lines |
| an exported symbol — `HitlInputs`, `hitl`, `FlowBuilder` | `dist/api-index.md` | kind, area, and declaration lines |

Match one name; do not read either file end to end. Read the whole declaration and doc comment at the indicated span (for example, `dist/index.d.ts:432-437`) from `.d.ts`, never `dist/*.js`. A name in neither index is probably a RUNTIME output key covered by node references. More rules: [`references/author.md`](references/author.md#api-index-lookups).
<!--skill-flavor:sdk-api-index:end-->

## Supported node types

Read each node's `Reference` before writing it (Critical Rule 2). `Example` names a complete flow under this skill's `examples/`.

| Node or surface | Emitted node type | Builder | Reference | Example |
|---|---|---|---|---|
| Manual trigger | `core.trigger.manual` | omit `.trigger(...)` | [manual-trigger.md](references/manual-trigger.md) | `examples/GreenhouseWatering.flow.ts` |
| Entry points (multiple triggers) | one trigger per extra root | `.entryPoint(id, trigger, { inputs?, version?, default? }, prefixFn?)` (`shared` on an input is not built) | [manual-trigger.md](references/manual-trigger.md#multiple-entry-points) | — |
| Scheduled trigger | `core.trigger.scheduled` | `scheduled(...)` | [scheduled-trigger.md](references/scheduled-trigger.md) | `examples/HerbariumDispatch.flow.ts` |
| Connector event trigger; HTTP start | `uipath.connector.trigger.<key>.<event>` | `onEvent(...)` | [event-trigger.md](references/event-trigger.md), [HTTP call](references/event-trigger.md#started-by-an-http-call) | `examples/DoorbellLog.flow.ts` |
| Connector event wait | `uipath.connector.event.<key>.<event>` | `waitForEvent(...)` | [event-trigger.md](references/event-trigger.md) | `examples/PlanetariumConfirmation.flow.ts` |
| Form trigger | `core.trigger.form` | `formTrigger(...)` | [form-trigger.md](references/form-trigger.md) | `examples/BakeOffEntryForm.flow.ts` |
| Conversation trigger | `core.trigger.conversation` | `conversationTrigger(...)` | [conversational.md](references/conversational.md) | `examples/LibraryDeskChat.flow.ts` |
| Voice trigger | `core.trigger.voice` | `voiceTrigger(...)` | [voice.md](references/voice.md) | `examples/HarbourRadioLine.flow.ts` |
| HTTP (`managed: false` no longer runs) | `core.action.http.v2` | `http({ managed: true, ... })` | [http.md](references/http.md) | `examples/ObservatorySeeing.flow.ts` |
| Script | `core.action.script` | `script(fn)` (a function; `$metadata` as its second parameter); `script({ code })` | [script.md](references/script.md) | `examples/GreenhouseWatering.flow.ts` |
| Transform | `core.action.transform` | `transform(...)` | [transform.md](references/transform.md) | `examples/TrailLogSummary.flow.ts` |
| Filter | `core.action.transform.filter` | `transform({ variant: 'filter', ... })` | [transform.md](references/transform.md) | `examples/TrailLogSummary.flow.ts` |
| Map | `core.action.transform.map` | `transform({ variant: 'map', ... })` | [transform.md](references/transform.md) | `examples/TrailLogSummary.flow.ts` |
| Group by | `core.action.transform.group-by` | `transform({ variant: 'group-by', ... })` | [transform.md](references/transform.md) | `examples/TrailLogSummary.flow.ts` |
| Integration Service action | `uipath.connector.<key>.<action>` | `connector(...)`, `lookup(...)` for ids | [connector-params.md](references/connector-params.md); Data Fabric: [data-fabric.md](references/data-fabric.md) | `examples/ClubDirectory.flow.ts`, `examples/IssueLookup.flow.ts` (lookup), `examples/ReportMailer.flow.ts` (file input) |
| Data Fabric read | `core.datafabric.read` (`resultMode: 'multiple'` selects 1.4; `limit` max 1000) | `dataFabricRead(...)` | [data-fabric.md](references/data-fabric.md) | `examples/BeeHiveLedger.flow.ts` |
| Data Fabric create | `core.datafabric.create` | `dataFabricCreate(...)` | [data-fabric.md](references/data-fabric.md) | `examples/BeeHiveLedger.flow.ts` |
| Data Fabric update | `core.datafabric.update` | `dataFabricUpdate(...)` | [data-fabric.md](references/data-fabric.md) | `examples/BeeHiveLedger.flow.ts` |
| Data Fabric delete | `core.datafabric.delete` (NO outputs) | `dataFabricDelete(...)` | [data-fabric.md](references/data-fabric.md) | `examples/BeeHiveLedger.flow.ts` |
| Subflow | `core.subflow` | `subflow(...)` | [subflow.md](references/subflow.md) | `examples/RecipeScaler.flow.ts` |
| Human task | `uipath.human-in-the-loop` | `hitl(...)` | [hitl.md](references/hitl.md) | `examples/GallerySubmission.flow.ts` |
| Human quick form | `uipath.human-in-the-loop.quick-form` (one exit per outcome: `.stepSwitch` routes them; a plain `.step()` continues every outcome) | `hitl({ variant: 'quick-form', ... })` | [hitl.md](references/hitl.md) | `examples/FieldTripQuickForm.flow.ts` |
| Human action app | `uipath.human-in-the-loop.coded-action-app` | `hitl({ variant: 'action-app', ... })` | [hitl.md](references/hitl.md) | `examples/KilnReview.flow.ts` |
| RPA workflow | `uipath.core.rpa-workflow.<key>` | `rpaWorkflow(...)` | [rpa-workflow.md](references/rpa-workflow.md) | `examples/WorkshopInventory.flow.ts` |
| Queue item; status, progress, postpone, delete | `core.action.queue.*` | `queueItem(...)`; `rawNode(...)` | [queue.md](references/queue.md) | `examples/HerbariumDispatch.flow.ts` |
| Summarize | `uipath.pattern.deep-rag` | `summarize(...)` | [summarize.md](references/summarize.md) | `examples/OralHistoryDigest.flow.ts` |
| Batch transform | `uipath.pattern.batch-transform` | `batchTransform(...)` | [batch-transform.md](references/batch-transform.md) | `examples/FossilCatalogEnrich.flow.ts` |
| Branch | `core.logic.decision` | `.branch(...)` | [branch.md](references/branch.md) | `examples/GreenhouseWatering.flow.ts` |
| Switch | `core.logic.switch` | `.switch(...)` | [switch.md](references/switch.md) | `examples/BeltProgression.flow.ts` |
| Parallel / Merge | `core.logic.merge` | `.parallel(...)` | [parallel-merge.md](references/parallel-merge.md) | `examples/ConcertSoundcheck.flow.ts` |
| Loop | `core.logic.loop` | `.loop(...)` | [loops.md](references/loops.md) | `examples/ClubDirectory.flow.ts`, `examples/IssueLookup.flow.ts` (lookup), `examples/ReportMailer.flow.ts` (file input) |
| Do while | `core.logic.dowhile` | `.doWhile(...)` | [loops.md](references/loops.md#do-while) | `examples/MeteorShowerPages.flow.ts` |
| Return / End | `core.control.end` | `.return(...)` | [return.md](references/return.md) | `examples/GreenhouseWatering.flow.ts` |
| Terminate | `core.logic.terminate` | `.terminate(...)` | [terminate.md](references/terminate.md) | `examples/AquariumSafetyStop.flow.ts` |
| Placeholder | `core.logic.mock` | `mock()` | [placeholder.md](references/placeholder.md) | `examples/FestivalMapScaffold.flow.ts` |
| Draft skeleton | `core.logic.mock` | `.step(id, mock(), { label })` | [draft-skeleton.md](references/draft-skeleton.md) | — |
| Unknown node type | registry `nodeType` verbatim (never `uipath.connector.*`) | `rawNode(...)` | [placeholder.md](references/placeholder.md#unknown-node-types) | — |
| Error handler | `error` handle on action | `.onError(...)` | [error-handling.md](references/error-handling.md) | `examples/ObservatorySeeing.flow.ts` |
| Delay | `core.logic.delay` | `delay(...)` | [delay.md](references/delay.md) | `examples/LighthouseSignal.flow.ts` |
| API workflow | `uipath.core.api-workflow.<key>` | `apiWorkflow(...)` | [api-workflow.md](references/api-workflow.md) | `examples/BirdCountLookup.flow.ts` |
| Agentic process | `uipath.core.agentic-process.<key>` | `agenticProcess(...)` | [agentic-process.md](references/agentic-process.md) | `examples/NeighborhoodWalkPlanner.flow.ts` |
| Agent resource | `uipath.core.agent.<key>` | `agent(...)` | [agent.md](references/agent.md) | `examples/PlantNameAdvisor.flow.ts` |
| External agent or automation | `uipath.connector.<key>.<operation>` | `connector(...)`; `registry prepare <node type>` first | [external-agent.md](references/external-agent.md) | — |
| Inline agent | `uipath.agent.autonomous` | `inlineAgent(...)` | [inline-agent.md](references/inline-agent.md) | `examples/PostcardCaption.flow.ts` |
| IxP extraction | `uipath.ixp.<project>.<version>-<folder>` | `ixpExtract(...)` | [ixp.md](references/ixp.md) | `examples/ArchiveCardExtract.flow.ts` |
| Document classify | `uipath.document.classify` | `documentClassify(...)` | [document-pipeline.md](references/document-pipeline.md) | `examples/SeedPacketReader.flow.ts` |
| Extract document | `uipath.ixp.extract-document-builder` | `dynamicExtract(...)` | [document-pipeline.md](references/document-pipeline.md), [extract-document-node.md](references/extract-document-node.md) | `examples/SeedPacketReader.flow.ts` |
| Published function | `uipath.core.function.<key>` | `publishedFunction(...)` | [published-function.md](references/published-function.md) | `examples/TideTableConverter.flow.ts` |
| Conversation message wait | `uipath.conversational.wait-for-message` | `waitForMessage(...)` | [conversational.md](references/conversational.md) | `examples/LibraryDeskChat.flow.ts` |
| Conversational agent | `uipath.agent.conversational` | `conversationalAgent(...)` | [conversational.md](references/conversational.md) | `examples/LibraryDeskChat.flow.ts` |
| Conversation send message | `uipath.conversational.send-message` | `sendMessage(...)` | [conversational.md](references/conversational.md) | `examples/LibraryDeskChat.flow.ts` |
| Voice outgoing call | `uipath.conversational.voice.create-outgoing-call` | `createOutgoingCall(...)` | [voice.md](references/voice.md) | `examples/PotteryStudioCallback.flow.ts` |
| Voice agent | `uipath.agent.voice` | `voiceAgent(...)` | [voice.md](references/voice.md) | `examples/PotteryStudioCallback.flow.ts` |
| Voice end call | `uipath.conversational.voice.end-call` | `endCall(...)` | [voice.md](references/voice.md) | `examples/PotteryStudioCallback.flow.ts` |

## Authoring a flow

[Critical Rules](#critical-rules) govern node choice, open decisions, and errors; details are in **[`references/author.md`](references/author.md)**. A requested canvas arrangement uses `.layout()` with `at()`/`dim()`: [`references/operate.md`](references/operate.md#lay-out-from-source-instead-layout-at-dim).

## Operating a deployed flow

<!--skill-flavor:sdk-operate:start-->
Upload, deploy, debug, trigger, inspect jobs, and drive instance lifecycle only with `uip login`; run `uip solution resources refresh` before every upload, publish, or debug. `flow debug` is a REAL run, not a validation step: ask first, as it says. Read **[`references/operate.md`](references/operate.md)**.
<!--skill-flavor:sdk-operate:end-->

## Diagnosing a failed run

Triage in order: existing debug response, incidents, runtime variables, deployed artifact, then traces. The builder removes some classic `.flow` defects but can leave expressions that are actually literals. Read [`references/diagnose.md`](references/diagnose.md).

## Final evidence

Product-resource truth is live evidence: confirm plausible ids, argument names, scenario-named optional inputs, and warnings against the tenant. Static diagnostics own mechanically checkable structure; fix causes rather than copying rules into this router.

Match proof to the request's acceptance bar. For one remaining wiring question, validate-only is complete when product validation is green and its required structural self-check passes; do not debug only for confidence. For each behavior claim the bar names, plan at most one bounded product debug that answers it. If one wiring question remains, run one bounded distinguishing experiment, apply the answer, and stop; do not create scratch-solution families or repeat equivalent variants.
