# Genome diagrams guide

A process genome carries two diagrams, and each of its component genomes one when the component level is chosen. Every diagram is an SVG with its own
title and legend, dark, that zooms and pans and (except the process map) highlights a box's or an arrow's connections
on click. One HTML page beside the process genome shows them all.

| Diagram | Files, in the genome folder | Linked from |
|---|---|---|
| Process map: who does what, in order, one lane per actor | `resources/process/<prefix>-process-map.bpmn` and `.svg` | the process genome, `## Process Map`, under the stage list |
| Container view: how the components work together | `resources/process/<prefix>-containers.svg` | the process genome, under the process map |
| Component context: who and what one component talks to | `resources/<slug>/<slug>-context.svg` | that component genome, end of `## Overview` |
| The diagrams page | `<prefix>-diagrams.html`, beside the process genome | the process genome, under the container view |
| The zoom, pan and highlight code every diagram loads | `resources/diagram-interact.js` | every diagram's SVG |

`<prefix>` is the process genome's file name without `-genome.md` (`invoice-processing-genome.md` → `invoice-processing`);
`<slug>` the component genome's (`validation-agent-coded-genome.md` → `validation-agent-coded`). The genome folder is
the folder named like the process genome without `.md`. Nothing else goes in it: any code written to compute positions
or to check a drawing stays outside it.

Draw from the genome; never add a step, a link or a resource it does not state. When a fact is missing, leave it out.
Write the diagrams last, once the genome text is final, and draw them again whenever an edit changes what they show.

**Which diagrams.** A process genome always carries the process level: the process map, the container view and the
diagrams page. The component level, a context diagram per component genome, is drawn only when it is chosen: by the
extraction's Diagrams answer, or when the user asks for it on an authored genome. An edit draws again the diagrams the
genome already has. A component genome with no process genome carries none.

## What each diagram holds

### Shared by every diagram

- **Trigger marks** before a component's number: `⏰` time · `🔔` queue · `⚡` event or API call · `👤` started by a
  person (an app, a form, a task). No mark: started or called by another component. A component's marks come from its
  genome's triggers and the process genome's Deployment; a component with several entry points carries the mark of each,
  and a mark whose trigger the source does not hold (no schedule) is followed by `(inferred)`.
- **Types**, short: agent, function, web app, action app, coded app, library, model, BPMN process, RPA process, flow,
  case plan, API workflow. Component names in full, as the Components table writes them: `[15] validation-agent-coded · agent`.
- **Labels** are plain descriptions for someone who has not read the genome (`reads the team split to pick the
  processor`): no step numbers, no field lists, no internal ids unless the reader needs the name (a bucket, an entity,
  a queue). At most 3 lines of about 30 characters.
- **Never drawn**: assets, credentials and secrets (configuration, listed in Platform Dependencies).

### Process map

Sources: the process genome's `## Actors and Systems`, `## Process Map` (stages), `## Components`, `## Handoffs`.

- One pool (a `participant` of a `collaboration`), named with the process name; one lane per actor that does a step
  (people, outside systems that act) plus one for the automation, named `<Process name> automation`. An actor that only
  receives something (a mail, a report) gets no lane: the step that sends it says so.
- A step is a task in its actor's lane: `userTask` for a person's step, `serviceTask` for the automation's. Its name:
  `<stage> · <what happens>`, then on a second line (`&#10;`) the component that does it, `[n] <name>`, or for a person
  working in an app `in [n] <app>`. A task holds 3 lines of about 20 characters: shorten the component's name there
  if needed. The stage is the number of the process genome's `## Process Map` stage; one task per stage per actor,
  unless the stage really has two steps.
- Decisions are `exclusiveGateway`s, named as a question, each outgoing flow named by its outcome. A step that can
  fail carries a `boundaryEvent` (`attachedToRef` the task) with an `errorEventDefinition`, flowing to where the
  failure goes. A start event per way in (a schedule: `timerEventDefinition`; an event or a call:
  `messageEventDefinition`; a person: plain), an end event per outcome (`messageEventDefinition` when it sends
  something back).
