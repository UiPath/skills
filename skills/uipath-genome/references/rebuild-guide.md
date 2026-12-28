# Rebuild Guide — `build` on a genome with its source at hand

The genome says what the automation does and how it is set up on UiPath, with the user's approval; the export or the projects its Source Map names show how each step was carried out. The build reads both, and takes values, targets and texts from the source. "The builder" is this session, or an agent § 2 starts for larger work. The build leaves the genome as a description of what was built and, in the hand-off folder, what belongs to this build: its record, what to set up, and what to check on the real applications.

A **rendering** is one object's steps as text: of an export, what the pack's script writes; of a UiPath source, the reading of it that is on disk, or the workflow file itself. This guide takes the place of [build-guide.md](build-guide.md) and its read plan; the Critical Rules of [SKILL.md](../SKILL.md) hold.

## Read Plan

| Who and when | Condition | Read |
|---|---|---|
| this session, start | — | the genome whole, with the files Components links; [configuration-questions-guide.md](configuration-questions-guide.md) § One list of what a build needs to know, which names the rest |
| this session, start | another framework's export, nothing built yet, and no renderings of it on disk | [source-frameworks-guide.md](source-frameworks-guide.md) § Other frameworks — the framework migration pack, its items 1 and 2, and § When the pack does not answer; then the pack's script writes the rendering of every object a run reaches |
| this session, start | another framework's export, nothing built yet, the automation acts on screens, and no complete target catalog is on disk | the pack's source guide § UI Target Locators, whose command writes the catalog. A locator it leaves open, because the source reads it from a settings table, a constant or an argument, is looked up there and written into the catalog |
| builder | — | what its brief names (§ 2) |
| builder | a UiPath source, or a request that asks for a refactor | [refactor-guide.md](refactor-guide.md) § The contract, § Characterization and § Deployed State; § Run modes when Conditions of the Build asks for them. The genome's Decided and Differences from the Source are its plan, and Messages, Files and Reports its kept outputs: no other plan is written |
| builder | several components | [process-build-guide.md](process-build-guide.md) whole: the solution, the hand-overs, a component retired or folded into another |
| builder | it builds test cases | [test-execution-guide.md](test-execution-guide.md) whole; the test-case questions it names are answered in Conditions of the Build, or by what the owning skill recommends |
| builder | its project is a coded app or an action app | [platform-resources-guide.md § A coded app's local run](platform-resources-guide.md) |
| builder | a step carries a Decision Capture block, or a component's Interface names the SDD it is built from | [genome-reading-guide.md](genome-reading-guide.md) § Components and § Interface |
| builder | a real application is in reach (Conditions of the Build); a stand-in is none | [live-application-guide.md](live-application-guide.md); [live-migration-guide.md](live-migration-guide.md), before the first target |
| builder | a project is a REFramework consumer (its Type) | [reframework-build-guide.md](reframework-build-guide.md), before that project's first file |
| this session, before the first workflow that uses one is written | Conditions of the Build names resources that may be created in the tenant | [platform-resources-guide.md](platform-resources-guide.md) § Creating the resources |
| whoever tries the stand-ins, after the check (§ 3) | Conditions of the Build names a system to stand in for | [stand-ins-guide.md](stand-ins-guide.md) |
| this session, once every correction is in the projects | the automation is to run on a stand-in | [stand-ins-guide.md](stand-ins-guide.md) § The automation on the stand-in, step 3, and § Running the cases |
| this session, before the live checks | they are to be done on a system that can be reached now, in a first build or later | [live-application-guide.md](live-application-guide.md); [live-migration-guide.md](live-migration-guide.md) § Live healing pass |
| builder | an `Approved change` row waits | the projects and workflows the change touches, in place of the renderings, the target catalog and the pack's guides; [existing-project-guide.md](existing-project-guide.md) whole |
| builder | Platform Dependencies holds a Data model objects table | [data-model-objects-guide.md](data-model-objects-guide.md), the sections it opens with |
| this session, end | — | [ui-target-migration-guide.md § Verifying targets](ui-target-migration-guide.md), for the live checks' rows and columns; [open-items-guide.md](open-items-guide.md) by sections: each headed "every file", those of the UiPath services the automation uses, and § Cutover where the old automation is still in use, a refactor's by [refactor-guide.md](refactor-guide.md) § Cutover |
| this session, end | the user wants it deployed | [deploy-guide.md](deploy-guide.md) |

A builder makes the brief's reads all at once, since one file after the other carries everything read so far through every step.

## Steps

### 1. Start

[build-guide.md § Start](build-guide.md#start) says what has to hold. Then, before the first build, the source is at its path and is the release the genome names. Missing → ask for it. Nobody has it: [new-automation-build-guide.md](new-automation-build-guide.md) builds from the genome alone.

**An `Approved change` row waits:** the finished projects hold the steps, and the source is not needed. Build into them what the row names; Step 3 then covers what it touches, to the end of the run, with the copy the builder made of the projects before it changed them in the source's place. Where the automation is deployed, the setup list then holds its upgrade ([open-items-guide.md](open-items-guide.md) rule 11); where nothing is deployed yet, its steps are corrected in place. The live checks gain the rows of what changed and keep every row still open.

**A system can be reached now that could not during the build,** and the user wants the live checks done: ask which instance it is, whether the robot may run there and with which data, or only be looked at. In place of Steps 2 and 3, close the open rows on it as [live-migration-guide.md § Live healing pass](live-migration-guide.md) says, an element of the Object Repository standing for its spec entry: the read-only rows first, then the `run` rows the answer covers, once the steps of the setup list they need are done. The projects already name the real system, so nothing in them is switched over; a stand-in's copy takes no part. Corrections go into the projects, with the new versions and packages Step 3 asks for. Where the system does something neither the source nor the genome knows, and it decides what is written, sent, paid or skipped, the user says what follows, with a dated row in Decided. The README of the hand-off folder then says what was confirmed, on which instance and when, and names the last decision the projects now hold.

### 2. Build

**This session builds,** also when it wrote the genome, as long as it holds the work: renderings of the reached objects up to about 250 KB, for a context of 1M tokens, in proportion for a smaller one or one that is already part full. It makes the reads of the brief below, but for what it has read already.

**Above that, agents build,** on a smaller model of your family but never its smallest; with none between, on your own. One for each 250 KB or so, each with whole objects that call each other and a live-checks file of its own, joined in Step 4. Never one per workflow or screen: every builder makes the same reads before its first file. A host without subagents builds here, one part after the other.

**For several builders,** this session first writes `shared.md` from the genome: its entries (below) with who builds each, the parts, and every file one part calls in another, with its argument names, directions and types. Each builder adds what it finds in its own part to a list of its own, `shared-<N>.md`, and keeps its lines of Steps in a file of its own too, joined in Step 4. Then:

1. **The first builder lays the ground.** It creates the solution and the projects, with one version of each package for all of them, since a consumer with a lower version than its library builds and then fails when it runs; the shared workflows, the libraries and the configuration the others use; and, of every file one part calls in another, a stub with its arguments and nothing else. It validates and builds that, packs the libraries, leaves a copy of the projects in `<WORK_DIR>/ground/`, writes `<WORK_DIR>/ready.md`, which names what stands, and goes on with its own part. This session starts the next builder once that file is there.
2. **Then they work at the same time, at most two running at once,** also inside one project. Each writes and validates only the files of its own objects, named after them, and changes no argument another part calls without saying so in what it returns.
3. **What touches the whole project is done by one of them at a time,** for its own files, once these are written: registering and linking targets, since a target is looked up first and created when missing, and two at once create it twice; installing a package, since every file is compiled against it; and any other change of `project.json`, the solution or a file the parts share. Whoever does it holds the lock: `mkdir "<WORK_DIR>/build.lock"` succeeds for one alone, another tries again until it does, and `rmdir` frees it. This session frees one that a builder left when it returned.
4. **Nobody builds the project itself meanwhile,** since a build takes every file, the unfinished ones of the others included, and reports no analyzer finding while one target is unset. For the findings on its own files, a builder builds a copy: the project of `ground/` with its own files, `.objects` and `project.json` as they now stand.
5. **The last one to finish joins the parts.** Each builder ends by writing `<WORK_DIR>/done-<N>.md`, what it returns, while it holds the lock. The one that then finds the file of every other part there holds each call between the parts against both sides, keeps one of two helpers written alike, and analyzes, builds and packs every project.

**Where an application is in reach,** ask the user to sign in to it before the builder starts, since the builder asks nobody, and name the open window in the brief. Of several builders only the first explores and probes, one at a time on the screen, before it writes `ready.md`; the others read its notes.

**The brief is this text, filled in.** Its reads are complete: add none, and name no file of an owning skill. An overview of the source (its profile, its cards, its list of settings) is no rendering of an object: what the build needs of one goes under Yours, with what only you know (a limit of the machine, what the user said about the build).

```text
You build <ALL | PART <N>, the first | PART <N>> of <a migration | a refactor | a test suite> in <ROOT>. Work with absolute
paths, write nothing outside <ROOT>, and delete nothing but what you made yourself, one file or empty folder at a time, by its name.

Read in one message:
- <GENOME_MD>, <the file of each project you build, where Components links one>, <OBJECT_RENDERINGS, one per object you take over>, <TARGET_CATALOG, only the elements those objects act on>
- <one of several builders: <WORK_DIR>/shared.md and each shared-<N>.md there>
- in <SKILL_DIR>/references/, whole: rebuild-guide.md
- <the automation acts on screens: there, whole, composite-interactions-guide.md, ui-verification-guide.md>, <and an
  export's targets are translated: ui-target-migration-guide.md, selector-translation-guide.md,
  selector-translation-<web, sap, desktop: those of the applications>-guide.md, offline-definition-workarounds-guide.md>
- <a UiPath source, or a refactor asked for: there, refactor-guide.md § The contract, § Characterization, § Deployed State,
  <and § Run modes>; the Object Repository, data files and libraries of <SOURCE_PROJECTS> are carried over as it says>
- <several components: there, whole, process-build-guide.md>
- <it builds test cases: there, whole, test-execution-guide.md>
- <an application is in reach (Conditions of the Build), a stand-in is none: there, whole, live-application-guide.md and
  live-migration-guide.md; explore <INSTANCE> before the first target, within <what the user allowed there>>
- <an Approved change row waits: <WORKFLOWS the change touches>, in place of the renderings, <TARGET_CATALOG> and the pack's
  guides, and there, whole, existing-project-guide.md>
- <Platform Dependencies holds a Data model objects table: there, data-model-objects-guide.md, the sections it opens with>
- <a project is a REFramework consumer: there, whole, reframework-build-guide.md>
- <a coded app or an action app: there, platform-resources-guide.md § A coded app's local run>
- <a Decision Capture block, or a component built from its SDD: there, genome-reading-guide.md § Components and § Interface>
- there, by section: source-migration-guide.md § Credentials and § Source steps that are not UI actions;
  new-automation-build-guide.md § What the build keeps to, but for its items The projects are the genome's, Screens and Runs
- <another framework's export: <PACK_DIR>/<FRAMEWORK>/selectors-guide.md (its rules and the sections of <TECHNOLOGIES>), and of
  <PACK_DIR>/<FRAMEWORK>/source-guide.md § Expression Translation and § Framework Pitfalls: a function, a loop or an
  empty value there is not always what the same word is in .NET>
The guides also serve larger builds. Where one names a table of source facts, read the object's rendering; where it names a
configuration answer, the genome's Conditions of the Build, Components and Decided hold it; its correspondence table is
Steps in the hand-off's README, its live-checks files are the one <LIVE_CHECKS_FILE>, and every other report is what you return. The
source's names and shape are kept where UiPath's way does not differ, unless the genome says otherwise; a refactor takes the
genome's. Keep a target spec, a link table or a registry only where it helps you. Open no guide that is not listed here.
Then invoke <OWNING_SKILLS> and build as each says: what to read of a skill and of the package docs, and when, is the
skill's to say. With each package doc you read and each tool
you use, read its row of <SKILL_DIR>/references/package-doc-errata-guide.md: some docs are wrong where nothing reports it.
Open no other file of the pack, except the one section of that source guide for a line of a rendering that stays unclear.

Then write, every workflow with its own Write call. The first few go one at a time, each validated before the next, and
the analyzer runs on them: what it says of names and nesting holds for every file still to write. After that, write the
workflows of a project together, several Write calls in one message (up to about 60 KB of text), and validate them with
one command that prints only the errors: every message carries all that was read before it. If your context is compacted,
make the reads above and the skill's again before the next file: a summary carries none of them.

Yours: <PROJECTS, each with the objects it takes over>, in <PROJECTS_DIR>. Working folder: <WORK_DIR>. Your lines of Steps go
into <the README of the hand-off folder | steps-<N>.md>. In the tenant: <what was created, and its folder | nothing>.
Keep to § 2 Build of rebuild-guide.md, from "What the builder keeps to" on<, and to its paragraph "For several builders">. Once a
project's workflows validate, analyze, build and pack it<, as that paragraph says>. Run none, the read-only
contract probe aside where an application is in reach: its settings hold the real addresses, and its mail goes out from
this machine's mailbox. Another agent compares it with its source.
Ask nobody. Return: what is built and validates; where you had to differ from the export or the genome, and why;
each question that decides what is written, sent, paid or skipped, with what each answer does to one real case; and what
has to be set up before the first run that the genome does not name (a package, a folder, a screen size, the robot's logging
level).
```

A question it returns goes to the user, unless the source or the genome answers it. The answer goes back to the builder only when a part was left unbuilt for it; any other change this session makes in Step 3, since a builder called back loads everything it carries again.

What the builder keeps to, libraries first, each packed for the projects that use it, then the processes in the order work passes through them:

- **The steps come from the source; what a person decided comes from the genome.** Anything else on which the two differ is a mistake in one of them: look at the object itself, and correct the genome in Step 4 when it is wrong. A value a rendering leaves empty is one it does not show, never one that is not set: read it in the source object. A check or an action with no timeout of its own waits the source platform's default, not the activity's; a check whose failure the source ignores is a decision, not a stop; and a value bound to something built in (the run's date, the user's folder) is worked out when the run starts, never taken from a stored default.
- **What is shared is listed first and built first.** Before the first workflow, write `<WORK_DIR>/shared.md`, unless it is already there, from the genome and the renderings: every value that more than one workflow will use (a status, a limit, a wait, a field, sheet or column name, a position in a form or sheet, a format, a text that is written and compared, a value worked out from a setting, such as the host in an address), and every piece of work that more than one will do (reading the settings, signing in, restarting, saving a picture, the mail about a failure, the retry around a call). Each gets one home, which is one file: a value a setting or a global constant, a piece of work a workflow. What two projects share stands in the library they both install: a piece of work as an activity, a value as a constant of a public class in a code file, which their expressions read. "In each project" and "on each activity" are no homes. The homes are written before the workflows that use them, and what turns out to be shared later is added the same way. Only what each project must hold itself, such as a template's framework, is copied.
- **Configuration answers come from the genome** (Conditions of the Build, Components, Configuration Questions, Decided). An account's name goes into a credential asset, its secret nowhere.
- **Each validated batch is written down before the next is started,** in one message: its lines of Steps in the README of the hand-off folder ([handoff-guide.md](handoff-guide.md)), each step and each old object with the file it stands in, and in the live-checks file the rows [ui-target-migration-guide.md § Verifying targets](ui-target-migration-guide.md) names. A builder that stopped or was compacted goes on with the first part that has no line.
- **What the source does is built as it stands,** an oddity the genome does not mention too, which is returned with what it does to one real case. A question that neither the source nor the genome answers, and that decides what is written, sent, paid or skipped, is never settled by the build: everything that does not depend on it is built meanwhile.
- **The tenant is not touched** beyond what the genome says the user allowed.

### 3. Check in three directions

1. **Source to projects:** object by object, every rule, text and failure path is built.
2. **Genome to projects:** every rule, message, file, setting and decision is built as written, and each acceptance criterion gets its line in the README, by its number: **run** (a run showed it; one on stand-ins is named so), **read** (the code does it, with what kept it from being run) or **not met** (with what is missing).
3. **Projects to both:** every condition, message, file and default in the projects stands in the source or in the genome. One that stands in neither goes out, or to the user as a question; a log line an owning skill's rule or [source-migration-guide.md § Source steps that are not UI actions](source-migration-guide.md) asks for stays.

**The first direction is a step of its own, made by an agent that built none of it,** once everything is built, joined and packed and before anything is handed over: on the model § 2 gives a builder, one for each 250 KB of renderings or so. Without subagents this session makes it. Its brief: "You built none of <PROJECTS_DIR>. Compare it with its source as <SKILL_DIR>/references/rebuild-guide.md § 3 says, from 'Each rendering is opened' to the end of the list's form, and write <WORK_DIR>/<check.md, or check-<N>.md>. Read in one message: <GENOME_MD> with the files Components links, <OBJECT_RENDERINGS>, the workflows, code files and settings in <PROJECTS_DIR>, <SKILL_DIR>/references/source-migration-guide.md § Source steps that are not UI actions, <of another framework's export: the pack's source guide § Expression Translation and § Framework Pitfalls>. Work with absolute paths, run no workflow and ask nobody. <This session built: Correct nothing and change no other file. | Agents built: Once the list is complete, settle each difference as that section goes on to say, with <OWNING_SKILLS><; of several: only while you hold the lock of § 2, then write `Settled` under your list, and close the build where the list of every other part has that line>.> Return how many differences the list holds<, and what became of each>." Nothing is corrected before the list is complete. Several agents write their lists at the same time, at most two running at once, since that only reads; they correct one after another, by the lock.

Each rendering is opened beside what was built from it, and compared:

- **Object by object:** every rule and condition, the order of the steps, every default, wait, count, computation and failure path, every value stored, handed on or put out, and whether each value really travels from one workflow to the next. An activity whose package doc says it does otherwise than the old step (which row it takes, what it counts, when it fails) is a difference too, not a row for the live checks.
- **Text by text:** every text the objects write or compare with, log lines included, searched in the projects with one command. One that is missing, or stands at another point or level, is a difference.

What the genome decided is no difference. `<WORK_DIR>/check.md`, for each later part `check-2.md` and so on, is a numbered list: each difference with both places, the object and its line, the file and its line, and what it does to one real case. When something fails, what is skipped, what one failure takes down with it, an order, a wait, an output or a log line counts as much as a rule. Under the list stands which lines of which rendering were compared. A finished rebuild of a few objects holds ten to twenty such differences, most of them small: a list of two or three, or an object dismissed in a word, means that it was not compared.

**Then each one is settled,** by this session where it built, by the agent that compared where agents built, since a builder called back would load everything again. One that changes what somebody gets, sees or has to do, in a case that can happen, is corrected as the owning skill says, and every file changed is validated. The others stay, each with its reason in a few words. The line says which. A selector is corrected in its Object Repository element, and the activities linked to it are linked again: a run takes the element's text, so one typed into the workflow alone validates, builds and then fails. A part without that file is not checked, and it is not handed over.

For the other two directions whoever settles goes through the genome, and through `shared.md` once more: one search over the projects shows which value is still typed, and which piece of work still stands, in more than one workflow. Each goes to its home. It reads the Object Repository back too: every control the target catalog records for a step that was built has its element, every target slot, a verification's included, is linked to one (what the guides build without a target stays without) and holds the same text as it, and no address of the recorded environment is left in a selector or a screen.

**Closing the build** comes after that, by whoever settled the last difference: every linked activity and card compared with its Object Repository element and screen ([ui-target-migration-guide.md § UI targets](ui-target-migration-guide.md), linking rule 2); each library that changed packed under a new version, which its `project.json` names too since the next pack takes it from there, and installed in the projects that use it; every project that changed, or installs a library that did, analyzed, built and packed. What only a run or the real application can show is a row of the live checks.

**Where agents built, this session checks that they checked.** Of each part: the lines of every rendering are named as compared, every file named is on disk, and three built branches, chosen among those that carry the most values of the source, do what the rendering says. A missing line, or a branch that differs, sends the part back to the agent that compared it. After several builders it also holds what passes between the parts against both sides: the names, types and arguments, and each entry of `shared.md`.

**Where Conditions of the Build names a system to stand in for,** it is tried once the check is done and what differed is corrected, by an agent that built none of the automation, also where this session built, on the model § 2 gives a builder and at most two running at once; without subagents, by this session. The agent's brief: "Follow <SKILL_DIR>/references/stand-ins-guide.md, for <SYSTEMS>, <the selectors alone | the selectors, and the runs prepared>. What was decided: <GENOME_MD>. The source: <OBJECT_RENDERINGS that work with them>, <TARGET_CATALOG>, and where it keeps and joins its locators and addresses: <PLACES>. Projects, read-only: <PROJECTS_DIR>; work on a copy. Your folder: <WORK_DIR>/stand-in. Invoke <OWNING_SKILLS> for the workflows you write. Work with absolute paths and write nothing outside your folder. Ask nobody." It alone uses the screen until it returns.

**This session makes the changes that are left itself,** with the owning skills: the selectors the stand-ins showed to be wrong (in the Object Repository and in every activity linked to the element), what the source, the genome or an earlier answer settles, what the user's answers change, those given after the final message included, and what touches the parts of several builders. It opens the files such a change needs and no other workflow, since the check has compared them, and closes the build again for what it changed. After the final message it also corrects the genome and the hand-off folder (Step 4). Of the projects as they stand it runs each workflow that only computes, parses or checks, on a case whose result the source or the genome gives, since a value compared as text or a date read in another order validates and builds; beyond these, only an application as Conditions of the Build allows. Where an application is in reach, it then closes the live checks' open rows on it as [live-migration-guide.md § Live healing pass](live-migration-guide.md) says, the `run` rows only as Conditions of the Build allows. On a stand-in it runs the cases that agent prepared, as [stand-ins-guide.md § Running the cases](stand-ins-guide.md) says. What either of them corrects is packed again in the same way: a changed library under a new version, installed where it is used, and every project it touches.

### 4. Hand over

**The genome, for its owner and whoever builds or changes the automation again,** is changed in place so that it reads as a description of what was built, and holds nothing of the build itself: a line the build did otherwise is rewritten where it stands, and Differences from the Source says why; a choice the build made that somebody maintaining it would ask about is a row of Decided; an `Approved change` row that was built comes out. A rule, a recipient or an outcome changes only on the user's yes.

**The hand-off folder** is written as [handoff-guide.md](handoff-guide.md) says:

- `README.md`: every step and every old part with the file it became, the parts not rebuilt included; each acceptance criterion as § 3 says, brought up to date with the corrections and the runs made since; how many differences § 3 found and what became of each that was not corrected; a run on stand-ins case by case under that name.
- `open-items.md`: every step before the first run, as [open-items-guide.md](open-items-guide.md) states, its Cutover from the answer on when the old automation stops.
- `live-checks.md`: the rows the builder and the check wrote, those the stand-in agent returned and your own, as [ui-target-migration-guide.md § Verifying targets](ui-target-migration-guide.md) states, then one section per system outside UiPath the build relied on and could not try (a mailbox, a workbook, a database, a web service), in the same columns. What no run showed of a UiPath service goes to the setup list where [open-items-guide.md](open-items-guide.md) rule 10 makes it a Verify first step.

**Read it back.** Search the projects once for every name, path, version, count and value the genome, the folder's files and the final message state, and correct what the projects do not show.

### 5. Close

The final message: what was built and where, what differs from today, each acceptance criterion not met, what was not tested, the paths of the genome and the hand-off folder, and what in them cannot wait. It ends with one question, unless the request answers it: **deploy it, with its triggers off or started, or not now?** Only the user's answer deploys anything; the README then names where it runs. Offer started triggers only when the setup list leaves no sign-in or password to a person and the user has said that the old automation is switched off, or that what keeps the two apart is in place.
