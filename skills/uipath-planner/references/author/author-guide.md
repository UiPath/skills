# Authoring Guide — the genome of an automation that does not exist yet

`author` writes a genome from what people say and hand over: an idea, a description, an SOP or transcript, a PDD, a change proposal's TO-BE, an agreed SDD, or a goal the planner proposes scenarios for. Nothing else holds such an automation's steps, so its genome holds them in full, in the words of the people who do the work. How a step is carried out on a screen is the build's. Content rules: [genome-format-guide.md](../shared/genome-format-guide.md).

`author` never builds: the written genome goes to `uipath-genome` (Step 6). Inside `design`, it runs on the `ready` SDD: [sdd-writing-guide.md](../design/sdd-writing-guide.md) § Step 5.

## Verb Rules

The writing rules of [genome-format-guide.md § Writing Rules](../shared/genome-format-guide.md) and the Critical Rules in [SKILL.md](../../SKILL.md) apply; `author` adds:

1. **Every authored genome rests on the planner's product selection** (Step 2), which an agreed SDD has already made ([genome-from-sdd-guide.md](genome-from-sdd-guide.md)).
2. **No question stays open in a genome that goes to a build.** What only the user can settle is asked before the genome is written, so an answer is content and the genome is written once; what the writing itself opens is asked right after. An open question holds the build ([genome-questions-guide.md § Open Decisions](../shared/genome-questions-guide.md)).

## Read Plan

| Phase | Condition | Read |
|---|---|---|
| start | — | the input, every file of it (Step 1); the [template](../../assets/templates/genome-template.md), whose placeholders say what each section holds; [genome-format-guide.md](../shared/genome-format-guide.md) § Writing Rules, § Provenance and, of § Section Rules, Overview to Acceptance Criteria, Components to Platform Dependencies, and every other section this genome will have; [genome-questions-guide.md](../shared/genome-questions-guide.md) § Configuration Questions, § What settles an entry and § What no single step shows |
| start | a build follows, now or later | [genome-approval-guide.md](../shared/genome-approval-guide.md) |
| start | no build follows, or a question will stay open | [genome-questions-guide.md](../shared/genome-questions-guide.md) § Open Decisions and § Ambiguity Marker |
| start | a preferences file or an agreed SDD | [genome-format-guide.md](../shared/genome-format-guide.md) § Design Links |
| start | a step reads documents, judges or classifies, decides by a table the business maintains, waits for a person, needs a page for people, calls an API or works in a SaaS system, or the request names a product other than a robot | [skill-mapping-guide.md](../shared/skill-mapping-guide.md) § Rules, § Build Skills, § Decision Tree for Ambiguous Steps and § What a Description Implies; [component-placement-guide.md](../shared/component-placement-guide.md) § Per-task component placement, with § Integration Service when a step acts on a SaaS system |
| start | that condition holds, or the robot runs on Automation Suite or a standalone Orchestrator | [platform-availability-guide.md](../shared/platform-availability-guide.md) § Gating Rules and § Availability Matrix, the rows of the services used, with § Resolving the Delivery Model when nothing states where the automation runs, and § Standalone (MSI Orchestrator) Note when it runs on a standalone Orchestrator |
| start | the input is an agreed SDD | [genome-from-sdd-guide.md](genome-from-sdd-guide.md) whole; its § Read Plan names the rest of this path's reads |
| start | the input is a goal, not a process | [scenario-proposal-guide.md](scenario-proposal-guide.md) whole; its § Read Plan names the rest of this path's reads |
| start | the input is a Word file or a PDF, holds screenshots, scans or diagrams, or has a step where a person decides | [pdd-analysis-guide.md](../shared/pdd-analysis-guide.md) § Supported Input Formats, § Handling Screenshots and § HITL Decision Capture, those that apply |
| start | the input is a document that describes the process (a PDD, an SOP) | [pdd-analysis-guide.md](../shared/pdd-analysis-guide.md) § Extract Canonical Examples, and § As-Is and To-Be Process where it shows both |
| the input is read | two or more projects | [genome-format-guide.md](../shared/genome-format-guide.md) § Two Levels; [process-genome-sections-guide.md](../shared/process-genome-sections-guide.md) |
| the input is read | a test suite, a library, a coded app, a business-rule project or a step where a person decides | [genome-component-kinds-guide.md](../shared/genome-component-kinds-guide.md), the sections of those kinds |
| the input is read | a library, a test-case group, an automation others start with arguments, or several components | [genome-interface-guide.md](../shared/genome-interface-guide.md) |
| the input is read | it works items one by one | [transactional-shape-guide.md](../shared/transactional-shape-guide.md) § Rules, rules 1, 4, 5 and 7 |
| the input is read | items are shared between robots or runs, handed on from one stage to the next, or nested (a mail and its attachments) | [transactional-shape-guide.md](../shared/transactional-shape-guide.md) § Rules, rules 1–4 and 8, and with several components 9; [transactional-cases-guide.md](../shared/transactional-cases-guide.md), the section whose condition that guide states and the description meets |
| the input is read | no SDD, and two or more components or a coordinator | [product-selection-guide.md](../shared/product-selection-guide.md) § Constraint Gate and § Maestro disambiguation — BPMN vs Flow vs Case |
| the input is read | the genome's Platform Dependencies will hold a Data model objects table | [genome-data-model-objects-guide.md](../shared/genome-data-model-objects-guide.md) whole |
| the input is read | no SDD, a step repeats behaviour a deployed library may already hold, and the tenant is reachable | [tenant-library-search-guide.md](../shared/tenant-library-search-guide.md) |
| the user names a preferences file | — | the file itself, whole |
| the user asks to be interviewed | — | [interview-guide.md](../interview/interview-guide.md) § Verb Rules, § Asking and § Coverage |
| the user asks for an edit after the genome is written, or answers a question asked then | — | [edit-guide.md](../edit/edit-guide.md) whole and the reads its § Read Plan names |

