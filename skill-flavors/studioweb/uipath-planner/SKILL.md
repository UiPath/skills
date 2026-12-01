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

- **Scope check** (every SDD) — when `**Delivery model:**` is Automation Suite older than 2.2510.2, the `**Blocked by platform:**` line names Maestro; a `## Recommended Scope` block has its `**Need profile:**` line; an RPA SDD (one with a `Master Project Architecture` or `Implementation Mode` section) has, in §11, the heading `### Project Mode Decision` at that level, and the first table under it has the Attendance, Initiation, Framework and Packaging columns.
- **Case SDD check** (a Case Management SDD only) — a final SDD holds what [case-sdd-template.md](assets/templates/case-sdd-template.md) defines, as the template writes it: the first line `# SDD — <Case Name>`, every heading, every marker of each stage and task block, every `**Type:**` and `**Stage Kind:**` literal, and every row of every table. The rules for each are the template's and those of [case-review-and-conformance-guide.md](references/design/case-review-and-conformance-guide.md) § SDD Conformance Checklist. A Case Management `*.draft.md` takes only the draft checks that [sdd-writing-guide.md](references/design/sdd-writing-guide.md) Step 0 lists (*A lighter request keeps the template's shape*).
- **Draft parity check** (a Case Management draft made final) — the final's first line is `# SDD — <Case Name>`; it keeps the draft's stages in order with their kinds, the tasks in order under each stage, the Case Variables rows and every `=js:` expression verbatim; every comparator + amount of the draft is a `=js:` cell that holds the numeral written out, and one on a line that names a persona is an expression that picks between two different roles, one of them the persona that line names; every Tasks table row has its header's cell count; a `**Recipient:** Role:<X>` names its task's Persona.

Where a guide waits for a check to print `OK`, this reading is the check; where it asks to quote that line, write `checked by reading`.
<!--skill-flavor:sdd-check-commands:end-->

<!--skill-flavor:genome-check-commands:start-->
Genome — the strict check script does not run in Studio Web, for the same reason: never call it.

- **`check`** says that the strict check does not run in Studio Web; it changes nothing.
- **`author`, `extract` and `edit`** review every genome they wrote or changed against [genome-format-guide.md § Writing Rules](references/shared/genome-format-guide.md), fix what breaks a rule, and say in the closing summary that the strict check did not run.

Where a guide waits for the strict check to run or pass, this review is that check: the genome passes when the review leaves no broken rule. A `FAIL` left that a guide names is a broken rule the review could not fix.
<!--skill-flavor:genome-check-commands:end-->
