# Build Guide — the `build` verb

`build` turns a genome into the automation it specifies: it asks what the genome leaves open, builds every component through its owning skill, wires them, gives each acceptance criterion a verdict and completes the genome as the record of what was built. A genome with an `Approved change` row is a **change build**; otherwise one extracted from a UiPath source is a **refactor**, and one extracted from another framework's export a **migration** ([SKILL.md § Setup](../SKILL.md), Build mode). This guide holds what every build starts from and which guide goes on; its read plan and [execution-guide.md](execution-guide.md) are the procedure for a rebuild whose source is larger than one session can read.

## Which Way

| The genome | Guide |
|---|---|
| no source at hand: a new automation, or a rebuild whose export or projects nobody can give any more | [new-automation-build-guide.md](new-automation-build-guide.md) |
| a Source Map, with the source at hand | [rebuild-guide.md](rebuild-guide.md) |
| a Source Map whose source is larger than one session can read: renderings of the reached objects above about 900 KB for a context of 1M tokens, in proportion for a smaller one | § Verb Rules and § Read Plan below, then [execution-guide.md](execution-guide.md). |

The first two guides have a read plan of their own, and nothing below § Start is read for them. A builder reads the process genome with the files of the components it builds. The third way asks the configuration questions in batches, builds in groups with ledgers to resume from, and ends with a report that others can check.

## Start

The genome facts of [SKILL.md § Setup](../SKILL.md) decide the rows of § Read Plan below. An extracted genome whose Source Map names no framework opens neither the migration row nor the refactor row until the user's answer names it.

**Nothing is built until these hold,** whichever way the build goes:

- **Nothing in the genome is open** (below), and its Status carries the approval. A person who asks for the build of a genome they hand over has approved it, once nothing in it is open: write that date and role. Otherwise put what is open to the user with what the automation would then do, write the answers in, show what they change, and write `Approved` on the yes. Nobody there to answer → name each question with who answers it, and stop.
- **Every skill Components names is installed** (below).
- **Everything the build needs to know is answered:** what the genome does not say is asked now, from [configuration-questions-guide.md § One list of what a build needs to know](configuration-questions-guide.md). With nobody to ask, a technical choice takes the owning skill's recommendation, and nothing is run on a real application, sent to anybody or created in a tenant.

`prepare` is [prepare-guide.md](prepare-guide.md), for every genome: its readiness file is for people who answer or review before the build.

**This session builds, and starts no agent to build, as long as it can hold the build beside what it has read:** renderings of about 250 KB, or a new automation of about three projects, for a context of 1M tokens, in proportion for a smaller one or one that is already part full. For more than that an agent builds, on a host with subagents; the first two guides give its brief. Before it starts one, the session tells the user in one line that other agents build it, how many, on which model and why, and goes on. In the third way it is an agent on the session's own model, with this brief: "Invoke `uipath-genome` with `build \"<GENOME_MD>\"`; you are the session that builds. The user's request: <verbatim>. Their answers so far: <verbatim>. The user answers through me, so the run is attended: where the skill has you ask, end your turn with the question, worded as it says and with its options. You can start no agent: where the skill has one do something, end your turn with its brief, and I start it. When the build needs parts, return its estimate and stop." The session gives the user what comes back, word for word, and the agent the answers. A build that needs parts ([execution-guide.md § 2.1](execution-guide.md)) it leads itself.

**A file without the genome marker** is not a genome: say `uipath-planner` writes genomes, and stop.