## Step 1 — Look at the work itself

Accept anything from one sentence to several pages. Do not ask the user to elaborate before attempting extraction.

- **A document** (SOP, PDD, process map, transcript, TO-BE) is the description. A PDD is input only here.
- **Every file the automation will read or write**, as it stands today: its columns, formats and order, the kinds of entry it holds, how its last entries look.
- **The application, where the request lets you use it:** look at the pages the work goes through and change nothing there: which kinds of item there are, what states they have, what an item shows, whether a list goes on over several pages. Pages behind a sign-in that only the user has wait for them to sign in; what could not be seen is said with the questions that rest on it. How a control is found is left to the build.
- **An agreed SDD** (`## Planner Handoff` with `Status: ready`, or an SDD the planner did not write that the request calls agreed) is the design: [genome-from-sdd-guide.md](genome-from-sdd-guide.md), which rejoins at Step 4. **A goal, not a process** (a self-paced workshop, a demo, trying a product or an application): [scenario-proposal-guide.md](scenario-proposal-guide.md); the picked scenario is the description.

What is seen settles questions and raises others. Note while reading:

- **Who signs in.** Every persona or account that logs into a target system (administrator, recruiter, integration user, a proxied approver) is one credential asset in Platform Dependencies ([genome-format-guide.md § Platform Dependencies](../shared/genome-format-guide.md)).
- **What varies per scenario.** When the description implies data-driven runs (per country, per organisation type, per integration, per worker), separate the fields that change per row from the constants; the row schema is what the Interface of a test component lists, the constants go to configuration.
- **What the description rules out or takes for granted.** A state of the data or the application that a "never", "only", "once" or "always" of the description excludes (a document already filed, a kind other than those named, a file already in the folder, the record the run starts from missing), or in which a step goes wrong unnoticed (a file others edit has another layout, a file received is not whole), is a rule that checks for it and, when found, stops the run before it changes anything more, ending it failed and naming what it found; never a skip that lets the run go on, unless the description says to skip it. Such a state means the automation's picture of the work no longer holds, and whoever runs it must be told. The description names a state it excludes, not what the run does on finding it, so that stop is asked in Step 3. For a state its steps take for granted the stop is your decision, never a question: of the one item alone where the state is that item's and the others can go on, told as every failed item is. A stop that was asked is marked `*[Inferred: D<n>]*` where nobody answered.
- **Contradictions:** name the specific conflict among Step 3's questions. Do not guess which requirement wins.

