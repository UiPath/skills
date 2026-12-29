# Builders Guide — agents that build, compare or try a stand-in

Read before the first agent of a build is started ([execution-guide.md](execution-guide.md) § 2.1, § 3.2, § 3.5). Bare section numbers are that guide's.

## For every agent

- **Its model** is a smaller one of this session's family but never its smallest; with none between, this session's own. The Agents answer or the request may name another.
- **At most two run at once,** unless the Agents answer allows more. Each starts fresh, never as a fork, which would carry everything this session has read through every step.
- **Its brief is the text below, filled in,** with the user's request word for word, every answer that concerns it, those given in this session included, and what only you know (a limit of the machine, an open window). An answer that arrives while it works is sent to it.
- **What it returns is a claim:** the files it names are on disk, everything it was given is done or listed as not done. What it cannot settle goes to the user, unless the source or the genome answers it, and back to it only when a part was left unbuilt for it: an agent called back loads everything it carries again.

## Dividing the work

- **Source at hand:** one builder for each 250 KB of renderings or so, for a context of 1M tokens, in proportion where its model has less or compacts sooner. Each takes whole source objects that call each other, so that an object is read once by whoever builds all of it. An object above that size is a part by itself, whose builder may be compacted on the way.
- **No source:** one builder for about thirty files to write. Beyond that each takes whole projects, those of one owning skill together where that comes out even, since every further builder reads that skill, the genome and the request again. Projects that do not depend on each other are built at the same time; one that starts another is written against its Interface (§ 2.2 item 9), so it need not wait either. A single project too large for one builder is divided by whole steps.
- Never one per workflow or screen: every builder makes the same reads before its first file.
- One that returns with work left, because its context filled, is followed by a fresh one with the same brief and what the first returned, once this session has held its lines of Steps against the disk and named what is unfinished.

## Several builders

This session first writes `shared.md` (§ 2.2 item 5), with who builds each entry, the parts, and every file one part calls in another with its argument names, directions and types: from the genome and, with the source at hand, from the source's own calls, which pass values the genome's text may not name. Each builder keeps lists of its own: `shared-<N>.md` for what it finds in its part and the activity kinds it has read, `steps-<N>.md` for its lines of Steps, `live-<N>.md` for its rows of the live checks. All are joined at the end, so that no two write one file. **Start them in one message,** once the ground stands (item 1), as many as run at once: while this session waits for one it can start no other. A further part starts when one returns.

1. **This session lays the ground,** so that no builder waits for another and each finds the package docs, which an install brings. It creates every project ([execution-guide.md](execution-guide.md) § 1.4) with one version of each package for all, and installs the packages the parts need. Of every file one part calls in another it writes a stub with its arguments and nothing else; the part that owns the file fills it. It validates and builds that, copies the projects to `<WORK_DIR>/ground/`, and adds to `shared.md` what stands: the projects, the packages with their versions, the feeds. A library whose activities more than one part calls is built first, by a builder of its own, compared with its source, and installed before the others start; any other is its part's work. This session writes no more than that: the workflows, the configuration and the framework's surfaces are the builders'.
2. **Then they work at the same time, also inside one project.** Each writes and validates only the files of its own objects, named after them. In a test project each writes its own cases with their data files. An argument another part calls is not changed: what it would have to be goes into the return, with the callers.
3. **What touches the whole project is done by one of them at a time,** for its own files, once these are written: registering and linking targets, since a target is looked up first and created when missing, and two at once create it twice; installing a package, since every file is compiled against it; any other change of `project.json`, the solution or a file the parts share, such as the main workflow, the configuration or the list of test cases; and a restart of the authoring host. Whoever does it holds the lock: `mkdir "<WORK_DIR>/build.lock"` succeeds for one alone, another tries again until it does, and `rmdir` frees it. This session frees one that a builder left when it returned.
4. **Nobody builds the project itself meanwhile,** since a build takes every file, the unfinished ones of the others included. For the analyzer's findings on its own files, a builder builds a copy: the project of `ground/` with its own linked files, `.objects` and `project.json` as they now stand.
5. **The last one to finish joins the parts.** Each ends by writing `<WORK_DIR>/done-<N>.md`, what it returns, while it holds the lock. The one that then finds the file of every other part holds each call between the parts against both sides, keeps one of two helpers written alike, joins the lists `shared-<N>.md`, `steps-<N>.md` and `live-<N>.md` into `shared.md`, the README and `live-checks.md`, and analyzes, builds and packs every project.

