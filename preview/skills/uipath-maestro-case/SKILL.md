---
name: uipath-maestro-case
description: "UiPath Maestro Case Management (`.case.ts`, `caseplan.case`, `caseplan.json`): build, edit or fix a case plan, or outline one before it is built. Always invoke for those files, for a case `sdd.md`, or to build or create a case. Authors the `.case.ts` source with the TypeScript builder SDK (`@uipath/maestro-builder-sdk/case`), compiles it into the project's plan file, and runs the `uip maestro case` check/compile/validate loop. Covers stages, tasks, rules, triggers, SLAs, human action tasks, connector tasks with their connections (named by their real names, with the registry lock and resolution ledger), published-resource references (registry pull, sdd resolve), and brownfield decompile/edit/recompile. For .xaml→uipath-rpa, .flow/.flow.ts→uipath-maestro-flow, .bpmn/.bpmn.ts→uipath-maestro-bpmn. For standalone case SDD design, case `sdd.draft.md` finalization, PDD→SDD, or cross-product planning→uipath-planner."
allowed-tools: Bash, Read, Write, Edit, Glob, Grep, AskUserQuestion
---
<!-- PREVIEW FORK of skills/uipath-maestro-case, for the version 7 preview of @uipath/maestro-builder-sdk. Edit here; the promoted skill is under skills/. -->
# UiPath Case Management — TypeScript Builder SDK

Author a Case plan as TypeScript and compile it to schema V30 into the project's plan file; a Case plan declares stages and conditions, not control-flow edges.

Use this as a router: read only the capability reference you need, then let TypeScript and `case check` provide the detailed contract.

