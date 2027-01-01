# Execution Guide — build an automation from a genome

The genome says *what* to build, the owning skills know *how*. This is the procedure of every build: a new automation, a rebuild with its source at hand, a change that waits in the genome, small or large. A passage that opens with a condition holds only there:

- **Source at hand:** the export or the projects the Source Map names are on disk. Without them a rebuild is built from the genome alone, its screens as those of an application out of reach.
- **Agents build:** the work passes what one context holds (§ 2.1). "The builder" is this session or an agent it started.

A **rendering** is one source object's steps as text: of an export, what the migration pack's script writes; of a UiPath source, the reading of it on disk, or the workflow file itself. A **group** is the steps one owning skill builds together before the next are begun. What each condition opens to read: [build-guide.md § Read Plan](build-guide.md).

**Done when** all of these hold; a passing build alone is not the end:

1. Every question of § 1.3 is answered and applied: each setting lives where its answer puts it, and every activity it governs reads it from there, since a timeout, retry count or size written as a literal does not change with its setting.
2. Every project validates, analyzes, builds and packs through its owning skill, and every acceptance criterion has its result (§ 3.1).
3. The checks of § 3 are made, and each difference is corrected or stands with its reason.
4. The genome says what was built, and the hand-off folder is written (§ 4).
5. UI targets are checked on the application where it is in reach; where it is not, each has its row of the live checks.
6. A refactor also meets [refactor-guide.md § Done](refactor-guide.md), and the deploy is settled (§ 5).
<!--skill-flavor:coded-app-local-run-done:start-->
7. Each coded app the build creates is set up to run locally, on the external application and records created or on sample data ([platform-resources-guide.md § A coded app's local run](platform-resources-guide.md)), and the README says which.
<!--skill-flavor:coded-app-local-run-done:end-->

**Once the questions are answered the build goes on to the end of this list** and never asks whether to continue. A question that comes up on the way and only a person can settle is put to them when it is found; everything that does not rest on it is built meanwhile.

## 1 — Prepare

### 1.1 Read the genome

The genome whole, a process genome's component genomes before anything else; a missing one: [build-guide.md § Start](build-guide.md). A section the build cannot find is an edit for `uipath-planner`, never inferred: the build stops when it cannot go on without it, and otherwise reports the edit and continues. The SDD and the readiness file beside the genome are read now as answers, design link or not, and so is the preferences file it names; their genome edits not yet made are offered before § 1.2 ([configuration-questions-guide.md § The SDD and the readiness file](configuration-questions-guide.md)).

**Source at hand:**

- The source stands at its path and is the release the genome names. Missing → ask for it. An object the genome names and the source lacks: find the one that does its work, and correct the genome's Source Map with it.
- Another framework's export is read with the migration pack ([source-frameworks-guide.md](source-frameworks-guide.md)): its renderer self-test first, where it has one, since a rendering that leaves something out misleads the builder and whoever checks alike, and a failed test makes every rendering of this export suspect until the renderer is right; then the renderings of every object a run reaches, the target catalog where the automation acts on screens, and the test data. Without the pack, or a pack that has the framework, go on without that part (targets captured live, or placeholders) and say so in the hand-off; another framework's guide never stands in.
- Renderings and catalogs are made from this source in this run, or by the session that has just written the genome. Those found beside an older genome may be of another release and are not read.
- **Secrets.** Search the renderings, and any settings file of the source, for passwords, keys and tokens before anything is built from them or handed to an agent: each is masked where it stands, its account becomes a credential asset, its value goes nowhere.

### 1.2 Look before asking

Gather what the questions rest on, asking nothing yet; what is found never replaces a question.

1. `uip login status --output json`: the session's state is `Data.Status`, never `ExpirationDate` (the current access token's). Record what an expired session blocks: resource refresh, publish, deploy, Test Manager attachments; local init, validate, build, pack and run still work.
2. The runtime host and edit surface, for a flow of items also whether the owning skill's template discovery finds an official REFramework template, with the target frameworks and expression languages they support; the installed packages and versions, and an existing project's declared dependencies.
3. The place for the projects: the genome's folder, never the current working directory when that is another repository; and whether a project of the genome's skill stands there already (`project.json`, `project.uiproj`, `.flow`, `.bpmn`, `agent.json`, `Workflow.json`, `caseplan.case`, `caseplan.json`, `uipath.json`).
4. **Capabilities.** For each capability the genome uses and no answer settles, ask its owning skill how it builds it — its recommended package, connector or API, and the alternatives — never from memory; where it names none, read each package's overview and activity pages.
<!--skill-flavor:capability-discovery-scratch:start-->
   - When that needs a project (the docs an installed package brings, its activity search), create a scratch project through the skill's project-creation step in a `scratch/` folder of the working folder, outside the solution and with no solution registration. Install there the packages the options name, at the feed's latest stable versions; that chooses nothing for the build.
<!--skill-flavor:capability-discovery-scratch:end-->
   - An option's requirement (an extension, an installed application, a connection, a licence, the platforms it runs on) is written as the owning skill or the package's docs state it; one neither states is recorded as not stated.
   - A capability the design rests on and the documentation leaves open is tried in the scratch project before the projects are cut around it.
5. **Deployed libraries.** Search the tenant feed through the owning skill's library search, keyed by the genome's library components and item 4's capabilities. A candidate is read in the scratch project and becomes an option of its question, by package id and version, with the workflows it lacks and the arguments that differ from the Interface; it is recommended for a library component when it lacks none. The result goes to the owning skill, so that its own search asks nothing twice.
6. **Genome gaps** — a source platform's requirement written as the target's, a handoff the target runs another way, a fact the build cannot read, a step handling a secret as the owning skill forbids (command line, clipboard). One that needs a choice is a question with its options. Every other one is stated (where, what is wrong, the fact that shows it, the fix), built as fixed, and corrected in the genome (§ 4).

### 1.3 Ask

[configuration-questions-guide.md](configuration-questions-guide.md) § What a build needs to know: everything the genome, the request and the user's documents do not answer, in one message, before a project is created or a package installed. Whoever wrote the genome may not have had every answer, or no build in mind.

Every later step receives the answers that concern it, an agent's brief included, with those given in this session and those that arrive while it works. The user's rulings along the way, those on source defects included, are dated rows of Decided.

### 1.4 The projects

- **Every project is created through the owning skill's project-creation step,** with the answers (location, target framework, expression language, .NET version, packages and versions) as its flags and dependency list; "pin to installed versions" installs exactly those, never the init defaults.
- **One version of each package serves the whole run,** decided before the first project, since a consumer with a lower version than its library builds and then fails when it runs: the answer's, else the latest stable the owning skill's package guidance names. Answers that name different versions of one package for two projects go back to the user.
- **A project is created in the calling mode its callers use,** since one created in one mode can refuse another (a function made to answer HTTP calls cannot be started as a job): each Handoffs row where the component is To, and each Triggers row that starts it, says how. A component started two ways is built as its owning skill builds that case.
- **A component genome:** one project, named after the genome, XAML and coded files together — except a `uipath-maestro-case` component whose Interface names a case SDD, whose skill creates its own solution and project and is handed that SDD unchanged ([genome-reading-guide.md § Interface](genome-reading-guide.md)).
- **A process genome:** [process-build-guide.md](process-build-guide.md) before anything is created: the solutions the Deployment names, one project per non-test component, one test project for all test components. Where `uipath-solution` is needed and not installed, name it and stop.
- **A flow of items** whose `Decided:` line names several projects makes those: [transactional-execution-guide.md](transactional-execution-guide.md) § Projects from the split answers and § Groups and surfaces, a REFramework consumer created from its template.
- **Retired and folded components:** Notes that open `Retired:` or `Folded into <writer>:` get no project, the handoff between the two is not built, and every output a folded component left is still written, by the writer ([process-build-guide.md § Retired and folded components](process-build-guide.md)).
- **A library:** [library-build-guide.md](library-build-guide.md) before the first project.
- **Into a project that exists** — a reused location, a library updated in place, an `Approved change` row: [existing-project-guide.md](existing-project-guide.md) before the first change. The projects are copied into the working folder first, nothing the genome does not touch is changed or removed, and each changed one packs under a new version.

### 1.5 What the tenant has to hold

Only what an answer allows is created, by this session, in the tenant and folder that answer names: [platform-resources-guide.md § Creating the resources](platform-resources-guide.md). Each stands before the first workflow that uses it is written, since an entity's type exists only once it is installed. Where agents build, this session creates the solution and these resources before it starts the first one; whoever creates the projects installs the entities into them. In a refactor nothing is created or used in the folder the running automation uses, where a test run would take its work. The owning skill's own questions about a resource (a schema to confirm) are the user's too, or in an unattended run take its recommendation.

## 2 — Build

### 2.1 Who builds, and in which order

**This session builds, unless one context cannot hold the work:** a context of 1M tokens of its own holds the build of about 400 KB of renderings, or of about fifty files to write (workflows, flows, screens, agents), however many projects they stand in; one that is smaller or compacts sooner holds less, in proportion. A session that wrote the genome counts as one with a context of its own: where the two together are too much, it is compacted once on the way and goes on from the files (§ 2.5). This session reads what the read plan names for the builder, but for what it has read, and works through § 2.2 to § 2.5.

**For more, agents build,** on a host with subagents: [builders-guide.md](builders-guide.md), read before the first one starts, holds how the work is divided, their brief, and how several work at the same time. Whether agents do it, on which model and how many at once is the user's to say, with the other questions ([configuration-questions-guide.md § Agents](configuration-questions-guide.md)), since it spends their money and their usage limit; a request that names it answers it. A host without subagents, or a user who wants none, has this session build one part after the other.

**The order:** the solution, and in it what the projects share (tables, queues, settings, connections, libraries, each library packed for the projects that use it), then each project after those it starts, so the one that starts the others comes last; builders who work at the same time write each against the other's Interface instead ([builders-guide.md § Dividing the work](builders-guide.md)). A Handoffs row the caller's skill cannot build as written goes to the user before either side is built ([process-build-guide.md § Wiring handoffs](process-build-guide.md)). Say in one message what will be built: each project with its steps and skill, and who builds it. Say in one line when a project is done and which comes next. A library that several projects install is compared with its source (§ 3.2) before those projects are built on it.

**Where an application is in reach,** ask the user to sign in to it first, and to make a connection the answers allow and that does not exist yet.

### 2.2 What every builder keeps to

1. **The owning skill's contract is mandatory,** however large the work. Invoke the skill Components names for a project when you come to that project, pass it `PROJECT_DIR`, and follow its workflow end to end: its mandatory reads, each before the first file of the kind it governs, and its validation loop, validate per file and build per project. A read that misses is made again in the next turn, never dropped. A file above the limit of one read is read in consecutive ranges.
2. **The build adds nothing the genome does not name and drops nothing it names,** but what an answer drops. Where a guide or the user's standards would have it otherwise than a rule of this or the owning skill, put both statements to the user, with the rule recommended, and record the ruling.
3. **Workflows and code are written as files through the owning skill's journey, never generated.** Scripts may loop over CLI commands, write data files no CLI owns, run checks, and make a mechanical change in files that stand; none puts together a workflow (`.xaml`, `.cs`), a code module (`.py`, `.ts`, `.tsx`, `.js`) or a stylesheet, also not by dividing or joining ones that stand: a generator bypasses the discovery of each activity's shape, and its next run takes back every fix. The first files go one at a time, each validated before the next, and the analyzer runs on them, since what it says of names and nesting holds for all to come. After that write several in one message, up to about 60 KB of text, and validate them with one command that prints only the errors.
4. **Activity XML comes from the skill's discovery commands and the installed package's per-activity docs, never from memory,** once per activity kind before its first file. The default XAML settles the **shape** (the class the designer drops, its prefix, attributes against child elements, the version attribute, generic or not), the per-activity doc the **values** (which of several like properties, how a value is encoded). A value encoded as another activity encodes it validates and builds, then fails when it runs. Two things are weaker than both: a card's snippet, since cards go stale and the installed package does not, and another file of the build, since an inert value validates as cleanly as a working one. A doc or tool [package-doc-errata-guide.md](package-doc-errata-guide.md) corrects is read with its row, which decides. Write each kind into `shared.md` (one of several builders: into its own `shared-<N>.md`), a line each, once both sources are read: a compaction takes the memory of it, and a kind in the output that is not listed was written from memory (§ 3.1).
5. **What is shared has one home, listed and built first, unless the Shared steps answer says otherwise.** Before the first workflow write `<WORK_DIR>/shared.md`: every value more than one workflow uses (a status, a limit, a wait, a field, sheet or column name, a format, a text that is written and compared, a value worked out from a setting), and every piece of work more than one does (reading the settings, signing in, restarting, the picture and the mail about a failure, the retry around a call). A value's home is a setting or a global constant, a piece of work's a workflow; work that two projects share stands in a library they both install, as the Shared steps answer says, and a value belongs there when that library exists. A value alone makes no library: between two projects it is a setting, or a constant each of them holds once. Inside a project "on each activity" is no home, and work written once per project is none unless that answer says so. What turns out to be shared later is added the same way. Only what each project must hold itself, such as a template's framework, is copied.
6. **Settings.** A setting stands where its answer puts it, an asset where Platform Dependencies lists one, read once per job; a constant stands in the project once. A setting with a value per environment is built with this environment's, and the setup list carries the others. One left empty is guarded as [configuration-questions-guide.md § Guarding empty settings](configuration-questions-guide.md) states. An account's name goes into a credential asset, its secret nowhere ([genome-reading-guide.md § Platform Dependencies](genome-reading-guide.md)).
7. **Orchestrator folder.** Each activity that reads or writes an Orchestrator resource takes its folder from a configuration value: the resources' folder for local runs, since a local run has none (`A folder is required for this action`, error 1101), and empty in the delivered package, where it means the job's own. A folder name left there sends every job to it, and a pack passes either way, so before the last pack search every RPA project for that folder's name. A flow step's folder stays as `uipath-maestro-flow` writes it.
8. **Names and texts are for the developer who maintains the project and has no working folder:** in the business's words what a step does and, where the name does not show it, why. They cite no question, finding, decision or part of this build, no step number of the genome, and no source id or line. A step that is there because of a decision, a source defect, or a limit of the target carries an annotation with that reason (`Stops instead of posting again: the source posted a second time after a timeout and duplicated the invoice.`). An Object Repository element's description names its source by design ([ui-target-migration-guide.md](ui-target-migration-guide.md) rule 2). No name in a deliverable carries a product term of the source platform.
9. **A call to another component is written against its contract,** and so are its tests' fixtures: the genome's Interface until the other side is built, then its entry points and schemas as built, a library's packed surface. Every out-argument the Interface declares is given a value at the start and on every way out, since one a branch leaves empty validates and the caller reads nothing. A shape the caller's author invents passes the caller's tests whatever the other side sends. A call that hands its arguments over as one dictionary is checked key by key, since neither validation nor build reports a misspelt one.
10. **What the genome leaves to the build is settled before the step that rests on it.** An SDD Build Assumption: the skill its entry names confirms it, and where it does not hold, the entry's `instead:` is built. A reading checked against the application: look, where it may be looked at; otherwise build the reading, and its check is a row of the live checks.
11. **What the owning skill cannot build as designed** (a trigger linked to its process, a field's type, a step's outcome) goes to the user when found, never replaced unasked: keep the design and hand the missing piece over as a step of the setup list a person completes after the deploy (Recommended), or a stand-in named with what it changes (a text field for a choice set takes any value). Until answered, and with nobody to ask, the design and that step stay; a flow that should start a job and not wait for it is built in its waiting form ([process-build-guide.md § Wiring handoffs](process-build-guide.md)).
12. **A question that decides what is written, sent, paid or skipped, and that neither the genome nor the source answers,** is never settled by the build. Where a step waits for it, the run fails at that point with the question as its message, so that nobody takes the rest for the whole automation.
13. **Nothing outside the build is touched.** No tenant write no answer allows; windows, processes and files that were there before are left alone. Delete nothing but what you made yourself, one file or empty folder at a time, by its name: a recursive or wildcard delete takes the user's files when a variable is empty or a path is wrong.

**Source at hand,** also:

14. **The steps come from the source; what a person decided comes from the genome.** Anything else on which the two differ is a mistake in one of them: look at the object itself, and correct the genome when it is wrong (§ 4). What the source does is built as it stands, an oddity the genome does not mention too, which goes to the user with what it does to one real case. Where the genome states a behaviour that the source's flow only fails to give (a loop that never tests its new value, a flag never reset), the genome's sentence was approved and the fault was not: build what the genome says, and tell the user of both.
15. **Read a rendering for what it does not say.** A value it leaves empty is one it does not show, never one that is not set: read it in the source object with the source guide's command, before the file that needs it is written. A check or an action with no timeout of its own waits the source platform's default, not the activity's. Look at a parameter's unit, and at which of two filled ones wins. A check whose failure the source ignores is a decision or an optional wait, not a stop. A value bound to something built in (the run's date, the user's folder) is worked out when the run starts, never taken from a stored default.
16. **A workaround the source needed for its own platform is not behaviour:** build the result the step states.
17. Names, messages and folders follow [source-migration-guide.md § Source steps that are not UI actions](source-migration-guide.md) and the Source fidelity answer; a refactor's follow [refactor-guide.md § The contract](refactor-guide.md). **The `Built from` annotation:** a workflow, step or activity whose name or place differs from its source object's (renamed, moved, absorbed, merged, or one part of a split) names each source object as the source writes it, with its folder path where the source has one and never its id: `Built from Invoices/Post invoice`, then the reason where the name does not show it. A coded file carries it as a comment on the class or method. It travels with the project, which the hand-off folder does not, and a later build into these projects finds its workflows by it ([existing-project-guide.md](existing-project-guide.md)).

### 2.3 Screens

[ui-verification-guide.md](ui-verification-guide.md) before the first UI activity; a composite interaction the genome or the source bundles into one step is built as its pattern, never as one activity ([composite-interactions-guide.md](composite-interactions-guide.md)).

- **Source at hand:** its recorded targets are translated, registered in the Object Repository and linked: [ui-target-migration-guide.md](ui-target-migration-guide.md) rule 4. Those of a UiPath source are carried over as [refactor-guide.md § The contract](refactor-guide.md) states.
- **No source, the application in reach:** each target is captured there ([live-application-guide.md](live-application-guide.md)); what a step parses is read from the screen first, in every form shown, and the parsing tried on it.
- **No source and no application:** the owning skill's placeholder target, each with its row of the live checks.

**Link the first files early, and at the end of every part:** a build stops at validation errors before any analyzer rule runs, and an unset target is one, so a single unlinked file hides every analyzer finding of the project, and all later files repeat what the first got wrong. A file that cannot be linked yet is left out of a scratch copy of the project, whose build shows the findings on the rest.

### 2.4 Runs

- **As far as the answers allow, and no further:** outside them nothing is submitted, saved, sent or confirmed. Runs use the application or the stand-in, copies of the user's files and the test recipients an answer names, since settings and data hold real addresses.
- **One run per path the data in hand or the application gives, on as few items as show it:** the normal course, a second run after it, each branch and failure that can be caused from outside the project. The normal course takes:
  - **where one run takes every item that waits** (a robot): two items until it works, its input cut to them, since a step can pass once and fail the second time; all the data once, after the last correction;
  - **where each item starts its own run** (a flow, a process, a case, an API workflow): one item per path, after the last correction too;
  - **where the answers vary** (an agent): its evaluation set, in one go.
- **A path within one part of a project is run on that part alone,** with test inputs, where the owning skill can start it. One that only computes, parses or checks gets a case whose result the genome or the source gives: a value compared as text still builds.
- **Each run settles every rule it passes,** and none is run again for a criterion's wording.
- **Read in the code, not run:** a case that needs a project changed beyond its settings, a faked value or an invented screen, since a run of anything but what ships never counts as *run* (§ 3.1), and a failure that could lock an account or reach somebody.
- **The other cases are prepared together once the normal course works,** and run one after another, as many to a command as end within four minutes, their waits and retry intervals cut by an argument or setting, with a line per case: how it ended and what it left behind. What only a run on this machine needs is never a change to the project.
- A REFramework consumer has one invented item driven through each exit ([reframework-build-guide.md § REFramework at build](reframework-build-guide.md)); a refactor runs its characterization tests, written before each step's logic ([refactor-guide.md § Characterization](refactor-guide.md)); a coded app is run, each screen captured in each theme and looked at ([platform-resources-guide.md § A coded app's local run](platform-resources-guide.md)). One that could not be run is in the README as not tried.
- What a run changed in a system or a store is noted with how to undo it, and nothing is undone unasked.

