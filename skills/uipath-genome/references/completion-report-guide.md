# Completion Report Guide — the hand-off

Step 3.3 of [execution-guide.md](execution-guide.md). Bare step and section numbers below (§ 2.2, § 3.1, § 3.5) are that guide's.

The hand-off, for the engineer who maintains and deploys the build, is one folder, `<slug>-handoff/`, beside the solution or project folder (where the Location answer put it), named with the solution's or project's slug ([genome-reading-guide.md § File Naming and Location](genome-reading-guide.md)) — never inside a project, whose package would ship it, nor inside the solution folder. The genome gets its Status (`Built`, `Deployed`, `Lists`) and its Record of the Build, each step with the file it stands in, what was checked and the verdict of each acceptance criterion by its number, a process genome's own file for the whole; a line of it the build had to build otherwise is corrected where it stands, a rule, an outcome or a recipient only on the user's yes. The genome, the built solution or project and this folder are what travels; the working folder (`migration/` in a migration) stays with the build.

What the folder holds follows the kind of build ([SKILL.md § Setup](../SKILL.md), Build mode; a reused project or a library updated in place is a build into an existing project), each file written when its condition holds. A request or the preferences file may add the correspondence tables, and any file whose condition would otherwise put its content in the README; the build asks nothing about what the folder holds:

| File | Holds | Written |
|---|---|---|
| `README.md` | the completion report, below, and the index of the folder | its Configuration answers once they exist ([configuration-questions-guide.md](configuration-questions-guide.md) rule 4), the rest last |
| `open-items.md`, `open-items/<project-slug>.md` | what the target environment needs before the first run, with the records to load beside them | at the end, when the environment needs setup ([open-items-guide.md](open-items-guide.md)) |
| `applications/<application-slug>.md` | how each application is driven: windows and titles, input method, structures, selector verdicts | when a reachable application is explored ([live-migration-guide.md § Exploring](live-migration-guide.md)) |
| `parity/<TestCase>.md`, `checkpoints/<component>.md` | which assertion stands for each source checkpoint | with each test component ([test-execution-guide.md § Result parity](test-execution-guide.md)) |
| `refactor-plan.md` | a refactor's decisions, differences from the source, kept outputs and what is not proven until it runs | once the refactor questions are answered ([refactor-guide.md § Refactor plan](refactor-guide.md)) |
| `live-checks/<project-slug>.md` | what only the live application can settle, by screen | a build whose UI targets are migrated from a source ([ui-target-migration-guide.md § Verifying targets](ui-target-migration-guide.md) names which), with each target; in another build, when more than five live checks are owed (an authored genome's placeholders, a change's changed UI steps), which the README's Expected failures holds otherwise |
| `reports/<project-slug>.md` | what each step's source defects became, and what the cleanup sweep removed and added | in a migration, at each group's end (§ 2.2 step 4) and after the cleanup sweep (§ 3.2a); in a refactor, after the cleanup sweep |
| `integration-check.md` | the integration review of the projects against each other: each finding with the projects and files it spans, its severity and what became of it | when there are more than five findings; otherwise they are in the README, under Decisions when fixed and Expected failures when unresolved; the README's Status counts them either way (§ 3.5) |
| `correspondence/<component>.md` | where the rebuild departs from the source's names and shape, and why | when the request or the preferences file asks for it ([source-migration-guide.md § What the executor records](source-migration-guide.md)) |

What differs by kind in the README and the open items: a build into an existing project adds the README's Changes to existing projects; a refactor its Refactor status line and the open items' Cutover ([refactor-guide.md § Done](refactor-guide.md)); a change build scopes the README to the change — the answers it asked, the verdicts of the criteria its row names, the Changes to existing projects with the version it packs under — and its open items upgrade the deployed automation and retire what it withdraws ([existing-project-guide.md § A change build](existing-project-guide.md)).

The README is the completion report, written for a reader with this folder and the build but no working folder: in full sentences, with steps and components by the names the genome gives them ([configuration-questions-guide.md](configuration-questions-guide.md) rule 2b), source objects by the names their author wrote, and each decision with its reason, never by a ruling, part or finding number. It states each fact once: the tables stay in their files, and the README counts and links them. The final message to the user is the README's Status section and its path, followed by the deploy question when the build asks one ([execution-guide.md § 3.6](execution-guide.md)). A change to the build after the hand-off is written re-checks every file of the hand-off against the built projects before the build is delivered again: its steps and instructions as well as its tables and counts.

````markdown
# <Solution or project>: hand-off

<What the automation does, in two sentences from the genome's Overview; what was built, from which genome and, in a migration, from which source export.>

| | |
|---|---|
| Genome | `<path to the genome file>` (<component | process>) |
| Built | `<path to the solution or project folder>`: <projects, each with its type>; <n> files |
| Source export | `<path>` (<identity>) | none — live capture or placeholders |
| Built with | <skills, and the mandatory reads each performed> |
| Run it | `<the owning skill's run command for each entry point>`, and each coded app's local address |