A draft, or the shape before the build, goes to [Draft first](#draft-first).

<!--skill-flavor:host-setup:start-->

<!--skill-flavor:host-setup:end-->
## Workflow

**Stop rule, before any step:** when the request says design-only, Phase 1 only, review first, not to build, not to create the case plan, or to stop before tenant work, run no `solution init`, `case init`, `decompile`, `merge` or `compile`, and create no solution, project or plan file through any host tool. Write no `<Name>.case.ts`, `caseplan.case` or `caseplan.json`, and no `tasks/tasks.md` or other restatement of the SDD unless the request asks for one. Write no genome (`*-genome.md`) or readiness file (`*-readiness.md`) unless the request names that file. The `## Planner Handoff` header of an approved `sdd.md` is not such a request: on the header alone, run no `uipath-planner` or `uipath-genome` verb on it. When the request says Phase 1 only, review first, or not to build, or asks for registry or resource lookups, run step 0 for an approved `sdd.md` plus any lookup the request asks for, then stop. Otherwise (design-only, no case plan, stop before tenant work) run no registry or other tenant command. Report the deferred build work in the reply. A request for a draft, an outline or the shape first goes to [Draft first](#draft-first), not to this rule: [draft-skeleton.md](references/draft-skeleton.md) owns which wording still stops it, and what a request that forbids tenant work leaves out.

**Design first:** when the request is to build or create a case and no `sdd.md` exists, invoke `uipath-planner`'s `design` verb (Case Management) in this conversation (the Skill tool, never a subagent) before any other step. The lane owns the design, its one review, and the `sdd.md` write; then continue at step 0 with that `sdd.md`. Never overwrite an existing `sdd.md`. If the planner is unavailable, say so once, ask for an `sdd.md` or an approved design, and stop. A targeted edit of an existing plan or `<Name>.case.ts` needs no SDD. An `sdd.md` from an earlier session is approved when its `## Planner Handoff` table reads `Template validation` `passed`; otherwise send it back through the planner. A [draft](#draft-first) skips this step.

**Never use `sdd convert` as the build path.** Its output has flat connector inputs and unresolved references — `validate` rejects it. If convert was run, decompile its output and continue from step 5.

0. When the input is an approved `sdd.md` that names published resources, resolve them first: `registry pull`, then `sdd resolve` into `tasks/registry-resolved.json`, then ask the user about what it leaves ([Registry resolution](references/registry-resolution.md)). Stop there when the request is Phase 1 only.
<!--skill-flavor:workflow-scaffold:start-->
1. Scaffold once, running `case init` **from inside the solution dir**: `uip solution init <SolutionName> && cd <SolutionName> && uip maestro case init <CaseName>`. It walks UP for the enclosing `.uipx`; run from anywhere else it finds none, silently creates a SECOND solution `<CaseName>Solution/`, registers the project there, and leaves the first empty with two `project.uiproj` on disk — so check the reply carries no `Data.AutoCreatedSolution`. Exactly one `project.uiproj` declaring `ProjectType: "CaseManagement"` may survive, because `uip solution projects import` copies rather than moves and validators cannot choose between duplicates; if a bare `<CaseName>/` project already exists outside the solution, import it and delete the original rather than leaving both.
2. `uip maestro case` runs the `@uipath/maestro-builder-sdk` package (the version 7 preview): `npm ls -g @uipath/maestro-builder-sdk` shows the installed version, and `uip` names the missing or too old package when it cannot run a verb. A source is read, never run: code that computes at load time (a loop that builds stages, a call to a helper from another module) is refused by name, so write the chain out. Write `<Name>.case.ts` in the solution dir (the working directory after step 1), beside the Case project folder, not inside it; no `package.json` is needed.
<!--skill-flavor:workflow-scaffold:end-->
3. If the request requires `tasks/tasks.md`, write it before code and treat explicit stage/task rules, required flags, routing, and unresolved resources as authoritative and pre-approved.
4. Import from `@uipath/maestro-builder-sdk/case`; default-export a chain that ends with its last builder call.
   The SDK still accepts a trailing `.build()` from an older source and ignores it, and `decompile` does not print it.
<!--skill-flavor:workflow-build:start-->
5. Seed the source by decompiling the plan `case init` seeded (`caseplan.case`, or an older `caseplan.json`) instead of hand-writing the skeleton: `uip maestro case decompile <project>/<plan> -o <Name>.case.ts`. It carries the case id, `.name`, `.identifier` and the trigger the product already assigned (`entry-points.json` references that trigger id), and a stamp on its first line that names the plan. Write the chain into that file and keep the stamp line. Compile back into that same `<plan>`, never a second plan beside it: pack and debug read only one. A decompile prints no `preserveCaseJson(...)`; a source that already ends with one keeps it as it is. For shape, copy the closest staged `examples/*.case.ts`.
6. Run `uip maestro case check <Name>.case.ts` before every compile, gate edits included (`skipWhen`, a rule `expression`); fix every error (non-zero exit) first. For instance, `check` reports a `vars.<id>` read of an undeclared variable as `EXPR_UNDECLARED_REF`, a variable `type` that is not a case type as `CASE_MGMT_VARIABLE_TYPE_UNKNOWN` (error) or `CASE_MGMT_VARIABLE_TYPE_ALIAS` (warning, `number` for `double`), and a connector connection with no answer as a warning with a `fix` line ([Connector registry guide](references/connector-registry-guide.md)). Text output prints no codes: add `--json` to see them. Editing an existing plan, add `--baseline <plan-as-it-was>` so defects the plan already had on stages and tasks you did not touch do not fail the check ([Brownfield](references/case-runtime.md#check-only-what-you-changed-check---baseline)).
7. Write the result into the scaffolded Case project, then validate. The first compile onto the plan `case init` seeded works because the source was decompiled from it, and so does each compile while the plan is unchanged since. A plan changed since (a designer save, a merge, another tool) is refused: use `merge` ([Brownfield](references/case-runtime.md#brownfield-editing)). Compile syncs existing sidecars; refresh added bindings and remove orphaned resources before refreshing.
8. Run live debug only when requested and tenant resources are available.
<!--skill-flavor:workflow-build:end-->
9. End the turn of every build or edit with the [final report](references/final-report-template.md). Read it in full once `validate` passes, or when you stop on a finding you cannot fix: it is the one source for the report's shape.

## Draft first

A request for a draft or the shape first (*outline it*, *sketch it*, *show me the shape*, or host plan mode) gets a skeleton of real stages and blank `unresolved` tasks and stops at an approval gate: read **[`references/draft-skeleton.md`](references/draft-skeleton.md)**.
It gates even when the request describes the whole case. Leaning words (*a rough version*) gate unless the request says to build the whole case. A task named "draft" is not draft mode, and neither is an SDD draft (`sdd.draft.md`). That file also owns how a draft request meets the [Stop rule](#workflow). A request with none of these cues is a build.
The validated plan file is the deliverable, never a diagram in chat.
<!--skill-flavor:draft-upload-summary:start-->
Unless the request forbids upload or tenant calls, a skeleton in a solution this run created is uploaded to Studio Web, and the gate reply carries its link.
<!--skill-flavor:draft-upload-summary:end-->
The turn ends with [`gate-reply-template.md`](references/gate-reply-template.md); *Build it* ends with the [final report](references/final-report-template.md).

## API index

<!--skill-flavor:api-index-location:start-->
Indexed in the INSTALLED PACKAGE, not here, because a `.d.ts` line span is only
true of the build that emitted it. The package folder is the one holding the
`package.json` of the copy `uip` runs (`npm root -g`, then
`@uipath/maestro-builder-sdk`, or the workspace `node_modules`). It ships
`dist/api-members.md` (keyed by field or method — `sla`) and `dist/api-index.md`
(keyed by exported symbol — `CaseBuilder`). Match one name, not the whole file,
then read the span: the whole declaration, doc comment included. Both cover all
three entry points; each file's header spells the paths its rows resolve against.
<!--skill-flavor:api-index-location:end-->

## Capability router

| Surface | Builder/API | Reference | Example |
|---|---|---|---|
| Case, stages, and completion | `casePlan`, `identifier`, `stage`, `completeWhen`; the SDD row labelled exactly `Case Identifier` replaces the `.identifier` decompile seeded (`Type: constant` with `Prefix: X` is `.identifier('X')`, `Type: external` with `Source: <expr>` is `.identifier('<expr>', 'external')`; the `Case Identifier source` row is not an identifier); SDD `Stage Kind: secondary` is `exceptionStage`, an optional task or stage (SDD `Required` / `Required for Case Completion: No`) gets `.required(false)`, and a gating one `.required()` ([optionality](references/case-runtime.md#completion-and-optionality)) | [CaseBuilder](#api-index) | `examples/ClaimReviewSLA.case.ts` |
| Variables and arguments | `var`, `input`, `output`, `jsonSchema`. A numeric case variable is `'integer'`, `'float'` or `'double'`, never `'number'` ([closed types](references/case-runtime.md#metadata-fidelity)) | [CaseBuilder](#api-index) | `examples/IntakeBinding.case.ts`, `examples/CreditDecision.case.ts` |
| Manual, timer, and event starts | `manualTrigger`, `timerTrigger`, `eventTrigger` | [Trigger decisions](references/case-runtime.md#triggers-and-live-payloads) | `examples/NightlyRollup.case.ts` |
| A task's outputs, and reading them from a later task or gate | `outputs`: the source is the result field as the Designer saves it, `=<Field>` on every task that runs published work (agent, process, RPA, API workflow, case management, flow process, function, business rule: `AgentExpenseRequest: '=AgentExpenseRequest'`) and `=response.<field>` only on a connector or wait-for-connector task, or on a task whose own output argument is an object named `response` ([Design fidelity](references/case-runtime.md#design-fidelity)); a key equal to the source's last segment (`app_id: '=response.app_id'`) keeps the output on the task, with no case variable, unless a `.var()` of that name exists or another task uses the same key (then both write one shared case variable; give the second task the suffixed key, `Result2: '=Result'`, to keep it on its task); `taskOutput('<stage>', '<task>', '<output>')` inside an expression text (`` `=js:${taskOutput('S', 'T', 'x')} === "ok"` ``), or the SDD's `vars.$xref(...)` as written, reads it, where `<output>` is the result field it reads or its `outputs` key, and an unknown name is refused (`CASE_SOURCE_TASK_OUTPUT_UNRESOLVED`) | [TaskBuilder, taskOutput](#api-index) | — |
| Entry, exit, and data gates; a stage that exits to several stages | `rule`, `when`, `exitToStage` | [Rules](#api-index), [Stage routing](references/case-runtime.md#stage-routing) | `examples/ClaimReviewSLA.case.ts` |
| Business events an outside system sends to a running case | `businessEvent`, `rule('api-event', { businessEvent })` | [CaseBuilder, Rules](#api-index) | — |
| A task that failed, or that a person ended: start a fallback task, or leave the stage for review | `rule('task-exited', { tasks, exitReasons?, errorCategories? })` on a task entry or a non-completing stage exit; `exitOnTaskFailure`, `taskExitRules` (`uip` 1.207.0+) | [Task exit rules](references/case-runtime.md#task-exit-rules) | — |
| Mark a point the case or a stage reaches (progress bar), or wait until it is reached | `.milestone(name, rules)` on `casePlan()` or on a stage; `rule('milestones-recorded', { milestones })` on a stage entry, task entry or `completeWhen` (`uip` 1.209.0+) | [Milestones](references/milestones.md) | — |
| Published UiPath work | `process`, `agent`, `rpa`, `apiWorkflow`, `caseManagement`, `flowProcess`, `unresolved` | [TaskBuilder](#api-index) | `examples/ClaimReviewSLA.case.ts` |
| Business rules (one result key per decision) | `businessRule` | [TaskBuilder](#api-index) | `examples/CreditDecision.case.ts` |
| Deployed Coded Functions | `function` | [TaskBuilder](#api-index) | — |
| Document extraction, required file upload, external agent and workflow, assets, case entity, sequential manager | Not built in this preview: do not author them | [Not built in this preview](references/not-built-in-preview.md) | — |
| Script tasks | `script(fn \| body)` | [Script tasks](references/case-runtime.md#script-tasks) | `examples/ScriptCase.case.ts` |
| Resolving SDD resources against the tenant | `uip maestro case registry pull`, `uip maestro case sdd resolve` | [Registry resolution](references/registry-resolution.md) | — |
| Human work and its Action App | `action`; `app: { name, folder }` names the app (`actionCatalogName` is a task catalog, not the app) | [Human tasks](references/case-runtime.md#human-and-on-demand-work) | `examples/NotifyOnApproval.case.ts` |
| HTTP requests | `httpRequest({ method, url, headers?, query?, body? })` | [HTTP requests](references/case-runtime.md#http-requests) | `examples/HttpRequestSingleCase.case.ts` |
| Connector work and waits; `lookup(...)` for a connector input | `connector`, `waitForConnector`; the connection and folder are the tenant's real names, answered by `registry prepare` | [Connector registry guide](references/connector-registry-guide.md), [Connections](references/case-runtime.md#connections-and-external-work), [Connector events](references/connector-event-guide.md) | `examples/NotifyOnApproval.case.ts` |
| Timers | `waitForTimer`; duration from case input: `'=js:vars.<input id>'` (`inputOutputs` id, not name) (`uip` 1.207.0+, [timers](references/case-timers.md)) | [TimerSpecData](#api-index) | `examples/NightlyRollup.case.ts` |
| Deadlines and escalation | `sla`, `escalation`, `toUser`, `toGroup` | [SLA](references/case-runtime.md#sla-and-runtime-semantics), [recipients](references/sla-recipients.md) | `examples/ClaimReviewSLA.case.ts` |
| Case App and layout | `caseApp`, `layout` | [CaseBuilder](#api-index) | `examples/ClaimReviewSLA.case.ts` |
| Existing Case plans | `case decompile`, edit, `case merge` | [Brownfield](references/case-runtime.md#brownfield-editing) | `examples/ClaimReviewSLA.case.ts` |
| Draft skeleton | `.task('<Action> [<Kind>]', t => t.unresolved('<kind>'))` | [draft-skeleton.md](references/draft-skeleton.md) | — |
| Task activation modes (parallel, parallel-after-predecessor, sequential) | `rule('runs-sequentially')`, `.task(name, fn, { lane })`; chain: [one `lane` per task](#minimal-shape) | [Activation modes](references/case-runtime.md#activation-modes) | `examples/PermitIssuance.case.ts` |

## Minimal shape

```ts
import { casePlan, rule } from '@uipath/maestro-builder-sdk/case';

export default casePlan('loan-approval')
  .name('Loan Approval')
  .identifier('LOAN')
  .stage('Review', s => s
    .required()
    .entryWhen(rule('case-entered'), { displayName: 'Case entered' })
    .exitWhen(rule('required-tasks-completed'), { displayName: 'All done', marksStageComplete: true })
    .task('Check Policy', t => t
      .process('check-policy', { folder: 'Shared' })
      .required()
      .entryWhen(rule('current-stage-entered')))
    .task('Manager Approval', t => t
      // Literal recipient is baked into the plan; test or unknown assignee: references/case-runtime.md § Action recipients
      .action({ title: 'Approve loan', priority: 'High', recipient: 'manager@corp.com', app: { name: 'LoanApproval', folder: 'Shared' } })
      .entryWhen(rule('selected-tasks-completed', { tasks: ['Check Policy'] }))))
  .stage('Decision', s => s
    .required()
    .entryWhen(rule('selected-stage-completed', { stage: 'Review' }), { displayName: 'After review' })
    .exitWhen(rule('required-tasks-completed'), { marksStageComplete: true })
    .task('Notify', t => t.process('notify').required().entryWhen(rule('current-stage-entered'))))
  .completeWhen(rule('required-stages-completed'), { displayName: 'Case resolved' });
```

Connector rules: [Connector events](references/connector-event-guide.md).

An array in one `entryWhen`, `exitWhen` or `completeWhen` call ANDs its rules; every call is another OR condition. Write one call per SDD Entry/Exit Rule row, and an IF expression on a row is that rule's `expression`. `[rule('case-entered'), <rule on a later event>]` can never fire (`case-entered` holds only at case start), so the stage is never entered.

```ts
.entryWhen(rule('case-entered'))                       // Entry Rule 1
.entryWhen(rule('selected-stage-exited', { stage: 'Manager Approval', expression: '=js:vars.managerDecision === "Return"' }))  // Entry Rule 2
```

`runs-sequentially` orders tasks only across lanes. For SDD tasks whose Entry Condition is `runs-sequentially`, pass `{ lane: N }` as the third argument of `.task()`, numbering each stage's sets 0, 1, 2… in SDD order with no gaps: one number per task of a chain. `runs-sequentially` tasks with the same `lane`, or with none (lane 0), start together: never give a chain one shared `lane`. Share a number only among siblings the SDD's Activation Mode marks `parallel-after-predecessor`; a `parallel` task (no `runs-sequentially`) takes none ([Activation modes](references/case-runtime.md#activation-modes)).

```ts
.task('Validate', t => t.process('validate').entryWhen(rule('runs-sequentially')), { lane: 0 })
.task('Enrich', t => t.process('enrich').entryWhen(rule('runs-sequentially')), { lane: 1 })
.task('Notify', t => t.process('notify').entryWhen(rule('runs-sequentially')), { lane: 2 })
```

## Validation loop

<!--skill-flavor:validation-loop:start-->
```bash
uip maestro case check <Name>.case.ts
uip maestro case check <Name>.case.ts --baseline <plan-as-it-was>  # editing an existing plan
uip maestro case compile <Name>.case.ts -o <project>/<plan>        # greenfield, or the plan is unchanged since the last compile
uip maestro case merge <Name>.case.ts                              # editing an existing plan: decompile, edit, merge
uip maestro case validate <project>/<plan> --strict --sdd <sdd.md> --output json  # SDD supplied
uip maestro case validate <project>/<plan> --strict --output json                 # no SDD
uip solution resources remove <orphan-key> --solution-folder <solution> --output json
uip solution resources refresh --solution-folder <solution> --output json
```
<!--skill-flavor:validation-loop:end-->

`check` owns source-level invariants and emits teaching diagnostics: a finding that can be acted on carries a `fix` line, the next command to run. Product
validation owns the compiled Case contract. Do not repair emitted JSON by hand;
change the TypeScript source and rebuild.

> **`sdd convert` is a seed, not a build path** — see the Workflow section above.

The build is complete only when `validate --strict` passes. When the request
supplies an `sdd.md`, add `--sdd <path>`: it audits the plan against the SDD.
Without an SDD, run `--strict` alone. A default-profile `Valid` whose
`Data.Suppressed.Errors` is above 0 is not completion; run the command its
`Instructions` names. Fix each finding in the TypeScript source and recompile.
If a finding persists after a source fix and recompile, stop and report it as
unfinished under `Unverified:`; never patch emitted JSON.

`check` reads the project's `.flow-sdk/registry` (a lock of connector definitions and a ledger of resolved names) and no network. A connector task or wait whose definition is not in the lock fails `check` and `compile`, and the message names the `registry prepare` command to run. A connection or folder with no answer in the ledger compiles to a placeholder and `check` warns with the exact `registry prepare` command: run it (spelled `uip maestro registry prepare ...`), then `check` again, until it is quiet. [Connector registry guide](references/connector-registry-guide.md) has the loop, the lookups and what is not built.

<!--skill-flavor:library-pull:start-->
No connector library is needed for Case, and none is read: `--library`, `--connectors-local`, `--bindings` and `--resources` are accepted and do nothing, so do not pass them.
<!--skill-flavor:library-pull:end-->

Use `.unresolved('<kind>')` for an explicitly unresolved process, agent, RPA,
API workflow, Coded Function, or sub-case; never fabricate a name or folder. A destination's
`selected-stage-completed` entry does not imply a source `exitToStage` hand-off.
An unresolved connector is `.unresolved('connector')` or
`.unresolved('wait-for-connector')`; never pick a real connector to stand in,
and a placeholder takes no outputs. A [draft skeleton](#draft-first) is all
`unresolved` tasks by design.

## Evidence boundary

Static success proves the source and artifact contracts. It proves neither live
behavior (resource resolution, human outcomes, timers, skipped-task completion,
business calendars) nor the design decisions no schema checks: lane routing,
non-completing exits, declared optionality, and SDD intent beyond what the
`--sdd` audit compares. Read [Case runtime decisions](references/case-runtime.md) before authoring, not only when a rung fails.