**A genome without the Status table** (of one with a `Part of:` line, its process genome) is of an earlier format, and its sections serve as they are. Write the table above its Overview, headed `| Status | |`, with the rows `Written from` and `Approved` ([genome-reading-guide.md § Status and Conditions](genome-reading-guide.md#status-and-conditions)), from what the genome and the user say: a person who hands it over to be built approves it (above), and an `Approved change` row of its Source Map is a change that waits.

**A request to build builds from nothing,** also a genome that was built before: into a folder of its own, taking nothing from the earlier projects. Two things alone go into projects that are there: an `Approved change` row, whose projects the README of the hand-off folder or the Source Map names, and a request that says so. Where the folder it should go to already holds projects and neither holds, ask whether to replace them or to build beside them; with nobody to ask, beside them.

**A Components skill the host lacks** (found when the start row of § Read Plan invokes each named skill), other than a retired name ([genome-reading-guide.md § Components](genome-reading-guide.md)): name the skill and the components that need it, say the build needs it installed, and stop.

**A question is open in the genome.** The build starts on a genome with no open entry in its Open Decisions, in a change build, a refactor and an autonomous run too: a robot built on a default nobody confirmed does the wrong thing with real records. This lists what is open in a genome and its component genomes: every open entry but the two kinds the build settles itself, an SDD Build Assumption and a reading checked against the application ([new-automation-build-guide.md § What the build keeps to](new-automation-build-guide.md)), and every constant with no default:

```bash
grep -niE '^[0-9]+\. .*\((((business outcome|run behaviour|reading|material); answered by: )|constant; default: *([`*"]*none([^a-z]|$)|([^();]|\([^()]*\))*(not in the export|, *[`*"]*none[`*"]* +for([^a-z]|$))))' <GENOME_MD> <COMPONENT_GENOMES> | grep -viE '\(constant; .*, given [0-9]{4}-[0-9]{2}-[0-9]{2} by |SDD Build Assumption A|\(reading; .*; checked against the application\)'
```

- **Someone answers in this session:** ask every one before anything else — [configuration-questions-guide.md § Open decisions](configuration-questions-guide.md).
- **Nobody can reply in this session, or an answer sits with someone else:** name each question with who answers it, and stop. The genome holds the questions; a readiness file is written when somebody asks to prepare the build, and in the third way. No waiver, default or deadline lets the build past one.
- **An answer given could not be written into the genome:** an entry whose item is marked `Not applied:` stops the build with that reason, and is not asked again unchanged. In a genome the request keeps read-only, or where `uipath-planner` is not installed, an entry counts as answered once this session or a file of answers holds the settling answer of the role it names.

**A component genome the Components table links is missing on disk:** ask the user for its path — the one question about the source the build asks. When the user supplies none, report the missing path as an edit for `uipath-planner`, and stop.

## Verb Rules

These add to the Critical Rules in [SKILL.md](../SKILL.md); each names its subject and the guide that states it in full. What a migration, a transactional genome or a UI build adds comes from the guides § Read Plan opens for it.

- **The configuration questions are never skipped** — waived only by the user: in the build request, or by the answer [configuration-questions-guide.md](configuration-questions-guide.md) rule 3 asks for (autonomous runs) — and no waiver covers an open decision of the genome (§ Start). The build then runs without pausing to the end of [execution-guide.md](execution-guide.md)'s Done when list. A spec fix: [SKILL.md](../SKILL.md) Critical Rule 2.
- **What the genome records as decided is answered, not asked**: a designed genome's split and queue design (`Decided:` lines), implementation mode, package pins and refactor answers, each recorded under its source's label — [configuration-questions-guide.md](configuration-questions-guide.md) rule 5 and § Decided values.
- **Build through the owning skill, verifiably**, never by writing a project outside its journey: its mandatory reads, and for every activity kind the default XAML and the package's per-activity doc before the first file using it is written; workflows authored as files, never generated — [execution-guide.md § 2.2](execution-guide.md).
- **A genome extracted from a UiPath source builds as a refactor**, and so does a migration whose request asks for one — [refactor-guide.md](refactor-guide.md). **A change genome is no refactor**: its `Approved change` row builds the change into the deployed projects — [existing-project-guide.md § A change build](existing-project-guide.md).
- **Nothing reaches a tenant that no answer allowed**: the Platform resources answer allows the resources the automation uses, and an autonomous run creates them only when its request allows writes to the tenant; a deploy, the triggers it creates and the target environment's setup follow only the user's answer once the hand-off is written, never a default, and stay open items otherwise; a build that replaces a running automation ends its open items with the cutover — [configuration-questions-guide.md](configuration-questions-guide.md); [execution-guide.md § 3.6](execution-guide.md); [open-items-guide.md](open-items-guide.md); [refactor-guide.md § Done](refactor-guide.md).

## Read Plan

**How a read is done.** A file named alone is read whole, never grepped or skimmed. `guide.md § Section` is that section in full, opened by its heading. A file read by sections is read in two steps: Grep `^## ` (or `^### `) on it with line numbers, then Read only the sections whose heading names a condition that holds or that the work in hand needs, each from its heading line to the next heading's (Read with offset and limit) — [configuration-questions-guide.md](configuration-questions-guide.md), [open-items-guide.md](open-items-guide.md), [test-execution-guide.md](test-execution-guide.md), [composite-interactions-guide.md](composite-interactions-guide.md) § Patterns, and a framework selectors guide's per-technology tables, read for the technologies the source recorded with the rules around them whole. A guide no row reaches stays closed. Every turn resends the whole context, so each phase reads only what its rows name for the conditions that hold; the genome facts of [SKILL.md § Setup](../SKILL.md) and the answers so far decide them.

| Phase | Condition | Read |
|---|---|---|
| start | — | [execution-guide.md](execution-guide.md); [configuration-questions-guide.md](configuration-questions-guide.md), by sections; each skill named in Components, invoked once for preflight discovery and the scaffolding options — its SKILL.md only |
| start | designed genome | [genome-reading-guide.md § Design Links](genome-reading-guide.md) |
| start | transactional, and a split question is asked (not a change build that adds no project; in a refactor, a flow whose consumer's target is an RPA process) | [transactional-execution-guide.md](transactional-execution-guide.md) § Shape Rules — its § Every flow and each rule heading whose condition holds — and § Split questions, before the split questions; a flow with one side outside the genome (its `Split options:` line reads `none`) reads § Rule 6 and § Split questions only |
| start | migration | [source-frameworks-guide.md](source-frameworks-guide.md) whole, which names the migration reads; [source-migration-guide.md § Source steps that are not UI actions](source-migration-guide.md) |
| start | refactor (a UiPath source with no `Approved change` row), or the request asks for one | [refactor-guide.md](refactor-guide.md) whole |
| start | change build | [existing-project-guide.md](existing-project-guide.md) and the refactor guide section it names, never the rest of that guide |
| start | the user chooses the readiness file (configuration-questions-guide rule 3), or an open question stays unanswered (§ Start) | [prepare-guide.md](prepare-guide.md) steps 2–7, § The readiness file and § The Architecture decisions section |
| start | a Components row names a retired skill | [genome-reading-guide.md § Components](genome-reading-guide.md), before the skills are invoked |
| build, once answered | — | [completion-report-guide.md](completion-report-guide.md); the owning skill's reads every file needs from the first one on |
| build | the first file of a kind: XAML workflow, coded file, UI activity, test case | the owning skill's mandatory reads for that kind, before that file ([execution-guide.md § 2.2](execution-guide.md) step 2) |
| build | process genome | [process-build-guide.md](process-build-guide.md), before the first project |
| build | a Components row's Notes open `Retired:` or `Folded into` | [process-build-guide.md § Retired and folded components](process-build-guide.md) |
| build | a library component, or a Shared steps common library | [library-build-guide.md](library-build-guide.md), before the first project |
| build | a reused Location, a library updated in place | [existing-project-guide.md](existing-project-guide.md), before the project first changes |
| build | transactional | [transactional-execution-guide.md](transactional-execution-guide.md) § Projects from the split answers and § Groups and surfaces, before the first project; § Shape Rules too, its § Every flow and each rule heading whose condition holds, when no split question read them |
| build | Platform resources answer creates them; a coded app | [platform-resources-guide.md](platform-resources-guide.md) § Creating the resources; § A coded app's local run |
| build | credential or Secret assets; a `uipath-maestro-case` component with a case SDD; an execution guide points into a section | [genome-reading-guide.md](genome-reading-guide.md) § Platform Dependencies; § Interface; that section |
| build | the genome's Platform Dependencies hold a Data model objects table | [data-model-objects-guide.md § Every table](data-model-objects-guide.md#every-table), before the groups are planned |
| build | that table has an `Ontology:` line | [data-model-objects-guide.md § With an `Ontology:` line](data-model-objects-guide.md#with-an-ontology-line) too, before the groups are planned: the build hands the data model to `uipath-ontology`'s Data-model mode before the group that builds the entities is planned |
| build | extracted | [genome-reading-guide.md](genome-reading-guide.md) § Source Map, § Source values and § Source Defects; the build reads [source-frameworks-guide.md](source-frameworks-guide.md) names for the Source Map's framework |
| build | UI activities | [ui-verification-guide.md](ui-verification-guide.md) |
| build | test components | [test-execution-guide.md](test-execution-guide.md), by sections |
| build | a REFramework consumer project | [reframework-build-guide.md](reframework-build-guide.md), before its group is planned |
| build | the build's estimate passes one context's ceiling ([execution-guide.md § 2.1](execution-guide.md)) | [execution-parts-guide.md](execution-parts-guide.md), before the groups are planned |
| build | a one-session build resuming after a pause or a compaction | [execution-guide.md § 2.2a](execution-guide.md) |
| build | Live application names a reachable application | [live-application-guide.md](live-application-guide.md), before the first UI group; a migration also [live-migration-guide.md](live-migration-guide.md), before the target spec is written |
| build | Stand-ins answer names a system | [stand-ins-guide.md](stand-ins-guide.md), once every workflow validates |
| build | a doc or tool [package-doc-errata-guide.md](package-doc-errata-guide.md) corrects | that doc's row with the doc; the § Tools rows for the tools in use |
| end | the target environment needs setup | [open-items-guide.md](open-items-guide.md), by sections |
| end | a deploy answer | [deploy-guide.md](deploy-guide.md) |

Each phase's reads go out in at most three turns, never file by file as each names the next: turn 1, every whole read, every named section and the heading list of every file read by sections; turn 2, the sections chosen from those lists and the owning skill's discovery for the activity kinds in play; turn 3, only what turn 2 routed to.

The owning skill's mandatory reads are timed, not skipped: each is made when the build first authors what it governs — its XAML reads before the first XAML workflow, its coded reads before the first coded file, its UI reads before the first UI activity, its test reads before the first test case — and the reads every file needs, at the start of the build phase. A read that skill mandates is performed even when no plan names it, a read that misses (a wrong path) is retried the next turn, and neither is dropped to stay within three turns.
