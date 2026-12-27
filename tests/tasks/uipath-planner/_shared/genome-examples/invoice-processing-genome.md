<!-- UIPATH-AUTOMATION-GENOME: process | This file is the specification of a UiPath automation: what it does first, then how it is set up and built.
     To build it, or to change the finished automation, invoke the uipath-genome skill. To change this file, invoke the uipath-planner skill.
     Do NOT execute these steps directly, and do NOT start from a skill it names. -->

# Genome: Invoice Processing

> End-to-end accounts-payable intake: receive supplier invoices, extract and validate their data, triage exceptions with an AI agent and human reviewers, and post approved invoices to the ERP.

> **This is a UiPath automation blueprint.** Do not execute these steps directly. Build it with the **uipath-genome** skill.

| Status | |
|---|---|
| Written from | the request of Accounts Payable to automate the intake, matching and posting of supplier invoices |
| Approved | not yet |
| Built | not yet |
| Deployed | nowhere |
| Lists | written by the build |

## Overview

Accounts Payable receives roughly 400 supplier invoices a day as PDF attachments in a shared mailbox. Each invoice must be matched to a purchase order, checked against vendor and amount limits, and posted to the ERP within two business days. Today clerks do this by hand; invoices without a PO or with mismatched totals stall for a week.

The automated process runs as one long-running BPMN process per invoice. An RPA robot extracts the invoice fields and performs the three-way match. Clean invoices post straight to the ERP. Invoices that fail a rule go to an AI agent that classifies the exception and proposes a resolution; the agent's proposal is confirmed or overridden by an AP clerk in Action Center before posting or rejection. The process is complete when the invoice is either posted with an ERP document number or rejected with a reason sent to the supplier.

| Before | During | After |
|---|---|---|
| suppliers mail their invoices as PDF attachments to the shared AP mailbox | an AP clerk confirms or overrides the agent's proposal on each exception invoice in Action Center, within 1 business day per task; the AP team lead takes over a task that is late | the supplier of a rejected invoice reads the reason; the AP team lead reads the daily failure digest |

## Process Map

1. **Intake** — component 2 (intake entry point): every 15 minutes, new mailbox attachments become queue items; each item starts one instance of component 1.
2. **Extract and match** — component 1 invokes component 2 (matching entry point): fields extracted, PO looked up, three-way match evaluated; exits with `matched` or `exception` plus the discrepancy list.
3. **Post** — on `matched`, component 1 invokes component 2 (posting entry point); exits when an ERP document number is returned.
4. **Triage** — on `exception`, component 1 invokes component 3 with the invoice record and discrepancies; exits with a proposed resolution (`repost-with-correction`, `request-supplier-credit-note`, `reject`) and a confidence score.
5. **Human review** — component 1 creates an Action Center task for the AP clerk carrying the invoice, the discrepancies, and the agent's proposal; exits when the clerk submits `Approve proposal`, `Override`, or `Reject`.
6. **Resolve** — component 1 routes: approved or overridden `repost-with-correction` → step 3 with the corrected fields; `request-supplier-credit-note` or `reject` → supplier notification and close.

```mermaid
flowchart TB
  R["⏰ [2] Extraction and Matching<br/>reads the mailbox every 15 min;<br/>extracts fields, three-way<br/>matches against SAP, posts<br/>approved invoices"]
  Q[("AP_InvoiceIntake<br/>one item per received invoice")]
  O["🔔 [1] Invoice Orchestration<br/>one instance per invoice;<br/>triage, human review, posting"]
  A["[3] Exception Triage Agent<br/>classifies match failures,<br/>proposes a resolution"]
  R -->|"adds an item per invoice"| Q
  Q -->|"starts one instance<br/>per item"| O
  O -->|"matching, posting<br/>(start job)"| R
  O -->|"triage (agent job)"| A
```

Legend: ⏰ time trigger · 🔔 queue trigger · no mark: invoked by another component. Solid arrow: adds to or takes from a queue, or calls a component; dotted arrow: a handoff through a file or mail.

## Business Rules

### General
- Every invoice needs a PO. An invoice without a PO number, or whose PO is not open, is an exception, never an auto-reject. (BR-01)
- Auto-approval requires all of: vendor active in SAP, PO open with sufficient remaining value, every line within tolerance, total ≤ the auto-approval ceiling, no duplicate (vendor + invoice number) in SAP. (BR-02)
- The agent proposes; a human decides. No exception invoice is posted or rejected without an AP clerk's decision. (BR-03)
- An invoice is posted at most once. A second posting attempt after an ERP rejection requires a corrected record. (BR-04)

## Messages, Files and Reports

- **Supplier notification:** a rejection email with the reason and the invoice number, when an invoice is rejected (component 1, step 7).
- **Daily failure digest:** to the AP team lead by email (Configuration Question 5): the invoices whose review is late and the ones closed as `stale`.
- **Alert:** to the AP team lead, when a process instance times out waiting for component 2.

