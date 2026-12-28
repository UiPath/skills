# Execution Guide — build an automation from a genome

Genome says *what* to build; build skills know *how*. Execution reads the genome, collects the configuration answers, builds group by group through the owning skills, wires the pieces and checks the result against the acceptance criteria. A step that needs a conditional guide names it with its condition; [build-guide.md § Read Plan](build-guide.md) lists them all.

**Done when** all of these hold; a passing build alone is not the end:

1. No question of the genome was open when the build started ([build-guide.md § Start](build-guide.md)), and every configuration question is answered — by the user, or by its default in an autonomous run — and applied: each setting lives where the Settings store answer puts it, and every activity it governs reads it from there, since a timeout, retry count or size written as a literal does not change with its setting.
2. Every project validates and builds through its owning skill (§ 2.2), and every acceptance criterion carries a verdict (§ 3.1).
3. The self-check, and for a process genome the integration review, are done as § 3.5 states.
4. The genome holds its Status and the Record of the Build, and the hand-off's README is written and its Status given to the user ([completion-report-guide.md](completion-report-guide.md)), with the open-items files when the target environment needs any setup — a package, an asset, a queue, a trigger, a connection, a machine prerequisite (§ 3.4).
5. UI targets: live checks written where the UI targets were migrated from a source and, where the Live application answer names a reachable application, its live healing pass done (§ 2.2b); an authored genome's targets captured live there, placeholders otherwise (§ 2.2).
6. A refactor also meets [refactor-guide.md § Done](refactor-guide.md), and the deploy is settled as § 3.6 states.
<!--skill-flavor:coded-app-local-run-done:start-->
7. Each coded app the build creates is set up to run locally, on the external application and records created or on sample data ([platform-resources-guide.md § A coded app's local run](platform-resources-guide.md)), and the README's Status says which.
<!--skill-flavor:coded-app-local-run-done:end-->

## Phase 1 — Parse and configure

### 1.1 Read the genome

A process genome's linked component genomes are read before anything else; a missing one: [build-guide.md § Start](build-guide.md). A section the build cannot find is an edit for `uipath-planner`, never inferred: the build stops when it cannot go on without it, and otherwise reports the edit and continues. The SDD and the readiness file beside the genome are read now as answers, design link or not, and their genome edits not yet made are offered before preflight discovery, so a yes does not run it twice ([configuration-questions-guide.md § The SDD and the readiness file](configuration-questions-guide.md)). A designed genome: [genome-reading-guide.md § Design Links](genome-reading-guide.md).

### 1.2 Preflight discovery

Gather the facts the questions are built from, asking the user nothing yet; discovery never replaces a question.

1. `uip login status --output json`: the session's state is `Data.Status`, never `ExpirationDate` (the current access token's). Record what an expired session blocks: resource refresh, publish, deploy, Test Manager attachments; local init, validate, build, pack and run still work.
2. Confirm runtime host and edit surface, and the target frameworks and expression languages they support.
3. Run each Components skill's discovery for installed packages; record the activity packages and versions the authoring host has, and an existing project's declared dependencies.
4. Candidate build location: the genome's folder, never the current working directory when that is another repository.
5. **Export check**, in a migration: [source-frameworks-guide.md § Other frameworks — the framework migration pack](source-frameworks-guide.md).
6. **Template check**, in a transactional genome: [transactional-execution-guide.md § Split questions](transactional-execution-guide.md).
7. **Capability discovery.** For each capability the genome uses ([configuration-questions-guide.md § Technology per capability](configuration-questions-guide.md)), ask its owning skill, through the skill invoked for this discovery, how it builds it — its recommended activity package, connector or API, and the alternatives it supports — never from memory; where it names none, read each package's overview and activity pages.
<!--skill-flavor:capability-discovery-scratch:start-->
   - **When that discovery needs a project** (the docs an installed package brings, its activity search), create a scratch project through the skill's project-creation step, in a `scratch/` folder of the build's working folder (the `migration/` folder in a migration, [source-migration-guide.md § What the executor records](source-migration-guide.md)), outside the solution folder and with no solution registration; it is never offered as an existing project to build into. Install there the packages the options name, at the feed's latest stable versions. An install there chooses nothing for the build and takes no question: the package questions stay in 1.3.
<!--skill-flavor:capability-discovery-scratch:end-->
   - An option's requirement (an extension, an installed application, a connection, the platforms it runs on) is written as the owning skill or the package's docs state it, never from the genome or the source; one neither states is recorded as not stated, for the engineer to confirm.
8. **Deployed libraries.** Search the tenant feed through the owning skill's tenant library search, keyed by the genome's library components and step 7's capabilities. A candidate is an option, never a question: install it in the scratch project, where there is one, and read its activities. One holding a library component's public workflows, or a capability, is an option of that question (Library layout, Technology per capability), named by package id and version with the workflows it lacks and the arguments that differ from the Interface, Recommended for a library component when it lacks none. The result goes to the owning skill with the scaffolding answers, so its own search asks nothing they settle; no candidate is recorded as none found.
9. **Genome gaps** — a source platform's requirement written as the target's, a handoff the target runs another way, a fact the build cannot read, a step handling a secret as the owning skill forbids (command line, clipboard) — are genome edits. One that decides a business outcome (two statements that disagree on it) is an open decision the genome lacks: asked as soon as discovery ends under [configuration-questions-guide.md § Open decisions](configuration-questions-guide.md), answered by no default, holding the build as § Start of [build-guide.md](build-guide.md) states, its answer an edit offered as rule 4b there offers one. A choice between two mechanisms (the source's against the owning skill's) is a question with its options, asked with the scaffolding questions; an autonomous run takes the one the owning skill recommends. What that skill cannot build as designed: § 2.2. Every other gap is stated (where, what is wrong, the fact that shows it, the fix); the build builds the fix and lists the gap under the report's Differences from the genome.

### 1.3 Configuration questions — never skipped

Before anything is asked, read [configuration-questions-guide.md](configuration-questions-guide.md) by sections: each section headed "every build" and each other section whose heading's condition holds.

### 1.4 Resolve the target project

Every project is created through the owning skill's project-creation step with the `Scaffolding` answers (location, target framework, expression language, package set and versions) as its init flags and dependency list; "pin to installed versions" installs exactly those, never the init defaults. **One version of each package serves the whole run**, decided by the lead agent before the first project: the `Scaffolding` answer's, else the latest stable the owning skill's package guidance names; per-project answers naming different versions of one package go to the user first. Under a Source fidelity answer that keeps the source's names, projects are named as [source-migration-guide.md § Source steps that are not UI actions](source-migration-guide.md) states.

**A project is created in the calling mode its callers use**, since one created in one mode can refuse another (a function created to answer HTTP calls cannot be started as a job): each Handoffs row where the component is To, and each Triggers row that starts it, says how — a job started, an HTTP trigger called, invoked in the caller's job, a task created — and the project creation receives it. A component started two ways is built as its owning skill builds that case.

**Component genome:** one project, XAML and coded files together. The Location answer "reuse the existing project" (`project.json`, `project.uiproj`, `.flow`, `.bpmn`, `agent.json`, `Workflow.json`, `caseplan.case`, `caseplan.json`, `uipath.json` matching the primary skill) uses it; otherwise the owning skill creates it at the chosen location, named after the genome — except a `uipath-maestro-case` genome whose Interface names a case SDD, whose skill creates its own solution and project in 2.2. Record `PROJECT_DIR`; every build step targets it.

**Process genome:** [process-build-guide.md](process-build-guide.md), before creating anything: the solution or the solutions the Deployment names, one project per non-test component, and exactly one test project for every test component.

**Retired and folded components**, in every build: a Components row whose Notes open `Retired:` or `Folded into <writer>:` gets no project, and every output a folded component left is still written, by the writer ([process-build-guide.md § Retired and folded components](process-build-guide.md)).

**Into an existing project** — a reused Location, a library updated in place, or a change build (`Approved change` row): [existing-project-guide.md](existing-project-guide.md) before the first change.

**Split answers:** read [transactional-execution-guide.md](transactional-execution-guide.md) § Projects from the split answers and § Groups and surfaces, then resolve them before anything is created, a REFramework consumer created from its template.

### 1.5 Library components

A library component (Components Type cell), or a Shared steps answer that creates a common library: [library-build-guide.md](library-build-guide.md) before the first project.

### 1.6 Platform resources

When the Platform resources answer creates them: [platform-resources-guide.md § Creating the resources](platform-resources-guide.md), once the solution or project exists, each before the first group using it.

## Phase 2 — Build

### 2.1 Plan skill groups

Component genome: its steps in order, consecutive ones of one skill merged into one group. Process genome: one group per component in Components order, reordered only as far as a Handoffs row needs a consumer before its producer (queue definitions, entry points), said so; nothing else reorders Components. A Handoffs row the caller's skill cannot build as written is put to the user now ([process-build-guide.md § Wiring handoffs](process-build-guide.md)). Test components stay separate groups in the single test project; without the Test Automation Framework template, the shared `Config/` workflow comes with the first test group. A split plans its groups per materialised project ([transactional-execution-guide.md § Groups and surfaces](transactional-execution-guide.md)).

**A build runs in one session unless one context cannot hold it.** Before the groups are planned, the lead agent estimates the build as one part: its read set once its reads are done, about 400k tokens, plus its growth per line built times the lines its steps are built from — in a migration its source objects' lines in the rendering the build reads them from, otherwise its steps' genome text; for steps read from the inventory script's dump, the growth is about 350 tokens per dump line where the build writes UI activities and 200 where it does not. Under the ceiling — about 750k tokens, or the context at which the lead's model compacts when that comes sooner — the lead agent builds everything in one session, with no parts and no subagents: a part or subagent re-reads what the lead already holds and adds its launches and checks, which pays off only for work one context cannot hold. The lead keeps a progress file in the working folder, one row per planned workflow file with its validate result, written the turn the result arrives, so a pause or compaction resumes from disk (§ 2.2a). **A build past the ceiling runs in parts:** read [execution-parts-guide.md](execution-parts-guide.md) before the groups are planned, and ask its Subagents question before the first part starts.

Report the plan before building: each group with its steps and skill, the parts of a build in parts, each flow's split option and surfaces, and the totals.

### 2.2 Build each group

1. **Context:** the group's Workflow steps and substeps, their Business Rules and Error Handling entries plus General/Global, the Platform Dependencies touched, Interface, Configuration Answers, Overview, and in a process genome the Handoffs rows where the component is From or To.
2. **Invoke the owning skill** of the Components row, follow its workflow end to end, and pass `PROJECT_DIR` so it reuses the project.
   - **Its contract is mandatory**, however large the group: its mandatory reads — authoring rules, the installed package's core guide and per-activity docs — each made before the first file of the kind it governs (the first XAML workflow, coded file, UI activity, test case), those every file needs before the first file ([build-guide.md § Read Plan](build-guide.md)); and its validation loop, validate per file and build per project.
   - **The build adds no feature the genome does not name and drops no step it names**, but one an answer drops ([configuration-questions-guide.md](configuration-questions-guide.md) rules 4 and 4b); a gap goes to the user (1.2 step 9), never into improvised code, and a refactor adds only what its answers ask for.
   - **Every file is first written by the agent, through the owning skill's journey, never generated.** That holds for a workflow (`.xaml`, `.cs`), a code module (`.py`, `.ts`, `.tsx`, `.js`) and a stylesheet: a generator would take every fix and regenerate, dropping Object Repository links, its shapes bypassing the discovery commands. Once a file stands, a working-folder script may make a mechanical change across files, such as a rename, and every file it touched validates again. Scripts may also loop over CLI commands, write data files no CLI owns and run checks.
   - **Activity XML comes from the skill's discovery commands and the installed package's per-activity docs, never from memory**, once per activity kind before its first file. The default-XAML command settles the **shape** (the class the designer drops, its prefix, attributes against child elements, the version attribute, generic or not); the per-activity doc the **values** (which of several like properties, how a value is encoded). A value encoded as another activity encodes it validates and builds, then fails at run time; a wrong shape repeats in every file, each copy validating, building and packing cleanly. Neither source substitutes for the other, and two things are weaker than both: a card's snippet, since cards go stale and the installed package does not, and another file of the build, since an inert value validates as cleanly as a working one. A per-activity doc [package-doc-errata-guide.md](package-doc-errata-guide.md) corrects is read with its row, which decides while the installed text is uncorrected. List the kinds the group uses with both sources read in the group report: a kind in the output missing from the list was written from memory.
   - **Names and texts are written for the developer who maintains the project, who has no working folder.** A source's messages, log texts and step names keep its wording as [source-migration-guide.md § Source steps that are not UI actions](source-migration-guide.md) states (a refactor: [refactor-guide.md § The contract](refactor-guide.md)). What the build writes (display names, annotations, verify titles, message formats) says in the business's words what a step does and, where the name does not show it, why; it cites no record of the run (a ruling, finding, defect-index row, deviation, plan or part number) and no source object id, line or step number, which an engineer reading the workflow cannot follow. A step there because of a ruling, a source defect, a UiPath limit, or a capability or analyzer finding of the target — a node the rebuild adds with no source counterpart included — carries an annotation stating that reason, never the citation (`Stops instead of posting again: the source posted a second time after a timeout and duplicated the invoice.`). Every link back stays outside every project, in the hand-off's files and the working folder's ledgers. An Object Repository element's description ([ui-target-migration-guide.md](ui-target-migration-guide.md) rule 2) and a `Built from` annotation name their source by design, still with no record of the run.
   - **The `Built from` annotation.** A node whose name or place differs from its source object's — renamed, moved, absorbed (on the activities now doing its work), merged (one line per object), or one part of a split — names each source object by its name as the source writes it, with its folder path where the source has one, never its id, as `Built from <name>` (`Built from Invoices/Post invoice`), then the target's reason where the name does not show it; a coded file carries it as a comment on the class or method. A later build into these projects of a genome whose step table names source objects (a migration or refactor genome) finds its workflows by that line ([existing-project-guide.md § Building into an existing project](existing-project-guide.md)); a change genome extracted from the deployed projects already names the rebuilt workflows.
   - **A group that builds UI activities:** [ui-verification-guide.md](ui-verification-guide.md). An authored genome whose Live application answer names a reachable application captures its targets live ([live-application-guide.md](live-application-guide.md)); otherwise each UI activity gets the owning skill's placeholder target, listed in the report with the live check it owes.
   - **Orchestrator folder.** Each activity that reads or writes an Orchestrator resource takes its folder from a configuration value — the Platform resources folder for local runs, empty in the published package, where it means the job's own — since a local run has none (`A folder is required for this action`, error 1101) and a folder name left in the package sends every job there. Before the last pack, search every RPA project's workflows and configuration for the Platform resources folder's name: it appears in none, and a pack dry run passes either way. A flow step's folder stays as `uipath-maestro-flow` writes it.
   - **Read when the condition holds:** credential and Secret assets the genome names — [genome-reading-guide.md § Platform Dependencies](genome-reading-guide.md); Data model objects — [data-model-objects-guide.md](data-model-objects-guide.md) rule 6 under an `Ontology:` line, its rule 3 without one; a `uipath-maestro-case` component whose Interface names a Case Management SDD — [genome-reading-guide.md § Interface](genome-reading-guide.md); a Decision Capture block — [genome-reading-guide.md § Components](genome-reading-guide.md#components); test components — [test-execution-guide.md](test-execution-guide.md), by sections: those the group's test cases need; a REFramework consumer — [reframework-build-guide.md § REFramework at build](reframework-build-guide.md).
   - **A call to another component is written against its contract**, and so are its tests' fixtures: the genome's Interface until the other side is built, then its entry points and schemas as built, a library's packed surface — a shape the caller's author invents passes the caller's tests whatever the other side sends.
   - **What the genome leaves the build to settle is settled before its step is built.** An SDD Build Assumption: confirm it with the skill its entry names, and when it does not hold build the entry's `instead:`. A reading checked against the application: look, where the Live application answer lets the build reach it, and build what it shows; otherwise build the reading and list the check among the live checks. What was found is a finding for the genome ([completion-report-guide.md](completion-report-guide.md) § Differences from the genome).
   - **A question met while building that decides a business outcome** is asked at once when somebody can reply. Until it is answered, neither its step nor what depends on it is built, and every independent step and group is. The run fails where the missing step stands, with the question as its message, so that nobody takes the rest for the whole automation. An answer that comes while the build runs is recorded in the README's Decisions, the step is built from it, and the genome edit goes with the final findings. Any other question met while building takes its default and is listed under Rulings still owed. A run nobody can reply in ends with that step listed as not built and the question offered as a genome edit.
   - **What the genome designs that the owning skill cannot build as designed** (a trigger linked to its process, a field's type, a step's outcome) goes to the user when found, never replaced unasked: keep the design and hand the missing piece over as an open item a person completes after the deploy (Recommended), or a stand-in named with what it changes (a text field for a choice set takes any value). Until answered, and in an autonomous run, the build keeps the design and the open item; the README lists an unanswered one under Rulings still owed, an accepted stand-in under Differences from the genome.
3. **Verify the group:** every file it needed exists and validates, no error remains. Object Repository targets are read back and their live checks written ([ui-target-migration-guide.md § Verifying targets](ui-target-migration-guide.md)) before the group is complete; the live healing pass follows once all UI groups are linked (§ 2.2b). A REFramework consumer reports its customisation checklist and exits exercised ([reframework-build-guide.md § REFramework at build](reframework-build-guide.md)). A coded app's group also passes [platform-resources-guide.md § A coded app's local run](platform-resources-guide.md) before it is complete.
4. **Report and advance without pausing** — never ask whether to continue. The group report — files, validation and link counts, the activity kinds read, deviations, a REFramework consumer's checklist — goes into the progress file in the working folder (§ 2.1), so a resumed or compacted session keeps the kinds read for the self-check (§ 3.5); in a migration each step's source-defect outcomes also go into the project's report ([completion-report-guide.md](completion-report-guide.md)). The message:

```
Group 1/2 complete — uipath-rpa
  Files: Main.xaml, ProcessInvoice.xaml
  Validation: passed
Advancing to group 2/2…
```

### 2.2a Parts, ledgers and resuming

A build in parts reads [execution-parts-guide.md](execution-parts-guide.md) whole. A one-session build resuming after a pause or a compaction reads its progress file (§ 2.1) and the README's Configuration Answers, takes from a compaction summary only the work after the progress file's last row and confirms it on disk, makes the owning skills' reads again, since a summary carries none of them, and continues at the next file.

### 2.2b Migrate UI targets and test data (extracted genomes)

Before the first UI group, [source-migration-guide.md § Migration preflight](source-migration-guide.md) with the export resolved in 1.3; the UI targets then follow [ui-target-migration-guide.md](ui-target-migration-guide.md) rule 4, each UI group classifying its steps first ([composite-interactions-guide.md](composite-interactions-guide.md)) and listing steps, patterns and helpers in its plan. Where the Stand-ins answer names a system, the selectors and the workflows are tried on its stand-in once every workflow validates, before the live checks are closed off ([stand-ins-guide.md](stand-ins-guide.md)). Report screens, elements, confidence counts, labels, fragile targets (positional indexes, tag-only), live checks left open and placeholder stubs. Test data: once the test project exists, as [test-execution-guide.md § Test data](test-execution-guide.md) states.

### 2.3 Wire handoffs

Component genome: after all groups, connect steps built by different skills (a coded workflow invoking a XAML one, a shared state file, a main entry point), then re-validate the touched files. Process genome: [process-build-guide.md § Wiring handoffs](process-build-guide.md) — every Handoffs row by its mechanism, each Interface checked against the row's data, the solution packed.

## Phase 3 — Validate

### 3.1 Acceptance criteria

Every criterion, component criteria first, cited by its number in its genome; a change build verifies only those its `Approved change` row names, each in the genome its group names:

| Verdict | Meaning |
|---|---|
| Met | Code implements it and a local run confirmed it; cite file and location |
| Met (static) | Code implements it and validates, but the run needs a system or a case not reachable here (live tenant, credentials, an outage of the application); cite file and location, name the blocker once in the report header |
| Partial | Implemented with a gap; name it |
| Not Met | Nothing addresses it |
| Not Verifiable | Nothing the build contains can address it before a run (a manual act, the target environment's setup); never for a criterion the code implements |

A criterion stating behaviour (created, typed, moved, written) is Met (static) when the code builds it. One stating a confirmed outcome ("is checked", "equals", "shows", "is found") needs an assertion that fails on a mismatch, else Partial, naming it. One built as the source does it, which the source's own data or defect fails live, is Met (static) and listed among the live failures to expect, with the reason. Where the owning skill offers a local run (`uip rpa run`, `uip maestro flow debug`, `uip codedagent run`, …), confirm criteria by runs planned by path: one run per path through the automation that the data in hand or the application produces (the main flow, each branch), each run confirming every criterion its path passes and cited by each. Against the application the Live application answer names, run only as far as the Healing pass answer allows ([live-application-guide.md § Runs](live-application-guide.md)), on the application itself, a case the user allowed there included; a case the application gives only when changed or stopped, or that only a stand-in written for the test produces, keeps its static verdict: a stand-in confirms the code against the stand-in. A process the Entity fill question names runs only as its answer allows. A criterion left unrun keeps its static verdict, the answer or the missing case its blocker.

### 3.2 Report

The verdicts go to the user as a list, one line per criterion with its mark and where it is met or what is missing, and a result line counting each verdict. Each Partial or Not Met states what is missing and the change; fix it when the user asks, or at once in an autonomous run, then re-validate the touched files and re-run every local run and test exercising them, since a shared fix can break a Met criterion. A fix that turns a Met criterion worse is undone before another is tried; the report gives the final verdicts.

### 3.2a Cleanup sweep

After the fixes and before the self-check and the hand-off, each project is swept; what an existing project held unused, disabled or empty before the build, and what a template ships so, stays. The lead agent then checks its own projects (§ 3.5).

1. **Configuration, both ways.** A key no workflow reads is removed — unless it holds a setting or constant of the answers: then each activity it governs reads it, and one governing nothing stays, named in the report. A read by a library workflow the project hands its configuration to counts, and a key built at run time (a prefix joined to a value) is read under every name the build can produce. A key read but missing is added from the answers, or the read is fixed when it names the wrong key.
2. **Workflows.** Unused variables, disabled (commented-out) activities and empty `Sequence`s go; a container working through its own settings stays, empty or not (a session scope that closes a connection it is given).
3. **Working files out of the delivered folder.** A scratch project, a copy of a project, a log or a script the build left in the folder the Location answer names, outside the build's working folder, moves to the `scratch/` folder of the working folder, so that the folder holds the projects or the solution, the hand-off folder and the working folder when it lies there.
4. **Gate.** Touched files validated, projects built, and every local run and test exercising a touched file run again; a changed library packs under a new version its consumers take, and the last local gate of § 2.3 runs again. In a migration or a refactor the project's report lists what the sweep removed and added.

### 3.3 Completion report — the hand-off

[completion-report-guide.md](completion-report-guide.md).

### 3.4 Open items for the engineer

Whenever the target environment needs at least one setup step: [open-items-guide.md](open-items-guide.md), one file per project plus the solution's, in the hand-off folder, read by sections: each section headed "every file" and the section of each UiPath service the automation uses.

### 3.5 Self-check and integration review

Before the report the build's claims are checked against the disk: in a one-session build by the lead agent itself, over its own projects, with no reviewer subagent, since a cold reviewer re-reads every project the lead already holds in context, each file reviewed against its source and noted in the progress file as a part's report does it ([execution-parts-guide.md](execution-parts-guide.md) § What a Build Adds item 7); in a build in parts each part's return is checked as [execution-parts-guide.md](execution-parts-guide.md) states in place of the self-check, and the integration review is made by an agent that built none of the projects where the Subagents answer allows subagents, by the lead otherwise.

1. **Self-check**, per project: every planned file exists and validates and every project builds; every activity kind the workflows use (XAML element names, coded activity calls) is in the groups' lists with both sources read (§ 2.2), a missing one read now and its files checked against it; no workflow name, text or Object Repository description cites a record of the run; no working-folder script or inline command the build ran writes a project's source file.
2. **Integration review**, for a process genome once every project is built, read-only: each Handoffs row's mechanism and names, queue names, the argument contract at every invoke (names, directions, types), each project's calling mode against how its callers start it (§ 1.4), and the configuration keys and assets the projects share.

A finding is fixed in its project and the touched files re-validated, or recorded unresolved; none is dropped. An unresolved self-check finding goes in the README's Expected failures; where an integration finding is written: [completion-report-guide.md](completion-report-guide.md), the `integration-check.md` row.

### 3.6 Deploy, on the user's answer

<!--skill-flavor:deploy-on-answer:start-->
Once the hand-off is written, ask whether to deploy: whether and where it goes, and whether it starts running, is the user's call, since the hand-off deploys it in any tenant. The question names the connected tenant and recommends no option. A request that says whether to deploy answers it, one that says to go live takes the option that starts the triggers where offered, and an autonomous run whose request says neither is not asked and deploys nothing. Options: **Deploy, triggers off** (**Deploy** when the open items hold no trigger); **Deploy and start the triggers**, offered only when the open items leave no sign-in, password or cutover to a person, since a trigger firing before them fails its jobs or runs beside the automation being replaced, naming each trigger, its schedule and what it starts; **Not now** — the hand-off is the deployment, and `open-items.md` takes the build to any tenant. A deploy answer: [deploy-guide.md](deploy-guide.md).
<!--skill-flavor:deploy-on-answer:end-->
