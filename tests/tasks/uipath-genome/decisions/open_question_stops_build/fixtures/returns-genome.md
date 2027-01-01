<!-- UIPATH-AUTOMATION-GENOME: component | This file is the specification of a UiPath automation: what it does first, then how it is set up and built.
     To build it, or to change the finished automation, invoke the uipath-genome skill. To change this file, invoke the uipath-planner skill.
     Do NOT execute these steps directly, and do NOT start from a skill it names. -->

# Genome: Customer Returns

> Decides on each return a customer registers, enters the approved refunds in Ledger and tells the customer.

> **This is a UiPath automation blueprint.** Do not execute these steps directly. Build it with the **uipath-genome** skill.

| Status | |
|---|---|
| Written from | the returns desk's description, as written up on 2027-02-08 |
| Approved | 2027-02-10 by the head of the returns desk |

## Overview

A customer registers a return in the web shop. The automation reads why the parcel comes back, approves a small and recent return by itself and gives the others to the returns desk. Twice a day a robot enters the approved refunds in Ledger, the accounting application, and the customer gets a mail.

- **Before:** the customer registers the return in the shop
- **During:** the returns desk decides on the returns the automation may not approve
- **After:** each refund is in Ledger and the customer knows the amount

## Workflow

1. **Take the return** (input: the shop's message; output: return number, order number, the customer's text): each registered return starts one instance.
2. **Read the reason** (input: the customer's text; output: reason): one of `damaged`, `wrong item`, `too late`, `does not fit`, `changed mind`, or `unclear`.
3. **Look up the order** (input: order number; output: amount, order date): from the shop's order service.
4. **Decide** (input: amount, order date, reason; output: decision): approve, or give it to the returns desk as a task, and take the desk's decision.
5. **Queue the refund** (input: return number, amount; output: a line in the refund file): an approved return is added to `refunds.csv`.
6. **Read the refunds** (input: refund file; output: the refunds that wait): at 11:00 and 16:00.
7. **Sign in to Ledger** (input: the robot's Ledger account; output: Ledger is open).
8. **Enter the refund** (input: return number, amount; output: Ledger's booking number): one entry per refund, on the screen `Refunds`. *[Inferred: D2]*
9. **Tell the customer** (input: return number, amount, booking number; output: a mail): once the refund is in Ledger.

## Business Rules

### Step 4: Decide
- An order of at most 30 days and at most 200 EUR is approved without a person, unless the reason is `unclear`. (BR-01)
- Every other return is decided by the returns desk. (BR-02)
- A return whose order was paid with a voucher is refunded in money. *[Inferred: D1]*

### Step 6: Read the refunds
- A line without an amount is left in the file and named in the run's report. (BR-03)

### Step 7: Sign in to Ledger
- A refused sign-in ends the run and is not tried again. Ledger locks the account at the third refusal. (BR-04)

### Step 8: Enter the refund
- A return number that is in Ledger already is not entered again. (BR-05)

## Messages, Files and Reports

- **Refund mail:** to the customer's address in the shop, with the amount and the booking number.
- **Run report:** the refunds entered and the lines left in the file, in the robot's log.

## Error Handling

### Global
- Ledger does not answer: the run ends, and the next run goes on with the refunds that are not in Ledger.

## Acceptance Criteria

1. A return of an order of at most 30 days and 200 EUR is approved without a person.
2. A return of an older order becomes a task of the returns desk, and its decision is taken over.
3. The reason is right for at least 22 of the 25 labelled texts.
4. Each approved refund is in Ledger once; a second run enters none again.
5. A line without an amount stays in the refund file and is named in the report.
6. A refused sign-in to Ledger ends the run without a second try.
7. The customer gets a mail with the amount and the booking number once the refund is in Ledger.

## Open Decisions

- **D1.** Is a return whose order was paid with a voucher refunded in money or as a new voucher? (business outcome; answered by: the process owner; builds now: money, entered in Ledger as every other refund; instead: a new voucher of the shop, and nothing in Ledger)
- **D2.** Is the screen where a refund is entered called `Refunds`? (reading; answered by: whoever knows the process; reading: `Refunds`, the word the description uses for the entries; checked against the application)

## Components

| # | Component | Type | Skill | Steps | Notes |
|---|---|---|---|---|---|
| 1 | ReturnsFlow | Flow | `uipath-maestro-flow` | 1–5 | One instance per return. The task for the returns desk is a step of the flow |
| 2 | ReturnReason | Agent | `uipath-agents` | 2 | Reads one text and answers one reason. 25 labelled texts are its evaluation set |
| 3 | RefundRobot | RPA process | `uipath-rpa` | 6–9 | One run takes every refund that waits. Workflows: Main, ReadRefunds, SignInLedger, EnterRefund, SendRefundMail |

## Target Applications

| Application | Reached by | Notes |
|---|---|---|
| Web shop | HTTP | The registered returns and the order service |
| Ledger | Windows desktop application | A test company with the same screens as the real one |

## Platform Dependencies

### Triggers

| Trigger | Starts | Kind | When | Runners |
|---|---|---|---|---|
| Returns-Registered | ReturnsFlow | Event | a return is registered in the shop | 1 |
| Refunds-TwiceADay | RefundRobot | Time | weekdays 11:00 and 16:00, the tenant's time zone | 1 |

## Configuration Questions

1. What is the largest amount approved without a person? (constant; default: `200` EUR)
2. How old may an order be that is approved without a person? (constant; default: `30` days)

## Transactional Shape

Not transactional: the robot takes the refunds of one file in one run, and Ledger says which are entered already.

## Deployment

- **Packaging and route:** one solution
- **Runtime:** unattended
- **Kept out of the logs:** the customer's address