## Step 2 — Place the work

**As few projects as the work needs.** A robot's work is one project, unless items are shared between robots or collected on another schedule than they are worked: then one project fills a queue and another works it, which the genome still describes as one component in one file ([genome-format-guide.md § Two Levels](../shared/genome-format-guide.md) rule 1). A project that works items one by one starts from the REFramework template, unless the request or the preferences file says otherwise. Separate schedules or triggers for different parts, an approval that lives outside the automation, or a person's decision that more than one part waits for, a flow that starts a robot and then an agent, more than one deployable unit named: each of these makes several projects. A part another product does better is a project of that product, and what it leaves inside the coordinator or the robot stays there:

1. **Constraint Gate** — [product-selection-guide.md § Constraint Gate](../shared/product-selection-guide.md#constraint-gate), with the delivery model from [platform-availability-guide.md](../shared/platform-availability-guide.md). Where the robot runs is asked in Step 3 when the request, the PDD or the SDD does not state it; a prototype on an unknown tenant takes Automation Cloud as its default.
2. **Per-step placement** — [component-placement-guide.md § Per-task component placement](../shared/component-placement-guide.md#per-task-component-placement-the-to-be-per-step); orchestration through [§ Maestro disambiguation](../shared/product-selection-guide.md#maestro-disambiguation--bpmn-vs-flow-vs-case).
3. **Integration Service reuse** — [component-placement-guide.md § Integration Service](../shared/component-placement-guide.md#integration-service) before any UI step on a SaaS system.
4. **Tenant libraries** — [tenant-library-search-guide.md](../shared/tenant-library-search-guide.md) when a step repeats behaviour a deployed library may already hold and the tenant is reachable.

Then the capabilities the description implies without naming them: [skill-mapping-guide.md § What a Description Implies](../shared/skill-mapping-guide.md#what-a-description-implies).

## Step 3 — Ask everything in one message

A user who asks to be interviewed gets these questions in the groups and the order of [interview-guide.md](../interview/interview-guide.md) instead. Before anything is written, every question a person has to answer, in the words of the people who do the work, each with what the files and the application show and what you would do ([genome-questions-guide.md § What settles an entry](../shared/genome-questions-guide.md#what-settles-an-entry)). Send it and end the turn, unless the run is unattended ([SKILL.md](../../SKILL.md) Critical Rule 9): a genome written on defaults is written twice. The message says in a sentence what is already understood, and that the user approves the written genome before the robot is built.

1. **The gaps:**
   - a missing target system or how it is reached, an unknown trigger, how many items come and by when they have to be done, or an unclear owner of a handoff;
   - a decision, or a kind of item the description names, with no stated rule or outcome: what is written for it, sent or named, and in what form where the text or file it goes to shows more than one;
   - what a run does when a system or a file it needs cannot be reached or is in use, when one item fails, when it finds what "never", "only" or "once" excludes, or when an earlier run stopped halfway through an item: what becomes of that item and of the others, and who is told what;
   - which persona signs in for a scenario when several are implied;
   - whether items must be shared across robots or survive a run failure when the description leaves it open, with the division of the work you propose and what each other division would need and change, a line each.
2. **What no single step shows:** the runs of [that section](../shared/genome-questions-guide.md#what-no-single-step-shows), and what each leaves behind; where something waits for a person or for another system, what goes on meanwhile, and what the next run finds.
3. **What people do around the automation:** who makes each input, what they do with each result, and what they do with an item the robot leaves or fails. What the description suggests goes into the list of statements to confirm; only what nothing suggests is a question.
4. **What the build needs, where one follows, now or later, and the request does not say it** (handed to the build; the genome holds of it only where the robot runs, under Deployment, Runtime): where the robot runs; the applications the build can reach, and whether it may run the robot on them and with which data; who may receive what a test run sends; what it may create in the tenant, and whether a part that runs only there (a flow, an agent, a business rule) may be uploaded and run for a test; which of the services and connections the parts need the tenant has; the folder for the projects; of a test suite, whether its cases are handed over ready to run.
5. **The preferences question** ([genome-questions-guide.md § Preferences Question](../shared/genome-questions-guide.md)).

What you are nearly sure of goes into one list of plain statements to confirm or correct. A technical choice the user leaves to you is no question: it is a decision, written with its reason. A value a Configuration Question carries with a default (a path, an address, a time of day, a retry count) is not asked, and neither is a point the request, its files or the tenant answers. Where the user leaves the rest to you, one list of what you would take for each point, with what it does to a real case, gets one yes. Answers are checked as § What settles an entry states, and what they open is asked again, until nothing is open or what is left is another person's; one that gives a step to a person or to another product is placed as Step 2 states.

**An unattended run** asks nothing: each gap is written as [genome-questions-guide.md § Open Decisions](../shared/genome-questions-guide.md) classes it, for the person who can settle it. **A request that names no build** (a blueprint to discuss, a record) gets one message, which says that the genome is written either way. A scenario picked from proposals gets none. An SDD's questions: [genome-from-sdd-guide.md](genome-from-sdd-guide.md) items 2 and 6.

## Step 4 — Write

`<slug>-genome.md` from the template, in one message with the file-write tool, since a shell can refuse a command of that length, in the folder the user named or else the working directory, named by the slug rule ([genome-format-guide.md § File Naming and Location](../shared/genome-format-guide.md)). Of several components, the process genome and a file for each go in the same message ([genome-format-guide.md § Two Levels](../shared/genome-format-guide.md) rule 1a). The file is the draft: decide what a section states while writing it. An answer is content: it is written as the fact in the section that owns it, with its row in Decided.

- **The Workflow holds every step,** numbered through its file: what is done, on what, with which values, and what comes out of it. A step on a screen names the page and what is chosen, typed or read there as the application names it.
- **Everything a document says of the automation has a statement,** since the build reads the genome alone: a name, value, target, setting or open point also where the build could choose another, a text it quotes as spelled there. Left out are the document's own history and approvals, a rationale, an alternative rejected, and a picture's labels and a table's headings its text repeats.
- **Every rule once,** with its condition, its boundary, what follows, and the text it gives, spelled as the user or the application spells it.
- **What passes between projects is settled here,** since each side is built to it: Handoffs says for each hand-over who starts whom and how, each value under the one name and type both sides use, what comes back, and what the caller does when the other fails; each table, queue or file that several projects use is described field by field.
- **Acceptance Criteria** names each case the user's files or the application give, with the result the rules lead to.

## Step 5 — Check

Go through the request and the answers once more, statement by statement, a document section by section and each of its tables row by row, and correct the genome where one is missing or different; then through every file of it, where a statement rests on neither: it is marked `*[Inferred: D<n>]*` and asked. In the same pass, follow the runs of [genome-questions-guide.md § What no single step shows](../shared/genome-questions-guide.md#what-no-single-step-shows), and settle what no script sees: an open entry or a Configuration Question the request answers is a fact; a rule that only repeats a substep, a composite action with no contract, code wording, a rule no criterion meets. Then run [SKILL.md § Check](../../SKILL.md#check), fix every finding in one message and run it again, three rounds at most.

**The check ends by naming each open question.** Where a build follows and somebody can answer, they are asked now, as Step 3 asks, and the answers applied ([edit-guide.md § Applying the Answers](../edit/edit-guide.md)). For a request that names no build they are listed once, as what would hold one.

## Step 6 — Approval and hand-over

**A build follows, now or later** → [genome-approval-guide.md](../shared/genome-approval-guide.md): one message the user approves the genome from, then `uipath-genome`. A request to prepare a build hands over with `prepare "<GENOME_MD>"` instead.

**No build follows** → offer edits ([genome-format-guide.md § Write, Then Offer Edits](../shared/genome-format-guide.md)), naming the genome, that it is ready to build or each question still open with the role that answers it, and every `FAIL` left after the third round. With no SDD, write none; a preferences file nobody was asked for is asked for here. With items open, the same message names `interview <GENOME_MD>` for them and, for answerers who are not in the session, offers to write the SDD ([edit-guide.md](../edit/edit-guide.md), "Write the SDD"). Edits: [edit-guide.md](../edit/edit-guide.md).

A genome written from an SDD inside `design` follows [sdd-writing-guide.md](../design/sdd-writing-guide.md) § Step 5 item 4 instead. `author` never writes a workflow file.
