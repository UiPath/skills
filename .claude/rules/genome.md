---
paths:
  - "skills/uipath-planner/**"
  - "skills/uipath-genome/**"
  - "skill-flavors/studioweb/uipath-planner/**"
  - "skill-flavors/studioweb/uipath-genome/**"
  - "tests/tasks/uipath-planner/**"
  - "tests/tasks/uipath-genome/**"
---

# Genome Skills — Subject Homes

`uipath-planner` writes, checks and keeps current genomes, SDDs and the PDDs written from genomes; `uipath-genome` builds genomes. Each subject is stated in full in one file per skill; a fact both skills need is written in each and listed under § Copies kept in both skills; every other mention points to it. Edit the home, leave the pointers.

## Home per subject

Paths are relative to the skill folder.

### uipath-planner

| Subject | Home |
|---|---|
| Genome format: what a genome holds, levels and files, section rules, stubs, write-then-offer-edits, provenance, Design Links (the `Preferences:` line, the SDD written from the genome) | `references/shared/genome-format-guide.md`; its one template: `assets/templates/genome-template.md` |
| The kinds of component and step most automations do not have: test suites, libraries, coded apps, business-rule projects, a step where a person decides, a component built from its SDD, a withdrawn component | `references/shared/genome-component-kinds-guide.md` |
| Configuration Questions, Open Decisions, `*[Inferred]*` | `references/shared/genome-questions-guide.md` |
| The sections only a process genome has: Process Map stages and diagrams, Handoffs, Deployment | `references/shared/process-genome-sections-guide.md` |
| Source Map, source values, the values an extracted genome asks, source defects | `references/shared/extracted-genome-guide.md` |
| Transactional Shape, the `Decided:` line and its project chain | `references/shared/transactional-shape-guide.md`; its layout: that guide's § Layout and the template's § Transactional Shape; per-item state beyond the queue, levels of items, several flows and chains: `references/shared/transactional-cases-guide.md` |
| Extraction pipeline, its questions (the refactor questions Retire, Fold and Target, and the rule that inputs and outputs change only on the user's word: § Step 10), sizing, reading plan | `references/extract/extract-guide.md`, on a host where the reading script does not run `reading-without-the-script-guide.md`; UiPath source facts: `references/extract/uipath-source-guide.md` with `uipath-rpa-signals-guide.md`, `uipath-non-rpa-signals-guide.md` and `uipath-deployed-state-guide.md`; the reading of a source, its check against the genome and the REFramework template it folds: `scripts/source-reading.mjs` header comment, `assets/reframework-template.json`; framework pack resolution: `references/extract/source-frameworks-guide.md`; extraction in parts: `references/shared/extraction-parts-guide.md` |
| A genome written for the rebuild that follows (a migration, a test suite, a refactor): its one list of questions, its content, the reader that compares it with the source | `references/extract/rebuild-extraction-guide.md` |
| The approval of a genome before its build, and the hand-over to `uipath-genome` | `references/shared/genome-approval-guide.md` |
| Defect verification | `references/shared/defect-verification-guide.md` |
| The open questions an SDD puts to people (its Action Required): the item form, the groups, where the answers go | `references/shared/open-questions-guide.md`; the SDD written from a genome: `references/shared/sdd-from-genome-guide.md`; applying the answers: `references/edit/edit-guide.md` (§ Applying the Answers) |
| The PDD written from a genome; the business-activity steps and the large-genome part plan an SDD written from a genome follows too | `references/shared/pdd-from-genome-guide.md`; template `assets/templates/pdd-template.md`; check `scripts/pdd-check.mjs` |
| `author`: genome from an idea, PDD, TO-BE or SDD; scenario proposals | `references/author/author-guide.md`; from an agreed SDD: `references/author/genome-from-sdd-guide.md`; compared with a long document line by line: `references/author/numbered-document-guide.md`; scenarios: `references/author/scenario-proposal-guide.md` |
| `edit`: edit requests and what each updates | `references/edit/edit-guide.md`; those only a finished automation or an extracted genome gets: `references/edit/built-and-extracted-edits-guide.md`; partial re-extraction: `references/extract/partial-re-extraction-guide.md` |
| Interview: the offer, the gap list and its coverage, asking order, where answers go (inside `design`, `author`, `extract`, and the `interview` verb) | `references/interview/interview-guide.md` |
| Skill mapping: Components names, Decision Tree, operate-only skills, common combinations | `references/shared/skill-mapping-guide.md` |
| Refactor targets: the product each kept component is rebuilt on, and the rules every Target option meets | `references/shared/refactor-targets-guide.md` |
| Refactor review, on the user's request: where to look for a place the rebuild may be better shaped than the source, discussing each with the user, the source's shape among its options, and applying the design agreed | `references/shared/refactor-hotspots-guide.md` |
| `design`: SDD phases, products, packages, solution composition, caller requests | `references/design/design-guide.md`; Phase 3: `references/design/sdd-writing-guide.md`; the rest of `references/design/` per subject |
| SDD and genome fingerprints | `scripts/sdd-fingerprint.mjs` |
| `check` and the strict check after `author`, `extract` and `edit`; genome checker: what it checks | `SKILL.md`; checker: `scripts/check-genome.mjs` header comment |
| `decompose`: dated plan and tasks | `references/decompose/decompose-guide.md`; format: `references/decompose/plan-and-tasks-format-guide.md` |
| Verb choice, chaining, Critical Rules | `SKILL.md`; each verb's reads: its guide's § Read Plan |

### uipath-genome

| Subject | Home |
|---|---|
| Verb choice | `SKILL.md` |
| `build` start, verb rules, read plan | `references/build-guide.md` (§ Start, § Verb Rules, § Read Plan) |
| `build` of a genome without a source at hand: who builds, the brief of the agent that builds larger work, how several projects are joined, what the build keeps to, its check, the genome brought to what was built | `references/new-automation-build-guide.md`; which guide builds which genome: `references/build-guide.md` § Which Way |
| `build` of a genome with its source at hand: who builds, how several builders share the work at the same time, its check in three directions, the genome brought to what was built | `references/rebuild-guide.md`, which names the sections of the migration guides its builder reads |
| The hand-off folder of a build or a change: its files, who reads each, and the README that is the record of the build | `references/handoff-guide.md`; of a build by `execution-guide.md`: `references/completion-report-guide.md` |
| `prepare`: the build's questions, asked as far as the user answers them, and the readiness file with the answers, the rest, the build's tasks and the decisions still open | `references/prepare-guide.md` |
| What each genome section means at build | `references/genome-reading-guide.md` |
| Execution: phases, target project resolution, skill groups, owning-skill contract, self-check and integration review, acceptance verdicts | `references/execution-guide.md` |
| A process genome's solution and projects, retired and folded components, handoff wiring, solution pack | `references/process-build-guide.md` |
| Library components: placement, build and pack, consumers | `references/library-build-guide.md` |
| `change`: a small change to a finished automation that has a genome, the projects first and the genome after them; which changes are small | `references/change-guide.md`; the genome's update: the planner's `references/edit/built-and-extracted-edits-guide.md`, "The robot was changed" |
| Building into an existing project; a change build | `references/existing-project-guide.md` |
| Creating the platform resources; a coded app's local run | `references/platform-resources-guide.md` |
| Deploy on the user's answer | `references/deploy-guide.md` |
| Everything a build needs to know, as one list: each question with its options and where the genome answers it, in sections headed by their condition; autonomous runs | `references/configuration-questions-guide.md`; a refactor's rows: `references/refactor-guide.md` § Refactor questions |
| Settings, constants, the Orchestrator folder, the names and texts of a build, and what it does with a point the genome leaves open or a skill cannot build | `references/new-automation-build-guide.md` § What the build keeps to |
| A build in parts, for a build one context cannot hold: lead agent, brief, ledgers, resuming | `references/execution-parts-guide.md` |
| Transactional shape at build: split questions, the projects a `Decided:` chain names | `references/transactional-execution-guide.md` |
| REFramework at build: a consumer project on the template's surfaces | `references/reframework-build-guide.md` |
| Migration: preflight, catalogs, credentials, source steps | `references/source-migration-guide.md`; source and pack resolution: `references/source-frameworks-guide.md` |
| UI target migration: three phases, target spec, Object Repository, verification labels | `references/ui-target-migration-guide.md`; composite interaction patterns: `references/composite-interactions-guide.md` |
| Selector translation: rules 1–17, checking a definition | `references/selector-translation-guide.md`; per technology: `selector-translation-web-guide.md`, `selector-translation-sap-guide.md`, `selector-translation-desktop-guide.md`. What a selector matches on (tags, matching semantics, what an attribute holds, reliability) is the UI Automation package's Selector Reference, named there and never restated |
| Live application: driving it, runs on it, an authored genome's live capture | `references/live-application-guide.md` |
| A migration's live phases: exploration, contract probe, live healing pass | `references/live-migration-guide.md` |
| Trying a migration on stand-ins written from the source, when a website, a web service or a desktop application cannot be reached: its selectors, and its workflows in a copy that reaches nothing real | `references/stand-ins-guide.md` |
| Where a UI check goes, in every build | `references/ui-verification-guide.md` |
| Test components at build | `references/test-execution-guide.md` |
| Refactor of a UiPath source: contract, build questions, plan, run modes, cutover | `references/refactor-guide.md` |
| Data Fabric entities from a logical data model (an `.ofn` in OWL 2 QL plus its SHACL constraints file, the process's data layer): what an `Ontology:` line means at build, the hand-off to `uipath-ontology`'s Data-model mode, which owns the pipeline (`skills/uipath-ontology/references/data-model/`), the usage profile handed over and the read plan each group gets from the access contract | `references/data-model-objects-guide.md`; a one-sentence pointer in `references/genome-reading-guide.md` § Platform Dependencies |
| Open items for the target environment (a catalogue: a section per service) | `references/open-items-guide.md` |
| Completion report and hand-off folder: what the hand-off holds for each kind of build | `references/completion-report-guide.md` |
| The `Built from` annotation on a node that does not carry its source object's name | written: `references/execution-guide.md` § 2.2; read: `references/existing-project-guide.md` § Building into an existing project |
| Package doc and tool errata (temporary) | `references/package-doc-errata-guide.md` |
| Offline definition workarounds (temporary) | `references/offline-definition-workarounds-guide.md` |

Framework facts (detection, inventory, locators, per-field translation, pitfalls, scripts, examples) live in the framework migration pack, never in either skill. What a pack contains: the pack's `CONTRACT.md`.

## Rules

1. **The two skills never read or link each other's files.** Naming the other skill and its verbs is allowed. A fact both need is written in both and listed under § Copies kept in both skills.
2. **Generic first, framework second, never application-only.** A rule that holds for any source lives in a generic guide; a framework's guide keeps only what is specific to it. Application material survives only as a worked example inside the generic rule, when it shows what the generic wording cannot. Values from the run that prompted an edit are not examples.
3. **A procedure lives in the guide of the verb that runs it**, even when two verbs run the same script.
4. **SKILL.md is a router.** A Critical Rule names its subject and home in one or two sentences; conditions, numbers and examples stay in the home.
5. **No meta-commentary.** No sentences about a document's own editing or reconciling two files in prose; when two files disagree, fix one.
6. **What another skill, a CLI or a package doc owns is named, never restated.** Name the artefact or capability; the build reads details from the owner. `uip rpa uia` syntax routes to the UI Automation package guide, and what a selector matches on to the package's Selector Reference that guide routes to; generic `uip rpa` commands are stable and allowed. `offline-definition-workarounds-guide.md` is the labelled temporary exception.
7. **UiPath behaviour is written as the latest version shows it**, with no per-version conditions. `package-doc-errata-guide.md` is the labelled temporary exception.
8. **The builder ships no selector checker and no target tool.** A run writes its own script where it needs one (`selector-translation-guide.md` § Checking a definition).
9. **The framework migration pack cites rules by subject**, in the skill's words (a heading or bold rule head), never by file name or number. Renaming a subject the pack quotes updates the pack in a paired PR.
10. **Every reference file has its row in its verb's § Read Plan**, keyed by a condition decidable at that phase, written in the same change as the file.
11. **Temporary guides are deleted on their conditions:**
    - `offline-definition-workarounds-guide.md`: once the UIA CLI creates a first definition offline.
    - `package-doc-errata-guide.md`: a package's section once that package's shipped docs carry the corrected text; a tool's row once the tool behaves as its docs say; the file once no section is left.
12. **Keep the external contracts** unchanged unless the change is the point: each skill's frontmatter `description`, the verbs and entry points other skills and hosts call, the pack resolution steps and the pack's README § Frameworks table shape, the Source Map contract rows, the planner's script names and flags.
13. **A file's boundary is its audience: verb × condition.** A rule sits in the file every session that needs it reads, and in no file a session reads without needing it. A file every session of a verb reads holds no conditional block above about 5 KB; a block under about 5 KB whose condition is common stays where it is.
14. **Check each added sentence against what its reader reads in that verb** (the verb's § Read Plan and the skill's source frameworks guide), and cut it when those reads already give it. At build the pack's source guide is read only in the sections the builder points to, so a pack fact a build needs reaches it through one pointer in a file the build reads. What the owning skill's routing already opens for the work being built needs no pointer. A step that says where its output goes is not listed again among the run brief's contents or a read plan's reads.

## Copies kept in both skills

Each row is one fact written in both skills. A change to either side changes the other in the same PR.

| Subject | uipath-planner | uipath-genome |
|---|---|---|
| Options A, B and C, the item store, per-item state a queue cannot hold, an item a stopped job held, a source's coordination stores and owned database | `references/shared/transactional-shape-guide.md` § Rules rule 3; `references/shared/transactional-cases-guide.md` § Item state beyond the queue | `references/transactional-execution-guide.md` § Shape Rules rule 2 |
| The REFramework and the behaviour owed whatever the split | `references/shared/transactional-shape-guide.md` opening paragraph | `references/transactional-execution-guide.md` § Shape Rules opening paragraph |
| `Decided:` line form and its project chain | `references/shared/transactional-shape-guide.md` § Rules rule 8 | `references/transactional-execution-guide.md` § Shape Rules rule 4 |
| Split-option signals table, different-component producer and consumer | `references/shared/transactional-shape-guide.md` § Rules rule 8 derivation table | `references/transactional-execution-guide.md` § Shape Rules rule 5 |
| Several levels of items are one unit of work | `references/shared/transactional-cases-guide.md` rule 11 | `references/transactional-execution-guide.md` § Shape Rules rule 7 |
| Chains: the upstream reference, creating the downstream item | `references/shared/transactional-cases-guide.md` rule 13 | `references/transactional-execution-guide.md` § Shape Rules rule 8 |
| Which systems a stand-in can take the place of, and what trying the automation on one shows | `references/extract/rebuild-extraction-guide.md` § 2, what the build needs | `references/stand-ins-guide.md`; the question: `references/configuration-questions-guide.md` § Stand-ins |
| A locator the source keeps in a settings file is a target, never a setting | `references/extract/rebuild-extraction-guide.md` § 2, how it is set up on UiPath | `references/ui-target-migration-guide.md` § Rules rule 1 |
| UiPath Test Data table | `references/extract/uipath-rpa-signals-guide.md` § Test Data | `references/source-migration-guide.md` § Test Data |
| Source Map contract and its example | `references/shared/extracted-genome-guide.md` § Source Map | `references/genome-reading-guide.md` § Source Map |
| Source values: the kinds of value read from the source, and "not shown, never not set" | `references/shared/extracted-genome-guide.md` § Source values: the full rule, how extraction reads and writes each kind | `references/genome-reading-guide.md` § Source values: the kinds by name, the readings that decide what is built, the source followed on disagreement, the group report's deviation |
| Shared behaviour is one library component: a package on a feed, or modules delivered to each consumer as the source delivers them (a copy into the project or the package, a path the consumer's build resolves); shared code a refactor keeps for consumers outside it is no component, called as the source calls it | `references/shared/genome-format-guide.md` § Two Levels rule 6; when shared work becomes one, asked before a rebuild: `references/extract/rebuild-extraction-guide.md` § 2, how it is set up on UiPath | `references/genome-reading-guide.md` § Two Levels rule 5; the kept code: `references/refactor-guide.md` § The contract rule 5 |
| Data model objects: the rows are the model's objects, mapped N:M onto entities at build; the `Ontology:` line names the data model files (`.ofn`, optional `.ttl`) relative to the genome; with it the table is a summary and the build realizes the entities from the model, without it the table is built as written; a row never overrides the pipeline; Existing: `—` or one tenant entity's name, reused as it is, never created; a source of record is `UiPath` (the planner never writes `UiPath Data Fabric`; the build reads it as `UiPath`), the connector's catalog name, `<CONNECTOR> (<SYSTEM>)` or `pending`, which builds nothing; the Data model use table: its columns and Access words, one row per component per distinct access pattern, what an access is, where it starts and what its With holds, the mark on the With cell, a process genome's table covering its components | `references/shared/genome-data-model-objects-guide.md`, the table and § Data model use | `references/data-model-objects-guide.md` rules 1–5, and rule 6's **An access is one read or one write a step makes**, on what an access is, where it starts and what its With holds; rule 5's hand-over of the rows to the pipeline and the rest of rule 6, the way chosen per access from the access contract and the read plan handed to each group, are the build's alone |
| A resource someone else creates keeps its row, named with who sets it up in a line under its table | `references/shared/genome-format-guide.md` § Platform Dependencies | `references/genome-reading-guide.md` § Platform Dependencies |
| Secrets and attached applications across component boundaries | `references/shared/genome-format-guide.md` § Platform Dependencies, § Interface | `references/genome-reading-guide.md` § Platform Dependencies, § Interface |
| An identifier alone is not a credential; an identifier its own secret authenticates is one credential asset, and a UiPath source's Text and Secret asset pair stays | `references/shared/genome-format-guide.md` § Platform Dependencies | `references/genome-reading-guide.md` § Platform Dependencies |
| Open Decisions: an open entry holds the build, what settles one (asked in the answerer's words with one real case, checked against the files and the other answers, "you choose" confirmed on a named option), the two kinds the build settles itself; the entry forms (open, decided, withdrawn) and their numbers, the tiers, a marked line naming its entry (`*[Inferred: D3]*`, `process D3`, `CQ2`), a withdrawn Configuration Question | `references/shared/genome-questions-guide.md` § Open Decisions, § Ambiguity Marker and § Configuration Questions | `references/genome-reading-guide.md` § Open Decisions, § Ambiguity Marker and § Configuration Questions; the gate: `references/build-guide.md` § Start; asking and settling: `references/configuration-questions-guide.md` § Open decisions |
| The `Preferences:` line: the preferences file the genome was written to, read by the build as standing answers | `references/shared/genome-format-guide.md` § Design Links | `references/genome-reading-guide.md` § Design Links; `references/configuration-questions-guide.md` rule 4 |
| The Status rows `Written from`, `Approved` and `Approved change`; that a genome holds nothing of a build and is brought to what was built, and that a rule, an outcome or a recipient changes only on the user's word | `references/shared/genome-format-guide.md` § Status; `references/shared/genome-approval-guide.md`; `SKILL.md` Critical Rule 3; `assets/templates/genome-template.md` | `SKILL.md` Critical Rule 2; `references/genome-reading-guide.md` § Status and Conditions; `references/build-guide.md` § Start |
| What a change newly lets through is followed from its step to the end of the run, in every project | `references/edit/edit-guide.md` § What a Change Reaches | `references/change-guide.md` § 1. Follow the change |
| When the old automation stops, or what keeps the two apart while both run: asked before a migration's build | `references/extract/rebuild-extraction-guide.md` § 2, what the build needs | `references/configuration-questions-guide.md` § Extracted genomes, the Cutover row |
| Whether a test suite's cases are handed over ready to run | `references/extract/rebuild-extraction-guide.md` § 2, what the build needs; `references/author/author-guide.md` Step 3 | `references/configuration-questions-guide.md` § Test projects, the Test case status row; `references/test-execution-guide.md` § Test cases |
| Genome file name slug | `references/shared/genome-format-guide.md` § File Naming and Location | `references/genome-reading-guide.md` § File Naming and Location |
| The SDD and the readiness file as answers: their names beside the genome (`<slug>-sdd.md`, a process genome's `<slug>-solution-sdd.md`, `<slug>-readiness.md`), a process genome's read for its components; the item form (the id and question in bold; labelled lines, each label in bold, in short sentences; at most one `Context:` line; a `See:` line pointing into the genome; a choice's options lettered under `Options:`, marked `(recommended)` and `(built now)`; a value's `Default:`, or `Until answered:` for an item with neither; the answer line, `Answer (by <role>):` in the SDD and `Answer:` in the readiness file; backticks only for a name a person types or searches for) and what an answer is (an option's letter, a value, `default`, or the person's own words); the answers that are genome edits (Business decisions, Material to supply, Preferences, the readiness file's Genome edits), which the build offers to apply before it asks anything, and those that are the build's (configuration values, Architecture decisions, Build setup) | `references/shared/open-questions-guide.md` § Writing Rules and § Where Answers Go; `references/edit/edit-guide.md` § Applying the Answers | `references/configuration-questions-guide.md` rules 4a and 4b; `references/prepare-guide.md` step 6 and § The readiness file |
| A source-defect ruling's recommended option: the evident intent when it changes only how a run counts, retries, recovers, stops, logs or reports, a failure notice included, and the source's behaviour instead under a request that keeps the rebuilt behaviour as it is; none when it changes a business outcome — the owner rules, and the build waits | `references/shared/genome-questions-guide.md` § Open Decisions, the tiers | `references/refactor-guide.md` § Refactor questions, the Rulings row |
| An attach before acting is no step; an attach that falls back to a launch is one open step; an attach whose result the process uses is a check | `references/shared/extracted-genome-guide.md` § Source Constructs, "An attach before acting is no step" | `references/composite-interactions-guide.md` § Actions without a control, "Attach, or open when not open" and "Attach before acting" |
| One BusinessRules project per rule, whatever the number of decisions in it | `references/shared/component-placement-guide.md` § Per-task component placement, rule 2 | `references/genome-reading-guide.md` § Components, **A business rule is one project per rule** |
| Framework migration pack resolution | `references/extract/source-frameworks-guide.md` § Other frameworks — the framework migration pack | `references/source-frameworks-guide.md` § Other frameworks — the framework migration pack |
| Running in parts: lead agent, brief and rulings, ledgers and resuming, read plans, return check, ownership, the two-at-once cap | `references/shared/extraction-parts-guide.md` § Running in Parts items 1–8: the core, with the lead agent's model as the default | `references/execution-parts-guide.md` § Running in Parts items 1–8: the core, with the smaller model, one session for a build one context can hold, the no-subagents option and its review, and the status script |

## Paired edits

One change, every file in its row, same PR.

| Change | uipath-planner | uipath-genome | Tests |
|---|---|---|---|
| Genome format change | `references/shared/genome-format-guide.md` (or `genome-questions-guide.md` / `genome-component-kinds-guide.md` / `process-genome-sections-guide.md` / `extracted-genome-guide.md` / `transactional-shape-guide.md` for its subject); `assets/templates/genome-template.md`; `scripts/check-genome.mjs` | the subject's § Copies kept in both skills file; `references/genome-reading-guide.md` when the build's consequence changes (`references/data-model-objects-guide.md` for a Data model objects or Data model use table) | `tests/tasks/uipath-planner/_shared/test_genome_contract.py`; the example genomes strict runs over, `tests/tasks/uipath-planner/_shared/genome-examples/` |
| New UiPath file kind or product | `SKILL.md` description; `references/extract/source-frameworks-guide.md` and `references/extract/uipath-source-guide.md` detection tables; `references/decompose/decompose-guide.md` scan list; `references/shared/skill-mapping-guide.md` § Decision Tree for Ambiguous Steps; `references/shared/refactor-targets-guide.md`; `scripts/check-genome.mjs` skill lists | `references/source-frameworks-guide.md`; `references/execution-guide.md` § 1.4 reuse list | — |
| New building skill | `references/shared/skill-mapping-guide.md`; `scripts/check-genome.mjs` `VALID_SKILLS` / `OPERATE_SKILLS` | — | `tests/tasks/uipath-planner/_shared/test_genome_check.py` asserts both |
| A subject of § Copies kept in both skills | its planner file | its builder file | — |
| Data-model manifest format (the entity-set compiler's input) | — | none: `uipath-ontology`'s `references/data-model/data-model-output-shapes-guide.md` § Shape — the manifest, and `uipath-platform`'s `scripts/entities-compile.mjs`, `references/data-fabric/entities.schema.json` and `references/data-fabric/entities-from-schema-guide.md` | `tests/scripts/ontology-manifest-contract.test.mjs`; `tests/scripts/df-entities-compile.test.mjs` |
| Data model use columns, the words of its Access cell, or the cell its mark goes on (with the Genome format change row) | `references/shared/genome-data-model-objects-guide.md` § Data model use; `scripts/check-genome.mjs`: `DF_USE_COLUMNS` and the Access words it accepts | `references/data-model-objects-guide.md` rule 5; and `uipath-ontology`'s `references/data-model/data-model-artifact-shapes-guide.md` § Shape — the usage profile and `references/data-model/data-model-usage-profile-guide.md` (how a row's Access applies) | `tests/tasks/uipath-planner/_shared/test_genome_check_findings.py` |
| Access contract shape, or how the pipeline fills it (a pattern's `ways`, which is `recommended`, what its `message` names) | — | `references/data-model-objects-guide.md` rule 6; and `uipath-ontology`'s `references/data-model/data-model-output-shapes-guide.md` § Shape — the access contract and `references/data-model/data-model-access-contract-guide.md` | — |
| SDD fingerprint change | `scripts/sdd-fingerprint.mjs` (`check-genome.mjs` and `pdd-check.mjs` import it) | — | `tests/tasks/uipath-planner/_shared/test_sdd_fingerprint.py`; `test_pdd_check.py` |
| `Decided:` line form (option, unit, source, project chain) | `references/shared/transactional-shape-guide.md`; `assets/templates/genome-template.md`; `scripts/check-genome.mjs` | `references/transactional-execution-guide.md` | `tests/tasks/uipath-planner/_shared/test_genome_check_findings.py` |

## Where to put new content

| New content | Home |
|---|---|
| New question asked before a genome that goes to a build is written | planner `author-guide.md` Step 3 for a new automation, `rebuild-extraction-guide.md` § 2 for a rebuild |
| How a genome is built, checked or completed, by one builder or several | builder `new-automation-build-guide.md` without a source at hand, `rebuild-guide.md` with one |
| What the approval message shows, what counts as a yes, the hand-over | planner `genome-approval-guide.md` |
| New genome section or content rule | planner `genome-format-guide.md` (+ the template); a rule for one kind of component or step: `genome-component-kinds-guide.md`; Configuration Questions, Open Decisions or `*[Inferred]*` rule: `genome-questions-guide.md`; a section only a process genome has: `process-genome-sections-guide.md`; Transactional Shape rule: `transactional-shape-guide.md`; Source Map, source-value or source-defect rule: `extracted-genome-guide.md`. Its build consequence: builder `genome-reading-guide.md`; for a Data model objects or Data model use table, builder `data-model-objects-guide.md` |
| New edit request or edit rule | planner `edit-guide.md`; one only a finished automation or an extracted genome gets: `built-and-extracted-edits-guide.md` |
| Rule for verifying suspected source defects | planner `defect-verification-guide.md` |
| New open question an SDD puts to people | planner `open-questions-guide.md`; its genome form: `genome-questions-guide.md` § Open Decisions |
| New readiness task (a system or build-environment task); a new build question goes where the build's questions are, and `prepare` asks it from there | builder `prepare-guide.md` |
| Rule for extraction in parts | planner `extraction-parts-guide.md` |
| Fact about reading a UiPath source or its deployed state | planner `uipath-source-guide.md` (or its RPA / non-RPA signals guide, or `uipath-deployed-state-guide.md`); what the build re-reads of the source: builder `source-migration-guide.md` |
| New question a build has to have answered | builder `configuration-questions-guide.md`, a row with where the genome answers it; the planner's question of the same point: `author-guide.md` Step 3 or `rebuild-extraction-guide.md` § 2 |
| New report line | builder `completion-report-guide.md` |
| New field on a data-model pack artifact, or a new artifact's shape | neither: `uipath-ontology`'s `references/data-model/data-model-artifact-shapes-guide.md` (input artifacts) or `data-model-output-shapes-guide.md` (output artifacts); the rule that fills it: the data-model guide that writes the artifact, named in `data-model-pipeline-guide.md` § Artifacts |
| Rule for a build in parts | builder `execution-parts-guide.md` |
| UiPath selector fact (what a tag or attribute holds, how the driver computes or matches it) or activity behaviour (what an activity waits for, how it matches its input) | the UI Automation package's Selector Reference, or the activity's doc and the package guide it links, as a docs change in the package's repository; until a released package carries it, a row of builder `package-doc-errata-guide.md` |
| Selector translation rule | the builder's selector guide of its technology; `selector-translation-guide.md` when it holds for every technology |
| Build pattern for a composite interaction across technologies | builder `composite-interactions-guide.md` |
| Where a UI check goes | builder `ui-verification-guide.md` |
| Driving a reachable application, runs on it, or an authored genome's live capture | builder `live-application-guide.md`; a migration's exploring, checking or healing there: builder `live-migration-guide.md`; what every UI migration owes the application, reachable or not: `ui-target-migration-guide.md` § Verifying targets |
| Building test components or migrating their data | builder `test-execution-guide.md` |
| Refactor target, retire or fold question | planner `extract-guide.md` § Step 10; the target rules: `refactor-targets-guide.md` |
| A place where a better shape than the source's may exist (a hot spot) | planner `refactor-hotspots-guide.md`, raised in the refactor review with the source's shape among its options, never a rule |
| What a refactor keeps, asks at build, plans, tests or hands over for cutover | builder `refactor-guide.md` |
| A framework's transactional construct | UiPath: planner `uipath-rpa-signals-guide.md`; any other framework: its source guide in the framework migration pack |
| A framework's new action, locator format or pitfall | that framework's guides in the framework migration pack |
| New framework | a `<framework>/` pack in the framework migration pack plus its README § Frameworks row; nothing in either skill |
