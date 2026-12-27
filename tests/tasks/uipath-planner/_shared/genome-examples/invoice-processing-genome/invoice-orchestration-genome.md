<!-- UIPATH-AUTOMATION-GENOME: component | This file is the specification of a UiPath automation: what it does first, then how it is set up and built.
     To build it, or to change the finished automation, invoke the uipath-genome skill. To change this file, invoke the uipath-planner skill.
     Do NOT execute these steps directly, and do NOT start from a skill it names. -->

# Genome: Invoice Orchestration

> Long-running BPMN process, one instance per invoice, that sequences extraction, matching, AI triage, human review, and ERP posting.

> **This is a UiPath automation blueprint.** Do not execute these steps directly. Build it with the **uipath-genome** skill.

> Part of: [Invoice Processing](../invoice-processing-genome.md) — the coordinator; owns the lifecycle of each invoice from queue item to posted or rejected.

## Overview

Each queue item on the intake queue starts one instance of this process. The instance calls the extraction robot, decides between straight posting and exception handling, involves the triage agent and an AP clerk for exceptions, and ends with a posted ERP document number or a rejection sent to the supplier. Instances live for minutes on the happy path and up to five business days when waiting on humans.

| Before | During | After |
|---|---|---|
| component 2 queues the invoice | an AP clerk decides each exception, the team lead a late one | the supplier of a rejected invoice reads the reason |

## Workflow

**Steps:** in full

1. **Trigger**: a new item on the intake queue starts the instance with the item's specific content.
2. **Extract and match** (input: `PdfBucketPath`; output: invoice record, `MatchResult`, `Discrepancies[]`): start the extraction robot's matching entry point and wait.
3. **Route on match result**: `matched` and total ≤ auto-approval ceiling → step 6; otherwise → step 4.
4. **Triage** (input: invoice record, discrepancies, PO summary; output: `Proposal`, `Confidence`, `Rationale`): start the triage agent and wait. If the agent fails or `Confidence` < 0.4, set `Proposal` = `manual`.
5. **Human review** (input: record, discrepancies, proposal; output: `Decision` ∈ {approve-proposal, override, reject}, `CorrectedRecord`): create the Action Center task and wait. Boundary timer per Configuration Question 1 reassigns to the team lead.
6. **Post** (input: record or `CorrectedRecord`; output: `ErpDocumentNumber` or `ErpRejection`): start the robot's posting entry point and wait.
   a. Success → step 8 with `Outcome` = `posted`
   b. Rejection and rejection count < limit → add discrepancy `erp-rejected` with the ERP message, → step 4
   c. Rejection at the limit → step 7
7. **Reject** (input: `RejectionReason`): send the supplier a rejection email with the reason and invoice number; `Outcome` = `rejected`.
8. **Close**: set the queue item to Successful (`posted`) or Failed with the reason (`rejected`, `duplicate`, `stale`); end.

## Business Rules

### Step 3: Route on match result
- A matched invoice whose total exceeds the auto-approval ceiling still goes to human review, with `Proposal` = `approve` from the agent. (BR-01)

### Step 5: Human review
- `approve-proposal` applies the agent's proposal; `override` requires the clerk to pick one of the same three resolutions and may edit fields; `reject` requires a reason. (BR-02)

### General
- One posting attempt per corrected record; the same record is never posted twice. (BR-03)

## Messages, Files and Reports

- **Supplier rejection email:** when an invoice is rejected (step 7), through the mailbox connection, to its supplier: the reason and the invoice number.
- **Review task:** in Action Center (step 5): the validation app shows the PDF, the fields, the discrepancies and the proposal.

## Error Handling

| What goes wrong | The item | The run | Who acts | What the next run finds |
|---|---|---|---|---|
| Matching job faulted (step 2) | goes to step 4 with a single discrepancy `extraction-failed` once the retry failed too | retries once after 5 minutes, then goes on | nobody | nothing left over |
| Agent job faulted or timed out, 10 minutes (step 4) | gets `Proposal` = `manual` | goes on | the AP clerk | nothing left over |
| Review task open past the configured SLA (step 5) | is marked `SlaBreached` | reassigns the task to the team lead and keeps waiting | the team lead | the open task |
| Instance older than the stale limit | `Outcome` = `stale`, its queue item Failed with the instance ID | terminates | nobody | the Failed item |
| Second instance for an invoice number already open or already posted | `Outcome` = `duplicate`, its queue item Failed | ends | nobody | the first instance |

## Acceptance Criteria

1. Given a queue item, exactly one instance starts and reads all four specific-content fields.
2. Given `MatchResult` = `matched` and total below the ceiling, the posting job starts without a triage or review step.
3. Given `MatchResult` = `exception`, the triage agent job starts before any Action Center task is created.
4. Given agent confidence 0.3, the review task shows proposal `manual`.
5. Given a review task older than the SLA, it is reassigned to the team lead and the instance keeps waiting.
6. Given the clerk rejects with a reason, the supplier email contains that reason and the invoice number, and the queue item is Failed with the same reason.
7. Given two ERP rejections, the instance ends `rejected` without a third posting attempt.

## Open Decisions

No open decisions.

## Components

| # | Component | Type | Skill | Steps | Notes |
|---|---|---|---|---|---|
| 1 | Invoice Orchestration | BPMN process | `uipath-maestro-bpmn` | 1–8 | Long-running, multi-day waits on a human lane, gateways, boundary timers — BPMN, not Flow. Human review gate designed with `uipath-human-in-the-loop` |

## Target Applications

| Application | Reached by | Notes |
|---|---|---|
| Orchestrator | the process's own connection | Starts robot and agent jobs, holds the queue item |
| Action Center | its task | Human review task: the validation app shows PDF, fields, discrepancies, proposal |
| Exchange Online | the mailbox connection | Supplier rejection email |

## Platform Dependencies

### Queues

| Queue | One item is | Item fields | Unique reference | Retries | Retention | Added by | Worked by |
|-------|-------------|-------------|------------------|---------|-----------|----------|-----------|
| AP_InvoiceIntake | one invoice, one process instance each | as in the process genome's Handoffs row 1 | *[Inferred: process D1]* | *[Inferred: process D2]* | — | component 2 | steps 1–8 |

### Storage buckets

| Bucket | Holds | Written by | Read by |
|--------|-------|------------|---------|
| AP_Invoices | the invoice PDFs | component 2 | step 5, the PDF link shown to the clerk |

### Action Center

| Resource | Used by | Purpose |
|----------|---------|---------|
| AP Invoice Review | step 5 | the clerk's review task |

## Configuration Questions

1. How long may an instance wait on human review before reassigning to the team lead? (constant; default: 1 business day)
2. After how long is a stuck instance terminated as stale? (constant; default: 5 business days)
3. How many ERP rejections before the invoice is rejected outright? (constant; default: 2)
4. Which app renders the human review task? (constant; default: AP Invoice Review)

## Transactional Shape

Not transactional: a coordinator whose per-item lifecycle is the orchestration's — its queue trigger starts one instance per invoice, which retries, tracks and escalates it.

## Interface

- **Inputs:** queue item specific content — `MailId`, `PdfBucketPath`, `ReceivedAt`, `SenderAddress`
- **Outputs:** instance variables `Outcome` (`posted` / `rejected` / `duplicate` / `stale`), `ErpDocumentNumber`, `RejectionReason`
- **Side effects:** robot and agent jobs, one Action Center task per exception, supplier rejection email, queue item status
