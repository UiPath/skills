# Preview: Decision Capture (Guided Decision Experience)

This guidance is in preview. It applies only when the request asks for decision capture or describes a reviewer confirming or correcting a proposal (see the toggle below). A request to build an ordinary Coded Action App, QuickForm or validation task, with no mention of capturing decisions, reviewing a proposal or reasons, is built on the normal path and gets none of the fields, outputs or layout in this guide.

Read this before designing any Coded Action App, QuickForm or document-validation task where a reviewer confirms or corrects something a process proposed. It decides whether the guided decision experience is on (see "Decide the toggle from what the developer wants") and, when it is, what to build.

The experience is an **opt-in toggle on a task the author already needs**. Off: an ordinary form. On, the skill:

1. **Adds one `reasoning` field** to the task schema, beside the author's own, the way any task field is added.
2. **Switches the UI to one light layout** for the surface: the decision, the reasons the reviewer rates, the fields they correct, nothing pre-selected, an optional rationale and tags, and a quiet record of the rest.

The author's own fields keep their names, types and directions. Downstream steps read them as `$vars.<nodeId>.output.<fieldId>`, so renaming one breaks the flow.

Nothing in the app builds the Decision. When the task completes, the backend turns the task data into a Decision and persists it. The toggle only shapes what the task data contains.

Lifecycle commands (scaffold, `uip codedapp pack`, `publish -t Action`, `deploy --folder-key`) come from the `uipath-coded-apps` skill. Read its `references/create-action-app.md` and `references/pack-publish-deploy.md` before running them. Its Critical Rules still apply, especially: never call `sdk.initialize()` in an action app.

## The reasoning object

Every task records one decision and why the person made it, in one `reasoning` object. A simple validation or approval is also a decision. A payer fax reviewer sees the model's APPROVED, reads page 2, picks DENIED and fixes a mistyped authorization number. The task writes:

```json
"reasoning": {
  "decision": {
    "field": "PADetermination",
    "proposed": "APPROVED",
    "final": "DENIED",
    "proposedBy": "Fax extraction model v3",
    "rationale": "Page 2 of the letter says denied",
    "tags": ["Letter misread"],
    "guidance": {
      "nextTime": "Check page 2 for denials",
      "whatWouldChangeTheDecision": "A signed approval from the payer"
    }
  },
  "reasons": [
    { "text": "The letter carries an authorization number", "supports": "APPROVED",
      "evidence": ["AuthorizationNumber"], "criticality": "low" },
    { "text": "Payer confirmed the denial by phone", "criticality": "high", "custom": true }
  ],
  "fields": {
    "AuthorizationNumber": {
      "proposed": "PA-SMP-48213", "final": "PA-SMP-48231",
      "rationale": "Digits swapped on extraction", "tags": ["Letter misread"]
    }
  }
}
```

| Part | Meaning |
|---|---|
| `decision` | The one decision the task exists for. `field` is `outcome` or the id of the field that holds the decision. `proposed` and `proposedBy` say what was suggested and by whom. `final` is what the person chose and is the only required value |
| `decision.rationale` | Why, in the person's words |
| `decision.tags` | What led to the decision, picked from the options the process sets |
| `decision.guidance` | `nextTime`: what to do next time. `whatWouldChangeTheDecision`: what would change the decision |
| `reasons` | The reasons the process offered, each with the criticality the person gave it: `high`, `medium` or `low`. `id` is set at design time, `supports` is the value the reason argues for and `evidence` the fields that back it. A reason the person adds carries `custom: true` |
| `fields` | Other fields the person overwrote, keyed by field id, each with `proposed` and `final`, and an optional `rationale` and `tags` |

[`reasoning-model.schema.json`](reasoning-model.schema.json) is the object's contract, a byte copy of Autopilot's. Everything except `decision.final` is optional; write a part only when there is one. Values are generically typed, so `proposed` and `final` hold whatever the field holds (a string, a number, an object or an array). Updated reasoning reaches the next person as an improvement, outside this object.

