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
| `decompose`: format | [plan-and-tasks-format-guide.md](references/decompose/plan-and-tasks-format-guide.md) — header schema, task row schema, identity tuple, status states, regenerate-with-preservation algorithm, plan-mode mapping, anti-hallucination rule, quality rules |
<!--skill-flavor:plan-and-tasks-format-row:end-->

<!--skill-flavor:host-tools-task-list:start-->
Studio Web has no task tools, so create no tasks: the host derives the task list from the approved plan, and the plan file records progress;
<!--skill-flavor:host-tools-task-list:end-->
<!--skill-flavor:client-word-row:start-->
| `design`: client Word SDD, on request | Not available in Studio Web — the markdown SDD is the deliverable |
<!--skill-flavor:client-word-row:end-->

<!--skill-flavor:sdd-check-rule:start-->
10. **No turn ends on an SDD that § Check has not covered.** Every SDD file `design` writes or changes, a `*.draft.md` included, gets its § Check before the turn ends — also when the request says not to validate or polish it: those words set how much detail the blocks carry, never whether the template's mechanical rules hold.
<!--skill-flavor:sdd-check-rule:end-->

<!--skill-flavor:sdd-check-commands:start-->
SDD — the check scripts do not run in Studio Web: the shell's `node` cannot open this skill's `scripts/` files, so never call them. Do each check that applies by reading every SDD file written or changed, and repair what differs:

- **Scope check** (every SDD) — when `**Delivery model:**` is Automation Suite older than 2.2510.2, the `**Blocked by platform:**` line names Maestro; a Recommended Scope block has its `**Need profile:**` line; an RPA SDD (one with a `Master Project Architecture` section) has, under §11's Project Structure, the heading `#### Project Mode Decision`, and the first table under it has the Attendance, Initiation and Framework columns.
- **Business rules coverage check** (every SDD designed from a source) — some SDD file of the design has a Business Rules section; every rule ID the source defines is on an SDD line, outside Action Required, that carries the rule beside its ID; every rule ID that only the SDD has carries `[DEFAULT]` or `[SME REVIEW]` on its line. [business-rules-guide.md](references/design/business-rules-guide.md) § 4 gives the steps.
- **Data model listing check** (an SDD whose `### Data model` has an `Ontology:` line) — the table has no Fields or Links column. A solution overview SDD (`Project SDD role` root): under the table, the `| Object | Fields | Links |` listing has one row, once, per class of the schema and no other; each row holds exactly the class's data properties and object properties, each with the type, bounds and target the model gives, written as [sdd-data-model-guide.md](references/design/sdd-data-model-guide.md) rule 7 writes them. Any other SDD: no such listing, and `Fields and links: see the model.` under the table.
- **Data Fabric entities check** (an SDD with a `### Data Fabric entities` section) — a solution overview SDD has no such section. Each entry of its `Objects used:` line names a class of the schema, followed by `(reads)`, `(writes)` or `(reads, writes)`. With no `<MODEL_NAME>-result.json` beside the schema, or one whose `failed` names a step, the section names no entity and holds the line `Entities: written once the entity set is created.`. With one, that line is gone and the `| Entity | Kind | Objects | Fields |` table has one row, once, per created entity that realizes an object of `Objects used:` and no other; each row holds the kind, the objects and exactly the fields the entity set holds, written as [sdd-data-model-guide.md](references/design/sdd-data-model-guide.md) rule 8 writes them.
- **Case SDD check** (a Case Management SDD only) — a final SDD holds what [case-sdd-template.md](assets/templates/case-sdd-template.md) defines, as the template writes it: the first line `# SDD — <Case Name>`, every heading, every marker of each stage and task block, every `**Type:**` and `**Stage Kind:**` literal, and every row of every table. The rules for each are the template's and those of the CONFORMANCE CHECKLIST in [case-sdd-conformance-guide.md](references/design/case-sdd-conformance-guide.md). A Case Management `*.draft.md` takes only the draft checks that [sdd-writing-guide.md](references/design/sdd-writing-guide.md) Step 1 lists (*A lighter request keeps the template's shape*).
- **Draft parity check** (a Case Management draft made final) — the final's first line is `# SDD — <Case Name>`; it keeps the draft's stages in order with their kinds, the tasks in order under each stage, the Case Variables rows and every `=js:` expression verbatim; every comparator + amount of the draft is a `=js:` cell that holds the numeral written out, and one on a line that names a persona is an expression that picks between two different roles, one of them the persona that line names; every Tasks table row has its header's cell count; a `**Recipient:** Role:<X>` names its task's Persona.

PDD written from a genome — the reading [pdd-from-genome-guide.md](references/shared/pdd-from-genome-guide.md) § Write the PDD item 4 gives.

Where a guide waits for a check to print `OK`, this reading is the check; where it says to repair a `FAIL:` line and run the check again, repair what differs and read again; where it asks to quote that line, write `checked by reading`.
<!--skill-flavor:sdd-check-commands:end-->

<!--skill-flavor:genome-check-commands:start-->
Genome — the strict check script does not run in Studio Web, for the same reason: never call it.

- **`check`** says that the strict check does not run in Studio Web; it changes nothing.
- **`author`, `extract` and `edit`** review every genome they wrote or changed against [genome-format-guide.md § Writing Rules](references/shared/genome-format-guide.md), fix what breaks a rule, and say in the closing summary that the strict check did not run.

Where a guide waits for the strict check to run or pass, this review is that check: the genome passes when the review leaves no broken rule. A `FAIL` left that a guide names is a broken rule the review could not fix.
<!--skill-flavor:genome-check-commands:end-->
