# Document Cases — Component Decisions

Cases where the document strategy changes which components the design holds. Read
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

**Boundary.** Arithmetic is code, not reasoning. A small qualitative file inspection is AF2. An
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
against a persistent corpus can use PS2, but an absence claim needs full coverage. Unprocessed sections,
missing pages or uncertain digitization must qualify the conclusion rather than default it to "no gap".
Where the deliverable is a written synthesis across a document set rather than a per-item absence
judgement, that is SU2.

## Boundary Lookup

| Symptom | Read first | Counter-boundary |
|---|---|---|
| "All impacted documents" or "nothing contradicts" | SU1 | A result limit is not a coverage test |
| A long task times out or cannot resume | Orchestration — a durable store plus polling. Not a harness feature | AH1 only if the run also needs dozens of lookups over material exceeding one prompt |
| The same control produces different computed results | AH3 | Deterministic tools before judgment |
| Header groups or signatures come from the wrong document | Classify & Split the packet into separate documents before extracting — a prerequisite step: [document-strategy-guide.md](document-strategy-guide.md) § Rules, rule 5 | EX3 when boundaries are already reliable and only entity density is the problem |
| An appended column is a formula, regex, or date reformat | Transform or Script | BT only when the row needs language reasoning |
