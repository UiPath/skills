# Authoring Guide — genome from an idea, a PDD, a TO-BE or an SDD

The `author` verb writes a genome — the coding-agent spec `uipath-genome` builds from — when no source automation exists. Input: a free-form description, an SOP or transcript, a PDD, a change proposal's TO-BE, an agreed SDD, or a goal the planner proposes scenarios for. User describes or picks; the planner infers, selects the products, fills UiPath specifics, writes. Content rules and templates: [genome-format-guide.md](../shared/genome-format-guide.md).

`author` never builds: the written genome goes to `uipath-genome` (Step 11). Inside `design`, `author` runs Step 3 on the `ready` SDD: [sdd-writing-guide.md](../design/sdd-writing-guide.md) § Step 5.

## Verb Rules

The writing rules of [genome-format-guide.md § Writing Rules](../shared/genome-format-guide.md) and the Critical Rules in [SKILL.md](../../SKILL.md) apply; `author` adds:

1. **Every authored genome rests on the planner's product selection.** Without an SDD, Step 7 runs it: Constraint Gate, platform availability, Maestro disambiguation, Integration Service reuse and tenant library search. An agreed SDD has already made it ([genome-from-sdd-guide.md](genome-from-sdd-guide.md)).
2. **No question stays open in a genome that goes to a build.** What only the user can settle is asked before the genome is written (Step 8), so an answer is content and the genome is written once; what the writing itself opens is asked right after (Step 10). An open question holds the build ([genome-questions-guide.md § Open Decisions](../shared/genome-questions-guide.md)).

## Read Plan

The request and its files settle most conditions, so the first two phases are two messages: the input with every start row, then every row the input meets.

| Phase | Condition | Read |
|---|---|---|
| start | — | the input, every file of it (Step 1); [genome-format-guide.md](../shared/genome-format-guide.md) whole but § Design Links, read when the run has a preferences file or an agreed SDD; [genome-questions-guide.md](../shared/genome-questions-guide.md) whole |
| start | the input is not an agreed SDD | [skill-mapping-guide.md](../shared/skill-mapping-guide.md) whole; [product-selection-guide.md](../shared/product-selection-guide.md) § Constraint Gate; [component-placement-guide.md](../shared/component-placement-guide.md) § Per-task component placement, with § Integration Service when a step acts on a SaaS system; [platform-availability-guide.md](../shared/platform-availability-guide.md) § Gating Rules and § Availability Matrix, with § Resolving the Delivery Model when neither the request nor its document states where the automation runs, and § Standalone (MSI Orchestrator) Note when it runs on a standalone Orchestrator (none re-read when scenario-proposal-guide.md already opened it) |
| start | the run is attended and the input is not an agreed SDD | [interview-guide.md](../interview/interview-guide.md) § The Gap List and § Coverage; § Verb Rules, § The Offer and § Asking when a P0 row of § Coverage holds; whole when the user takes the interview or the request asks for it |
| start | the input is an agreed SDD (Step 3) | [genome-from-sdd-guide.md](genome-from-sdd-guide.md) whole; its § Read Plan names the rest of this path's reads |
| start | the input is a goal, not a process (Step 2) | [scenario-proposal-guide.md](scenario-proposal-guide.md) whole; its § Read Plan names the rest of this path's reads |
| start | the input is a PDD (not an agreed SDD — inside `design` the input is the SDD) | [pdd-analysis-guide.md](../shared/pdd-analysis-guide.md) by section — every section except § Accepted process-knowledge sources and § Gap Detection Checklist; the genome's gaps follow genome-format-guide.md |
| the input is read | — | the template of the level (Step 4): [component](../../assets/templates/component-genome-template.md) or [process](../../assets/templates/process-genome-template.md) with [component](../../assets/templates/component-genome-template.md); [genome-interface-guide.md](../shared/genome-interface-guide.md) unless one component takes and returns nothing |
| the input is read | a process genome | [process-genome-sections-guide.md](../shared/process-genome-sections-guide.md) |
| the input is read | the genome's Platform Dependencies will hold a Data model objects table | [genome-data-model-objects-guide.md](../shared/genome-data-model-objects-guide.md) whole |
| the input is read | no SDD, and two or more components or a coordinator | [product-selection-guide.md](../shared/product-selection-guide.md) § Maestro disambiguation — BPMN vs Flow vs Case |
| the input is read | no SDD, a step repeats behaviour a deployed library may already hold, and the tenant is reachable | [tenant-library-search-guide.md](../shared/tenant-library-search-guide.md) |
| the input is read | no SDD, and the description iterates over items | [transactional-shape-guide.md](../shared/transactional-shape-guide.md) whole; [transactional-cases-guide.md](../shared/transactional-cases-guide.md), the section whose condition that guide states and the description meets |
| the user names a preferences file | — | the file itself, whole |
| the user asks for an edit after the genome is written, or answers a question asked then | — | [edit-guide.md](../edit/edit-guide.md) whole and the reads its § Read Plan names |

