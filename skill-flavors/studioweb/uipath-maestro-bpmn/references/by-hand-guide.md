<!--skill-flavor:change-existing:start-->
The user can change the process on the canvas between turns, so start from the file as it is now: the round trip under [Check and compile](#check-and-compile), from its first step.
<!--skill-flavor:change-existing:end-->

<!--skill-flavor:check-and-compile:start-->
Find the project and its main file before you write a `.bpmn` ([Critical Rule 6](../SKILL.md#critical-rules)). The source is `/solution/<Project>/.flow-sdk/<Name>.bpmn.ts`, decompiled fresh every turn, and every command runs from `/solution/<Project>`. A new project's `.bpmn` is the template Studio Web or `init` wrote: decompile it too. When its source has `.metadata({ entryPointId: false })` and the target is in a project, delete that key, or `refresh` fails. A [target outside a project](../SKILL.md#studio-web) keeps the key.

The project holds exactly one `<Name>.bpmn`, the target. A request that asks only for a tidy-up has no edit to merge: the steps below say what to run.

Every change is the same round trip through the target `.bpmn`. Merge keeps
what the SDK does not model (layout, extension rows). Run it from the project
folder:

```bash
cd /solution/<Project>
mkdir -p .flow-sdk/original <Work>/baseline <Work>/edited
# 1. Seed, every turn: a copy of the target, a fresh source, the pristine baseline
cp <Name>.bpmn .flow-sdk/original/<Name>.bpmn
uip maestro bpmn decompile <Name>.bpmn -o .flow-sdk/<Name>.bpmn.ts --style nested
uip maestro bpmn decompile .flow-sdk/original/<Name>.bpmn -o <Work>/<Name>.baseline.bpmn.ts --style nested
uip maestro bpmn compile <Work>/<Name>.baseline.bpmn.ts -o <Work>/baseline/<Name>.bpmn
# 2. Edit .flow-sdk/<Name>.bpmn.ts narrowly, then check until clean
uip maestro bpmn check .flow-sdk/<Name>.bpmn.ts --source
uip maestro bpmn check .flow-sdk/<Name>.bpmn.ts --graph   # the resolved paths, implied ones marked ~>
# 3. Compile the edit, then merge the delta into the target
uip maestro bpmn compile .flow-sdk/<Name>.bpmn.ts -o <Work>/edited/<Name>.bpmn
uip maestro bpmn merge <Work>/edited/<Name>.bpmn --original <Name>.bpmn --baseline <Work>/baseline/<Name>.bpmn -o <Name>.bpmn
# 4. The package files, then the product's own check on the file the canvas shows
uip maestro bpmn refresh . --output json
uip maestro bpmn validate <Name>.bpmn --output json
# 5a. Only when step 1 seeded a template, the target was empty, the user chose *replace*, or the user asks for a tidy-up: lay out the whole diagram, then run step 4 again
uip maestro bpmn format <Name>.bpmn --relayout
# 5b. Only when step 4 reports BPMN_PARSE_ERROR with No diagrams found, MISSING_DI_SHAPE or MISSING_DI_EDGE: add the missing shapes, then run step 4 again
uip maestro bpmn format <Name>.bpmn
```

- **Run `validate` as its own command, after every change to the `.bpmn`.** Never chain it after `merge`, `format` or `refresh` in one `&&` command. Say the process is ready only when a `validate` run after the last `.bpmn` change reported `Status: Valid`; else say what is wrong with it.
- **Step 1 runs once per turn,** except its two baseline lines in the recovery below. When a later step fails, fix the source and
  restart at step 2; rerunning step 1 would copy the merged file over the undo
  copy and the baseline.
- **The baseline is the compile of `.flow-sdk/original/<Name>.bpmn`, never a copy of the target or a compile of the edited `.flow-sdk/<Name>.bpmn.ts`.**
  `merge` treats what the baseline holds and the edit lacks as deleted: a target copy
  holds pools, lanes and diagram the SDK does not model, so `merge` deletes them; the
  edited file shows no change, so `merge` writes the target back unchanged.
  After step 3, run `diff -q <Name>.bpmn .flow-sdk/original/<Name>.bpmn`. No output means `merge` changed nothing and the baseline holds the edit
  (an add, a removal and a property change each make the file differ); judge by this, never by the `Authored` or `Removed` counts.
  When `merge` cannot open the baseline or `diff -q` prints nothing, run `mkdir -p <Work>/baseline`, rerun step 1's two baseline lines,
  then compile the edit and run step 3's `merge` again; leave step 1's other lines unrun, since they would overwrite the edit.
  When `diff -q` still prints nothing, stop: run no other step, and tell the user in one sentence that the edit did not reach `<Name>.bpmn` and the file is as it was.
- **Step 5b keeps the user's layout.** `merge` keeps every target shape where the user
  placed it. A newer SDK also draws new elements; with an older one step 4 reports
  `MISSING_DI_SHAPE` or `MISSING_DI_EDGE` (no diagram at all: `BPMN_PARSE_ERROR` with
  `No diagrams found`). Only then run step 5b: it adds missing shapes and edges, keeping drawn ones.
- **A template or a replaced process takes step 5a** (Studio Web's Tidy up of the whole
  diagram), then step 4, after the merge: step 1's source has no node besides one start
  event and at most one end event (as Studio Web or `init` writes it), or the user chose
  *replace* ([Critical Rule 6](../SKILL.md#critical-rules), step 2), so no user layout exists and step 5b changes nothing.
  A tidy-up request also takes step 5a (rule 4). When the request asks only for a
  tidy-up, there is no source edit: `merge` would write the target back unchanged and the
  `diff -q` check would stop the turn, so run only the `mkdir` line and step 1's `cp` line
  (the undo copy), then step 5a, then step 4. A tidy-up asked for with an edit runs step 5a
  after the edit's step 4. If `format` rejects
  `--relayout` (`unknown option`), run it with no flag: that CLI lays out the whole diagram
  again, so on a tidy-up request tell the user it dropped pools, lanes and colors. Never set
  coordinates by hand, and never pass `--relayout` on any other process: it moves every shape
  the user placed.
- **An empty target** gives `decompile` nothing to read. Write
  `.flow-sdk/<Name>.bpmn.ts` from [Minimal shape](minimal-shape.md), run step 2,
  compile it straight to `<Name>.bpmn`, then run step 5a and step 4.
- **To undo the merge**, copy `.flow-sdk/original/<Name>.bpmn` back over the
  target, then run step 4.
- **The canvas re-renders the open file after each write.** Always finish with
  the merge into the target; never `uip solution upload`.
- **A process with connectors** needs each connection in the solution. After
  step 4, for each `connection` row in `bindings_v2.json` that
  `uip solution resources list --source local --output json` does not list,
  run `uip solution resources add --source remote --kind connection --cloud-key <ConnectionId>`.
  Never run `uip solution resources refresh`: it fails here.
  `check` does not read `.flow-sdk/bindings.json`; `compile` reports a binding
  name the file does not declare.
- **Studio Web ships its own SDK.** An older one refuses in `compile` what `check` reports here. When `validate` refuses a node's `updates` with `BPMN.Variables cannot be attached to bpmn:<type>`, write the variable the way the older-SDK note in [Variable owners](bpmn-runtime.md#variables-and-the-process-contract) says.
<!--skill-flavor:check-and-compile:end-->

<!--skill-flavor:api-index-location:start-->
Indexed in the SDK Studio Web ships, not here; a row's path is relative to its root
`/plugins/bundled/uipath-studio-web/flow-sdk/`. `dist/api-members.md` is keyed by
field or method name (`gateway`), `dist/api-index.md` by exported symbol (`BpmnBuilder`).
`grep` one name, never read either file end to end, then read the span it gives:
the whole declaration, doc comment included.
<!--skill-flavor:api-index-location:end-->

<!--skill-flavor:patterns-extra:start-->
## Patterns

Worked examples of recurring shapes. When your pseudocode has one, read its page before you write the source, and no other page. Its node table marks **Entry** (leave it out inside a running process), **Mechanism** (changing it changes the pattern) and **Placeholder** (connect it, or skip it when it is already there).

| The process | Page |
|---|---|
| lets AI decide, and a person review what is unclear | [AI decision with review](patterns/ai-decision-review-guide.md) |
| needs several sign-offs | [Approval chain](patterns/approval-chain-guide.md) |
| sorts incoming work and hands each kind on | [Smart triage](patterns/smart-triage-guide.md) |
| waits for someone outside, with reminders and a deadline | [External wait](patterns/external-wait-guide.md) |
| handles many separate items in one run | [High-volume batch](patterns/high-volume-batch-guide.md) |
| may not lose a failure nobody handled | [Failure escalation](patterns/failure-escalation-guide.md) |
| fills or works off an Orchestrator queue | [Queue distribution](patterns/queue-distribution-guide.md) |
| has several of these, or one inside another | [Composing patterns](patterns/composing-guide.md) as well |

<!--skill-flavor:patterns-extra:end-->
