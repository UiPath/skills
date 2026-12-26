# Build

[Working with UiPath genomes](../working-with-uipath-genome.md) › Step 3 of 5

**Goal:** projects that validate and build, and a report that says how far each acceptance criterion is met.

Say "Build `<name>-genome.md`". The agent builds with `uipath-genome`. It reads the answers in the SDD, when there is one, and in the readiness file when you prepared, as your answers, and reads your preferences file when the genome names one.

## Before it asks anything

The build stops, and says why, when the file is not a genome, when a skill the genome names is not installed, or when a component genome it needs is missing and you cannot give its path. When the SDD or the readiness file holds answers that change the genome and were never applied, it names them and asks whether to have them applied first: only `uipath-planner` edits the genome. On a no it stops, since a build past them would build what the answers change.

## What it asks

It asks only what the files of answers leave blank, in batches of up to four. Most questions come with a recommended answer; a business decision comes with none, since its owner decides.

When the questions run past three batches, the SDD or the readiness file leaves items with a default unanswered, or the genome's defaults are values the source runs with, the first question is how you want to answer them, unless your request already said:

```text
The build has about 35 questions: the genome's 12 settings, 8 business decisions for you as process owner, the transaction design, and project setup. How do you want to answer them?

- Batch by batch
- Take the defaults
- Defaults + overrides
- Answer some, file rest
```

Two more options appear when they apply: the SDD's defaults, when the SDD leaves items with a default unanswered, and the source's values, for a genome extracted from a project whose defaults are values the source runs with. "Answer some, file rest" writes what you leave into the readiness file for other people, and the build stops there, as "Prepare the build" does.

The questions cover:

