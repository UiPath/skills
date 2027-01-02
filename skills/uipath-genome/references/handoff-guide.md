# Hand-off Guide — the folder beside the projects

Read once the questions of a build are answered, since the README is written from then on, and in a `change` before it is brought up to date. The genome says what the automation is, as it was built, and can be built again from nothing; what belongs to this one build stands here: where it is, how it was checked, what is left to do.

The folder is `<slug>-handoff/`, named with the genome's slug, beside the projects or the solution and never inside one, whose package would ship it.

| File | For | Written |
|---|---|---|
| `README.md` | whoever maintains or changes the automation | every build, below |
| `open-items.md` | whoever sets up the environment, who has not read the genome | when anything has to be done before the first run: [open-items-guide.md](open-items-guide.md) |
| `live-checks.md` | whoever tries it on the real applications | when an application the build relied on was not in reach, or a target or result only it can show, which every rebuild with recorded targets has: [ui-target-migration-guide.md § Verifying targets](ui-target-migration-guide.md) for a rebuild's rows |
| `applications/<application-slug>.md` | whoever repairs a screen | when a reachable application was explored: [live-migration-guide.md § Exploring](live-migration-guide.md) |
| `correspondence/<component>.md` | whoever compares the rebuild with its source node by node | when the request or the preferences file asks for it, or the user accepts a migration's offer of it ([execution-guide.md § 5](execution-guide.md)): [source-migration-guide.md § What the executor records](source-migration-guide.md) |
| `parity/<TestCase>.md`, `checkpoints/<component>.md` | whoever compares two test runs | with each migrated test component: [test-execution-guide.md § Result parity](test-execution-guide.md) |

Any other file the request or the preferences file asks for stands beside them. Each is read alone by its own reader. No rule of the automation stands only here, and no step left to do stands in the README.

## README.md

As long as the build needs: a section with nothing to hold is left out, so that a small build's README is a page.

````markdown
# <Automation>: hand-off

<What was built, in two sentences.>

| | |
|---|---|
| State | <n> of <m> acceptance criteria shown by a run, <n> read in the code, <n> not met; <with screens: <n> screens, <n> elements, <n> of them not confirmed on the application, <n> live checks open>; <n> steps before the first run |
| Genome | `<path>`, decisions up to D<n> <of a process also each component's: component 2: D<n>> |
| Built | <YYYY-MM-DD>, version <x>: `<path>`; <each project with its type and package>; <the feed the libraries were packed to> |
| Source | `<path>` (<what identifies it>) |
| Working folder | `<path>`: <what a later live check or change needs of it: the target catalog, the target spec, the script that registers and links targets>; it stays with the build |
| Deployed | <nowhere, or version, folder, since YYYY-MM-DD> |
| In the tenant | <nothing, or each resource the build created: kind and name, folder and tenant, an entity with whether its records are loaded> |
| Started by | <each process: what starts it, and how to run it by hand; a coded app: its local address and the data it shows> |

## Configuration answers
| Question | Answer |
|---|---|
| <the question in plain words> | <the answer>, <where the user did not give it in this session: its source> |

## Steps
| Step | Built in | From the source |
|---|---|---|
| <n, or a range built in one file; of a process component 2: 1–3> | `<Project>/<File>` | <what it takes over> |

## Acceptance criteria
| # | Result | Where, or what is missing |
|---|---|---|
| <n; of a process component 2: 3> | <run, read in the code, or not met> | |

## What was checked
<!--skill-flavor:report-gate:start-->
- <validated, analyzed, built and packed: each project, with the warnings left>
<!--skill-flavor:report-gate:end-->
- <compared with the source: how many differences, and each that stays with its reason>
- <each run: on what, and what it showed; a run on a stand-in under that name>

## Data the runs changed
- <system or store>: <what changed>; <how to undo it>

## Changed projects
| Project | Workflow, argument or dependency | Change | Why |
|---|---|---|---|

## Not tried
- <what no run showed, and what to look at first>

## To expect on the first live run
- <step or criterion>: <what looks like a fault and is not, or fails because the source's own data or defect does, and why>

## Lines of the genome built otherwise
| Step | It said | Built | Why | In the genome |
|---|---|---|---|---|
| <n> | | | | <corrected, or still to correct> |

## Still to answer
- <question>, <who answers it>: <what the build does until then>; <what changes with another answer>
````

- **Configuration answers** hold what was answered for this build alone: where it goes, what it may run, touch and create, the package versions, and each default taken with nobody to ask. The next build of the genome asks again.
- **Steps** names every step and every old part with the file it became, the parts not rebuilt included, so that a later change finds its place. A build writes its lines as each batch validates; a builder that stopped goes on with the first step without one.
- **Acceptance criteria** give a result by number: **run** (a run showed it), **read** (it is in the code, with what kept it from being run), **not met** (with what is missing). A criterion on the quality of a language model's answer is run several times, and a miss is a finding on the model, never on the build.
- **Data the runs changed** names every change a run of the build made in a system or a store, also one made on a test instance. Nothing is undone unasked.
- **Changed projects** is for a build into projects that were there before: every difference from the copy made before the first change; a change to a library's public workflow is marked breaking for its other consumers.
- **Every line is read without the genome open:** full sentences, a component and a step by the name the genome gives them beside the number, a source object by the name its author wrote, and never a finding, a question or a part of this build by its number.
- **To expect on the first live run** and **Still to answer** keep the person who runs it from taking a kept defect for a new fault, and a question from being lost when the session ends.
- **Lines of the genome built otherwise** lists every line the build corrected, since the user approved the old wording, and every one it may not edit (a request that keeps the genome read-only, an edit `uipath-planner` has to make and nobody has asked for yet).
- It does not say that results match the source's: the build read the two side by side, and only a comparison of two runs shows that.
- A decision the build took, and a difference from the source, is not told here: it stands in the genome, under Decided and Differences from the Source.

A change, a deploy and the live checks bring the README to what is then true, in place: the version, the decisions the projects hold, where it runs, the steps and criteria touched, the changed projects, with a public workflow of a library marked breaking where its callers have to change, and how the change was checked. A line under the acceptance criteria names those not checked again. Every line of the folder that the change makes false is corrected, after each later correction too.