## Error Handling

| What goes wrong | The item | The run | Who acts | What the next run finds |
|---|---|---|---|---|
| Component 2 unavailable (no robot, licence exhausted) | waits: its queue item stays `New`, so nothing is lost | process instances time out after 4 hours and raise an alert | the AP team lead | the queue item |
| Component 3 unavailable | goes to human review with proposal `manual`, without a suggestion | goes on | the AP clerk | nothing left over |
| Human review late (1 business day) | its task is reassigned to the team lead and the invoice is added to the daily digest | goes on waiting | the AP team lead | the open task |
| Process instance stuck longer than 5 business days | its queue item is marked Failed with the instance ID and the invoice is listed in the digest | the instance is terminated with reason `stale` | the AP team lead | the Failed item |
| Duplicate queue item for the same mail ID | closed as `duplicate` | the second instance detects the existing invoice in SAP, or an open instance for the same invoice number, and closes itself | nobody | one posted invoice |

## Acceptance Criteria

1. Given a PDF invoice arrives in the AP mailbox, a queue item exists within 15 minutes and exactly one process instance starts for it.
2. Given a clean invoice (active vendor, open PO, lines within tolerance, total below the ceiling), the invoice is posted in SAP with a document number and the instance completes without any Action Center task.
3. Given an invoice whose total exceeds the PO remaining value by more than the tolerance, an Action Center task is created carrying the discrepancy and an agent proposal, and no posting happens before the clerk decides.
4. Given the clerk approves a `repost-with-correction` proposal, the corrected record is posted and the ERP document number appears on the instance.
5. Given the clerk chooses Reject, the supplier receives a rejection email with the reason and the instance completes as rejected.
6. Given the agent is unavailable, the Action Center task is still created with proposal `manual`.
7. Given SAP rejects a posting as duplicate, the instance returns to triage once, and a second rejection ends as Reject with a supplier notification.
8. Given a review task open longer than one business day, the task is reassigned to the team lead and the invoice appears in the next daily digest.

## Open Decisions

1. What makes an invoice unique in the intake queue? (reading; answered by: whoever knows the process; reading: the mail ID, since every item carries `MailId` and a failed item cites it, and no other reference is given) — Platform Dependencies, Queues, and the `AP_InvoiceIntake` rows of components 1 and 2
2. How many times does Orchestrator retry a failed intake queue item? (run behaviour; answered by: the process owner; recommended: retries every failed item twice, as Handoffs row 1 states; builds now: two retries) — Platform Dependencies, Queues, and the `AP_InvoiceIntake` rows of components 1 and 2
3. What are the two intake triggers called, and does intake run on a schedule as well as a queue trigger? (reading; answered by: whoever knows the process; reading: a 15-minute schedule named AP intake schedule and a queue trigger named AP intake queue trigger, since the description names neither) — Platform Dependencies, Triggers
4. How many runners do the two intake triggers use? (reading; answered by: whoever knows the process; reading: one runner for the schedule and the platform default for the queue trigger, since none is stated) — Platform Dependencies, Triggers

## Components

| # | Component | Type | Skill | Steps | Notes |
|---|---|---|---|---|---|
| 1 | Invoice Orchestration | BPMN process | `uipath-maestro-bpmn` | 1–8: [its genome](invoice-processing-genome/invoice-orchestration-genome.md) | One instance per invoice; sequences extraction, matching, triage, human review, posting. BPMN, not Flow: long-running, with multi-day waits on people |
| 2 | Invoice Extraction and Matching | RPA process | `uipath-rpa` | 1–9: [its genome](invoice-processing-genome/invoice-extraction-genome.md) | Reads the mailbox, extracts fields with Document Understanding, three-way matches against SAP, posts approved invoices |
| 3 | Exception Triage Agent | Agent | `uipath-agents` | 1–5: [its genome](invoice-processing-genome/exception-triage-agent-genome.md) | Classifies match failures and proposes a resolution with a confidence score. Advisory only: every proposal is confirmed by an AP clerk |

The BPMN process references the robot's entry point and the agent by name (Handoffs row 1), so the robot and the agent are built first, then the process, then the wiring.

## Handoffs

