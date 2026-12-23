# Light Build Guide — `build` on a light genome

A light genome says what the automation does and how it is set up on UiPath, with the user's approval; the export it names holds the steps. The build reads both, and leaves the genome as the record of what was built. This guide takes the place of [build-guide.md](build-guide.md) and its read plan; the Critical Rules of [SKILL.md](../SKILL.md) hold.

## Read Plan

| Phase | Condition | Read |
|---|---|---|
| start | — | the light genome whole |
| start | `build`, `State` is `before the build`, and this session has not read the export whole | [source-frameworks-guide.md](source-frameworks-guide.md) § Other frameworks — the framework migration pack, its items 1 and 2; the pack's source guide whole; the renderings of every object a run reaches |
| build | `State` is `as built` | the projects and workflows the change touches; [existing-project-guide.md](existing-project-guide.md) § Building into an existing project |
| build | — | [source-migration-guide.md](source-migration-guide.md) § Credentials and § Source steps that are not UI actions; each owning skill the Projects table needs, invoked, and its mandatory reads before the first file of the kind each governs |
| build | UI activities | [composite-interactions-guide.md](composite-interactions-guide.md), by sections; [ui-verification-guide.md](ui-verification-guide.md) |
| build | UI targets from the export | the pack's selectors guide, by technology; [selector-translation-guide.md](selector-translation-guide.md) with its guide for each technology; [ui-target-migration-guide.md](ui-target-migration-guide.md) § Rules and § Object Repository identity; [offline-definition-workarounds-guide.md](offline-definition-workarounds-guide.md) |
| build | an application is in reach (For the build) | [live-application-guide.md](live-application-guide.md); [live-migration-guide.md](live-migration-guide.md), before the first target |
| build | a doc or tool [package-doc-errata-guide.md](package-doc-errata-guide.md) corrects | that doc's row with the doc; the § Tools rows for the tools in use |
| end | the user wants it deployed | [deploy-guide.md](deploy-guide.md) |

Those guides serve the full build too. Where one names a target spec, a source-fact table, a correspondence table, a brief, a ledger or the hand-off folder, a light build writes none: an Object Repository element's description names the source object and locator it came from, and the genome holds the decisions and the checks still open. Where one turns on a configuration answer, the genome gives it (For the build, On UiPath, Decided); on the Source fidelity answer, the build keeps the source's names, and its shape wherever UiPath's way does not differ.

## Steps

### 1. Start

The approved genome answers the configuration questions; none is asked again. Nothing is built until all of these hold:

- `Approved` carries a date, Still Open reads "None.", and no line is marked `*[Inferred]*`. Otherwise put what is open to the user with what the automation would then do, write the answers in, show what they change, and write `Approved` on the yes. Nobody there to answer → name each question with who answers it, and stop.
- Before the first build, the export is at its path and is the release the genome names. Missing → ask for it; without it there are no steps to build.
- Every owning skill is installed. Missing → name it and stop.

`prepare` ends here, with what is still missing.

**`State` is `as built`:** the finished projects hold the steps, and the export is not needed. Build into them the rows of Decided dated after it; Step 3 then covers what they touch, to the end of the run, with the projects as they were in the export's place.

### 2. Build

**A fresh agent builds, not this session.** What was read to plan the migration would be carried through every step of the build. Where the host has subagents, start one builder on your own model and leave the rows of § Read Plan marked *build* to it. Without them, build here.

**One builder for up to about 1,500 lines of reached steps in the renderings.** Above that, one for each 1,500 or so, at most two at once, each with whole objects that call each other, the libraries first. Never one per workflow or per screen: every builder reads the same guides and package docs again before its first file.

**The brief gives paths and says what is the builder's own;** it retells nothing the files hold:

- this guide, for § Read Plan, the rules below and Step 3's gates; the genome;
- the renderings of its objects, the pack's selectors guide, and the source guide by the sections a step needs (composite actions, value syntax, expressions);
- the project folder, a working folder outside every project, and what other builders hand it;
- what it returns: what is built and validates, where it had to differ from the export or the genome and why, and each question it could not settle. It asks nobody.

A question it returns goes to the user, and the answer back to the same builder, which still holds the work. So does each difference the check finds.

What the builder keeps to, libraries first, each packed for the projects that use it, then the processes in the order work passes through them:

- **The steps come from the export; what a person decided comes from the genome.** Anything else on which the two differ is a mistake in one of them: look at the object itself, and correct the genome in Step 4 when it is wrong.
- **Every file is first written by the agent,** through the owning skill's journey, from the default XAML and the activity docs, never by a script that puts it together. Once it stands, a script may make a mechanical change across files, such as a rename, and every file it touched validates again.
- **Names stay those of the source's author** for projects, workflows and steps, unless the genome says otherwise, and texts are spelled as the genome gives them.
- **Progress is kept in From Old to New:** write a part's line when its workflow validates. A builder that stopped or was compacted goes on with the first part that has none.
- **A question that decides what is written, sent, paid or skipped is never settled by the build.** Everything that does not depend on it is built meanwhile.
- **The tenant is not touched** beyond what the genome says the user allowed.

### 3. Check in three directions

1. **Export to projects:** object by object, every rule, text and failure path is built.
2. **Genome to projects:** every rule, message, file, setting and decision is built as written.
3. **Projects to both:** every condition, message, file and default in the projects stands in the export or in the genome. One that stands in neither goes out, or to the user as a question.

Where the host has subagents, a fresh reader for each process, at most two at once, does the first direction: it gets the renderings, the projects and the genome, changes nothing, and returns each difference with both places. Confirm a difference in the files before it is corrected. The builder does the other two directions for its own part.

The builder corrects what differs, then validates, builds and packs every project, and runs what can be run where it is: on an application only as For the build allows.

### 4. Make the genome the record

Change it in place, so that it reads as a description of the finished automation:

- a line the build did otherwise is rewritten where it stands, and Different or Dropped says why; a rule, a recipient or an outcome changes only on the user's yes;
- Before the First Run and To Prove on the Real Applications list what is really left, with the names as built;
- Record of the Build: every old part in From Old to New, the parts not rebuilt included; what was checked, with the result; what was not tested, and how to test it;
- `State: as built`, with the date and the path.

It is the hand-off: no completion report and no hand-off folder is written beside it.

### 5. Close

The final message: what was built and where, what differs from today, what was not tested, what has to exist before the first run, and the path of the light genome. It ends with two questions, each skipped when the request answers it:

1. **Deploy it, with its triggers off or started, or not now?** Only the user's answer deploys anything; `State` then also names where it runs.
2. **Do you also want the full genome?** It describes every step of the finished robot. It is worth having when others will maintain the robot, or when its documentation or a process map is to be made from it; otherwise the light genome is enough.

**On a yes to the full genome:** it is written with `uipath-planner`, `extract "<PROJECTS_DIR>"`, naming the light genome and quoting the yes. Where the host has subagents, start one on your own model for it, since this session's context is full of the build: it invokes the skill, asks nobody, and returns the genome's path, its open questions and where the light genome differs from the projects. Put the open questions to the user, and hand the answers back to it. Without subagents, invoke the skill here. `uipath-planner` not installed → say the full genome needs it.
