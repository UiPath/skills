# Light Build Guide — `build` on a light genome

A light genome says what the automation does and how it is set up on UiPath, with the user's approval; the export it names holds the steps. The build reads both, and leaves the genome as the record of what was built. A rendering is the text the pack's script writes of one object's steps. This guide takes the place of [build-guide.md](build-guide.md) and its read plan; the Critical Rules of [SKILL.md](../SKILL.md) hold.

## Read Plan

| Who and when | Condition | Read |
|---|---|---|
| this session, start | — | the light genome whole |
| this session, start | `State` is `before the build`, and no renderings of the export are on disk | [source-frameworks-guide.md](source-frameworks-guide.md) § Other frameworks — the framework migration pack, its items 1 and 2; then the pack's script writes the rendering of every object a run reaches |
| builder | — | what its brief names (§ 2) |
| builder | an application is in reach (For the build) | [live-application-guide.md](live-application-guide.md); [live-migration-guide.md](live-migration-guide.md), before the first target |
| builder | `State` is `as built` | the projects and workflows the change touches, in place of the renderings; [existing-project-guide.md](existing-project-guide.md) § Building into an existing project |
| this session, end | the user wants it deployed | [deploy-guide.md](deploy-guide.md); its open items are the genome's Before the First Run |

A builder makes the brief's reads all at once, since one file after the other carries everything read so far through every step.

## Steps

### 1. Start

The approved genome answers the configuration questions; none is asked again. Nothing is built until all of these hold:

- `Approved` carries a date, Still Open reads "None.", and no line is marked `*[Inferred]*`. Otherwise put what is open to the user with what the automation would then do, write the answers in, show what they change, and write `Approved` on the yes. Nobody there to answer → name each question with who answers it, and stop.
- Before the first build, the export is at its path and is the release the genome names. Missing → ask for it; without it there are no steps to build.
- Every owning skill is installed. Missing → name it and stop.

`prepare` ends here, with what is still missing.

**`State` is `as built`:** the finished projects hold the steps, and the export is not needed. Build into them the rows of Decided dated after it; Step 3 then covers what they touch, to the end of the run, with the projects as they were in the export's place.

### 2. Build

**A fresh agent builds, not this session.** What was read to plan the migration would be carried through every step of the build. Where the host has subagents, start one builder, on a smaller model of your family but never its smallest; with none between, on your own. Without subagents, build here, with the reads of the brief below.

**One builder writes the libraries and the processes,** for renderings of the reached objects up to about 300 KB, for a context of 1M tokens and in proportion for a smaller one. Above that, one for each 300 KB or so, at most two at once, each with whole objects that call each other. Never one for the libraries and one for the processes of a smaller export, nor one per workflow or screen: every builder makes the same reads before its first file.

**The brief is this text, filled in.** Its reads are complete: add none, and name no file of an owning skill. An overview of the export (its profile, its cards, its list of settings) is no rendering of an object: what the build needs of one goes under Yours, with what only you know (a limit of the machine, what the user said about the build).