- The `.bpmn` is complete BPMN 2.0 with diagram interchange: a `bpmndi:BPMNDiagram` with a `BPMNShape` and
  `dc:Bounds` for the pool, each lane and each node (and a `BPMNLabel` for each named event and gateway), and a
  `BPMNEdge` with its `di:waypoint`s (and a `BPMNLabel` for each named flow) for each flow. The SVG draws exactly
  those positions. The file stays plain BPMN (`isExecutable="false"`): it documents the process, it is not run.

### Container view

How the genome's components work together, and only that.

- One box per component, never grouped by stage or functionality. The only shared box is a set of alternatives behind
  one binding (`Source-system package, one bound`, then one package per line).
- Each queue its own box (a store: `Queue`, its name, what it holds), between the component that adds items and the
  one they start.
- No people, platform services, Data Fabric or outside systems: the component diagrams carry those. An event hand-off
  through a record is an arrow between the two components, labelled with the record (`a new Documents row starts an
  instance`).
- Libraries in a row under the columns, headed `Libraries`, each saying who uses it (`used by [2] [3]`), with no arrows.
- Arrows: who starts or calls whom (solid); a hand-off by event, queue or task (dashed: adds items to a queue, a new
  record or mail starts an instance, a completed task resumes the agent), and a hand-off through a file, a mail or a
  shared record one component writes and another reads (dashed, labelled with what passes); a queue read without
  taking items (dotted).
  Labels at the box they enter. Columns in flow order, no column headers. Title `<Process name> — container view`.

### Component context

Sources, in the component genome: the first paragraph of `## Overview`, `## Target Applications`,
`## Platform Dependencies`, `## Interface`, `## Triggers`; when needed, the rows naming the component in the process
genome's `## Handoffs` and `## Components`.

Columns, left to right, only those needed, each with its header:

| Header | Holds |
|---|---|
| `Starts it`, `Starts or resumes it` (someone answers a task it waits on), or `Used by` (a library, a model, a component another component calls and waits on) | the people, components, events and outside callers that start, open, call or resume it |
| `This component` | the component, alone |
| `What it calls` | components of this genome it runs, calls or starts, libraries included |
| `UiPath platform resources` | the platform resources it uses, by name |
| `Outside this genome` | outside systems and parties it reaches, and the applications on the robot it works |

Boxes:

- **This component**: `[n] <name> · <type>`, then a one-line purpose, `in: …`, `out: …` (drop what does not apply).
  A library has no in or out: two or three short lines say what it holds.
- **Another component**: `[n] <name> · <type>` and one line of what it does here. Every component its own box with
  its own arrow; only alternatives behind one binding share a box, whose first line names the role. When a call goes
  through a library, the library is its own box under `What it calls`, and the arrow on to the system it reaches says
  `through [n] <library>`.
- **Person**: an actor of the process genome.
- **Platform resources**, named. Data Fabric: one box, `Data Fabric`, then one line per entity, `<Entity> · read`,
  `· write` or `· read, write`. Storage buckets: one box, `Storage bucket` or `Storage buckets`, one line per bucket,
  `<name>: <what it holds>`. Each queue its own box, `Queue <name>`, then what it holds. The rest (an Action Center
  app, Maestro, an Orchestrator process or trigger, an IXP deployment, the LLM Gateway, a connection with no outside
  system behind it) one box each.
- **Outside system or party**: one box per system, second line its role.

Every box has at least one arrow; nothing is drawn without one. Arrows run from whoever starts the interaction
(caller, reader, writer, trigger) to the other side; never two-headed; one per pair, several reasons sharing its label;
solid, or dashed for a hand-off by event or task. Title: `[n] <component name>`, nothing after it. Notes: at most two
short lines the boxes and arrows cannot carry.

## How every SVG is built

You compute the positions and write the SVG; any code you write for it is throwaway and stays outside the genome
folder.

### Every SVG

