# Document Cases — Component Decisions

Cases where the document strategy changes which components the design holds: a deterministic step (AH3),
a fixed Summarize node (SU1, SU2) and a fixed Batch transform node (BT1–BT3). Read
[document-strategy-guide.md](document-strategy-guide.md) § Component table first, then the nearest case.
Choices inside one agent — Analyze files, Summarize as a tool, the advanced harness, retrieval mode — are
`uipath-agents`' cases; extraction strategy cases are `uipath-ixp`'s.

Each case runs Problem description, Best-fit solution, Decision reasoning, Negative example (only where
a real one exists) and Boundary. **Observed** means the pattern was seen in a real implementation, not
measured; **Illustrative** is a constructed example. Numbers are routing thresholds, never results.

## Cases

### AH3 Control testing with exact calculations

**Problem description.** A couple of hundred controls have to be tested against evidence files, often
spreadsheet exports. A single control may need a data transformation, some exact arithmetic, and a
judgment about whether the evidence actually satisfies a policy — and the inputs and procedures differ
from one control to the next. This case exists mainly as a boundary against reaching for an agent when
the work is arithmetic. Working behaviour: identical evidence yields identical computed totals across
reruns; a missing input blocks the corresponding conclusion rather than defaulting it; and easy, medium
and complex procedures are all exercised, not just the easiest subset.

**Best-fit solution.** Script and Data operations for every control whose procedure is exact; an
autonomous agent only for the residual judgment, on the standard harness. Count the signals and the
answer is none of them: each control is a short, well-scoped check, not dozens of tool calls over
material that exceeds a prompt. The deterministic split is the design.

**Decision reasoning.** The decisive signal is that most of the work is deterministic and only a residue
is judgment — so the split, not the harness, is the design. Define the procedure and evidence
requirements first. Run spreadsheet manipulation and reconciliation in deterministic tools. Feed computed
results plus evidence to the judgment step. Retain an audit trail. Fixed controls need no agent at all.

**Negative example — observed failure.** A single file-reading tool was used for everything, with no
deterministic tools built, although the work involved heavy spreadsheet manipulation. That tool could
not accept evidence above its size ceiling, putting roughly a tenth of the controls out of reach with no
mitigation designed or recorded as a risk. Calculation logic sat with the model rather than in code, so
numeric accuracy could not be verified. Controls had been bucketed easy, medium and complex, but only
the easy bucket was ever designed and built. In a live demonstration the customer found unevaluated
evidence in the output, asked for a re-run, and the same control returned a different result — which is
what broke confidence in the solution, not any individual wrong answer.

**Boundary.** Arithmetic is code, not reasoning. A small qualitative file inspection is `uipath-agents` AF2. An
underspecified control or unread evidence produces "not evaluated", never "pass". Do not manufacture
calibrated confidence from a model's self-rating. NONE is not a licence to send everything to the agent:
the Tier 1 split comes first, and the observed failure above is what skipping it looks like.

---

### SU1 Identify open gaps against a guideline set

**Problem description.** An agentic system reviews patient records, identifies open clinical care gaps
against a set of clinical guidelines, and raises tasks in the workflow tools the organisation already
uses, replacing manual chart review at a volume in the hundreds of thousands of cases a year. The
deliverable is an absence claim by construction: an open gap asserts that nothing anywhere in the record
shows the required action happened. Both directions of error are real and are measured separately for
each gap type against clinician ground truth — a missed gap leaves a patient without needed care, a
fabricated one wastes clinical time and erodes trust in the whole system. Working behaviour: a genuinely
open gap is raised with the guideline it is measured against and the evidence searched; a gap already
satisfied elsewhere in the record is not re-raised; and a record section that could not be processed
produces an explicit coverage limitation rather than an open gap.

**Best-fit solution.** Summarize over the defined record set, with the guideline set supplied as the
standard to measure against. Task creation and routing are deterministic steps afterwards.

**Decision reasoning.** The decisive signal is that the output is an absence claim over a defined input,
and retrieval can only ever support a positive finding. Supply the guidelines and the distinction between
absent, ambiguous and already-satisfied. Track review coverage and cite the evidence behind every gap
raised and every gap closed. Evaluate false positives and false negatives separately per gap type — an
aggregate accuracy figure hides the gap types that matter, and the ones that matter are not evenly
distributed.

**Negative example — observed constraint.** Proving clinical accuracy was the engagement's hard part, and
it could only be done through live clinician review of real records. No model-reported confidence
substituted for it, and no aggregate score answered it: the acceptance measure had to be false-positive
and false-negative rates per gap type. The complete-review path also carried a latency cost significant
enough to be tracked as a risk in its own right, and the resolution was infrastructure and model choice —
not narrowing what gets reviewed, which would have quietly converted the absence claim into a retrieval
result.

**Boundary.** One named value from the record belongs in Extract or a bounded read. Positive lookups
against a persistent corpus can use `uipath-agents` PS2, but an absence claim needs full coverage. Unprocessed sections,
missing pages or uncertain digitization must qualify the conclusion rather than default it to "no gap".
Where the deliverable is a written synthesis across a document set rather than a per-item absence
judgement, that is SU2.

---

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
fields go to Extract. Use `uipath-agents` AH2 when the task needs contract-version resolution and
numerical compliance checks rather than a written assessment. Unprocessed documents remain explicit gaps.

---

**Batch transform cases.** Per-row LLM work over a tabular file, appending generated columns to each row.
The node sees one row at a time plus the prompt — never another row, never an external document, and it
cannot perform side effects. Those three limits are what most BT routing decisions turn on.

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
`uipath-agents` PS2 when one scoped retrieval answers it; when resolution depends on what an earlier lookup
returned, that is a dependent chain and belongs in an agent (`uipath-agents` AH). If the label is a routing decision over whole documents rather than a column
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

## Boundary Lookup

| Symptom | Read first | Counter-boundary |
|---|---|---|
| "All impacted documents" or "nothing contradicts" | SU1 | A result limit is not a coverage test |
| A long task times out or cannot resume | Orchestration — a durable store plus polling. Not a harness feature | `uipath-agents` AH1 only if the run also needs dozens of lookups over material exceeding one prompt |
| The same control produces different computed results | AH3 | Deterministic tools before judgment |
| Header groups or signatures come from the wrong document | Classify & Split the packet into separate documents before extracting — a prerequisite step: [document-strategy-guide.md](document-strategy-guide.md) § Rules, rule 5 | `uipath-ixp` EX3 when boundaries are already reliable and only entity density is the problem |
| An appended column is a formula, regex, or date reformat | Transform or Script | BT only when the row needs language reasoning |
| Per-row work needs a reference table the row cannot see | BT2 | `uipath-agents` PS2 when one scoped retrieval answers it; a deterministic lookup when the mapping is exact |
| Per-row scores look strong but the case-level result is unsafe | BT3 | Errors multiply across rows; gate at the decision level |
| One input row must produce several output rows | BT1 | The node appends columns; expand downstream in a Script |