### 2.5 State on disk, and going on after a pause

**Each validated batch is written down before the next is started,** in one message: its lines of Steps in the README of the hand-off folder ([handoff-guide.md](handoff-guide.md)), each step and each source object with the file it stands in, and the live-checks rows ([ui-target-migration-guide.md § Verifying targets](ui-target-migration-guide.md)). Nothing announces a compaction, so what is on disk stays at most one batch behind the work. A pause is taken at a clean point: the operation in hand is finished and written down, and nothing new started.

**After a pause or a compaction,** read those lines and the genome, where the answers are, take from a summary only the work after the last of them and confirm it on disk (the files changed since validated, the links in them counted), make again the reads the remaining files rest on, since a summary carries none of them, and go on at the next step without a line. Always: § 2.2 to § 2.5, and the owning skill's reads for the kinds of file still to write. Of the source: the renderings of the objects not built yet. A guide on one subject, such as screens, credentials or the hand-off: before the next file that has to do with it. Everything at once can fill the context again before a file is written.

The looks at the disk one step needs go out in one message. Print little: a script's output is a line per failure and a summary; a listing, search or log longer than about 150 lines goes into a file, of which the needed lines are read.

### 2.6 Join the projects

A component genome: once all parts are built, connect steps built by different skills (a coded workflow invoking a XAML one, a shared state file, a main entry point) and validate the touched files again. **Several projects:** [process-build-guide.md § Wiring handoffs](process-build-guide.md): every Handoffs row by its mechanism, then § 3.3.

