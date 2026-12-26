<!-- UIPATH-AUTOMATION-GENOME: light | This file says what one automation does and how it is set up on UiPath; the steps of a migration stay in the export it names.
Build it with `uipath-genome`. Change this file with `uipath-planner`. -->
# {Automation name}

> **This is a UiPath automation blueprint in its light form.** `uipath-genome` builds it from this file, and a migration from the export as well. To change the finished automation, bring the request to `uipath-genome`.

| | |
|---|---|
| Source | {migration: {framework}, {release or export name, version, date}: `{path}`} {new automation: the request of YYYY-MM-DD: `{path of each file of it}`} |
| Other documents | {each with what it settled, or "none"} |
| For the build | {where the robot runs; the package versions; the project folder; the applications in reach, and whether and with which data it may run on them, and for each of the others whether it may make a stand-in: for a run, for the selectors alone, or not; what it may create in the tenant, and run there for a test; the services and connections the tenant has; the robot accounts, machines and rights the answers name} {migration: the pack read; when the old automation stops, and what keeps the two apart while both run} |
| Approved | {"not yet", or YYYY-MM-DD by role} |
| State | {"before the build", or "as built YYYY-MM-DD, decisions 1 to {last # the projects hold}": `path to the projects`} |
| Hand-off | {"written by the build" until then; after it, the paths of `open-items.md`, what has to exist before the first run, and `live-checks.md`, what only the real applications can show} |

## What It Does

{Two or three sentences: what it is for, who it serves, what "done" means.}

### Before, During and After

| Before | During | After |
|---|---|---|
| {who or what makes each input, and when} | {who is involved while it runs} | {what people do with each result, and with each item it skips, refuses or fails} |

### What Starts It

{One line per process: trigger, times and time zone, its inputs, whether runs can overlap.}

### Normal Course

{migration: Per process, a few numbered lines in the words of the work.} {new automation: Every step, numbered through the whole automation: what is done, on what, with which values, what comes out.}

### Rules

{Per process, in the order applied: condition and boundary, what follows, the text it gives.}

### Messages, Files and Reports

{Each mail with when, to whom, subject and content; each file and report with its name, place, columns and format.}

### Bad Input and Failures

{What can go wrong, what the automation then does with the item and the run, who is told, what a restart finds.}

### Cases to Check

{new automation only: a line per case the user's files or the application give: what is there, and what the run leaves.}

## On UiPath

### Projects

| Project | Kind | What it does and hands on {new automation: with the numbers of its steps} | Takes over from the source {migration only} |
|---|---|---|---|

{several projects: the solution they are delivered in, or "separate packages"}

### Between the Projects

{several projects only: a row for each hand-over}

| From, to | Started how | Values passed: name, type | What comes back: name, type | When it fails |
|---|---|---|---|---|

{Each table, queue or file several of them use: its name, who writes it, who reads it, and each field with its type and what it holds.}

### Systems

| System | Reached by |
|---|---|

### Work Items

{The store, its fields, reference, statuses, retries; "none" where nothing is worked item by item.}

### Settings, Credentials and Files

| Name | Kind | Default | Used by |
|---|---|---|---|

### Errors, Logs and Screenshots

{Which failures are business and which system errors, where captures and log lines go.}

## Decisions

### Decided

| # | Date | Decision | By | Why |
|---|---|---|---|---|

### Still Open

{"None.", or a line per question: the question, its options with what each does, who answers it.}

### Odd, and Kept

{migration only: What looks wrong and stays on purpose.}

### Different or Dropped

{migration only: What the new automation does otherwise than the old one, and what is not rebuilt, each with its reason.}

## Record of the Build

{"Written by the build." until then.}

### From Old to New

{migration only}

| Old | New |
|---|---|

### Checked

{What was validated, built and run, with the result. What was not run: `live-checks.md`.}
