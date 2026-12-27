<!-- UIPATH-AUTOMATION-GENOME: process | This file is the specification of a UiPath automation: what it does first, then how it is set up and built.
     To build it, or to change the finished automation, invoke the uipath-genome skill. To change this file, invoke the uipath-planner skill.
     Do NOT execute these steps directly, and do NOT start from a skill it names. -->

# Genome: Invoice Dispatch

> Every weekday morning, turns the day's invoice export into one approval file per invoice and a register of what was filed.

> **This is a UiPath automation blueprint.** Do not execute these steps directly. Build it with the **uipath-genome** skill.

| Status | |
|---|---|
| Written from | the process owner's description, 2026-12-02 |
| Approved | 2026-12-03 by the process owner |
| Built | not yet |
| Deployed | nowhere |
| Lists | written by the build |

## Overview

Finance drops one CSV export of the day's supplier invoices into a shared input folder each morning, about 400 invoices. The automation queues one item per invoice, checks each invoice and writes its approval file into the output folder, then records every filed or rejected invoice as one row of the Excel invoice register. Each invoice succeeds, fails and is retried on its own.

An invoice ends in one of these ways: filed (approval file and register row), rejected (register row with the reason), skipped because its number is already on the queue (counted in the job log), or failed after its retries (recorded as failed on its queue item).

It runs unattended on Orchestrator triggers and needs no application with a user interface.

| Before | During | After |
|---|---|---|
| Finance drops one CSV export of the day's supplier invoices into the input folder each morning | nobody; it runs unattended | finance reads each invoice's status in the register; the approvers pick up the approval files; finance follows up a rejected or failed invoice |

## Workflow

**Steps:** in full

### InvoiceDispatcher

Starts every weekday at 07:00.

1. **Read the day's export** (input: input folder; output: invoice rows): read the newest file ending in `.csv` in the input folder as a table with its header row. If there is none, write a message to the job log and end the run.
2. **Queue the invoices** (input: invoice rows; output: one Invoice_Items item per invoice): add one item per row with the invoice number as its reference; an invoice number already on the queue is skipped and counted in the job log.

### InvoicePerformer

3. **Take the next invoice** (input: Invoice_Items; output: one invoice): take the next item in queue order.
4. **Check the invoice** (input: one invoice; output: approval route): reject it when Supplier is empty, Amount is not a positive number, or DueDate is not a date; otherwise route it to one approver, or two when Amount is above the second-approver amount.
5. **Write the approval file** (input: invoice, approval route, output folder; output: the approval file): write `<InvoiceNumber>.json` into the output folder with the invoice fields and the approval route, replacing a file of the same name. A rejected invoice gets no file.
6. **Hand the invoice to the register** (input: invoice, outcome; output: one Invoice_Register item): add one item with the invoice number, Supplier, Amount, the outcome (Filed or Rejected) and the reason.

### InvoiceReporter

7. **Register the invoice** (input: Invoice_Register, register path; output: one register row): append one row — InvoiceNumber, Supplier, Amount, Outcome, Reason, the date and time — to the register workbook.

## Business Rules

### Step 4: Check the invoice
- If Amount is above the second-approver amount, the approval route says two approvers; otherwise one. It names nobody (D4). The number in Amount is compared as it stands, whatever its Currency (D5). (BR-01)
- An invoice with an empty Supplier, a non-positive Amount or an unreadable DueDate is rejected with the reason. (BR-02)

### Step 7: Register the invoice
- Every invoice taken in step 3 gets exactly one register row, filed or rejected. An invoice that fails after its retries gets none (D3). (BR-03)

## Messages, Files and Reports

- **Approval file:** step 5, one per invoice that passes the check, `<InvoiceNumber>.json` in the output folder; holds the invoice fields and the approval route.
- **Invoice register:** step 7, the Excel workbook at the register path; one row per filed or rejected invoice with InvoiceNumber, Supplier, Amount, Outcome, Reason, the date and time.
- **Log:** a message when the input folder holds no CSV file (step 1); the count of invoice numbers skipped as already queued (step 2).

## Error Handling

