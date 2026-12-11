# Document Cases — Choices Inside an Agent

Worked cases for choices made inside one agent: the advanced harness (AH), Analyze files (AF), Summarize as an
agent tool (SU), persistent-index retrieval (PS) and per-row Batch transform detail (BT). Which components a
document workload needs — an extraction model, an index, a fixed Flow node, an agent or a deterministic step —
is decided before this, by `uipath-planner`; extraction cases live in `uipath-ixp`.

Match on **document shape and failure mechanism**, not on industry. Read
[context-grounding-patterns.md](context-grounding-patterns.md) § Inside an agent first, then the nearest case,
then one boundary row only if the deciding signals conflict.

---

## Reading a case

Each case is written to be read by a person as well as matched by an agent. The five sections are:

| Section | What it answers |
|---|---|
| **Problem description** | What the business is actually dealing with, and what "working" looks like |
| **Best-fit solution** | Which strategy, which configuration, and which skill owns the build |
| **Decision reasoning** | The decisive signals that select that strategy, and the order the work runs in |
| **Negative example** | The route that looks right and fails, with the mechanism — present only where one is real |
| **Boundary** | When a different strategy or a deterministic node wins, and what blocks a conclusion |

Two labels distinguish how much weight a case carries:

- **Observed** — this pattern or failure was seen in a real implementation. It is not a controlled
  measurement, and it does not prove the recommended route was the one used.
- **Illustrative** — a constructed example that teaches a real boundary. No field result behind it.

Where a case names a recommended route, that is this library's proposal, not a record of what shipped.
Numbers below are routing thresholds — document counts, page densities, volumes that change the design.
They are not performance results, and none should be quoted as a benchmark. Verify capabilities, limits,
and costs against the target environment before building.

---

---

## AH Advanced harness

Workloads whose shape is not known in advance: the agent plans its own steps, follows evidence where it
leads, and decides when it is done. Each case names the signals it counts against the two-or-more rule in
[agent-harness-guide.md](agent-harness-guide.md) § Selecting advanced.

| Case | Signals counted | What it teaches |
|---|---|---|
| **AH1** | 1 (dozens of lookups per contract) · 4 (agreement plus its amendment chain exceeds one prompt) | Precedence that can only be resolved by following the chain; a single extraction pass cannot |
| **AH2** | 1 · 3 (each charge line is independently checkable) · 4 | A one-document-at-a-time tool cannot read a hierarchy no matter how it is configured |

The boundary case against reaching for AH — most of the work is exact, so the deterministic split is
the design — is a component decision and lives in `uipath-planner` (AH3).

### AH1 Amendment-aware contract audit

**Problem description.** A base contract arrives with several amendments layered on top of it. The values
a reviewer needs are not stated in any one place — they depend on cross-section interpretation, on
effective dates, and on how far each amendment's scope reaches. What the business wants back is an
evidence-backed comparison against the values already held in a business system, with enough lineage that
a reviewer can follow any figure back to the clause that produced it. Runs are long enough that failing
partway through matters, so checkpoint and resume are part of the requirement rather than a nicety.
Working behaviour looks like this: a later amendment changes one fee and leaves another untouched, and
both effective values come back correct, each with its evidence and its comparison result; an interrupted
run resumes without recomputing the stages that already finished.

**Best-fit solution.** Autonomous agent on the advanced harness — signals 1 and 4. Resolving which
amendment governs a given clause takes dozens of lookups across the agreement and its amendment chain,
and that chain is larger than one prompt. The file workspace holds the extracted candidates between
steps; exact comparisons still go to script, and fixed document stages still go to nodes.

**Decision reasoning.** The decisive signal is that values depend on cross-section interpretation,
effective dates, and amendment scope at once — no single extraction pass resolves them. Run it in this
order: classify the documents; extract candidate values with evidence; determine which questions each
amendment changes; resolve precedence; perform the comparisons in code; present exceptions. Persist
completed stages so a retry does not redo them or duplicate outputs.

**Negative example — observed.** Sequential long-running processing inside a single serverless invocation
exceeded its execution window. Later runs produced blank downstream results and missing citations:
successful extraction had not established successful persistence or review readiness.

**Boundary.** If this settles into a stable field-only task, use EX3 or a plain Extract strategy. If the
deliverable is only a cited narrative, use SU2. Never release an audited comparison while evidence is
missing or amendment precedence is unresolved.

### AH2 Long mixed-format payment package review

