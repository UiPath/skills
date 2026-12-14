---
name: uipath-human-in-the-loop
description: "UiPath Human-in-the-Loop (HITL) node authoring: approval gates, escalations, write-back validation, data-enrichment checkpoints in Flow, Maestro, Case Management, or Coded Agents; guided decision capture of reviewer corrections. NOT for managing, reassigning, or monitoring tasks at runtime→uipath-tasks."
allowed-tools: Bash, Read, Write, Edit, Glob, Grep
---

# UiPath Human-in-the-Loop Assistant

Recognizes processes needing human decisions, designs task schemas conversationally, and wires HITL into Flow, Maestro, Case Management, or Agent.

> **Coded agents:** wire HITL in a coded agent with the `uipath-agents` skill: `skills/uipath-agents/references/coded/capabilities/human-in-the-loop.md`.

## When to Use This Skill

- User describes **approval gates** — invoice approval, offer letter review, compliance sign-off, PO authorization
- User describes **exception escalation** — "if confidence is low, escalate to a human", fraud alert review
- User describes **write-back validation** — "human approves before agent writes to ServiceNow / SAP / CRM"
- User describes **data enrichment** — human fills in missing fields the automation cannot resolve
- User describes **agentic output review** — "review AI-generated email/RCA/summary before it goes out"
- User describes **IT change or access approval** — CAB gate, runbook sign-off, access provisioning review
- User describes **HR or contract workflow** — offer letter review, contract approval, termination sign-off
- User describes **financial transaction approval** — payment release, price override, expense over limit
- User describes **customer communication approval** — agent-drafted reply that needs human sign-off before sending
- User explicitly asks to **add a HITL node**, human review step, or Action Center task
- User is building any automation where **a human must act before the process can continue**
- User asks to **capture or record a decision** (or to feed the Decision Ledger), or a reviewer **confirms or corrects a proposal**: use the guided decision experience below