## Principles this guide enforces

Decision capture follows 11 Human Context Capture patterns. Every app this guide generates must satisfy the rule in the second column through the UI element in the third. A pattern marked "not yet" has no UI in this guide: do not invent one, and do not add a field for it.

| # | Pattern | Rule the generated app satisfies | UI element it requires | Status |
|---|---|---|---|---|
| 1 | Decompose the decision | The proposal's reasoning is broken into reasons the reviewer rates, never one outcome field. | The widget's reasons, each with a criticality: High, Medium, Low. | Implemented |
| 2 | Capture in the flow | Everything is captured on the task surface while the reviewer decides, never in a follow-up form or survey. | Reasons, rationale, tags, Add a reason and Next time sit on the task, and nothing is asked after Complete. | Implemented. Marking evidence as notes: not yet |
| 3 | Propose, then let people react | The reviewer reacts to a pre-filled proposal, and the decision is never pre-selected. | Every part pre-filled, the proposed value marked "Recommended" with none selected, and "Proposed: <old>" on a changed field. | Implemented |
| 4 | Make overriding as cheap as accepting | Correcting a part costs at most one tap more than keeping it, and an override carries optional tags. | The criticality menu, and the field's tags once its value changes. | Implemented |
| 5 | Ask for confidence, not just direction | The reviewer can mark a decision a close call. | A close-call control on the decision. | Not yet |
| 6 | Leave room for the unmodeled | The reviewer can add a reason the process did not propose. | The widget's add-a-reason form; the reason is written with `custom: true`. | Implemented |
| 7 | Ask for counterfactuals | The reviewer states what should happen next time and what would change the decision. | Next time, written to `decision.guidance.nextTime`, and the block's What would change it prompt, written to `decision.guidance.whatWouldChangeTheDecision`. | Implemented |
| 8 | Preserve edits | The record says who said what for every part: process draft or reviewer edit. | `proposed` and `final` on the decision and each overwritten field, `custom: true` on a reviewer's reason, and the `record` rows. | Implemented |
| 9 | Scale depth to stakes | The default stays light and the app asks for more only when stakes are high. | A stakes-driven extra step. | Not yet |
| 10 | Let vocabulary evolve from use | Tags start small and keep an escape hatch whose text can be counted. | The tag options plus Other. Promoting recurring Other text into tags: not yet. | Implemented. Promotion: not yet |
| 11 | Be transparent about how it's used | The reviewer is told what the captured data feeds and what it never feeds. | A usage line on the task. | Not yet |

