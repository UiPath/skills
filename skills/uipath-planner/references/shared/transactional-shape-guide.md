# Transactional Shape Guide

Content rules for a genome's Transactional Shape section, however the genome is produced. The section's place among the others, its stub and the rules every section follows: [genome-format-guide.md](genome-format-guide.md).

Whether the automation iterates over **units of work** — items that succeed, fail, are retried and are tracked independently of one another — and, when it does, how the work is handled today and how it could be divided at build. UiPath realises per-item work with the **REFramework** (Robotic Enterprise Framework), a state machine. It opens the applications once, takes one item at a time, classifies each item's outcome, retries system failures, records every item's status and closes the applications at the end. It reads its settings from a configuration file plus Orchestrator assets. An automation can hold several such streams. A **flow** is one kind of item handed from the steps or component that produce it to the steps or component that consume it, independently of any other item. The children an item expands into are levels of that item, not a flow of their own (rule 12). A process genome may have one flow between components 1 and 2, another between 2 and 3, and an independent one between 5 and 6.

This section **describes**, per flow:

- the unit of work and the other viable granularities;
- how the process produces and consumes items as it is (or as described);
- where the items and their state live;
- which coordination the source used;
- how the roles are divided between projects, and who decided it.

The division is a decision like any other, recorded on the flow's `Decided:` line; rule 8 says who takes it. The behaviour written in Business Rules, Error Handling and Acceptance Criteria is owed whatever the division.

## Layout

One `### Flow N` block per flow, numbered in the order the items first arise, even when there is only one, preceded by the `**Flows:**` line where there are several (`**Flows:** Flow 1 — {unit}: component {p} → component {c} (Handoffs row {n}); Flow 2 — …; chains: component {c} consumes Flow 1 and produces Flow 2; independent: {Flow k}.`). **A decided flow is the five lines of the [template](../../assets/templates/genome-template.md)**: unit of work, `Decided:`, step groups, outcomes, traceability. What Error Handling and Business Rules state is named there, never repeated.

Two tables join them only where they are needed. **As-is**, in an extracted genome whose source holds what the five lines leave out (coordination between runs, state kept per item, several item kinds):

| Aspect | As-is |
|---|---|
| Produced by | {steps that read the source and create the items; how often; one source or several; how a second population is prevented — lock, ledger, "once per date" — or not} |
| Consumed by | {steps that work the items; one robot or several; how a robot picks its items — any, by parent, by kind — and in which order} |
| Item store | {where items live today: framework work queue, Orchestrator queue, database table, in-memory list, folder}; per-item state kept as {which of: status text, tags, data fields, output} |
| Coordination | {what keeps runs and item levels from colliding — parent items, ledgers, locks, tag joins — and what each is for; "none" when absent} |
| Item kinds | {one kind, or the kinds the consumer routes between and what differs per kind: payload, work, outcomes} |

**Split options**, only while nobody has decided the division, in place of the `Decided:` line, with the open entry that asks it named above the table (`Undecided (D4):`):

| Unit of work | Option | Requires | Changes against as-is |
|---|---|---|---|
| {unit} | A | {what this flow needs to produce and work its items in one job — or "excluded: <the fact that rules it out>"} | {what changes against as-is: projects and schedules, retry granularity, where per-item state is visible} |
| {unit} | B | {what this flow needs for a producer process and a consumer process with one queue between them — or "excluded: <fact>"} | {…} |
| {unit} | C | {what this flow needs for one process that fills and works its own queue, and the once-guard its population uses — or "excluded: <fact>"} | {…} |

Beside what the placeholders say:

- **Unit of work:** its fields are `as in {Handoffs row N / Interface}`; it is chosen because items fail, retry and are reported on independently at this level, the reference exists and the retry cost is acceptable.
- **Alternative units of work:** a line after the unit of work while the unit itself is undecided, each with the condition under which it fits.
- **Postponed**, a fourth outcome under rule 4's condition: the rule by step, the postpone time and limit; past the limit a business exception.
- **Decided:** `B, one invoice — the SDD §11: Dispatcher → Performer`, `B, one invoice — the request: "retry invoices individually"`, `A, one invoice — the refactor answers`, `B, one invoice — the planner: Dispatcher → Performer (D4)`, `B, one invoice — the source: Dispatcher → Performer` (a genome that documents an automation: what it does today, which nobody has decided for a rebuild, so the build asks).

Where the source's producer and consumer are **two projects**, B is what it does today, A puts both roles in one process and C both in one process that keeps the queue between them: under A or C one of the two is folded into the other ([genome-format-guide.md § Two Levels](genome-format-guide.md) rule 1), and the decision, or while it is open each Requires cell, names what the merge needs (one schedule, one machine and account set for both; under C also the once-guard).

## Rules

### Applicability and roles

1. **One test decides applicability: a unit of work exists — per flow.** Each flow is tested on its own; the section carries one block per flow that passes and the stub only when none does. A unit of work is a discrete item that can succeed, fail, be retried and be tracked independently of the others, and the automation iterates over such items. Sources of items: an Orchestrator queue, a mailbox, a folder of files, the rows of a spreadsheet or table, a work list on a screen, a page of API results, a database work table. **No unit of work:** a run that succeeds or fails as one (a poll, a report, a single posting); one item's work started per item by a caller — the caller owns the lifecycle and is the candidate consumer; an attended automation that waits on its user between items. A source built on a framework, hand-rolled or not, has a unit of work whatever its steps hold, unless it is a framework run once (rule 10). A trigger that starts one job which then takes items until the source is empty **is** a consumer; a trigger configured to start one job per item is not — say which the source or description implies. **Component types that are never consumers** (they may still be producers): a library, a test-case group, a Flow, BPMN process or Case — as a coordinator or working its items itself, its per-item lifecycle is its own runtime's — an agent, an API workflow, a coded app, a function. Per-item work such a component does itself is written in its Workflow and Error Handling, and the section carries the stub.
   Volume is never the criterion: fifteen independent items a day is a shape, ten thousand rows written into one file is not. When items nest — a folder of files each holding rows, a mailbox of mails each carrying several documents, a requisition with its lines — the unit of work is the level that meets three tests. At that level one item fails, retries and is reported on its own; the level has a natural reference; and its retry cost is acceptable. The levels above or below it are Alternative units of work (rule 8).
   Items that must be worked in order, each resting on the one before it (a register whose last line is where the next run starts), are units of work too: the order changes what a failure does (rule 4), never whether the item is one.
2. **Roles are described, never assigned.** "Produced by" and "Consumed by" name the steps — and, in a process genome, the components — that create and take items today. A producer may be any component type; a consumer is an RPA process (`uipath-rpa`), the only component type the framework builds; the component types rule 1 lists are never consumers. The words `dispatcher` and `performer` name the projects a division makes — never the Components table's Type cell, which reads `RPA process`. A project's own file states its role per flow in one sentence (its `Role:` line: producer, consumer, or consumer of Flow {M} and producer of this flow) and carries the As-is rows that concern it; a component that consumes one flow and produces the next says so in both blocks.

### Item store

