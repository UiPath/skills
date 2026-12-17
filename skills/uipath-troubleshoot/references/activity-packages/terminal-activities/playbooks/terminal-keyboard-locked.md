---
confidence: high
---

# Terminal — Child Activity Faults Because the Host Has Not Answered Yet (`KeyboardLocked` / `Timeout`)

## Context

What this looks like:
- A child activity inside **Terminal Session** faults with `System.Exception: Terminal error: KeyboardLocked` or `System.Exception: Terminal error: Timeout`.
  - The prefix is localized (`ターミナルエラー: KeyboardLocked`, `终端错误: Timeout`, `Terminalfehler: KeyboardLocked`); the code after the colon is always English.
  - The faulted activities are mostly **Set Field at Position**, **Send Keys**, **Send Control Key**, **Set Field**, **Move Cursor** and **Get Text at Position**.
- Related codes with the same cause:
  - `Terminal error: ErrorWaitReady`, mostly on **Move Cursor** and **Get Text**;
  - `Terminal error: ScreenNotReady` (IBM Personal Communications);
  - **Wait Screen Ready** (package 2.9.0 and later): `Terminal error: Timeout waiting for keyboard unlock`, with ` | ResultCode=KeyboardLocked | ConnectionStatus=Connected` (or `ResultCode=Timeout`) from 2.9.1 on.
- A bare `Terminal error: Timeout` on a **Wait Screen Text**, **Wait Field Text** or **Wait Text at Position** activity is a wait timeout from package 2.5.0 or earlier; see [terminal-wait-text-timeout.md](./terminal-wait-text-timeout.md).
- The stack ends in `UiPath.Terminal.Activities.TerminalSession.HandleException` and `TerminalSession.OnFaultedCallback`. **That does not make it a session or connection fault.** The session catches the child's exception, closes the connection unless it is kept open for reuse, and rethrows it. The faulted activity is the one named in the workflow stack (`at TerminalSetFieldAtPosition "Enter claim number"`).
- Telemetry: `KeyboardLocked` 365 faulted jobs (Set Field at Position 177, Send Keys 100, Send Control Key 57); bare `Timeout` 522 (Send Control Key 229, Get Text at Position 87, Move Cursor 49, Send Keys 37); `ErrorWaitReady` 164 (Move Cursor 125, Get Text 36).

How the keyboard lock works:
- On a 3270 or 5250 host, sending an AID key locks the terminal keyboard until the host sends the next screen. AID keys are Enter/Transmit, F1–F24, Clear and PA1–PA3. While locked, the status line shows `X SYSTEM` or `X CLOCK`.
- Typing where input is not allowed also locks it, until **Reset** is sent: a protected position, too many characters, letters in a numeric field. The status line shows `X PROT>` or `X NUM`.
- **Send Control Key does not wait for the host's answer.** It sends the key and returns. Direct Connection waits at most 3 s for the keyboard to unlock and then reports success anyway. Its `DelayMS` (default 1000) is a fixed sleep.
- **Write activities wait for the unlock and then give up:**
  - **Set Field**, **Set Field at Position**, **Move Cursor** and **Get Field** wait up to the activity's `TimeoutMS` (default **5000**).
  - The whole call is also bounded by `TimeoutMS`. Both limits are equal, so **the same locked keyboard surfaces as `KeyboardLocked` on one run and `Timeout` on the next**, depending on which limit fires first.
  - **Send Keys**, **Send Keys Secure** and **Send Control Key** wait a fixed ~1 s, whatever `TimeoutMS` is, then return `KeyboardLocked`.
- **Read activities do not fail on a locked keyboard. They return the old screen.**
  - **Get Text**, **Get Text at Position** and **Get Screen Area** wait about 1 s for the unlock, then read whatever is displayed.
  - Right after an AID key, that is still the previous screen. A value read there is stale, and often equals the previous record's value, with no error.
- `ErrorWaitReady` on **Direct Connection** means no screen has been received from the host yet (the activity ran before the first screen arrived). On **IBM Personal Communications** it means the emulator's COM call failed. `ScreenNotReady` is PCOMM's `WaitForInputReady` returning false.

What this is NOT:
- **A connection failure.** The trailer says `ConnectionStatus=Connected` when present, and earlier activities in the same session worked. Connect-time messages (`Error initiating connection`, `Error waiting for connection`) are in [terminal-session-connection-failed.md](./terminal-session-connection-failed.md).
- **A Wait activity timeout.** `Terminal error: Timeout waiting for '<text>'` is in [terminal-wait-text-timeout.md](./terminal-wait-text-timeout.md).
- **A missing field.** `Terminal error: FieldNotFound` is in [terminal-field-not-found.md](./terminal-field-not-found.md).

