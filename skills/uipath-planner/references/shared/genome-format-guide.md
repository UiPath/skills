# Genome Format Guide

Content rules for every genome, however produced — `author`, `extract` and `edit` write genomes; `uipath-genome` builds them. One template serves them all: [genome-template.md](../../assets/templates/genome-template.md). What only a genome of several projects has: [process-genome-sections-guide.md](process-genome-sections-guide.md). A test suite, a library, a coded app, a business-rule project, a step where a person decides, a case built from its SDD, a component withdrawn: [genome-component-kinds-guide.md](genome-component-kinds-guide.md).

## What a Genome Holds

**What people decide about an automation, and whatever its next reader cannot find elsewhere. For the rest it says where it stands.** The sections, their order and their rules are the same for every genome. One thing varies, where the steps stand, and the first line of the Workflow says it:

| `**Steps:**` | The Workflow holds | When |
|---|---|---|
| `in full` | every step with its fields and values | nothing else holds them: a new automation. Or somebody needs them written down: people who study or sign off each step, a document, a process map, a builder who will not have the source, a build in parts of a source larger than two builders hold |
| `the course only; how each step is done stands in {the export / the projects}, in the objects the Source Map names` | each process's course, a few numbered steps in the words of the work | an export or finished projects hold them, and whoever builds or maintains the automation reads them there |

Every rule, message, file, failure, decision and setting is written either way. How the request was worded, the kind of document handed in and the platform of the source decide nothing here. Steps left where they stand can be written in later, in the same files ([edit-guide.md](../edit/edit-guide.md), "Write the steps in").

## Writing Rules

`author`, `extract` and `edit` obey these on every write, beside the Critical Rules in SKILL.md. Each rule names its subject and the section that states it in full; the section's wording is the rule.

