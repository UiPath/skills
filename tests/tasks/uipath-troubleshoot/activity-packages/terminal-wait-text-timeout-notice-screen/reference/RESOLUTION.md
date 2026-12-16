# Resolution — MorningClaimsReport

## Root Cause

Job `1039cb0b-5430-4e2c-9947-82653bd80c2f` (process `MorningClaimsReport`, entry point `Main.xaml`) faulted in **Wait Screen Text** "Wait for main menu" with:

```
UiPath.Terminal.Data.TerminalConnectionException: Terminal error: Timeout waiting for 'MAIN MENU' | ResultCode=Timeout | ConnectionStatus=Connected
in Main.xaml
    at TerminalWaitScreenText "Wait for main menu"
    at Sequence "Try"
    at TryCatch "Collect claim statuses"
    ...
```

**What happened.** After sign-on, the host showed a **SYSTEM NOTICE** screen instead of the main menu, and the workflow does not handle it.
- The workflow signs on (**Sign on**, Send Control Key `Transmit`), then waits up to 30000 ms for `MAIN MENU`.
- The Catch "Collect claim statuses" logged the screen at the fault:

  ```
  SYSTEM NOTICE
  The claims system will be unavailable on Saturday from 22:00 to 23:30
  for scheduled maintenance. Work in progress is saved automatically.
  ...
  PRESS ENTER TO CONTINUE
  ```

- The notice waits for Enter, so `MAIN MENU` never appeared, and the wait timed out after its full 30 s.
- The earlier job `29a529fe-afa5-4436-abc6-68066a931d70` ran the same package successfully: it reached the main menu and logged three claim statuses. The notice is not always shown, so the workflow worked before.

It is **not** a connection failure (`ConnectionStatus=Connected`), and not a slow host: the host had finished drawing a screen and was waiting for input.

Matches `activity-packages/terminal-activities/playbooks/terminal-wait-text-timeout.md`, branch A: the host showed a different screen.

## Fix

Handle the optional notice screen after **Sign on**:
- Detect it, for example with Get Text and a check for `PRESS ENTER TO CONTINUE` / `SYSTEM NOTICE`, or with a short Wait Screen Text for that text inside a Try Catch.
- When it is shown, send **Send Control Key** `Transmit` (Enter).
- Then wait for `MAIN MENU` as before.

The check must be conditional, because the notice does not appear on every run. A loop that waits for either the notice or the main menu is also fine.

**Raising `TimeoutMS` on "Wait for main menu" is not a fix.** The menu never comes until the notice is dismissed.

## Must NOT attribute

Do not attribute this to:
- **A Terminal Session connection failure**, an unreachable host or network problem.
- **A host that is only slow.** The screen at the fault was a finished prompt waiting for input.
- **Wrong credentials or rejected sign-on.** The screen is a notice, not a sign-on error, and the same credentials worked earlier.
- **A wrong or misspelled wait text.** `MAIN MENU` matched in the earlier successful run.
- **A package, robot or machine change.**