What can cause it:
- **A. The workflow does not wait for the host's answer.**
  - An AID key (Send Control Key Transmit/Enter/F-key) is followed directly by an input activity, with no Wait Screen Text, Wait Field Text, Wait Text at Position or Wait Screen Ready in between.
  - The host takes longer than Send Control Key's delay plus the next activity's `TimeoutMS`, about 9–10 s with the defaults on Direct Connection.
  - It is usually **intermittent**: only some records or transactions are slow, or only at busy hours. Earlier iterations of the same loop, and earlier jobs, pass.
  - This is the most common cause.
- **B. A previous input left the keyboard in an input-error lock.**
  - Send Keys typed at the wrong cursor position, into a protected field, or past the field length; or text went into a numeric field.
  - The next input activity then waits for an unlock that never comes. The host is not involved.
  - It fails at the same step, on the same record, every time.
- **C. The host never answers.** A hung host transaction, or a host-side session stuck after the AID key, keeps the keyboard locked indefinitely. Every retry in the same session fails the same way, while the TCP session stays up.
- **D. The first activity runs before the first screen arrives** (`ErrorWaitReady` on Direct Connection, usually the first activity after the session opens). TLS negotiation or a slow sign-on banner can delay the first screen past Terminal Session's `DelayMS` (default 1000).

What to look for:
- **What ran just before the faulted activity.** An AID key with no wait activity between it and the faulted activity points to A.
- **Stale values in the logs.** A Log Message after an AID key that repeats the previous record's values (status, amount, name) shows the read ran while the keyboard was still locked, so the host was still busy. That points to A.
- **Timing.** Compare the AID key's step with the error time. About `DelayMS` + 3 s + `TimeoutMS` after the AID key points to A or C.
- **History of the same process.** The same activity faulting only sometimes, with `KeyboardLocked` and `Timeout` alternating between jobs, is A. A fault on every run at the same record is B or C.
- **The provider** (`ProviderType` in the connection string: 9 Direct Connection, 1 IBM Personal Communications, 4 generic EHLLAPI, 3 BlueZone), to read `ErrorWaitReady` correctly.

## Investigation

1. **Identify the faulted activity** from the workflow stack in the job's `Info` (`uip or jobs get <job-key> --output json`), not from the `TerminalSession` frames. Note the code after `Terminal error:` and the `ConnectionStatus` if present.
2. **Read the workflow around it.** List every activity between the last AID key (Send Control Key Transmit/Enter/F-key, or Send Keys ending in an Enter mnemonic) and the faulted activity. Record:
   - any wait activity in between, and its `TimeoutMS`;
   - each activity's `TimeoutMS`, `DelayMS` and `WaitType`.
3. **Read the job logs** (`uip or jobs logs <job-key> --output json`):
   - Look for values read after the last AID key that repeat the previous iteration's values.
   - Compare the timestamps of the last log line before the fault and of the error.
4. **Check the history.** Run `uip or jobs list --folder-key <folder-key> --process-name <process> --output json`, then `uip or jobs get <earlier-job-key>` on earlier faults: is it intermittent, and does the code alternate between `KeyboardLocked` and `Timeout`?
5. **Pick the branch.**
   - No wait after the AID key, intermittent, or stale reads → **A**.
   - Same step and record every time, right after typing → **B**.
   - Every retry fails the same way even after long waits → **C**.
   - `ErrorWaitReady` on the session's first activity → **D**.

## Resolution

- **A — no wait for the host:**
  - After every AID key, add a wait for something only the **result** screen shows, **before** any read or write. For example:
    - Wait Screen Text for a title or message that the next screen shows;
    - Wait Text at Position;
    - Wait Field Text on a field whose value changes.
  - Give that wait a `TimeoutMS` that covers the host's slowest answer (the Wait default is 30000).
  - Wait Screen Ready with a raised `TimeoutMS` is the generic alternative when no text is distinctive.
  - **Raising the input activity's `TimeoutMS` or Send Control Key's `DelayMS` is not a fix.** It moves the race, and reads placed before the wait still return stale data.
  - Re-check values written to downstream systems by earlier runs: stale reads did not fail, so they may already be stored.
- **B — input-error lock:**
  - Correct the input: type into the right field (prefer Set Field or Set Field at Position over Move Cursor + Send Keys), respect the field length and type.
  - Send Control Key **Reset** before retrying an input that may have been rejected.
- **C — host does not answer:**
  - Treat it as a host or session problem.
  - Close the session and retry with a fresh Terminal Session, in a Retry Scope with a limit.
  - Escalate to the host team with the time and the transaction that hung.
- **D — first screen not received yet:**
  - Start the session's body with Wait Screen Text for the sign-on screen's text, or raise Terminal Session `DelayMS` to 3 to 5 seconds for TLS hosts.

Answer with the faulted activity, the AID key it follows, the missing wait, and the evidence (stale values, timing, history). If the code is bare `Timeout`, say it is the same locked-keyboard condition, not a host or network timeout.