## 3 — Check

The checks compare the build with what it was made from, and whoever compares does not rely on what the builder remembers. Where agents built, first hold each return against the disk: every file it names exists, every step and object it was given is done or listed as not done, the packages are newer than the last change. A return is a claim.

### 3.1 The genome against the projects

Go through the genome statement by statement against the finished files: every step, rule, message, file, setting and decision is built as written. Every acceptance criterion but a withdrawn one gets its result, by its number, a change build's only for those its row names:

| Result | Meaning |
|---|---|
| run | the code does it and a run on the real system or its test copy showed it |
| read | the code does it and validates; what kept it from being run is named once. One tried on a stand-in alone stays here, with "tried on a stand-in": the build wrote both sides |
| not met | nothing does it, or only in part: what is missing |

Where agents review (§ 3.2), their tables give these results; the rest of this section stays this session's.

A criterion that states a confirmed outcome ("is checked", "equals", "shows", "is found") needs an assertion that fails on a mismatch, otherwise it is not met. One the source's own data or defect fails live is **read**, and stands among the failures to expect. One that only a manual act or the environment's setup can meet is named as such, and is no fault of the build.

Then the other way round: every condition, message, file and default in the projects stands in the genome or the source; one that stands in neither goes out, or to the user as a question. Every activity kind the workflows use has had both its sources read (§ 2.2 item 4): a missing one is read now, and every file written without it is held against it. No file was put together by a script (§ 2.2 item 3): look through the scripts in the working folder, the commands that were run and the scripts each agent names for one that wrote a project file. A file made so is gone through activity by activity against both sources.

