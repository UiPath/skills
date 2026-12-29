<!-- UIPATH-AUTOMATION-GENOME: {component: one component, which a robot that fills a queue and the one that works it are together | process: several} | This file is the specification of a UiPath automation: what it does first, then how it is set up and built.
     To build it, or to change the finished automation, invoke the uipath-genome skill. To change this file, invoke the uipath-planner skill.
     Do NOT execute these steps directly, and do NOT start from a skill it names. -->

# Genome: {Name}

> {One line: what this automation does}

> **This is a UiPath automation blueprint.** Do not execute these steps directly. Build it with the **uipath-genome** skill.

> Part of: {Process name} — {this component's part in it} *(only in a component of a process; the name as a markdown link to `../{process-slug}-genome.md`. Such a file has no Status, Handoffs or Deployment: the process genome's hold for it)*

> Designed in: [{SDD title}]({relative path}) · sdd-sha256 {SDD_FINGERPRINT} *(only when written from an agreed SDD)*

> Preferences: [{title}]({relative path}) *(only when the user named one)*

| Status | |
|---|---|
| Written from | {the request of YYYY-MM-DD and the path of each of its files; or {framework} {version}, {export or project}, {date}: `{path}`; other documents, each with what it settled} |
| Approved | {"not yet", until the user says yes to the approval message; then YYYY-MM-DD by {role}} |
| Approved change | {only while a change waits to be built: what it touches, in the form of the extracted genome guide § Source Map} |

## Overview

{What it is for, who owns it and whom it serves, how often it runs and on how much, what "done" means: every end an item can reach, failures included.}

- **Before:** {who or what makes each input, and when}
- **During:** {who is involved while it runs}
- **After:** {what people do with each result, and with each item it skips, refuses or fails}

| Person | Part | Where they work |
|---|---|---|
| {role; a row for each, in a process genome and wherever somebody acts while it runs} | {what they decide, check, supply or receive} | {Action Center, mail, the application} |

## Workflow

