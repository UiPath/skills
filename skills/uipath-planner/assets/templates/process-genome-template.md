<!-- UIPATH-AUTOMATION-GENOME: process | This file is the high-level build specification for a multi-component
     UiPath automation. Each component has its own genome in the sibling folder named in Components.
     To build it, invoke the uipath-genome skill: it asks the configuration questions,
     then invokes the skills referenced in Components. Do NOT execute these steps directly, and do NOT
     start from a Components skill. To change it, invoke the uipath-planner skill. -->

# Genome: {Process Name}

> {One-line description of the end-to-end process}

> **This is a UiPath automation blueprint.** Do not execute these steps directly. Build it with the **uipath-genome** skill, which builds each component with the skill named in **Components**, then wires them per **Handoffs** and **Deployment**.

> Designed in: [{SDD title}]({relative path to the SDD}) · sdd-sha256 {SDD_FINGERPRINT} *(Only when the genome is authored from an agreed SDD; omit otherwise.)*

> Preferences: [{title}]({relative path to the preferences file}) *(Only when the user named one; omit otherwise.)*

## Overview

{2-4 paragraphs: business process, why it is automated, who owns it, volumes and cadence, what "done" means end to end, naming every end an item can reach, failures included.}

## Actors and Systems

| Actor / System | Role | Notes |
|----------------|------|-------|
| {e.g. Accounts Payable clerk} | {Human — validates exceptions} | {where they work: Action Center, email} |
| {e.g. SAP S/4HANA} | {System — ERP posting target} | {access method} |

## Components

| # | Component | Type | Skill | Genome | Summary |
|---|-----------|------|-------|--------|---------|
| 1 | {Component name} | {BPMN process / Flow / RPA process / Agent / API workflow / Coded app / Function / Business rule / Case plan} | `{uipath-skill}` | `{process-slug}-genome/{slug}-genome.md` (as a markdown link) | {one line} |

Build order follows the table unless **Handoffs** requires otherwise.

## Process Map

{Numbered high-level stages in execution order (process genome sections guide § Process Map stages).}

