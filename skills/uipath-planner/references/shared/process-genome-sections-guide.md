# Process Genome Sections Guide

Content rules for the sections only a process genome has, however the genome is produced; a component genome has none of them. The rules every section follows and the sections both levels share: [genome-format-guide.md](genome-format-guide.md).

## Process Map stages (process)

A Process Map stage is one component's work. It names the component that runs it, the component that invoked or started it when another did, and its exit condition. A process a caller invokes or starts as one step of its run is a stage of its own, in the order the caller runs it, so processes a caller runs alike on different subjects (a check per application) are as many stages. A start that picks one of several components doing the same work (one check, started on request) is one stage naming each. A retired component has no stage, nor has a process the rebuild calls but does not build, which stays in its caller's stage. A folded component's work is in the stages of the writer it was folded into.

## Process Map diagrams (process)

Two diagrams follow the numbered stage list under `## Process Map`, with no subheading above them: the process map
(BPMN, one lane per actor: who does what, in order) and the container view (how the components work together: who
starts or calls whom, and the queues, events and tasks between them). When the component level is chosen, each component
genome carries its own context diagram at the end of `## Overview`; one page beside the process genome shows every diagram. What each holds, how
each SVG is drawn and checked, and the exact links: [genome-diagrams-guide.md](genome-diagrams-guide.md). Sequence and
order live in the stage list; the diagrams draw it, they never add to it.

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
- data schema passed;
- what happens when the receiving side fails.

An RPA caller reaches a callee the source runs in the caller's own run and session by a library workflow call or an Invoke Process, never by a start job, which runs in a session of its own, possibly on another machine, away from the applications the caller has open. This table is the data contract; component Interface sections must agree with it, and every name one component reads of what another writes or defines — an entity's field, a choice's value and its name, an event's name, a diagram element's id — is spelled as the writer's genome spells it. When the Transactional Shape's producer and consumer are two phases of one component that form a flow ([transactional-shape-guide.md](transactional-shape-guide.md) rule 12) exchanging items through a store, add one row for that edge too. Such a store: a database work table, a folder, an in-memory work list the job reads once and then works item by item. The row is marked as intra-component and names the stages on each side (the sub-projects a `Decided:` line names): it is the data contract the shape cites. Every flow of the Transactional Shape cites the Handoffs row that carries its items. The table follows the Process Map diagram:

- no rows for people or systems the automation only reads from or acts on (the diagram omits them);
- a human task a component creates (an Action Center task) keeps its row because it carries a data contract;
- one row per queue edge naming the queue(s) by name, never "the queues";
- one row per call and per file or mail handoff between components.

## Deployment (process)

What holds wherever the automation is deployed, in these bullets, each present, each value the source or the description does not settle classed as [genome-questions-guide.md § Open Decisions](genome-questions-guide.md) classes a point:

- **Packaging and route:** one solution; several, each named with its projects and its place in the deploy order, when the automation ships as several (a main solution and one per system it connects to); or independent packages, always when the delivery model blocks Solutions ([platform-availability-guide.md](platform-availability-guide.md)). The buildable projects are named. A library with the feed it is published to and before its consumers, or with its consumers and the route that delivers it to them, apart from the solution's projects, since it is never one of them. With test components, exactly one test project and one Test Manager test set per test component.
- **Entry points:** each process's entry point, and who or what starts it; how each starts is the Triggers table.
- **Runtime:** Windows, cross-platform or serverless, and unattended or attended, as each component's steps need.
- **Kept out of the logs:** the data a run must not log (a source's private activities and the name keywords that mark them), or none.

The environments themselves — the platform, tenants and folders, robot accounts, machines and their Robot versions, log retention — are not the genome's: each deployment sets them, and the build asks what it needs and hands the rest over in its open items.