3. **The item store follows the split.** The As-is row says where items and their state live today; each option needs the store this rule gives it. This rule is the options' one definition: a `Decided:` line and a Split options table name an option by its letter. **Option A keeps the items in the job**: one job takes its items end-to-end on one runner — the REFramework's direct mode, or a plain loop over an in-process list — and needs no Orchestrator queue. **Options B and C keep them in an Orchestrator queue**, or in a database the process owns. Items need such a store whenever they are shared across jobs — several runners, retries or postponements across runs, another process reading them after the run. There is exactly **one queue per unit of work and hand-off**, which any number of producers and consumers, and any number of runners of each, share. A `Decided:` chain of N projects (rule 8) uses N − 1 queues, one per hand-off, named in Platform Dependencies in chain order. **C keeps both roles in one process**: one entry point and one trigger. Every job produces, then consumes. It produces behind a once-guard, or on one runner behind the As-is coordination that already stops a second population (a clean-up of the items a run before left). Every runner runs the same process. This is the shape of a source that runs one process on several robots and guards its population with a lock or a ledger. **B separates them** into processes with their own triggers, which the roles need when their cadences, machines, credentials or owners differ; a producer entry point with its own trigger is a producer process, so two entry points of one project are B, never C.
   A source's own coordination stores — a parent queue, a populate ledger, a lock, a tag join — are facts of the Coordination row; they are carried into a build only when the chosen split still needs them and the user keeps them. One the user drops leaves every section but the As-is that states it — a step, a rule, a criterion, another component's read of it. What the Coordination row says it is for (one robot on a file at a time, a population made once) takes its place, owed whatever the split. The edit that records the split rewrites the genome ([edit-guide.md](../edit/edit-guide.md)).

   **What a queue item holds:** specific content, fixed when the item is added; a progress text, written while it is in progress and kept while it is postponed; output data, written with its final status, a failure included. A retry is a new item with the same reference, its progress starting as the failed attempt's. The values the consumer produces go in the progress while the item is held and in the output at its end; a checkpoint a later attempt resumes from goes in the progress the attempt starts with: a retry's, or a postponed item's taken again.

   **What the queue alone does not give B and C** is written in the flow's row of Decided, or, while the division is open, in their Requires cells, as [transactional-cases-guide.md § Item state beyond the queue](transactional-cases-guide.md) states, read when the As-is does any of these:

   - keeps values per item beyond its reference, status and reason that a later attempt, run or process reads or selects by;
   - changes an item after it is final, or reads one, its reference included, longer after its end than a queue retains it (180 days at most);
   - recovers the work of a run that stopped;
   - works children inside their parent's transaction and keeps their outcomes;
   - keeps its work list in a database the process owns.

### Outcomes, step groups, configuration and traceability

4. **Outcomes classify the rules and handlers already written; they never restate them.** Three always, a fourth only under the condition at the end of this rule:

   - **Success**;
   - **Business exception** — the Business Rules that reject an item (missing or wrong data, a rule the item fails): no retry, the item is recorded with the reason, the run continues, or stops where the rule says so;
   - **System exception** — every other failure (application unavailable, element not found, timeout): the applications are closed and reopened, the item is retried the configured number of times, then recorded as failed with the reason, and the run stops after the configured number of consecutive system exceptions.

   Name rules and handlers by step ("Step 7 rules: duplicate, no open PO"); never copy their text. A source's own per-item results — approved, rejected, skipped, routed to a person — are not outcomes of their own: the result of a completed item is Success, and every result a rule decides (a rejection, a skip, a missing attachment) is a Business exception naming that rule by step. When extracted, the system exception states the source's own recovery and its two counts, 0 and 1 included, never the framework's defaults ([extracted-genome-guide.md § Open values](extracted-genome-guide.md)): a source that never retries an item and ends the run at its first failure reads "not retried (0×); the run stops after 1".
   An authored genome asks the counts as Configuration Questions `(constant; default: retried 2×; stop after 3 consecutive)`. In an authored genome whose items must be worked in order (rule 1), a failure of either kind stops the run at its item, so that nothing is worked past it: the Outcomes line says so of the business exception and of the system exception, `the run stops after 1`. Whether the items behind a refused one really wait for it is the owner's to say, so the stop is asked as what you would do, with the retry count. A fourth, **Postponed**, exists only when the source or the description puts an item back for a later attempt without counting it as a failure — the record it targets does not exist yet, a cut-off time has passed. The Outcomes line names its rule by step and states the postpone time and the limit: in a queue store the item returns to the queue with a postpone time and its attempt count untouched, in an in-process store it is written back as pending; past the limit it is a business exception. Postponement never replaces the system-exception retry, and a run that waits between polls is not postponing items.