An application in reach is explored and probed before the builders start, by one agent that does nothing else: its reads are [live-application-guide.md](live-application-guide.md) and, with recorded targets, [live-migration-guide.md](live-migration-guide.md) § Exploring and § Contract probe, and its notes go into `<WORK_DIR>`, where every builder reads them. Each derives the target spec of the elements its own objects act on.

## The brief of an agent that builds

A line whose condition does not hold is left out. The reads are complete: add none, and name no file of an owning skill.

```text
You build <ALL | PART <N>> of <a new automation | a migration | a refactor | a test suite | an approved change>
in <ROOT>. Work with absolute paths, write nothing outside <ROOT>, and delete nothing but what you made yourself, one
file or empty folder at a time, by its name.

Read in two messages: first each file named whole, with one search for the `^##` lines of those named by section (§); then
those sections, each from its heading to the next one's. Do not open such a file whole: the rest of it is not for you. Each
file and section is a read of its own; what comes back with its middle cut out is read again there.
- <GENOME_MD>, <the file of each project you build>, <the preferences file and the SDD beside it>, <each file of the request
  the automation works with>
- in <SKILL_DIR>/references/: execution-guide.md, the lines above its § 1, and § 2.2 to § 2.5, which is what you keep to; <no
  project stands yet: § 1.4>
- <several builders: there, builders-guide.md § Several builders; <WORK_DIR>/shared.md and each shared-<N>.md>
- <source at hand: <OBJECT_RENDERINGS, one per object you take over>; there, source-migration-guide.md § Credentials,
  § Migration preflight item 4, which you do for your own objects, and § Source steps that are not UI actions, and genome-reading-guide.md § Source values and § Source Defects>
- <another framework's export: of <PACK_DIR>/<FRAMEWORK>/source-guide.md § Component Detection, § Composite actions,
  § Expression Translation, § Framework Pitfalls, <tests: § Evidence and § Test Data>: a function, a loop or an empty value
  is not always what the same word is in .NET>
- <each other guide build-guide.md § Read Plan names for the builder under a condition that holds here,
  with the sections it names, but those for screens: <LIST>>
<Screens: Write the files without one first, as far as the calls between them allow. When the first file with a UI activity
is the next to write, read in the same way the guides § Read Plan names for screens,
with the sections it names: <LIST>; <source at hand: <TARGET_CATALOG, the elements
your objects act on>>; <another framework's export: of <PACK_DIR>/<FRAMEWORK>/selectors-guide.md its rules and the sections of
<TECHNOLOGIES>>.>
Where a guide names a table of source facts, read the object's rendering; where it names a configuration answer, the genome
and the answers below hold it. A guide a rule above sends you to is open to you; no other file of the pack is, but the
section of its source guide for a line of a rendering that stays unclear.
Then invoke <OWNING_SKILLS>, each when you come to its project, and build as it says: what to read of it and of the package
docs, and when, is that skill's to say. Where it would ask for a technical choice, the genome, the answers and the
preferences answer first, then what it recommends; name each choice in what you return. Where it would ask for leave to
touch something the answers do not allow, the answer is no, and you return the question.