- the genome's open values (its Configuration Questions), then the business decisions and the missing material nobody has answered;
- for a refactor, its own questions ([Rebuilding an existing automation](existing-automations.md#as-a-refactor));
- how to split work done item by item;
- the project: where it goes (a new folder, or an existing project to build into), how closely a rebuild follows the source, whether each library stays a package of its own and where it goes, Windows or cross-platform, the .NET version, the expression language, XAML or C#, where settings live, the packages and their versions, and where the run's logs go;
- the technology for a capability the UiPath skill can build more than one way, such as mail or spreadsheets;
- whether to create the automation's resources in the tenant now ([What reaches your tenant](#what-reaches-your-tenant));
- whether it can reach the application and how far it may go there ([Check and run on the real application](live-healing-pass.md));
- when the agent can run parts of the build in subagents, whether to, on which model, and how many at once.

The build asks the genome's open decisions before anything else: where each is in the source, what it affects, and what every option does to one real case. Your answers go into the genome before anything is built. When some belong to other people, the build writes them into the readiness file for them, and waits.

## Existing projects and libraries

The build looks for libraries that already exist, in the build folder, at a path you name, or on your tenant's feed. A library on the feed that holds what a library of the genome needs is offered as an option, named by package and version with the workflows it lacks; it is the recommended option when it lacks none. It is reused when you pick it, or when you take the defaults and it is the recommended option.

When you build into an existing project, the build copies it first, so the report can list every change. It changes only what the genome requires: a workflow that already does what its step says stays as it is, arguments included; one that does otherwise is rewritten; a missing step is added; a library packs under a new version.

## With nobody to answer

Say "Build `<name>-genome.md`, take the defaults". The build takes the default of every value and the recommended option of each of its own questions, and the report lists each one it took. Before you choose this:

- The genome's open decisions, and any constant whose default is `none` or "not in the export", have to be answered first. The build asks them if you are there. If nobody is, it writes the readiness file, names who has to answer, and stops.
- Nothing is created in the tenant unless your request allows it ("you may create the resources in the tenant"). Without that, every resource is an open item.
- Nothing is deployed. The deploy question is never answered by a default.

## What reaches your tenant

Two answers decide what the build creates or deploys in your tenant:

**The automation's resources, before the build.** When the genome names queues, assets, credentials, storage buckets, connections or Data Fabric entities, the build asks whether to create them in the connected tenant now, and names the tenant. Creating them is recommended, in a folder you name; the folder offered first is `<name> Dev`, created when missing. Created, they serve the local runs and tests before any deploy. Then:

- an asset takes the build's value; one with no value yet stays an open item, since an asset cannot be created empty;
- a Data Fabric entity is loaded with the build's test records;
- a connection waits until you sign in to it in the browser, and a credential asset until you create it in Orchestrator, so no secret passes through the session; the build goes on meanwhile with the parts that need neither;
- a resource already there under its name is used as it stands, never changed;
- triggers are never created at this point, since a trigger starts runs.

**The deploy, after the build.** Once the hand-off is written, the build asks whether to deploy, naming the tenant, with no option recommended: deploy with the triggers off, deploy and start the triggers (offered only when nothing is left for a person to do first), or not now. [After the build](after-the-build.md#deploy) covers what a deploy does.

## What it does

The build runs in one session unless the work is too large for one context. Before it plans, it estimates what it will read and write; only a build past that size is split into parts, by default at most two at once on a smaller model, unless you answered otherwise. A build in one session checks its own work. A build in parts checks each part's result against the files, and a part the main session builds itself is also reviewed in the background by a smaller model.

It turns to you only when it needs you: a connection to sign in, a credential to create, or a design the UiPath skill cannot build as the genome describes, which it puts to you with its options while it goes on with the rest. A setting left empty that would silently change what the run does, or fail only after items were worked, is checked where the settings load, so the run stops there, before any item, and names the setting.

## What you get

- **Projects that validate and build,** with the libraries packed and the solution's pack tried on this machine.
- **For a genome extracted from a project,** the source's UI targets as Object Repository entries, test data from the source's rows, and one credential asset per login account, never a password. Each target carries a label: *verified* once checked on the real application, *shape-verified* when a comparable instance (another environment or version of the same product) settled how its kind of control is driven but not this instance's own captions, and *offline-unverified* until a check reaches it. A UiPath project's Object Repository is carried over as it is.
- **A hand-off folder,** `<name>-handoff/`, beside the project or solution folder. Its `README.md` is the completion report.

| File | What it holds |
| --- | --- |
| `README.md` | The completion report: status, next steps, your answers, a verdict on every acceptance criterion, the decisions the build made, where it differs from the genome, the changes to existing projects, the rulings still to make, and what to expect on a first live run |
| `open-items.md`, `open-items/` | The setup steps for the target environment ([After the build](after-the-build.md#open-items)) |
| `live-checks/` | For targets carried over from a source: what only the real application can settle, screen by screen |
| `applications/` | When the build could explore an application: how each one is driven, with its windows, input methods and selector verdicts |
| `correspondence/` | When you ask for it in the request or your preferences file: where a rebuild or a refactor departs from the source's names and shape, and why. Either way, each workflow the build renamed, moved, merged or split names its source step in a `Built from` annotation |
| `parity/`, `checkpoints/` | For a test suite: which assertion stands for each checkpoint of the source |
| `refactor-plan.md` | For a refactor: the decisions, the differences from the source and what is not proven until it runs |
| `reports/` | For a rebuild: what became of each step's source defects, and what the cleanup removed |
| `integration-check.md` | When the review of the projects against each other has more than five findings; otherwise its findings are in the README |

Every acceptance criterion gets one of five verdicts:

| Verdict | Means |
| --- | --- |
| Met | The code does it, and a run on this machine confirmed it |
| Met (static) | The code does it and validates, but the run needs a system that was out of reach |
| Partial | Built with a gap, which the report names |
| Not met | Nothing in the build addresses it |
| Not verifiable | Nothing the build contains can address it before a run: a manual act, or the target environment's own setup |

A build with no application in reach ends mostly on Met (static). That is a finished build, not a tested one: the check on the real application is where it gets tested.

Next: [Check and run on the real application](live-healing-pass.md), or, with no application in reach, [After the build](after-the-build.md).
