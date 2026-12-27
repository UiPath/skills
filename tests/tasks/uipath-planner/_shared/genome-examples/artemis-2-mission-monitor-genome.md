<!-- UIPATH-AUTOMATION-GENOME: component | This file is the specification of a UiPath automation: what it does first, then how it is set up and built.
     To build it, or to change the finished automation, invoke the uipath-genome skill. To change this file, invoke the uipath-planner skill.
     Do NOT execute these steps directly, and do NOT start from a skill it names. -->

# Genome: Artemis 2 Mission Monitor

> Polls NASA data sources every few minutes during the live Artemis 2 mission and sends email alerts on milestone transitions, status changes, and anomalies.

> **This is a UiPath automation blueprint.** Do not execute these steps directly. Build it with the **uipath-genome** skill.

| Status | |
|---|---|
| Written from | the request to monitor the live Artemis 2 mission by email |
| Approved | not yet |
| Built | not yet |
| Deployed | nowhere |
| Lists | written by the build |

## Overview

This automation monitors the live Artemis 2 mission by polling NASA's public APIs and status feeds at short intervals, detecting when the mission transitions between key milestones (trans-lunar injection, lunar flyby, return trajectory, reentry, splashdown) or when anomalies and schedule changes are reported. When a change is detected, it composes a concise status email and sends it to a configured recipient list.

The automation maintains a lightweight state file tracking the last known mission phase and timestamp so it can distinguish new events from already-reported ones. It runs unattended on an Orchestrator time trigger every 3-5 minutes for the duration of the active mission. A run is done when each new change is either emailed or, when the mail server refuses the email, kept as an unsent file.

| Before | During | After |
|---|---|---|
| NASA publishes events, news articles and the mission's phase | nobody: each run is one poll and one decision | the recipients read the alert |

## Workflow

**Steps:** in full

1. **Trigger**: Orchestrator time trigger fires every 3 minutes.
2. **Load state** (input: state file; output: last phase, last poll timestamp, reported event IDs): read the local JSON state file. If it does not exist (first run), initialize defaults and set the last poll timestamp to the configured lookback (default 1 hour ago).
3. **Poll NASA APIs** (input: last poll timestamp; output: current phase, list of events with ID, description, timestamp):
   a. Query the Spaceflight News API articles and events filtered to "Artemis II" and newer than the last poll timestamp
   b. Query the NASA Open API for Artemis-related updates
   c. Collect mission phase, event descriptions, and timestamps from both responses
4. **Fallback scrape** (conditional; input: age of last successful API result; output: scraped phase text): if both APIs returned no new data and the last successful API result is older than 15 minutes, open the NASA Artemis mission status page and read the current phase text. Guards against API lag during critical moments.
5. **Detect changes** (input: current phase and events, stored phase; output: change type):
   a. **Milestone transition** — phase differs from the stored phase
   b. **Status update** — new event or article while the phase is unchanged
   c. **Anomaly/delay** — any event text contains an anomaly keyword (BR-02)
6. **Filter duplicates**: drop events whose IDs already appear in the reported-events list.
7. **Compose email** (input: change type, phase, events; output: subject and body): write the alert email of Messages, Files and Reports.
8. **Send email**: deliver to the configured recipient list via the configured mail server.
9. **Update state**: write the new phase, current timestamp, and newly reported event IDs to the state file.
10. **Log**: write one summary line to the job log (phase, change type, email sent yes/no).

## Business Rules

### Step 5: Detect changes
- Milestone phases are ordered: Launch → Trans-Lunar Injection → Outbound Coast → Lunar Flyby → Return Coast → Reentry → Splashdown → Recovery. A transition is valid only when the new phase is later in the sequence, or is an anomaly override. (BR-01)
- Anomaly keywords trigger a notification regardless of phase change: "anomaly", "delay", "hold", "abort", "contingency", "scrub", "off-nominal". (BR-02)
- A detected phase outside the known sequence is reported as an anomaly with the raw phase text. (BR-03)

### Step 4: Fallback scrape
- Activates only after 15+ minutes without new API data. If the scraped phase equals the stored phase, no action is taken. (BR-04)

### Step 6: Filter duplicates
- A reported event ID is never re-sent. The reported-events list is capped at 500 entries, oldest evicted first. (BR-05)

### Step 8: Send email
- At most one email per 5-minute window, except anomaly alerts, which bypass the rate limit. (BR-06)

## Messages, Files and Reports

- **Alert email:** on a milestone transition, a status update or an anomaly, to the configured recipients. The subject names the change type and the current phase (`Milestone: Lunar Flyby`). The body carries the timestamp, the change summary and a link to NASA's live mission page; a milestone transition's also the previous and new phase names. Its format is Configuration Question 5.
- **State file:** local JSON: last known milestone, last poll timestamp, reported event IDs.
- **`unsent/`:** the body of each email the mail server did not take, one file per email.
- **Log:** the summary line of step 10; a failure names its source, target or recipient (Error Handling).

