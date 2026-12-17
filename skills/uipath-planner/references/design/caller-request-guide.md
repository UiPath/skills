# Caller Request Guide — `design` run for a calling skill

Read this when the request carries a `planner-design-request: v1` block. Another skill has already held the business conversation (a business-analysis skill that wrote the PDD) and settled with the user what the block states. Take those answers as given, run `design` with the changes below, and end with one result block. Ask the user nothing the block answers, and expose none of this skill's guides, phases or templates in what you show them.

A build skill that hands over a request with no SDD to build from is a different case: [sdd-writing-guide.md](sdd-writing-guide.md) § Design Handed Over by a Build Skill.

## The Request

Read the block one `key: value` per line:

```text
planner-design-request: v1
source: <PDD_PATH>
current-genome: <GENOME_PATH>
facts: <PATH>, <PATH>
output: <SDD_PATH>
product: <PRODUCT>
execution: <interactive | autonomous>
language: <LANGUAGE>
audience: business
open-item-marker: <LITERAL_PREFIX>
existing-output: replace
stop-after: sdd
traceability: required
frames: <FRAMES_FOLDER>
diagram: <DIAGRAM_FILE>
client-template: <TEMPLATE_DOCX_PATH>
client-output: <CLIENT_DOCX_PATH>
revise: <SECTION_HEADING> — <CHANGE>
```

