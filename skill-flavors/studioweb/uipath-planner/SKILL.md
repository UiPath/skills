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
10. **Check every SDD by reading it.** The § Check SDD scripts do not run in Studio Web: the shell's `node` is a QuickJS sandbox that cannot open this skill's `scripts/` files, so never call them. Before the turn ends, read every SDD file `design` writes or changes, a `*.draft.md` included, against its template and repair what differs — also when the request says not to validate or polish it: those words set how much detail the blocks carry, never whether the template's mechanical rules hold.
<!--skill-flavor:sdd-check-rule:end-->

<!--skill-flavor:sdd-check-commands:start-->
SDD — the check scripts do not run in Studio Web (Critical Rule 10): check each SDD file written or changed by reading it against its template.
<!--skill-flavor:sdd-check-commands:end-->

<!--skill-flavor:genome-check-unavailable:start-->
In Studio Web this check does not run: the shell's `node` cannot open this skill's `scripts/` files. Never call it — `check`, `author`, `extract` and `edit` say the check did not run.
<!--skill-flavor:genome-check-unavailable:end-->
