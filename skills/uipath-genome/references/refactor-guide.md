# Refactor Guide — rebuild a UiPath automation from its genome

A genome extracted from a UiPath source is built only to refactor that automation, and one extracted from another framework is refactored when the request asks for it instead of a migration that keeps the source's shape: every component is built on the UiPath product and project the genome's Components rows name, while the source keeps running until the switch. The genome is the behavioural contract; this guide adds to [execution-guide.md](execution-guide.md) the refactor questions, the refactor plan, the characterization tests, the run modes and the comparison, and the cutover.

A refactor whose source cannot be reached, such as a catalogue entry built for a new owner, takes the genome as the source. Characterization takes its expected values and texts from the genome's rules, criteria and source values, and carry-over (§ The contract rule 5) is limited to what the genome holds. With no running automation to replace, there is no switch or rollback, and the cutover is the first deployment's open items.

## The contract

Every component is re-authored from the genome and what its steps point to, never copied file by file.

1. **Kept:** every rule, outcome, wait, retry and attempt count, every message, mail and log text word for word — a log line in the log the target keeps, wherever that is — the schedule and its time zone, and every output the source leaves — the records, files, mails, messages, tags and statuses it writes, with their names, fields, recipients and formats, the source's own run log aside, which the genome's Error Handling and Configuration Questions decide. Readers outside the export can depend on any output, so none is reshaped or dropped because nothing in the export reads it. A date the source takes from the clock keeps the source's clock: a rebuild that starts at another hour or in another time zone computes the date the source's run would have used.
2. **Changed only with a reason:** a change of an output is a row of the refactor plan (§ Refactor plan); a change of how is stated in the annotation of the node it changes ([execution-guide.md § 2.2](execution-guide.md), names and texts), or, with no node to carry it (a step, a dependency or a workaround dropped), in a line of the README's Decisions ([completion-report-guide.md](completion-report-guide.md)), or of the genome's Differences from the Source where the build writes no README; the correspondence table, when written, has a row for each. The reasons:
   - a source defect, as the genome's defect index says the rebuild follows ([genome-reading-guide.md § Source Defects](genome-reading-guide.md));
   - a user ruling written in the genome;
   - a refactor answer (§ Refactor questions);
   - a UiPath limit the build meets, recorded with the finding;
   - a change of how that leaves every output the same: one read where the source read once per item, a check the source repeated now made once, duplicated branches merged, a hand-written guard replaced by UiPath's own (a lock on running jobs by a queue's unique reference), dead code, unused dependencies and the source's workarounds for its own platform dropped.
3. **A behaviour the genome leaves to the user** — an evident intent only the step's purpose shows, an open question — holds the build until the user rules ([genome-reading-guide.md § Source Defects](genome-reading-guide.md)).
4. **Retries and re-runs are safe.** A write the rebuild retries, or that a second run of the same inputs would make again, first checks whether it already went through, so a retry never repeats it; where the source repeated it, that is a plan difference with this reason. The reads and checks a run's writes depend on run before its first write, so a failed read stops the run with nothing half done. Where that puts time between the read that decides a write and the write — reads batched at the start, items queued for later — the item is read again just before its write, and one changed meanwhile is left alone and reported.
5. **Carried over from a UiPath source, not re-derived:** the Object Repository and inline targets ([source-migration-guide.md § UI Target Locators](source-migration-guide.md)), the data files and test variations, the project's activity defaults as the new project's settings when the target is an RPA project, the libraries the source consumes, installed as packages, shared code the genome keeps for consumers outside the refactor, imported where the source imports it from the module the Source Map names and never rebuilt, and the configuration of each connector activity — connector, object, operation, fields — from which the rebuild authors the same call where the build cannot resolve it from a live connection. From another framework's source, the UI targets, test data and credentials migrate, and each kind of source step is built, as [source-migration-guide.md](source-migration-guide.md) states; its rule that the rebuild keeps the source's names and shape gives way to § Refactor plan.

## Refactor questions

Asked after the genome questions and before the split questions ([configuration-questions-guide.md](configuration-questions-guide.md)). The targets are the genome's: each component is built on the product and project its Components rows name, and those targets decide which split and scaffolding questions apply. Options are prepared from the genome — its steps, Transactional Shape and Handoffs — and from the Source Map's deployed-state rows (§ Provenance):

