# Build Guide — the `build` verb

`build` turns a genome into the automation it specifies: it asks what nobody has answered yet, builds every component through its owning skill, wires them, checks the result against the genome and, in a rebuild, against its source, and ends with the genome brought to what was built and the hand-off folder. A genome with an `Approved change` row is a **change build**; otherwise one extracted from a UiPath source is a **refactor**, and one extracted from another framework's export a **migration** ([SKILL.md § Setup](../SKILL.md), Build mode). The procedure is [execution-guide.md](execution-guide.md); this guide holds what every build starts from, the verb's rules and its read plan.

## Start

The genome facts of [SKILL.md § Setup](../SKILL.md) decide the rows of § Read Plan below. An extracted genome whose Source Map names no framework opens neither the migration row nor the refactor row until the user's answer names it.

**Nothing is built until these hold:**

- **Nothing in the genome is open** (below), and its Status carries the approval. A person who asks for the build of a genome they hand over has approved it, once nothing in it is open: write that date and role. Otherwise put what is open to the user with what the automation would then do, write the answers in, show what they change, and write `Approved` on the yes. Nobody there to answer → name each question with who answers it, and stop.
- **Every skill Components names is installed** (below).
- **Everything the build needs to know is answered:** what the genome does not say is asked now, from [configuration-questions-guide.md § What a build needs to know](configuration-questions-guide.md). With nobody to ask, a technical choice takes its recommendation ([configuration-questions-guide.md § Autonomous runs](configuration-questions-guide.md)), and nothing is run on a real application, sent to anybody or created in a tenant that the request does not allow.

`prepare` is [prepare-guide.md](prepare-guide.md), for every genome: its readiness file is for people who answer or review before the build.

**A session with less than half its context left** when the build starts (it wrote the genome of a large source, or did other work before) hands the whole build to one agent on its own model, on a host with subagents. One with more room builds itself, also when it wrote the genome: an agent reads everything again. The brief: "Invoke `uipath-genome` with `build \"<GENOME_MD>\"`; you are the session that builds. The user's request: <verbatim>. Their answers so far: <verbatim>. The user answers through me, so the run is attended: where the skill has you ask, end your turn with the question, worded as it says and with its options. You can start no agent: where the skill has one do something, end your turn with its brief, and I start it." The session gives the user what comes back, and the agent their answers. Otherwise who builds is [execution-guide.md § 2.1](execution-guide.md).

**A file without the genome marker** is not a genome: say `uipath-planner` writes genomes, and stop.