| Key | Required | What to do with it |
|---|---|---|
| `source` | yes | Read it as the PDD or process source in Phase 1 Step 3. |
| `current-genome` | no | The genome of the automation the design changes, as it runs today: never a fact, since the owner never confirmed it. Read its Overview, Build With, Components, and the steps and rules the source's changes touch, not the whole genome. The SDD changes that build: every project, name, queue, asset and library the change does not touch stays as the genome names it. Without `stop-after: sdd`, the genome step writes the change genome beside the SDD from that genome, as [edit-guide.md](../edit/edit-guide.md)'s "Apply an approved change" writes one, never `author`; the genome named stays as it is. |
| `output` | yes | Write the SDD here. Solution scope: write the overview here and each per-project SDD beside it as `<PROJECT_NAME_KEBAB>-sdd.md`. |
| `facts` | no | Comma-separated files or folders of facts the user confirmed. Read them after the source and rank them as "what the user said" in Verb Rule 11, above the source document and every default. Never ask what they answer. A UiPath product or mechanism a fact or the source names for a step (an extraction product, a task's buttons, a retry count) is the caller's proposal for a need, never a platform fact. Keep the need, place the step through Level 1 and per-task placement like any other, and record a different placement in Decisions Made. |
| `product` | no | The product the user chose: `case`, `bpmn`, `flow`, `rpa`, `agent`, `coded-app`, `api-workflow`. Treat it as a product the user named (Verb Rule 12). `automation-task` names no product: the scope is one bounded task, so select the product at Level 1 as usual. |
| `execution` | no | The execution mode the user chose: `interactive` → stop once, for the Phase 2 Step 5 review; `autonomous` → no review stop, the picks go to Decisions Made and only a hard blocker stops the run. Missing → ask it once, as the Step 1 question, in the audience's terms. Record it as `Execution autonomy` in the handoff. |
| `language` | no | Write the SDD's prose in it and skip the Phase 1 Step 3 language question. Keep headings, section numbers, identifiers (`BR-01`, `E1`) and handoff fields in English: build skills parse them verbatim. |
| `audience` | no | `business` → word every question, the review and the result's prose in the user's business terms: no verb, guide, file path, template, `[SME REVIEW]`, `[DEFAULT]`, genome or handoff field names. Default `technical`. |
| `open-item-marker` | no | The literal prefix the source uses for an open item (`==TBD:`). Turn each occurrence into one `[SME REVIEW]` item and put the source's reason after the closing bracket (`[SME REVIEW] retention period not confirmed`). Never copy the source's marker into the SDD. This is the one exception to Critical Rule 6's byte-for-byte carry-over: the gap is kept, only its vocabulary changes. |
| `existing-output` | no | `replace` → regenerate without the sdd-writing-guide.md Step 1 collision question; the user already chose to. Without it, ask that question as usual. |
| `stop-after` | no | `sdd` → end the run at the result: no genome, no build, no Step 5 turn boundary, no genome progress task. Without it, § Chaining in [SKILL.md](../../SKILL.md) applies. |
| `traceability` | no | `required` → fill the two optional subsections of §2 Design Decisions. `### Alternatives Considered`: every solution alternative `facts` records, with its stable ID, fit, risks, tradeoffs and status; a rejected one keeps its rejection reason. `### Requirements Traceability`: one row per requirement or business rule — its stable ID linked to the exact source heading it comes from, the source section, then the technical decision, interface or data contract, NFR and acceptance criterion it leads to, and any open gap. Cite IDs and links exactly as the source gives them; never invent an ID, and write a missing link as an open gap. |
| `frames` | no | The folder holding the source's screen frames. Every UI step a robot drives gets its frame beside the step's specification, where the SDD specifies that step (RPA: its `#### Step` block under Step Details; a BPMN or Case design: the RPA process it invokes). Layout: a bold step line, the specification as bullets, then the frame at full width, no caption. Reuse the image reference the source already embeds for that screen, unchanged, so it resolves from the SDD's own folder; embed the `annotated/` copy whenever one exists beside a frame; never re-annotate. No frame for a screen → a `[SME REVIEW]` screenshot item. API, agent and orchestration steps get no frames. |
| `diagram` | no | A file whose fenced ```mermaid block is the agreed process map. Use that block verbatim as the SDD's process map (the diagram of §3 Solution Flow) instead of drawing one; every other diagram is yours to draw. |
<!--skill-flavor:client-document-row:start-->
| `client-template`, `client-output` | no, together | Once the SDD is finished, produce the client Word document: [asdd-crosswalk-guide.md](asdd-crosswalk-guide.md) from its step 2, with this template, written to `client-output`. Never ask for the template. |
<!--skill-flavor:client-document-row:end-->
| `revise` | no | Change one section of the existing `output` SDD: skip Phases 1 and 2, apply the change to that section only, run sdd-writing-guide.md Step 4 items 8–10, then write the result. Without `stop-after: sdd`, a genome the SDD's `Genome` row names on disk is then updated and checked (sdd-writing-guide.md § Keeping the Genome Current). A change that moves a process fact belongs in the source, and the request then comes without `revise`. |

Ignore a key you do not know. A missing required key, an unreadable `source`, or a `revise` with no `output` on disk → write the result with `status: failed` and the reason, and nothing else.

## The Run

The user is present in this session: ask in the host's own question tool, and do any subagent work inline. Change these steps and nothing else:

1. **Phase 1 Step 1.** Take the execution mode from `execution`; ask it only when the key is missing. Ask the delivery model only when its skip rule cannot resolve it from `source` and `facts`.
2. **Phase 1 Step 10.** Present the scope recommendation only when no `product` was given and the choice is genuinely ambiguous (product-selection-guide.md); otherwise take the recommendation and record it in Decisions Made.
3. **Phase 2 Step 5 — the one review, interactive only.** `interactive`: present the architecture review and wait for approval, in the shape of the product guide's § Design Review when it has one; it is the run's only checkpoint. `autonomous`: present nothing and wait for nothing.
4. **Phase 3 Step 3.** Ask nothing. Keep every item's default and class in the Action Required section; a `blocking` item keeps `Status: draft` — name it in the result, where the user's answer comes back through a later request.
5. **Decisions Made.** Always write the block (sdd-writing-guide.md Step 4 item 3): the decisions you took without a question must stay scannable.
6. **End.** Write the result below. With `stop-after: sdd`, end the run there, in the same turn; otherwise § Chaining applies.

Still ask the Agent / Coded App gap question (Phase 1 Step 9): never fill a product gap silently.

## The Result

Make your last message one fenced block, after any prose the audience needs:

```text
planner-design-result: v1
status: ready | draft | failed
complete: yes | no
documents: <PRIMARY_SDD_PATH>, <PER_PROJECT_SDD_PATH>, ...
blocking: <ITEM>; <ITEM> | none
build-needs: <ITEM>; <ITEM> | none
client-document: <CLIENT_DOCX_PATH> | none | unavailable — <REASON>
reason: <WHY_IT_FAILED>
```

- Write `complete: yes` only when `Template validation: passed` — every required section is present. A `draft` can be complete: it waits on `blocking`.
- List the overview first in `documents`; a single-product SDD has one path.
- Word `blocking` and `build-needs` in the audience's terms.
- `build-needs` lists what the build must look up or create before it can finish: the open items that name a prerequisite of the build (in a Case design, the high review items), one entry per item, never one per `<UNRESOLVED>` cell. `status: ready` with `blocking: none` says the design is settled, never that the build needs nothing.
- Write `reason` only with `status: failed`.

## SDD Signals a Caller's Host May Read

Write these into every SDD, and change them only with a version bump — the calling skill's host reads them to register the SDD:

| Signal | Meaning |
|---|---|
| `<!-- planner-handoff:v1 -->` and `## Planner Handoff` | The file is a planner SDD. |
| `\| **Template validation** \| pending \|` | The run did not finish; the file must not be presented as a finished design. |
| `\| **Status** \| draft \|` | Blocking review items are open. |
| `<!-- planner-sdd-body:v1 -->` | Every H2 above this line is front matter — history, handoff, table of contents; the body starts below it. |