**Problem description.** Thousand-page payment applications arrive roughly monthly, mixing typed, scanned
and handwritten content in one package. Deciding whether the charges in them are allowable depends on a
master agreement, on party-specific contracts, and on amendments that keep being added. The deliverable
is not a set of extracted invoice fields — it is a list of potentially non-compliant charges together
with the contract chain that supports each call. Working behaviour: a charge allowed by the original
contract but disallowed by an applicable amendment is flagged, an unaffected charge alongside it is not,
and both carry version-specific evidence and exact arithmetic.

**Best-fit solution.** Autonomous agent on the advanced harness — signals 1, 3 and 4. The governing text
must be resolved before any charge is judged, each charge line is then independently checkable, and the
package exceeds one prompt. Extract for fields and Human review for the configured approval stay as
nodes. The negative example below is the reason: a one-document-at-a-time policy engine cannot read a
hierarchy, and no configuration of it would have.

**Decision reasoning.** The decisive signal is that applicability depends on a contract hierarchy that
changes over time, so the governing text must be resolved before any charge can be judged. Establish the
document manifest and the governing contract hierarchy; extract charges; reconcile amounts
deterministically; apply document reasoning to applicability and exceptions; assemble reviewable
findings. Track coverage by segment and by obligation.

**Negative example — observed constraint.** The candidate policy engine handled one document at a time
and could not cleanly combine the governing agreement with its amendments. Concatenating the files was
proposed, but the resulting precedence ambiguity was never resolved — and a single-pass prompt would not
have fixed it.

**Boundary.** Length alone reaches neither axis: a long field-only document is EX3, and a long run is not
an advanced-harness signal. Do not call a package compliant while required documents, amendment
applicability, or unprocessed segments remain open.

---

## AF Analyze files

### AF1 Detect an unfamiliar export layout

**Problem description.** Purchase-order exports arrive from many sources with no fixed template — column
layouts differ, headers sit on different rows, and the language is often not English. Before any row can
be processed, something has to work out which sheet holds the data, which row is the header, and which
columns matter. That structural question is asked once per file; the repetitive row work happens
afterwards. Working behaviour: a shifted header row and reordered columns are detected and then
confirmed in code, every row survives without model arithmetic, and headers that are unknown or
ambiguous are flagged rather than guessed.

**Best-fit solution.** Autonomous agent, standard harness, Analyze files tool. Bind the detected
structure to deterministic row processing.

**Decision reasoning.** The decisive signal is that the *structure* is unknown but the *processing* is
not — one bounded inspection unlocks ordinary code. Supply an input representation the tool supports,
inspect once, validate the detected columns against the actual file, then process rows deterministically.
If an individual item later needs interpreting against several reference sources, that is a grounded
lookup and a separate step — not this one.

**Negative example — counterexample.** Asking the agent to rediscover the structure and extract every row
multiplies calls and produces inconsistent row handling. An unfamiliar layout alone does not justify a
persistent index.

**Boundary.** Do not infer general spreadsheet support from one implementation — check the active input
path and budget. If deterministic parsing identifies headers reliably, skip the model. If the requirement
is production field extraction with per-field review, use EX2. If the per-row work itself needs
natural-language reasoning once the layout is known, that is BT.

### AF2 Read invoice evidence for an asset review

**Problem description.** An agent reviews invoice and backup attachments attached to fixed-asset addition
requests — a few hundred a month. It does not need to capture a field set; it needs enough of the
document's content as evidence to recommend approval, rejection, or human review, with an analyst
remaining the final approver. Working behaviour: the asset description and invoice amount are read,
unreadable fields are preserved as unresolved rather than filled in, and when required evidence is simply
unavailable the outcome is a human-review route.

**Best-fit solution.** Autonomous agent, standard harness, Analyze files tool. Add Context only for
genuinely reusable policy knowledge. Bind the analyst review to a Human node.

**Decision reasoning.** The decisive signal is that content access, not field capture, is what the
decision needs — there is no schema to evaluate against. Read the relevant content from supported,
budget-fitting attachments, then apply policy in the agent's reasoning. Perform amount calculations in
code. Keep source identifiers and the analyst approval step. Do not claim native calibrated field
confidence.

**Negative example — counterexample.** Treating the reader as a complete extraction and approval engine
confuses content access with a validated decision. Forcing all policy reasoning and arithmetic into one
opaque tool prompt makes the intermediate evidence impossible to inspect.

