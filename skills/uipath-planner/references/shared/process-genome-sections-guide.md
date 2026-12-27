# Process Genome Sections Guide

Content rules for what only a genome of several projects has, however it is produced. The stages of the Process Map are for one whose projects have files of their own; in a single file the Workflow holds the steps under a heading per project. The rules every section follows and the sections both levels share: [genome-format-guide.md](genome-format-guide.md).

## Process Map stages (process)

A Process Map stage is one component's work. It names the component that runs it, the component that invoked or started it when another did, and its exit condition. A process a caller invokes or starts as one step of its run is a stage of its own, in the order the caller runs it, so processes a caller runs alike on different subjects (a check per application) are as many stages. A start that picks one of several components doing the same work (one check, started on request) is one stage naming each. A retired component has no stage, nor has a process the rebuild calls but does not build, which stays in its caller's stage. A folded component's work is in the stages of the writer it was folded into.

## Process Map diagrams (process)

One Mermaid component-view diagram (`flowchart TB`), under the Components table, or under `## Process Map` after the numbered stage list where there is one, with no subheading above it. Sequence and order live in the steps, never in the diagram. For example:

```mermaid
flowchart TB
  C1["⏰ [1] {Component}<br/>{what it does, wrapped at about<br/>34 characters}"]
  Q1[("{Queue name}<br/>{what its items are}")]
  C2["🔔 [2] {Component}<br/>{what it does}"]
  C3["[3] {Component}<br/>{what it does}"]
  C1 -->|"{adds items}"| Q1
  Q1 -->|"{takes items}"| C2
  C2 -->|"{call}"| C3
```

- **Nodes:** the automation's own components and its queues only; no people or outside systems, so no lanes. One node per queue, never a grouped node, drawn as a cylinder `[( )]` with no number. Every component node carries its number from the Components table in brackets.
- **Trigger marks** prefix a component node:
  - ⏰ time trigger;
  - 🔔 queue trigger (a component that consumes a queue);
  - ⚡ event or API trigger (a mail, a file, a connector event or a call to its API endpoint starts it);
  - 👤 started by a person (an attended robot, a form, an app).

  A component with no mark is invoked by another component; one with several entry points carries the mark of each triggered one. A trigger is *[Inferred]* when the source holds no schedules. A short legend under the diagram names the marks and the arrows; when the Source Map holds an as-is process map ([extracted-genome-guide.md § Source Map](extracted-genome-guide.md)), a line after the legend points to it.
- **Arrows** point the way the data or work travels; never a double-headed arrow, draw two. Solid: a component adds to a queue (component → queue), takes from or reads a queue (queue → component), or calls another component (caller → callee). Dotted: a handoff between components through a file, a mail or a shared store (a Data Fabric entity, a database table) rather than a queue or a call. A queue inside one component (the stages a decided split realises) is drawn in that component's label — `2 InvoiceProcess<br/>Dispatcher → queue → Performer` — never as a loop from the component back to itself.
- **Layout:** wrap node labels with `<br/>` at about 34 characters per line and edge labels at about 26; never put `<br/>` in a subgraph title (a test project's components may share one subgraph). A Mermaid parse success does not catch clipped text: when a renderer (mermaid-cli) is installed, render the diagram and look at it; otherwise keep to the wrap widths above.

Mermaid cannot render BPMN 2.0 itself; when the customer wants a formal model, add a sidecar `<process-slug>-process.bpmn` authored from the Process Map (the `uipath-maestro-bpmn` skill knows the format) and link it from this section.

## Handoffs (process)

One row per edge between components:

- mechanism, its cell opening with the mechanism's name:
  - queue item;
  - library workflow call, for a library's public workflow run as an activity inside the caller's job;
  - Invoke Process, for a process run inside the caller's job — the caller waits and receives its outputs;
  - start job, for one run as a job of its own — waited for, its outputs returned, or started and left, returning nothing, as the row says;
  - Flow invoke;
  - event;
  - file drop;
  - Action Center task;
  - a shared store one component writes and another reads when asked — a Data Fabric entity, a database table;
- each value passed under the one name and type both sides use, and what comes back;
- what happens when the receiving side fails.

An RPA caller reaches a callee the source runs in the caller's own run and session by a library workflow call or an Invoke Process, never by a start job, which runs in a session of its own, possibly on another machine, away from the applications the caller has open. This table is the data contract; component Interface sections must agree with it, and every name one component reads of what another writes or defines — an entity's field, a choice's value and its name, an event's name, a diagram element's id — is spelled as the writer's genome spells it. When the Transactional Shape's producer and consumer are two phases of one component that form a flow ([transactional-cases-guide.md](transactional-cases-guide.md) rule 12) exchanging items through a store, add one row for that edge too. Such a store: a database work table, a folder, an in-memory work list the job reads once and then works item by item. The row is marked as intra-component and names the stages on each side (the sub-projects a `Decided:` line names): it is the data contract the shape cites. Every flow of the Transactional Shape cites the Handoffs row that carries its items. The table follows the Process Map diagram:

- no rows for people or systems the automation only reads from or acts on (the diagram omits them);
- a human task a component creates (an Action Center task) keeps its row because it carries a data contract;
- one row per queue edge naming the queue(s) by name, never "the queues";
- one row per call and per file or mail handoff between components.

## Deployment (process)

What holds wherever the automation is deployed, in these bullets, each present, each value the source or the description does not settle classed as [genome-questions-guide.md § Open Decisions](genome-questions-guide.md) classes a point:

- **Packaging and route:** one solution; several, each named with its projects and its place in the deploy order, when the automation ships as several (a main solution and one per system it connects to); or independent packages, always when the delivery model blocks Solutions ([platform-availability-guide.md](platform-availability-guide.md)). The buildable projects are named. A library with the feed it is published to and before its consumers, or with its consumers and the route that delivers it to them, apart from the solution's projects, since it is never one of them. With test components, exactly one test project and one Test Manager test set per test component.
- **Entry points:** each process's entry point, in words ("the main workflow", never its file name), and who or what starts it; how each starts is the Triggers table.
- **Runtime:** Windows, cross-platform or serverless, and unattended or attended, as each component's steps need.
- **Kept out of the logs:** the data a run must not log (a source's private activities and the name keywords that mark them), or none.

The environments themselves — tenants and folders, robot accounts, machines, log retention — are not Deployment's: each deployment sets them. What this build has to know of them is in Conditions of the Build, and the platform its products were chosen for with it.
