# New Automation Build Guide — `build` on the light genome of a new automation

The light genome of a new automation holds what it does step by step, with the user's approval: its Source is a request, and there is no export. An agent that starts with the genome and little else builds it, one for each skill its projects need, so that no step carries what was read to write the genome or to build another part. This guide takes the place of [build-guide.md](build-guide.md) and its read plan; the Critical Rules of [SKILL.md](../SKILL.md) hold.

## Read Plan

| Who and when | Condition | Read |
|---|---|---|
| builder | — | what its brief names (§ 2) |
| builder | a project starts from the REFramework template (its Kind) | [reframework-build-guide.md](reframework-build-guide.md), before that project's first file. Work Items stands there for the store answer, Rules and Bad Input and Failures for the outcomes table, Settings for the configuration answers, and what the builder returns for every report |
| builder | a package doc or a tool that [package-doc-errata-guide.md](package-doc-errata-guide.md) corrects | its row, with the doc |
| first builder | For the build names resources that may be created in the tenant | [platform-resources-guide.md § Creating the resources](platform-resources-guide.md) |
| first builder | the projects are delivered in a solution | [process-build-guide.md § Solution and projects](process-build-guide.md), item 1 |
| builder | its project is a coded app or an action app | [platform-resources-guide.md § A coded app's local run](platform-resources-guide.md) |
| last builder | several projects | [process-build-guide.md § Wiring handoffs](process-build-guide.md); Between the Projects stands there for the Handoffs rows, what each project declares for its Interface |
| last builder, end | the target environment needs setup | [open-items-guide.md](open-items-guide.md) by sections: each headed "every file", and those of the UiPath services the automation uses |
| this session, end | the user wants it deployed | [deploy-guide.md](deploy-guide.md) |

## Steps

### 1. Start

The approved genome answers the configuration questions. Nothing is built until all of these hold:

- `Approved` carries a date, Still Open reads "None.", and no line is marked `*[Inferred]*`. Otherwise put what is open to the user with what the automation would then do, write the answers in, show what they change, and write `Approved` on the yes. Nobody there to answer → name each question with who answers it, and stop.
- For the build says which applications the build can reach, whether the robot may be run on them and with which data, what may be created in the tenant, and whether a part that runs only there may be uploaded and run for a test. What it leaves out is asked now; an instance the genome only names is no yes, and without one the build looks and creates nothing.
- Every skill a project's Kind names is installed, and `uipath-solution` where they are delivered in a solution. Missing → name it and stop.

`prepare` ends here, with what is still missing.

### 2. Build

**A session that began with the genome builds itself.** One that wrote the genome, or did other work before, starts one agent for it, on a smaller model of its family but never the smallest, and on its own model where there is none between; on a host without subagents it builds here too. Ask the user first for what only they can do: to sign in to an application the automation works in on the screen, and to make a connection that For the build allows and that does not exist yet.

**Projects of several skills have an agent for each skill,** which builds all the projects of its skill; a session that began with the genome leads them and builds none. A project is built after those it starts, so the coordinator comes last. The first agent works alone and also makes what the projects share: the solution, and in it the tables, queues, settings and connections the genome names; after it, two that need nothing from each other may run at once, never more. The last also joins the projects (§ 3). One builder alone is the first and the last.

The brief is this text, filled in:

```text
You build the automation <GENOME_MD> describes, in <PROJECTS_DIR>. Work with absolute paths and keep your working files in
<WORK_DIR>.
<State is as built: Change these projects for the rows <N> to <M> of Decided alone, in the workflows <those the change
touches> and wherever its effect reaches in the runs before and after it. Copy them into <WORK_DIR> first, keep every other
behaviour, and pack under a new version.>
Read in one message: <GENOME_MD>, <the preferences file it names>, <each file of the request the automation works with>, and
<SKILL_DIR>/references/new-automation-build-guide.md, whose § 2 from "What the build keeps to" on and § 3 are your rules.
Open another guide of that folder only where its Read Plan names it for the builder.
<Several skills: Of the projects, build <NAMES> alone, <First: after making the solution and in it what the projects share>
<Others: inside the solution <SOLUTION_DIR>, which has what they share>. Other agents build the rest: <each with its path, or
"not yet">. Between the Projects binds both sides of a hand-over: build yours to its names and types, and return what cannot be
built so. <Last: When yours stand, join the projects as § 3 says. The others returned for the lists of § 3: <…>>>
Then invoke <the skill the projects' Kind names> and build as it says: what to read of it and of the package docs, and when, is
that skill's to say.
Where it would ask the user for a technical choice, the genome and the preferences file answer first, then what it
recommends, then the framework this machine supports and the latest stable packages; name each in what you return. Where it
would ask for leave to touch something, the answer is no, and you return the question.
What the user said: "<the request, verbatim>" <what is known of this machine>
Ask nobody, and change nothing in the genome. Return: what was built and what the runs showed; the table of § 3; where the
projects differ from the genome, and why; each question that decides what is written, sent, paid or skipped, with what
each answer does to one real case; what the runs changed; what was not tried.
<Several skills, not the last: Also what has to exist before the first run, and the live checks left, for the lists of § 3.>
```

What the build keeps to:

- **The genome says what, the owning skill how.** Every step, rule, message and outcome of the genome is built, and nothing it does not name. Where it leaves a point open that decides what is written, sent, paid or skipped, build everything that does not depend on it, let the run fail where the missing step stands with the question as its message, and return the question; any other point takes the simplest reading and is returned.
- **The projects are the genome's,** each of the Kind it names, with one workflow for each piece of work a maintainer would look for by name.
- **Values.** A setting is an asset where the tenant may hold one, otherwise an argument of the process or a key of its configuration, with the genome's default. A constant stands in the project once, and a credential is read from its asset. An empty setting that would silently change what the run does stops the run with the setting's name. The folder of an Orchestrator resource is a setting, empty in the delivered project, where it means the job's own.
- **Names and texts are for whoever maintains the project:** what a step does, in the words of the work, and where that does not show it, why. Neither a step number of the genome nor anything about this build is named in them.
- **Screens.** Where the application is in reach, each target is captured there and stands in the Object Repository; where it is not, it is the owning skill's placeholder, and what it needs is returned. A result the genome states for a step is checked by that activity (`VerifyOptions`, with `Retry` off unless the genome repeats the action); an activity of its own checks only what the flow branches on. What a step parses is read from the screen first, in every form shown there, and the parsing tried on it; a form not shown is returned as not tried.
- **Runs** go as far as the genome allows; outside them nothing is submitted, saved or confirmed. A run sends mail or messages only to an address the user gave for tests, and where there is none the sending is read in the code. Runs work on copies of the user's files, one per path the data at hand gives: the normal course, a second run after it, and each failure that can be brought about from outside the project. One run settles every rule it passes. Once the normal course works, the other cases are prepared together and run one after another in one command, which prints a line per case with how it ended and what it left behind; only a case that did not end as the genome says is looked into. A case that needs a changed project or an invented screen to appear is not run but read in the code; so is a failure that could lock an account or reach somebody, except on a test copy. What only a run on this machine needs is an argument of that run, never a change to the project.
- **The machine and the tenant** stay as they were, but for what the genome allows: windows, processes and files that were there before are left alone.

### 3. Check

The builder goes through the genome once more, statement by statement, against the finished files, and corrects the project where it lacks something or differs; a mistake in the genome is returned. It takes out what nothing uses (a variable, a setting, a file of its own work), then validates, builds and packs. It returns one table: every rule, message and case of the genome, with **run** (a run showed it), **read** (it is in the code, with what kept it from being run) or **missing**, and the file it stands in.

**With several agents** each checks and returns what its own projects do. The last one joins them: each row of Between the Projects against what both projects declare (the name that is started, every value's name and type, which are required), and each shared table against what every project writes and reads; follows one case of the genome from the first project to the last, run where that needs no deploy and read where it does, with the values as they arrive; then packs the solution as § Wiring handoffs says. A project that departs from the genome is returned, and this session has its agent correct it. After any correction, one of § 4 included, the last agent checks the hand-overs it touches and packs again.

The builder, the last one where there are several, writes `<slug>-handoff/open-items.md`, beside the projects and never inside one, when the environment needs anything before the first run. Where an application was not in reach, `live-checks.md` stands beside it: a row for each target and each result only that application can show, in the columns Screen (or system) | Element or step | Check | Why | Needs (read-only, or run) | State (open).

### 4. Hand over

This session puts the questions that came back to the user, and sends the answers, and any correction the user makes later, to the agent that built the projects, which still holds them; without one it makes them itself. It opens the files only where a returned table and the genome do not agree; no second reader is started. A rule, message or case that stands in none of the tables of several agents goes back to the one whose project it belongs to.

Then it completes the genome in place, so that it reads as a description of the finished automation:

- a line the build did otherwise is rewritten where it stands; a rule, a recipient or an outcome changes only on the user's yes;
- Record of the Build, Checked: what was run, with the result, and what was only read in the code;
- Decided: each choice the build made that somebody maintaining it would ask about;
- `State: as built` with the date, the number of the last decision the projects hold and the path, and `Hand-off` with the paths of the lists written.

**The final message:** what was built and where, what the runs showed, what was not tried, what the user has to know or decide, and the paths of the genome and the lists. It ends with two questions, each skipped when the request answers it:

1. **Deploy it, with its triggers off or started, or not now?** The question names the tenant, and only the answer deploys anything. Offer started triggers only when the setup list leaves no sign-in or password to a person.
2. **Do you also want the full genome?** It describes every step of the finished robot, for its documentation or a process map. On a yes: [light-build-guide.md § 5. Close](light-build-guide.md), its paragraph on that yes.

**A change to an automation built this way** (`State` is `as built`): the same steps, for the rows of Decided after the last decision it names, the brief with its line for that. Where `State` names a deployment, the setup list holds its upgrade ([open-items-guide.md](open-items-guide.md) rule 11). A live check still open stays open.

**The live checks, once the application can be reached:** as [light-build-guide.md § 1. Start](light-build-guide.md) says of a system that can be reached now, with this guide's builder in the place of its own.
