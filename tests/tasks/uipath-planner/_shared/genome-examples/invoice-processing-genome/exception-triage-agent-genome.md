<!-- UIPATH-AUTOMATION-GENOME: component | This file is the specification of a UiPath automation: what it does first, then how it is set up and built.
     To build it, or to change the finished automation, invoke the uipath-genome skill. To change this file, invoke the uipath-planner skill.
     Do NOT execute these steps directly, and do NOT start from a skill it names. -->

# Genome: Exception Triage Agent

> Classifies a failed invoice match and proposes one of three resolutions with a confidence score and a rationale for the reviewing clerk.

> **This is a UiPath automation blueprint.** Do not execute these steps directly. Build it with the **uipath-genome** skill.

> Part of: [Invoice Processing](../invoice-processing-genome.md) — advisory only; every proposal is confirmed by an AP clerk.

## Overview

Given an invoice record, its discrepancies, and the PO summary, the agent decides whether the mismatch is a correctable data error (wrong PO line, transposed digits, rounding), a commercial dispute that needs a supplier credit note, or a reason to reject. It explains its reasoning in two or three sentences aimed at an AP clerk and reports how confident it is. It never posts, rejects, or contacts anyone.

| Before | During | After |
|---|---|---|
| component 1 passes an invoice that failed its match | nobody | an AP clerk reads the proposal and its rationale, and decides |

## Workflow

**Steps:** in full

1. **Receive** (input: record, discrepancies, PO summary).
2. **Fetch line detail when needed** (input: `unmatched-line` discrepancies; output: full extraction output): when a discrepancy is `unmatched-line` and Configuration Question 3 allows it, read the extraction JSON from the bucket to see every invoice line; otherwise work from the discrepancies alone.
3. **Classify each discrepancy**:
   a. `unreadable-field`, transposed digits, rounding within 2× tolerance, wrong PO line with an obvious match → data error
   b. Price variance above the dispute threshold, quantity above goods received, total above PO remaining value → commercial dispute
   c. `unknown-vendor`, `duplicate`, `no-open-po` with no plausible PO → reject candidate
4. **Propose**: reject if any reject candidate; else credit note if any commercial dispute; else repost-with-correction with a `CorrectedRecord` where every corrected field is listed with old and new value.
5. **Explain and score**: two to three sentences naming the discrepancies and why the proposal follows; `Confidence` reflects how many discrepancies had a clear classification.

## Business Rules

### Step 4: Propose
- Reject outranks credit note, which outranks correction. (BR-01)
- `CorrectedRecord` never changes vendor or invoice number; those are reject candidates when wrong. (BR-02)

### General
- The agent has no tool that writes anywhere. Guardrail: output must be one of the three proposals or `manual`. (BR-03)

## Messages, Files and Reports

- **Rationale:** two or three sentences for an AP clerk, naming the discrepancies and why the proposal follows (step 5).

## Error Handling

| What goes wrong | The item | The run | Who acts | What the next run finds |
|---|---|---|---|---|
| Discrepancy type not recognised (step 3) | classified as a commercial dispute, `Confidence` lowered by 0.2 per unknown type | goes on | the AP clerk | nothing left over |
| Model error or timeout (any step) | gets `manual` from the orchestration process | the job fails | the AP clerk | nothing left over |

## Acceptance Criteria

1. Given a single `unmatched-line` discrepancy where one PO line has the same description and price, the proposal is `repost-with-correction` with that PO line in `CorrectedRecord`.
2. Given a line price 15% above the PO price, the proposal is `request-supplier-credit-note`.
3. Given a `duplicate` discrepancy, the proposal is `reject` regardless of other discrepancies.
4. Given two discrepancies of unknown type, `Confidence` is at least 0.4 lower than for the same record with known types.
5. Given any input, `Rationale` mentions every discrepancy field by name.
6. Given any input, the output is exactly one of the three proposals or `manual`.

## Open Decisions

No open decisions.

## Components

| # | Component | Type | Skill | Steps | Notes |
|---|---|---|---|---|---|
| 3 | Exception Triage Agent | Agent | `uipath-agents` | 1–5 | Natural-language reasoning over structured discrepancies; low-code agent with a single read-only tool |

## Target Applications

| Application | Reached by | Notes |
|---|---|---|
| Orchestrator | the agent's own connection | Job input and output: started by the orchestration process |
| AP_Invoices storage bucket | the agent's read-only tool | Reads the extraction JSON when line detail is needed |

## Platform Dependencies

### Storage buckets

| Bucket | Holds | Written by | Read by |
|--------|-------|------------|---------|
| AP_Invoices | the full extraction output | component 2 | step 2, when it needs line detail |

## Configuration Questions

1. Which model runs the agent? (constant; default: the tenant's default reasoning model)
2. Above which price variance is a mismatch treated as a commercial dispute rather than a data error? (constant; default: 10%)
3. Should the agent read the full extraction JSON from the bucket, or only the discrepancies passed in? (constant; default: discrepancies only; bucket read on `unmatched-line`)

## Transactional Shape

Not transactional: an agent started once per invoice by the orchestration; the per-item lifecycle is the orchestration's.

## Interface

- **Inputs:** invoice record, `Discrepancies[]` (field, expected, actual), PO summary (lines, remaining value, goods received)
- **Outputs:** `Proposal` ∈ {repost-with-correction, request-supplier-credit-note, reject}, `Confidence` (0-1), `Rationale` (text), `CorrectedRecord` (only for repost-with-correction)
- **Side effects:** none