### 3.2 The source against the projects

**Source at hand,** agents that built none of it review the build, once everything is built, joined and packed, a library that several projects install before they are built on it: [builders-guide.md § The agent that reviews](builders-guide.md). They list what they find and correct nothing. In a change build they review the steps its row names. Without subagents, or where the user wants none, this session makes the review, each step opened again beside what was built from it, since what a builder remembers is its own reading.

**Then this session settles each finding.** Before it corrects the first, it writes all of them, with the tables of criteria, into `<WORK_DIR>/review.md`, and marks each there once it is settled. A finding is a claim: the place it names is opened first. One that changes what somebody gets, sees or has to do, in a case that can happen, is corrected as the owning skill says; the others stay, each with its reason. A fault the source has too stays and goes to the user (§ 2.2 item 14). A selector is corrected in its Object Repository element and the activities linked to it are linked again: a run takes the element's text, so one typed into the workflow alone validates, builds and then fails.

Read the Object Repository back: every control recorded for a step that was built has its element, which holds each criterion of the recorded locator or says why not; every target slot, a verification's included, is linked to one (what the guides build without a target stays without) and holds the same text, and no address of the recorded environment is left in a selector or a screen.

### 3.3 Several projects against each other

Each Handoffs row against what both sides declare: its mechanism, the name that is started, every value's name and type, which are required, how the caller starts it (§ 1.4); each shared table, queue, configuration key and asset against what every project writes and reads. Follow one case of the genome from the first project to the last with the values as they arrive. Two pieces of work or two values that should be one get their home (§ 2.2 item 5). Where agents built, this session makes this check, since it built none of them.

