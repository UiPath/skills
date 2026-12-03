# Case Library — Agents, Analyze files, Summarize

18 cases · 6 decision categories · 3 per category. This file: how to read a case, the AH, AF and SU
cases, and the Boundary Lookup. PS, EX and BT cases: [cases-data-guide.md](cases-data-guide.md).

Match on **document shape and failure mechanism**, not on industry. Read the fast-routing table in
[document-strategy-guide.md](document-strategy-guide.md) first, then the nearest case, then one boundary
case only if the decisive signals conflict. Do not read the whole library for a routing decision.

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

## AH Advanced harness

Workloads whose shape is not known in advance: the agent plans its own steps, follows evidence where it
leads, and decides when it is done. Each case names the signals it counts against the two-or-more rule in
[agent-harness-guide.md](agent-harness-guide.md) § Selecting advanced.

| Case | Signals counted | What it teaches |
|---|---|---|
| **AH1** | 1 (dozens of lookups per contract) · 4 (agreement plus its amendment chain exceeds one prompt) | Precedence that can only be resolved by following the chain; a single extraction pass cannot |
| **AH2** | 1 · 3 (each charge line is independently checkable) · 4 | A one-document-at-a-time tool cannot read a hierarchy no matter how it is configured |
| **AH3** | none — **boundary against reaching for AH** | Most of the work is exact. The deterministic split is the design; only a residue is judgment |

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

**Boundary.** Arithmetic is code, not reasoning. A small qualitative file inspection is AF2. An
underspecified control or unread evidence produces "not evaluated", never "pass". Do not manufacture
calibrated confidence from a model's self-rating. NONE is not a licence to send everything to the agent:
the Tier 1 split comes first, and the observed failure above is what skipping it looks like.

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

## SU Summarize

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
against a persistent corpus can use PS2, but an absence claim needs full coverage. Unprocessed sections,
missing pages or uncertain digitization must qualify the conclusion rather than default it to "no gap".
Where the deliverable is a written synthesis across a document set rather than a per-item absence
judgement, that is SU2.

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

## Boundary Lookup

Direct jumps when the symptom is already known. Do not scan the library.

| Symptom | Read first | Counter-boundary |
|---|---|---|
| A simple lookup sent through a heavy reasoning path | PS2 | SU1 when the claim is complete review |
| One semantic hit misses related rules or identifiers | PS1 — repair ingestion and metadata first | AH when the agent must work out each next lookup from the last; a fixed-length chain stays deterministic |
| "All impacted documents" or "nothing contradicts" | SU1 | A result limit is not a coverage test |
| A long task times out or cannot resume | Orchestration — a durable store plus polling. Not a harness feature | AH1 only if the run also needs dozens of lookups over material exceeding one prompt |
| An agent loops until the runtime terminates it (`170002`) | AH3 — cap and stop-rule every tool and context handle | A missing cap, not a missing harness feature |
| No fixed strategy's output contract matches the deliverable | AH — count the signals before committing | A composition of fixed strategies first; AH is the last stop, not the easy one |
| The same control produces different computed results | AH3 | Deterministic tools before judgment |
| A file read has grown into bulk spreadsheet processing | AF1 | EX2 when field review is required |
| Confidence-based approval misses critical errors | EX1 — calibrated field-level review | A looser threshold is not a fix when a critical error is unacceptable |
| Header groups or signatures come from the wrong document | Classify & Split the packet into separate documents before extracting — a prerequisite step, handed off per [strategy-routing-guide.md](strategy-routing-guide.md#which-extract-node--published-model-or-extract-document) | EX3 when boundaries are already reliable and only entity density is the problem |
| Partial results or missing repeated entities | EX3 | AH1 when precedence is also required |
| Search misses files or source metadata | PS1 | Repair ingestion and metadata; do not loop blindly |
| A "summary" task also requires research and external actions | SU3 | Separate collection and orchestration from synthesis |
| Per-row work needs a reference table the row cannot see | BT2 | PS2 when one scoped retrieval answers it; a deterministic lookup when the mapping is exact |
| One input row must produce several output rows | BT1 | The node appends columns; expand downstream in a Script |
| Per-row scores look strong but the case-level result is unsafe | BT3 | Errors multiply across rows; gate at the decision level |
| An appended column is a formula, regex, or date reformat | Transform or Script | BT only when the row needs language reasoning |

## Maintaining the library

Keep exactly three cases per category. Replace a weaker case rather than adding a nineteenth — see
[case-template.md](case-template.md).
