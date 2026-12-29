# Build

[Working with UiPath genomes](../working-with-uipath-genome.md) › Step 3 of 5

**Goal:** projects that validate and build, and a genome that says where each step stands and what was checked.

When your request asked for the build, it starts on your yes to the genome. Otherwise say "Build `<name>-genome.md`": with nothing left open in the genome, asking for the build approves it. The agent builds with `uipath-genome`. It reads the answers in the SDD, when there is one, and in the readiness file when you prepared, as your answers, and reads your preferences file when the genome names one.

## Before it asks anything

The build stops, and says why, when the file is not a genome, when a skill the genome names is not installed, or when a file it needs is missing and you cannot give its path, such as the file of one of its projects. When a decision is still open, it asks you with what the automation would then do, and writes your answer into the genome before anything is built. When the answer belongs to somebody else, it names who has to give it, and waits. When the SDD or the readiness file holds answers that change the genome and were never applied, it names them and asks whether to have them applied first. On a no it stops, since a build past them would build what the answers change.

## What it asks

A genome written for a build holds the decisions and the values already, and what you said about the build is handed over with it. The build asks only what is still missing, in one message, such as which applications it may run the robot on, with which data, and what it may create in the tenant. A genome written with no build in mind, like the documentation of an automation you run, answers little of this, so there the message is longer: where the project goes, its packages, the technology for mail or spreadsheets, how work done item by item is divided. Each question says what the genome shows and what the agent would do. What decides how the automation works is written into the genome. What you allow for this build, such as an application it may run on, is written into the hand-off folder, and the next build asks again.

A rebuild whose source is too large for one session to read is asked more, in batches of up to four questions. Most come with a recommended answer; a business decision comes with none, since its owner decides. They cover:

