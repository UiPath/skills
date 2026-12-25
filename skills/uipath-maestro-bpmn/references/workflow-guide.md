# Building by hand

The steps for authoring `<Name>.bpmn.ts` yourself. The [Critical Rules](../SKILL.md#critical-rules) apply throughout.

## Workflow

<!--skill-flavor:workflow-route-extra:start-->
A new process comes here only when [Model](../SKILL.md#model) sends it: its script could not run, or stopped. A project the script made skips steps 1 and 4. The build ends with one of Model's [messages](../SKILL.md#what-the-script-answers) in place of step 9.

<!--skill-flavor:workflow-route-extra:end-->
Discovery-only requests (discover types or save registry evidence, no authoring) skip this workflow and follow [Discovery only](bpmn-registry.md#registry-extension-types). Draft, outline, and sketch requests stop at the [draft gate](../SKILL.md#draft-first), which says which requests gate and which build.

<!--skill-flavor:workflow-scaffold:start-->
1. **Before the first `init`, ask which solution to use when one already exists.**
   Search up to two levels below the working directory and every directory above it:

   ```bash
   find . -maxdepth 2 -type f -name '*.uipx' -print
   d="$PWD"; while [ "$d" != / ]; do d=$(dirname "$d"); find "$d" -maxdepth 1 -type f -name '*.uipx' -print; done
   ```

   Ask this for a draft and for a plain build alike; an edit of an existing `.bpmn` runs no `init` and skips the scan.
   - When the scan finds nothing, or only a solution this run created, run `init` without asking.
   - When the request names the solution to use (an existing one, or a new one by name), use it without asking.
   - When the request names no solution and says nobody will answer questions, do not ask: put the project in a new solution, never an existing one, and say so in the draft gate sentence or build final report `Assumed:` line.
   - Otherwise stop and ask the user which to use, as a pick list if the host has one: one option per found solution (folder name) plus "Create a new solution".
     Do not run `init` until the user answers, and never silently adopt an existing solution: `init` registers the project in a solution above it without asking.
     Unless upload is forbidden, say in the question that adopting a solution means a later upload overwrites its cloud copy.
     When the request asks for a new solution without naming it, ask only for its name, offering `<Name>Solution` as the default, or a free name by the numbering rule below when that one is taken.

   For an existing solution, from its directory run `init`; project is `<SolutionDir>/<Name>/`. If selected after warning about cloud overwrite, upload without asking again; if named in the request, confirm before the first upload as [Operate](operate.md#studio-web-upload) requires, while a draft holds upload as [Draft skeleton](draft-skeleton.md#steps) says. Check its cloud copy before overwriting.

   For a new solution use the name the user gave, else `<Name>Solution`; its creation directory must not contain that name. Before the hand-off, check that nothing named `<SolutionName>` exists in that directory (`test ! -e <SolutionName>` exits 0); only then create the solution `"<SolutionName>"` for a BPMN project with the `uipath-solution` skill (load it as a skill and follow it (the `Skill` tool in Claude Code, `LoadSkill` in Delegate); never work solution commands out from CLI help; when no `uipath-solution` skill is installed, stop and tell the user to install it). Never skip the check: creating a solution over an existing one succeeds but replaces its `SolutionId` and empties its `Projects`, unregistering every project in it. If occupied, ask for another name; when nobody will answer, try `<SolutionName>2`, `<SolutionName>3`, etc., and state the choice in the draft gate sentence or build `Assumed:` line. If creating it fails, stop and report its error; do not retry under another name. Then `cd <SolutionName>` and run `init` there; this works even inside another solution, which stays untouched, and `init` already registers the BPMN project in the new `.uipx`. This run created it, so upload without confirmation.

   If the user names the `.bpmn` path, use the table command from the workspace root. Ask only if a directory above it contains `.uipx`; offer that solution or "No solution", since a new solution cannot hold a project outside its folder. On "No solution", or when nobody will answer, add `--skip-solution-registration`.

   `init` is `uip maestro bpmn init <Name> --output json`; take the project directory from `Data.Path` and verify it is the requested project directory before writing anything. Whenever `init` registered the project in a solution (an existing one, a new one, a `.uipx` above `--path`, or the `<Name>Solution` it scaffolds), register the BPMN project `<Project>` with the `uipath-solution` skill right after it, so the solution skill can record it (on the CLI route this changes nothing). Whether it is already registered is that skill's call; an "already registered" or "already exists" answer means carry on. Skip it after `--skip-solution-registration`. `<Project>` is that directory. It contains `<Name>.bpmn`, `project.uiproj`, `operate.json`, `entry-points.json`, `bindings_v2.json`, and `package-descriptor.json`, required by `bpmn pack` and product tooling. Without `--path`, it writes `./<Name>/` inside a solution (a `.uipx` here or in a parent), registered in it; `./<Name>Solution/<Name>/` outside one; or `./<Name>/` with `--skip-solution-registration`.

   When the path is named, its containing directory is the project directory and `init --path <dir>` writes directly there. Match the path to one row and run that row's command from the workspace root, with the user's names in place of `X`, `A`, `B` and `C`:

   | Path named | Project directory | Command |
   |---|---|---|
   | `X.bpmn` (workspace root) | `.` | `uip maestro bpmn init X --path . --output json` |
   | `A/A.bpmn` | `A` | `uip maestro bpmn init A --path A --output json` |
   | `A/B/B.bpmn` (also `A/A/A.bpmn`, or deeper) | `A/B` | `uip maestro bpmn init B --path A/B --output json` |
   | `A/B/C.bpmn` (file name differs from directory) | `A/B` | `uip maestro bpmn init C --path A/B --output json` |
   | nothing named | `Data.Path` | `uip maestro bpmn init <Name> --output json` |

   If `init` returns `error: unknown option '--path'`, run the row command without `--path` in a new empty directory, move its project files into the project directory, and, when a solution holds it, register the BPMN project `<PROJECT_DIR>` with the `uipath-solution` skill. Never copy beside an existing user `<Name>.bpmn`; it remains the source to edit. `--path` accepts the given directory, creates missing parents, writes `<Name>.bpmn` named after the project, and scaffolds no `<Name>Solution`. Registration occurs only when a parent contains `.uipx`, unless `--skip-solution-registration` prevents it. The directory may contain unrelated files but not a project file (`project.uiproj`, `project.json`, `operate.json`, `entry-points.json`, `bindings_v2.json`, `package-descriptor.json`, or `<Name>.bpmn`, case-insensitive). Refusal means a project exists: edit it if it is the requested process (step 8), and ask before `--force`, which overwrites those files. `init` refuses a `.uipx` directory even with `--force`. Compile only to `<Project>/<Name>.bpmn`, never elsewhere. A project without a solution can validate, refresh, and pack; see [Operate](operate.md#studio-web-upload) for later upload/deploy.
2. Install `@uipath/maestro-builder-sdk` 6.136.0 or later globally, once per machine; verify with `npm ls -g @uipath/maestro-builder-sdk`. Connector-definition fetching through `uip` requires 6.97.0 or later, via `uip` or SDK `flow-sdk`. Write `<Name>.bpmn.ts` in the starting workspace root, never solution/project folders, even when `init` ran from the solution folder. Do not add `package.json`; with one, `check` may fail with `Cannot use import statement outside a module`. If `uip` says the SDK cannot fetch definitions, upgrade the SDK (the workspace copy when it has one, else the global one); cloud also supports `uip maestro registry pull`.
<!--skill-flavor:workflow-scaffold:end-->
3. Import from `@uipath/maestro-builder-sdk/bpmn` and default-export a chain ending in `.build()`.
<!--skill-flavor:workflow-seed:start-->
4. Seed with `uip maestro bpmn decompile <Project>/<Name>.bpmn -o <Name>.bpmn.ts --style nested`, not a handwritten skeleton.
<!--skill-flavor:workflow-seed:end-->
   `--style nested` lifts boundary events, gateways, and event sub-processes into nesting constructs, writes the top level in `flowMode('sequence')`, leaves unprovable structures flat with a printed reason, and verifies the compiled graph is identical first. It pins imported `edge_…` ids with `.flowIds([…])` at the top of the chain, because `bpmn merge` keys elements and flows by id: a renamed flow becomes a new one, its old diagram edge is deleted, and a gateway `default` naming the old id makes `validate` reject the file. `--keep-flow-ids` instead writes no pin table and lifts only regions whose ids already match, so it lifts less. Without `--style nested`, output is flat. Decompile carries the process id and product-assigned `entryPointId` UUID. Existing projects need no `init`; seed from their `.bpmn`. For shape, copy the closest staged `examples/*.bpmn.ts`. It reports and drops unused bindings unless `--keep-unused-bindings` is used, and writes `.preserve({ … })` (leave those calls unchanged: they carry state nothing else derives; [Process contract](bpmn-runtime.md#variables-and-the-process-contract)).
<!--skill-flavor:workflow-compile:start-->
5. Run `uip maestro bpmn check <Name>.bpmn.ts --source` before every compile; fix every error (non-zero exit) first. `compile` writes the `.bpmn` the source describes; `check` catches probable errors such as `EXPR_UNDECLARED_REF` for undeclared `vars.<id>` and `EXPR_BARE_VAR_REF` for declared reads without `vars.` (fix with `=js:vars.<id>`). `check` is the only offline gate for reads in `errorMapping` conditions and bare `=amount`; `validate` accepts both. It needs SDK 6.86.0 or later; older `compile` rejects the read. If installed packages contain `dist/bpmn-api.md` (see [API index](#api-index)), `check` also type-checks source; a `TS<code>` at `file:line:col` is a wrong option name or value type; fix it like any other error. Node runtime globals, top-level `await`, and ES2024 APIs are accepted.
6. Compile **into the scaffolded project**, then `format`, `refresh`, and product `validate`, in that order for every new process. Existing processes use step 8 `merge`; format only for the specified missing-diagram/shape reports. `validate` rejects no diagram (`BPMN_PARSE_ERROR` with `No diagrams found`), while `compile` adds none and `format` does. Exactly one emitted `<Name>.bpmn` may exist: `<Project>/<Name>.bpmn`; do not leave a second copy at the workspace root, and do not leave the init template instead of compiled output.
<!--skill-flavor:workflow-compile:end-->
7. **`refresh` is part of the loop, not part of packaging.** `init` creates `entry-points.json` and `operate.json` once for template start id `Event_start`; a start event with any other id fails `validate` with `entry-points.json references start event "Event_start" via filePath, but no <bpmn:startEvent id="Event_start"> exists`. Run `uip maestro bpmn refresh <project-path>` after any start-id or entry-point change; it regenerates both from BPMN and validates before writing. It fails on no diagram (`BPMN_PARSE_ERROR` with `No diagrams found`) or missing shape (`MISSING_DI_SHAPE` / `MISSING_DI_EDGE`); format a new compile first (a merged file: only when it reports one of these). It requires an init-generated project with `project.uiproj`.
<!--skill-flavor:workflow-merge:start-->
8. Edit existing processes with `merge`, using edited source and original ([Brownfield](bpmn-runtime.md#brownfield-editing)). Keep no other `.bpmn` in the workspace: no intermediate, probe, or second scaffold. If the project is in a solution not created this run, check its Studio Web copy before editing ([Operate](operate.md#check-the-cloud-copy-before-editing)).
<!--skill-flavor:workflow-merge:end-->
9. **End every build with the final report.** Plain build/edit requests (`(auto mode)`) and *Build it* after [draft gate](../SKILL.md#draft-first) (`(draft mode)`) end with **[`final-report-template.md`](final-report-template.md)**, even when validation fails only for missing tenant resources: read it in full once `validate` passes or fails only that way, before upload or another closing tool call. Resume only: with no new instruction after a report or gate reply, resend that message unchanged and whole and do nothing else; a new message (*Build it*, *Change it: …*, or a question) is normal.

## API index

<!--skill-flavor:api-index-location:start-->
Indexed in the INSTALLED PACKAGE, not here; `.d.ts` spans vary by build.

If `node_modules/@uipath/maestro-builder-sdk/dist/bpmn-api.md` exists, search the needed field, method, or shape (`outputVar`, `humanTask`, `HttpOpts`) and read only its row. Do not read `dist/**/*.d.ts` with that package; `check --source` reports wrong option names/types with line numbers. Use `dist/api-index.md` by exported symbol (`BpmnBuilder`) only when long-form `@remarks` or `@example` is needed.

Without `bpmn-api.md`, use `dist/api-members.md` by field/method and `dist/api-index.md` by exported symbol; match one name and read its complete declaration and doc comment, not either file end to end.
<!--skill-flavor:api-index-location:end-->

## Builder methods

| Surface | Builder/API | Reference | Example |
|---|---|---|---|
<!--skill-flavor:draft-row:start-->
| New process, or only its shape | `scripts/model.mjs` | [Model](../SKILL.md#model) | — |
| Draft or pre-build shape when Model cannot run | bare `task`, `choose` | [Draft first](draft-skeleton.md) | — |
<!--skill-flavor:draft-row:end-->
| Discovery only | `registry` pull, list, search, get | [Discovery only](bpmn-registry.md#registry-extension-types) | — |
| Build or draft from a given design: approved SDD, BPMN diagram, sketch, whiteboard photo, diagram screenshot | built 1:1: every item a node, every connector a flow, each rule on the element it names, every stated default unchanged. Never merge, drop or collapse a node without asking; a gap in the design is a question to the user, not a step to invent | image: [Authoring from an image](image-transcription-guide.md) | — |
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
| A connector step in a draft with no connection (offline, or no real ids allowed) | symbolic `connector` bindings or bare `task` | [Unresolved connector draft](connectors.md#7-draft-with-an-unresolved-connector) | — |
| Data Fabric | `dataService` | [Connections](bpmn-runtime.md#connectors-and-bindings) | `examples/ContractRegistry.bpmn.ts` |
| Any registry type, typed method or not | `activity` | [Registry extension types](bpmn-registry.md#registry-extension-types) | `examples/InvoiceApproval.bpmn.ts` |
| Existing BPMN | `bpmn decompile`, `check`, `merge` | [Brownfield](bpmn-runtime.md#brownfield-editing) | `examples/NotifyChannel.bpmn.ts` |
| Metadata/package/layout | `metadata`, project metadata, `bpmn format` | [Contract metadata](bpmn-packaging.md#contract-metadata) | `examples/NotifyChannel.bpmn.ts` |
| Package/upload/publish/debug/run/manage | `uip maestro bpmn refresh` / `pack` / `debug` / `process run` / `instance …`; publish: `uip solution publish` | [Operate](operate.md) | — |
| Debug with mock data: mock a step's output, "Enable mock" | `mocks.json` in the project root | [Debug with mock data](operate.md#debug-with-mock-data) | — |
<!--skill-flavor:evaluate-row:start-->
| Evaluate a process: evaluators, eval sets, data points, simulations, eval runs | `uip maestro bpmn eval` | [Evaluate](evaluate.md) | — |
<!--skill-flavor:evaluate-row:end-->
| Diagnose | `uip maestro bpmn job status` / `instance incidents` / `instance variables` / `instance asset` | [Diagnose](diagnose.md) | — |
| Sanitize a file to share or commit; what notes and examples may contain | placeholders in the `.bpmn.ts`, then `decompile` / `merge` for an export | [Public safety](public-safety.md) | — |
| Recurring shapes | `choose`, `race`, `subProcess` with `loop`, `eventSubProcess` | [Patterns](#patterns) | — |

## Minimal shape

**MUST read [references/minimal-shape.md](minimal-shape.md) before writing a new process chain from scratch without a decompiled seed or staged example.**

## Structure by nesting

Use nesting wherever it expresses a relationship; it lowers to the same elements/flows as explicit methods, and `.sequenceFlow()` may be mixed freely. `examples/InvoiceEscalation.bpmn.ts` is a complete nested process; `examples/InvoiceApproval.bpmn.ts` is a 71-element import lifted by `bpmn decompile --style nested`, retaining seven explicit merge/fan-out flows. A short chain with a boundary timer and error, a `choose` and an error net: [Nested shape](minimal-shape.md#nested-shape).

- Declare a boundary event on its guarded activity in that activity's body; never write `attachedTo`. Interrupting paths rejoin after the activity; non-interrupting paths run beside it and must end with an end event, `.goto()`, or explicit flow. On a `.fork()` branch's last activity, the statement is the fork join; a failure handler must end with `.endEvent(<id>, { terminate: true })` or an error end, or add another branch statement; a plain end stalls the join ([draft-skeleton](draft-skeleton.md#what-a-skeleton-is) rule 9). On the activity written directly before a `.fork()`, a handler that does not end stalls the fork itself, so put a plain box between.
- `choose` arms require `when` or `otherwise: true`; fallback is the default flow; name no flow id, the SDK assigns one. Arms rejoin at the next statement, using `<id>_join` only when multiple arms reach it. Inside a `.fork()` branch, a `choose` or `race` arm that ends in a plain `.endEvent()`, or that jumps out with `.goto()` into a sibling branch, past the join, or into the join while the branch's own path also reaches it, stalls the fork's join; terminate/error-end it or rejoin ([draft-skeleton](draft-skeleton.md#what-a-skeleton-is) rule 9). Retry a whole fork by `.goto()`ing the box before it, never the fork.
- Consecutive elements in arms/handlers wire in order; branch with `choose`/`fork`/`race`, not a bare gateway, and jump with `.goto(id)`.
- An event sub-process guards its containing scope and catches what closer handlers did not; a boundary handler guards one activity. Put it inside a multi-instance sub-process to fail one iteration rather than the whole run. An error net's start captures the caught error by default into `vars.<net>_Error` (for `eventSubProcess('failures', { error: true }, …)`, `vars.failures_Error`), a JSON string read with `JSON.parse(vars.failures_Error)` ([Events and timers](bpmn-runtime.md#events-and-timers)). Each net id is unique; display names may be `Error`, but the default capture is never bare `vars.Error`. The `Error` spelling that IS fixed is the capture row's `source="=Error"`, the key the engine seeds the payload under, which the SDK writes for you. `errorVar` names the variable something else; `errorVar: false` omits the capture. Boundary handlers capture nothing by default; `errorVar` makes it readable as `=js:vars.<errorVar>.code`.
- `check` warns `NO_DEFAULT_FLOW` for an exclusive gateway whose flows are all conditioned; add `otherwise` or a default.
- Call `.flowMode('sequence')` before the first element to wire consecutive elements in scope; sub-processes inherit it and may override it. Explicit outgoing flow suppresses next-element wiring; a bare gateway is wired into but implies no outgoing flows. Elements with no incoming flow or unfinished paths are refused at build.
- Write shared downstream steps once after `choose`; let reaching arms fall through; never repeat the step, or a downstream gate, inside each arm. The repeated form passes `check`, `compile` and `validate`; it is the most common pattern error. If fall-through cannot reach it, name the join: `.exclusiveGateway(id)`, `.goto(id)` from every route, and `.sequenceFlow(id, next)`. See [Shared joins](patterns/composing-guide.md#shared-joins-the-mechanism-nesting-hides).
- After structural edits in a sequence scope, read `uip maestro bpmn check <Name>.bpmn.ts --graph` (inserting a line there rewires the graph): `~>` means implied, `->` explicit, and `[NO INCOMING]`/`[NO OUTGOING]` mark gaps.

## Patterns

Read only the guide for patterns actually used. Its node table marks **Entry** (omit when inserting into a running process), **Mechanism** (changing it changes the pattern), and **Placeholder** (bind it or skip if already present).

| Pattern | Use when | Guide |
|---|---|---|
| `ai-decision-review` | AI makes one call and acts or gets human review | [ai-decision-review-guide.md](patterns/ai-decision-review-guide.md) |
| `approval-chain` | Several sign-offs are needed | [approval-chain-guide.md](patterns/approval-chain-guide.md) |
| `smart-triage` | Inbound work is categorized and handled elsewhere | [smart-triage-guide.md](patterns/smart-triage-guide.md) |
| `external-wait` | Waiting on an outside party under an SLA | [external-wait-guide.md](patterns/external-wait-guide.md) |
| `high-volume-batch` | Many independent items run in one process | [high-volume-batch-guide.md](patterns/high-volume-batch-guide.md) |
| `failure-escalation` | Unhandled failures must not disappear | [failure-escalation-guide.md](patterns/failure-escalation-guide.md) |
| `queue-distribution` | An Orchestrator queue distributes work across runtimes | [queue-distribution-guide.md](patterns/queue-distribution-guide.md) |

**Do not reach for a pattern** for a short linear process, single node, or change introducing none of these shapes; it is never a wrapper for unnecessary work. For multiple patterns first read [references/patterns/composing-guide.md](patterns/composing-guide.md): retained start event, four joining methods, variable crossing of nesting boundaries, and two engine-constrained placements.

## Validation loop

<!--skill-flavor:validation-loop:start-->
```bash
uip maestro bpmn init <Name> --output json    # once; <Project> is Data.Path (see step 1)
# register the BPMN project <Project> with the uipath-solution skill (see step 1)
uip maestro bpmn check <Name>.bpmn.ts --source
uip maestro bpmn check <Name>.bpmn.ts --graph   # resolved wiring; ~> means implied
uip maestro bpmn compile <Name>.bpmn.ts -o <Project>/<Name>.bpmn
uip maestro bpmn format <Project>/<Name>.bpmn
uip maestro bpmn refresh <Project> --output json   # entry-points.json + operate.json
uip maestro bpmn validate <Project>/<Name>.bpmn --output json
```

For an existing process, decompile first ([Brownfield](bpmn-runtime.md#brownfield-editing)), edit, run both `check` commands, then `merge` instead of `compile`/`format`, followed by `refresh` and `validate`. Format without `--relayout` only for `BPMN_PARSE_ERROR` with `No diagrams found`, `MISSING_DI_SHAPE`, or `MISSING_DI_EDGE`; then repeat refresh/validate. Rearranging the diagram moves every shape the user placed. When they ask for it: `format --relayout`, then `refresh` and `validate`, and tell them what it moved. When they only say the diagram is hard to read: change nothing, offer it, and wait. If `format --help` lacks `--relayout`, report layout reset unless the report was `No diagrams found`.

For connector nodes, run `check` and `compile` from the directory where `prepare` ran ([Connectors §3](connectors.md#3-the-loop-author--check--prepare--check--compile)).
<!--skill-flavor:validation-loop:end-->

`check` owns source/graph invariants; product validation owns compiled BPMN. Skipping `refresh` commonly breaks otherwise-correct validation.

Connector checks read the connector library and prepared overlay, reporting missing required input, unresolved `lookup()`, unprepared object, or self-naming binding before compile, each with its closing command. `--library <dir>` and `--connectors-local <dir>` select them; `--connectors-local` defaults to `.flow-sdk/connectors-local/` under the current directory, where `prepare` writes. `--library` defaults to `$FLOW_SDK_LIBRARY_JSON`, otherwise the `uip maestro registry pull` cache—not `uip maestro bpmn registry pull`. `check` reads bindings only with `--bindings`; `compile` reads them by default ([Connectors §3](connectors.md#3-the-loop-author--check--prepare--check--compile)).
