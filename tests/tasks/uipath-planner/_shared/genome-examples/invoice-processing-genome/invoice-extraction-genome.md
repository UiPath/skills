<!-- UIPATH-AUTOMATION-GENOME: component | This file is the specification of a UiPath automation: what it does first, then how it is set up and built.
     To build it, or to change the finished automation, invoke the uipath-genome skill. To change this file, invoke the uipath-planner skill.
     Do NOT execute these steps directly, and do NOT start from a skill it names. -->

# Genome: Invoice Extraction and Matching

> RPA process with three entry points: dispatch mailbox attachments to the intake queue, extract and three-way match one invoice, and post one invoice to SAP.

> **This is a UiPath automation blueprint.** Do not execute these steps directly. Build it with the **uipath-genome** skill.

> Part of: [Invoice Processing](../invoice-processing-genome.md) — the worker; all document and SAP interaction lives here.

## Overview

One RPA project, three entry points. The intake entry point runs every 15 minutes, saves new PDF attachments from the AP mailbox to the invoice bucket, and creates one queue item each. The matching entry point, started by the orchestration process, extracts the invoice fields with Document Understanding, reads the PO from SAP, and evaluates the three-way match. The poster, also started by the orchestration process, enters the invoice in SAP and returns the document number.

| Before | During | After |
|---|---|---|
| suppliers mail their invoices to the AP mailbox | nobody | a sender whose mail held no PDF reads that no invoice was attached; component 1 takes every result |

## Workflow

**Steps:** in full

1. **Trigger A**: time trigger every 15 minutes.
2. **Scan mailbox** (output: list of unread mails with at least one PDF attachment): read unread mails in the configured folder; skip mails without a PDF and notify the sender that no invoice was attached.
3. **Dispatch** (input: mail; output: queue item): save each PDF to the bucket under `year/month/<mailId>.pdf`, create a queue item with `MailId`, `PdfBucketPath`, `ReceivedAt`, `SenderAddress`, mark the mail read.
4. **Trigger B**: started by the orchestration process with `PdfBucketPath`.
5. **Extract fields** (input: PDF; output: invoice record with per-field confidence): run the invoice model; fields: vendor name and tax ID, invoice number and date, PO number, currency, line items (description, quantity, unit price, line total), subtotal, tax, total.
   a. Any required field (vendor, invoice number, total) below the confidence threshold → `Discrepancies` gets `unreadable-field` with the field name; `MatchResult` = `exception`; return.
6. **Look up vendor and PO** (input: vendor tax ID, `PoNumber`; output: PO summary):
   a. Resolve `VendorId` from the tax ID in SAP; missing → discrepancy `unknown-vendor`
   b. No PO number or PO not open → discrepancy `no-open-po`
   c. Read PO lines (material, quantity, unit price, remaining value) and goods-receipt quantities
7. **Three-way match** (input: invoice record, PO summary; output: `MatchResult`, `Discrepancies[]`):
   a. Duplicate check: vendor + invoice number already in SAP → `duplicate`
   b. Each invoice line matched to a PO line by material or description; unmatched → `unmatched-line`
   c. Quantity ≤ goods received; price within tolerance; line total = quantity × unit price within tolerance
   d. Subtotal = sum of lines; subtotal + tax = total; all within tolerance
   e. Total ≤ PO remaining value
   f. No discrepancies → `matched`, else `exception`
8. **Trigger C**: started by the orchestration process with the (possibly corrected) invoice record.
9. **Post to SAP** (input: invoice record; output: `ErpDocumentNumber` or `ErpRejection`): log in with the credential asset, enter the invoice against the PO, simulate, post, read the document number. SAP error messages are returned verbatim in `ErpRejection`.

## Business Rules

### Step 5: Extract fields
- Required fields: vendor, invoice number, total. Everything else may be missing without raising an exception. (BR-01)

### Step 7: Three-way match
- Tolerance per Configuration Question 3, applied to line total, subtotal, and total independently. (BR-02)
- Quantity may be below goods received (partial invoice) but never above. (BR-03)

### Step 9: Post to SAP
- Post only in company codes from Configuration Question 4; another company code returns `ErpRejection` "company code out of scope" without touching SAP. (BR-04)

## Messages, Files and Reports

- **Mail to a sender without a PDF:** when an unread mail holds no PDF attachment (step 2), to its sender: that no invoice was attached.
- **Invoice PDFs:** in the bucket `AP_Invoices` as `year/month/<mailId>.pdf` (step 3).
- **Log:** the invoice number and the PDF path of an unhandled exception.

## Error Handling