1. **{Stage}** — {component #}: {what happens}; exits when {condition}.
2. **{Stage}** — {component #}: …

The components, their triggers and the queues.

```mermaid
flowchart TB
  C1["⏰ [1] {Component}<br/>{what it does, wrapped at about<br/>34 characters}"]
  Q1[("{Queue name}<br/>{what its items are}")]
  C2["🔔 [2] {Component}<br/>{what it does}"]
  C3["[3] {Component}<br/>{what it does}"]
  C4["[4] {Component}<br/>{what it does}"]
  C1 -->|"{adds items}"| Q1
  Q1 -->|"{takes items}"| C2
  C2 -->|"{call}"| C3
  C3 -.->|"{file or mail passed}"| C4
```

Legend: ⏰ time trigger · 🔔 queue trigger · ⚡ event or API trigger · 👤 started by a person · no mark: invoked by another component. Solid arrow: adds to or takes from a queue, or calls a component; dotted arrow: a handoff through a file, a mail or a shared store.

*Only when the Source Map holds an as-is process map — otherwise delete this line:* The source as it runs, and what each of its parts becomes: Source Map, As-is process map.

*When the customer needs a formal model, add a BPMN 2.0 sidecar `{process-slug}-process.bpmn` authored from this Process Map with `uipath-maestro-bpmn`, and link it here.*

## Handoffs

| From | To | Mechanism | Data passed | Failure behaviour |
|------|----|-----------|-------------|-------------------|
| {Component 1} | {Component 2} | {Queue item / Library workflow call / Invoke Process / Start job, waited for or not / Flow invoke / Event / File / Action Center task / Shared store} | {fields, schema, file type} | {retry, dead-letter, escalation} |

## Platform Dependencies

{One table per kind of resource the process uses, in this order; leave out a kind it does not use. Added by, Worked by, Used by, Written by and Read by name components. A value the source or description does not show is classed as the genome questions guide's § Open Decisions classes a point.}

### Queues

| Queue | One item is | Item fields | Unique reference | Retries | Retention | Added by | Worked by |
|-------|-------------|-------------|------------------|---------|-----------|----------|-----------|
| {e.g. InvoiceQueue} | {one invoice} | {InvoiceNumber: Text, Amount: Number} | {InvoiceNumber, on} | {2} | {deleted after 365 days · deleted after 30 days, or —} | {component 1} | {component 2} |

### Assets

| Asset | Type | Value | Used by | Purpose |
|-------|------|-------|---------|---------|
| {e.g. ErpBaseUrl} | {Text / Integer / Bool / Secret} | {fixed value, or Configuration Question N; never a secret} | {components} | {what it is for} |

### Credentials

| Asset | Account or persona | Signs in to | Used by |
|-------|--------------------|-------------|---------|

### Storage buckets

| Bucket | Holds | Written by | Read by |
|--------|-------|------------|---------|

### Connections

| Connection | Connector | Signs in as | Used by |
|------------|-----------|-------------|---------|

### Data model objects

| Object | Source of record | Fields | Links | Written by | Read by | Existing |
|--------|------------------|--------|-------|------------|---------|----------|

<!-- Optional: only when a data model ships; delete the line otherwise. With the line, the table has no Fields and Links columns. -->
Ontology: <SCHEMA_OFN_PATH> · <CONSTRAINTS_TTL_PATH>

### Data model use

<!-- Optional: only with the Ontology line above; delete the heading and the table otherwise. One row per component per distinct access pattern, never merged. -->
| Component | Object | Access | With |
|-----------|--------|--------|------|
| {component} | {the object the access starts from} | {read / write / read-write} | {the other objects read in the same access, or —} |

### Triggers

| Trigger | Starts | Kind | When | Runners |
|---------|--------|------|------|---------|
| {e.g. DailyIntake} | {component 1} | {Time / Queue / Event / API} | {weekdays 07:00, Europe/Berlin; or the queue; or the event; or the API endpoint} | {1} |

### {Other service: Action Center, Document Understanding, Test Manager, Context Grounding}

| Resource | Used by | Purpose |
|----------|---------|---------|

## Configuration Questions

{Process-wide questions. Component-specific questions live in the component genomes.}

1. {Question}? ({setting | constant}; default: {value})

## Open Decisions

{Points left to a person that span components; each component's own live in its genome. Numbered once and never renumbered (genome questions guide § Open Decisions); a component's marked line names one of these as `*[Inferred: process D1]*`.}

1. {The decision as a question}? ({business outcome | run behaviour | reading | material}; answered by: {role}; {builds now | recommended | reading | until answered}: {…}; instead: {the other option}) — {the components and steps it spans}

*Stub when the genome has never had one: "No open decisions."*

## Business Rules

{Cross-cutting rules of the work only (genome format guide § Two Levels rule 3), the item's statuses when several components set or read them included (§ Business Rules). Rules scoped to one component stay in that component's genome.}

- {Rule} ({BR-NN})

## Error Handling and Recovery

{Cross-component failure modes: a downstream component is unavailable, an item is stuck between components, partial completion, compensation.}

- {Failure}: {recovery}

*Extracted genome with source defects only — otherwise delete this block:*

| Defect | Component step | Rebuild follows |
|---|---|---|
| {the defect in a few words} | {component #} Step {N} | {evident intent / source behaviour / user ruling ({date}): what the rebuild does} |

## Transactional Shape

{Describe, never decide: layout and rules per the transactional shape guide (§ Layout, § Rules). One `### Flow N` block per flow, even when there is one; component genomes carry their own role per flow.}

**Flows:** Flow 1 — {unit}: component {p} → component {c} (Handoffs row {n}); Flow 2 — {unit}: component {c} → component {d} (Handoffs row {m}); chains: component {c} consumes Flow 1 and produces Flow 2; independent: {Flow k}.

### Flow 1 — {unit of work}: component {p} → component {c}

**Unit of work:** one {item}; reference {identifying field(s)}; {volume and cadence}; chosen because {reason}.
**Alternative units of work:** one {other item} — fits when {condition}.

**As-is:**

| Aspect | As-is |
|---|---|
| Produced by | {component and steps that read the source and create the items; how often; one source or several; how a second population is prevented — lock, ledger, "once per date" — or not} |
| Consumed by | {component and steps that work the items; one robot or several; how a robot picks its items — any, by parent, by kind — and in which order} |
| Item store | {where items live today: framework work queue, Orchestrator queue, database table, in-memory list, folder}; per-item state kept as {which of: status text, tags, data fields, output} |
| Coordination | {what keeps runs and item levels from colliding — parent items, ledgers, locks, tag joins — and what each is for; "none" when absent} |
| Item kinds | {one kind, or the kinds the consumer routes between and what differs per kind: payload, work, outcomes} |
| Step groups | consumer once per run: {steps}; per item: {steps}; at the end: {steps} |

| Outcome | When | Effect |
|---|---|---|
| Success | every per-item step completed | item recorded as done with {result} |
| Business exception | {component #} Step {N} rules: {names} | {business effect} |
| System exception | {component #} Step {N} handlers: {names} | retried {n}×; the run stops after {m} consecutive |

**Split options:**

| Unit of work | Option | Requires | Changes against as-is |
|---|---|---|---|
| {unit} | A | {what this flow needs to produce and work its items in one job — or "excluded: <the fact that rules it out>"} | {what changes against as-is: projects and schedules, retry granularity, where per-item state is visible} |
| {unit} | B | {what this flow needs for a producer process and a consumer process with one queue between them — or "excluded: <fact>"} | {what changes against as-is: projects and schedules, retry granularity, where per-item state is visible} |
| {unit} | C | {what this flow needs for one process that fills and works its own queue, and the once-guard its population uses — or "excluded: <fact>"} | {what changes against as-is: projects and schedules, retry granularity, where per-item state is visible} |
| {alternative unit} | A | {what this flow needs to produce and work its items in one job — or "excluded: <the fact that rules it out>"} | {what changes against as-is: projects and schedules, retry granularity, where per-item state is visible} |
| {alternative unit} | B | {what this flow needs for a producer process and a consumer process with one queue between them — or "excluded: <fact>"} | {what changes against as-is: projects and schedules, retry granularity, where per-item state is visible} |
| {alternative unit} | C | {what this flow needs for one process that fills and works its own queue, and the once-guard its population uses — or "excluded: <fact>"} | {what changes against as-is: projects and schedules, retry granularity, where per-item state is visible} |

**Evidence:** {facts that bear on the split, never a verdict: robot count, schedules, sources, applications per item kind, whether items survive a run today}
**Decided:** {option, unit — source} *(only when already decided)*
**Configuration:** settings — questions {a, b}; constants — questions {c, d}; assets — every asset row of Platform Dependencies.
**Traceability:** {what is recorded per item today and where — reference, outcome and reason; screenshot on system exception; run summary}

### Flow 2 — {…}

{same block}

*Stub when none: "Not transactional: {reason}."*

## Acceptance Criteria

{End-to-end criteria that span components. Component-level criteria stay in the component genomes.}

1. Given {input at the process entry}, {observable outcome at the process exit} within {time or condition}
2. When {component} fails at {stage}, {recovery behaviour is observable}

## Deployment

- **Packaging and route:** {single solution (`uipath-solution`) / several solutions, each with its projects and place in the deploy order / independent packages} — {solution names}; {each library and the feed it is published to, before its consumers}
- **Entry points:** {each process's entry point, and who or what starts it; how each starts: Platform Dependencies, Triggers}
- **Runtime:** {Windows / cross-platform / serverless, and unattended or attended, per component}
- **Kept out of the logs:** {the data a run must not log, or none}

UI targets: {the environment whose screens the targets describe}

## Complexity

{medium | complex}

## Tags

{comma-separated: domain, applications, platform features}

## Source Map

*Extraction only — omit for authored genomes.*

| Component | Source artifact | Notes |
|-----------|-----------------|-------|
| Source framework | {`UiPath` for a UiPath source, else the framework name as the migration pack's README spells it} {version the source states} | |
| Source export | {root path as read at extraction} | {identity: database or tenant, export date, process count — what recognises a moved copy} |
| Requested change | {for a refactor or migration request: the user's words; otherwise —} | {each decision of the refactor questions and of the refactor review — `Target: <component> → <product>`, `Retire: <entry point>`, `Fold: <reader> into <writer>`, any other in the user's words; a split decision is that flow's `Decided:` line alone} |
| {Component} | {Source framework}: {project / solution / object} — `{Name}` ({id}) per object where names repeat | {the source units whose actions became its steps' activities; ambiguity or unresolved reference} |
| Not covered | {live entry points, public workflows or test cases of the extracted projects that no step is built from — `{Name}` ({id})} | {what each does, and why it is left out. It is a public workflow nothing reaches, and the Unused parts answer kept to what runs. Or it only works a technology UiPath's activities cover. Or the request named others} |
| Unused | {workflows, pages and helpers no caller invokes that extraction left out — `{Name}` ({id})} | {what each does} |
| Excluded / unreachable | {objects the source guide says are not read; dead code, superseded copies, objects reached only through disabled calls — by name} | {why} |
| Inventory | {processes, windows, controls (n without a locator), recordsets, rows, credential accounts} | {counts the inventory script reported; execution re-derives the catalogs from the export} |
| Related resources | {path or link} — {kind} | {what it settled, or "not read" and why} |
| Resource discrepancies | {resource}: {what it says} | {what the source does} |

### As-is process map

*Only when the rebuild changes the source's shape (extracted genome guide § Source Map, the as-is process map); otherwise delete this block.*

The source as it runs, and what each of its parts becomes.

```mermaid
flowchart TB
  S1["⏰ {source unit}<br/>→ [1]"]
  SQ[("{source queue}")]
  S2["{n} {source units}<br/>→ [2]"]
  S3["{source unit}<br/>→ part of [1]"]
  S4["{source unit}<br/>→ not rebuilt: {row}"]
  S1 -->|"{adds items}"| SQ
  SQ -->|"{takes items}"| S2
  S1 -->|"{call}"| S3
  S2 -.->|"{file or mail passed}"| S4
```

Legend: ⏰ time trigger · 🔔 queue trigger · ⚡ event or API trigger · 👤 started by a person · no mark: invoked by another unit. → [n]: becomes component n. Part of [n]: folded into component n's steps. Not rebuilt: the Source Map row that says why. Solid arrow: adds to or takes from a queue, or calls a unit. Dotted arrow: a handoff through a file, a mail or a shared store.
