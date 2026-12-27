# Course Build Guide — `build` on a genome whose steps stand in its source

The genome says what the automation does and how it is set up on UiPath, with the user's approval; the export or the projects its Source Map names hold the steps, and the build reads both. "The builder" is this session, or an agent § 2 starts for larger work. It also serves an extracted genome that holds the steps in full: these then say what the source does, and the source is still where values, targets and texts are read. The build leaves the genome as the record of what was built and, in the hand-off folder, two lists for other readers: what to set up, and what to check on the real applications.

A **rendering** is one object's steps as text: of an export, what the pack's script writes; of a UiPath source, the reading of it that is on disk, or the workflow file itself. This guide takes the place of [build-guide.md](build-guide.md) and its read plan; the Critical Rules of [SKILL.md](../SKILL.md) hold.

## Read Plan

| Who and when | Condition | Read |
|---|---|---|
| this session, start | — | the genome whole, with the files Components links |
| this session, start | another framework's export, nothing built yet, and no renderings of it on disk | [source-frameworks-guide.md](source-frameworks-guide.md) § Other frameworks — the framework migration pack, its items 1 and 2; then the pack's script writes the rendering of every object a run reaches |
| this session, start | another framework's export, nothing built yet, the automation acts on screens, and no complete target catalog is on disk | the pack's source guide § UI Target Locators, whose command writes the catalog. A locator it leaves open, because the source reads it from a settings table, a constant or an argument, is looked up there and written into the catalog |
| builder | — | what its brief names (§ 2) |
| builder | a UiPath source, or a request that asks for a refactor | [refactor-guide.md](refactor-guide.md) § The contract, § Characterization and § Deployed State; § Run modes when Conditions of the Build asks for them. The genome's Decided and Differences from the Source are its plan, and Messages, Files and Reports its kept outputs: no other plan is written |
| builder | it builds test cases | [test-execution-guide.md](test-execution-guide.md) whole; the test-case questions it names are answered in Conditions of the Build, or by what the owning skill recommends |
| builder | a real application is in reach (Conditions of the Build); a stand-in is none | [live-application-guide.md](live-application-guide.md); [live-migration-guide.md](live-migration-guide.md), before the first target |
| builder | a project is a REFramework consumer (its Type) | [reframework-build-guide.md](reframework-build-guide.md), before that project's first file |
| this session, once every project builds | Conditions of the Build names resources that may be created in the tenant | [platform-resources-guide.md](platform-resources-guide.md) § Creating the resources |
| whoever tries the stand-ins, after the check (§ 3) | Conditions of the Build names a system to stand in for | [stand-ins-guide.md](stand-ins-guide.md) |
| this session, once every correction is in the projects | the automation is to run on a stand-in | [stand-ins-guide.md](stand-ins-guide.md) § The automation on the stand-in, step 3, and § Running the cases |
| this session, before the live checks | they are to be done on a system that can be reached now, in a first build or later | [live-application-guide.md](live-application-guide.md); [live-migration-guide.md](live-migration-guide.md) § Live healing pass |
| builder | `Built` carries a date | the projects and workflows the change touches, in place of the renderings, the target catalog and the pack's guides; [existing-project-guide.md](existing-project-guide.md) whole |
| builder | Platform Dependencies holds a Data model objects table | [data-model-objects-guide.md](data-model-objects-guide.md), the sections it opens with |
| this session, end | — | [ui-target-migration-guide.md § Verifying targets](ui-target-migration-guide.md), for the live checks' rows and columns; [open-items-guide.md](open-items-guide.md) by sections: each headed "every file", those of the UiPath services the automation uses, and § Cutover where the old automation is still in use, a refactor's by [refactor-guide.md](refactor-guide.md) § Cutover |
| this session, end | the user wants it deployed | [deploy-guide.md](deploy-guide.md) |

A builder makes the brief's reads all at once, since one file after the other carries everything read so far through every step.

## Steps

### 1. Start