- `<svg xmlns="http://www.w3.org/2000/svg" width="W" height="H" viewBox="0 0 W H" font-family="Segoe UI, Helvetica, Arial, sans-serif">`,
  then a background `<rect>` covering the whole canvas, `fill="#0d1117"`. Well-formed XML: every tag closed, every
  attribute once, `&`, `<`, `>` and `"` escaped in text and values.
- Title at the top left: `<text x="40" y="38" font-size="20" font-weight="600" fill="#e6edf3">`.
- A legend at the bottom, under a thin rule (`stroke="#30363d"`): the word `Legend` (12 px, weight 600, `#e6edf3`),
  one small sample of each kind of box used with its name, one line per arrow style used (a 40 px sample arrow and
  what it means), then the notes, 12 px, `#c9d1d9`.
- Last, just before `</svg>`, `<script href="../diagram-interact.js"/>`. Write that file once per genome, as
  `resources/diagram-interact.js`, with the content of
  [diagram-interact-template.txt](../../assets/templates/diagram-interact-template.txt) unchanged. It gives every SVG
  zoom, pan and click-to-highlight, finding boxes and arrows by the attributes below; the process map's `<svg>` carries
  `data-highlight="false"`, for zoom and pan only. An SVG opened away from its genome folder still draws, without them.

### Box-and-arrow diagrams (the container view, the component diagrams)

Columns left to right, a header over each (14 px, weight 600, `#c9d1d9`, centred, a thin rule under it) when the
diagram has headers. Boxes in a column stacked at least 34 px apart; columns at least 80 px apart, more when arrow
labels need the room. Arrows orthogonal (horizontal and vertical runs only), from a box's side to another box's side.

