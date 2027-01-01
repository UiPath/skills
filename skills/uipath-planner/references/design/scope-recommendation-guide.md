# Scope Recommendation Guide

How `design` presents the product-selection outcome and maps it to SDD templates — read only by `design` (its § Read Plan names the sections). The selection logic itself: [product-selection-guide.md](../shared/product-selection-guide.md), [solution-composition-guide.md](solution-composition-guide.md).

## Template Mapping

### Single-product scope

Based on the Level 1 primary, select one template:

| Primary Product | Template |
|---|---|
| RPA Process, Library, Test Automation | `../assets/templates/rpa-sdd-template.md` |
| Maestro Flow | `../assets/templates/flow-sdd-template.md` |
| Maestro BPMN | `../assets/templates/bpmn-sdd-template.md` |
| Case Management | `../assets/templates/case-sdd-template.md`, with `case-sdd-task-details-template.md` beside it for the task detail blocks |
| Agents | `../assets/templates/agent-sdd-template.md` |
| Coded Apps | `../assets/templates/coded-app-sdd-template.md` |
| API Workflows | `../assets/templates/api-workflow-sdd-template.md` |

> **Coded Functions are never a Level 1 primary and have no standalone template.** A Function's contract is the host template's `### Coded Functions` table (Flow / BPMN / Case / Agent templates carry it). In a Solution it is a project-list row with a build task routed to `uipath-functions`, but NO per-project SDD file. A request that is *only* a Function is a `decompose` single-skill deferral to `uipath-functions`.

### Solution scope (Level 1 = Solution or user picked Solution (customize))

A Solution produces **one SDD file per project in the Level 2.5 unified project list** plus a **solution overview SDD** that ties them together. Use the kebab-case project name from the unified list as the filename.

| Output file | Template | How many |
|---|---|---|
| `<SOLUTION_NAME_KEBAB>-solution-sdd.md` | Solution overview (see structure below) | Exactly 1 |
| `<PROJECT_NAME_KEBAB>-sdd.md` | Per-project — pick the template matching that project's product | One per project in the unified list |

For RPA projects in the Solution, use the RPA template once per RPA *group* — if the Level 2.5 Part A decomposition produced a Master Project (e.g., Dispatcher + Performer), those sub-projects share one RPA SDD file (§11 Master Project Architecture and Project Structure cover the sub-projects). If two RPA projects are unrelated (e.g., a Library not called by the Performer), they each get their own RPA SDD file.

**Component rows get no SDD file.** Project-list rows whose product is a component (Coded Function, IXP model, custom connector) do NOT get a per-project SDD file. Their contract is the host SDD's table (`### Coded Functions`, `### IXP / Document Understanding Models`, connector rows) plus their row in the solution overview's Project Inventory. The genome makes each a component of its own from those rows, built before its consumers.

### Solution overview SDD structure

The solution overview SDD includes:

1. Solution Overview (objective, business context)
2. Planner Handoff — solution-level handoff header with `Project SDD role: root`, `Solution ID: <SOLUTION_NAME_KEBAB>`, `Solution root SDD: <its own filename>`, plus cross-project ordering notes (integrated components built before their consumers) for the solution's one genome to carry. Position 2 keeps the header inside the first ~50 lines § Choosing the Verb reads — do not move it lower. Do not include a task list here.
3. Project Inventory — the unified project list from Level 2.5 Part B
4. Cross-Project Data Flow — how projects call each other (Flow → RPA, Agent tool → API Workflow, RPA Performer → Library)
5. Shared Assets & Queues — assets, credentials, and queues referenced by more than one project; then, when the input carries a data model, its one `### Data model` and, when an ontology ships, the `### Data Fabric entities` that follows it ([sdd-data-model-guide.md](sdd-data-model-guide.md) rule 8)
6. Per-Project SDD Index — one row per project: its SDD as a relative markdown link to `<PROJECT_NAME_KEBAB>-sdd.md`, never a bare filename, + one-line scope. The genome's SDD fingerprint finds the child SDDs by these links.

Put the `<!-- planner-sdd-body:v1 -->` line on its own directly above item 3: items 1–2 are the overview's front matter ([caller-request-guide.md](caller-request-guide.md) § SDD Signals a Caller's Host May Read).

## Gap Handling for Agent / Coded App

When the primary product is Agents or Coded Apps and the PDD is missing required information ([product-selection-guide.md](../shared/product-selection-guide.md) § Signals per product):

1. Ask a structured question:

> The PDD describes <PRODUCT>-specific capabilities, but requirements are missing for: <LIST_GAPS>.
>
> 1. **Proceed with <PRODUCT>** *(recommended)* — I will ask follow-up questions to fill the gaps
> 2. **Use a different product** — I will ask which product to use instead