[build-guide.md § Start](build-guide.md#start) says what has to hold; one point Conditions of the Build leaves without an answer, the stand-ins included, is asked now. Then, before the first build, the source is at its path and is the release the genome names. Missing → ask for it; a genome that holds the course only has no steps to build without it.

**`Built` carries a date:** the finished projects hold the steps, and the source is not needed. Build into them what the `Approved change` row of Status names, or, without one, the rows of Decided after the last decision `Built` names; Step 3 then covers what they touch, to the end of the run, with the copy the builder made of the projects before it changed them in the source's place. Where `Deployed` names a place the automation runs, the setup list then holds its upgrade ([open-items-guide.md](open-items-guide.md) rule 11); where nothing is deployed yet, its steps are corrected in place. The live checks gain the rows of what changed and keep every row still open.

**A system can be reached now that could not during the build,** and the user wants the live checks done: ask which instance it is, whether the robot may run there and with which data, or only be looked at. In place of Steps 2 and 3, close the open rows on it as [live-migration-guide.md § Live healing pass](live-migration-guide.md) says, an element of the Object Repository standing for its spec entry: the read-only rows first, then the `run` rows the answer covers, once the steps of the setup list they need are done. The projects already name the real system, so nothing in them is switched over; a stand-in's copy takes no part. Corrections go into the projects, with the new versions and packages Step 3 asks for. Where the system does something neither the source nor the genome knows, and it decides what is written, sent, paid or skipped, the user says what follows, with a dated row in Decided. The Record of the Build then says what was confirmed, on which instance and when, and `Built` names the last decision the projects now hold.

### 2. Build

**This session builds,** also when it wrote the genome, as long as it holds the work: renderings of the reached objects up to about 250 KB, for a context of 1M tokens, in proportion for a smaller one or one that is already part full. It makes the reads of the brief below, but for what it has read already.

**Above that, agents build,** on a smaller model of your family but never its smallest; with none between, on your own. One for each 250 KB or so, at most two, each with whole objects that call each other and a live-checks file of its own, joined in Step 4. For two, this session writes `shared.md` first and names in it who builds each entry; the builder of what both use starts first, the other once that is packed, and each adds what it finds to a list of its own. Never one per workflow or screen: every builder makes the same reads before its first file. A host without subagents builds here, one half after the other.

**Where an application is in reach,** ask the user to sign in to it before the builder starts, since the builder asks nobody, and name the open window in the brief. Of two builders only the first explores and probes, one at a time on the screen; the second starts once the first has written its notes, and reads them.

**The brief is this text, filled in.** Its reads are complete: add none, and name no file of an owning skill. An overview of the source (its profile, its cards, its list of settings) is no rendering of an object: what the build needs of one goes under Yours, with what only you know (a limit of the machine, what the user said about the build).

```text
You build <ALL | PART> of <a migration | a refactor | a test suite> in <ROOT>. Work with absolute paths and write nothing outside <ROOT>.

Read in one message:
- <GENOME_MD>, <the file of each project you build, where Components links one>, <OBJECT_RENDERINGS, one per object you take over>, <TARGET_CATALOG, only the elements those objects act on>
- in <SKILL_DIR>/references/, whole: course-build-guide.md
- <the automation acts on screens: there, whole, composite-interactions-guide.md, ui-verification-guide.md>, <and an
  export's targets are translated: ui-target-migration-guide.md, selector-translation-guide.md,
  selector-translation-<web, sap, desktop: those of the applications>-guide.md, offline-definition-workarounds-guide.md>
- <a UiPath source, or a refactor asked for: there, refactor-guide.md § The contract, § Characterization, § Deployed State,
  <and § Run modes>; the Object Repository, data files and libraries of <SOURCE_PROJECTS> are carried over as it says>
- <it builds test cases: there, whole, test-execution-guide.md>
- <an application is in reach (Conditions of the Build), a stand-in is none: there, whole, live-application-guide.md and
  live-migration-guide.md; explore <INSTANCE> before the first target, within <what the user allowed there>>
- <`Built` carries a date: <WORKFLOWS the change touches>, in place of the renderings, <TARGET_CATALOG> and the pack's
  guides, and there, whole, existing-project-guide.md>
- <Platform Dependencies holds a Data model objects table: there, data-model-objects-guide.md, the sections it opens with>
- <a project is a REFramework consumer: there, whole, reframework-build-guide.md>
- there, by section: execution-guide.md § 2.2; source-migration-guide.md § Credentials and § Source steps that are not UI
  actions; configuration-questions-guide.md § Guarding empty settings
- <another framework's export: <PACK_DIR>/<FRAMEWORK>/selectors-guide.md (its rules and the sections of <TECHNOLOGIES>), and of
  <PACK_DIR>/<FRAMEWORK>/source-guide.md § Expression Translation and § Framework Pitfalls: a function, a loop or an
  empty value there is not always what the same word is in .NET>
The guides also serve larger builds. Where one names a table of source facts, read the object's rendering; where it names a
configuration answer, the genome's Conditions of the Build, Components and Decided hold it; its correspondence table is the
Record of the Build, its live-checks files are the one <LIVE_CHECKS_FILE>, and every other report is what you return. The
source's names and shape are kept where UiPath's way does not differ, unless the genome says otherwise; a refactor takes the
genome's. Keep a target spec, a link table or a registry only where it helps you. Open no guide that is not listed here.
Then invoke <OWNING_SKILLS> and build as each says: what to read of a skill and of the package docs, and when, is the
skill's to say. With each package doc you read and each tool
you use, read its row of <SKILL_DIR>/references/package-doc-errata-guide.md: some docs are wrong where nothing reports it.
Open no other file of the pack, except the one section of that source guide for a line of a rendering that stays unclear.

Then write, every workflow with its own Write call. The first few go one at a time, each validated before the next, and
the analyzer runs on them: what it says of names and nesting holds for every file still to write. After that, write the
workflows of a project together, several Write calls in one message (up to about 60 KB of text), and validate them with
one command that prints only the errors: every message carries all that was read before it.

Yours: <PROJECTS, each with the objects it takes over>, in <PROJECTS_DIR>. Working folder: <WORK_DIR>.
Keep to § 2 Build of course-build-guide.md, from "What the builder keeps to" on. Once a project's workflows validate, analyze,
build and pack it. Run none, the read-only
contract probe aside where an application is in reach: its settings hold the real addresses, and its mail goes out from
this machine's mailbox. Then check your part as § 3 says for the builder.
Ask nobody. Return: what is built and validates; where you had to differ from the export or the genome, and why;
each question that decides what is written, sent, paid or skipped, with what each answer does to one real case; and what
has to be set up before the first run that the genome does not name (a package, a folder, a screen size, the robot's logging
level).
```

A question it returns goes to the user, unless the source or the genome answers it. The answer goes back to the builder only when a part was left unbuilt for it; any other change is made in Step 3, since a builder called back loads everything it carries again.

What the builder keeps to, libraries first, each packed for the projects that use it, then the processes in the order work passes through them:

- **The steps come from the source; what a person decided comes from the genome.** Anything else on which the two differ is a mistake in one of them: look at the object itself, and correct the genome in Step 4 when it is wrong.
- **What is shared is listed first and built first.** Before the first workflow, write `<WORK_DIR>/shared.md`, unless it is already there, from the genome and the renderings: every value that more than one workflow will use (a status, a limit, a wait, a field, sheet or column name, a position in a form or sheet, a format, a text that is written and compared, a value worked out from a setting, such as the host in an address), and every piece of work that more than one will do (reading the settings, signing in, restarting, saving a picture, the mail about a failure, the retry around a call). Each gets one home, which is one file: a value a setting or a global constant, a piece of work a workflow. What two projects share stands in the library they both install: a piece of work as an activity, a value as a constant of a public class in a code file, which their expressions read. "In each project" and "on each activity" are no homes. The homes are written before the workflows that use them, and what turns out to be shared later is added the same way. Only what each project must hold itself, such as a template's framework, is copied.
- **Configuration answers come from the genome** (Conditions of the Build, Components, Configuration Questions, Decided). An account's name goes into a credential asset, its secret nowhere.
- **Each validated batch is written down before the next is started,** in one message: its lines in the Record of the Build, each step and each old object with the file it stands in, and in the live-checks file the rows [ui-target-migration-guide.md § Verifying targets](ui-target-migration-guide.md) names. A builder that stopped or was compacted goes on with the first part that has no line.
- **What the source does is built as it stands,** an oddity the genome does not mention too, which is returned with what it does to one real case. A question that neither the source nor the genome answers, and that decides what is written, sent, paid or skipped, is never settled by the build: everything that does not depend on it is built meanwhile.
- **The tenant is not touched** beyond what the genome says the user allowed.

### 3. Check in three directions

1. **Source to projects:** object by object, every rule, text and failure path is built.
2. **Genome to projects:** every rule, message, file, setting and decision is built as written, and each acceptance criterion gets its line in the Record of the Build, by its number: **run** (a run showed it; one on stand-ins is named so), **read** (the code does it, with what kept it from being run) or **not met** (with what is missing).
3. **Projects to both:** every condition, message, file and default in the projects stands in the source or in the genome. One that stands in neither goes out, or to the user as a question; a log line an owning skill's rule or [source-migration-guide.md § Source steps that are not UI actions](source-migration-guide.md) asks for stays.

The builder does the other two directions for its own part before it returns, and goes through `shared.md` once more: one search over the projects shows which value is still typed, and which piece of work still stands, in more than one workflow. Each goes to its home. It reads the Object Repository back too: every control the target catalog records for a step that was built has its element, every target slot, a verification's included, is linked to one (what the guides build without a target stays without) and holds the same text as it, and no address of the recorded environment is left in a selector or a screen.

**Where this session built, it does all three directions** once everything is built and before anything of Step 4. For the first it opens each rendering again beside what was built from it, since what it remembers is its own reading, compares as items 1 and 2 of the brief below say, and writes `<WORK_DIR>/check.md` before it corrects anything: each object of the source by name, with every difference, both places and what it does to one real case, or `none`. Then it corrects what differs and closes the build as that brief states under "Then close the build". Without that file the rebuild is not checked, and it is not handed over.

**Where agents built, a fresh one does the first direction, corrects what it finds and closes the build.** Start one for what one builder wrote, on the builder's model. The builder wrote from the source, so it reads its own meaning back into it; this agent holds the source beside what was built from it, a fraction of what the builder carries, so the builder is not called back. What two builders wrote is checked by two, started in one message, each with the objects one of them took over. The brief is this text, filled in; add no list of your own of what to look at.

```text
You check <ALL | PART> of a finished rebuild in <ROOT> against its source, then correct what differs. Work with absolute
paths and write nothing outside <ROOT>.

Read in one message: <GENOME_MD>, <OBJECT_RENDERINGS, one per object you check>, the workflows and settings built from them in
<PROJECTS_DIR>, <SKILL_DIR>/references/source-migration-guide.md § Source steps that are not UI actions, <another framework's
export: <PACK_DIR>/<FRAMEWORK>/source-guide.md § Expression Translation and § Framework Pitfalls>, and in
<SKILL_DIR>/references/course-build-guide.md the list under "What the builder keeps to". Of that source guide open one more section only for a stock action or a line of a rendering
that stays unclear.
<`Built` carries a date: <COPY of the projects as they were before the change> stands for the renderings and the source
guide, and the rows of Decided that were built say what may differ from it.>

Compare before you change anything; what the genome decided is no difference:
1. Object by object: every rule and condition, the order of the steps, every default, wait, count, computation and
   failure path, and whether each value really travels from one workflow to the next. An activity whose package doc says
   it does otherwise than the old step (which row it takes, what it counts, when it fails) is a difference too, not a
   row for the live checks.
2. Text by text: list every text your objects write or compare with, log lines included, and search the projects for all
   of them with one command. One that is missing, or stands at another point or level, is a difference.
Write every difference to <WORK_DIR>/<check.md | check-1.md or check-2.md>, with both places and what it does to one real case.

Then invoke <OWNING_SKILLS> and correct each one as they say<PART: , in <YOUR FILES> alone>, and validate every file you
changed.
A selector is corrected in its Object Repository element, and the activities linked to it are linked again: a run takes the
element's text, so one typed into the workflow alone validates, builds and then fails.
Then close the build: compare every linked activity and card in the files you checked with its Object Repository element
and screen (<SKILL_DIR>/references/ui-target-migration-guide.md § UI targets, linking rule 2)<ALL: , pack each library that
changed under a new version, install it in the projects that use it, and analyze, build and pack every project that
changed or installs one that did>.
<PART: Another agent corrects <OTHER FILES> at the same time: a command refused because another project is loaded is
repeated. Pack nothing.>
Run no workflow: the settings hold the real addresses.
What only a run or the real application can show is a row of <LIVE_CHECKS_FILE>, in the columns it has.
Ask nobody. What the old automation does is no question: build it, or say what in UiPath stands in its way. Return: each
difference with what you changed; <PART: each one in files that are not yours;> each question that neither the source nor
the genome answers and that decides what is written, sent, paid or skipped, with what each answer does to one real
case<ALL: ; and each package with its version>.
```

**Where Conditions of the Build names a system to stand in for,** it is tried once the check is done and what differed is corrected, by an agent that built none of the automation, also where this session built, on the model § 2 gives a builder and at most two running at once; without subagents, by this session. The agent's brief: "Follow <SKILL_DIR>/references/stand-ins-guide.md, for <SYSTEMS>, <the selectors alone | the selectors, and the runs prepared>. What was decided: <GENOME_MD>. The source: <OBJECT_RENDERINGS that work with them>, <TARGET_CATALOG>, and where it keeps and joins its locators and addresses: <PLACES>. Projects, read-only: <PROJECTS_DIR>; work on a copy. Your folder: <WORK_DIR>/stand-in. Invoke <OWNING_SKILLS> for the workflows you write. Work with absolute paths and write nothing outside your folder. Ask nobody." It alone uses the screen until it returns.

**This session makes the changes that are left itself,** with the owning skills: the selectors the stand-ins showed to be wrong (in the Object Repository and in every activity linked to the element), what the source, the genome or an earlier answer settles, what the user's answers change, those given after the final message included, and with two checkers what touches both parts. It opens the files such a change needs and no other workflow, since the check has compared them. It then closes the build as the brief for all of it states: for what it changed and, after two checkers, for what they changed. After the final message it also corrects the record and the two lists (Step 4). Of the projects as they stand it runs each workflow that only computes, parses or checks, on a case whose result the source or the genome gives, since a value compared as text or a date read in another order validates and builds; beyond these, only an application as Conditions of the Build allows. Where an application is in reach, it then closes the live checks' open rows on it as [live-migration-guide.md § Live healing pass](live-migration-guide.md) says, the `run` rows only as Conditions of the Build allows. On a stand-in it runs the cases that agent prepared, as [stand-ins-guide.md § Running the cases](stand-ins-guide.md) says. What either of them corrects is packed again in the same way: a changed library under a new version, installed where it is used, and every project it touches.

### 4. Hand over: the record and the two lists

Three files, each read alone by its own reader. The genome says what there is and why; the lists say what is left to do. No step left to do stands in the genome, and no rule in a list.

**The genome, for its owner and whoever maintains it,** changed in place so that it reads as a description of the finished automation:

- a line the build did otherwise is rewritten where it stands, and Differences from the Source says why; a rule, a recipient or an outcome changes only on the user's yes;
- Record of the Build: every step and every old part with the file it became, the parts not rebuilt included; what was checked, with the result: each acceptance criterion as § 3 says, brought up to date with the corrections and the runs made since, how many differences § 3 found and what became of each that was not corrected, and a run on stand-ins case by case under that name;
- Status: `Built` with the date, the version, the path and the number of the last decision the projects hold, `Deployed`, and `Lists` with the paths of the two lists; an `Approved change` row that was built comes out.

**`open-items.md`, for whoever sets up the environment** and has not read the genome: every step before the first run, as [open-items-guide.md](open-items-guide.md) states, its Cutover from the answer on when the old automation stops.

**`live-checks.md`, for whoever tries it on the real applications:** the rows the builder and the check wrote, those the stand-in agent returned and your own, as [ui-target-migration-guide.md § Verifying targets](ui-target-migration-guide.md) states, then one section per system outside UiPath the build relied on and could not try (a mailbox, a workbook, a database, a web service), in the same columns. What no run showed of a UiPath service goes to the setup list where [open-items-guide.md](open-items-guide.md) rule 10 makes it a Verify first step.

The two lists stand in `<slug>-handoff/`, beside the projects and never inside one. No completion report is written.

**Read it back.** Search the projects once for every name, path, version, count and value the three files and the final message state, and correct what the projects do not show.

### 5. Close

The final message: what was built and where, what differs from today, each acceptance criterion not met, what was not tested, the paths of the genome, the setup list and the live checks, and what in them cannot wait. It ends with two questions, each skipped when the request answers it:

1. **Deploy it, with its triggers off or started, or not now?** Only the user's answer deploys anything; `Deployed` then names where it runs. Offer started triggers only when the setup list leaves no sign-in or password to a person and the user has said that the old automation is switched off, or that what keeps the two apart is in place.
2. **Do you want every step written into the genome too?** It is worth having when its documentation or a process map is to be made from it, or when others will maintain the robot from the genome alone; otherwise the projects hold the steps. Not asked when the genome has them.

**On a yes:** `uipath-planner` writes them, `edit "<GENOME_MD>"` with "Write the steps in", the projects' path and the yes quoted. Where the host has subagents, start one on your own model for it, since this session's context is full of the build: it invokes the skill, asks nobody, and returns the genome's path, its `CHECK` files, its open questions and where the genome differed from the projects. An agent that was started cannot start others, so start the reader of each `CHECK` file yourself, on the builder's model, with this prompt alone: "Follow the instructions at the top of `<CHECK file>`." Hand what they return, and the user's answers to the open questions, back to it. Without subagents, invoke the skill here. `uipath-planner` not installed → say that writing the steps in needs it.