```text
You build <ALL | PART> of a migration in <ROOT>. Work with absolute paths and write nothing outside <ROOT>.

Read in one message:
- <GENOME_MD>, <OBJECT_RENDERINGS, one per object you take over>, <TARGET_CATALOG, only the elements those objects act on>
- in <SKILL_DIR>/references/, whole: light-build-guide.md, composite-interactions-guide.md, ui-verification-guide.md,
  selector-translation-guide.md, <selector-translation-web-guide.md, -sap-guide.md, -desktop-guide.md: those of the
  applications>, offline-definition-workarounds-guide.md
- there, by section: execution-guide.md § 2.2; source-migration-guide.md § Credentials and § Source steps that are not UI
  actions; ui-target-migration-guide.md § Rules, § Object Repository identity and § Element Scope
- <PACK_DIR>/<FRAMEWORK>/selectors-guide.md (its rules and the sections of <TECHNOLOGIES>), and of
  <PACK_DIR>/<FRAMEWORK>/source-guide.md § Expression Translation and § Framework Pitfalls: a function, a loop or an
  empty value there is not always what the same word is in .NET
The guides also serve a build from a full genome. Here an object's rendering stands for the step table and the table of
source facts, <TARGET_CATALOG> for the target catalog, the light genome for every component genome, its Decided for the
configuration answers, its To Prove on the Real Applications for the live-checks file and the TODO rows, its From Old to
New for the correspondence table, and what you return for every report. The Source fidelity answer is the one that keeps
the source's names and shape where UiPath's way does not differ, unless the genome says otherwise. Keep a target spec, a
link table or a registry only where it helps you. Follow no link from them to a guide that is not listed here.
Then invoke <OWNING_SKILLS> and build as each says: what to read of a skill and of the package docs, and when, is the
skill's to say. With each package doc you read and each tool
you use, read its row of <SKILL_DIR>/references/package-doc-errata-guide.md: some docs are wrong where nothing reports it.
Open no other file of the pack, except the one section of that source guide for a line of a rendering that stays unclear.

Then write, every workflow with its own Write call. The first few go one at a time, each validated before the next, and
the analyzer runs on them: what it says of names and nesting holds for every file still to write. After that, write the
workflows of a project together, several Write calls in one message (up to about 60 KB of text), and validate them with
one command that prints only the errors: every message carries all that was read before it.

Yours: <PROJECTS, each with the objects it takes over>, in <PROJECTS_DIR>. Working folder: <WORK_DIR>.
Keep to § 2 Build of the build guide, from "What the builder keeps to" on. Once a project's workflows validate, analyze,
build and pack it. Then check your part as § 3 says for the builder.
Ask nobody. Return: what is built and validates; where you had to differ from the export or the genome, and why;
each question that decides what is written, sent, paid or skipped, with what each answer does to one real case.
```

A question it returns goes to the user, unless the export or the genome answers it. The answer goes back to the builder only when a part was left unbuilt for it; any other change is made in Step 3, since a builder called back loads everything it carries again.

What the builder keeps to, libraries first, each packed for the projects that use it, then the processes in the order work passes through them:

- **The steps come from the export; what a person decided comes from the genome.** Anything else on which the two differ is a mistake in one of them: look at the object itself, and correct the genome in Step 4 when it is wrong.
- **What is shared is listed first and built first.** Before the first workflow, write `<WORK_DIR>/shared.md` from the genome and the renderings: every value that more than one workflow will use (a status, a limit, a wait, a field, sheet or column name, a format, a text that is written and compared), and every piece of work that more than one will do (reading the settings, signing in, restarting, saving a picture, the mail about a failure, the retry around a call). Each gets one home: a value a setting or a global constant, a piece of work a workflow, or a library activity where two projects do it. The homes are written before the workflows that use them, and what turns out to be shared later is added the same way. Only what each project must hold itself, such as a template's framework, is copied.
- **Configuration answers come from the genome** (For the build, On UiPath, Decided). An account's name goes into a credential asset, its secret nowhere.
- **Progress is kept in From Old to New:** write a part's line when its workflow validates. A builder that stopped or was compacted goes on with the first part that has none.
- **A question that decides what is written, sent, paid or skipped is never settled by the build.** Everything that does not depend on it is built meanwhile.
- **The tenant is not touched** beyond what the genome says the user allowed.

### 3. Check in three directions

1. **Export to projects:** object by object, every rule, text and failure path is built.
2. **Genome to projects:** every rule, message, file, setting and decision is built as written.
3. **Projects to both:** every condition, message, file and default in the projects stands in the export or in the genome. One that stands in neither goes out, or to the user as a question.

The builder does the other two directions for its own part before it returns, and goes through `shared.md` once more: one search over the projects shows which value is still typed, and which piece of work still stands, in more than one workflow. Each goes to its home.

**Two fresh agents do the first direction and correct what they find.** Where the host has subagents, start both in one message, on the builder's model. Share the objects out so that each has about half of the text, every object is read whole by one, and a project is corrected by one of them where the objects allow it. Each holds its half of the export beside what was built from it, a fraction of what the builder carries, so the builder is not called back. The brief is this text, filled in; add no list of your own of what to look at.