**Boundary.** Attachment size is frequently unspecified — check it before choosing this route. Missing or
oversized evidence blocks a recommendation or routes to a document processor. Stable high-volume field
capture is EX1 or EX2; complex adaptive review may be AH3.

### AF3 Inspect a document for signs of alteration

**Problem description.** Benefit claims arrive with supporting documents, around a thousand a week, and
investigators want help spotting ones that have been altered or fabricated. The tells are visual —
inconsistent fonts, misaligned fields, letterhead that does not match the issuer, signatures that look
pasted in, formatting that breaks from the rest of the page. There is no field set to pull: the output is
a severity rating and a short note on what looked wrong, and anything above the threshold goes to an
investigations team. Review today is reviewer-discretion, takes between half an hour and a couple of
hours per case, and flags recorded as free-text notes were sometimes missed. The error costs are sharply
asymmetric and stated as such by the business — missed fraud is unacceptable, some over-flagging is
tolerable. Working behaviour: a document whose letterhead does not match its issuer is surfaced with the
page and region that triggered it, and a page that could not be rendered is reported as a coverage gap,
never as a clean result.

**Best-fit solution.** Autonomous agent, standard harness, Analyze files tool, with page images supplied
to the model rather than extracted text. Severity weighting and threshold routing are deterministic steps
outside the model.

**Decision reasoning.** The decisive signal is that the evidence is visual, and every strategy that reads
through digitization destroys it before the model ever sees it — font inconsistency does not survive into
extracted text. There is no schema, so Extract does not apply; the deliverable is a rating and a note, so
Summarize does not either. Verify that the active input path really delivers page images; if it digitizes
first, this route is dead regardless of the prompt. Put the deterministic forensics ahead of the model —
embedded font tables, producer metadata, revision layers are facts a native file will state outright —
and let the model handle what the file's internals cannot answer. Apply the agreed category weights to
produce the severity outside the model, and band the result for routing rather than for judgement.

**Negative example — observed.** Across a review of several hundred findings, a meaningful minority were
severity miscalibrations, and a small number of hallucinated findings appeared across a handful of
claims. The separation the scores achieved between fraud-tested claims and controls was large enough to
be useful, but the severity number is still the model rating itself: the bands had to be set against
reviewed outcomes, not taken from the model. Treating the rating as calibrated would have shipped the
miscalibrations straight into the routing decision.

**Boundary.** If the documents are scans or photographs rather than native files, the metadata forensics
disappear and the whole load falls on the visual path — establish which you have before designing. Named
fields are a separate Extract step, not this one. A severity band is a routing decision and never an
investigator's conclusion.

---

## SU Summarize

### SU2 Produce a cross-document assessment

**Problem description.** A defined set of a few dozen documents holds the evidence for one written risk
assessment. The value is in the synthesis across them — contradictions between sources, claims traceable
back to the document that supports them — and the business is willing to trade response latency for
that. Working behaviour: when two documents disagree about a risk, the conflict is explained, both
sources and the handling rule applied are cited, and the full document manifest survives whatever
partitioning the processing required.

**Best-fit solution.** Summarize for the synthesis stages, script for formatting, Control nodes for any
required partitioning and convergence.

**Decision reasoning.** The decisive signal is cross-document synthesis over a *defined* set — the
manifest is known, so coverage is verifiable and worth verifying. Process the complete manifest within
supported budgets. Where necessary use coverage-tracked thematic passes followed by a synthesis pass that
retains the original evidence links. Apply report formatting deterministically afterwards.

**Negative example — illustrative misroute.** Querying a persistent index produces selected evidence, not
verified coverage of the supplied set. Pasting a full output template into every reasoning pass adds
tokens without adding evidence.

**Boundary.** Researching an unknown set of sources is a gathering and orchestration task first. Fixed
fields go to Extract. Use AH2 when the task needs contract-version resolution and numerical compliance
checks rather than a written assessment. Unprocessed documents remain explicit gaps.

### SU3 Build a cited briefing from collected evidence

**Problem description.** Evidence has already been gathered for a profile and a discussion guide; the
remaining job is to turn it into a coherent, cited briefing that a human approves, refreshed on a
schedule or on demand. The surrounding workflow — gathering, storage, access, refresh, approval — is
somebody else's responsibility, and calling the whole thing "Summarize" hides that. Working behaviour: an
older profile and a newer source list different affiliations, the dated evidence is reported and the
conflict either resolved or flagged, and a proposed discussion topic is never presented as an established
fact.

