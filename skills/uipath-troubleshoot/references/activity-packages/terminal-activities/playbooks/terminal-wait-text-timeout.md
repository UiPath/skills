---
confidence: high
---

# Terminal — Wait Activity Times Out (`Timeout waiting for '<text>'`)

## Context

What this looks like:
- A **Wait Screen Text**, **Wait Field Text** or **Wait Text at Position** activity inside **Terminal Session** faults. The message depends on the package version:
  - 2.9.1 and later: `UiPath.Terminal.Data.TerminalConnectionException: Terminal error: Timeout waiting for '<text>' | ResultCode=Timeout | ConnectionStatus=Connected`;
  - 2.9.0: `System.Exception: Terminal error: Timeout waiting for '<text>'`, with no trailer;
  - 2.6.1 to 2.8.2: **`Terminal error: Timout waiting for '<text>'`** (misspelled). Most faulted jobs in the field still carry this spelling;
  - 2.6.0: `Terminal error: Timout wainting for '<text>'`;
  - 2.5.0 and earlier: a bare `Terminal error: Timeout` on the Wait activity.
  - The prefix is localized (`ターミナルエラー`, `终端错误`, `Terminalfehler`); the quoted text is the activity's `Text` value.
- The stack ends in `TerminalSession.HandleException` and `TerminalSession.OnFaultedCallback`. The session rethrows the child's exception, closing the connection first unless it is kept open for reuse. The faulted activity is the Wait activity named in the workflow stack.
- Telemetry: 1,253 faulted jobs, 1,198 of them on Wait Screen Text. Typical waited texts are sign-on completion messages, menu titles and transaction screen titles.

How the wait works:
- The activity re-reads the screen about every 50 ms until the text matches or `TimeoutMS` elapses. The default is **30000**.
- **Wait Screen Text** searches the whole screen as one unformatted string:
  - It is a contains match and ignores case unless `MatchCase` is True.
  - `*` and `?` in `Text` are wildcards.
  - Every space counts: `MAIN MENU` does not match `MAIN  MENU`.
- **Wait Text at Position** compares only the characters at `Row`/`Column`, as many as `Text` has.
- **Wait Field Text** needs **exactly one** field matching `LabeledBy`/`FollowedBy`/`Index`. The label must equal the whole text of the neighbouring protected field. With no match, or two matches, it keeps polling and ends in this timeout, not in `FieldNotFound`.
- The timeout only says the text was never on the screen while the wait ran. It does not say what was there instead.

What this is NOT:
- **A connection failure.** `ConnectionStatus=Connected`, and the earlier activities in the session worked. See [terminal-session-connection-failed.md](./terminal-session-connection-failed.md) for connect-time messages.
- **A bare `Terminal error: Timeout` or `KeyboardLocked`** on an input or read activity; see [terminal-keyboard-locked.md](./terminal-keyboard-locked.md).
- **`Terminal error: Timeout waiting for keyboard unlock`** from Wait Screen Ready. That one is about the keyboard lock; see [terminal-keyboard-locked.md](./terminal-keyboard-locked.md).

What can cause it:
- **A. The host showed a different screen.** The expected screen never came because the host put another one in front of it, typically:
  - a broadcast or system notice, or a "press Enter to continue" message;
  - a password-expiry or change-password prompt;
  - a "user already signed on" or session-in-use screen;
  - a news or message-of-the-day screen after sign-on.

  These screens often appear only on some days or for some users, so the process ran fine before. This is the most common cause, especially for waits right after sign-on.
- **B. The previous step did not do what the workflow assumes.**
  - The host rejected the input and shows an error message on the same screen, for example wrong credentials or an invalid option.
  - The AID key was not sent or not accepted: the keyboard was still locked, or the key is wrong for this host, such as Transmit on a VT host that expects Return.
  - Text went into the wrong field.
- **C. The waited text does not match what the screen shows.**
  - A spelling or case difference with `MatchCase` = True, double spaces, or a `*`/`?` in the text.
  - A label that is not the full neighbouring field text, for Wait Field Text.
  - Wording or layout changed after a host update, or a different language or code page.

  A text that never matched fails on every run, from the first one.
- **D. The host answers later than `TimeoutMS`.** The right screen does arrive, after the timeout. This is rarer than A–C with the 30000 default, but common when `TimeoutMS` was lowered or the host is overloaded.

What to look for:
- **The screen at the time of the fault.** It may be in a Log Message written from a Catch around the terminal steps (Get Text), in a screenshot, or in the next activity's error. Compare it with the waited text. A different screen title or a message points to A or B. The right screen with slightly different wording points to C.
- **History of the same process.** If the same wait passed on earlier jobs, the text is right and the screen flow changed: A, B or D. If it never passed, the text is wrong: C.
- **The step before the wait.** What was typed and which key was sent. Errors on the same screen point to B.
- **The waited text itself** (`Text`, `MatchCase`, `LabeledBy` in the workflow source): wildcards, case and spacing.

## Investigation

1. **Read the fault.** Run `uip or jobs get <job-key> --output json`. From `Info`, record:
   - the quoted text;
   - the Wait activity's display name;
   - `ResultCode` and `ConnectionStatus` when present.

   The `Timout` spelling, no trailer, or a bare `Timeout` on a Wait activity means an older package; the mechanics are the same.
2. **Look for screen evidence.** Run `uip or jobs logs <job-key> --output json` and look for logged screen text or host messages written before or in a Catch at the fault. If the workflow logs nothing from the screen, say so: the diagnosis then rests on the workflow and the history.
3. **Read the workflow around the Wait activity:**
   - the activities before it (inputs and the AID key);
   - the `Text` value, `MatchCase` and `TimeoutMS`;
   - for Wait Field Text, the `LabeledBy`/`FollowedBy`/`Index`.
4. **Check the history.** Run `uip or jobs list --folder-key <folder-key> --process-name <process> --output json`. Did this wait pass on earlier jobs? Read one successful job's logs to see the normal flow.
5. **Pick the branch.**
   - A different screen is shown, and the wait passed before → **A**.
   - An error message for the previous input → **B**.
   - The text never matched, or the screen shows the right page with different wording → **C**.
   - The right screen, but only after the timeout → **D**.

## Resolution

- **A — another screen in front:**
  - Handle the optional screen explicitly. After the AID key, check which screen came back: Wait Screen Text with a short timeout inside a Try Catch, or Get Text and test for the notice's text. If it is the notice or prompt, send the key it asks for (usually Send Control Key Transmit), then wait for the expected screen.
  - For prompts that need a decision (password expiry, session already in use), stop with a clear business exception instead of answering blindly.
  - **Raising `TimeoutMS` does not help.** The expected screen never comes until someone dismisses the other one.
- **B — previous step failed:**
  - Fix the input that the host rejected.
  - Add a wait for the result of the AID key before the next step; see [terminal-keyboard-locked.md](./terminal-keyboard-locked.md).
  - Read the host's message line and turn known errors into business exceptions.
- **C — text mismatch:**
  - Copy the exact text from the screen. Prefer a short distinctive part (a screen ID or title) over a long sentence.
  - Keep `MatchCase` False unless needed. Avoid `*` and `?` unless they are meant as wildcards.
  - For Wait Field Text, use the full label text of the neighbouring field.
- **D — slow host:**
  - Raise `TimeoutMS` to the host's slowest answer plus a margin.
  - Keep the wait anchored on the result screen.

Answer with the waited text, what the screen showed instead (or why the screen cannot be known from the evidence), and the specific change to the workflow.