Each pattern also yields interaction signals (what the reviewer's use of the controls reveals). The app does not build those by hand: see "Intrinsic signals".

## Layers

Each layer owns one contract.

| Layer | Lives in | The one contract it owns |
|---|---|---|
| Skill | This guide | Generated apps follow the principles above, write the `reasoning` object and attach the intrinsic signals script |
| Widgets | `@uipath/ui-widgets-decisions-and-reasons`, built as `uipath-coded-apps` `references/widgets/decisions-and-reasons.md` says | The review controls and the `ReviewPayload` the app maps into `reasoning` |
| Intrinsic signals | `@uipath/intrinsic-signals` | `attachIntrinsicSignals(root, options)` returns a handle with `snapshot()`, `clear()` and `detach()` |
| Persistence | Action Center Service spans and llm-observability `SpanDecisionBuilder` | The completed task's `reasoning` and `intrinsicSignals` keys go to the Decision's own properties, never to a Data field |
| Read | Decisions API, TypeScript SDK Decisions service, `uip traces decisions` | `DecisionResp` |

## Decide the toggle from what the developer wants

Never open with a yes/no question. Read the request and set the toggle yourself:

| Signal in the request | Toggle |
|---|---|
| Asks to capture or record a decision, or names the Decision Ledger | On |
| An agent, automation or model proposes a value, label, route or verdict that a reviewer confirms or corrects | On |
| The reviewer picks between named resolutions backed by reasons (approve/deny, triage, route, accept/reject) | On |
| The request does not mention capturing decisions, reviewing a proposal or reasons, or the reviewer only enters data nothing proposed, or only acknowledges (sign a form, upload a file) | Off |

When the toggle is on and the user did not ask for it by name, say in one line what you turned on and why, then proceed without waiting. When it is off but a proposal is close to the surface, mention it once in the final report as a one-line option.

## Build from a genome Decision Capture block

A genome step's `**Decision Capture:**` block, carried from the PDD's How the decision is captured part, turns the toggle on and sets the app field by field. The `<!-- decision-capture:v1 -->` line marks it. Its tables are the reasoning object's design-time options, written in the business's language: the schema's `x-labels` maps each language's criticality words and line labels to the object's ids. Never drop a field the block gives, rename an outcome, a value or a reason, or turn on a control the block leaves off, except one the widget always shows (Controls row).

The order, on every host:

1. The host skill builds the node.
2. This skill builds the step's task app from the block, through `uipath-coded-apps`.
3. Hand the app's name back to the host skill, which names it the way it names an app that is not yet published. A Case task's app takes the title its `**HITL Implementation:**` already gives it. The app is published with the rest of the build on the user's deploy answer, never mid-build.
4. A host that left the app unresolved fills it in once the deploy publishes the app, and the deploy republishes that host. On Not now, the open items name it.

A Coded Action App built from a block uses the decisions-and-reasons widget (`@uipath/ui-widgets-decisions-and-reasons`), as `uipath-coded-apps` builds it; never rebuild its controls. It maps the widget's `ReviewPayload` into `reasoning` and completes the task, and Action Center writes the Decision, as that skill says.

| Block line or table | `reasoning` | What the app does |
|---|---|---|
| Level | | Reasoning capture: the full layout for the surface. Light capture: the fields the reviewer corrects, and a reason only on an exception |
| Surface | | The surface, as "Pick the surface" builds it |
| Reviewer | | The task's assignee |
| `Decision: <the outcome or a field>. Proposed by: <name>` | `decision.field`, `decision.proposedBy` | `field` is `outcome`, or the id of the field the line names. "Proposed by <name>" on the context |
| Context | | The context facts, in the block's order |
| Outcome, Recommended when | `decision.proposed`, `decision.final` | One option per row, the proposed one marked Recommended, none selected. When the decision is a field, the rows are that field's values. The person's pick is `final` |
| `Tags they can pick: a · b · Other` | `decision.tags` | The decision's tag options, in the line's order |
| Reason, Argues for, Criticality, Backed by | `reasons[]`: `id`, `text`, `supports`, `criticality`, `evidence` | One reason per row, in the block's order: Reason → `text`, its slug → `id`, Argues for → `supports`, Criticality → the default `criticality`, Backed by → `evidence`, the input fields that back it. The person sets each reason's criticality |
| `**<Field>** (they can correct it). Tags if they change it: a · b · Other` | `fields.<fieldId>`: `proposed`, `final`, `rationale`, `tags` | The field stays the author's own field. Once the person changes it, offer its tags and an optional rationale, and write the entry |
| What would change it | `decision.guidance.whatWouldChangeTheDecision` | The prompt for what would change the decision. Written only when answered |
| Add a factor | `reasons[]` with `custom: true` | The widget's add-a-reason form. The widget always shows it on an open review, so when the block says not allowed, the final report names it |
| Controls | `decision.guidance.nextTime` | Rule for next time left off: `show: { nextTime: false }`. A control the widget always shows (criticality, the add-a-reason form) stays on when the block leaves it off, and the final report names it |
| Stakes triggers · Second review | | Recorded in the task data. Pattern 9 is "not yet", so no extra step |
| Signals | | The intrinsic signals, as "Intrinsic signals" says |
| Stored · Never stored | | The task outputs keep the Stored fields and never write a Never stored one |
| Usage statement | | Recorded in the task data. Pattern 11 is "not yet", so no usage line |

The decision's rationale is always offered as one optional text, with or without a change. An outcome never carries its own reason pick-list: every reason is a row that names the outcome or value it argues for.

Confirm every widget option name in the installed package's `dist/preview.d.ts` before use.

## Pick the surface

| Surface | Use when | Layout |
|---|---|---|
| Coded Action App | The reviewer weighs reasons and picks one of a few resolutions | "Coded Action App layout" below |
| QuickForm | The task is a few select fields the developer wants built fast | "QuickForm" below |
| Document validation | The reviewer checks many extracted fields against a document | "Document validation" below |

## Capture principles

All UI text is plain English; never "teach", "train" or "lesson". Capture reads as normal review work.

1. Show the proposal's reasoning as reasons the reviewer can rate. Never an empty explain-yourself box.
2. Agreeing costs nothing. Correcting costs at most one tap more. A changed field shows "Proposed: <old>".
3. Never pre-select the decision. Mark the proposal "Recommended". Pre-fill every other part.
4. The rationale, tags and guidance are optional. A skipped prompt stays absent and never blocks completion. Only the decision is required.
5. Keep the detailed capture quiet. Source, version, how much each part changed, whether the reviewer looked at it, order of changes and time on task are written to the task outputs and never shown to the reviewer.
6. Every correction counts for future cases by default. "Just this claim" (or the use case's equivalent) is a scope choice on Next time, never an extra toggle per change.

## Coded Action App layout

Build the review with the decisions-and-reasons widget, as `uipath-coded-apps` `references/widgets/decisions-and-reasons.md` says: pick the format by the reviewer's job, feed it from the task data, and map its `ReviewPayload` into `reasoning`. The widget renders the context, the reasons with their criticality, the add-a-reason form, the decision, the fields that follow it, Next time and the changes, in one column. Never hand-build those controls, and never add a second pane or a column beside them.

Rules:

- Honour `task.isReadOnly`: render the saved values and never complete.
- Keep the app's types in one file derived from `action-schema.json`.

## Fields the toggle adds (Coded Action App)

Proposals can come from an agent, an automation or a person, so the fields say "proposed", never "agent".

| Section | Field | Type | Holds |
|---|---|---|---|
| `inOuts` | `reasoning` | object | The reasoning object above. The process sends `decision.proposed`, `decision.proposedBy` and the proposed `reasons` in; the task returns the whole object |
| `inOuts` | the author's own fields | as declared | A value the process proposes stays its own field under its own name. When the person overwrites it, the change goes in `reasoning.fields` too |
| `outputs` | `record` | array | One row per part: `{ "part", "proposed", "submitted", "howMuch", "source", "lookedAt", "scope" }` |
| `outputs` | `changeLog` | array | `{ "step", "what", "atSecond", "lookedAt" }` in the order the changes happened; `lookedAt` lists what the reviewer had opened |
| `outputs` | `timeOnTaskSeconds` | number | Open to completion |
| `outputs` | `intrinsicSignals` | object | The derived signals from `@uipath/intrinsic-signals`; see "Intrinsic signals" |

Declare `reasoning` with `decision`, `reasons` and `fields` as its nested properties, as `uipath-coded-apps` declares any object field. Nothing is pre-registered. Type `proposed` and `final` as `object`, and `fields` as an `object` with no nested properties, so any field's value fits.

**Outcomes are the decision.** When `decision.field` is `outcome`, the author's outcome buttons stay as they are and the reviewer's click is `decision.final`. If the app has a single `Submit` outcome, ask the user for the real choices (Approve, Deny, ...) and make each one an outcome. Rename an existing outcome only with the user's yes, and update every flow port that reads it.

## Intrinsic signals

Coded Action App only. QuickForm and document validation run no app code, so they yield none of these signals.

The app imports `@uipath/intrinsic-signals`. The package watches the app's own controls with delegated DOM events and derives signals from how the reviewer uses them. The app never counts hovers, clicks, pastes or timings itself.

1. The decisions-and-reasons widget marks its outcome cards, recommended card, criticality menus, fields, evidence, rationale and add-a-reason form with the `data-signal-*` attributes. Mark any control the app adds beside the widget the same way:

| Attribute | Put it on |
|---|---|
| `data-signal-outcome="<outcome name>"` | Each outcome card or button |
| `data-signal-recommended` | The outcome card the process recommended |
| `data-signal-field="<id>"` | Each criticality menu (`<reasonId>`), each field the reviewer can correct (`<fieldId>`) and the Next time scope control |
| `data-signal-evidence="<id>"` | The context facts, and each reason's row that opens its detail |
| `data-signal-rationale` | The rationale text |
| `data-signal-add-factor` | The add-a-reason form |

2. On mount, call `attachIntrinsicSignals(root, { taskKey })` once, with the app's root element and the task key, and keep the returned handle. Call `handle.detach()` on unmount.
3. When the reviewer presses Complete, call `handle.snapshot({ submitted: true })` and pass the result as the `intrinsicSignals` key of the task outputs: `completeTask(<OUTCOME_NAME>, { ...outputs, intrinsicSignals: handle.snapshot({ submitted: true }) })`. Call `handle.clear()` after `completeTask` resolves, never before.
4. Declare `intrinsicSignals` in `action-schema.json` as an `outputs` property of type `object`, because Action Center may drop undeclared keys. Never show it to the reviewer.

The script keeps its counters in the browser's local storage per task, so a reload or draft save keeps them, and it falls back to memory when storage is unavailable.

Signals this yields, from the catalog in the principles page:

| Catalog signal | Where it comes from in `IntrinsicSignals` |
|---|---|
| Alternatives considered | `alternativesConsidered`: outcome cards hovered 700 ms or longer and not chosen |
| Changes of mind | `outcomeSelections` above 1, and `fieldChanges` per marked field |
| Decision order | `decisionOrder`: `outcomeFirst` or `evidenceFirst`, from the outcome and evidence marks |
| Edits after deciding | `editsAfterDeciding` |
| Fast acceptance | `fastAcceptance` and `keptRecommendation`: the recommendation kept and submitted in under 10 seconds |
| Read but not recorded | `evidenceOpened` set against `fieldChanges` |
| Considered, left empty | `addFactorHoveredUnused` |
| Typed then deleted | `typedThenDeletedChars` |
| Pasted text | `pastedChars` |
| Time and attention | `timeOnTaskMs`, `hiddenMs`, `timeToFirstInputMs` |

Catalog signals not in this table are not derived yet: Abandoned override, Stated vs observed certainty, Pivotal facts, Unedited model share, Fatigue, Nothing fit and Defensive phrasing.

Only derived signals are stored: counts, durations, flags and the ids of marked elements. Raw cursor paths, keystrokes and typed text are never stored.

## QuickForm

QuickForm renders only what a field declares, so the guided experience here uses select controls only: `dropdown`, `radioGroup` and `checkbox`. The proposal is each field's `defaultValue`, set by the process.

Every select field gets one optional tags field through a rule:

| Part | Value |
|---|---|
| Id | `tags_<fieldId>` |
| Control | `dropdown`, direction `output`, options from the block's "Tags if they change it" line for that field, else Other |
| Rule | `{ "conditions": [{ "when": "<fieldId>", "isNot": "<defaultValue>" }], "effects": { "visible": true } }` |

The tags field is hidden until the value differs from the proposal, is never required, and sits directly under its field. Write this as a function that takes the developer's schema and returns it with the tags fields added (`withReasonCapture`), so the developer writes only the select fields. Skip input-direction fields.

Rules:

- Outcomes are plain buttons, none pre-selected. The first is not primary.
- Read-only context goes in `input` fields. The runtime form shows only a field's label, control, options and default value, so put the proposer in the label, for example "Category (proposed by <name and version>)".
- QuickForm cannot compare proposed and submitted values itself. The backend compares the values the task was created with against the values it completed with.

## Document validation

For many extracted fields (a taxonomy of dozens, possibly hundreds) checked against a document. Build it with the decisions-and-reasons widget's `ExtractionValidation` format (or `SourceComparison` when the values are checked against a system of record), as `uipath-coded-apps` `references/widgets/decisions-and-reasons.md` says. Never hand-build the document layout or the per-field controls.

Each field the reviewer edits becomes a `reasoning.fields.<fieldId>` entry with `proposed` and `final`, and its tags and rationale when given. The field tags come from the block's per-field line, else Extraction misread, Not in the document, Rule doesn't fit and Other. Untouched fields are never written to `reasoning.fields` or the outputs.

## What the backend records

When the task completes with `completeTask('<OUTCOME_NAME>', data)`:

| Task data | Decision |
|---|---|
| The outcome clicked | `AcceptedOutcome` |
| Every author field in `data` | `Data.<field>`: `inOuts` carry the proposed value in and the final value out; `outputs` carry the final value only |
| `reasoning` | The Decision's optional reasoning properties: rationale, tags, guidance, reasons and per-field rationale and tags. Never a `Data` field |
| `record`, `changeLog`, `timeOnTaskSeconds` | `Data.<field>`, the quiet record of how the decision was reached |
| `intrinsicSignals` | `Decision.ImplicitSignals`, merged with what the backend already puts there, and never a `Data` field |
| The user who completed the task | `Actor` |

Interaction signals Action Center already captures (changes of mind, abandoned overrides) are never rebuilt in the app. The app does record its own `record`, `changeLog` and `timeOnTaskSeconds`, because they describe parts of the form the platform cannot see, and it passes `intrinsicSignals` from the script in "Intrinsic signals" instead of counting interactions itself.

## Critical Rules

1. Set the toggle from the request's signals, state it in one line when you turned it on unasked, and never block on a question about it.
2. Never rename, retype or redirect the author's own fields or outcomes without the user's yes. A proposed value stays its own field under its own name; an overwrite also goes in `reasoning.fields`.
3. Return every `inOuts` value in exactly the shape it arrived in, adding only the keys this guide names. Never add counters or UI state beyond `reasoning`, `record`, `changeLog`, `timeOnTaskSeconds` and `intrinsicSignals`.
4. Treat every input and `inOuts` value as possibly absent. Render an empty state, and never return a field the task did not receive.
5. Never pre-select the decision. Mark the proposal "Recommended" and pre-fill every other part.
6. Require only `reasoning.decision.final`. Never require a rationale, tags, guidance or an added reason; a skipped prompt stays absent from the data.
7. Reasons, tag options and drafted rules are written by the process or the block, never templated in the app.
8. Criticality is `high`, `medium` or `low`. There is no not-relevant value; the reviewer adds their own reason instead.
9. Build the Coded Action App and document validation controls with the decisions-and-reasons widget. Never hand-build criticality menus, reason forms, outcome cards or the document layout, and never add per-reason Confirm buttons, confidence pills, verdict controls, evidence accordions, side panels or a second pane.
10. Never use "teach", "train" or "lesson" in UI text, labels or field names you add.
11. Record how much each part changed in `record`, and keep "looked at" separate from "changed".
12. Name the Next time scopes after the use case.
13. A QuickForm tags field is optional, rule-driven and added to every select field by one function, not written by hand per field.
14. Document validation writes only edited fields to `reasoning.fields` and the outputs.
15. A Coded Action App imports `@uipath/intrinsic-signals`, attaches on mount, and passes `intrinsicSignals: handle.snapshot({ submitted: true })` in the `completeTask` outputs, with `intrinsicSignals` declared as an object output in the schema. Controls the app adds beside the widget carry the `data-signal-*` attributes. It never counts hovers, clicks, pastes or timings itself.
16. Only derived signals are stored. Never write raw cursor paths, keystrokes or typed text into `intrinsicSignals`, `record` or `changeLog`.
17. A pattern in "Principles this guide enforces" marked "not yet" gets no invented UI and no field.

## Task kinds

Guidance, not a contract. Use it to pick what to propose on screen and which part of the reasoning matters most for the request.

| Task kind | Surface | Automation proposes | Human typically does | The one thing to record |
|---|---|---|---|---|
| Approval gate | Coded Action App | Approve or deny, with reasons | Change | The decision and its rationale |
| Exception escalation | Coded Action App | A resolution for a case it could not settle | Choose | The chosen resolution and the reasons' criticality |
| Write-back validation | Document validation | The values to write to the system of record | Overwrite | Each overwritten value in `reasoning.fields` |
| Data enrichment | Document validation | Likely values for the missing fields | Add | Each added value in `reasoning.fields` |
| Agentic output review | Coded Action App | A drafted email, root-cause note or summary | Overwrite | The final text beside the draft |
| IT ticket or access triage | QuickForm | Category, priority and queue | Change | Each changed select and its tags |
| Financial transaction approval | Coded Action App | The amount to release or the override | Split | The final values beside the proposal |
| Customer communication approval | Coded Action App | A drafted reply | Reject | The decision's tags: draft, rule or data |

## Steps

1. Decide the toggle from the request. Off: stop here and build the task on the normal path.
2. Pick the surface (table above). Read the author's existing schema, or design it from the use case on the normal path first.
3. Show the user one table: their fields unchanged, the added `reasoning` field, and their outcomes or the decision field. Proceed without waiting; record the table in the final report.
4. Add the fields from this guide to the schema.
5. Build the layout. For a Coded Action App write `sample-task-data.json` with realistic values: a proposed decision, 3 or 4 reasons covering more than one value, each with a default criticality and its evidence, and the fields the reviewer can correct.
6. Build (`npm run build`) and fix type errors. Do not loosen types to silence them.
7. Run the app against the sample data and look at it: the untouched state with nothing selected, a changed criticality, a corrected field with its tags, Add a reason, and Next time. Check that `reasoning` (with `decision.final`), `record`, `changeLog`, `timeOnTaskSeconds` and `intrinsicSignals` are in the data passed to `completeTask`. Do not report done before this.
8. Follow `uipath-coded-apps` for pack, publish (`-t Action`) and deploy.

## Anti-patterns

- Asking "do you want decision capture?" instead of reading the request.
- Turning it on for pure data entry, where nothing was proposed.
- Free-text boxes as the main input.
- Making an override ask more than agreeing does.
- Blocking Complete on a rationale, tags or an added reason.
- Source, version or confidence on every row, Confirm buttons, or an evidence accordion per reason.
- A Not relevant criticality, or a per-field reasons list.
- Hand-built reason controls, or a document pane beside the form, instead of the widget.
- Renaming the author's fields to fit the reasoning, or a single `Submit` outcome with the choice in a field.
- Pre-selecting the proposed outcome, or a separate "Agree" button that skips the outcome cards.
- A hand-written tags field per QuickForm select, or a required one.
- Writing untouched fields to `reasoning.fields` or the outputs.
- Counting hovers, clicks or timings in the app instead of attaching `@uipath/intrinsic-signals`, or putting `reasoning` or `intrinsicSignals` in a Data field.
- Showing the record to the reviewer. It goes to the outputs; a record drawer is for demos only.
