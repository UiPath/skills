# Extraction Cases

How to choose an extraction strategy, and three worked extraction cases. Whether a document step needs an
extraction model at all is decided by `uipath-planner`; which Flow node runs the model is
`uipath-maestro-flow`'s call. A file holding several logical documents is classified and split before
any of this — never extract a packet as one document.

Each case runs Problem description, Best-fit solution, Decision reasoning, Negative example (only where
a real one exists) and Boundary. **Observed** means the pattern was seen in a real implementation, not
measured; **Illustrative** is a constructed example. Numbers are routing thresholds, never results.

---

## Extract strategy

Extract strategy is an extraction setting. It is not the agent harness — `Extract · Advanced` and the
advanced agent harness are unrelated axes.

| Strategy signal | Evaluate when |
|---|---|
| Short, clean forms with simple fields | Start at the lowest supported strategy |
| Digitization, tables, scans, routine structured capture | Standard capture with digitization settings validated on representative scans |
| Dense repeated entities, cross-page assembly, schema decomposition | Escalate only when measured density requires it |
| Irregular or sparse targets needing adaptive reads | Last resort; cost it explicitly |

Choose the lowest strategy that meets measured field quality, and confirm each option exists in the
target before promising it. Structural errors point at digitization and layout; semantic errors point at
field definitions. Count entities and output values, not just pages — a truncated entity group looks
like a clean result.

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
against the actual forms. Inside a Flow, `uipath-maestro-flow` decides between a published IXP model and
the Extract document node. Define the schema, evaluate field errors, set review gates using validated
confidence behavior, and preserve the correction workflow. Skip duplicate classification when inputs are
already reliably separated.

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

**Boundary.** A narrative history belongs in `uipath-planner` SU2's synthesis pattern, not a repeated extraction field.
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

## Boundary Lookup

| Symptom | Read first | Counter-boundary |
|---|---|---|
| Confidence-based approval misses critical errors | EX1 — calibrated field-level review | A looser threshold is not a fix when a critical error is unacceptable |
| Partial results or missing repeated entities | EX3 | AH1 when precedence is also required |