## Status
- Acceptance criteria: <n>/<total> met (§ Acceptance criteria).
<!--skill-flavor:report-gate:start-->
- Gate: validate + build per project (errors / warnings), libraries packed to <feed>, solution pack dry run <verdict>; runs performed or "compile only — no reachable application"
<!--skill-flavor:report-gate:end-->
- UI targets: <screens>/<elements> (<high/medium/low>), <created>/<reused>/<parametrised>; <n> verified, <n> shape-verified on <instance>, <n> offline-unverified; <n> live checks open (`live-checks/`, or Expected failures); <n> placeholders.
- Tests: per test case, `Checkpoints: <source> / <asserted> / <not asserted: reasons> / <added>` (`parity/`).
- Test data: <n> seed records, <variation files> filled from source rows, <n> credential assets declared | none.
- Platform resources: <n> created in <the folder `<folder>` | the tenant> of `<tenant>` — <each by kind and name, an entity with whether its seed records are loaded>; <n> waiting on the user (a connection's sign-in, a credential or Secret asset) | none created — every one is an open item.
- Data model reads: per component, each step's accesses, each with its pattern and the way it reads by (<recommended | another: why | none: unserved | none: a write, read from the entries>), each departure an owning skill reported, with why, each read no pattern matched, with its step and objects, for a `uipath-planner` edit of the Data model use table, and each read by a link the pattern's message names as not followed, as a read the table cannot express ([data-model-objects-guide.md](data-model-objects-guide.md) rule 6) | no Data model use table — each group read the `owner` and `reused` entries | no access contract.
- Runs locally: <per entry point and coded app: runs now, on the resources created | a coded app on sample data, until <what real data needs: an external application, a deploy, the entity's records> | needs first: <what, and the open-items step that provides it>>.
- Refactor: <the line of refactor-guide.md § Done> | not a refactor.
- Integration: <n> findings, <n> fixed, <n> unresolved (`integration-check.md`, or Decisions and Expected failures) | one project.
- Before the first run: <n> setup steps (`open-items.md`).
- Deployed: <version> into the folder `<folder>` of `<tenant>`; <each process and its folder, each app's address>; <n> steps left to a person | not deployed — `open-items.md` deploys it in any tenant.

## Next steps
1. Set up the target environment: `open-items.md`, in order.
2. Check the UI targets on the live application and heal what fails: `live-checks/`, or the Expected failures below, the read-only rows first, then the `run` rows on a test instance.
3. Expect the failures below on the first live run.

## Configuration answers
| Question | Answer |
|---|---|
| <the question in plain words> | <the answer>, with its source's label where the user did not give it in a batch: "(from the SDD)", "(from the request)" or "(from the refactor answers)" where the genome records it as decided, "(from the answers file)" where a file of answers gave it, "(from the build request)" where this build's request gave it, "(SDD default)" where the user's choice of the SDD's defaults gave it, "(source)" where the source's values answered it, "(default)" where no one answered |

## Acceptance criteria
| # | Criterion | Verdict | Where, or what is missing |
|---|---|---|---|

In a change build the table holds the criteria § 3.1 verifies, and one line below it names the others as the deployed build's, not checked again.

## Decisions
1. <What was decided>: <why>; <what it changed in the build>.

## Differences from the genome
| Step | Genome says | Build does | Why |
|---|---|---|---|

## Changes to existing projects
| Project | Workflow, argument or dependency | Change | Why |
|---|---|---|---|

## Rulings still owed
- <The question the user has not answered>: <the default in place>; <what changes if the answer differs>.

## Expected failures on a live run
- <Step or criterion>: <what fails, and why>.

## Data the build's runs changed
- <System or store>: <what changed>; <how to undo it>.

## Files
| File | What it holds |
|---|---|
````

What each section holds:

1. **Decisions:** every choice the build made that the genome leaves open — the split per flow (in the line [transactional-execution-guide.md § Projects from the split answers](transactional-execution-guide.md) gives), the libraries folded into a project, the lead agent's rulings, the user's rulings on source defects, the guards on settings ([configuration-questions-guide.md](configuration-questions-guide.md) rule 8) and the analyzer errors accepted. Each departure from the source with no node to carry its annotation — a step, a dependency or a source workaround dropped, libraries merged — is one line with its reason here. A ruling that changes what the genome says is offered as a genome edit.
2. **Differences from the genome:** where the build does other than the genome says, with why:
   - the genome deviations the groups reported and the gaps preflight discovery found (§ 1.2 step 9), each with what the build followed ([source-migration-guide.md § Migration preflight](source-migration-guide.md) step 4), each for a `uipath-planner` edit;
   - each item of the SDD or the readiness file marked `Not applied:`, with its reason;
   - each answer that departs from what the genome states ([configuration-questions-guide.md](configuration-questions-guide.md) rule 4b), which stays the build's and is no edit.
2a. **Changes to existing projects:** every difference between each project the build reused and its copy from before the first change ([existing-project-guide.md](existing-project-guide.md)) — a workflow added, rewritten or removed, an argument added, removed, renamed or retyped, a dependency, the version it packs under — with why; a change to a library's public workflow or its arguments is marked breaking for the consumers outside this build.
3. **Expected failures on a live run:** the criteria Met (static) that the source's own data or defect fails on a live run (§ 3.1); what the design as decided lets happen that whoever runs it would take for a fault, each with when it happens (a mail, record or task made a second time by a rerun or by a run that starts beside an open one, an item left out for good); the placeholder targets; and, as not built, each step waiting for an answer that decides a business outcome ([execution-guide.md § 2.2](execution-guide.md)), with its question and who answers it, and the objects of the Source Map's `Not covered` row — building them is a `uipath-planner` edit (re-extraction), then a new build.
3a. **Rulings still owed:** the questions raised after the configuration answers that the user has not answered, each with the default in place and what changes if the answer differs. None changes a business outcome: a step waiting for such an answer is not built, and section 3 lists it.
4. **Data the build's runs changed:** each change a run made in a target system or a store, with how to undo it; nothing is undone unasked.
5. **Files:** every file of the folder with what it holds, and the working folder that stays with the build.

A section with nothing to hold reads "None.". The final message offers to send the genome edits sections 1–3 name to `uipath-planner`; on the user's yes they go as one request headed "Findings from `uipath-genome`", with the genome path and the yes quoted. The report does not claim results match the source; the parity tables make that comparison possible for whoever holds a source result.