```text
You check half of a finished migration in <ROOT> against its export, then correct what differs. Work with absolute paths
and write nothing outside <ROOT>.

Read in one message: <GENOME_MD>, <OBJECT_RENDERINGS of your half>, the workflows and settings built from them in
<PROJECTS_DIR>, <SKILL_DIR>/references/source-migration-guide.md § Source steps that are not UI actions, <PACK_DIR>/<FRAMEWORK>/source-guide.md
§ Expression Translation and § Framework Pitfalls, and in <SKILL_DIR>/references/light-build-guide.md the list under
"What the builder keeps to".

Compare before you change anything; what the genome decided is no difference:
1. Object by object: every rule and condition, the order of the steps, every default, wait, count, computation and
   failure path, and whether each value really travels from one workflow to the next.
2. Text by text: list every text your objects write or compare with, log lines included, and search the projects for all
   of them with one command. One that is missing, or stands at another point or level, is a difference.
Write every difference to <WORK_DIR>/check-<HALF>.md, with both places and what it does to one real case.

Then invoke <OWNING_SKILLS> and correct each one as they say, in <YOUR FILES> alone, and validate every file you changed.
Another agent corrects <OTHER FILES> at the same time: a command refused because another project is loaded is repeated.
Ask nobody. What the old automation does is no question: build it, or say what in UiPath stands in its way. Return: each
difference with what you changed; each one in files that are not yours; each question that neither the export nor the
genome answers and that decides what is written, sent, paid or skipped, with what each answer does to one real case; and
what only a run or the real application can show.
```

**This session makes the changes that are left itself,** with the owning skills: what touches both halves, what the export, the genome or an earlier answer settles, and what the user's answers change, those given after the final message included. It then packs each changed library under a new version, installs it in the projects that use it, analyzes, builds and packs every project, and runs what can be run where it is: on an application only as For the build allows.

Without subagents, this session does all three directions and the corrections.

### 4. Make the genome the record

Change it in place, so that it reads as a description of the finished automation:

- a line the build did otherwise is rewritten where it stands, and Different or Dropped says why; a rule, a recipient or an outcome changes only on the user's yes;
- Before the First Run and To Prove on the Real Applications list what is really left, with the names as built;
- Record of the Build: every old part in From Old to New, the parts not rebuilt included; what was checked, with the result; what was not tested, and how to test it;
- `State: as built`, with the date and the path.

It is the hand-off: no completion report and no hand-off folder is written beside it.

### 5. Close

The final message: what was built and where, what differs from today, what was not tested, what has to exist before the first run, and the path of the light genome. It ends with two questions, each skipped when the request answers it:

1. **Deploy it, with its triggers off or started, or not now?** Only the user's answer deploys anything; `State` then also names where it runs. Offer started triggers only once the user has said that the old automation is switched off: until then both would work the same items, and switching it off stands in Before the First Run. Where both are to run side by side for a while, Before the First Run says what keeps them apart instead: an input, a queue, recipients or accounts of its own for each.
2. **Do you also want the full genome?** It describes every step of the finished robot. It is worth having when others will maintain the robot, or when its documentation or a process map is to be made from it; otherwise the light genome is enough.

**On a yes to the full genome:** it is written with `uipath-planner`, `extract "<PROJECTS_DIR>"`, naming the light genome and quoting the yes. Where the host has subagents, start one on your own model for it, since this session's context is full of the build: it invokes the skill, asks nobody, and returns the genome's path, its `CHECK` files, its open questions and where the light genome differs from the projects. An agent that was started cannot start others, so start the reader of each `CHECK` file yourself, on the builder's model, with this prompt alone: "Follow the instructions at the top of `<CHECK file>`." Hand what they return, and the user's answers to the open questions, back to it. Without subagents, invoke the skill here. `uipath-planner` not installed → say the full genome needs it.
