<!-- UIPATH-AUTOMATION-GENOME: component | This file is the specification of a UiPath automation: what it does first, then how it is set up and built.
     To build it, or to change the finished automation, invoke the uipath-genome skill. To change this file, invoke the uipath-planner skill.
     Do NOT execute these steps directly, and do NOT start from a skill it names. -->

# Genome: Daily Sales Summary

> Every weekday evening, totals the day's regional sales files into one Excel summary and archives the files it read.

> **This is a UiPath automation blueprint.** Do not execute these steps directly. Build it with the **uipath-genome** skill.

| Status | |
|---|---|
| Written from | the process owner's description, 2026-12-02 |
| Approved | 2026-12-02 by the process owner |
| Built | not yet |
| Deployed | nowhere |
| Lists | written by the build |

## Overview

The sales offices drop one CSV export per region into a shared input folder during the day. Each evening this automation reads every export in that folder, keeps the sales lines at or above a minimum amount, totals them per region, and writes a one-sheet Excel summary named after the business date into the output folder. It then moves every file it read into the archive folder so the next run starts from an empty input folder.

It runs unattended on an Orchestrator time trigger, needs no application with a user interface, and succeeds or fails as one run: either the whole summary is written and every file archived, or the run stops with nothing archived.

| Before | During | After |
|---|---|---|
| The sales offices drop one CSV export per region into the input folder during the day | Nobody: the run is unattended | The summary is in the output folder and the files read are in the archive folder. After a stopped run the exports stay in the input folder for the next run. Who reads the summary or follows up a stopped run is not named |

## Workflow

**Steps:** in full

1. **Trigger** (input: none; output: business date, folder locations): the run starts on weekdays at 19:00, the tenant's time zone, with no arguments. It takes today's date as the business date and reads the input, output and archive folder locations.
2. **List the day's exports** (input: input folder; output: list of CSV files): list every file ending in `.csv` in the input folder. If there is none, write a one-line message to the job log saying no exports arrived and end the run without writing a summary.
3. **Read every export** (input: list of CSV files; output: one table of sales lines):
   a. Read each file as a table with its header row.
   b. Add every row to one combined table of sales lines, keeping Region, OrderId, Amount and Currency.
   c. A file whose header row lacks Region or Amount stops the run before anything is written (see Error Handling).
4. **Total the sales per region** (input: sales lines, minimum amount; output: one total per region and currency):
   a. Keep the lines whose Amount is at least the minimum amount.
   b. Group the kept lines by Region and Currency and add up their Amount.
   c. Count the kept lines per group.
5. **Write the summary workbook** (input: totals, business date, output folder, sheet name; output: the workbook file): write the totals to the sales summary workbook (Messages, Files and Reports) in the output folder.
6. **Archive the exports** (input: list of CSV files, archive folder; output: none): move every file listed in step 2 into the archive folder, replacing a file of the same name already there.

## Business Rules

### Step 2: List the day's exports
- Only files ending in `.csv` count; any other file in the input folder is left where it is. (BR-01)

### Step 4: Total the sales per region
- If a line's Amount is less than the minimum amount, it is left out of the totals. (BR-02)
- A line whose Amount is empty or not a number is left out of the totals and counted in the job log. (BR-03)

### General
- The run is all or nothing: files are archived only after the summary workbook is written. (BR-04)

## Messages, Files and Reports

- **Sales summary workbook:** written at step 5 to the output folder as a new workbook named `Sales Summary <business date as yyyy-MM-dd>.xlsx`. The totals are on the configured sheet, with the columns Region, Currency, Lines and Total, sorted by Region.
- **Log:** a one-line message saying no exports arrived (step 2), and the count of lines left out because their Amount is empty or not a number (BR-03).

## Error Handling

| What goes wrong | The item | The run | Who acts | What the next run finds |
|---|---|---|---|---|
| A file has no Region or Amount column (step 3) | — (the run is one unit of work) | stops with a message naming the file; nothing is written and nothing is archived | nobody is named | every export in the input folder, the faulty one included |
| The summary workbook cannot be written (step 5) | — | stops before step 6 | nobody is named | every export in the input folder |
| Any other failure | — | stops and leaves the input folder untouched | nobody is named | the input folder untouched |

## Acceptance Criteria

1. Given two exports with lines for regions North and South, the summary has one row per region and currency with the line count and the total of the lines at or above the minimum amount.
2. Given a line whose Amount is below the minimum amount, that line is left out of its region's total and line count.
3. When the input folder holds no CSV file, the job log says no exports arrived and no workbook is written.
4. When an export lacks its Amount column, the run stops with a message naming the file, and every export is still in the input folder.
5. After a successful run, the workbook named for the business date is in the output folder and the input folder holds no CSV file.
6. A file in the input folder that does not end in `.csv` is neither read nor moved.

## Open Decisions

No open decisions.

## Decided

| # | Date | Decision | By | Why |
|---|---|---|---|---|

## Conditions of the Build

- The robot runs in Automation Cloud; the projects go into the folder of this genome, with the latest stable packages.
- No application is in reach, and no robot may be run on one.
- Nothing may be created in the tenant.

## Components

| # | Component | Type | Skill | Steps | Notes |
|---|---|---|---|---|---|
| 1 | DailySalesSummary | RPA process | `uipath-rpa` | 1–6 | File and table work with no user interface — one RPA process, unattended |

## Target Applications

| Application | Reached by | Notes |
|-------------|------------|-------|
| Shared file folders | file access | Source and destination: input, output and archive folders on the operations share |
| CSV files | read as files | Source data: one export per region, header row: Region, OrderId, Amount, Currency, OrderDate |
| Excel workbook | written as a file | Output; no Excel installation is needed on the robot |

## Platform Dependencies

### Assets

| Asset | Type | Value | Used by | Purpose |
|---|---|---|---|---|
| DailySales_InputFolder | Text | Configuration Question 1 | steps 1–2 | Folder the regional CSV exports are dropped into |
| DailySales_OutputFolder | Text | Configuration Question 2 | steps 1 and 5 | Folder the Excel summary is written to |
| DailySales_ArchiveFolder | Text | Configuration Question 3 | steps 1 and 6 | Folder the processed exports are moved to |

### Triggers

| Trigger | Starts | Kind | When | Runners |
|---|---|---|---|---|
| DailySales-Evening | DailySalesSummary | Time | weekdays 19:00, the tenant's time zone | 1 |

## Configuration Questions

1. Which folder do the regional exports arrive in? (setting; default: the operations share's `Sales\Inbox` folder)
2. Which folder receives the Excel summary? (setting; default: the operations share's `Sales\Reports` folder)
3. Which folder do processed exports move to? (setting; default: the operations share's `Sales\Archive` folder)
4. Below which amount is a sales line left out of the totals? (constant; default: 10.00)
5. What is the summary sheet called? (constant; default: Summary)

## Transactional Shape

Not transactional: the run is one unit of work — it succeeds when the summary is written and every export archived, or fails as a whole.

## Deployment

- **Packaging and route:** one package, the one RPA process.
- **Entry points:** DailySalesSummary takes no arguments; the trigger DailySales-Evening starts it.
- **Runtime:** unattended.
- **Kept out of the logs:** none named.

## Record of the Build

Not built yet.
