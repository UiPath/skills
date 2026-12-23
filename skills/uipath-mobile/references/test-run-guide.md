# Test Run Guide

How to run a written test case on a device with `uip mobile`, step by step, and record a trace. The steps of a run are in [../SKILL.md](../SKILL.md#test-run); this file adds how to judge a step, what to write in a comment and what the trace holds.

## What You Are Given

- A test case: a title and an ordered list of steps. Each step has an action text ("Tap Track a parcel") and an expected result ("The Track a parcel screen opens").
- The data the steps need. A secret comes as the path of a file, never as text.
- Either the Appium server URL and capabilities, to create a session of your own, or the name of a session that is already open. In the second case the session, and a trace the task says is started, are the task's: [Rule 7](../SKILL.md#critical-rules) says what you may do with them.

Something missing (a value, the server URL, a file): ask the user before the run starts. Never fill a gap with a guess.

## The Run

The steps are in [SKILL.md § Test Run](../SKILL.md#test-run). Beyond them:

- `traceId` names this run: 1 to 100 characters; use lower-case letters, digits, `-` and `_`.
- After `traces start`, step 1 is open. Every action is recorded in the step that is open when it is sent.
- Steps 5 and 6, for the trace and the session that are yours, run after a failed step too, and after a run you give up: a trace left open blocks the next `traces start` on the session, and an open session holds a device.
- Report as [What to Report](#what-to-report) says.

## One Step

1. **Read the step.** Split its action text into single actions. The expected result is what the screen must show after the last of them.
2. **Act.** Send one action at a time. Take each target from the screen the action before returned. Give each action a `--description` that says what it does for this step.

   ```bash
   uip mobile elements tap <REF> --session '<SESSION_NAME>' --description '<DESCRIPTION>' --output json
   ```

3. **Judge.** Compare the expected result with the screen the last action returned. Open `Data.Screenshot` when the expected result is about something the table does not hold.
4. **Close the step.**

   ```bash
   uip mobile traces checkpoint --session '<SESSION_NAME>' --step <STEP_NUMBER> --result <Passed|Failed> --comment '<COMMENT>' --output json
   ```

   `Data.OpenStep` is the step that is open now.

5. **`Failed`: stop.** Go to step 5 of [SKILL.md § Test Run](../SKILL.md#test-run).

A step with no action (only something to check) still gets a checkpoint: its step file holds the comment and the latest screenshot.

## Judging a Step

| The screen after the step | Result |
| --- | --- |
| Shows everything the expected result names | `Passed` |
| Shows part of it (the screen opened, but a named field or text is missing) | `Failed` |
| Shows something else in its place (an error message, another screen) | `Failed` |
| Cannot be checked: the element the step acts on is not there, the action was refused, the app closed | `Failed` |
| Shows it only after you did more than the step says (an extra tap, a swipe the step does not ask for to get around a problem) | `Failed` |

- Judge what the expected result says, not what would be reasonable for the app. "Shows `Out for delivery`" is not met by `In transit`.
- A screen that is still loading is not a result. When the returned screen shows a progress indicator or no rows, read it again with `screens get` (at most three times) before judging.
- Finding the element is part of the step, not a way around it: `elements list --search`, a swipe to bring it into view and closing the keyboard that covers it are fine.
- Do not judge a later step early, and do not let a later step's text change what this step's expected result means.
- A step whose action fails with `not_supported` on this platform is `Failed`; say so in the comment.

## Comments

`--comment` is stored with the step's result, for the person who reads the run. Up to 2,000 characters.

- Say what the screen shows, in the app's own words: `The Track a parcel screen shows the Tracking code field and the Find button.`
- For `Failed`, name what was expected and what is there: `Expected 'Out for delivery'; the screen shows 'No parcel found for this code'.`
- Never put a secret in it.

## Wrong Step Numbers

`traces checkpoint --step <STEP_NUMBER>` takes only the open step. Another number is refused with `invalid_argument` (exit 3), nothing is written, and `Message` names the open step:

```json
{
  "Result": "ValidationError",
  "Code": "TracesCheckpoint",
  "ErrorCode": "invalid_argument",
  "Message": "Step 3 is not the open step: step 2 is.",
  "Retry": "RetryWillNotFix"
}
```

Do not close the open step with a made-up result to reach the number you wanted. Go back to the open step: finish its actions, judge it, close it.

## After a Failed Step

- Send no action for a later step. An action sent after the last closed step is counted in `UnassignedActions` of `traces finish`.
- Send no checkpoint for a later step: steps that did not run have no result.
- `traces finish`, unless the trace is the task's, and `sessions delete`, when the session is yours, still run.

## When the Session Ends in a Run

A command fails with `not_found` and `Instructions` says the device session has ended (the server's idle limit, or someone ended it there). A new session of the same name starts the app from its first screen and does not find the trace, so the run cannot go on.

1. Close the open step as `Failed`, with the reason as the comment. A checkpoint works on a session that has ended.
2. `traces finish`, unless the trace is the task's.
3. `sessions delete <SESSION_NAME> --yes`, when the session is yours.
4. Report the run as stopped by the session, not by the app.

## What the Trace Holds

- One step file per closed step, in the session's `traces` folder. Take each path from the checkpoint's `Data.StepFile`, or from `Data.Steps` and `Data.Manifest` of `traces finish`, never from a listing of the folder: it can hold files of an earlier trace.
- Each step file holds the step's actions with their descriptions, whether each succeeded, and the screenshot read after each.
- Text from `--text-file` and the link of `links open` are written as `<masked>`. A screenshot is stored as taken: it shows whatever the screen showed.
- An action the command refused before sending (a ref the latest screen does not hold, a wrong option) is not recorded. An action the device refused is recorded as failed.

## What to Report

1. The test case title and the session's `Platform` and `AppId`.
2. Each step that ran: number, `Passed` or `Failed`, the comment.
3. The step the run stopped at, and the numbers of the steps that did not run.
4. `Data.Manifest` from `traces finish`.
5. Anything that kept the run from starting or finishing: a session that could not be created, a device session that ended.

A run with a failed step is a finished run with a `Failed` result, not an error: report it as such.