- the genome's open values (its Configuration Questions), then the business decisions and the missing material nobody has answered;
- for a refactor, its own questions ([Rebuilding an existing automation](existing-automations.md#as-a-refactor));
- how to split work done item by item, when the genome does not say;
- the project: where it goes (a new folder, or an existing project to build into), how closely a rebuild follows the source, whether each library stays a package of its own and where it goes, Windows or cross-platform, the .NET version, the expression language, XAML or C#, where settings live, the packages and their versions, and where the run's logs go;
- the technology for a capability the UiPath skill can build more than one way, such as mail or spreadsheets;
- whether to create the automation's resources in the tenant now ([What reaches your tenant](#what-reaches-your-tenant));
- whether it can reach the application and how far it may go there ([Check and run on the real application](live-healing-pass.md));
- when the agent can run parts of the build in subagents, whether to, on which model, and how many at once.

When these questions run past three batches, the SDD or the readiness file leaves items with a default unanswered, or the genome's defaults are values the source runs with, the first question is how you want to answer them, unless your request already said:

```text
The build has about 35 questions: the genome's 12 settings, 8 business decisions for you as process owner, and project setup. How do you want to answer them?

- Batch by batch
- Take the defaults
- Defaults + overrides
- Answer some, file rest
```

Two more options appear when they apply: the SDD's defaults, when the SDD leaves items with a default unanswered, and the source's values, for a genome extracted from a project whose defaults are values the source runs with. "Answer some, file rest" writes what you leave into the readiness file for other people, and the build stops there, as "Prepare the build" does.

## Existing projects and libraries

The build looks for libraries that already exist, in the build folder, at a path you name, or on your tenant's feed. A library on the feed that holds what a library of the genome needs is offered as an option, named by package and version with the workflows it lacks; it is the recommended option when it lacks none. It is reused when you pick it, or when you take the defaults and it is the recommended option.

When you build into an existing project, the build copies it first, so it can list every change. It changes only what the genome requires: a workflow that already does what its step says stays as it is, arguments included; one that does otherwise is rewritten; a missing step is added; a library packs under a new version.

## With nobody to answer

Say "Build `<name>-genome.md`, take the defaults". The build takes the default of every value and the recommended option of each of its own questions, and says which ones it took. Before you choose this:

- The genome's open decisions, and any constant whose default is `none` or "not in the export", have to be answered first. The build asks them if you are there. If nobody is, it names who has to answer, and stops.
- Nothing is run on a real application or sent to anybody unless the genome or your request allows it.
- Nothing is created in the tenant unless your request allows it ("you may create the resources in the tenant"). Without that, every resource is an open item.
- Nothing is deployed. The deploy question is never answered by a default.

## What reaches your tenant

Two answers decide what the build creates or deploys in your tenant:

**The automation's resources, before the build.** When the genome names queues, assets, credentials, storage buckets, connections or Data Fabric entities, the agent asks whether to create them in the connected tenant now, among its questions before the genome is written when a build follows, otherwise at the build. Creating them is recommended, in a folder you name; the folder offered first is `<name> Dev`, created when missing. Created, they serve the local runs and tests before any deploy. Then:

- an asset takes the build's value; one with no value yet stays an open item, since an asset cannot be created empty;
- a Data Fabric entity is loaded with the build's test records;
- a connection waits until you sign in to it in the browser, and a credential asset until you create it in Orchestrator, so no secret passes through the session; the build goes on meanwhile with the parts that need neither;
- a resource already there under its name is used as it stands, never changed;
- triggers are never created at this point, since a trigger starts runs.

**The deploy, after the build.** At its end the build asks whether to deploy, naming the tenant, with no option recommended: deploy with the triggers off, deploy and start the triggers (offered only when nothing is left for a person to do first), or not now. [After the build](after-the-build.md#deploy) covers what a deploy does.

## What it does

The session you are in builds, as long as it can hold the work. Larger work goes to other agents, at most two at once on a smaller model unless you answered otherwise, and what they need from you still reaches you in your session.

Every build checks its result against the genome and corrects what is missing or different. A rebuild is also reviewed by agents that built none of it. They hold it against the genome, and against the source where the genome leaves a doubt, and list what they find, and the session you are in corrects it. A fault the old automation has too is left as it is and brought to you.

It turns to you only when it needs you: a connection to sign in, a credential to create, or a design the UiPath skill cannot build as the genome describes, which it puts to you with its options while it goes on with the rest. A setting left empty that would silently change what the run does, or fail only after items were worked, is checked where the settings load, so the run stops there, before any item, and names the setting.

## What you get

- **Projects that validate and build,** with the libraries packed and the solution's pack tried on this machine.
- **For a genome extracted from a project,** the source's UI targets as Object Repository entries, test data from the source's rows, and one credential asset per login account, never a password. Each target carries a label: *verified* once checked on the real application, *shape-verified* when a comparable instance (another environment or version of the same product) settled how its kind of control is driven but not this instance's own captions, and *offline-unverified* until a check reaches it. A UiPath project's Object Repository is carried over as it is.
- **The genome, brought to what was built.** A line the build had to do otherwise is corrected, and the choices the build made are in Decided. It holds nothing of the build itself, so you can have it built again from nothing at any time, for another environment or with a newer version.
- **The hand-off folder's `README.md`.** When, where and in which version the automation was built, the file each step stands in, what each took over from the source in a rebuild, what a run showed, what was only read in the code and what was not tried. A small build's is a page.
- **A hand-off folder,** `<name>-handoff/`, beside the project or solution folder, with what is left to do: `open-items.md`, the setup steps for the target environment ([After the build](after-the-build.md#open-items)), and `live-checks.md`, what only the real application can settle, screen by screen.

The final message says what was built and where, what differs from today in a rebuild, what was not tried, and what you still have to decide.

### The report of a large rebuild

For a rebuild whose source is too large for one session to read, the hand-off folder also holds a completion report, `README.md`, and more files where they apply:

| File | What it holds |
| --- | --- |
| `README.md` | The completion report: status, next steps, your answers, a verdict on every acceptance criterion, the decisions the build made, where it differs from the genome, the changes to existing projects, the rulings still to make, and what to expect on a first live run |
| `open-items/` | The setup steps only one project needs, a file per project |
| `live-checks/` | In place of `live-checks.md`: a file per project |
| `applications/` | When the build could explore an application: how each one is driven, with its windows, input methods and selector verdicts |
| `correspondence/` | When you ask for it in the request or your preferences file: where a rebuild or a refactor departs from the source's names and shape, and why |
| `parity/`, `checkpoints/` | For a test suite: which assertion stands for each checkpoint of the source |
| `refactor-plan.md` | For a refactor: the decisions, the differences from the source and what is not proven until it runs |
| `reports/` | For a rebuild: what became of each step's source defects, and what the cleanup removed |
| `integration-check.md` | When the review of the projects against each other has more than five findings; otherwise its findings are in the README |

The report gives every acceptance criterion one of five verdicts:

| Verdict | Means |
| --- | --- |
| Met | The code does it, and a run on this machine confirmed it |
| Met (static) | The code does it and validates, but the run needs a system that was out of reach |
| Partial | Built with a gap, which the report names |
| Not met | Nothing in the build addresses it |
| Not verifiable | Nothing the build contains can address it before a run: a manual act, or the target environment's own setup |

A build with no application in reach is finished, not tested: most of its criteria are only read in the code, which the report calls Met (static). The check on the real application is where they get tested.

Next: [Check and run on the real application](live-healing-pass.md), or, with no application in reach, [After the build](after-the-build.md).