**Best-fit solution.** Summarize after source collection, or an agent tool when the agent chooses the
moment. Human review handles the configured approval.

**Decision reasoning.** The decisive signal is that collection is already done — what remains is
synthesis over a fixed snapshot. Synthesize over the collected evidence snapshot. Separate
source-supported facts from suggested discussion topics, retain freshness dates and citations, and send
the output for review.

**Negative example — counterexample.** A few retrieved snippets cannot produce a complete profile.
Calling the whole research-and-approval workflow "Summarize" hides responsibilities that belong to other
steps.

**Boundary.** If the user wants one established fact from the knowledge pool, use PS1. If evidence is
missing or sources conflict, gather more or flag it — never invent biographical detail. Formatting comes
after synthesis.

---

## PS Persistent index — semantic search

Shared configuration: a persistent corpus in the agent's context, `retrievalMode: "semantic"`. Search
returns evidence; the agent forms the answer. Retrieval proves neither absence nor exhaustive coverage.
See [context-grounding-patterns.md](context-grounding-patterns.md) § What one retrieval cannot reach.

### PS1 Answer support questions from a shared knowledge base

**Problem description.** Staff repeatedly ask policy and system-support questions against a standing
document collection. A typical question is satisfied by one procedure or a handful of passages, and the
corpus is genuinely reused rather than assembled per request. The failure strategy that matters here is not
retrieval quality — it is ingestion. Working behaviour: a supported procedure question is answered with
its source, and for a file that was skipped at ingestion the answer reports unavailable evidence rather
than claiming the policy does not exist.

**Best-fit solution.** Autonomous agent, Context with a persistent index, semantic search, standard
harness. Fixed live-system lookups are a Flow-owned request; agent-selected ones are an agent tool.

**Decision reasoning.** The decisive signal is a reusable corpus plus bounded questions — one retrieval
answers most of them. Use the existing access-scoped corpus. Retrieve once for a bounded question,
inspect relevance, and answer with source references. Use a deterministic system-of-record tool for live
transaction status.

**Negative example — observed ingestion failure.** Legacy office formats — `.doc`, `.xls`, `.ppt` —
were silently dropped at ingestion. The symptom reached users as "missing source" complaints rather than
as an ingestion error, so it was investigated as a retrieval problem first. The fix was a pre-processing
conversion step before re-ingestion, not a change to search. Repeated queries cannot recover content that
never entered the index, and rebuilding the corpus per request wastes the ingestion work.

**Boundary.** Verify ingestion and freshness before interpreting an empty result. If a question requires
dependent searches, one retrieval cannot answer it: a chain of known length is a deterministic sequence
of scoped lookups, and an open-ended one — where the agent decides how many hops it needs — is AH.
Live system data is not necessarily current in indexed documents.

### PS2 Look up a provision in plan documents

**Problem description.** Analysts need bounded, source-backed lookups of plan language: the applicable
plan is known, its indexed version is current, and the provision they want is answerable locally without
chasing cross-references. The decision itself stays with the analyst. Working behaviour: the applicable
clause and its version are retrieved; a missing hit is reported as unresolved rather than as "no such
right"; and competing retrieval routes are compared on adjudicated answers and latency, not on whether
their free-text wording happens to match.

**Best-fit solution.** Autonomous agent, Context with a persistent index, semantic search, scoped to the
applicable plan and version. Harness chosen independently.

**Decision reasoning.** The decisive signal is a known plan and a locally answerable provision — scoping
does more work here than search strategy. Scope to the plan and version, return the relevant provisions
with citations, and reserve the decision for the analyst or a downstream reasoning step. Confirm the
corpus is genuinely reused; transient documents belong in a bounded read instead.

**Negative example — observed comparison.** A heavier just-in-time retrieval path was presumed more
accurate, but was measured slower while agreeing with the validated regular-index answers on the large
majority of questions. Output agreement is not accuracy. A later report also found semantic-search
timeouts and tool-call limits — neither route is universally reliable.

**Boundary.** If exclusions and related provisions require dependent searches, one scoped retrieval is
not enough: chain the lookups deterministically when the chain is of known length, and escalate to AH
when the agent has to work out for itself what to look up next. If the conclusion
requires proving no contrary provision exists, use SU1. Do not select a heavier path merely because the
surrounding business process is complex.

### PS3 Answer a domain-scoped knowledge question