## Step 1 — Receive the input

Accept anything from one sentence to several pages. Do not ask the user to elaborate before attempting extraction.

- **Contradictions:** name the specific conflict among Step 8's questions. Do not guess which requirement wins.
- **Existing documents (SOP, PDD, process map, transcript, TO-BE):** treat the document as the description. A PDD is read with the [pdd-analysis-guide.md](../shared/pdd-analysis-guide.md) sections § Read Plan names; it is input only — the planner never writes a PDD.
- **A document of more than about a page** (an SDD, a PDD, an SOP) is also numbered, so the genome can be checked against every line of it (Step 10). The numbered reading is what is read. A PDF's table can come out with a row's cells on several lines: settle such a row from what the rest of the document says of it, or from the page itself where the host shows it. Pictures the command counts, and a scan it finds no text in, are read in the document ([pdd-analysis-guide.md](../shared/pdd-analysis-guide.md) § Supported Input Formats and § Handling Screenshots):

  ```bash
  node "<SKILL_DIR>/scripts/source-reading.mjs" read --document "<FILE>" ["<FILE>" …] --out "<WORK_DIR>"
  ```

  `<WORK_DIR>` is a scratch folder outside the genome's folder. A document the command cannot read (it says why) is read as it is and compared with the genome by hand.
- **An agreed SDD** (`## Planner Handoff` with `Status: ready`, or an SDD the planner did not write that the request calls agreed): the SDD is the design — Step 3.
- **A goal, not a process** (a self-paced workshop, a demo, trying a product or an application): propose scenarios first (Step 2); the picked scenario is the description.

## Step 2 — Propose scenarios for a goal

Run [scenario-proposal-guide.md](scenario-proposal-guide.md); the picked scenario is the description, and authoring continues at Step 4.

## Step 3 — Author from an agreed SDD

Run [genome-from-sdd-guide.md](genome-from-sdd-guide.md); it continues at Step 4.

## Step 4 — Choose the level

Count the buildable projects the description implies and apply [genome-format-guide.md § Two Levels](../shared/genome-format-guide.md). From an SDD, the count is [genome-from-sdd-guide.md](genome-from-sdd-guide.md) item 3's. Process-genome signals for a description: "end-to-end", "across departments", "the flow kicks off the robot then the agent", "human approval for days", separate schedules or triggers for different parts, more than one deployable unit named.

## Step 5 — Infer complexity

Never ask. The rating is the one [genome-format-guide.md § Complexity](../shared/genome-format-guide.md) gives from what the genome lists; the signals below give the first rating, which sets how deep the sections go:

| Signal | Complexity |
|---|---|
| One target app, straightforward input-to-output, single sentence or paragraph | simple |
| Multiple systems, field mappings, business rules, conditional logic, explicit "retry" or "exception handling", scheduled or event trigger, "multiple departments" | medium |
| Multi-phase workflow, human approval or escalation, several integrations, orchestration, multiple deployable units | complex |

"Read Excel, fill a web form" stays simple even when described in detail. A human approval step weighs toward complex without deciding the level alone: the level is where most signals land. It forces a process genome when the approval lives outside the automation.

## Step 6 — What the description settles

Target applications, human actors, workflow steps in order, business rules, error scenarios, input and output data, triggers and schedules, hardcoded values (paths, addresses, thresholds, names) each go to their section, written once at Step 9 with no list made first. Settle besides:

- **Who signs in.** Every persona or account that logs into a target system (administrator, recruiter, integration user, a proxied approver) is one credential asset in Platform Dependencies ([genome-format-guide.md § Platform Dependencies](../shared/genome-format-guide.md)).
- **What varies per scenario.** When the description implies data-driven runs (per country, per organisation type, per integration, per worker), separate the fields that change per row from the constants; the row schema is what the Interface of a test component lists ([genome-format-guide.md § Interface](../shared/genome-format-guide.md)), the constants go to configuration.
- **What the description rules out.** A state of the data or the application that a "never", "only", "once" or "always" of the description excludes (a document already filed, a kind other than those named, a file already in the folder, the record the run starts from missing) is a rule that checks for it and, when found, stops the run before it changes anything more, ending it failed and naming what it found; never a skip that lets the run go on. Such a state means the automation's picture of the work no longer holds, and whoever runs it must be told. Unless the requester's own words or an interview answer say what to do instead, which is then written in its place, the stop is marked `*[Inferred]*`: the description names the state, not what the run does on finding it.
- **What the unit of work is**, for the Transactional Shape ([transactional-shape-guide.md](../shared/transactional-shape-guide.md)), when the description iterates over items (each invoice, each row, each ticket, each file):
  1. Name the item, its identifying reference, the daily volume, what produces and what consumes the items as described, where they live, whether several robots or several sources are involved, and which other granularities are viable.
  2. Items handed on again as items of their own (a second stage, on its own schedule or robot, consumes what the first produces), and each independent item stream, are flows of their own. An item's children (a mail's attachments, a file's rows) are a level of that item, not a flow.
  3. The shape describes the as-is and lists the split options with their evidence; the split itself is chosen at build, or recorded from the SDD ([genome-from-sdd-guide.md](genome-from-sdd-guide.md)).
  4. A run that succeeds or fails as one has none — the stub.

## Step 7 — Select the products

Without an SDD, this step runs the planner's product selection, so a genome never names a product the customer's platform cannot run. With an SDD, skip it ([genome-from-sdd-guide.md](genome-from-sdd-guide.md) item 3). Without one, place them:

1. **Constraint Gate** — [product-selection-guide.md § Constraint Gate](../shared/product-selection-guide.md#constraint-gate), with the delivery model from [platform-availability-guide.md](../shared/platform-availability-guide.md). Ask the delivery model only when the request, the PDD or the SDD does not state it; a prototype on an unknown tenant takes Automation Cloud as its default, named in the Step 10 message. The genome names no platform: the delivery model is never a line or an entry of it.
2. **Per-step placement** — [component-placement-guide.md § Per-task component placement](../shared/component-placement-guide.md#per-task-component-placement-the-to-be-per-step); a threshold or a list the description fixes is a rule of its step's host, and a project of its own only when the business maintains it apart ([skill-mapping-guide.md § Decision Tree for Ambiguous Steps](../shared/skill-mapping-guide.md) item 4); orchestration through [§ Maestro disambiguation](../shared/product-selection-guide.md#maestro-disambiguation--bpmn-vs-flow-vs-case).
3. **Integration Service reuse** — [component-placement-guide.md § Integration Service](../shared/component-placement-guide.md#integration-service) before any UI step on a SaaS system.
4. **Tenant libraries** — [tenant-library-search-guide.md](../shared/tenant-library-search-guide.md) when a step repeats behaviour a deployed library may already hold and the tenant is reachable.

Then add these capabilities even when the user did not name them:

| User mentions | Add |
|---|---|
| PDFs, scanned documents, forms | What [skill-mapping-guide.md § Decision Tree for Ambiguous Steps](../shared/skill-mapping-guide.md) item 3 names |
| Clicking, typing, reading a screen, desktop app | UI automation in `uipath-rpa` |
| REST APIs, connectors, SaaS systems | Integration Service connector activities (`uipath-rpa`) or `uipath-api-workflow` component when no UI involved |
| Many items processed independently, retries, resilience, several robots | Transactional Shape with the As-is, the split options and the evidence ([transactional-shape-guide.md](../shared/transactional-shape-guide.md)). An Orchestrator queue under Platform Dependencies only when the description itself shares items across robots or runs. Otherwise the store follows the split chosen at execution, not imposed |
| Coordinating several automations, waiting on events | The coordinator component [skill-mapping-guide.md § Decision Tree for Ambiguous Steps](../shared/skill-mapping-guide.md) item 9 names |
| Judgement, classification, summarisation, free-text decisions | What [skill-mapping-guide.md § Decision Tree for Ambiguous Steps](../shared/skill-mapping-guide.md) item 5 names |
| Human review, approval, sign-off | What [skill-mapping-guide.md § Decision Tree for Ambiguous Steps](../shared/skill-mapping-guide.md) item 8 names; actor row in Actors and Systems; a PDD's Decision Capture block ([pdd-analysis-guide.md](../shared/pdd-analysis-guide.md#hitl-decision-capture)) is carried whole beneath the step ([genome-format-guide.md](../shared/genome-format-guide.md) § Workflow) |
| Screen for end users, dashboard | `uipath-coded-apps` component |
| Several automations or test suites drive the same application's screens | One `uipath-rpa` library component (screens and shared actions, Interface as per-workflow argument tables) plus consumer components; process genome states the library builds and packs first |
| Regression or test scenarios, "per release", "verify that", data-driven cases | One `uipath-rpa` test-case-group component per business area with data variations, all folders of the single test project ([genome-format-guide.md § Two Levels](../shared/genome-format-guide.md) rule 1); Test Manager under Platform Dependencies (`uipath-test`), never in Build With |
| Approvals performed as another user, "proxy as", "impersonate", "on behalf of" | Library step that switches user and stops the switch afterwards; one credential asset per persona that can be proxied |

## Step 8 — Ask, then write

An unattended run asks nothing, and neither does a request that says to ask nothing. In any other, a gap below that the request leaves open is asked now: send the questions, end the turn, and write no genome file until the answers are in, since a genome written on defaults is written twice. A request that answers some questions, asks for the genome "first", goes on to the build, or asks to be told when it is complete has not said to ask nothing; one that leaves the technology to you leaves you the technical choices alone, and what the business wants is still asked. **A P0 row of [interview-guide.md](../interview/interview-guide.md) § Coverage holds** → offer the interview (its § The Offer), unless its Verb Rule 1 rules the offer out; accepted, it replaces the round below and its answers are the facts Step 9 writes; one that changes a product signal reruns Step 7.

**Otherwise, or when the interview is declined, ask in rounds**: the first message holds every gap below that the description leaves open, each asked and its answer checked as [genome-questions-guide.md § What settles an entry](../shared/genome-questions-guide.md#what-settles-an-entry) states, and the preferences question ([genome-questions-guide.md § Preferences Question](../shared/genome-questions-guide.md)) unless an SDD's Preferences item asks it. It says in a sentence what is already understood, and that the robot is built once every question is answered. With no such gap there is no round, and the Step 10 message asks for the preferences file.

- a missing target system, an unknown trigger or an unclear owner of a handoff;
- a decision, or a kind of item the description names, with no stated outcome: what is written for it, sent or named, and in what form where the text or file it goes to shows more than one;
- what a run does when a critical step fails, when it finds what "never", "only" or "once" excludes, or when an earlier run stopped halfway through an item, and who is told;
- which persona signs in for a scenario when several are implied;
- whether items must be shared across robots or survive a run failure when the description leaves it open (evidence for the Transactional Shape's split options; the split itself is chosen at build).

A value a Configuration Question carries with a default (a path, an address, a time of day, a retry count) is not asked, and neither is a point the request, its files or the tenant answers. An answer is content: it is written as the fact in the section that owns it, with no marker and no entry. The next round asks what the answers left unclear or opened, until no gap is open or the rounds are used up ([SKILL.md § Prompt Budget](../../SKILL.md#prompt-budget)). **A request that names no build** (a blueprint to discuss, a record) gets one round, whose message says that the genome is written either way. A gap the user cannot settle or leaves open is written as [genome-questions-guide.md § Open Decisions](../shared/genome-questions-guide.md) classes it, for the person who can. A scenario picked from proposals (Step 2) gets no round. An SDD's rounds: [genome-from-sdd-guide.md](genome-from-sdd-guide.md) items 2 and 6. A preferences file named answers the gaps it covers and is applied as [genome-format-guide.md § Design Links](../shared/genome-format-guide.md) states.

## Step 9 — Generate

Write every genome file in one message with the file-write tool, since a shell can refuse a command of that length, each named by the slug rule ([genome-format-guide.md § File Naming and Location](../shared/genome-format-guide.md)), with every template section populated per the format guide's population matrix. The file is the draft: decide what a section states while writing it. From a numbered document (Step 1), every line that states something the document says ends with the lines it rests on, `{@12-18,40}`, table rows included; a line the genome adds or infers has none. Document lines the genome leaves out go to `<WORK_DIR>/left-out.txt` as `<LINES>: <reason>`: the document's own history and approvals, a rationale, an alternative rejected, a picture's labels and a table's headings its text repeats. That the document already says it is no reason, since the build reads the genome alone. Build With rows come from Step 7 and the skill mapping guide, one skill per step. Business rules and error handling attach to the step where they fire. The Transactional Shape classifies those rules and handlers into per-item outcomes, describes the as-is roles, store and coordination, and lists the split options for the unit of work and each alternative unit, with what each requires and changes and the evidence — or carries its stub ([transactional-shape-guide.md](../shared/transactional-shape-guide.md)). Acceptance criteria derive one-to-one from steps, rules, transformations, and handlers.

Process genomes: the process file (Components table, Process Map, Handoffs), and each component genome with its `Part of:` line and an Interface matching the Handoffs row.

Interface by component type ([genome-format-guide.md § Interface](../shared/genome-format-guide.md)): a library component gets one argument table per public workflow; a test component gets its per-scenario row schema and, separately, its constants; credentials appear as asset names, never values. Platform Dependencies takes one table per kind of resource the description implies ([genome-format-guide.md § Platform Dependencies](../shared/genome-format-guide.md)). Deployment records that libraries pack before their consumers, and the environment the UI targets come from where [genome-format-guide.md § Target Applications / Actors and Systems](../shared/genome-format-guide.md) places it.

## Step 10 — Write, then offer edits

From an agreed SDD the planner wrote, first write that SDD's Action Required section again from the genome ([sdd-from-genome-guide.md](../shared/sdd-from-genome-guide.md) item 6), since the strict check compares the two; again in each round below that changes an entry or a question. Then run [SKILL.md § Check](../../SKILL.md#check) on the genome. A genome written from a numbered document runs these instead, which include it:

```bash
node "<SKILL_DIR>/scripts/source-reading.mjs" trace "<WORK_DIR>" "<GENOME_MD>"   # what the genome lacks of the document
node "<SKILL_DIR>/scripts/source-reading.mjs" close "<GENOME_MD>"                # after the last round: removes the references, runs the strict check
```

- `OPEN` names a document line no statement carries: write what it says where it belongs, or give the reason in `left-out.txt`. A name, value, target, setting or open point the document gives is carried also when the build could choose another.
- `Table lines no statement names` lists a table's rows beside one that is named: confirm each belongs to it, else write its statement.
- `TEXT` names a text the document quotes that the genome does not hold as spelled: write it so, or leave it when it is no text of the automation.

In the first round, follow the runs of [genome-questions-guide.md § What no single step shows](../shared/genome-questions-guide.md#what-no-single-step-shows). With the output in view, settle what no script sees: an open entry or a Configuration Question the request answers is a fact; a rule that only repeats a substep, code wording, or a rule with no criterion breaks [genome-format-guide.md § Writing Rules](../shared/genome-format-guide.md). Fix everything in one message and run the command again, three rounds at most; `close` then runs whatever is left.

**The check ends by naming each open question.** An attended run asks them now, as Step 8 asks, applies the answers ([edit-guide.md § Applying the Answers](../edit/edit-guide.md)) and asks again until none is open, the rest are another person's, or the user leaves the rest open. An SDD whose `Execution autonomy` is `autonomous` waives the wait for edits, not these questions. For a request that names no build they are listed once, as what would hold one.

With no SDD, write none. Then offer edits ([genome-format-guide.md § Write, Then Offer Edits](../shared/genome-format-guide.md)), naming the genome, that it is ready to build or each question still open with the role that answers it, and every `OPEN` or `FAIL` left after the third round. With no SDD and items open, the same message names `interview <GENOME_MD>` for them and, for answerers who are not in the session, offers to write the SDD ([edit-guide.md](../edit/edit-guide.md), "Write the SDD"). From an SDD whose `Execution autonomy` is `autonomous`, the edits are offered in the closing summary without waiting for them ([genome-from-sdd-guide.md](genome-from-sdd-guide.md) item 2). Edits: [edit-guide.md](../edit/edit-guide.md).

## Step 11 — Hand the genome to the build

When the request asks for a build ("build", "implement", "create the automation") or to prepare one, invoke `uipath-genome` with `build "<GENOME_MD>"`, or `prepare "<GENOME_MD>"` for a request to prepare, and the user's request quoted verbatim on the next turn, once the user's edits are in, or straight away in an unattended run. While a question is open, because its answerer is not here or the run is unattended, it is `prepare`: the readiness file then puts it to its owner, and the build waits. `author` never writes a workflow file. When `uipath-genome` is not installed, stop after Step 10 and say that the build needs it. A genome written from an SDD inside `design` follows [sdd-writing-guide.md](../design/sdd-writing-guide.md) § Step 5 item 4 instead.
