<!--skill-flavor:plan-job:start-->
| `decompose` | A request spanning separate buildable projects, with no SDD | A dated plan; reviewed through plan mode, the host derives the live task list from it | [decompose-guide.md](references/decompose/decompose-guide.md) |
<!--skill-flavor:plan-job:end-->

<!--skill-flavor:check-verb-row:start-->
| `check` | A `*-genome.md` to check or validate | A note that the strict check does not run in Studio Web; the genome unchanged | § Check |
<!--skill-flavor:check-verb-row:end-->

<!--skill-flavor:plan-design-only-outputs:start-->
and the host plan authored in plan mode when a plan is reviewed;
<!--skill-flavor:plan-design-only-outputs:end-->

<!--skill-flavor:plan-and-tasks-format-row:start-->
| `decompose`: format | [plan-and-tasks-format.md](references/shared/plan-and-tasks-format.md) — header schema, task row schema, identity tuple, status states, regenerate-with-preservation algorithm, plan-mode mapping, anti-hallucination rule, quality rules |
<!--skill-flavor:plan-and-tasks-format-row:end-->

<!--skill-flavor:host-tools-task-list:start-->
Studio Web has no task tools, so create no tasks: the host derives the task list from the approved plan, and the plan file records progress;
<!--skill-flavor:host-tools-task-list:end-->

<!--skill-flavor:sdd-check-rule:start-->
10. **No turn ends on an SDD that § Check has not covered.** Every SDD file `design` writes or changes, a `*.draft.md` included, gets its § Check before the turn ends — also when the request says not to validate or polish it: those words set how much detail the blocks carry, never whether the template's mechanical rules hold.
<!--skill-flavor:sdd-check-rule:end-->

<!--skill-flavor:sdd-check-commands:start-->
SDD — the check scripts do not run in Studio Web: the shell's `node` cannot open this skill's `scripts/` files, so never call them. Do each check that applies by reading every SDD file written or changed, and repair what differs:

- **Scope check** (every SDD) — when `**Delivery model:**` is Automation Suite older than 2.2510.2, the `**Blocked by platform:**` line names Maestro; a `## Recommended Scope` block has its `**Need profile:**` line; an RPA SDD (one with a `Master Project Architecture` or `Implementation Mode` section) has §11's `### Project Mode Decision` table with the Attendance, Initiation, Framework and Packaging columns.
- **Case SDD check** (a Case Management SDD only) — a final SDD holds what [case-sdd-template.md](assets/templates/case-sdd-template.md) defines: the first line `# SDD — <Case Name>`, the Table of Contents and every Section 1–4 heading; in every stage block `**Type:**`, `**Design Rationale:**`, `#### Stage Entry Conditions`, `#### Stage Exit Conditions` and `#### Tasks`; in every task block `**Type:**`, `**Activation Mode:**`, `**Design Rationale:**`, `**Entry Condition:**`, `**Task envelope**` and its type's detail block; every `**Type:**` as `Stage` or one of the template's task types, written bare, and every `**Stage Kind:**` as primary or secondary; no `:` in a stage, task or SLA title; every SLA and SLA Response Map row by the template's cell rules, each start-task or enter-stage row with its `sla-status-change(...)` entry row and each such entry row with its map row; every Personas row with the template's six cells, Scope and permission keys; a task that has a Persona names it in `**Recipient:**`, and an action task's `**HITL Implementation:**` is `Action App: <its own name>`; one Activation Mode per task, the same in its Tasks table row and its block; every `=vars.<name>` declared in Case Variables and given a value by a trigger, a default or a task output; only the entry and exit rules that are legal for their gate; an `**Interrupting:**` line under every secondary stage; a `required-stages-completed` row in § Case Exit Conditions. A Case Management `*.draft.md` takes the draft checks that [sdd-writing-guide.md](references/design/sdd-writing-guide.md) Step 0 lists (*A lighter request keeps the template's shape*).
- **Draft parity check** (a Case Management draft made final) — the final keeps the draft's first-line form, its stages in order with their kinds, the tasks in order under each stage, the Case Variables rows and every `=js:` expression verbatim; every comparator + amount of the draft is a `=js:` cell that holds the numeral written out, and one on a line that names a persona is an expression that picks between two different roles; every Tasks table row has its header's cell count; a `**Recipient:** Role:<X>` names its task's Persona.

Where a guide waits for a check to print `OK`, this reading is the check; where it asks to quote that line, write `checked by reading`.
<!--skill-flavor:sdd-check-commands:end-->

<!--skill-flavor:genome-check-commands:start-->
Genome — the strict check script does not run in Studio Web, for the same reason: never call it.

- **`check`** says that the strict check does not run in Studio Web; it changes nothing.
- **`author`, `extract` and `edit`** review every genome they wrote or changed against [genome-format-guide.md § Writing Rules](references/shared/genome-format-guide.md), fix what breaks a rule, and say in the closing summary that the strict check did not run.

Where a guide waits for the strict check to run or pass, this review is that check: the genome passes when the review leaves no broken rule. A `FAIL` that a guide names is a rule the review found broken.
<!--skill-flavor:genome-check-commands:end-->