Yours: <PROJECTS, each with the steps or objects it takes over>, in <PROJECTS_DIR>. Working folder: <WORK_DIR>.
<UI targets of a source: The script that registers and links them: <TARGET_TOOL | write it once, there>.> Your lines of
Steps go into <the README of the hand-off folder | steps-<N>.md>, your rows of the live checks into <live-checks.md | live-<N>.md>, in the form handoff-guide.md
§ README.md and ui-target-migration-guide.md § Verifying targets give. In the tenant: <what was created, and its folder | nothing>.
<An approved change: change these projects for what the row names, wherever its effect reaches in the runs before and after
it, and keep every other behaviour; the copy from before the change is <PATH>.>
<A builder before you left: <…>>
Runs: <what the answers allow, on which copies and recipients | none but workflows that only compute, parse or check>.
What the user said: "<the request, word for word>" <every answer since>
If your context is compacted, read execution-guide.md § 2.5 before the next file and make again the reads it names: a
summary carries none of them. <A rebuild: Another agent compares it with the genome and its source afterwards, and cleans up. | A new automation: Then
check it as § 3.1 of the execution guide says, clean up as its § 3.4 says, and pack again.>
Ask nobody, and change nothing in the genome. Return: what is built, validates and packs, and what you were given and left unbuilt; <a new automation: the table of
§ 3.1;> each activity kind used, and whether you read its default XAML and its package doc; where you had
to differ from the genome or the source, and why; the scripts you ran, and what each wrote; each question that decides what is written, sent, paid or skipped, with
what each answer does to one real case; what the runs showed and changed; what was not tried; what has to be set up before
the first run that the genome does not name (a package, a folder, a screen size, the robot's logging level).
```

## The agent that compares

One for each part, or of what this session built one for each 250 KB of renderings or so. Several write their lists at the same time, since that only reads; where they also correct, they do it one after another, by the lock above.

```text
You built none of <PROJECTS_DIR>. Compare <ALL OF IT | PART <N>> with its source and write <WORK_DIR>/<check.md | check-<N>.md>.
Read in one message: <GENOME_MD> with its component files; <OBJECT_RENDERINGS>; the workflows, code files and settings in
<PROJECTS_DIR>; <SKILL_DIR>/references/builders-guide.md § What is compared, and there source-migration-guide.md § Source
steps that are not UI actions and genome-reading-guide.md § Source values; <another framework's export: its source guide
§ Expression Translation and § Framework Pitfalls>. A section (§) is read from its heading to the next one's, found with one
search for the `^##` lines, never the whole file for it. A value a rendering leaves out is read in <SOURCE> itself with <COMMAND>.
Work with absolute paths, run no workflow, ask nobody.
<This session built: Correct nothing and change no other file. | Agents built: Compare it with the genome too, as
execution-guide.md § 3.1 says, and begin your file with its table. Once the list is complete, settle each difference as
§ 3.2 there says, with <OWNING_SKILLS>, and clean up as § 3.4 says; of several, only while you hold the lock, then write
`Settled` under your list, and close the build (§ 3.6 there) where the list of every other part has that line.>
Return how many differences the list holds<, and what became of each>.
```

### What is compared

Each rendering beside what was built from it:

- **Object by object:** every rule and condition, the order of the steps, every default, wait, count, computation and failure path, every value stored, handed on or put out, and whether each value really travels from one workflow to the next. An activity whose package doc says it does otherwise than the old step (which row it takes, what it counts, when it fails) is a difference too, not a row for the live checks.
- **Text by text:** every text the objects write or compare with, log lines included, searched in the projects with one command. One that is missing, or stands at another point or level, is a difference.
- **Screen by screen:** every locator the catalog records for a step that was built stands whole in its Object Repository element.

What the genome decided is no difference. The list is numbered: each difference with both places, the object and its line, the file and its line, and what it does to one real case. When something fails, what is skipped, what one failure takes down with it, an order, a wait, an output or a log line counts as much as a rule. Under it stands which lines of which rendering were compared. A finished rebuild of a few objects holds ten to twenty such differences, most of them small: a list of two or three, or an object dismissed in a word, means that it was not compared.

**Where agents built, this session holds that against the disk:** the lines of every rendering are named, and three built branches, chosen among those that carry the most values of the source, do what the rendering says. A missing line, or a branch that differs, sends the part back to the agent that compared it.

## The agent that tries a stand-in

It built none of the automation, and it alone uses the screen until it returns.

```text
Follow <SKILL_DIR>/references/stand-ins-guide.md, for <SYSTEMS>, <the selectors alone | the selectors, and the runs prepared>.
What was decided: <GENOME_MD>. The source: <OBJECT_RENDERINGS that work with them>, <TARGET_CATALOG>, and where it keeps and
joins its locators and addresses: <PLACES>. Projects, read-only: <PROJECTS_DIR>; work on a copy. Your folder:
<WORK_DIR>/stand-in. Invoke <OWNING_SKILLS> for the workflows you write. Work with absolute paths, write nothing outside your
folder, and delete nothing but what you made there. Ask nobody.
```

This session corrects the selectors it showed to be wrong, in the Object Repository and in every activity linked to the element, and runs the cases it prepared as [stand-ins-guide.md § Running the cases](stand-ins-guide.md) says.