| Topic | Question | Options (first = Recommended) |
|---|---|---|
| Rulings *(each source defect whose Rebuild follows cell leaves the choice to the user, and each evident intent the genome marks `*[Inferred]*`; code that can never run is dropped by the contract, never put to a ruling)* | `<the defect in a few words>`: keep the source's behaviour, or `<the evident intent>`? | The intent, Recommended when it changes only how a run counts, retries, recovers, stops, logs or reports — a wrong count, a retry that repeats a write, a fault that hides what the run did or stops the other items, the reason or message recorded for an item, a failure notice and what it carries; the source's behaviour. Under a request that keeps the rebuilt behaviour as it is (a catalogue of the solution as it behaves today, defects included), the source's behaviour is Recommended instead. When the intent would change a business outcome — what is written to a system of record, what the business is sent and who receives it, which item is worked, skipped, charged or paid, the amount an outcome rests on — neither is Recommended: the owner rules, and the option the genome builds now comes first |
| Run modes | Build a shadow mode and a write-test mode (§ Run modes)? | Both (Recommended when the automation writes to a system of record or reaches people, and no test environment holds data like production's); a dry-run switch only, which reads and writes nothing; neither |
| Run record | How does a run report what it did? | A run record and a failure alert (Recommended when the source's runs can skip items or fail without notice): each run's start, end, status and counts, and each item skipped or failed with its business key and reason, in a store the owner reads, plus a mail to the owner when a run fails; the logs only |
| Connections *(a connection the deployed state shows signed in as a person)* | Which identity does `<connection>` sign in as in the rebuild? | A service account of the same connector that the deployed state shows the source already using elsewhere (Recommended when there is one: a person's account makes every write look like that person's and stops the run when the person leaves); the source's identity; a service account the user names. The identity decides who appears as the author of every write and which fields and records the run can read, so a changed identity's access is checked before the first live run (§ Cutover) |

Rules:

1. The answers are recorded under `Refactor` in the Configuration Answers, one line per component: `<component> — modes <both | dry run | none> — run record <yes | no> — connections <kept | <service account>> — rulings <defect: intent | source>, …`. A ruling is a genome edit, offered to `uipath-planner` before the first project ([configuration-questions-guide.md](configuration-questions-guide.md) rule 4b), so the genome states the contract the rebuild follows; it becomes a plan difference (§ Refactor plan).
2. Unattended runs take the Recommended option of every refactor question, as [configuration-questions-guide.md](configuration-questions-guide.md) takes every default. A ruling is an open decision of the genome, which no default answers: the build waits for it, as that guide's Open decisions state. The Source Map's `Requested change` row is the user's own answer to the topics it names, one marked `(default, unattended)` excepted, which is asked when somebody can reply: each other is answered, never asked again, and recorded `(from the refactor answers)` — `(from the request)` where the row marks the decision so — in the Configuration Answers and the completion report.
3. A retired or folded component is built as every build builds one: [process-build-guide.md § Retired and folded components](process-build-guide.md).
4. The split questions are asked only for the components whose target is an RPA process: any other target works its items in its own loop, and every outcome the Transactional Shape lists is still owed — each item retried and reported on its own, one item's failure never ending the others.

## Refactor plan

Written to `refactor-plan.md` in the hand-off folder ([completion-report-guide.md](completion-report-guide.md)) once the questions are answered and before any project is created, and read by every group:

1. **Decisions:** the refactor answer line of each component (§ Refactor questions rule 1), then the projects the genome's Components rows name, each with its product; projects are created ([execution-guide.md § 1.4](execution-guide.md)), groups planned (§ 2.1), built through the target's owning skill (§ 2.2) and wired (§ 2.3) from those rows and the genome's Handoffs.
2. **Differences:** one row per output the rebuild produces differently from the source — `# | Source | Rebuild | Reason` — the reason one of the contract's (a defect with its index row, a ruling with its date, an answer, a UiPath limit with its finding, a retry made safe). A change of how that leaves every output the same is no row of this table (§ The contract rule 2).
3. **Kept outputs:** each store, file, mail, message and tag the source writes and the rebuild writes the same way, with its name and fields or recipients: the list the comparison and the characterization tests check.
4. **Not proven until it runs:** each assumption the offline build cannot prove — a connector's answer shape, a trigger's input, a limit, an identity's access — with the run that first shows it (the first shadow run, the write test, the first live run) and what the rebuild does when it is wrong. Groups add the assumptions they meet.

**The capability probe runs before the plan fixes the shape.** A behaviour the target's documentation leaves open and the shape turns on — whether a queue refuses a reference again once its item succeeded, whether a trigger can start that kind of project, the answer shape of a call — is tried in a throwaway project outside the build, which confirms the target runs what the steps need; the result goes into the plan's Decisions. A probe that needs a tenant runs only in a folder of its own that the user allows for it; without one, the plan takes the behaviour the documentation states, lists it under Not proven with the design the build falls back to when it is wrong, and names the probe as a cutover step before the shadow run. A capability found missing, by the probe or later in the build, stops that component: the plan records the finding, and the completion report names it as a `uipath-planner` edit of the component's target; the other components build on.

The build names its own steps and groups them for the target — a refactor, not a migration — each display name saying what the step does in the business's words, and keeps every text a person or another system reads as the source spells it. A node the rebuild does not keep under its source's name and place carries the annotation [execution-guide.md § 2.2](execution-guide.md) states; the correspondence table of [source-migration-guide.md § What the executor records](source-migration-guide.md), when written, has its Reason cell cite a plan row, a fold, a retirement or the kind of how-change.

## Characterization

The source's behaviour is pinned in tests before the rebuild's logic exists, so the rebuild proves that it changed the internals and kept the outcomes:

1. **Before a group builds a step's logic, it builds that step's characterization tests:** fixed inputs and the outcome the source produces from them, for every rule and branch of the step and every acceptance criterion it serves. Each boundary a rule or source value states — a floor or cap, a tie, an empty or missing value, several conditions joined into one text — is a test of its own. They are written in the owning skill's test facility — test cases an RPA project runs locally, the evaluation rows of an API workflow or a flow — under that skill's rules for when they run (a run that needs the user's consent or a tenant waits for it), and the logic the target runs as code (a script step, a coded workflow) is also checked offline by the run's own check, so a build with no tenant still runs its characterization.
2. **Texts are compared with the source's own.** Each mail, message and log line the rebuild writes is checked against its text in the source workflow, spacing and punctuation included, with the values the test supplies.
3. **A plan difference is a test of the rebuild's behaviour** that names its row; every other test expects the source's outcome.
4. **Recorded runs are replayed when the user has them** — job logs with the items each run handled and what it did, the records a run wrote: the rebuild's decisions on those inputs equal the source's, except the plan's differences.
5. **The source is not run to make expectations** against production systems; its outcomes come from its workflows, the genome and the recorded runs.

The results — tests per step, passed, and the plan rows they cover — go in the completion report, or, in a build by [course-build-guide.md](course-build-guide.md), which writes none, in the genome's Record of the Build with the decisions and differences they cover.

## Run modes

Built when the Run modes answer asks for them, in every component that writes:

1. **One required setting, `mode`:** `shadow`, `write-test` or `live`, with no default; a missing or unknown value stops the run before its first read, naming the setting.
2. **Reads run in every mode; writes run only in live mode** — every record, file, mail, message, tag and status the run writes, in the source's systems and in its own stores — except in write-test mode, which writes for one item only: one the source would write the same way in the same run, its mails only to the test recipient the configuration names.
3. **In shadow mode each write a live run would make is recorded instead**, as a would-do record in a store the rebuild owns: the run, the item's key, the action and what it would write — fields, recipients, subject, text. The run writes nothing else.
4. **The shadow keeps its own done-marks** where the source marks its work done in a system both read (a tag, a status, a record) and the shadow cannot run before every source run that writes the mark — a source started on events, many times a day. It records its marks in its store and reads each item as it would be had the source not run, so the source's marks do not hide the work the shadow must decide. A shadow that runs before each source run reads the systems as they stand.
5. **The shadow sees the source's inputs:** it runs just before the source's run, with the date and time window the source's run uses.
6. **The comparison is a read-only check built and tested with the rebuild:** given one source run — its job logs, the records and mails it left — and the shadow's would-do records for the same inputs, it lists each item as the same, different as expected (citing the plan row), or to look at, and prints the counts per run.

The stores the run record, the would-do records and the shadow's marks need are platform resources the rebuild adds: Platform Dependencies of the plan's Decisions, created per the Platform resources answer ([configuration-questions-guide.md](configuration-questions-guide.md)) or listed in the open items.

## Cutover

The refactor's open-items file for the solution ([open-items-guide.md](open-items-guide.md)) ends with a `## Cutover` section, after Triggers, in the same voice — one step per checkbox, for the engineer:

1. **Shadow run** — when modes were built: deploy in shadow mode into a folder of its own, its trigger before the source's; run the comparison after each run until a set number of runs (the user's, five by default) shows nothing to look at.
2. **Write test** — when write-test mode was built: one run in write-test mode; read back every write, including the identity it was written as. A second item the run must fail or skip proves the failure path's writes too — a failed status, an error mail.
3. **Access check** — when a connection changes identity: one read of every field and record the steps read and write, on that connection, before the first live run.
4. **Switch,** in one change window: the source's triggers disabled and its pending, running and suspended jobs finished or stopped before the rebuild's triggers are enabled — a disabled trigger starts no new job but leaves those running, and two implementations writing at once can repeat or interleave each other's writes; `mode` set to `live` when modes were built; after every deploy or upgrade, every trigger (enabled or not, its input, the identity it runs as) and every connection binding read back.
5. **Rollback:** the criteria (a failed run, a difference to look at, an outcome missing) and the steps — the rebuild's triggers off and its jobs finished or stopped, then the source's back on; the source's processes stay deployed until retirement.
6. **Hypercare:** the first live runs compared with the runtime baseline of the Source Map.
7. **Retirement:** the source's processes and triggers, the retired and folded components, and each queue, asset and connection that neither the rebuild nor another automation uses (for a UiPath source, the deployed state's other processes); a queue once it holds no open item.

## Done

A refactor is done when every step's characterization tests run with their results written down, the run modes and the comparison are built where the answer asked for them, and the Cutover section is written. In a build by [course-build-guide.md](course-build-guide.md) the genome's Decided and Differences from the Source are its plan and the Record of the Build holds its results. In one by [execution-guide.md](execution-guide.md) these conditions join that guide's list, the refactor plan is written too, and the completion report adds one line: `Refactor: <component → target | folded into X | retired>, …; plan refactor-plan.md (<n> differences, <m> unproven); characterization <passed>/<total>; modes <both | dry run | none>; comparison <built | not built>`.

## Deployed State

What runs is the Orchestrator process, not the package: each process binds one package version, can override any binding of the package, and owns its triggers, so the binding a process overrides is the value that runs — the genome's Configuration Question default is the override, and the package's value is in the Source Map. An event trigger is the one the deployed state records, read from the genome's Deployment, never inferred from the entry point's event arguments.

## Provenance

How the build reads a UiPath source's Source Map rows ([genome-reading-guide.md § Source Map](genome-reading-guide.md)):

| Row | The build reads it for |
|---|---|
| The source | the project or solution the carry-over (§ The contract rule 5) reads, and the one the cutover retires |
| A workflow step | the source workflow whose rules and texts the step's characterization tests check (§ Characterization), and the source objects a `Built from` annotation names |
| A test case | the test case and its checkpoints, migrated and kept |
| A step's data set | the data variation file carried over (§ The contract rule 5) and used as characterization inputs |
| Inventory | what the carry-over covers |
| Deployed state | the bindings that run (§ Deployed State), the event triggers, the Connections question's identities, and the Retirement step (§ Cutover) |
| Runtime | the hypercare baseline (§ Cutover) |

## Anti-patterns

1. **Copying a source workflow into the rebuild**, or porting it activity by activity: a refactor re-authors each component from the genome.
2. **Building on a target the genome's Components rows do not name** — a flow or an agent because it is newer, a queue because the source had one. Another target is a `uipath-planner` edit, a capability found missing included (§ Refactor plan).
3. **A changed output with no plan row**, an output dropped because nothing in the export reads it, or a defect fixed that the genome says the rebuild keeps (§ The contract).
4. **A shadow that writes, or that decides from the source's done-marks** (§ Run modes).
5. **Logic built before its characterization tests**, or tests whose expected values come from the rebuild instead of the source (§ Characterization).