**Guided decision experience (opt-in).** Only when the request asks to capture a decision or describes a reviewer confirming or correcting a proposal, read [references/decision-capture-guide.md](references/decision-capture-guide.md) before designing the Coded Action App schema, QuickForm, or document-validation task. Any other request skips it and uses the normal path. The guide sets the toggle: on when the user asks to capture a decision, or when a reviewer confirms or corrects something an agent or automation proposed. When on, add its fixed decision fields beside the author's fields and follow its one-light-layout-per-surface rules: weighted reasons (weight menu), nothing pre-selected, decision-dependent final details, rationale composed from the reasons, scoped Next time, and collapsed record. Do not rename author fields. QuickForm gets optional Why on every select field through one function. Never ask yes/no about it; if enabled unasked, state that in one line. **A genome step's Decision Capture block** turns it on for any host: host skill builds the node, this skill builds the step's task app from the block, and the app's name goes back to the host skill ([decision-capture-guide.md § Build from a genome Decision Capture block](references/decision-capture-guide.md#build-from-a-genome-decision-capture-block)).

**Do not use this skill for:** managing, reassigning, escalating, or monitoring existing Action Center tasks at runtime; use `uipath-tasks`. For runtime task-management questions, provide only administration guidance and never suggest a HITL node, flow, or automation, even when delays or escalations are mentioned.

See [references/hitl-patterns.md](references/hitl-patterns.md) for business-pattern recognition.

## Critical Rules

1. **Never block on schema confirmation.** Infer from the prompt and upstream `.flow`/`caseplan.case` data, write the node, and prominently report the chosen schema so it can change later. Do not wait; stop and report an open decision only when genuinely too ambiguous for any reasonable inference. A prompt specifying fields, outcomes, and output shape is never too ambiguous.
2. **Wire every QuickForm outcome's own port.** Use `outcome-<outcome.id>` for every outcome, never one `completed` handle. `outcome-completed` exists only with zero outcomes and disappears when `inputs.schema.outcomes` has any entry, including default `Submit`; an unwired outcome blocks that branch forever. App-based (`coded-action-app`) nodes always use static `completed`; never add `inputs.schema` to an app-based node (it would flip it onto an outcome-derived port). Neither type uses `output`, `success`, or another name.
3. **Always add the definition entry when inserting into an existing flow.** Before writing the node, check `workflow.definitions[]` for the selected node type: `"uipath.human-in-the-loop.quick-form"` or `"uipath.human-in-the-loop.coded-action-app"`. If absent, append its full definition entry with `handleConfiguration`. Skipping the definition means the node's handles are invisible to the runtime and the wiring check fails.
4. **Regenerate `variables.nodes` after adding the node.** Replace the entire `workflow.variables.nodes` array; never append. See the reference algorithm.
5. **Validate after every change.** Run `uip maestro flow validate <file> --output json` after writing the node and edges. The CLI rejects `--format` with `error: unknown option '--format'` and exit code 3.
6. **Read the existing `.flow` file before adding.** Determine existing nodes and the HITL checkpoint location.
7. **The definition entry is added once per node type.** Check `workflow.definitions` — if an entry with the matching `nodeType` is already there, do not add it again.
8. **Check existing node IDs before generating a new one.** Read `workflow.nodes[*].id` and choose the next available suffix, such as `invoiceReview1`, then `invoiceReview2`.
9. **Never report a failed validation as done.** Diagnose JSON errors and fix them first.
10. **Output fields are accessed by `field.id`, not `field.variable`.** Runtime results are `$vars.<nodeId>.output.<fieldId>`. `variable` creates only a workflow-global alias and does not change output keys. Downstream scripts use schema `field.id`, never `field.variable`; use `$vars.<nodeId>.output.approved`, not `$vars.legalApproval` or `$vars.<nodeId>.output.legalApproval`.
11. **Input field binding paths use the upstream output key, not the HITL field's own `id`.** The HITL field `id` (always lowercase) is a separate identifier from the upstream script's `return` key (camelCase preserved). Bind from the upstream source key, e.g. `vars.fetchSupplier.output.supplierName`, not `suppliername`; validation will not catch the blank form.
12. **Downstream scripts must access `$vars.<nodeId>.output`.** Every script after HITL must access `$vars.<nodeId>.output`, not rely only on status; e.g. `const output = $vars.reviewNode1.output; const reason = output.reason;`, even when routing uses `status`.
13. **When the request asks to capture a decision, or a reviewer confirms or corrects a proposal, read the guided decision guide before writing the Coded Action App `action-schema.json`, QuickForm schema or document-validation schema.** Open [references/decision-capture-guide.md](references/decision-capture-guide.md) first; when it turns the toggle on, add `proposedOutcome`, `proposedBy`, `involvement`, `nextTimeOptions`, `conditionOptions`, `reasons` with `weight`, `fields` with `byDecision`, and outputs `rationaleText`, `decidingReasons`, `nextTimeScope`, `changes`, `record`. Satisfy its Human Context Capture principles and include `@uipath/intrinsic-signals` markup and `intrinsicSignals` output in a Coded Action App. Otherwise do not open the guide or add decision fields.

## Step 0 — Resolve the `uip` binary

```bash
UIP=$(command -v uip 2>/dev/null || npm root -g 2>/dev/null | sed 's|/node_modules$||')/bin/uip
$UIP --version
```

Use `$UIP` thereafter if plain `uip` is unavailable. In the uipcli repo, replace `uip` with `bun run start`.

## Step 1 — Detect the Surface and Find the Flow File

Run in order:

```bash
find . -name "*.flow" -maxdepth 4 | head -5
find . -maxdepth 4 \( -iname "*.json" -o -iname "*.case" \) -print0 2>/dev/null | xargs -0 grep -l '"case-management:root"' 2>/dev/null | head -3
find . -name "agent.json" -maxdepth 4 | head -3
<!--skill-flavor:bpmn-sdk-surface-detect:start-->
find . -maxdepth 4 \( -name "*.bpmn" -o -name "*.bpmn.ts" \) | head -3
<!--skill-flavor:bpmn-sdk-surface-detect:end-->
```

Detect Case by content marker, not filename. Files are flat (no `content/` dir); the generated sibling `caseplan.case.bpmn` carries the same marker, but these patterns skip it. Edit `caseplan.case`.

| Found | Surface | How HITL is added |
|---|---|---|
<!--skill-flavor:flow-sdk-surface-row:start-->
| `.flow.ts` or `.flow` | **Flow** | Author with `hitl(...)` in `<Name>.flow.ts` through `uipath-maestro-flow` ([hitl.md](../uipath-maestro-flow/references/hitl.md)); never write node JSON into compiled `.flow` because `compile` overwrites it |
<!--skill-flavor:flow-sdk-surface-row:end-->
<!--skill-flavor:case-sdk-surface-row:start-->
| `<Name>.case.ts`, or `caseplan.case` (any `*.json` or `*.case` whose `nodes[]` carry `data.parentElement.type: "case-management:root"` — marker is per-node; no `root` node on disk) | **Case** | Author `action(...)` in `<Name>.case.ts` through `uipath-maestro-case` ([capability router](../uipath-maestro-case/SKILL.md#capability-router)); never write task JSON into compiled plan because `compile` overwrites it |
<!--skill-flavor:case-sdk-surface-row:end-->
| `agent.json` | **Low Code Agent** | Escalation CLI is in-flight; guide manually |
<!--skill-flavor:bpmn-sdk-surface-row:start-->
| `<Name>.bpmn.ts` or `.bpmn` | **Maestro** | Author `.humanTask(...)` in `<Name>.bpmn.ts` through `uipath-maestro-bpmn` (*Human task outcomes* in `references/bpmn-runtime.md`); never write task XML into compiled `.bpmn` because `compile` overwrites it |
<!--skill-flavor:bpmn-sdk-surface-row:end-->

<!--skill-flavor:flow-sdk-hitl-stop:start-->
**Flow surface (a `.flow.ts`, a `.flow`, or a new flow) — the default: stop here.** Load the `uipath-maestro-flow` skill now and make the whole edit with it, starting at its authoring workflow (`references/author.md`): its pattern table picks a guide before `hitl(...)` is written. It authors `<Name>.flow.ts` — decompiling an existing `.flow` first, even one with no `.flow.ts` — and compiles. Read no further in this skill for a Flow request, unless it needs an Action App (it names a deployed or coded action app, or asks for a custom UI or a guided decision): then set up the app here (Step 3 picks it, Step 4b designs its schema, Step 5 scaffolds it and writes solution resources), and return to that skill for the node. If `uipath-maestro-flow` is not installed, tell the user it is needed to add a human task to a Flow (`npx skills add UiPath/skills --skill uipath-maestro-flow`), and stop. Never read or hand-edit the compiled `.flow`; the next `compile` overwrites it. Steps 2–6 below cover the Low-Code Agent surface; Case and Maestro have their own stops below.

<!--skill-flavor:flow-sdk-hitl-stop:end-->
<!--skill-flavor:case-sdk-hitl-stop:start-->
**Case surface (a `<Name>.case.ts`, `caseplan.case`, `caseplan.json`, or new case) — default: stop here too.** Hand to `uipath-maestro-case`, which authors `action(...)` in `<Name>.case.ts`, decompiling first, and compiles ([Case runtime decisions](../uipath-maestro-case/references/case-runtime.md#human-and-on-demand-work)). Never edit the compiled plan. **A Case human task is an Action App task, not a QuickForm, so the QuickForm default below does not apply here.** SDK cannot write Case quick forms because `hitlType` and `inputSchema` are preserved only from a Studio Web Case designer plan (`@uipath/maestro-builder-sdk` `dist/case/preserve.d.ts`). Name a deployed app with `action({ app: { name, folder } })`; if absent, build/deploy a Coded Action App first with `uipath-coded-apps`. When the user wants a quick form anyway, they add it in the Studio Web designer; a later decompile/compile keeps it. Steps 2–6 cover only Low-Code Agent.
<!--skill-flavor:case-sdk-hitl-stop:end-->
<!--skill-flavor:bpmn-sdk-hitl-stop:start-->
**Maestro surface (a `<Name>.bpmn.ts`, a `.bpmn`, or new process) — default: stop here too.** Hand to `uipath-maestro-bpmn`, authoring `.humanTask(...)` in `<Name>.bpmn.ts`, decompiling first, and compiling (its *Human task outcomes* in `references/bpmn-runtime.md`). It writes inline forms; the SDK cannot bind deployed Action Apps, so named apps must be handled in Studio Web. Never edit compiled `.bpmn`; Maestro Steps 2–6 do not apply.
<!--skill-flavor:bpmn-sdk-hitl-stop:end-->

**If the user mentioned a specific file path**, use it directly.

<!--skill-flavor:flow-project-creation:start-->
**If no `.flow` exists and surface is Flow**, scaffold solution-first; Flow projects MUST live inside a solution:

```bash
# Probe once per session:
# uip solution init --help --output json
# Success: use solution init; unknown command: use uip solution new <SolutionName>
uip solution init <SolutionName> --output json
cd <SolutionName> && uip maestro flow init <ProjectName>
```

This creates `<SolutionName>/<ProjectName>/<ProjectName>.flow`: the solution directory contains `.uipx`, and the nested directory is the flow project. Names are distinct though often equal. Running `uip maestro flow init` outside a solution auto-creates `<ProjectName>Solution/<ProjectName>/`; `solution init` controls the solution name. `--skip-solution-registration` creates a bare single-nested layout that fails Studio Web upload, packaging, and downstream tooling.
<!--skill-flavor:flow-project-creation:end-->

## Step 2 — Read the Business Context

Read the existing `.flow` file to understand current nodes and edges. Use the Read tool on the `.flow` file path, then identify:
1. **Where** the human decision point belongs (after which existing node)
2. **What the human needs to see** — data produced by upstream nodes
3. **What the human must provide back** — data needed by downstream nodes
4. **What actions they can take** — the named outcome buttons
5. **Form type**: QuickForm (inline schema, node type `uipath.human-in-the-loop.quick-form`) or AppTask (deployed coded app, node type `uipath.human-in-the-loop.coded-action-app`)?

---

## Step 2b — Proactive HITL Recommendation

**If the user did NOT explicitly mention HITL**, scan the business description for these signals before proceeding:

| Signal | Pattern | Why a human checkpoint matters |
|---|---|---|
| "agent writes to", "updates", "posts to" an external system | Write-back validation | Prevents incorrect writes to production systems |
| "if confidence is low", "when uncertain", "edge case" | Exception escalation | Agent cannot resolve autonomously |
| "approves", "reviews", "signs off", "four-eyes" | Approval gate | Business or compliance requirement |
| "fills in missing", "validates extraction", "corrects" | Data enrichment | Automation produced incomplete data |
| "compliance", "regulatory", "audit trail" | Compliance checkpoint | Mandated human sign-off |

Never block. For a clear-cut signal (an explicit approval / review / sign-off requirement), add HITL and state:

> "I noticed that [quote the specific part of their description]. This is a [pattern name] — a point where [brief consequence if no human reviews]. I'm inserting a Human-in-the-Loop step here so that [human role] can [action] before the automation [continues/writes/sends]."

Proceed directly to schema design and prominently record the decision in the final report so the user can remove the step if they disagree. Skip adding it and report an open decision only when genuinely ambiguous (not just "no explicit HITL mention" — the signals table above is itself the ambiguity test).

**Example:**
> User: "Build an automation that reads support tickets, uses AI to generate an RCA, and updates the ticket in ServiceNow."
>
> Agent: "I noticed that the automation writes AI-generated content directly back to ServiceNow. This is a write-back validation pattern — if the RCA is incorrect and nobody reviews it, wrong data goes into production tickets. I'm inserting a Human-in-the-Loop step so that a support lead can review and optionally edit the RCA before the update is applied."

## Step 3 — Choose Task Type

Never block: infer, state, and proceed; ask only when the user is present and available. In non-interactive runs infer.

### Surface: Flow

Do not registry-search first or wait for selection. Default to QuickForm unless a deployed/coded app or custom UI is explicitly named:

| Option | Node type | Use |
|---|---|---|
| **QuickForm** | `uipath.human-in-the-loop.quick-form` | Inline typed Action Center form |
| **New Coded Action App** | `uipath.human-in-the-loop.coded-action-app` | New React + TypeScript app in solution |
| **Existing Deployed App** | `uipath.human-in-the-loop.coded-action-app` | Existing Orchestrator app |

State: "I'll use QuickForm — it's inline, no deployment step needed, and works for most approval and review tasks. You can swap in a Coded Action App or an existing deployed app later if you need one."

| Selection | Next step |
|---|---|
| Guided decision (capture or reviewer correction) | Read [Guided decision experience](references/decision-capture-guide.md), add fields/layout, and wire as New Coded Action App |
| QuickForm | `uipath-maestro-flow` authors it per the Flow stop; [compiled QuickForm node](references/hitl-node-quickform.md) is read-only |
| New Coded Action App | Read [How to scaffold a new Coded Action App](references/hitl-node-coded-action-app.md), then Step 4b |
| Existing Deployed App (request must name it) | Read [How to wire an existing deployed Action App](references/hitl-node-apptask.md), then Step 4b |

**Fallback rules — never block on these, fall back and state what you did:**

| Path | Blocker | Response |
|---|---|---|
| Existing Deployed App | App not found in Orchestrator, or no app name was given | Fall back to QuickForm and proceed. State: "I couldn't find (or wasn't given) a deployed app name, so I used QuickForm instead. Point me at a real app name and I'll swap it in." |
| New Coded Action App | No `dist/` build present in the source path | Fall back to QuickForm and proceed. State: "The source folder doesn't have a `dist/` build yet, so I wired a QuickForm for now — run your build and ask me to swap in the Coded Action App once it's ready." |
| New Coded Action App | No source path given | Fall back to QuickForm and proceed. State: "No app source path was given, so I used QuickForm to wire the checkpoint now. Point me at the app code and I'll replace it with a Coded Action App." |
| Any custom app | Auth expired (401 on API call) | Fall back to QuickForm and proceed. State: "The session looked expired, so I used QuickForm rather than stall on re-authenticating. Run `uip login` and ask me to swap in the app when you're ready." |

### Surface: Case

<!--skill-flavor:case-json-task-type:start-->
In this package, Case HITL is authored by `uipath-maestro-case` (the Step 1 stop). Skip this section.
<!--skill-flavor:case-json-task-type:end-->

## Step 4 — Common configuration

Never block; use defaults, write them into the node, and report them. Timeout defaults to **24 hours**, unless the description states or implies another duration. Priority defaults to **Low**; use **High** or **Medium** for stated or implied urgency (e.g. "high priority", "urgent", "time-sensitive") and write it to `priority`.

## Step 4b — Schema Design Resilience (QuickForm — Flow and Case)

**MUST read [references/schema-design.md](references/schema-design.md) § Step 4b — Schema Design Resilience (QuickForm — Flow and Case) before designing the field schema for a QuickForm or a Coded Action App `action-schema.json`.**

## Step 5 — Wire the Task

### Surface: Flow — QuickForm (inline schema only)

Never write into `.flow`, even without `.flow.ts`; `uipath-maestro-flow` authors it per the Flow stop. [The QuickForm reference](references/hitl-node-quickform.md) is read-only.

### Surface: Flow — Coded Action App (new inline)

Confirm app name, solution directory, SDK tarball, and schema ([Step 4b](#step-4b--schema-design-resilience-quickform--flow-and-case)). Scaffold all source files, add the project to the solution, and write solution resources; never write the node into `.flow`. Use **[How to scaffold a new Coded Action App](references/hitl-node-coded-action-app.md)** for template, UUIDs, CLI commands, resources, and build steps.

### Surface: Flow — AppTask (deployed action app only)

Resolve the app and retrieve configuration first. Resolve `.uipx`, write solution resources, register the app reference, and merge `debug_overwrites.json`; never write the node into `.flow`. Use **[How to wire an existing deployed Action App](references/hitl-node-apptask.md)** for lookup, configuration, and resources.

### Surface: Case

<!--skill-flavor:case-json-write:start-->
In this package, Case HITL is authored by `uipath-maestro-case` (the Step 1 stop). Do not write a Case plan here.
<!--skill-flavor:case-json-write:end-->

### Surface: Low-Code Agent

The `uip agent escalation add` CLI is in-flight; configure manually:

**`agent.json` escalation entry:**
```json
{
  "escalations": [
    {
      "name": "<escalation-name>",
      "inputSchema":  { "inputs": [...], "inOuts": [...] },
      "outputSchema": { "outputs": [...], "outcomes": [...] }
    }
  ]
}
```

**Agent source (Python):**
```python
from uipath.sdk import interrupt, CreateTask

response = interrupt(CreateTask(
    escalation_name="<escalation-name>",
    data={ "fieldName": value }
))
# response contains the human's outputs and chosen outcome
```

### Surface: Maestro

<!--skill-flavor:bpmn-xml-write:start-->
In this package, Maestro HITL is authored by `uipath-maestro-bpmn` (the Step 1 stop). Do not write BPMN XML. If unavailable, say it is needed and give `npx skills add UiPath/skills --skill uipath-maestro-bpmn`, then stop; never fall back to XML in compiled `.bpmn`.
<!--skill-flavor:bpmn-xml-write:end-->

## Step 6 — Report to the User

After completing the wiring:

1. **What was inserted** — node ID, label, insertion point
2. **Schema summary** — what the human will see (input-direction fields), fill in (output/inOut-direction fields), and click (outcomes). For deployed action app show the actionSchema from the retrieve-configuration api response here.
3. **Edges wired** — which handles were connected and to which nodes; any handles left unwired
4. **Runtime variables** — `$vars.<nodeId>.output` (object) and `$vars.<nodeId>.status` (string) and how to reference them downstream
5. **Validation result** — pass or errors to fix
6. **Production readiness note:**
   - **QuickForm**: ready to deploy once the solution is packaged. No additional build steps.
   - **New Coded Action App**: the app must be built (`npm run build` inside the app source) and the solution packaged before the HITL task can be used in production. The app will appear with `appSystemName: null` until first deployment assigns it a system name.
   - **Existing Deployed App**: ready to deploy immediately — the app is already live.
7. **Next step** — pack and publish when ready via `uipath-development` skill

---

## References

- **[QuickForm HITL node](references/hitl-node-quickform.md)** — Compiled node, definition, edges, and four schema examples; read-only because `uipath-maestro-flow` authors it.
- **[How to wire an existing deployed Action App](references/hitl-node-apptask.md)** — Orchestrator lookup, `inputs.app`, `appInputBindings`, and solution resources.
- **[How to scaffold a new Coded Action App](references/hitl-node-coded-action-app.md)** — Template, UUIDs, solution CLI, and build steps.
- **[Guided decision experience](references/decision-capture-guide.md)** — Conditional toggle, capture depth, added fields, backend record, and layout.
- **[Schema design resilience](references/schema-design.md)** — Step 4b field direction, types, outcomes, and validation checks for QuickForm and Coded Action App schemas.
- **[HITL business pattern recognition](references/hitl-patterns.md)** — Step 2/2b patterns, recommendation language, and when not to recommend.
- **[Action Center URL patterns](../uipath-tasks/references/action-center-urls.md)** — Read before surfacing an Action Center URL; covers tenant-slug errors and API/UI host mapping.
- **[Case Action Task (HITL)](references/hitl-casetask-action.md)** — Case app-task authoring and compiled task format, designer `.hitl`, context, bindings, and downstream output access.
