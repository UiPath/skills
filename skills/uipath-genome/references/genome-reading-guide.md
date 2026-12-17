# Genome Reading Guide — what a genome's sections mean at build

The build reads the genome as written ([SKILL.md](../SKILL.md) Critical Rule 2). A section holding its stub line does not apply, and the build makes nothing for it.

## Two Levels

| Level | File | Scope |
|---|---|---|
| **Component genome** | `<slug>-genome.md` | One buildable project (RPA process, Flow, BPMN, agent, API workflow, coded app, function, IXP model, business rule, case plan) |
| **Process genome** | `<slug>-genome.md` plus `<slug>-genome/<component-slug>-genome.md` per component | Business process realised by two or more buildable projects |

Rules:

1. **One component genome is one buildable project**, except test components: every test component of a process (a group of test cases over data rows for one business area) is built into a *single* test project, `<ProcessName>.Tests`, with one configuration for constants. Each group keeps its own component genome (Interface, rules, criteria) and its own folder in that project; never build one test project per business area. A process genome whose components are the groups of one UiPath test project, plus one shared component for its execution template and helpers, rebuilds that one project.
2. **A component genome's `Part of:` line links its process genome**: the build reads the Source Map rows that describe the whole source — Source framework, Source export, Requested change, Approved change, Inventory, Not covered, Unused and Related resources — from that process genome, and a standalone component genome carries them itself. A component reached through a process genome's links is inside it, with or without the line.
3. **Detail lives at the lowest level that owns it.** The build reads a component's steps, rules, error handling and criteria in its component genome, and what spans components (process map, handoffs, shared platform dependencies, the transactional shape, cross-cutting rules, end-to-end criteria, deployment) in the process genome.
4. **Every section is present**: a section the build cannot find is an edit for `uipath-planner` ([execution-guide.md § 1.1](execution-guide.md)), never a section to infer.
5. **Shared behaviour is one library component**: a project of its own, published to a feed and installed in its consumers as a package — or, where its Build With rationale names a route without a feed (its modules copied into each consumer's project or into the package it packs, or imported by a path the consumer's build resolves), a folder of modules the build delivers that way — never a project of the solution (§ Deployment). The build packs a package library before its consumers, and each consumer's steps call it as they call any library; only the Library layout answer of execution's configuration questions folds it into a consumer. What one or a few activities do (close an application, append a line to the run's log, send one mail) stays a step of each consumer.

## File Naming and Location

- Slug: split CamelCase on capitals, lowercase, hyphens for spaces and underscores, strip other characters. "Invoice Processing" → `invoice-processing`; "InvoiceIntake" → `invoice-intake`; "Email Triage & Routing" → `email-triage-routing`.
- A process genome's components are at `<process-slug>-genome/<component-slug>-genome.md`.

## Build With and Components

One skill per row names the build skill that owns each component. **The build finds a process genome's components only through the Components table's Genome links.** A test component's Type cell names the shared test project.

- A Type cell names the component type (`RPA process`), never a role: a split chosen at build may turn one `uipath-rpa` component into several `uipath-rpa` projects with the skill unchanged.
- **A human approval or validation checkpoint** inside a Flow, BPMN process, Case plan or agent is built by the containing component's skill; a Rationale naming `uipath-human-in-the-loop` means the builder consults it for the gate design. A Workflow step carrying a `**Decision Capture:**` block is built in this order: the host skill builds the node; `uipath-human-in-the-loop` builds the step's task app from the block, whole, through `uipath-coded-apps`; the host skill names the app the way it names an app that is not yet published. The app is published with the rest of the build on the deploy answer ([execution-guide.md § 3.6](execution-guide.md)), never mid-build. A host that left the app unresolved fills it in once the deploy publishes the app, and the deploy republishes that host; on Not now, the open items name it.
- **A business rule is one project per rule**, whatever the number of decisions in its rows: a `uipath-rules` component's `.dmn` holds every decision the component names, linked by what each reads. Several `uipath-rules` rows for one component are steps of one project, never one project each.
- **A withdrawn component** — Skill `—`, its row ending `Withdrawn: …`, its genome's Build With that one line — builds nothing, and each of its withdrawn steps names the step that now does its work; a change build retires its project when it is still deployed ([execution-guide.md](execution-guide.md), **A change build**).
- **Solution packaging** (`.uipx`) is under Deployment with `uipath-solution`, never a Build With row.
- **A retired skill name** — `uipath-rpa-workflows`, `uipath-coded-workflows`, `uipath-coded-agents` — builds through `uipath-rpa`, and the report names the row for a `uipath-planner` edit.
- **A skill the host lacks**: [build-guide.md § Start](build-guide.md) (name it and stop).

## Platform Dependencies

Every Orchestrator, Integration Service and other UiPath service resource the build declares or reads, one table per kind: queues (item fields, unique reference, retries, retention, who adds and works the items), assets (type, and the fixed value or the Configuration Question that asks it), credentials (account, system), storage buckets, connections (connector, identity), Data model objects, triggers (what each starts, kind, schedule and time zone, runners). The build declares each under the name the genome gives it, and the open items hand each over with the settings its row states. A transactional flow's queues and triggers are its As-is, and the split answers change them.

**Credentials: one credential asset per login account**, named after the account or persona, with its environment or tenant; never collapse several accounts onto one login. The genome and the data rows name the asset — a password, token or secret value never appears in a genome, a data file or a report. A secret crosses no component boundary: an Interface argument, a Handoffs row and a start argument carry the asset's name, and the component that uses the secret reads it in the scope that uses it, unless a connection holds the secret (an Integration Service connection). A secret with no account behind it (an API key, a token) is a Secret asset. Execution-side declaration: [execution-guide.md § 2.2](execution-guide.md), credentials; naming from a source's accounts: [source-migration-guide.md § Credentials](source-migration-guide.md).

**An identifier alone is not a credential.** A tenant id, service URL, mailbox address or lone client id is a Text asset (or configuration value), one per value, even when the source vaulted it. An identifier its own secret authenticates (a client id and its secret) is one credential asset wherever read: user name the identifier, password the secret; a UiPath source that keeps the identifier in a Text asset and the secret in a Secret asset keeps both assets, under their names. No identifier goes in a password or a Secret asset: a consumer cannot read a secret back as text without a conversion the analyzer rejects.

**Values the source platform keeps per environment are assets** (an environment variable, a global value), of the type their values take — Text, Integer, Bool, Secret, or a credential asset for an account. A component whose type reads no assets keeps such a value in the variable its owning skill provides.

**Data model objects: the data model decides.** Rows are the model's objects, not entities: the data model is the process's data layer, and `uipath-ontology`'s Data-model mode maps its objects N:M onto Data Fabric entities, created through `uipath-platform`'s entity-set compiler.

1. **The `Ontology:` line** under the table names the data model's files, relative to the genome: the `.ofn` schema and, when the model ships one, its SHACL constraints `.ttl`. With the line, the table is a summary and the build realizes the entities from the model: delegate to `uipath-ontology`'s Data-model mode the files the line names, the build's solution, the connections Platform Dependencies name, the table's `<CONNECTOR> (<SYSTEM>)` pairings and Existing names, the Data model use table's rows as the solution's usage profile (rule 5), the folder of the Platform resources answer when it creates resources ([configuration-questions-guide.md](configuration-questions-guide.md)), which the build has created when it was missing ([execution-guide.md § 1.6](execution-guide.md)), or no folder when it could not be created, which the mode then treats as None, and the Developer who approves its one review. A process genome hands over its target solution; a component genome builds none ([execution-guide.md § 1.4](execution-guide.md)), so it names a solution for the entities alone, `<GENOME_NAME>Data`, beside the project. It creates the entities and choice sets in that folder, which the groups that read them build against, and imports them into the solution, which the deploy carries; both before those groups. With no folder (None) nothing is created: it stops after its review with the approved manifest as an open item, and the groups that read the entities wait on it. An Existing name is reused, never created. Never a `uip ont` command or an ontology resource, since the model keeps the customer's namespace. Its report (entities created, target mapping, check report, access contract, open items) feeds the README's Status and open items, and its access contract gives each group its read plan (rule 6). Without `uipath-ontology` the entities are an open item handing over the model's files, and the groups that read them wait on it. Without the line, the table is built as written.

   **An RPA group that reads or writes these entities is not built.** An RPA project's entity install reaches tenant-level entities only and refuses one created in a folder ([package-doc-errata-guide.md](package-doc-errata-guide.md)), and the entity activities need the type the install generates. Such a `uipath-rpa` group is an open item naming the group and its entities; a group that calls it waits with it, and every other group goes on.

2. **The table's rows never override what `uipath-ontology`'s Data-model mode decides.** Source of record, fields and links are the data model's information; the lane, which entities, connections, keys and joins are decided at build.
3. **Without an `Ontology:` line**, a row's source of record `UiPath` is a native entity built with the row's name, fields and links; any other value names the system that holds the records, a federated entity found at build from that system's connection. A row with an Existing name is that tenant entity, reused as it is.
4. **A source of record is `UiPath` (or `UiPath Data Fabric`, the same: native), the Integration Service connector's catalog name, or `pending`.** `<CONNECTOR> (<SYSTEM>)` pairs a connector with the name the model gives its system: the build finds the connector of a class whose `:sourceOfRecord` is `<SYSTEM>` from that pairing. A `pending` row is asked by `uipath-ontology`'s Data-model mode at its first phase, and the answer is written into the model as its `:sourceOfRecord`; unanswered, it builds nothing and is listed in the report.
5. **A Data model use table is the solution's usage profile.** It follows the Data model objects table, only under an `Ontology:` line, one row per component per distinct access pattern: the object an access starts from, what the access does to it, and the other objects read with it. Hand every row over, unmerged and in the model's terms: the Component cell; the Object cell, which is the start class's local name; the word of the Access cell; the objects of With as local names, which commas separate, none for `—`; and evidence `inferred` when the With cell carries an `*[Inferred: D<n>]*` mark, `stated` otherwise; each without marks or formatting. No step or task identity goes with a row: which step uses a pattern is the build's to decide (rule 6). `uipath-ontology`'s Data-model mode writes its own ids, decides which entities serve each pattern, and says in its check report whether each is served. A process genome hands over its own table, which covers its components; a component genome of a process carries none. No table: nothing is handed over, and what that mode then applies is its own to decide. The genome is not edited.
6. **A group is handed a read plan.** `uipath-ontology`'s Data-model mode returns, with its report, an access contract (`<MODEL_NAME>-access-contract.json`, whose shape that skill owns): the `objects` and `views` entries, and per pattern whether it is served and its `ways`, each a correct way to serve it, one of them `recommended` when the pattern is served. Before a group whose component reads or writes a Data model object is built, choose a way for each read of its steps and hand the group the plan and the connection the paragraphs below give, in its context and, when the build runs in parts, in the run brief ([execution-parts-guide.md](execution-parts-guide.md) § What a Build Adds item 6). The plan is data; the group reads it by the rules below, which stay in this guide.

   **An access is one read or one write a step makes.** A read stands on a record the step holds from an earlier step, or on the object it lists or queries as an entry, is triggered by, or is handed by its key; that object is where the access starts. The other objects the access reaches from there are its With, however the read is split into queries: the lines of the requisition in hand, each with its product, is one access, starting at `Requisition` with `RequisitionLine` and `Product`. A read that stands anew on one of those footings is another access, so a step that counts open requisitions and reads requisitions with their supplier makes two. Further records of the start object, reached back through another object, are read standing on that other object, as handed by the key the held record carries: the other requisitions of the held requisition's supplier are an access starting at `Supplier` with `Requisition`. A write starts at the object it writes and reads no other object.

   **Each access takes a pattern and a way.** For each access of each step of the component, take the component's pattern whose Object is the object the access starts from, whose Access fits the access (a read matches a `read` or `read-write` row, a write a `write` or `read-write` row), and whose With objects are the other objects it reads. A write is matched only to report whether its pattern is served: it takes no way and reads the `objects` entries as a build with no Data model use table does (below), which hands every entry with its links, a junction's included. For a read of a served pattern, take the `recommended` way, unless the order of the component's steps gives a reason for another: an earlier access may load once by the way of a later access that starts at the same records and reads more objects, and carry the result, only when both hold:
   - the wider way reaches each class of the earlier access's pattern by the same `from` and `property` as the earlier pattern's own way;
   - none of the `reach` entries the wider way adds is `many`, so no start row repeats.

   Otherwise each read takes its own pattern's way. Record each choice, with its reason when it is not the recommended way, for the completion report ([completion-report-guide.md](completion-report-guide.md)).

   **Some reads take no way.** A read takes no way when no pattern of the component fits it, when its pattern is unserved, even when the contract lists ways for it, and when the step reads an object by a link the pattern's `message` names as not followed. Beside the route a way follows, the message names every other link between objects of the pattern, a link from an object of With to itself included, and never the followed link read from its other end. A read of further records of the start object by a link from it to itself (the requisition a requisition replaces, on `Requisition · read · —`) takes no way either: no row can name that link, so no message does. Where the message names none, the read follows its way; where it names one and the step means it (a requisition's requester, where the way follows its approver; an approver's manager), the read takes no way, since a pattern names objects, never links. Such a read reads as a build with no Data model use table does (below). The completion report names each read no pattern fits for a `uipath-planner` edit of the Data model use table, and each read by a link the message names as a read the table cannot express.

   **The plan holds, per access, the pattern and the way.** The pattern with its `served` and `message`; the way's `start` and its `reach` entries; each `objects` entry the way names, with its entity name, `rowKey`, `key`, columns and `links`, and each `views` entry, with its `key` and columns (a view sits on the start's entity, whose `rowKey` it shares); and for each entity the folder it is in: by the entry's `folderKey` and by that folder's full path (the Platform resources folder's, or for any other key the path resolved from the key through `uipath-platform`), or the tenant when the key is null. For an access that takes no way (a write; a read no pattern fits, whose pattern is unserved, or by a link the message names), the plan carries the pattern's message, if any, and the `objects` entries a build with no Data model use table hands over.

   **What the plan's fields mean.** `rowKey` is the column to sort and page on, unique per row; `key` is the column that identifies the object's records, which repeats on rows where the object is not the entity's primary; a `reach` entry reaches its object from the class in `from`, `forward` or `inverse` along the model's link (`direction`; an `inverse` entry is its link read from the far end), `many` when one `from` record can reach several, in its `form` — `same row` (columns of the same row), or `join` or `reference` (in both, `column` on the `from` entity equals `toColumn` on the far entity; a `reference` is a key column, such as a relationship field) — and from a `view` (joined columns on the start's row) or a `block` (the far object's own entry); a `links` record joins `column`, on its own entry's entity, to `toColumn` on the linked object's, and serves a step that uses a link's key without reading the linked records.

   **It gets the Data Fabric connection Platform Dependencies name, or is told that they name none.** Told that none is named, the group is built, binding whatever connection the owning skill's own steps resolve, if any, and reports the connection it bound. In that case an open item names the group and the connection it reported, or says none is bound, for a person to confirm before a deploy, and a run of the group with none bound waits on that open item, its verdict naming it.

   **The owning skill implements the plan in its own syntax.** It authors against the entity and column names given. It reads the start object from the way's `start` entity, and no other entity in its place, and reaches each object of With as its `reach` entry gives it; a start record the step already holds is not read again. How a `join`, or a `reference` to another entity, is run, as one read across the entities or as several reads matched in the automation, is the owning skill's choice where its surface offers both; either form keeps each row of a `reach` entry's `from` class that has no match on that entry, with the far side empty, whichever entity is read first, unless the step asks for matched rows only. It departs from the plan only when its surface cannot run it, and reports each departure and why in its group report. It never works out which entity holds an object, nor reads the model.

   **An unserved pattern and an entity not imported are open items.** Each names the component and the object: a pattern the contract marks unserved, with its message, and an entity it marks not imported (`imported` false). The README's Status names the access contract and each of them.

   **With no Data model use table there are no patterns.** Every `objects` entry, each with its folder as above, goes to every group whose steps read or write a Data model object. The group reads an object from its entries whose role is `owner` or `reused`, and no other entity in their place, and follows a link as the entry that carries it gives it, a junction's entry for a link through a junction; a `join` or a `reference` is run as the paragraph on the owning skill says, keeping each row the step reaches the other object from that has no match.

   **A table built as written, with no `Ontology:` line, hands the group its rows as the genome gives them.** Without `uipath-ontology` the group waits (rule 1), and a group rule 1 does not build receives nothing.

## Interface

Inputs, outputs and side effects: the contract the Handoffs table relies on. Each argument carries its contract name without the source's direction prefix (`in_`, `out_`, `io_`); a contract name that is a Visual Basic or C# reserved word, or a .NET namespace or type name, breaks one expression language's expressions and is renamed as an Interface deviation. A `uipath-maestro-case` component whose case a Case Management SDD designed names that SDD's path, relative to the genome: the build hands that SDD to `uipath-maestro-case` unchanged, and the case is built from it, never redesigned.

**Library components** carry one table per public workflow, `Argument | Direction | Type | Description`: the type the rebuild gives the argument, its default and value format, and the conventions consumers rely on. Consumers are written against this table before the library packs. A workflow over the analyzer's argument cap (20) takes its optional switches and values in one options object — one In argument with its own table (`Field | Type | Default | Description`).

**State kept between calls lives in the consumer.** A library workflow starts each call from its declared defaults and a library project holds no global variables or constants, so state one action stores and another reads (a value, an attached application, its own instance of another component) crosses each call as an argument: Out from the workflow that produces it, In to each that reads it, In/Out where one changes it. A coded library's static field holds none of it. An attached application crosses as the application handle the owning skill's public-workflow contract has workflows return and accept. An instance per caller is held by each caller; one instance per run is held by the run's entry workflow and passed to every caller.

**Test components** list each test case's row schema (the fields that vary per scenario) apart from the test project's configuration constants, with credentials as asset names per row. Where each case's data set is built: [test-execution-guide.md § Test data](test-execution-guide.md); a case with no data set takes its values from configuration constants.

## Configuration Questions

Each question names its kind, `setting` or `constant`, before its default; the Settings store answer places each kind ([configuration-questions-guide.md](configuration-questions-guide.md)). A setting differs between environments or changes without a new version; a constant is the same in every environment. A source's own configuration store is not a Platform Dependency of the rebuild.

Every other value is a fact, built where the genome writes it (the Workflow substep, Business Rule, Error Handling entry, Transactional Shape outcome, Interface or Target Applications that uses it); changing a fact is a genome edit, not a configuration answer.

A grouped question names every key it holds, and execution maps each key. A question saying "required: empty ends the run" marks a value whose emptiness changes the flow instead of failing, and execution guards it. Execution asks its own questions (scaffolding, and the split questions when the Transactional Shape is not the stub); the genome holds none of them.

A question keeps its number for as long as the genome lives: one the genome no longer needs reads `N. Withdrawn: {why}.` and is not asked.

## Open Decisions

Every point the genome leaves to a person, one numbered entry each: a component's points in its genome, those spanning components in the process genome. An entry is open — `({tier}; answered by: {role}; …)` — or settled — `(decided {date}: {answer})`, `(withdrawn: {why})` — and keeps its number either way. The tiers:
- **business outcome:** what is written to a system of record, sent and to whom, which item is worked, skipped, charged or paid, the amount an outcome rests on;
- **run behaviour:** how a run counts, retries, recovers, stops, logs or reports;
- **reading:** an inferred point with no outcome of its own;
- **material:** an object or file the build needs that nobody has supplied, the expected results of logic over the tables the source ships included.

An open entry builds what it says the genome `builds now`, otherwise its `recommended` option or its `reading`, until someone answers it; the build asks the business outcomes and the material ([configuration-questions-guide.md](configuration-questions-guide.md), Open decisions) and lists the others in the report as unconfirmed. A marked line names its entry: `*[Inferred: D3]*`, `*[Inferred: process D3]*`, or `*[Inferred: CQ2]*` for a value a Configuration Question asks.

## Workflow

Each step `N. **{Step name}**` keys its row in the Source Map's step table by number and heads its Business Rules and Error Handling entries by name. Steps run in the order written: a number is the step's identity, never its place, so a step added later carries a higher number where it runs. A withdrawn step (`N. Withdrawn: …`) builds nothing. A `###` heading is one entry point; a shared step under its own heading is built once, and each entry point continues into the step its last step names. A step that calls an automation the source does not hold calls a Platform Dependency the rebuild does not build. Substeps carry the fields, conditions, validations and transformations.

**Test components** build one test case per numbered step (`N. **Test case: <title>**`), its substeps the case's steps and assertions. A **library** component's steps are its public workflows, and a **coded app**'s its screens and modes: independent entry points, not one execution.

**Composite UI interactions carry their full contract** in the substep (what is typed, how the option is matched, which key confirms, each path level, the row rule); execution builds each as a pattern ([composite-interactions-guide.md](composite-interactions-guide.md)).

**A substep in a window an action opened names that window**; the build targets that window.

**A source's workaround for its own platform is not behaviour.** The build builds the result the step states, unless a later step reads what the workaround leaves behind.

**Business Rules and Error Handling** fire at the step their `### Step N` heading names (`### General` across steps, Error Handling's `### Global` for shared failures, overridden only where a step entry exists). An Error Handling entry gives the failure, the outcome and the level that handles it. A rule ends with its ID (`(BR-07)`), which its tests name; a withdrawn rule builds nothing. A substep's "confirm …" is built as the verification of the action before it, not a separate check.

## Acceptance Criteria

The execution report's verdicts and a comparison of two runs cite each criterion by its number; a withdrawn criterion is not checked. **A criterion resting on a language model's answer** is checked as written: with a supplied or recorded answer (it tests the build, not the model), as an invariant whatever the model answers, or over several runs on an input whose right answer is computed outside the model — a miss there is a finding on the model, never on the build.

## Complexity

`simple | medium | complex`. A process genome's own level is the one the build reads, not its components'.

## Ambiguity Marker

A line ending `*[Inferred: D<n>]*` is the writer's best interpretation where the source or the description was unclear, its Open Decisions entry the question about it. The build builds the line as written and lists every marked line it relied on in the report.

## Process Genome Sections

### Handoffs

One row per edge between components — mechanism, data schema passed, and what happens when the receiving side fails — is the data contract: every component Interface agrees with it, and every flow of the Transactional Shape cites the row that carries its items. A row marked intra-component carries the edge between two phases of one component that exchange items through a store. A human task a component creates (an Action Center task) keeps its row.

### Deployment

Packaging and route, entry points, the runtime and the data kept out of the logs: the build creates the solutions and projects the packaging names and honours the runtime and the log rule; the buildable projects are named explicitly, each in its solution when the packaging names several. The environments themselves (tenants and folders, robot accounts, machines) are not the genome's: the build asks what it needs and hands the rest over in the open items. A standalone component genome has no Deployment: its entry point and how it runs are in Interface, how it starts in the Triggers table. A library is listed with the feed it is published to, or with its consumers and the route that delivers it to them, apart from the solution's projects. With test components, Deployment names exactly one test project and one Test Manager test set per test component.

## Design Links

`> Preferences: [{title}]({relative path})` names the preferences file the genome was written to: the build reads it before the first question as a file of answers ([configuration-questions-guide.md](configuration-questions-guide.md) rule 4).

An SDD beside a genome with no `Designed in:` line is written from the genome for people; the SDD a `Designed in:` line links gets its Action Required section written from the genome. The build reads only that section of either, as answers ([configuration-questions-guide.md](configuration-questions-guide.md) rule 4a).

`> Designed in: [{SDD title}]({relative path to the SDD}) · sdd-sha256 {SDD_FINGERPRINT}` ties the genome to the SDD it derives from. The build reads no other SDD content for it: the SDD's decisions are already in the sections that hold them and are read as answered. The build does not compare the fingerprint: `uipath-planner` keeps a designed genome current ([execution-guide.md](execution-guide.md) § 1.1).

## Source Map

Extracted genomes only: where every part of the genome came from. A genome without its Source Map is built but not migrated — placeholders or a live capture, and the report says so. A Source Map that names the export but not the per-step objects has lost the migration: the build cannot find the export's locators and rows, and it says so in the report instead of shipping invented data.

**The step table** (`### Steps`, every extracted component genome), one row per Workflow step keyed by its number:

| Step | Source objects | Data sets | Captures | Notes |
|---|---|---|---|---|
| 3 | `Submit_Order` (482113, lines 29–40) | `Order_Rows` (1207) | 2 | The confirmation is sent by `Send_Confirmation` (529077), a step of its own; called by the run's root `Order_Main` (310045) |

1. **One row per Workflow step**; a test component's steps are its test cases. A withdrawn step has no row, except one the `Approved change` row withdraws: its row finds the workflow the change build removes.
2. **Source objects** are the objects whose behaviour the step implements, primary first: a rebuild that keeps the source's names names the step's file or workflow after it. A framework source's object is `` `Name` (id) `` or `` `Name` (id, {locator}) `` — the id identifies the copy; a UiPath source's is its project-relative path, a test case with its `testCaseId`.
3. **Data sets** are the data sets that drive the step — the rows or items it is run over — or `none`; a configuration table, a file the step writes or a URL is in Notes.
4. **Captures** is the number of screenshots the source takes in the step, never a count of recorded UI actions; the build checks the rebuild's evidence against it.
5. **Notes** is free text no check reads.

**Unused parts.** A kept workflow nothing invokes is built like any other step. Parts in the `Not covered` or `Unused` row are left out of the build unless translated first.

**The Source Map is the migration contract.** The build regenerates every catalog it needs — UI target locators, the data rows a run reads from outside its project, process inventory — from the export at its migration preflight ([source-migration-guide.md § Migration preflight](source-migration-guide.md)), into the build's working folder, never beside the genome. Rows the build reads:

| Row | What the build does with it |
|---|---|
| Source framework | `UiPath` makes the build a refactor; any other framework name, spelled as its migration pack's README spells it, makes it a migration |
| Requested change | the user's words and decisions by topic, built in a refactor and in a migration: [refactor-guide.md § Refactor questions](refactor-guide.md) rule 2 takes them as the user's answers in a refactor, and a migration builds each as a difference with its reason ([source-migration-guide.md § Source steps that are not UI actions](source-migration-guide.md)) |
| Approved change | a change build of what the row names, into the deployed projects ([execution-guide.md](execution-guide.md), **A change build**): `CR-3 (<DESIGN_PATH>): component 2: changed 4, 7; new 14; rules BR-03; criteria 5. component 3: withdrawn 9.` A group's steps, rules and criteria are those of the component its number names in Components; the items before the first group are the process genome's own, and a lone component genome's row has no group |
| Source export | the export's root path and identity (database or tenant, export date, process count), so a moved copy is recognised |
| Steps | the step table above |
| Checkpoints | per test-component step (and per step of a library a test component calls): the source's checkpoints. The build makes one assertion and one evidence artifact per checkpoint and the result parity table from them ([test-execution-guide.md § Result parity](test-execution-guide.md)) |
| Not covered | live behaviour no step is built from |
| Inventory counts | what the export holds and the genome covers |

## Source values

A genome is extracted through a rendering of the source, which can hide a typed value, and an extraction can paraphrase one. When the build reads the export, an empty value in a rendering is "not shown", never "not set": the value is read from the source object before it is built as unset. Before a group builds on a step, the build checks against the step's source objects every value of these kinds the genome cites ([source-migration-guide.md § Migration preflight](source-migration-guide.md) step 4):

- comparison literals, operators and case rules, spelled exactly;
- counts, attempts and loop bounds, and whether the loop tests before or after its body;
- lengths, positions and occurrences in text operations;
- waits, pauses and timeouts, in the source's unit;
- set or typed;
- flags that change control flow, and in a plan or graph each node's flags, mappings and conditions;
- date and number formats;
- values bound to a built-in;
- a parameter's unit, its default, and which of two filled parameters overrides the other;
- texts the run emits and its screens show (log lines, failure messages with their codes, reasons, message bodies and templates, a screen's titles, labels and notices), with their wording and substitutions;
- field names of what it writes, sends or parses, with their fallbacks, the stored values behind named choices and statuses, and each service call's endpoint and method;
- how a missing, null, empty, zero or unparsable value tests and what it becomes, and each check on an input;
- the tables the logic ships with it (rule, lookup, threshold and seed rows, configuration), every row;
- each computed value's formula (a hash with its algorithm and what it covers), rounding, and each sort's direction and tie-breaks;
- the kind of each file read or written, the date or field a filter, sort or window uses, and the filter that selects a value's rows with the row it keeps;
- each choice the genome states for a condition, computation, pick, handler, parse or written text, the plain ones included (untrimmed, case-sensitive, ties keep the order read, the errors a handler takes, a value's written form).

Three readings decide what is built:

1. A check or action with no timeout of its own waits the framework's default budget the source guide names, not the activity's default.
2. A check whose failure the source logs as a pass or ignores is a decision or an optional wait, not a hard check; a check that passes when its target is absent asserts absence.
3. A value bound to a built-in (the run date, the user's folder) is computed at run time, never taken from a same-named project variable's stored default.

Where the genome and the source disagree, the build follows the source, with the exceptions that step lists. Each disagreement is a genome deviation in the group report — step, source object and line, genome says, source says — and the genome is left to a `uipath-planner` edit.

## Source Defects

An extracted genome states a source's defect at the step, rule or handler where the behaviour lives, as `**Source defect:** {what the source does} … Evident intent: {what it was meant to do}`. A process genome indexes every component's defects under Error Handling and Recovery (`Defect | Component step | Rebuild follows`), and the defect's Source Map row names the objects and lines that prove it.

- The index row's Rebuild follows cell, or the step, decides which behaviour the rebuild follows. Where neither says, the rebuild follows the evident intent when the source states that intent. When only the step's purpose shows it (the intent marked `*[Inferred]*`), the rebuild carries the source's behaviour unless the user rules otherwise; a `User ruling ({date}): …` at the step, cited by the index row's Rebuild follows cell, decides.
- A defect whose result only the source runtime's internals reproduce cannot be carried: the rebuild follows the evident intent.
- An open ruling builds the option the genome names, marked `*[Inferred]*`, until the user rules; a defect in a value a Configuration Question asks (`CQ2` in its mark) builds that question's answer.
- An **unresolved** behaviour (semantics nobody documents) builds the reading the genome marks `*[Inferred]*`.
