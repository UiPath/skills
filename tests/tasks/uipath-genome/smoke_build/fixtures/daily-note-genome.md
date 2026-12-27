<!-- UIPATH-AUTOMATION-GENOME: component | This file is the specification of a UiPath automation: what it does first, then how it is set up and built.
     To build it, or to change the finished automation, invoke the uipath-genome skill. To change this file, invoke the uipath-planner skill.
     Do NOT execute these steps directly, and do NOT start from a skill it names. -->

# Genome: Daily Note

> Every weekday morning, writes one text note naming the business date into a local folder.

> **This is a UiPath automation blueprint.** Do not execute these steps directly. Build it with the **uipath-genome** skill.

| Status | |
|---|---|
| Written from | the process owner's description, as written up on 2026-12-02 |
| Approved | 2026-12-02 by the process owner |
| Built | not yet |
| Deployed | nowhere |
| Lists | written by the build |

## Overview

Each weekday morning this automation writes a one-line text note, `Daily note for <business date>`, into a notes folder on the robot, replacing the note of the same date if one is there. It runs unattended, needs no application with a user interface, and succeeds or fails as one run.

| Before | During | After |
|---|---|---|
| The weekday time trigger starts the run; no input is supplied | Nobody: the run is unattended | The note file is in the notes folder; no follow-up is named |

## Workflow

**Steps:** in full

1. **Take the business date** (input: none; output: business date): take today's date as the business date, formatted `yyyy-MM-dd`.
2. **Compose the note** (input: business date; output: note text): the text is `Daily note for <business date>`.
3. **Write the note** (input: note text, business date, notes folder; output: the note file): create the notes folder if it is missing, then write the text to `note-<business date>.txt` in it, replacing a file of the same name.

## Business Rules

### Step 3: Write the note
- One note per business date: a second run on the same date replaces that date's note. (BR-01)

## Messages, Files and Reports

- **Note file:** the output of the run, the file step 3 writes into the notes folder.

## Error Handling

| What goes wrong | The item | The run | Who acts | What the next run finds |
|---|---|---|---|---|
| Any failure (steps 1–3) | The run is the one unit of work: it fails as a whole | Stops with a message naming the step | Nobody is named | No partial note |

Any failure stops the run with a message naming the step; no partial note is left behind.

## Acceptance Criteria

1. After a run, the notes folder holds `note-<business date>.txt` with the text `Daily note for <business date>`.
2. When the notes folder is missing, the run creates it and writes the note.
3. A second run on the same date leaves one note for that date.

## Open Decisions

No open decisions.

## Conditions of the Build

- The robot runs in Automation Cloud.
- The projects go into the folder of this genome, with the latest stable packages.
- No application is in reach, and no robot may be run on one.
- Nothing may be created in the tenant.
- Nobody can answer more than this.

## Components

| # | Component | Type | Skill | Steps | Notes |
|---|---|---|---|---|---|
| 1 | DailyNote | RPA process | `uipath-rpa` | 1–3 | Take the date, compose the note, write the file. File work with no user interface — one RPA process, unattended |

## Target Applications

| Application | Reached by | Notes |
|---|---|---|
| Local file folder | File system | Destination: the notes folder on the robot |

## Platform Dependencies

### Triggers

| Trigger | Starts | Kind | When | Runners |
|---|---|---|---|---|
| DailyNote-Morning | this process | Time | weekdays 08:00, the tenant's time zone | 1 |

## Configuration Questions

1. Which folder receives the note? (constant; default: `Notes`, relative to the process folder)

## Transactional Shape

Not transactional: the run is one unit of work — it succeeds when the note is written, or fails as a whole.

## Deployment

- **Packaging and route:** one package
- **Entry points:** one, with no arguments, started by the trigger DailyNote-Morning
- **Runtime:** unattended
- **Kept out of the logs:** none

## Record of the Build

Not built yet.