### 3.4 Clean up

Each project is swept once: by this session where it built, after its corrections; otherwise by its builder before it returns, and one that several builders share by the last of them, once it has joined the parts. Item 4 is always this session's.

What an existing project held unused before the build, and what a template ships so, stays.

1. **Settings, both ways.** A key no workflow reads is removed, unless an answer or the genome put it there: then the activity it governs reads it, and one governing nothing stays and is named to the user. A read by a library workflow the project hands its configuration to counts, and a key put together at run time (a prefix joined to a value) is read under every name it can take. A key read but missing is added, or the read corrected when it names the wrong one.
2. **Workflows.** Unused variables, disabled activities and empty sequences go; a container working through its own settings stays, empty or not (a session scope that closes a connection it is given).
3. **Files.** A scratch project, a copy, a log or a script left in the delivered folder moves into the working folder. Context files a skill writes for its own use are not left in a project, whose package would ship them.
4. **Secrets.** Search the delivered projects once for the secret values found in § 1.1.
5. **Names and texts.** Search them for what § 2.2 item 8 forbids: a question, finding, decision or step number, an id or line of the source, a product term of the source platform.

### 3.5 What only the applications can show

- **A system to stand in for** (an answer names it): once the corrections are made, an agent that built none of the automation tries it: [builders-guide.md § The agent that tries a stand-in](builders-guide.md).
- **The application in reach:** the open rows of the live checks are closed on it, as far as the answers allow ([live-migration-guide.md § Live healing pass](live-migration-guide.md); without a source, [live-application-guide.md](live-application-guide.md)). It has one user at a time.
- **Out of reach:** each stays a row of `live-checks.md`, with a section for every system outside UiPath the build relied on and could not try.