| What goes wrong | The item | The run | Who acts | What the next run finds |
|---|---|---|---|---|
| The input folder holds no CSV file (step 1) | none is queued | ends, with a message in the job log | the robot tells nobody beyond the log | the newest CSV file then in the input folder |
| The invoice number is already on the queue (step 2) | the row is skipped | goes on and counts it in the job log | nobody | the item queued the first time, unchanged |
| The invoice fails the check (step 4) | business exception: not retried, recorded with the reason, register row Rejected | goes on | the robot tells nobody; the register row holds the reason | the invoice number on the queue, so it is not queued again (step 2) |
| The output folder cannot be written (step 5) | system exception: retried 2× (CQ5), then failed with the reason; no register row (D3) | goes on; stops after 3 consecutive failures (CQ6) | the robot tells nobody; the failed queue item holds the reason | a failed invoice is not queued again (step 2); items not yet taken stay on the queue |
| The register workbook is locked (step 7) | system exception: retried 2× (CQ5), then failed with the reason; no register row (D3) | goes on; stops after 3 consecutive failures (CQ6) | the robot tells nobody; the failed queue item holds the reason | items not yet taken stay on the queue; a failed register item is not made again |
| Any other failure on an invoice (Global) | system exception for that invoice only: retried 2× (CQ5), then failed with the reason | goes on; stops after 3 consecutive failures (CQ6) | the robot tells nobody; the failed queue item holds the reason | items not yet taken stay on the queue |

## Acceptance Criteria

1. Given an export of three valid invoices, three approval files are written and the register gains three Filed rows.
2. Given an invoice above the second-approver amount, its approval file says two approvers.
3. Given an invoice with an empty Supplier, no approval file is written for it and its register row is Rejected with the reason.
4. Given an export listing one invoice number twice, only one item is queued for it.
5. When the input folder holds no CSV file, the job log says so and nothing is queued.
6. When the register workbook is locked, the register item is retried and the row is appended once the workbook is free.

## Open Decisions

No open decisions.

## Decided

| # | Date | Decision | By | Why |
|---|---|---|---|---|
| D1 | 2026-12-02 | The work is three projects with a queue for each hand-off: InvoiceDispatcher → InvoicePerformer → InvoiceReporter (option B), one invoice per item. | the planner | about 400 invoices a day, each checked and filed independently; finance needs per-invoice status; the register is one workbook written by one process at a time. The export holds one row per invoice and nothing groups them. Recorded as from SDD §10. One job end to end would have no queue, and one process with its own queues would be a single process to operate |
| D2 | 2026-12-03 | The register item also carries Supplier and Amount, and Amount travels through both queues as the text the export holds. | the planner | step 7 writes Supplier and Amount, which the register item did not carry; an Amount that is no number must still reach the check in step 4 |
| D3 | 2026-12-03 | An invoice that still fails after its retries gets no register row; its failed queue item holds the reason. | the process owner | finance looks at the failed items each day |
| D4 | 2026-12-03 | The approval route says one or two approvers and names nobody. | the process owner | finance assigns them |
| D5 | 2026-12-03 | The second-approver amount is compared with Amount as it stands, whatever the Currency. | the process owner | nearly every invoice is in one currency |
| D6 | 2026-12-03 | The three projects are Windows projects in one solution, and each runs one job at a time. | the planner | the folders are on the finance share; one robot covers the day's volume; the register takes one writer at a time |

## Conditions of the Build

- The robot runs in Automation Cloud; its Robot version has not been said.
- The projects go into the folder that holds this genome, with the latest stable package versions.
- No application is in reach, and no robot may be run on one. Whether stand-in files may take the place of the shares and the workbook has not been said.
- Nothing may be created in the tenant.

## Components

| # | Component | Type | Skill | Steps | Notes |
|---|---|---|---|---|---|
| 1 | InvoiceDispatcher | RPA process | `uipath-rpa` | 1–2 | file and table work with no user interface, over an Orchestrator queue |
| 2 | InvoicePerformer | RPA process | `uipath-rpa` | 3–6 | file work per queue item, unattended |
| 3 | InvoiceReporter | RPA process | `uipath-rpa` | 7 | workbook work per queue item; the only writer of the register |

```mermaid
flowchart TB
  C1["⏰ [1] InvoiceDispatcher<br/>reads the day's export"]
  Q1[("Invoice_Items<br/>one invoice to check")]
  C2["🔔 [2] InvoicePerformer<br/>checks and files each invoice"]
  Q2[("Invoice_Register<br/>one invoice to register")]
  C3["🔔 [3] InvoiceReporter<br/>writes the register"]
  C1 -->|"adds invoices"| Q1
  Q1 -->|"takes invoices"| C2
  C2 -->|"adds outcomes"| Q2
  Q2 -->|"takes outcomes"| C3
```

⏰ time trigger, 🔔 queue trigger; arrows point the way the items travel.

## Handoffs