{A process genome has `## Process Map` in place of this section: one numbered stage per component, in the order work passes through them. The steps stand in the components' files.}

1. **Trigger**: {what starts it, times and time zone, its inputs, whether runs can overlap}
2. **{Step name}** (input: {data in}; output: {data out}):
   a. {Substep with its fields and values}

## Business Rules

{Under the step where each applies, once, in the order the run applies them, with its condition, its boundary, what follows and the text it gives.}

### Step {N}: {Step name}
- {Rule} ({BR-NN})

### General
- {Rule that applies across steps; an item's statuses, when several steps set or read them} ({BR-NN})

*Stub: "No business rules beyond the Workflow substeps."*

## Messages, Files and Reports

- **{Mail, message, file or report}:** {when, to whom or where, subject or name, content, columns and formats}
- **Log:** {what the run writes to its job's log, and at which level}

*The text a stop or a refusal gives stands with its rule or failure. Stub: "None."*

## Error Handling

{Under the step where each can happen. A process genome lists the failures between its components here, with no step heading: one of them unavailable, an item stuck between two, a part done and the rest not.}

### Step {N}: {Step name}
- {Failure}: {what becomes of the item and the run: retried {n}×, another way, skipped, stops with "{text}"}; {who acts, and how they learn of it}; {what the next run finds}

### Global
- {A failure several steps share, and one nothing else handles}: {the same}
- {What holds for every failure: which are business and which system errors, screenshots and where they go}

*Stub: "No error handling: a failure stops the run."*

## Acceptance Criteria

1. Given {a case from the user's files, the source's tests or a rule}, {what the run leaves, exact} {the rules it rests on, by ID}

## Differences from the Source

{Only when there is a source that is rebuilt. What the automation does stands in its step or rule; a line here names it and says why.}

- **Kept although odd:** {what looks wrong and stays on purpose} (D{n})
- **Different:** {what the new automation does otherwise} (D{n})
- **Not rebuilt:** {what is left out} (D{n})

{A process genome, a row for each known mistake of the source, in place of a line above:}

| Defect | Component step | Rebuild follows |
|---|---|---|
| {the mistake in a few words} | {component #} Step {N} | {what the source evidently meant / what it does / the user's ruling}: {what the rebuild does} (D{n}) |

## Open Decisions

- **D{n}.** {The decision as a question}? ({business outcome}; answered by: {the process owner}; builds now: {what the genome describes}; instead: {the other option}) — step {N}, {step name}
- **D{n}.** {The point as a question}? ({run behaviour}; answered by: {the process owner}; recommended: {the evident intent, in words}; builds now: {the source's behaviour}) — step {N}, {step name}
- **D{n}.** {The reading as a question}? ({reading}; answered by: {whoever knows the process}; reading: {what the genome takes it to be, and why it is inferred}) — step {N}, {step name}
- **D{n}.** {What to supply}? ({material}; answered by: {whoever holds the source}; until answered: {a placeholder, a stop}) — step {N}, {step name}

*Stub: "No open decisions."*

## Decided

| # | Date | Decision | By | Why |
|---|---|---|---|---|
| D{n} | {YYYY-MM-DD} | {a statement; one that replaces another names it} | {role; "the planner" for a technical choice} | {the reason; the change request it came with} |

## Components

| # | Component | Type | Skill | Steps | Notes |
|---|---|---|---|---|---|
| 1 | {name} | {RPA process, library, Flow, BPMN process, agent, API workflow, coded app, …; its template where it has one} | `{uipath-skill}` | {a–b} | {what it takes over from the source; why this skill, where another was near} |

{A process genome, whose steps stand in its components' files:}

| # | Component | Type | Skill | Genome | Summary | Notes |
|---|---|---|---|---|---|---|
| 1 | {name} | {as above} | `{uipath-skill}` | {a markdown link to `{process-slug}-genome/{slug}-genome.md`} | {what it does, in one line} | {as above} |

{Several projects: the diagram of the projects, their triggers and the queues between them; in a process genome under the Process Map.}

## Handoffs

{A process genome only.}

| From | To | Mechanism | Data passed: name, type | Comes back: name, type | Failure behaviour |
|---|---|---|---|---|---|

{Each table, queue or file several projects use: who writes and who reads it, and each field with its type and meaning, where Platform Dependencies does not hold it.}

## Target Applications

| Application | Reached by | Notes |
|---|---|---|
| {the system's own name, never the service that connects to it} | {screens, a connection, an API} | {version and module; read, written or both; UI targets: the environment its pages or targets were seen in} |

## Platform Dependencies

{A table per kind used, with the format guide's columns: Queues, Assets, Credentials, Storage buckets, Connections, Data model objects, Triggers, other services.}

*Stub: "No Orchestrator or Integration Service resources required."*

## Configuration Questions

{A value of the environment (a path, an address, a recipient, the name of a queue or an account) is always asked, and so is a limit, an amount or a count the business sets, with the value given as the default. A new automation that works items one by one asks one constant more: how often a failed item is tried again, and after how many failures in a row the run stops.}

1. {Question}? ({setting | constant}; default: {value})

*Stub: "No open values — no configuration needed."*

## Transactional Shape

{Per flow of items, or the stub: "Not transactional: {reason}."}

### Flow 1 — {unit of work}: {producer} → {consumer}

**Unit of work:** one {item}; reference {field(s) that stay the same when the item comes again}; {volume and cadence}.
**Decided:** {option}, {unit} — {who decided}: {Project} → {Project} (D{n})
**Step groups:** once per run: steps {n}; per item: steps {p–q}; at the end: steps {r}
**Outcomes:** success: {what is recorded}; business exception: {the rules by ID}, {effect}; system exception: retried {n}×, the run stops after {m} consecutive
**Traceability:** {what is recorded per item and where: reference, outcome and reason; the screenshot on a system exception; the summary at the end of a run}

{The option: `A (one robot, no queue)`, `B (one fills a queue, another works it)` or `C (one robot fills and works its own queue)`; only B names its projects. Still undecided, the source's own shape is documented, or the source holds more than these lines (coordination between runs such as a lock, state kept per item, several kinds of item): the tables of the transactional shape guide § Layout.}

## Interface

{Only for a library, a test-case group, an automation others start with arguments, and each component of a process.}

- **Inputs:** {name, type, source}
- **Outputs:** {name, type, consumer}
- **Side effects:** {external state it changes}

## Deployment

- **Packaging and route:** {one package | one solution, its projects | several, and their order; each library and its feed}
- **Entry points:** {what each process starts with, and who or what starts it}
- **Runtime:** {Windows | cross-platform | serverless; attended or unattended; Automation Cloud, or Automation Suite with its version, or a standalone Orchestrator, which the products were chosen for}
- **Kept out of the logs:** {data, or none}

## Source Map

{Extracted genomes only: the contract rows of the extracted genome guide § Source Map, then the step table.}

| Row | Source artifact | Notes |
|---|---|---|
| Source framework | {`UiPath`, or the framework as the migration pack's README spells it} {version} | |
| Source export | {root path} | {what identifies it: database or tenant, date, process count} |

### Steps

| Step | Source objects | Data sets | Captures | Notes |
|---|---|---|---|---|
| {N} | `{Name}` ({id}); … — the primary object first; a UiPath source: `{Folder/Workflow.xaml}` | `{Name}` ({id}), or none | {n} | {callers, callees that are steps of their own, quirks} |