2. If user chooses **option 1** → ask the product-specific gaps as batched structured questions, with defaults where possible, within the caps of [SKILL.md § Prompt Budget](../../SKILL.md#prompt-budget)

3. If user chooses **option 2** → ask a structured question for the fallback: up to 3 products the Level 1 ranking places next that the Constraint Gate leaves unblocked ([product-selection-guide.md](../shared/product-selection-guide.md#constraint-gate)), then Stop:

> Which product should I use instead?
>
> 1. **<NEXT_RANKED_PRODUCT>** — <ONE_LINE_FIT>
> 2. **<NEXT_RANKED_PRODUCT>** — <ONE_LINE_FIT>
> 3. **<NEXT_RANKED_PRODUCT>** — <ONE_LINE_FIT>
> 4. **Stop** — do not generate an SDD

4. Re-run product selection with the fallback as primary

Do not auto-fallback. The user must choose explicitly.

## Presenting the Recommendation

The recommendation screen always puts the **recommended scope at the top** and offers **single-product alternatives plus "Solution (customize)"** below. The recommended scope is determined by Level 1:

- If Level 1 produced a single product → the recommendation is that single product (with its Level 1.5 sub-type if RPA).
- If Level 1 produced Solution (one or more Solution Signals matched) → the recommendation is the **pre-composed Solution**, with the pre-checked product list from Pass A of Level 1.75.

### Summary block

Emit this block as the Phase 1 summary content:

```markdown
## Recommended Scope
**Recommendation:** <SINGLE_PRODUCT | SOLUTION(<PRODUCT_1>, <PRODUCT_2>, ...)>
**Delivery model:** <cloud | automation-suite <version-if-known> | standalone | unspecified — assumed cloud [SME REVIEW]>
**Blocked by platform:** <PRODUCT → ALTERNATIVE_APPLIED (matrix | user exclusion), ... — every product the source signals that the gate blocks, the picked design's or not (on Automation Suite older than 2.2510.2 the line always names Maestro — Flow, BPMN and Case — with the alternative the design applies, even when no Maestro project was ever a candidate) | none>
**Need profile:** <ONE_LINE_CORE_NEED_AND_TARGET_KPI — from design-guide.md Step 7>
**Reasoning:**
- <NEED_FACTOR — determinism / input structure / integration surface / coordination shape / volume / risk / trigger> → <PRODUCT>
- ...
**Alternatives considered:**
- <REJECTED_OPTION> — rejected because <REASON>
- ...

## Project List
<UNIFIED_PROJECT_LIST_FROM_LEVEL_2.5_PART_B — include Product, Sub-type, Role, Framework, Input/Output Queue columns>

## Queue Architecture (RPA Master Project rows only)
<QUEUE_TABLE_OR_N/A>
**Boundaries named:** <BOUNDARY_PER_SPLIT_PER_RPA_PROCESS_PROJECT_OR_N/A>
```

**`Blocked by platform:` names every gated product the source signals**, by its matrix name — not only the one the design would have picked. A PDD with a dashboard, an approval orchestration, and an AS 2024.10 constraint lists Coded Apps AND Maestro (Flow / BPMN), each with its alternative. Dropping a blocked product from this line hides the gate outcome; `none` only when no signaled product is blocked.
<!--skill-flavor:scope-check-fails:start-->
`node "<SKILL_DIR>/scripts/scope-check.mjs" "<SDD_PATH>"` fails an SDD on Automation Suite older than 2.2510.2 whose line does not name Maestro.
<!--skill-flavor:scope-check-fails:end-->

**Durable home.** This block is conversation output at the Phase 1 checkpoint, but the `## Recommended Scope` lines (`Recommendation:`, `Delivery model:`, `Blocked by platform:`, `Need profile:`) must also survive into the SDD, in BOTH execution modes, as §2 Design Decisions' `### Recommended Scope` ([sdd-writing-guide.md](sdd-writing-guide.md) Step 4 item 3). Autonomous mode skips the checkpoint presentation, so the SDD copy is the only durable record of the Constraint Gate outcome.

### Confirmation question

Right after emitting the summary, confirm the scope via a structured question. **The recommended option is always item 1.**

> I recommend the following scope for this SDD. Which should I use?
>
> 1. **<RECOMMENDED_SCOPE>** *(recommended)* — <ONE_LINE_REASON>
> 2. **<STRONGEST_SINGLE_PRODUCT_ALTERNATIVE>** — <ONE_LINE_REASON_OR_TRADEOFF>
> 3. **<SECOND_SINGLE_PRODUCT_ALTERNATIVE_OR_OMIT_IF_NONE>** — <ONE_LINE_REASON>
> 4. **Solution (customize)** — I will ask you to check every product the Solution should include

When the recommendation is already a Solution, still include **Solution (customize)** as an option so the user can adjust the composition. When the recommendation is a single product, **Solution (customize)** lets the user upgrade to a multi-project design.

### Customize branch

If the user picks **Solution (customize)**:

1. Run Level 1.75 Pass A (paired multi-select) — pre-check the recommended products from the default composition (or from the signals if the default was single-product).
2. Run Level 1.75 Pass B — resolve quantities per product.
3. Run Level 1.75 Pass C — sub-type per RPA project.
4. Run Level 2.5 to produce the unified project list.
5. Re-emit the summary block with the customized project list, then re-run the confirmation question. The customized composition replaces option 1 (still marked *recommended*) so the user can confirm or customize again, within the revision cap of [SKILL.md § Prompt Budget](../../SKILL.md#prompt-budget) — after that, proceed with the latest composition and tag disagreements as `[SME REVIEW]`.

### If the user disagrees with a single-product recommendation

Re-run Level 1 (and Level 1.5 if the chosen fallback is RPA) with the user's preference as the forced primary, then re-present.
