# New Automation Build Guide — `build` from the genome alone

The genome holds what the automation does step by step, with the user's approval, and nothing else at hand does. A rebuild whose source is gone is built the same way, its screens as those of an application out of reach. "The builder" is this session, or the agent § 2 starts for larger work. This guide takes the place of [build-guide.md](build-guide.md)'s read plan; its § Start and the Critical Rules of [SKILL.md](../SKILL.md) hold.

## Read Plan

| Who and when | Condition | Read |
|---|---|---|
| this session, start | — | [configuration-questions-guide.md](configuration-questions-guide.md) § One list of what a build needs to know, which names the rest |
| builder | — | what its brief names (§ 2) |
| builder | a project starts from the REFramework template (its Type) | [reframework-build-guide.md](reframework-build-guide.md), before that project's first file; the genome's sections hold every answer it names, and what the builder returns is every report |
| builder | a package doc or a tool that [package-doc-errata-guide.md](package-doc-errata-guide.md) corrects | its row, with the doc |
| builder | Conditions of the Build names resources that may be created in the tenant | [platform-resources-guide.md § Creating the resources](platform-resources-guide.md) |
| builder | the projects are delivered in a solution, or one of them is a library | [process-build-guide.md § Solution and projects](process-build-guide.md), items 1 and 5 |
| builder | its project is a coded app or an action app | [platform-resources-guide.md § A coded app's local run](platform-resources-guide.md) |
| builder | several projects | [process-build-guide.md § Wiring handoffs](process-build-guide.md) |
| builder | it builds test cases | [test-execution-guide.md](test-execution-guide.md) § Test cases, § Rules and § Test data — pipeline |
| builder | Platform Dependencies holds a Data model objects table | [data-model-objects-guide.md](data-model-objects-guide.md), the sections it opens with |
| builder | a step carries a Decision Capture block, or a component's Interface names the SDD it is built from | [genome-reading-guide.md](genome-reading-guide.md) § Components and § Interface |
| builder | an `Approved change` row waits | [existing-project-guide.md](existing-project-guide.md) whole; the genome holds the answers to the questions it names |
| this session, end | — | [handoff-guide.md](handoff-guide.md) |
| builder, end | the target environment needs setup | [open-items-guide.md](open-items-guide.md) by sections: each headed "every file", and those of the UiPath services the automation uses |
| this session, end | the user wants it deployed | [deploy-guide.md](deploy-guide.md) |

## Steps

### 1. Start

[build-guide.md § Start](build-guide.md#start) says what has to hold. Then:

- Conditions of the Build says which applications the build can reach, whether the robot may be run on them and with which data, what may be created in the tenant, and whether a part that runs only there may be uploaded and run for a test. An instance the genome only names is no yes, and without one, or with nobody to ask, the build looks and creates nothing.
- `uipath-solution` is installed where the projects are delivered in a solution. Missing → name it and stop.

### 2. Build

**This session builds,** also when it wrote the genome, as long as it holds the work ([build-guide.md § Start](build-guide.md#start)): it reads what the brief below names, but for what it has read already, and works as § 2 from "What the build keeps to" on and § 3 say. Ask the user first for what only they can do: to sign in to an application the automation works in on the screen, and to make a connection that Conditions of the Build allows and that does not exist yet.

**The order, whichever skills the projects need:** the solution and in it what the projects share first (the tables, queues, settings and connections the genome names), then each project after those it starts, so the coordinator comes last.

**Larger work** goes to one agent for all the projects, on a smaller model of this session's family but never the smallest, and on its own where there is none between: a second one would read the genome, the request and the tools again, and know the first one's projects only from their files. Where the projects need more than three owning skills besides `uipath-solution`, two build one after the other, since a builder carries every guide it has read to its last call: the first the solution, what the projects share and the projects that others start, the second the projects that start them. One that returns with projects left, because its context filled, is followed by a fresh one with the same brief and its line for that. An automation whose own files pass what one agent holds is divided by whole steps between several, which work as [rebuild-guide.md § 2. Build](rebuild-guide.md) says under "For several builders". The brief is this text, filled in:

```text
You build the automation <GENOME_MD> describes, in <PROJECTS_DIR>. Work with absolute paths and keep your working files in
<WORK_DIR>.
<an Approved change row waits: Change these projects for what the row names,
alone, in the workflows <those the change touches> and wherever its effect reaches in the runs before and after it. Copy
them into <WORK_DIR> first, keep every other behaviour, and pack under a new version.>
Read in one message: <GENOME_MD>, <the file of each project you build, where Components links one>, <the preferences file it names>, <each file of the request the automation works with>, and
<SKILL_DIR>/references/new-automation-build-guide.md, whose § 2 from "What the build keeps to" on and § 3 are your rules.
Open another guide of that folder only where its Read Plan names it for the builder.
<The first of two builders: Build <NAMES> alone, and check and return them as § 3 says; the next builder joins the projects, packs the
solution and writes the lists. Return also what those lists need for yours.>
<Projects left by a builder before you: <NAMES> stand in <PROJECTS_DIR>; build the rest. That builder returned: <…>>
<One of several at the same time: you are part <N>; read <WORK_DIR>/shared.md and each shared-<N>.md there, and work as
<SKILL_DIR>/references/rebuild-guide.md § 2 says under "For several builders".>
<Several projects: Handoffs binds both sides of a hand-over: build each side to its names and types, and return what
cannot be built so.>
Invoke the skill Components names for a project when you come to that project, `uipath-solution` for the solution, and
build as it says: what to read of it and of the package docs, and when, is that skill's to say. If your context is compacted before all
the projects stand, finish the one you are on and return, naming those left.
Where it would ask the user for a technical choice, the genome and the preferences file answer first, then what it
recommends, then the framework this machine supports and the latest stable packages; name each in what you return. Where it
would ask for leave to touch something, the answer is no, and you return the question.
What the user said: "<the request, verbatim>" <what is known of this machine>
Ask nobody, and change nothing in the genome. Return: what was built and what the runs showed; the table of § 3; where the
projects differ from the genome, and why; each question that decides what is written, sent, paid or skipped, with what
each answer does to one real case; what the runs changed; what was not tried.
```

#### What the build keeps to

- **The genome says what, the owning skill how.** Every step, rule, message and outcome of the genome is built, and nothing it does not name. Where it leaves a point open that decides what is written, sent, paid or skipped, build everything that does not depend on it, let the run fail where the missing step stands with the question as its message, so that nobody takes the rest for the whole automation, and return the question; any other point takes the simplest reading and is returned.
- **What the genome leaves to the build is settled before the step that rests on it.** An SDD Build Assumption: the skill its entry names confirms it, and where it does not hold, the entry's `instead:` is built. A reading checked against the application: look, where the application may be looked at; otherwise build the reading, and its check is a row of the live checks. What was found is returned.
- **What the owning skill cannot build as the genome has it** (a job started without waiting from a product that waits for it, a field of a type the store lacks) is never replaced unasked: the genome's design stays, the missing piece is a step of the setup list, and the question is returned with each stand-in and what it would change.
- **The projects are the genome's,** each of the Type it names — a flow whose `Decided:` line names several projects makes those — with one workflow for each piece of work a maintainer would look for by name.
- **Values.** A setting is what the genome makes it, an asset where Platform Dependencies lists one; where it does not say, an asset where the tenant may hold one, otherwise an argument of the process or a key of its configuration, with the genome's default. A constant stands in the project once, and a credential is read from its asset. A setting left empty is checked where the settings load, and stops the run with its name, where its empty value would silently change what the run does (an end time that counts as reached, a filter that then matches everything), or where a value of a fixed form would fail only after items were worked (a time that does not parse); one the source gives a default when it is empty is built with that default. The folder of an Orchestrator resource is a setting, empty in the delivered project, where it means the job's own: a folder name left in the package sends every job there, and the pack does not report it.
- **Names and texts are for whoever maintains the project:** what a step does, in the words of the work, and where that does not show it, why. Neither a step number of the genome, an id or a line of a source, nor anything about this build (a question, a finding, a part) is named in them; only the description of a migrated Object Repository element names its source.
- **Screens.** Where the application is in reach, each target is captured there and stands in the Object Repository; where it is not, it is the owning skill's placeholder, and what it needs is returned. A result the genome states for a step is checked by that activity (`VerifyOptions`, with `Retry` off unless the genome repeats the action); an activity of its own checks only what the flow branches on. What a step parses is read from the screen first, in every form shown there, and the parsing tried on it; a form not shown is returned as not tried.
- **Runs** go as far as the genome allows; outside them nothing is submitted, saved or confirmed. A run sends mail or messages only to an address the user gave for tests, and where there is none the sending is read in the code. Runs work on copies of the user's files, one per path the data at hand gives: the normal course, a second run after it, and each failure that can be brought about from outside the project. One run settles every rule it passes. Once the normal course works, the other cases are prepared together and run one after another, as many to a command as end within four minutes: an agent's context is kept ready for about five minutes between two replies, and after that all of it is charged again. The command prints a line per case with how it ended and what it left behind; only a case that did not end as the genome says is looked into. A case that needs a changed project or an invented screen to appear is not run but read in the code; so is a failure that could lock an account or reach somebody, except on a test copy. A wait longer than a minute is run with a short value, given as an argument or a setting of that run; one that neither sets is read in the code. What only a run on this machine needs is an argument of that run, never a change to the project.
- **The machine and the tenant** stay as they were, but for what the genome allows: windows, processes and files that were there before are left alone.

### 3. Check

The builder goes through the genome once more, statement by statement, against the finished files, and corrects the project where it lacks something or differs; a mistake in the genome is returned. It takes out what nothing uses (a variable, a setting, a file of its own work), then validates, builds and packs. It returns one table, which this session, where it built, writes to `<WORK_DIR>/check.md` before Step 4: every rule, message and acceptance criterion of the genome, a criterion by its number, with **run** (a run showed it), **read** (it is in the code, with what kept it from being run) or **not met** (with what is missing), and the file it stands in.

**Several projects** are then joined: each row of Handoffs against what both projects declare (the name that is started, every value's name and type, which are required), and each shared table and queue against what every project writes and reads; one case of the genome followed from the first project to the last, run where that needs no deploy and read where it does, with the values as they arrive; then the solution is packed as § Wiring handoffs says. After any correction, one of § 4 included, the hand-overs it touches are checked and the solution is packed again.

The builder writes `open-items.md` in the hand-off folder when the environment needs anything before the first run. Where an application was not in reach, `live-checks.md` stands beside it: a row for each target and each result only that application can show, in the columns Screen (or system) | Element or step | Check | Why | Needs (read-only, or run) | State (open).

### 4. Hand over

The questions the build raised go to the user, and the answers, with any correction the user makes later, into the projects. Where agents built them, the one whose projects an answer touches gets it, since it still holds them, the last one where it touches the projects of both, and this session opens the files only where a returned table and the genome do not agree. No second reader is started.

Then it brings the genome, in place, to what was built, so that it reads as a description of the finished automation and holds nothing of the build itself: a line the build did otherwise is rewritten where it stands; a choice the build made that somebody maintaining it would ask about is a row of Decided; an `Approved change` row that was built comes out. A rule, a recipient or an outcome changes only on the user's yes.

And it writes the hand-off folder's `README.md` as [handoff-guide.md](handoff-guide.md) says: Steps from the builder's table, each acceptance criterion by its number as the table has it after the last correction, what else the runs showed and what was not tried.

**The final message:** what was built and where, what the runs showed, each acceptance criterion not met, what was not tried, what the user has to know or decide, and the paths of the genome and the hand-off folder. It ends with one question, skipped when the request answers it: **deploy it, with its triggers off or started, or not now?** The question names the tenant, and only the answer deploys anything. Offer started triggers only when the setup list leaves no sign-in or password to a person.

**A change that was approved in the genome** (an `Approved change` row waits): the same steps, for what the row names, the brief with its line for that; the projects are copied first, and each changed one packs under a new version. Where the automation is deployed, the setup list holds its upgrade ([open-items-guide.md](open-items-guide.md) rule 11). A live check still open stays open.

**The live checks, once the application can be reached:** ask which instance it is, whether the robot may run there and with which data, or only be looked at. The targets that are still placeholders are captured as [live-application-guide.md § Authored genomes — capturing targets live](live-application-guide.md) says, then the open rows are closed, the read-only ones first, the others once the steps of the setup list they need are done. Where the application does something the genome does not know, and it decides what is written, sent, paid or skipped, the user says what follows, as a row of Decided. Corrections go into the projects under new versions; the README of the hand-off folder says what was confirmed, where and when, and names the last decision the projects now hold.