| Box | Fill | Stroke |
|---|---|---|
| a component of this genome (the container view's boxes; a component diagram's own component) | `#0d2a52` | `#58a6ff`, 1.5 (a component diagram's own component: 3) |
| another component of this genome | `#161b22` | `#58a6ff`, 1.5 |
| person | `#3d1f33` | `#f778ba`, 1.5, corners `rx="18"` |
| outside this genome | `#161b22` | `#8b949e`, 1.5, `stroke-dasharray="5,4"` |
| UiPath platform service | `#21262d` | `#8b949e`, 1.5 |
| UiPath platform store (Data Fabric, buckets, queues) | `#21262d` | `#8b949e`, 1.5, drawn as a cylinder |

- A box is a `<rect rx="9">` (person `rx="18"`), wide enough for its longest line (about 7.2 px per character at
  13 px, plus 34), 17 px per line plus 22 high, taller when more arrows meet its side than that height spaces 26 px
  apart. Text centred: the first line 13 px weight 600 `#e6edf3`, the others 12 px `#c9d1d9`.
- A cylinder: `<path d="M x,y+7 a w/2,7 0 0 1 w,0 v h-14 a w/2,7 0 0 1 -w,0 z"/>` plus its top rim
  `<path d="M x,y+7 a w/2,7 0 0 0 w,0" fill="none"/>`, its text 7 px lower.
- Each box is a group `<g data-node="<id>">` holding its shape first, then its text.
- Each arrow is a group `<g data-edge="<n>" data-from="<from id>" data-to="<to id>">` holding the path first:
  `<path d="M x,y L x,y …" fill="none" stroke="#8b949e" stroke-width="1.3" marker-end="url(#arrow)"/>` (absolute
  `M` and `L` only), dashed `stroke-dasharray="7,5"`, dotted `stroke-dasharray="2,4"`. One `<defs>` holds
  `<marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="#8b949e"/></marker>`.
- An arrow's label is a second group with the same three attributes, holding first a background
  `<rect … fill="#0d1117" fill-opacity="0.92"/>` sized to the text, then the text (11 px, `#c9d1d9`, one `<text>` per
  line, 14 px apart), next to the arrow's start (component diagrams) or the box it enters (the container view).
- The container view's libraries sit in a row under the columns, headed `Libraries`.

### The process map

- Horizontal lanes stacked top to bottom, the pool's name in a 30 px band on the left, each lane's name in a 30 px band
  inside the lane, both rotated -90°. Pool fill `#161b22`, lines `#c9d1d9` 1.5.
- Steps flow left to right, one column per step in flow order, the main path on each lane's first row; tasks 140 × 80
  (`rx="10"`, fill `#161b22`, stroke `#c9d1d9` 2) with a person icon (user task) or a gear icon (service task) top left
  and the name centred (12 px `#e6edf3`); events circles of radius 18 (end: stroke 4; boundary: a second inner circle,
  sitting on the task's lower edge, clear of its text; a message, timer or error icon inside when the event has one);
  gateways 50 × 50 diamonds, their name below and to the left, clear of every flow. Flows orthogonal, `#c9d1d9` 1.5, a
  filled arrowhead; a flow's name at its start.
- The legend: start, end, a person's step, the automation's step, decision, the step fails, then (and timer and
  message when used); and the lines `Each lane is an actor: who does the step. 1 · = stage 1 of the Process Map;
  [n] = component n of the Components table; in [n] = the person works in component n.` and `A label on an arrow out
  of a decision is the outcome that takes that path.`

### Check every drawing

Before linking a diagram, check its SVG with code (and the process map's `.bpmn` with it):

- it parses as XML, and the `.bpmn` has diagram interchange for every node and flow;
- no arrow crosses a box that is not one of its ends;
- no two arrows share a stretch of line (two flows that join into, or fork out of, the same box may share 24 px at it);
- no label covers a box, another label or an arrow;
- arrows cross each other as little as possible: count the crossings, and move boxes within their columns until no
  order gives fewer;
- every box has an arrow, except in the container view the libraries and a component that hands nothing to another
  (a health check, a diagnostic), and every text fits its box.

Fix what the check finds, then look at each diagram once as a reader would.

## The diagrams page (`<prefix>-diagrams.html`)

Copy [diagrams-page-template.html](../../assets/templates/diagrams-page-template.html) beside the process genome as
`<prefix>-diagrams.html` and fill its three slots:

- `{{NAME}}`: the process name.
- `{{NAV}}`: `<h2>Process</h2>`, an entry for the process map and one for the container view; when the component level
  is chosen, then `<h2>Components</h2>` and one entry per component in the Components table's order. An entry:
  `<a href="#d1"><span>Process map</span></a>`; a component's adds its type: `<a href="#d3"><span>[1] invoice-shared</span><em>library</em></a>`.
- `{{FIGURES}}`: one figure per entry, same id, the SVG's path relative to the page:
  `<figure id="d3"><figcaption><span>[1] invoice-shared</span><em>library</em><a href="invoice-processing-genome/resources/invoice-shared/invoice-shared-context.svg" target="_blank">open full size</a></figcaption><object data="invoice-processing-genome/resources/invoice-shared/invoice-shared-context.svg" type="image/svg+xml"></object></figure>`
  (the process map's and the container view's figures carry no `<em>`).

Every name, type and label written into the slots is HTML-escaped (`&`, `<`, `>`, `"`, `'`), and every `href` and
`data` path is built from the genome's own file names alone, relative to the page.

## Links in the genomes

In the process genome's `## Process Map`, under the stage list, exactly:

```
The process map: who does what, in order, one lane per actor. Open it in a browser to zoom (scroll) and pan (drag).

[![<Process name> process map](<prefix>-genome/resources/process/<prefix>-process-map.svg)](<prefix>-genome/resources/process/<prefix>-process-map.svg)

The container view: how the components work together, who starts or calls whom, and the queues, events and tasks between them.

[![<Process name> container view](<prefix>-genome/resources/process/<prefix>-containers.svg)](<prefix>-genome/resources/process/<prefix>-containers.svg)

Every diagram of this genome is in [<prefix>-diagrams.html](<prefix>-diagrams.html): open it in a browser and click a box or an arrow to highlight its connections.
```

At the end of each component genome's `## Overview`, exactly:

```
Who and what this component talks to. Open it in a browser to explore it (scroll zooms, drag pans; click a box or an arrow to highlight its connections).

[![<slug> context](resources/<slug>/<slug>-context.svg)](resources/<slug>/<slug>-context.svg)
```