| From | To | Mechanism | Data passed: name, type | Comes back: name, type | Failure behaviour |
|---|---|---|---|---|---|
| Component 2 (intake entry point) | Component 1 | Queue item on `AP_InvoiceIntake`; queue trigger starts one process instance per item | `MailId`, `PdfBucketPath`, `ReceivedAt`, `SenderAddress` | nothing | Queue item retried 2× by Orchestrator, then Failed with the mail ID in the reason |
| Component 1 | Component 2 (matching) | Start job, wait for completion | `PdfBucketPath` | invoice record (`VendorId`, `VendorName`, `InvoiceNumber`, `InvoiceDate`, `PoNumber`, line items, `Subtotal`, `Tax`, `Total`, `Currency`), `MatchResult` (`matched` / `exception`), `Discrepancies[]` (field, expected, actual) | Job faulted → retry once after 5 minutes, then route to Triage with a single discrepancy `extraction-failed` |
| Component 1 | Component 3 | Agent job | Invoice record, `Discrepancies[]`, PO summary | `Proposal`, `Confidence`, `Rationale`, `CorrectedRecord` | Agent unavailable or confidence below 0.4 → proposal `manual`, straight to Human review |
| Component 1 | Component 2 (posting) | Start job, wait for completion | Invoice record (possibly corrected) | `ErpDocumentNumber` or `ErpRejection` | ERP rejects (duplicate or locked period) → Discrepancy `erp-rejected` with the ERP message, back to Triage; second rejection → Reject and notify supplier |
| Component 1 | AP clerk | Action Center task (Validation app) | Invoice record, discrepancies, agent proposal and rationale, PDF link | `Decision`, `CorrectedRecord` | Task not completed within 1 business day → reassign to team lead and flag SLA breach |

## Target Applications

| Application | Reached by | Notes |
|---|---|---|
| Shared AP mailbox (Exchange Online) | its Integration Service connection | Invoice intake channel: PDFs arrive as attachments |
| Document Understanding | its activities | Invoice field extraction with the pre-trained invoice model |
| SAP S/4HANA | the SAP GUI | Purchase orders (read), invoice posting (write); UI targets: the production SAP |
| Orchestrator | the robot's connection | Queues, assets, storage, persistence |

## Platform Dependencies

### Queues

| Queue | One item is | Item fields | Unique reference | Retries | Retention | Added by | Worked by |
|-------|-------------|-------------|------------------|---------|-----------|----------|-----------|
| AP_InvoiceIntake | one received invoice | as in Handoffs row 1: `MailId`, `PdfBucketPath`, `ReceivedAt`, `SenderAddress` | *[Inferred: D1]* | *[Inferred: D2]* | — | component 2 | component 1, one instance per item |

### Credentials

| Asset | Account or persona | Signs in to | Used by |
|-------|--------------------|-------------|---------|
| SAP_AP_Robot | the robot's SAP account | SAP GUI | component 2 |

### Storage buckets

| Bucket | Holds | Written by | Read by |
|--------|-------|------------|---------|
| AP_Invoices | the invoice PDFs and the extraction JSON | component 2 | components 1 and 3, and the clerk's review |

### Connections

| Connection | Connector | Signs in as | Used by |
|------------|-----------|-------------|---------|
| AP_Mailbox | Exchange Online | the shared AP mailbox | component 2 |

### Triggers

| Trigger | Starts | Kind | When | Runners |
|---------|--------|------|------|---------|
| AP intake schedule *[Inferred: D3]* | component 2's intake entry point | Time | every 15 minutes | 1 *[Inferred: D4]* |
| AP intake queue trigger *[Inferred: D3]* | component 1 | Queue | `AP_InvoiceIntake` | *[Inferred: D4]* |

### Action Center

| Resource | Used by | Purpose |
|----------|---------|---------|
| AP Invoice Review | component 1 | the clerk's review task |

## Configuration Questions

1. Which mailbox receives supplier invoices? (setting; default: ap-invoices@contoso.com, folder Inbox/Suppliers)
2. What is the auto-approval ceiling above which every invoice needs human review even when matched? (constant; default: €25,000)
3. What tolerance applies to line and total mismatches before an exception is raised? (constant; default: 1% or €5, whichever is greater)
4. Below which agent confidence does the proposal skip straight to human review as `manual`? (constant; default: 0.4)
5. Who receives the daily failure digest? (setting; default: ap-lead@contoso.com)
6. Which SAP company codes are in scope? (setting; default: 1000, 2000)

## Transactional Shape

Not transactional: a coordinator whose per-item lifecycle is the orchestration's — component 1's queue trigger starts one process instance per invoice on `AP_InvoiceIntake`, and that instance retries, tracks and escalates its invoice; component 2's matching and posting entry points and component 3 run one invoice's work per job component 1 starts.

## Deployment

- **Packaging and route:** one solution `InvoiceProcessing` (`uipath-solution`) containing the three projects; the queue, bucket, asset and connection declared as solution resources.
- **Entry points:** component 2's intake entry point and component 1; components 2 (matching, posting) and 3 started only by component 1; how each starts: Platform Dependencies, Triggers.
- **Runtime:** component 2 on Windows, unattended; components 1 and 3 serverless.
- **Kept out of the logs:** none.

## Record of the Build

Not built yet.
