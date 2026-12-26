# One-Project Build Guide — `build` of one new project from an authored genome

One agent that starts with the genome and little else builds the project, so that no step carries what was read to write the genome. This guide takes the place of [build-guide.md](build-guide.md) and its read plan; [SKILL.md § Setup](../SKILL.md) says when, and its Critical Rules hold.

## Read Plan

| Who and when | Condition | Read |
|---|---|---|
| this session, start | an entry of the genome's Open Decisions is open, or a constant has no default | [configuration-questions-guide.md § Open decisions](configuration-questions-guide.md) |
| this session, start | an SDD or a readiness file is beside the genome | [configuration-questions-guide.md § The SDD and the readiness file](configuration-questions-guide.md), whose edits not yet made come before the build |
| builder | the build reads a package doc or uses a tool that [package-doc-errata-guide.md](package-doc-errata-guide.md) corrects | its row, with the doc |
| builder | the project starts from the REFramework template (§ 2) | [reframework-build-guide.md](reframework-build-guide.md), before its first file |
| builder | the user allowed resources to be created in the tenant | [platform-resources-guide.md § Creating the resources](platform-resources-guide.md) |
| builder, end | the target environment needs setup | [open-items-guide.md](open-items-guide.md) by sections: each headed "every file", and those of the UiPath services the project uses |
| this session, end | the user wants it deployed | [deploy-guide.md](deploy-guide.md) |

## Steps

### 1. Start

**Nothing is built while a question of the genome is open.** Ask every open one first. One whose answerer is not here is named with who answers it, and the build stops ([prepare-guide.md](prepare-guide.md) writes it down for them).

Then ask in one message what the genome, the request and the answers beside the genome ([SKILL.md § Setup](../SKILL.md)) do not settle, each with what you would do:

- the applications the build can reach: which instance, whether the robot may be run on it, and with which data. A genome that names an instance is no yes, and without one the build only looks;
- the settings with no default;
- the resources of Platform Dependencies other than triggers: whether the build creates them, the question naming the tenant and the folder. Without a yes each is a setup step.

Every other question takes the genome's default or the owning skill's, and the hand-off names it. In a run nobody can reply in, the build only looks, creates nothing and leaves a setting with no default empty.

### 2. Build

**A session that began with the genome builds the project itself.** One that wrote the genome, or did other work before, starts one agent for it, on a smaller model of its family but never the smallest, and on its own model where there is none between; on a host without subagents it builds here too. Where the project works on the screen, ask the user first to sign in to whatever only they can sign in to. The project goes where the request says, otherwise beside the genome, with a `work/` folder for what the build needs itself. The brief is this text, filled in:

```text
You build the automation <GENOME_MD> specifies, as one new project in <PROJECTS_DIR>. Work with absolute paths and keep
your working files in <WORK_DIR>.
Read in one message: <GENOME_MD>, <the preferences file it names>, <each file of the request the project works with>, and
<SKILL_DIR>/references/one-project-build-guide.md, whose § 2 from "What the build keeps to" on and § 3 are your rules.
Open another guide of that folder only where its Read Plan names it for the builder.
Then invoke uipath-rpa and build as it says: what to read of it and of the package docs, and when, is that skill's to say.
Where it would ask the user, take what it recommends, otherwise the framework this machine supports and the latest stable
packages; the hand-off names each.
What the user said: "<the request, verbatim>" <their answers, given since or in a file, and what is known of this machine>
Ask nobody, and change nothing in the genome. Return: what was built and what the runs showed; each criterion that is not
Met; where the project differs from the genome, and why; each question that decides what is written, sent, paid or
skipped, with what each answer does to one real case; what the runs changed; the paths of the hand-off.
```

What the build keeps to:

- **The genome says what, the owning skill how.** Every step, rule, message and outcome of the genome is built, and nothing it does not name. Where it leaves a point open that decides what is written, sent, paid or skipped, build everything that does not depend on it, let the run fail where the missing step stands with the question as its message, and return the question; any other point takes the simplest reading, named in the hand-off.
- **The plainest project that does the work:** a main workflow, and one workflow for each piece of work a maintainer would look for by name. It starts from the REFramework template when the run records an item that failed, reopens the applications and goes on with the next. Where a failed item ends the run, the template has nothing to do, and a loop says the same in less.
- **Values.** A setting the genome's Interface names is an argument of the process with its default; any other is an asset where the tenant may hold one, otherwise an argument too. A constant stands in the project once, and a credential is read from its asset. An empty setting that would silently change what the run does stops the run with the setting's name. The folder of an Orchestrator resource is a setting, empty in the delivered project, where it means the job's own.
- **Names and texts are for whoever maintains the project:** what a step does, in the words of the work, and where that does not show it, why. Neither the genome's step numbers nor anything about this build is named in them.
- **Screens.** Where the application is in reach, each target is captured there and stands in the Object Repository; where it is not, it is the owning skill's placeholder, listed in the hand-off. A result the genome states for a step is checked by that activity (`VerifyOptions`, with `Retry` off unless the genome repeats the action); an activity of its own checks only what the flow branches on. What a step parses is read from the screen first, in every form shown there, and the parsing tried on it; a form not shown is listed as not tried.
- **Runs** go as far as the user allowed; outside them nothing is submitted, saved or confirmed. They work on copies of the user's files, one run per path the data at hand gives: the normal course, a second run after it, and each failure that can be brought about from outside the project. One run settles every criterion it passes. A case that needs a changed project or an invented screen to appear is not run: it is read in the code and counts as Met (static); so is a failure that could lock an account or reach somebody, except on a test copy. What only a run on this machine needs is an argument of that run, never a change to the project.
- **The machine and the tenant** stay as they were, but for what the user allowed: windows, processes and files that were there before are left alone.

### 3. Check and write the hand-off

The builder goes through the genome once more, statement by statement, against the finished files, and corrects the project where it lacks something or differs; a mistake in the genome goes into the hand-off. It takes out what nothing uses (a variable, a setting, a file of its own work), then validates and builds. Then it writes, in `<slug>-handoff/` beside the project:

- `README.md`, for whoever maintains it: what was built and from which genome, how it is run, the criteria, the choices made and why, where it differs from the genome, what a live run may show that looks like a fault, and what the runs changed. The criteria are a table: Criterion, Verdict, Where or what is missing. Verdicts: Met, by a run; Met (static), in the code, with what kept it from being run; Partial; Not Met.
- `open-items.md`, for whoever sets up the environment, when it needs anything before the first run.

### 4. Close

This session puts the questions that came back to the user, and sends the answers, and any correction the user makes later, to the agent that built the project, which still holds it; without one it makes them itself. It opens the files only where a returned statement and the genome do not agree; no second reader is started.

A correction that changes a rule, a recipient or an outcome also changes the genome: offer it as a `uipath-planner` edit.

The final message: what was built and where, what the runs showed, what was not tried, what the user has to know or decide, and the paths of the hand-off. It ends with one question, skipped when the request answers it: deploy it to the tenant it names, with its triggers off, with them started, or not now. Only the answer deploys anything, and started triggers are offered only when the setup steps leave no sign-in or password to a person.