**Problem description.** A shared body of knowledge is partitioned by office or bureau, and the same term
can mean different things in different partitions. A question asks for a definition, a required artifact,
or a documented procedure that is answerable within one known domain. Getting the domain right matters
more than getting the retrieval clever. Working behaviour: where the same term appears in two domains
with different expectations, the answer comes from the selected domain and cites its source, without
blending the two definitions.

**Best-fit solution.** Autonomous agent, Context with a persistent index, semantic search with domain
scoping, standard harness.

**Decision reasoning.** The decisive signal is that the corpus is partitioned and the partition is known
— scoping before retrieval is what prevents the wrong office's answer. Apply domain scoping before
retrieval. Attach canonical term definitions and document provenance, then return the bounded cited
answer. Reuse the same knowledge service other consumers use.

**Negative example — counterexample.** Searching all domains together can return a plausible but wrong
office's terminology or requirement. Starting a multi-step loop for one well-defined term adds latency
with no demonstrated benefit.

**Boundary.** An unknown domain is a routing ambiguity to resolve first. Enrichment that needs related
terms and supporting obligations reaches past one scoped retrieval. Without an evaluation set, do not
describe the design as having
validated accuracy.

---

## BT Batch transform

Per-row LLM work over a tabular file, appending generated columns to each row. The node sees one row at
a time plus the prompt — never another row, never an external document, and it cannot perform side
effects. Those three limits are what most BT routing decisions turn on.

### BT1 Parse a free-text operational note into charge intent

**Problem description.** Every shipment record in a freight-invoicing system carries an operational notes
field written by whoever handled the job. It has no format at all — terse fragments, inline rates,
status shorthand — and most of it is written in a mix of two languages. Operators read those notes
alongside a per-customer rate table and key the resulting charges into a billing system, tens of
thousands of records a month. The goal is to produce the charge lines automatically. Two properties
shape the design: the rate table is per-customer and changes without notice, and a single note can
imply several separate charges. Working behaviour: a note stating an inline rate yields a charge intent
carrying that rate and marked as an override; a note that is pure status shorthand yields no charge at
all rather than a speculative one; and a note implying three charges is not silently reduced to one.

**Best-fit solution.** `Data → Batch transform` over an exported record table, emitting charge intent
columns. Rate resolution and arithmetic are deterministic downstream nodes, never part of the prompt.

**Decision reasoning.** The decisive signal is that the per-row work is genuine natural-language
interpretation of a short field against a closed intent vocabulary, and nothing about one row depends on
another. Export the records, run one batch pass to append the intent columns, then explode any multi-
charge result into separate rows in a Script, then join to the rate table and compute amounts
deterministically. Keep the rate table out of the node entirely: it is reference data the row cannot
see, and treating rate lookup as part of the same reasoning step is what makes the result unauditable.

**Negative example — illustrative counterexample.** Asking the node to read the note *and* apply the
customer's rate card in one prompt fails twice over: the rate table is not visible to a row, and folding
a keyed lookup into a language judgement removes the deterministic step that made the charge defensible.
Expecting one input row to emit several charge lines fails too — the node appends columns to the row it
was given. Emit a structured multi-charge value in one column and expand it downstream.

**Boundary.** If the note field is absent and the charge is derivable from structured columns alone, this
is a Transform, not BT. If a single record needs evidence gathered from several reference sources before
it can be interpreted, that is a grounded lookup outside BT — not a column on the row. If the notes
arrive as document images rather than a table column, the documents must be separated and
extracted first.

### BT2 Classify a line item against a condensed reference matrix

**Problem description.** Invoice line items have to be assigned a tax category drawn from a set of a few
hundred. Today only items above a value threshold get reviewed by a specialist team; everything below it
is processed without review, so the business wants coverage extended downward and the reviewed path
sped up. The reference material is a taxability matrix, and the pivotal question turned out to be not
which model to use but where that matrix lives: condensed to a couple of hundred rows it is small enough
to travel with every row, while the full category set is not. Working behaviour: a line item whose
wording matches no matrix row returns an explicit no-category result routed to review, rather than the
nearest-looking category.

**Best-fit solution.** `Data → Batch transform` appending a single category column, with the condensed
matrix carried in the prompt. Review routing is a downstream Decision plus Human node.