1. **Choose the genome level before writing**: one component is a component genome, two or more a process genome; in a new automation a robot that fills a queue and the one that works it are one component — § Two Levels.
2. **Write for somebody who has never seen the automation, in the order they ask**: what it does, its rules, what it sends and what goes wrong, what was decided; then how it is set up and built. Each fact stands once, in the section its reader looks in, and other sections name it (`BR-07`, `D3`, `CQ2`).
3. **Behavioural wording, precise enough to build from**, with formulas kept and no activity names, variable names, file paths or code syntax in the body (a component built from its SDD excepted — [genome-component-kinds-guide.md](genome-component-kinds-guide.md)) — § Workflow, § Business Rules and § Provenance.
4. **Configuration Questions carry only the values left open and those each environment sets** — [genome-questions-guide.md § Configuration Questions](genome-questions-guide.md), an extracted genome's [extracted-genome-guide.md § Open values](extracted-genome-guide.md).
4a. **Every point left to a person is an Open Decisions entry**, named where the genome marks it, **and every decision taken a row of Decided** — [genome-questions-guide.md § Open Decisions](genome-questions-guide.md).
5. **The template's sections, in its order.** One that does not apply keeps its stub line (§ Stub Lines), so nobody has to ask whether it was forgotten; one the template marks "only" is left out.
6. **One skill per Components row, from the mapping guide only**; operate-only skills belong under Platform Dependencies — [skill-mapping-guide.md](skill-mapping-guide.md).
7. **The preamble and the blueprint blockquote name `uipath-genome` as the skill that builds the genome, and the comment names `uipath-planner` as the skill that changes it** — § Two Levels rule 5.
8. **Acceptance criteria are specific and testable** — § Acceptance Criteria.
9. **Flag ambiguity, never leave gaps**: the best interpretation plus `*[Inferred: D<n>]*`, naming the entry that asks it — [genome-questions-guide.md § Ambiguity Marker](genome-questions-guide.md).
10. **Write as soon as the verb's questions before writing are answered**: the file is the draft. What a section states is settled and worded in it, never listed or drafted elsewhere first, since the check corrects it in place; edits are in place, never a regeneration — § Write, Then Offer Edits; [edit-guide.md](../edit/edit-guide.md).
11. **Composite source actions are contracts in the genome** — § Workflow; `uipath-genome` turns them into patterns.
12. **How work items are divided between projects is a decision like any other**: proposed with its reason, settled with the other questions, recorded on the flow's `Decided:` line ([transactional-shape-guide.md](transactional-shape-guide.md) rule 8).
13. **Checked after every write**: [SKILL.md § Check](../../SKILL.md#check) runs before edits are offered, and what it cannot see of these rules is fixed in the same message as its findings.

## Two Levels

| Level | Files | Scope | Use when |
|---|---|---|---|
| **Component genome** | `<slug>-genome.md` | One component: a buildable project (RPA process, Flow, BPMN, agent, API workflow, coded app, function, IXP model, business rule, case plan), or the robots that divide one flow (rule 1) | Automation is one component |
| **Process genome** | `<slug>-genome.md`, and `<slug>-genome/<component-slug>-genome.md` for each component | Business process realised by two or more components | Solution with ≥2 components, coordinator (Flow / BPMN / Case) invoking other automations, or described process clearly needing ≥2 components |

Rules:

1. **Choose the level before writing, by the buildable projects the rebuild needs.** One project → component genome. Two or more projects, or one coordinator plus anything it invokes → process genome. A robot that fills a queue and the one that works it count as one: whether one flow is one project or several is a decision that can still change, so they are one `uipath-rpa` component, whose `Decided:` line names the projects the build makes ([transactional-shape-guide.md](transactional-shape-guide.md) rule 8). An extracted genome counts the projects the source guide's § Component Detection maps, not the source's own units and not what is decided about them: a dispatcher and a performer the source keeps apart are two components. Components that an answer merges, libraries included, each keep their file and their steps; all but one open their Notes `Folded into <component>:`. A single source workflow or bot whose parts it maps to different project types (a Flow and the RPA process it starts) is a process genome. Never flatten a multi-project process into one component genome; never split a single project into a process genome. A process genome left with one project stays a process genome ([genome-component-kinds-guide.md § A Withdrawn Component](genome-component-kinds-guide.md#a-withdrawn-component)).
1a. **The number of components decides the files, never their length,** which differs from one writing to the next. A component genome is one file. A process genome is a main file and one for each component, all from the same template, also when the steps are the course only: the main file has a Process Map where a component's has its Workflow, and each component's steps, rules and criteria count from 1.
2. **A component genome inside a process carries the `Part of:` line** immediately after the blueprint blockquote, linking back to the process genome, and an Interface that agrees with its rows of Handoffs. It has no Status table, Conditions of the Build, Handoffs, Deployment or Record of the Build: the process genome's hold for it.
3. **Detail lives at the lowest level that owns it.** Component-specific workflow steps, business rules, error handling, and acceptance criteria go in the component genome. The process genome holds only what spans components: process map, handoffs, shared platform dependencies, the transactional shape (its flows, producers and consumers), cross-cutting rules, end-to-end criteria, questions and decisions that concern several components, deployment. A process genome's cross-cutting rule is a rule of the work that steps of several components apply; how components connect — what a call carries, an asset's name in place of a secret included, and how one component reaches an application another opened — is stated in Handoffs and the components' Interfaces, never as a rule.
4. **Test components share one test project:** [genome-component-kinds-guide.md § Test Suites](genome-component-kinds-guide.md#test-suites).
5. **Preamble is mandatory, and it routes to `uipath-genome`.** Every genome starts with the `<!-- UIPATH-AUTOMATION-GENOME: component|process | ... -->` comment and carries the visible blueprint blockquote after the one-liner, both worded as the template words them. Both name `uipath-genome` as the skill that builds the genome, so an agent handed the file never starts from a skill it names or executes the steps. The comment also names `uipath-planner` as the skill that changes the genome, so an agent asked for a change never edits the file directly.
6. **Shared behaviour is one library component.** When several components run the same behaviour and the rebuild has to write it because it is more than one or a few UiPath activities do, that behaviour is one common library component. Examples: run setup and cleanup, drive mapping, a document-store client, a mail built from templates and rules of its own. Each consumer's steps call it as they call any library. The library is a project of its own, published to a feed and installed in its consumers as a package. Where the source delivers its modules to each consumer without a feed — copied into the consumer's project or into the package it packs, or imported by a path the consumer's build resolves — the library is a folder of modules the rebuild delivers the same way. Its Components Notes names the route and the consumers. It is never a project of the solution ([process-genome-sections-guide.md § Deployment (process)](process-genome-sections-guide.md)), and that is no reason to fold its workflows into a consumer. Only the user's answer folds one. Described in each consumer instead, it is built once per project and the copies drift apart. What one or a few activities do (close an application, append a line to the run's log) stays a step of each consumer. Shared code a refactor keeps, because consumers outside its scope still use it, is no component: the rebuild calls it as the source does, each calling step states what the call does, and the Source Map names the module and function. The source guide's § Component Detection names the forms shared behaviour takes in a source.

## File Naming and Location

- Write to user's current working directory unless they name a location.
- Slug: split CamelCase on capitals, lowercase, hyphens for spaces and underscores, strip other characters. "Invoice Processing" → `invoice-processing-genome.md`; "InvoiceIntake" → `invoice-intake-genome.md`; "Email Triage & Routing" → `email-triage-routing-genome.md`.
- Extracted genomes take slug from the source's solution or project name, never from the request's words, which differ from one time to the next. Projects with no solution take the words all their names start with (`OrderIntakeDispatcher`, `OrderIntakePerformer` → `order-intake`). Projects that share no word, and a source that names no solution or project, take the name of the folder holding them.
- Process genome components: `<process-slug>-genome/<component-slug>-genome.md`; the process genome `<process-slug>-genome.md` sits beside that folder, never inside it. Component slug from project name, of projects that divide one flow from the words all their names start with; when two components would share a slug, each adds its kind (`-process`, `-model`, `-agent`).
- A genome authored from an SDD is written beside it, named after it: `<process-slug>-sdd.md` → `<process-slug>-genome.md`. A solution SDD gets one genome, named after its root and written beside it: `<solution-slug>-solution-sdd.md` → `<solution-slug>-genome.md`, its component genomes in `<solution-slug>-genome/`.

## Section Rules

### Status
Says at a glance how far the automation is. `Written from`, `Approved` and, for an automation that already runs, `Built` and `Deployed` are the writer's; the build fills `Built`, `Deployed` and `Lists`. `Approved` is a person's yes to what the file says, dated, by role; a later edit that changes a rule, an outcome or a recipient needs one of its own. `Built` names the last decision the projects hold, so later rows of Decided are what is still to be built.

### Overview
Business purpose, who it serves, what triggers it, and what "done" means end to end: every end an item can reach, failures included. Write as the author of the automation, never as a describer of files ("this project contains…" is banned). An extracted test suite says in its first sentence that it is a test and what it proves. **Before, During, After** says what people do around it: who or what makes each input, who is involved while it runs, and what they do with each result and with each item it skips, refuses or fails.

### Workflow
Steps in the order they run, each `N. **{Step name}** (input: …; output: …)`: the number keys the step's row in the Source Map's step table, the bold name heads its Business Rules and Error Handling entries. Steps may be grouped under `###` headings (one per project, or per entry point), each step keeping that form. Steps several entry points share are written once, under a heading of their own, and each entry point's last step names the step it continues into. A step that calls an automation the source does not hold (another project's process, a workflow outside the export) names it by what it does, states what the step passes to it and what it uses of the result, and flags `*[Inferred]*` what the caller does not show. The callee is a Platform Dependency the rebuild calls but does not build, and the Source Map's unresolved-invocation row names it. A step involving several fields, a condition, validation, or a transformation gets substeps (a, b, c) and a data annotation `(input: …; output: …)`.

**A step keeps its number.** The number is the step's identity: the step table, Business Rules, Error Handling, Open Decisions, platform tables and citations outside the genome name the step by it. It is written once, in execution order, when the step is first written, kept when the step is reworded or moved, and never reused. A step added later sits where it runs, numbered after the highest number the Workflow holds; a removed step stays as `N. Withdrawn: {why}.` and builds nothing. Acceptance criteria and rule IDs keep theirs the same way (§ Business Rules, § Acceptance Criteria).

Shallow, insufficient for replication:
```markdown
3. **Validate**: Check the invoice against the purchase order.
```

Sufficient:
```markdown
3. **Validate invoice against purchase order** (input: extracted invoice record; output: validation result with discrepancies):
   a. Match vendor_id to the vendor master
   b. Match PO number to open POs for that vendor
   c. The line items whose description, quantity or unit_price differ from their PO line
   d. Verify quantity × unit_price sums to the invoice subtotal, and subtotal + tax = total within the configured tolerance (default 1%)
   e. If any mismatch exceeds tolerance, flag the invoice with the field, expected value, and actual value
```

Test, where the steps are in full: if a builder cannot rebuild the step from the text alone, add detail. Never compress distinct steps to hit a count: the source or description decides how many steps there are.

**Composite UI interactions carry their full contract.** Source frameworks and descriptions bundle a multi-step interaction into one step: type-ahead pick, menu or tree path, option list, find-row-then-act, keystrokes to the focused element. The substep states, in behavioural words, everything the builder needs to rebuild the interaction:

- what is typed
- how the suggestion or option is matched (equals / contains / nth)
- which key confirms
- each path level
- the row rule

"Enter Voluntary into Primary Reason" is a data loss; "type Voluntary into Primary Reason and pick the suggestion that equals Voluntary" is the step. A source guide's composite-actions table gives the wording per source action; execution builds each contract as a pattern.

**A substep in a window an action opened names that window.** When an action opens a window (a dialog, a popup, a browser tab) and the next substep acts inside it, that substep names the window: "in the Select Vendor dialog, click OK". A source that acts in the new window without first switching to it never names it: deduce the name from the action that opened it and flag it `*[Inferred]*`.

**A loop that only computes, selects or tests is its result.** A loop whose body only computes, filters or tests rows is written as what it produces, not as a loop. Such a body has no read from or action on an application, a file or a queue, and no call to another step.

A source's workaround for its own platform, and an attach before acting, in an extracted genome: [extracted-genome-guide.md § Source Constructs](extracted-genome-guide.md).

### Business Rules
The decisions the steps make about the work. A statement is a rule when an item's route, its outcome or who acts on it changes with it: a check that passes or rejects the item, a route, an eligibility, a threshold or limit, an agent's judgement with its instructions and limits. A rule opens with what it decides; how it is decided follows it (a match's rounds in order with their tie-break, a tolerance, a ranking). A condition that changes only how a step does its work is a substep of that step, with every value, never a rule: what a screen shows, orders, enables or warns of, how a record is read, written or linked, how a value is formatted or converted, how another system is asked. A rule a PDD, an SDD or the request states stays a rule whatever it governs, and the data kept out of the logs is Deployment's.

Plain language, no code syntax, specific fields and thresholds kept. A computation is written as its formula, in arithmetic with each operand named by what it holds, with its rounding and boundaries: "the share is paid amount ÷ open amount × 100, rounded half away from zero to a whole number, and 0 when the open amount is 0". Code syntax is the source's statements and calls, never its arithmetic: a formula and a boundary are not code syntax, and neither is a record's field name (§ Provenance). Group under `### Step N: {name}` headings for the step where the rule fires; a rule or handler several steps share goes once under a heading naming every step it covers and no other (`### Steps 4, 10 and 15: …`; a range such as `### Steps 7–13` names all seven), since the build applies an entry at each step its heading names; cross-step rules under `### General`. Each rule ends with its ID, after any `*[Inferred]*` mark or entry it names — `… (D5) (BR-07)` — kept for the rule's life as a step keeps its number: a source's own rule IDs verbatim ([business-rules-guide.md](../design/business-rules-guide.md), **Keep the source's rule IDs**), else `BR-01`, `BR-02`, … in Workflow order. An ID is `BR-` and digits, with up to three capitals before `BR`, a capital before the digits or a lowercase letter after them (`BR-001`, `FBR-001`, `BR-F01`, `BR-12a`). A rule added later takes the next free `BR-` ID, never one in a source's own form; a removed rule stays as `- Withdrawn: {why}. (BR-07)`.

**An item's statuses are one rule.** When the item's record carries a status that several steps set or read, one rule lists every status: its name as people see it and its stored value, what it means for the item, the steps that set it, and whether it ends the work. It sits under `### General`, or in the process genome when those steps are in several components. A step that sets a status names it, and the rule stays the status's only definition.

| Code construct | Genome wording |
|---|---|
| `If` / `FlowDecision` / `if` | "If {condition}, then {action}; otherwise {action}" |
| `Switch` / `FlowSwitch` / `switch` | "Route based on {field}: {case} → {action}, {case} → {action}" |
| `AndAlso` / `&&` | "and" |
| `OrElse` / `\|\|` | "or" |
| `>` `<` `=` `<>` `==` `!=` | "exceeds", "is less than", "is", "is not" |

`Amount > ApprovalLimit AndAlso Category = "Premium"` → "If the amount exceeds the approval limit (CQ3) and the category is Premium".



### Messages, Files and Reports
Each mail or message with when, to whom, subject and content; each file and report with its name, place, columns and formats; what the log holds. Texts that people read or search for are spelled as they appear. A text a rule or a failure gives stands there, and is not listed again.

### Error Handling
One row per failure, naming its step: what the item becomes, what the run does, who acts, and what the next run finds, which is asked where nobody has said it. Behavioural wording: "Retries 3× on timeout, then routes the item to the exception queue" — never "RetryScope with NumberOfRetries=3". An entry states the failure, the outcome and the level that handles it; a failure that every UI step shares ("expected element not found: screenshot, stop naming the step") is written once, not repeated per step, and a step has a row of its own only where its handling differs. A Workflow substep's "confirm …" is a post-condition of the action before it, not a separate check (execution builds it as that action's verification).

**A handler that only rethrows is no handling.** A catch that raises the failure it caught again — unchanged, or with only its message reworded — handles nothing, and no Error Handling entry describes it. Where that message is what the run reports (an item's exception reason, a failure notice), the step states the message. Two catches still are entries: one that changes the failure's type, and a rethrow-only catch whose block has a broader catch that does handle — its entry states what the narrower failure is spared ("a business-rule failure is not retried"). A handler that logs, cleans up, retries or chooses between outcomes before it rethrows is an entry, stated by what it does.

### Acceptance Criteria
A numbered list (`1. …`, in order from 1), so the build's verdicts and a comparison of two runs cite a criterion by its number. A criterion keeps its number: a new one goes at the end, and one no longer needed stays as `N. Withdrawn: {why}.` Patterns:
- "Given {specific input}, the automation {specific observable outcome}"
- "When {condition}, the automation {expected behaviour}"
- "{Specific action} produces {specific result}"

Each is a case somebody can try on the finished automation, with what the run then leaves. The cases come from the user's files, the source's tests and the rules, and together they meet every step, every data transformation or field mapping, every business rule and every failure, one case as many as it naturally meets; edge cases (empty input, duplicate, malformed data) have their own.

**A criterion whose outcome rests on a language model's answer is written in one of three checkable forms.** (1) It states the answer: "Given the model classifies the item as {category}, …" — checked with a supplied or recorded answer, so it tests the build, not the model. (2) It states an invariant that holds whatever the model answers: every record's status agrees with the classification it stores, every handled message has exactly one record. (3) For the quality of the model's own answer, it gives an input whose right answer is computed outside the model — dates written out, a count derived from reference data, a value the input itself carries. It is checked over several runs and says it rests on the model, so a miss is a finding on the model, never on the build.

Banned: "completes successfully", "handles errors properly", and anything code-level ("Uses ReadPDF activity", "Calls Main.xaml", "Assigns true to isValid").

| Banned | Acceptable |
|---|---|
| "Uses ReadPDF to process InvoiceFile" | "Given an invoice PDF, extracts vendor_name, invoice_number, line items (description, qty, unit_price), tax, and total" |
| "SendMail sends to admin@company.com" | "When processing fails after retries, sends a notification to the configured administrator with invoice_number and failure reason" |

### Differences from the Source
A rebuild only: what looks wrong and stays on purpose, what the new automation does otherwise, and what is not rebuilt, so that whoever approves it sees them together. The behaviour itself stands in its step or rule, where the build reads it; a line here names it and gives the reason.

### Open Decisions and Decided
The points left to a person, and every decision taken: [genome-questions-guide.md § Open Decisions](genome-questions-guide.md).

### Conditions of the Build
What the user said and allowed about this build, so that it asks none of it again: the template lists the points. It is no part of what the automation does, and a genome no build follows leaves it out.

### Components
One row per component (§ Two Levels rule 1), one skill per row from [skill-mapping-guide.md](skill-mapping-guide.md); Notes says why that skill, where a near one could have done it, and in a rebuild what the project takes over from the source. **A process genome links each component's file in its Steps cell**, as a markdown link to `<process-slug>-genome/<component-slug>-genome.md`: the build finds the file only through that link.

### Target Applications
Resolve infrastructure to the real system. "Integration Service" is not an application; write "Salesforce", "ServiceNow". An application with UI steps names the environment its targets were taken from in its Notes, `UI targets: <environment>`, so the build can offer it.

### Platform Dependencies
Every Orchestrator, Integration Service and other UiPath service resource the automation touches, laid out so that a reader sees what the build declares and hands over for the target environment: one `###` table per kind the automation uses, in this order, a kind it does not use left out. Extracted genomes keep the source resource name and take each field from the source — a UiPath source's from its deployed state ([uipath-deployed-state-guide.md](../extract/uipath-deployed-state-guide.md)); authored genomes propose names. A resource the request or the SDD leaves to someone else to create keeps its row, and a line under the table names it and who sets it up. A field the source or the description does not show is classed as [genome-questions-guide.md § Open Decisions](genome-questions-guide.md) classes a point, a value bound to the environment being the Configuration Question that asks it. *Used by* names steps, or components where these have files of their own.

| Kind | Columns |
|---|---|
| Queues | Queue · One item is · Item fields (name: type) · Unique reference · Retries · Retention (completed · uncompleted: deleted or archived to a named storage bucket after n days, or kept; `—` where the design sets none) · Added by · Worked by |
| Assets | Asset · Type (Text, Integer, Bool, Secret) · Value (the fixed value, or the Configuration Question that asks it; never a secret) · Used by · Purpose |
| Credentials | Asset · Account or persona · Signs in to · Used by |
| Storage buckets | Bucket · Holds · Written by · Read by |
| Connections | Connection · Connector · Signs in as · Used by |
| Data model objects | in [its guide](genome-data-model-objects-guide.md) |
| Data model use | in [the same guide](genome-data-model-objects-guide.md#data-model-use); only under an `Ontology:` line |
| Triggers | Trigger · Starts · Kind (time, queue, event, API) · When (schedule and time zone, the queue, the event, or the API endpoint) · Runners |
| each other service (Action Center, Document Understanding, Test Manager, Context Grounding) | Resource · Used by · Purpose |

The queue between two projects and their triggers follow from how the flow is divided ([transactional-shape-guide.md](transactional-shape-guide.md) rule 3).

**Credentials: one credential asset per login account**, named after the account or persona, with its environment or tenant. Scenarios often sign in as several accounts with different roles on different tenants; never collapse them onto one login. The asset holds the secret; the genome and the data rows name the asset — a password, token or secret value never appears in a genome, a data file or a report, and dropping the account identity along with the secret loses which role each scenario ran as. A secret crosses no component boundary: an Interface argument, a Handoffs row and a start argument carry the asset's name, and the component that uses the secret reads it in the scope that uses it, unless a connection holds the secret (an Integration Service connection). A secret with no account behind it (an API key, a token) is a Secret asset.

**An identifier alone is not a credential.** A tenant id, service URL, mailbox address or lone client id is a Text asset (or configuration value), one per value, even when the source vaulted it. An identifier its own secret authenticates (a client id and its secret) is one credential asset wherever read: user name the identifier, password the secret; a UiPath source that keeps the identifier in a Text asset and the secret in a Secret asset keeps both assets, under their names. No identifier goes in a password or a Secret asset: a consumer cannot read a secret back as text without a conversion the analyzer rejects.

A value the source platform keeps per environment: [extracted-genome-guide.md § Source Constructs](extracted-genome-guide.md).

### Interface
Inputs, outputs and side effects — the contract a process genome's Handoffs table relies on, for a library, a test-case group, an automation others start with arguments and each component of a process: [its guide](genome-interface-guide.md).

### Configuration Questions
The values left open: [genome-questions-guide.md § Configuration Questions](genome-questions-guide.md).

### Transactional Shape
Whether the automation iterates over units of work — items that succeed, fail, are retried and are tracked independently of one another. When it does, also per flow: its unit of work, how it is divided between projects, and what an item's outcomes are. Full rules: [transactional-shape-guide.md](transactional-shape-guide.md). A genome with no unit of work carries the stub line (§ Stub Lines).

### Record of the Build
Which file each step stands in, what it took over from the source, and what was checked and how, with the result of each acceptance criterion by its number, a component's steps and criteria under its number in Components (`component 2: 1–3`): written by the build, so that a later change finds its place in any automation. A genome written from finished projects fills it from them.

### Source Map (extraction only)
Where every part of an extracted genome came from — its contract rows, the step table and, for a framework source, the migration contract: [extracted-genome-guide.md § Source Map](extracted-genome-guide.md). Authored genomes have no Source Map.

## Stub Lines

| Section | Stub |
|---|---|
| Platform Dependencies | No Orchestrator or Integration Service resources required. |
| Configuration Questions | No open values — no configuration needed. |
| Open Decisions | No open decisions. |
| Messages, Files and Reports | None. |
| Business Rules | No business rules beyond the Workflow substeps. |
| Error Handling | No error handling: a failure stops the run. |
| Transactional Shape | Not transactional: {reason — the run is one unit of work; one item's work started per item by {caller}; a library; a test-case group; a coordinator whose per-item lifecycle is the orchestration's; a {Flow, API workflow, agent} that works its items itself}. |
| Record of the Build | Not built yet. |

## Write, Then Offer Edits

Every writing verb writes the file(s) to the working directory once its questions before writing are answered — no preview, no confirmation — then says where they are and asks "Want to adjust anything?"; a genome that goes to a build is put up for approval instead ([genome-approval-guide.md](genome-approval-guide.md)). A genome a calling tool keeps is the exception, since that tool asks its own questions: the closing message names what changed and every `FAIL` left, with no offer and no closing question. Edits are targeted and in place, never a regeneration, and made only by the `edit` verb of the skill that writes genomes; what a build adds is Status, the Record of the Build and what it had to do otherwise.

## Provenance

The body of a genome reads as a specification, not a report: no "the project contains", no file paths in Workflow or Business Rules, no activity or variable names anywhere. Provenance lives only in the Source Map section. A message, log text, failure message, text shown to a person (a form's title, instruction or field label) or prompt sent to a model (an agent's instructions, a message template) the source writes is behaviour and is written in the body as the source spells it; an agent rebuilt from a paraphrase of its prompts is a different agent. Each value it inserts is named in braces by what it holds: "logs `Order {order number} posted ({line count} lines)`". A text that embeds an activity name or a path is described in the body instead ("the corrupt-register message") and quoted in full in its step's Source Map row. A field name of a record, event, request or response the run reads or writes is data, not a variable name, and is written as the source spells it.

## Design Links

Optional blockquote lines after the blueprint blockquote (the process genome's, or a standalone component's) tie a genome to the documents it derives from or was written to. Each is written only when that document exists; none is invented.

- **`> Preferences: [<title>](<relative path>)`** — the preferences file the user named when the genome was written. It answers the questions it covers, and its rules apply wherever they shape the genome: the component layout, the names of projects and resources, the template. `uipath-genome` reads the same file as standing answers. A team starts one from [preferences-template.md](../../assets/templates/preferences-template.md). A preference that conflicts with a rule of this skill is put to the user with both statements, and the genome follows the ruling.

- **`> Designed in: [<SDD title>](<relative path to the SDD>) · sdd-sha256 <SDD_FINGERPRINT>`** — the genome was authored from that agreed SDD. The fingerprint is required on every `Designed in:` line. `<SDD_FINGERPRINT>` is what `node "<SKILL_DIR>/scripts/sdd-fingerprint.mjs" "<SDD_PATH>"` prints once the genome's content is final (`<SKILL_DIR>` is the folder holding this skill's `SKILL.md`); for a solution `<SDD_PATH>` is the root SDD, and the fingerprint covers the root and every child SDD it lists. The SDD's `Genome` row, and an older SDD's `Tasks file` row, do not change it. The build builds the genome as written (a component built from its SDD: [genome-component-kinds-guide.md § Components Built from the SDD](genome-component-kinds-guide.md#components-built-from-the-sdd)). `uipath-planner` keeps the genome current: an SDD change ends with `edit`'s "The SDD was revised" ([edit-guide.md](../edit/edit-guide.md)) and a new fingerprint ([sdd-writing-guide.md](../design/sdd-writing-guide.md) § Keeping the Genome Current). The strict check fails a `Designed in:` line whose fingerprint no longer matches its SDD (root plus every child for a solution) or whose SDD cannot be read, so a stale genome never passes. The SDD's decisions — the split and queue design, the implementation mode, the package pins, the refactor answers — are recorded in the sections that hold them (a flow's `Decided:` line, Configuration Questions defaults, a process genome's Deployment). The genome restates the SDD's products and projects and never contradicts them; which changes to a designed genome go to `design` first: [edit-guide.md](../edit/edit-guide.md) § Any genome.

The SDD written from the genome is no line of it: `<slug>-sdd.md` beside a component genome with no `Designed in:` line, or `<slug>-solution-sdd.md` with one SDD per project beside a process genome, its handoff's `Genome` row carrying the genome's fingerprint ([sdd-from-genome-guide.md](sdd-from-genome-guide.md)). The genome is the source and the SDD its rendering for people; the strict check fails an SDD whose fingerprint no longer matches the genome, so a stale SDD never passes.