## Error Handling

| What goes wrong | The item | The run | Who acts | What the next run finds |
|---|---|---|---|---|
| Non-200 status or 30-second timeout of an API (step 3) | its data is missing from this poll | logs the error and continues to the next data source, with no in-run retry | nobody | the next scheduled run is the retry |
| Every data source fails (step 3) | none | logs a warning and exits without sending | nobody | the next scheduled run is the retry |
| Element not found or page structure changed on the status page (step 4) | the scraped phase is missing | logs the error with the failing target and continues without scrape data | nobody | the page is read again under BR-04 |
| State file is not valid JSON (step 2) | the reported events are unknown | renames it to `state-corrupt-{timestamp}.json`, initializes a fresh state, logs a warning | nobody | current events count as new: a one-time duplicate notification is accepted |
| Email delivery fails (step 8) | its event IDs are marked as reported anyway | logs recipient, subject and error, and writes the unsent body to the `unsent/` folder | nobody | the email is not retried |

## Acceptance Criteria

1. Given the Spaceflight News API returns a new Artemis II event not present in the state file, the automation sends an email containing the event description and timestamp to the configured recipients.
2. Given the mission phase changes from "Trans-Lunar Injection" to "Lunar Flyby" between two consecutive polls, the email subject includes "Milestone: Lunar Flyby" and the body shows the phase transition.
3. Given an event description containing "anomaly", the automation sends an email immediately regardless of the 5-minute rate limit.
4. Given both APIs return no new data for 15+ minutes, the automation reads the NASA mission status page and uses the scraped phase for change detection.
5. Given no state file exists, the automation initializes state and polls events from the configured lookback without crashing.
6. Given a state file with invalid JSON, the automation renames it, initializes fresh state, and logs a warning.
7. Given an event ID reported in a previous run, no duplicate email is sent for that event.
8. Given the mail server rejects the email, the automation writes the unsent body to `unsent/` and logs the failure details.
9. Given an API returns HTTP 500, the automation logs the error and continues to the next data source without failing the job.

## Open Decisions

1. How many runners does the 3-minute schedule use? (reading; answered by: whoever knows the process; reading: one runner, since each run is one poll and one decision; the description does not state it) — Platform Dependencies, Triggers

## Components

| # | Component | Type | Skill | Steps | Notes |
|---|---|---|---|---|---|
| 1 | Artemis Mission Monitor | RPA process | `uipath-rpa` | 1–10 | Steps 2, 3 and 5–10 are REST calls, JSON parsing and file I/O with no UI: coded (C#) workflows. Step 4 is browser UI automation with selectors: a XAML workflow in the same project, invoked from the coded entry point |

## Target Applications

| Application | Reached by | Notes |
|---|---|---|
| NASA Open APIs / Spaceflight News API | REST | Data source: public APIs for mission status, events, and news articles |
| NASA Artemis mission status page | the browser | Fallback data source when API data lags behind the official page |
| SMTP / Email service | the mail server of Configuration Question 2 | Sends alert emails on milestone changes and anomalies |
| Local JSON state file | the file system | State persistence between runs |

## Platform Dependencies

### Credentials

| Asset | Account or persona | Signs in to | Used by |
|-------|--------------------|-------------|---------|
| SMTP credentials | the custom SMTP server's account, when Configuration Question 2 names one | the custom SMTP host | step 8 |

### Triggers

| Trigger | Starts | Kind | When | Runners |
|---------|--------|------|------|---------|
| ArtemisMonitor-Schedule | this process | Time | every 3 minutes | 1 *[Inferred: D1]* |

## Configuration Questions

1. Which email address(es) should receive mission alerts? (setting; default: none — must be provided)
2. Which mail server sends the alerts? (setting; default: Orchestrator's mail configuration; alternative: custom SMTP host with credential asset)
3. How far back should the first poll look for events, to avoid flooding the inbox on first run? (constant; default: 1 hour)
4. Should the state file persist across Orchestrator restarts? (constant; default: yes — avoids duplicate notifications)
5. Which email format? (constant; default: HTML with mission phase icons; alternative: plain text)

## Transactional Shape

Not transactional: the run is one unit of work — one poll, one change decision, at most one email; a failed poll is retried by the next scheduled run, not per item.

## Deployment

- **Packaging and route:** one package
- **Entry points:** the main workflow, with no arguments, started by the trigger ArtemisMonitor-Schedule
- **Runtime:** Windows, unattended
- **Kept out of the logs:** none

## Record of the Build

Not built yet.