### 3.6 Correct and close

Corrections are this session's; it opens the files a change needs and no other. A fix that makes a met criterion worse is undone before another is tried.

Once all corrections are in, two things are run, once each:

- **What a correction can have changed:** each path whose own steps, messages or values it changed, on its workflow alone where that shows it. Every other path keeps its result, also where the entry point or framework changed.
- **The robot's normal course on all the data in hand,** also after two items showed the correction.

Then close: every linked activity and card compared with its Object Repository element and screen ([ui-target-migration-guide.md § UI targets](ui-target-migration-guide.md), linking rule 2); each library that changed packed under a new version, which its `project.json` names too since the next pack takes it from there, its packed surface looked at, and installed in the projects that use it; every project that changed, or installs a library that did, analyzed, built and packed; last the solution packed again. The same after every later correction, one the user asks for after the final message included, with the genome and every file of the hand-off that states what changed.

## 4 — Hand over

**The genome is brought, in place, to what was built,** so that it reads as a description of the automation and can be built again from nothing: a line the build did otherwise is rewritten where it stands and listed in the README with what it said before, since the user approved the old wording; in a rebuild Differences from the Source says why; a choice the build took that somebody maintaining it would ask about is a row of Decided with its reason, one taken with nobody to ask included; an `Approved change` row that was built comes out. A rule, a recipient or an outcome changes only on the user's yes. An edit that is `uipath-planner`'s (a retired skill name, an object of the source the genome does not cover, a wrong target for a component) is offered in the final message, and on a yes all go as one request headed "Findings from `uipath-genome`", with the genome's path and the yes quoted. Nothing of the build itself goes into the genome. A genome the request keeps read-only stays as it is, and the README lists each line to correct. Where an SDD or a PDD stands beside the genome, `uipath-planner` writes them in line ([existing-project-guide.md](existing-project-guide.md)).

**The hand-off folder** is written as [handoff-guide.md](handoff-guide.md) says, its `open-items.md` as [open-items-guide.md](open-items-guide.md) does.

**Read it back:** search the projects once for every name, path, version, count and value the genome, the folder and the final message state, and correct what the projects do not show.

## 5 — Close

The final message opens with the state in numbers: how many acceptance criteria a run showed, how many are only read in the code, how many are not met; how many live checks are open; how many steps come before the first run. Then: what was built and where; each line of the genome that was corrected, what it said and what it says now; in a rebuild what differs from today; what the runs showed, each acceptance criterion not met, what was not tried; each choice taken without an answer and each question still open, with what the build does until it is answered; what the user has to do first; the paths of the genome and the hand-off folder. It does not claim that results match the source's: reading is no comparison of two runs.

It ends with the deploy question, unless the request answers it: [deploy-guide.md](deploy-guide.md). Only the user's answer deploys anything.