5. **Once per run, per item, at the end.** Every Workflow step of a consumer belongs to exactly one group, named by step number in the Step groups line:

   - once per run (open and sign in to the applications, read configuration and reference data, read the source when the store is in-process and the source is complete at the start);
   - per item (the business steps);
   - at the end (close the applications, write the summary or report).

   A step that fits no group is missing from Workflow, not from this section. A producer's steps are in none of the consumer's groups. In a chain the steps that create the downstream flow's items are **per-item** steps of the upstream flow's consumer, named in both flows' blocks (rule 13).
6. **Configuration: split, do not repeat.** The settings and constants are the ones [genome-questions-guide.md § Configuration Questions](genome-questions-guide.md) marks, and the assets those of Platform Dependencies: they are not listed here. The consumer reads its assets at start, except each credential or Secret asset, read where its secret is used. A secret is never a configuration value ([genome-format-guide.md § Platform Dependencies](genome-format-guide.md)).
7. **Traceability: what is recorded per item, and where.** The reference, the outcome and its reason: as the queue item's status, progress and output when the store is a queue; as a write-back column, a result file or a reporting queue when it is not. Also a screenshot on every system exception, and one run summary (items taken, succeeded, business exceptions, failed). These are what a reporting step or a digest reads; a reporting component reads them, never the consumer's log.

   **An extracted genome states what the source does** in rules 4 and 7 — `retried 0 times`, `the run never stops on consecutive failures`, `no screenshot` — never the counts and records an authored design would add. A value a requested change needs and the source never had is a Configuration Question ([extract-guide.md](../extract/extract-guide.md) Step 1).

### Split options and evidence

8. **The division is decided and recorded.** The request or an agreed SDD settles it where either names one. Otherwise, in an extracted genome that goes on to a build, the writer keeps the division the source has; in a new automation, the writer takes the option the table below favours, unless the description leaves open whether items are shared across robots or have to survive a failed run. The writer's decision is a row of Decided, with its reason in the words of the work ("one robot collects the invoices and another posts them, since they arrive all day and are posted at night") and what each other option would need and change in a line; the approval message names it, so that the user can turn it, and the build asks it no more. A division the description leaves open is an Open Decisions entry, with options A, B and C listed once for the unit of work and once for every Alternative unit of work, each with its requirements and its changes against as-is. A genome that documents an automation records the division it has. An option the evidence excludes is still listed, with the reason in its Requires cell ("excluded: several robots work the items and postponements cross days"). Two things are never options:

   - **the number of runners**, a deployment setting of each resulting process (A runs on one runner per job; several runners mean B or C);
   - **several producers or several consumers**, sub-choices of B the build asks when the As-is shows several independent sources or several item kinds.

   A Requires or Changes cell states facts in this automation's terms — projects and schedules to operate, parallelism, retry granularity, where per-item state is visible, what the end-of-parent work needs (rule 11) — and never ranks the options ("recommended", "best", "simplest"). What an option is, and the trade-offs that hold for any automation, are rule 3's and this table's and are not written per flow. What the entry or the decision's Why cell gives as evidence is facts only — robot count, schedules, sources, applications per item kind, whether items survive a run today. The **Alternative units of work** line lists every viable granularity with the condition under which it fits, never a choice.
   Every unit the line lists gets its own A, B and C rows in Split options — also one whose condition the as-is does not meet today, whose Requires cells then say what would have to change. A parent level's condition never asks that the parent be accepted or rejected as a whole, since its children's outcomes stay recorded per child inside the parent's transaction (the build's REFramework, alternative unit of work). A mode or a project split is never an alternative unit — those are Split options.

   **The `Decided:` line** — `<option letter>, <unit> — <source>`, the source `the SDD …`, `the request: …`, `the refactor answers`, `the process owner`, `the planner` or, in a genome that documents an automation, `the source`, with the number of its row in Decided where it has one. Option B adds the project chain when its source names the projects: `B, <unit> — <source>: <Project> → <Project>[ → <Project> …]`, two or more project names separated by ` → ` in hand-off order. The first produces; each next consumes the previous one's items and may produce for the next. A and C lines carry no chain; a B line without one means the default two projects. The Unit of work line names the decided unit. A later decision for another division is a new row of Decided and a new `Decided:` line, and the sections it touches are rewritten.

   Derivation table (authoring and extraction):

   | Signal in the source or the description | Split options it enables or excludes |
   |---|---|
   | One job works items end-to-end, nothing else touches them, a rerun is harmless | A viable |
   | Several robots run the same process on the same items; an item must survive a run failure; a postponement or retry crosses runs | A excluded; B and C viable — C while both roles share cadence, machines, credentials and owner |
   | Another process reads the items after the run (a report, an audit, an operator view) | A excluded unless the job writes a per-item record the reader can use; B and C keep the items where the reader finds them |
   | Population and consumption have different natural cadences (an export published once a day, files dropped all day), or need different machines, credentials or owners | B favoured; C excluded |
   | Several independent sources feed the items | B with one producer per source, or A or C reading every source in its producer steps |
   | Item kinds need different applications or machines, or different attempt limits or SLAs | B with one consumer per kind and one queue per kind; otherwise one consumer with a route step |
   | The source guards population with a lock or a ledger | evidence that several identical jobs ran the process, which is C's shape. C keeps a once-guard in its place (a unique reference the queue refuses twice, or the kept ledger). B with one producer job removes the need for it |
   | Work happens once per parent when its children are final (a summary, a report, a close-out per file or mail) | at the child unit: every option names how that work learns its children are final (rule 11); at the parent unit: it is the transaction's last step |

