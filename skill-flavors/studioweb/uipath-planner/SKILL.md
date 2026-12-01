<!--skill-flavor:plan-job:start-->
| `decompose` | A request spanning separate buildable projects, with no SDD | A dated plan; reviewed through plan mode, the host derives the live task list from it | [decompose-guide.md](references/decompose/decompose-guide.md) |
<!--skill-flavor:plan-job:end-->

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

- **Scope check** (every SDD) — the `## Recommended Scope` block carries its `Blocked by platform:` line, which names Maestro on Automation Suite older than 2.2510.2, and its `Need profile:` line; an RPA SDD's §11 carries its `### Project Mode Decision` table.
- **Case SDD check** (a Case Management SDD only) — a final SDD has every heading and marker that [case-sdd-template.md](assets/templates/case-sdd-template.md) gives its stage and task blocks, and every `**Type:**` is `Stage` or one of the template's task types. A Case Management `*.draft.md` takes the draft checks that [sdd-writing-guide.md](references/design/sdd-writing-guide.md) Step 0 lists (*A lighter request keeps the template's shape*).
- **Draft parity check** (a Case Management draft made final) — the final keeps the draft's stages in order with their kinds, the tasks under each stage, the Case Variables rows and every `=js:` expression.

Where a guide waits for a check to print `OK`, this reading is the check; where it asks to quote that line, write `checked by reading`.
<!--skill-flavor:sdd-check-commands:end-->

<!--skill-flavor:genome-check-commands:start-->
Genome — the strict check script does not run in Studio Web, for the same reason: never call it.

- **`check`** says that the strict check does not run in Studio Web; it changes nothing.
- **`author`, `extract` and `edit`** review every genome they wrote or changed against [genome-format-guide.md § Writing Rules](references/shared/genome-format-guide.md), fix what breaks a rule, and say in the closing summary that the strict check did not run.
<!--skill-flavor:genome-check-commands:end-->