| From | To | Mechanism | Data passed: name, type | Comes back: name, type | Failure behaviour |
|---|---|---|---|---|---|
| InvoiceDispatcher | InvoicePerformer | queue item on `Invoice_Items` | InvoiceNumber: text, Supplier: text, Amount: text, Currency: text, DueDate: text | nothing | the performer retries a system exception 2× (CQ5), then the item is failed; a business exception is not retried |
| InvoicePerformer | InvoiceReporter | queue item on `Invoice_Register` | InvoiceNumber: text, Supplier: text, Amount: text, Outcome: text, Reason: text | nothing | the reporter retries 2× (CQ5), then the item is failed and the invoice has no register row (D3) |

## Target Applications

| Application | Reached by | Notes |
|---|---|---|
| Shared file folders | files on the finance share | source and destination: input, output and register folders |
| CSV file | file | source data: one export per day, header row: InvoiceNumber, Supplier, Amount, Currency, DueDate |
| Excel workbook | file | output: the invoice register, written as a file; no Excel installation is needed on the robot |

## Platform Dependencies

### Queues

| Queue | One item is | Item fields | Unique reference | Retries | Retention | Added by | Worked by |
|---|---|---|---|---|---|---|---|
| Invoice_Items | one invoice of the export | InvoiceNumber: text, Supplier: text, Amount: text, Currency: text, DueDate: text | the invoice number | Configuration Question 5 | — | step 2 | steps 3–6 |
| Invoice_Register | one invoice filed or rejected | InvoiceNumber: text, Supplier: text, Amount: text, Outcome: text, Reason: text | the invoice number | Configuration Question 5 | — | step 6 | step 7 |

### Assets

| Asset | Type | Value | Used by | Purpose |
|---|---|---|---|---|
| Invoice_InputFolder | Text | Configuration Question 1 | step 1 | Folder the daily export arrives in |
| Invoice_OutputFolder | Text | Configuration Question 2 | step 5 | Folder the approval files are written to |
| Invoice_RegisterPath | Text | Configuration Question 3 | step 7 | Path of the invoice register workbook |

### Triggers

| Trigger | Starts | Kind | When | Runners |
|---|---|---|---|---|
| InvoiceDispatcher_Weekdays | InvoiceDispatcher | time | every weekday at 07:00, in the time zone of Configuration Question 7 | 1 |
| Invoice_Items_Added | InvoicePerformer | queue | items on `Invoice_Items` | 1 |
| Invoice_Register_Added | InvoiceReporter | queue | items on `Invoice_Register` | 1 |

## Configuration Questions

1. Which folder does the daily invoice export arrive in? (setting; default: the finance share's `Invoices\Inbox` folder)
2. Which folder receives the approval files? (setting; default: the finance share's `Invoices\Approval` folder)
3. Where is the invoice register workbook? (setting; default: the finance share's `Invoices\Register.xlsx`)
4. Above which amount does an invoice need a second approver? (constant; default: 5000.00)
5. How many times is a failed invoice retried? (constant; default: 2)
6. After how many consecutive failures does a run stop? (constant; default: 3)
7. In which time zone does the 07:00 weekday trigger run? (setting; default: the tenant's time zone)

## Transactional Shape

### Flow 1 — one invoice: InvoiceDispatcher → InvoicePerformer → InvoiceReporter

**Unit of work:** one invoice; reference the invoice number, unique per invoice; fields InvoiceNumber, Supplier, Amount, Currency, DueDate; about 400 a day, queued once every weekday morning.
**Decided:** B, one invoice — the SDD §10: InvoiceDispatcher → InvoicePerformer → InvoiceReporter (D1)
**Step groups:** per item: steps 3–6; per register item: step 7
**Outcomes:** success: the approval file is written and the invoice handed to the register, the item recorded as done, register row Filed; business exception: the step 4 rule BR-02, no retry, the item recorded with the reason, register row Rejected, the run continues; system exception: every other failure (steps 5 and 7 included), retried 2× (CQ5), then recorded as failed with the reason, the run stops after 3 consecutive (CQ6). Each invoice is traced by the status and history of its queue items under its number, and by its register row.

## Deployment

- **Packaging and route:** one solution: InvoiceDispatcher, InvoicePerformer and InvoiceReporter.
- **Entry points:** each process's main workflow, run with no arguments; its outputs are the side effects in the Workflow. The Triggers table says what starts it.
- **Runtime:** Windows, unattended.
- **Kept out of the logs:** none.

## Record of the Build

Not built yet.
