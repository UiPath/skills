# Case Library — Retrieval, Extract, Batch transform

PS, EX and BT cases. How to read a case, the AH, AF and SU cases and the Boundary Lookup:
[cases-agent-guide.md](cases-agent-guide.md).

---

## PS Persistent index — semantic search

Shared configuration: a persistent corpus in the agent's context, `retrievalMode: "semantic"`. Search
returns evidence; the agent forms the answer. Retrieval proves neither absence nor exhaustive coverage.
See [search-strategy-guide.md](search-strategy-guide.md).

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

## EX Extract

### EX1 Extract fields from short, consistent forms

**Problem description.** Short, consistent forms of a few pages each carry the same fixed fields every
time, and classification has usually already happened upstream. What makes this a production problem
rather than a reading problem is the cost of releasing an incorrect value: review gates, correction
workflow and field-level evaluation are central requirements, not extras. Working behaviour: missing
fields, incorrect values and exception load are evaluated separately from one another, and a deliberately
difficult or ambiguous field follows the defined review path rather than being released.

**Best-fit solution.** Extract with verified settings. Decision and Human review only with configured
field-review data and continuation bindings.

**Decision reasoning.** The decisive signal is a fixed schema plus a real review requirement — that
combination is what rules out a bounded read. Start at the lowest supported strategy and evaluate it
against the actual forms. Inside a Flow, run it on a published IXP model — the default in
[strategy-routing-guide.md](strategy-routing-guide.md#which-extract-node--published-model-or-extract-document). Define the schema,
evaluate field errors, set review gates using validated confidence behavior, and preserve the correction
workflow. Skip duplicate classification when inputs are already reliably separated.

**Negative example — counterexample.** An agent-only file prompt can return correct-looking JSON without
the field-level evaluation and correction process the requirement actually names. Raising a confidence
threshold without validating it creates review load and still misses errors.

**Boundary.** A low-volume incidental read with no review requirement is a bounded read — AF2, not
Extract. Packets need Classify & Split to separate them first. Zero observed
errors in a small sample is not a guarantee of zero production errors — release decisions need ongoing
validation.

### EX2 Extract handwritten forms and results

**Problem description.** Forms arrive containing handwriting and low-contrast scans, carrying a unified
schema of a couple of dozen fields across several groups — demographics, result details and more. Ordered
items have to be told apart from reported values and ranges, and human field validation is required. The
lesson this case carries is that taxonomy and field definitions moved quality more than model effort did.
Working behaviour: an ordered item is distinguished from an actual result, an unreadable value is
preserved as unresolved, weak fields route to review, and retained evidence is still available when a
delayed review resumes.

**Best-fit solution.** Extract with verified schema and digitization settings. Bind exceptions and
corrected fields through a supported human review workflow.

**Decision reasoning.** The decisive signal is a fixed multi-group schema under difficult digitization —
which makes settings and taxonomy the levers, not reasoning effort. Validate digitization settings on
representative scans. Unify field semantics and taxonomy, define missing-value behavior, evaluate by
field and by group, and preserve document references for review. Escalate the extraction strategy only
when measured density or cross-page assembly requires it.

**Negative example — observed correction.** The engagement began with poor handwriting performance and
fragmented pipelines. Taxonomy and field-type corrections were what moved quality; increasing reasoning
effort or replacing the workflow with a generic file prompt would not have established a reliable field
contract. Even after the correction, overall accuracy being high did not mean every individual field was
— at least one lagged well behind the aggregate, which is why per-field evaluation is the requirement.

**Boundary.** A narrative history belongs in SU2's synthesis pattern, not a repeated extraction field.
Separate mixed logical documents before extracting. Do not infer a digitization option from handwriting
— test it on the actual scans.

### EX3 Extract repeated entity groups without truncation

**Problem description.** Documents describe fifteen to twenty or more repeated entities, each with fields
spread across the document, and a single file can yield hundreds of output rows across a dozen columns.
The difficulty is not page count — it is output volume and entity density, plus assembling each group
completely. A truncated result is the dangerous failure here because it looks clean. Working behaviour: a
document listing twenty entities returns all twenty groups with values correctly associated, and a
deliberately truncated result is detected before release rather than shipped as complete.

**Best-fit solution.** Extract, escalating strategy only where supported and validated. Extraction
strategy names are not harness settings. Use explicit partition and collection stages where required.

**Decision reasoning.** The decisive signal is output and entity density rather than input length — so
the fix is schema decomposition, not a bigger window. Use schema decomposition and evidence-preserving
assembly. Partition by field group or entity when that matches the density. Consider an adaptive strategy
for sparse or irregular targets. Retain a tested split-taxonomy fallback and cost it explicitly.

**Negative example — observed failure.** The existing extraction path hit a field and output ceiling. The
documented mitigation split the taxonomy, at several times the per-document cost for the affected
documents. Page-windowing alone does not help when every window still requires a large repeated-entity
output.

**Boundary.** Short, clean field sets are EX1. Amendment precedence plus business-system comparison needs
AH1 around the extraction. Never read an empty or missing entity group as true absence without a
completeness check — validate expected entities and schema coverage.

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