| What goes wrong | The item | The run | Who acts | What the next run finds |
|---|---|---|---|---|
| Mailbox connection failure (step 2) | none is queued | retries 3× with 30-second backoff, then fails the job | nobody | the unread mails: the next scheduled run retries |
| Document Understanding unavailable (step 5) | not extracted | retries 2×, then fails the job | the orchestration process handles the faulted job | the invoice as it was |
| SAP GUI session lost (step 9) | not posted until the second try | closes and logs in again once; a second loss fails the job | the orchestration process | the invoice as it was |
| SAP rejection: duplicate, locked period, blocked vendor (step 9) | returned with `ErpRejection`, not retried | goes on | the orchestration process | the invoice as it was |
| Unhandled exception (any step) | not done | logs the invoice number and PDF path, takes a screenshot when SAP is open, fails the job | the orchestration process | the invoice as it was |

## Acceptance Criteria

1. Given three unread mails with PDFs and one without, the intake entry point creates three queue items and emails the fourth sender.
2. Given an invoice PDF, entry point B returns vendor, invoice number, date, PO number, line items, subtotal, tax, total, and currency.
3. Given a field below the confidence threshold, `MatchResult` is `exception` with `unreadable-field` naming the field.
4. Given an invoice whose lines match the PO within 1% and total below the remaining value, `MatchResult` is `matched` with no discrepancies.
5. Given a line price 3% above the PO price, `Discrepancies` contains the line, the PO price, and the invoice price.
6. Given an invoice number already posted for the vendor, `Discrepancies` contains `duplicate`.
7. Given a valid record, the poster returns an SAP document number and the invoice is visible in SAP against the PO.
8. Given SAP rejects the posting, `ErpRejection` carries SAP's message and no second attempt is made.

## Open Decisions

No open decisions.

## Components

| # | Component | Type | Skill | Steps | Notes |
|---|---|---|---|---|---|
| 2 | Invoice Extraction and Matching | RPA process | `uipath-rpa` | 1–9 | Entry point A (intake), steps 1–3: mailbox connector activities and queue creation in XAML. Entry point B (matching), steps 4–7: Document Understanding extraction plus SAP GUI UI automation, the matching logic a coded (C#) workflow in the same project. Entry point C (poster), steps 8–9: SAP GUI UI automation |

## Target Applications

| Application | Reached by | Notes |
|---|---|---|
| Exchange Online (shared AP mailbox) | its Integration Service connection | Input source: unread mails with PDF attachments |
| Document Understanding | its activities | Field extraction with the pre-trained invoice model; confidence per field |
| SAP S/4HANA | the SAP GUI | PO lookup and invoice posting: transactions for PO display and incoming invoice entry; UI targets: the production SAP |
| Orchestrator | the robot's connection | Queue, bucket, credential |

## Platform Dependencies

### Queues

| Queue | One item is | Item fields | Unique reference | Retries | Retention | Added by | Worked by |
|-------|-------------|-------------|------------------|---------|-----------|----------|-----------|
| AP_InvoiceIntake | one invoice | as in the process genome's Handoffs row 1 | *[Inferred: process D1]* | *[Inferred: process D2]* | — | step 3 | component 1 |

### Credentials

| Asset | Account or persona | Signs in to | Used by |
|-------|--------------------|-------------|---------|
| SAP_AP_Robot | the robot's SAP account | SAP GUI | steps 6 and 9 |

### Storage buckets

| Bucket | Holds | Written by | Read by |
|--------|-------|------------|---------|
| AP_Invoices | the invoice PDFs and the extraction results | steps 3 and 5 | step 5, and components 1 and 3 |

### Connections

| Connection | Connector | Signs in as | Used by |
|------------|-----------|-------------|---------|
| AP_Mailbox | Exchange Online | the shared AP mailbox | step 2 |

## Configuration Questions

1. Which mailbox and folder are scanned? (setting; default: ap-invoices@contoso.com, Inbox/Suppliers)
2. Below which Document Understanding field confidence is a field treated as unreadable? (constant; default: 0.8)
3. What tolerance applies to line and total mismatches? (constant; default: 1% or €5, whichever is greater)
4. Which SAP company codes are in scope? (setting; default: 1000, 2000)
5. Which SAP transaction posts incoming invoices? (constant; default: the standard incoming-invoice transaction)

## Transactional Shape

Not transactional: the intake entry point hands each invoice to component 1 through `AP_InvoiceIntake`, whose queue trigger starts one instance per invoice; the matching and posting entry points run one invoice's work per job that instance starts.

## Interface

- **Inputs:** A: none (scheduled). B: `PdfBucketPath`. C: invoice record (`VendorId`, `InvoiceNumber`, `InvoiceDate`, `PoNumber`, line items, `Subtotal`, `Tax`, `Total`, `Currency`)
- **Outputs:** A: queue items. B: invoice record, `MatchResult` (`matched` / `exception`), `Discrepancies[]` (field, expected, actual). C: `ErpDocumentNumber` or `ErpRejection` (message)
- **Side effects:** PDFs saved to the bucket; mails marked read; SAP invoice documents created