**Decision reasoning.** The decisive signal is a per-row classification into a closed label set where the
entire reference table can be condensed small enough to fit alongside the row — that is what keeps it in
BT rather than pushing it into a grounded search loop. Condense the matrix first and treat that
condensation as a design artifact to be reviewed, not a preprocessing detail. Then one batch pass per
file. Do not let the node call out for reference data; if the matrix stops fitting, the route changes.

**Negative example — observed.** No labeled evaluation set existed on the business side — correct
categories were hand-researched during review, so there was no answer key to score the classifier
against. Category and reference-data quality gated the outcome harder than model quality did, and no
amount of prompt work substitutes for a matrix whose ownership and correctness are unsettled.

**Boundary.** If the reference table cannot be condensed to fit a row, this becomes a grounded lookup —
PS2 when one scoped retrieval answers it; when resolution depends on what an earlier lookup returned,
that is a dependent chain and belongs in AH. If the label is a routing decision over whole documents rather than a column
on a row, this is not BT at all and the documents need Classify & Split first. If categories must be assigned
by exact keyed mapping, use a deterministic lookup and skip the model.

### BT3 Independent per-row judgements feeding a case-level decision

**Problem description.** A claim case carries several documents, a couple of dozen extracted fields per
document, and multiple line items. Each line item is then put through five separate judgements —
diagnosis matching, beneficiary exclusion, policy exclusion, treatment validation, benefit
classification — and the business wants a high no-touch straight-through rate with essentially no false
positives. The structural problem is arithmetic: a case is safe to auto-process only if every field and
every one of the five judgements on every line item is right, so per-row accuracy multiplies rather than
averages. Working behaviour: the release gate is evaluated at case level, not per judgement, and a case
containing one low-confidence line item routes to review as a whole.

**Best-fit solution.** `Data → Batch transform` for the five per-line-item judgements as appended
columns; a deterministic Script to roll line-item results up to a case-level verdict; a consolidated
review surface showing documents, citations, line items and every judgement together.

**Decision reasoning.** The decisive signal is that each judgement is independent per row and none of
them needs another row — which is exactly BT's shape — while the *decision* they feed is case-level and
therefore cannot be made inside the node. Run the judgements as appended columns, then aggregate
deterministically, then gate. Size the review surface to the case, not the row: a reviewer asked to
approve a case cannot do it from five disconnected per-row outputs.

**Negative example — observed.** Extraction confidence was treated as the release gate, and a high
confidence threshold still admitted a substantial share of incorrect fields. Because one wrong
high-confidence field or one wrong judgement makes the whole case unsafe, a per-field gate that looks
strong in isolation did not produce a safe case-level result. Model confidence alone was not a usable
release control.

**Boundary.** If the five judgements are actually dependent — if one determines whether another applies —
they are not five BT columns but a sequence, and the dependency belongs in a Flow. If a judgement needs
evidence from outside the row, it leaves BT. Never read a high aggregate per-field score as evidence that
the case-level outcome is safe.

---

## Boundary Lookup

Direct jumps when the symptom is already known. Do not scan the library.

| Symptom | Read first | Counter-boundary |
|---|---|---|
| A simple lookup sent through a heavy reasoning path | PS2 | `uipath-planner` SU1 when the claim is complete review |
| One semantic hit misses related rules or identifiers | PS1 — repair ingestion and metadata first | AH when the agent must work out each next lookup from the last; a fixed-length chain stays deterministic |
| A file read has grown into bulk spreadsheet processing | AF1 | EX2 when field review is required |
| Search misses files or source metadata | PS1 | Repair ingestion and metadata; do not loop blindly |
| A "summary" task also requires research and external actions | SU3 | Separate collection and orchestration from synthesis |
| Per-row work needs a reference table the row cannot see | BT2 | PS2 when one scoped retrieval answers it; a deterministic lookup when the mapping is exact |
| Per-row scores look strong but the case-level result is unsafe | BT3 | Errors multiply across rows; gate at the decision level |

| An agent loops until the runtime terminates it (`170002`) | [agent-harness-guide.md](agent-harness-guide.md) § Every tool and context handle needs a cap | A missing cap, not a missing harness feature |
| No fixed strategy's output contract matches the deliverable | AH — count the signals before committing | A composition of fixed strategies first; AH is the last stop, not the easy one |
| One input row must produce several output rows | BT1 | The node appends columns; expand downstream in a Script |

## Maintaining the library

Keep a case only when it changes a choice inside one agent. Replace a weaker case rather than adding
one; keep IDs stable. The case template is `docs/guides/document-strategy/case-template.md` in the
repository.
