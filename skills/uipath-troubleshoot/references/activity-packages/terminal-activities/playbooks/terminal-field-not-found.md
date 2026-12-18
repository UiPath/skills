---
confidence: high
---

# Terminal — Field Not Found on the Current Screen (`FieldNotFound` / `FieldTooMany`)

## Context

What this looks like:
- A child activity inside **Terminal Session** faults with `System.Exception: Terminal error: FieldNotFound`.
  - The prefix is localized (`ターミナルエラー: FieldNotFound`, `Terminalfehler: FieldNotFound`); the code is always English.
  - Telemetry: 479 faulted jobs, mostly **Set Field at Position** (408) and **Set Field** (48). The rest are **Get Field**, **Get Field at Position** and reads.
- `Terminal error: FieldTooMany` is the opposite case: more than one field matched a **Set Field** or **Get Field** label.
- `Terminal error: InvalidCoordinates` (37 jobs) is related. **Get Text at Position** or **Get Screen Area** was given a `Row`/`Column`/`Length` outside the screen size.
- The stack ends in `TerminalSession.HandleException` and `TerminalSession.OnFaultedCallback`. The session rethrows the child's exception, closing the connection first unless it is kept open for reuse. The faulted activity is the one named in the workflow stack.

How fields are matched:
- A 3270/5250 screen is made of **fields**. Protected fields are labels and display-only values. Unprotected fields are where typing is allowed. The host decides which fields are unprotected on each screen, and it can protect a field it normally lets you type into, for example in display or inquiry mode.
- **Set Field at Position** needs an **unprotected field that starts exactly at `Row`/`Column`**:
  - The coordinates are 1-based and point at the first input character, not at the label or the attribute byte before it.
  - In current versions (`BackwardsCompatible` = False) it first moves the cursor there and types. If the host refuses the typing (a protected position locks the keyboard), it sends Reset and searches the screen's unprotected fields for one starting at that position.
  - When none starts there, the result is `FieldNotFound`.
  - So `FieldNotFound` here means: **on the screen displayed at that moment, there is no input field at that position**.
- **Set Field** finds the field by `LabeledBy`/`FollowedBy` (and `Index`):
  - The label must **equal the whole text** of the protected field right before (or after) the input field. That includes trailing dots, colons and spaces, for example `User ID . . . .` and not `User ID`.
  - Only unprotected fields count.
  - No match gives `FieldNotFound`; two or more give `FieldTooMany`.
- **Get Field** and **Get Field at Position** use the same matching, but also count protected fields.
- Reads (**Get Text**, **Get Text at Position**) return `FieldNotFound` only when the provider returned no screen at all.

What this is NOT:
- **A connection failure**; earlier activities in the same session worked. See [terminal-session-connection-failed.md](./terminal-session-connection-failed.md).
- **`KeyboardLocked` or a bare `Timeout`** on the same activity, which means the host had not answered yet; see [terminal-keyboard-locked.md](./terminal-keyboard-locked.md). `FieldNotFound` means the keyboard was free and a screen was displayed, but it had no such input field.
- **`Timeout waiting for '<text>'`** from Wait Field Text, which reports a missing or ambiguous label as a timeout; see [terminal-wait-text-timeout.md](./terminal-wait-text-timeout.md).

What can cause it:
- **A. The screen is in a different state than the workflow expects.** The host shows the right screen, but the field is **protected** for this record or session. Typically:
  - the record opened in display or inquiry mode;
  - the record is locked or in use by another user or terminal;
  - the user lacks update authority;
  - the transaction is closed or finalized.

  The host usually says so on its message line (row 24 on a 24x80 screen). It fails only for some records; others in the same run pass. This is the most common cause in loops over records.