**A genome without the Status table** (of one with a `Part of:` line, its process genome) is of an earlier format, and its sections serve as they are. Write the table above its Overview, headed `| Status | |`, with the rows `Written from` and `Approved` ([genome-reading-guide.md § Status and Conditions](genome-reading-guide.md#status-and-conditions)), from what the genome and the user say: a person who hands it over to be built approves it (above), and an `Approved change` row of its Source Map is a change that waits.

**A request to build builds from nothing,** also a genome that was built before: into a folder of its own, taking nothing from the earlier projects. Two things alone go into projects that are there: an `Approved change` row, whose projects the README of the hand-off folder or the Source Map names, and a request that says so. Where the folder it should go to already holds projects and neither holds, ask whether to replace them or to build beside them; with nobody to ask, beside them.

**A Components skill the host lacks** (found when the start row of § Read Plan invokes each named skill), other than a retired name ([genome-reading-guide.md § Components](genome-reading-guide.md)): name the skill and the components that need it, say the build needs it installed, and stop.

**A question is open in the genome.** The build starts on a genome with no open entry in its Open Decisions, in a change build, a refactor and an autonomous run too: a robot built on a default nobody confirmed does the wrong thing with real records. This lists what is open in a genome and its component genomes: every open entry but the two kinds the build settles itself, an SDD Build Assumption and a reading checked against the application ([execution-guide.md § 2.2](execution-guide.md) item 10), and every constant with no default:

```bash
grep -niE '^[0-9]+\. .*\((((business outcome|run behaviour|reading|material); answered by: )|constant; default: *([`*"]*none([^a-z]|$)|([^();]|\([^()]*\))*(not in the export|, *[`*"]*none[`*"]* +for([^a-z]|$))))' <GENOME_MD> <COMPONENT_GENOMES> | grep -viE '\(constant; .*, given [0-9]{4}-[0-9]{2}-[0-9]{2} by |SDD Build Assumption A|\(reading; .*; checked against the application\)'
```

- **Someone answers in this session:** ask every one before anything else — [configuration-questions-guide.md § Open decisions](configuration-questions-guide.md).
- **Nobody can reply in this session, or an answer sits with someone else:** name each question with who answers it, and stop. The genome holds the questions; a readiness file is written when somebody asks to prepare the build. No waiver, default or deadline lets the build past one.
- **An answer given could not be written into the genome:** an entry whose item is marked `Not applied:` stops the build with that reason, and is not asked again unchanged. In a genome the request keeps read-only, or where `uipath-planner` is not installed, an entry counts as answered once this session or a file of answers holds the settling answer of the role it names.

**A component genome the Components table links is missing on disk:** ask the user for its path — the one question about the source the build asks. When the user supplies none, report the missing path as an edit for `uipath-planner`, and stop.

## Verb Rules

These add to the Critical Rules in [SKILL.md](../SKILL.md); each names its subject and the guide that states it in full. What a migration, a flow of items or a UI build adds comes from the guides § Read Plan opens for it.

- **The questions are never skipped** — waived only by the user, in the build request or by an answer (an unattended run) — and no waiver covers an open decision of the genome (§ Start): [configuration-questions-guide.md](configuration-questions-guide.md). An SDD's `Execution autonomy` waives none, and neither does a long silence.
- **What the genome records as decided is answered, not asked:** the division of a flow (`Decided:` lines), the kind of project, package pins, the refactor's answers — [configuration-questions-guide.md § Decided values](configuration-questions-guide.md).
- **Build through the owning skill, verifiably,** never by writing a project outside its journey; workflows are authored as files, never generated — [execution-guide.md § 2.2](execution-guide.md).
- **A genome extracted from a UiPath source builds as a refactor,** and so does a migration whose request asks for one — [refactor-guide.md](refactor-guide.md). **A change build is no refactor:** its row builds the change into the projects that are there — [existing-project-guide.md § A change build](existing-project-guide.md).
- **Nothing reaches a tenant that no answer allowed:** the Platform resources answer allows the resources the automation uses, and an unattended run creates them only when its request allows writes to the tenant. A deploy, the triggers it creates and the target environment's setup follow only the user's answer once the hand-off is written, and are steps of the setup list otherwise; a build that replaces a running automation ends that list with the cutover — [deploy-guide.md](deploy-guide.md); [open-items-guide.md](open-items-guide.md); [refactor-guide.md § Done](refactor-guide.md).

## Read Plan

**How a read is done.** A file named alone is read whole, never grepped or skimmed. `guide.md § Section` is that section in full, opened by its heading. A file read by sections is never opened whole. It is read in two steps: Grep `^## ` (or `^### `) on it with line numbers, then Read only the sections whose heading names a condition that holds or that the work in hand needs, each from its heading line to the next heading's — [configuration-questions-guide.md](configuration-questions-guide.md), [open-items-guide.md](open-items-guide.md), [test-execution-guide.md](test-execution-guide.md), [composite-interactions-guide.md](composite-interactions-guide.md) § Patterns, a framework's source guide ([source-frameworks-guide.md](source-frameworks-guide.md) item 3), and its selectors guide's per-technology tables, read for the technologies the source recorded with the rules around them whole. A guide no row reaches stays closed. Every turn resends the whole context, so each phase reads only what its rows name for the conditions that hold.

**Who:** *session* is the one that talks with the user; *builder* is whoever builds, this session or an agent, which gets the rows that hold in its brief ([builders-guide.md](builders-guide.md)).

| Phase | Who | Condition | Read |
|---|---|---|---|
| start | session | — | [execution-guide.md](execution-guide.md); [configuration-questions-guide.md](configuration-questions-guide.md), by sections; each skill Components names, invoked once for what it offers — its SKILL.md only |
| start | session | designed genome, or a `Preferences:` line | [genome-reading-guide.md § Design Links](genome-reading-guide.md), and the files it names |
| start | session | a flow of items, unless the genome answers every split question of it | [transactional-execution-guide.md](transactional-execution-guide.md) § Shape Rules — its § Every flow and each rule heading whose condition holds — and § Split questions; a flow with one side outside the genome (its `Split options:` line reads `none`) reads § Rule 6 and § Split questions only |
| start | session | migration | [source-frameworks-guide.md](source-frameworks-guide.md) whole, which names the pack's reads; [source-migration-guide.md § Source steps that are not UI actions](source-migration-guide.md) and § Migration preflight |
| start | session | refactor, or the request asks for one | [refactor-guide.md](refactor-guide.md) whole |
| start | session | change build | [existing-project-guide.md](existing-project-guide.md) and the refactor guide section it names, never the rest of that guide |
| start | session | a Components row names a retired skill, or a skill in its Notes | [genome-reading-guide.md § Components](genome-reading-guide.md), before the skills are invoked |
| build | session | the work passes what this session holds ([execution-guide.md § 2.1](execution-guide.md)); in a rebuild, before the comparison (§ 3.2) | [builders-guide.md](builders-guide.md) |
| build | builder | — | [genome-reading-guide.md](genome-reading-guide.md) § Workflow, § Interface and § Acceptance Criteria |
| build | builder | refactor | [refactor-guide.md](refactor-guide.md) § The contract, § Characterization, before the first step's logic, and § Run modes where an answer asks for them; [source-migration-guide.md § Test Data](source-migration-guide.md) where the source holds test data |
| build | builder | the first file of a kind: XAML workflow, coded file, UI activity, test case | the owning skill's mandatory reads for that kind, before that file |
| build | builder | process genome; a Components row opens `Retired:` or `Folded into` | [process-build-guide.md](process-build-guide.md), before the first project |
| build | builder | a library component, or a library several projects share | [library-build-guide.md](library-build-guide.md), before the first project |
| build | builder | a reused location, a library updated in place, a change build | [existing-project-guide.md](existing-project-guide.md), before the project first changes |
| build | builder | a flow of items | [transactional-execution-guide.md](transactional-execution-guide.md) § Projects from the split answers and § Groups and surfaces, before the first project; § Shape Rules too, when the questions did not read them |
| build | session | an answer allows resources in the tenant; a coded app | [platform-resources-guide.md](platform-resources-guide.md) § Creating the resources, before the first workflow that uses one; § A coded app's local run, for the builder too |
| build | builder | credential or Secret assets; a Decision Capture block or a skill in a component's Notes | [genome-reading-guide.md](genome-reading-guide.md) § Platform Dependencies; § Components |
| build | builder | Platform Dependencies hold a Data model objects table; with an `Ontology:` line | [data-model-objects-guide.md § Every table](data-model-objects-guide.md#every-table); [§ With an `Ontology:` line](data-model-objects-guide.md#with-an-ontology-line) too, whose data model `uipath-ontology` realizes before what builds on the entities |
| build | builder | extracted | [genome-reading-guide.md](genome-reading-guide.md) § Source Map, § Source values and § Source Defects; [source-migration-guide.md § Credentials](source-migration-guide.md); the sections of the pack's source guide [builders-guide.md](builders-guide.md) lists in the brief |
| build | builder | UI activities | [ui-verification-guide.md](ui-verification-guide.md); [composite-interactions-guide.md](composite-interactions-guide.md) § Rules, § Derived elements, § Actions without a control and the § Patterns entries the steps classify as; before the first file with one |
| build | builder | UI targets recorded in a source | [ui-target-migration-guide.md](ui-target-migration-guide.md), [selector-translation-guide.md](selector-translation-guide.md), the guide of each technology it names, [offline-definition-workarounds-guide.md](offline-definition-workarounds-guide.md), the pack's selectors guide as the brief lists it, before the first file with such a target |
| build | builder | test components | [test-execution-guide.md](test-execution-guide.md), by sections |
| build | builder | a REFramework consumer project | [reframework-build-guide.md](reframework-build-guide.md), before its first file |
| build | builder | the application is in reach | [live-application-guide.md](live-application-guide.md), before the first UI activity; with recorded targets also [live-migration-guide.md](live-migration-guide.md) |
| build | builder | a doc or tool [package-doc-errata-guide.md](package-doc-errata-guide.md) corrects | that doc's row with the doc; the § Tools rows for the tools in use |
| check | whoever tries it | an answer names a system to stand in for | [stand-ins-guide.md](stand-ins-guide.md) |
| end | session | — | [handoff-guide.md](handoff-guide.md); [deploy-guide.md](deploy-guide.md) |
| end | session | the target environment needs setup | [open-items-guide.md](open-items-guide.md), by sections |

Each phase's reads, but those timed below, go out in at most three turns, never file by file as each names the next: turn 1, every whole read, every named section and the heading list of every file read by sections; turn 2, the sections chosen from those lists and the owning skill's discovery for the activity kinds in play; turn 3, only what turn 2 routed to.

The owning skill's mandatory reads, and the rows above that name a moment, are timed, not skipped: each is made when the build first authors what it governs, and the reads every file needs, at the start of the build phase. A read made before its moment is carried through every file that does not need it, and is the first a compaction takes. A read that skill mandates is performed even when no plan names it, a read that misses (a wrong path) is retried the next turn, and neither is dropped to stay within three turns.