### Levels

9. **Levels.** A component genome that stands alone carries every block in full. The process genome carries the `Flows:` line and one full block per flow, and a component of it one block per flow it takes part in:

   - its `Role:` line;
   - the As-is rows that concern the role (a producer: source, reference rule, what happens to the source item once it is queued; a consumer: its step groups and its outcomes with their counts);
   - the line `Decided: per the process genome, Flow N.`

   A component in no flow carries the stub with the reason (a library, a coordinator, one item's work started per item by component N).

   **A flow with one side outside the genome** — items handed to a queue another process works, or taken from one another process fills — keeps its block with:

   - the unit of work;
   - the As-is rows of the side this genome holds;
   - its outcomes when this genome is the flow's consumer.

   The line `Split options: none — the consumer is outside this genome: {what takes the items}.` (or `the producer is outside this genome: {what fills the store}`) stands in place of the `Decided:` line, since the build cannot divide roles it does not build.

### Extracted genomes

10. **Extracted genomes.** A source built on a framework fills the As-is table from the framework's configuration and files (the framework's source guide says which file feeds which row). A source that hand-rolls one — units that get an item, process it and record its status, initialization and end-process stages, a work-queue loop — is built on a framework too, even when its steps are empty. Its item fetch decides: one that reads a store, or an empty one in a skeleton, makes a unit of work, and the section is never the stub; one that builds a single item itself on the first call and returns nothing after is a framework run once, a run that succeeds or fails as one (rule 1), and the section is the stub; the framework's source guide names each platform's skeleton shapes. The framework's plumbing — state transitions, retry counters, status updates, screenshots on exception — is not workflow steps and is listed in the Source Map as a `Framework files` row. A source with a queue producer or consumer, or a per-item loop, and no framework is a candidate when the step that works the items becomes an RPA process. Write the unit of work, the As-is and the division the source has, marking `*[Inferred]*` what the source does not show. A source whose items are worked by a component type rule 1 excludes carries the stub line, nothing more. The As-is is the source's truth — its coordination stores, its item levels, its robot count — exactly as they are.

### Flows and levels of items

Rules 11–13 are [transactional-cases-guide.md § Flows and levels of items](transactional-cases-guide.md), read when an item expands into items of its own (a mail into its attachments, a file into its rows, a report into a work list), when items are handed on more than once, or when a store other than one queue sits between the steps that produce the items and the steps that work them.