- **B. A different screen is displayed.** An error or message screen, the previous screen because the step before did not complete, or a screen variant with a different layout.
- **C. The coordinates or label are wrong.**
  - An off-by-one position: the label's column or the attribute byte instead of the first input character.
  - A label that is not the full neighbouring text, or that appears twice (`FieldTooMany`).
  - The host layout changed after an update.
  - The workflow was built for a different screen model (24x80 vs 27x132); with Get Text at Position this gives `InvalidCoordinates`.

  It fails on every run, for every record.
- **D. The session reports no input fields at all.**
  - **VT and ANSI terminal types** (`TerminalType` 2 and 4 in the connection string) have no field attributes. Direct Connection reports each row as one protected field, so no Set Field ever finds an input field.
  - **Basic Mode** (`EhllBasicMode` true in the connection string) skips field parsing on every screen.

  Every field-based activity fails, from the first one, while Get Text and Wait Screen Text work. These sessions take input through Move Cursor and Send Keys.

What to look for:
- **What the screen said.** Look for host messages or screen text the workflow logged just before the fault, for example a Get Text of the message line after opening the record. A message such as "in use", "locked", "display only", "not authorized" or an error code points to A or B.
- **Same run, other records.** If the same activity worked for earlier records in the same job or in earlier jobs, the coordinates are right and this record's screen differs: A or B. If it never worked, the cause is C.
- **The step before the fault.** Was the right key sent, and was there a wait for the target screen? Missing waits can leave the previous screen displayed (B).
- **The workflow's coordinates or label**, against the field layout of the screen.
- **The connection string** (Terminal Session `ConnectionString` in the workflow source): `TerminalType`, and `EhllBasicMode` (D).

## Investigation

1. **Identify the faulted activity** from the workflow stack in the job's `Info` (`uip or jobs get <job-key> --output json`). Record its type, `Row`/`Column` or `LabeledBy`/`FollowedBy`/`Index`, and the record being processed if the logs show it.
2. **Read the job logs** (`uip or jobs logs <job-key> --output json`):
   - host messages or screen text logged for this record;
   - which earlier records passed through the same activity.
3. **Read the workflow** from the last AID key to the faulted activity:
   - the screen the workflow expects (its Wait activity's text);
   - whether anything checks the screen's mode or message before writing.
4. **Check the history.** Run `uip or jobs list --folder-key <folder-key> --process-name <process> --output json`. Has this activity ever succeeded? Did it fail for the same record before?
5. **Pick the branch.**
   - Works for other records, and the host message names a lock, mode or authority problem → **A**.
   - An error or other screen is shown → **B**.
   - Never worked, or fails for every record → **C**.
   - Every field-based activity fails, on a VT session or with Basic Mode on → **D**.

## Resolution

- **A — field protected for this record:**
  - Before writing, read the host's message line or the screen's mode indicator.
  - Handle the known states as business exceptions: skip the record, queue it for a later retry, or hand it to a person. Do not try to force the write.
  - Retrying immediately does not help while the record stays locked or read-only.
  - Raising timeouts does not help either: the screen is already displayed.
- **B — wrong screen displayed:**
  - Add a Wait Screen Text or Wait Text at Position for the target screen's title after the AID key.
  - Handle the error or message screens the host can return; see [terminal-wait-text-timeout.md](./terminal-wait-text-timeout.md).
- **C — wrong coordinates or label:**
  - Re-capture the field with the Terminal recorder, or read the field list on the live screen.
  - Use the first input character's position for Set Field at Position.
  - For Set Field, copy the full label text, and add `Index` when the label repeats.
  - Labels survive layout shifts better than positions.
  - For `InvalidCoordinates`, keep `Row`/`Column`/`Length` inside the session's screen size.
- **D — no fields in the session:**
  - On a VT session, use Move Cursor and Send Keys (Send Keys Secure for passwords) instead of Set Field / Get Field.
  - With Basic Mode on, turn it off in the connection settings if the emulator supports full mode. Otherwise use the same Send Keys pattern.

Answer with the faulted activity, the position or label it targeted, what the screen showed for that record (from the logs), and why no input field was there.
