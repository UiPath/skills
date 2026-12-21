# Resolution — ClaimStatusLookup

## Root Cause

Job `b03b0581-eca3-4bdd-89bd-df9799f3f0e7` (process `ClaimStatusLookup`, entry point `Main.xaml`) faulted in **Set Field at Position** "Enter claim number" with:

```
System.Exception: Terminal error: KeyboardLocked
in Main.xaml
    at TerminalSetFieldAtPosition "Enter claim number"
    at Sequence "Body"
    at ForEach`1 "For each claim"
    ...
   at UiPath.Terminal.Activities.TerminalSession.HandleException(...)
   at UiPath.Terminal.Activities.TerminalSession.OnFaultedCallback(...)
```

**What happened.** The workflow sent a claim search to the mainframe and moved on before the host answered.
- Each loop iteration does: **Set Field at Position** claim number → **Send Control Key** `Transmit` "Search claim" → **Get Text at Position** status and amount → **Log Message**. Nothing waits for the search result. There is no Wait Screen Text, Wait Text at Position or Wait Screen Ready after the Transmit.
- After Transmit, the 3270 keyboard stays locked until the host sends the result screen. The host was slow to answer the CLM-1003 search.
- **The reads did not fail. They returned the previous screen.** The log shows `Claim CLM-1003: PENDING REVIEW, amount 980.40`, identical to `Claim CLM-1002: PENDING REVIEW, amount 980.40`. Get Text at Position read the CLM-1002 result while the keyboard was still locked.
- The next iteration's **Set Field at Position** waited up to its `TimeoutMS` (5000) for the keyboard to unlock, then faulted with `KeyboardLocked` (12:24:17.483 log → 12:24:22.810 error, about 5.3 s).

**Supporting evidence (not required).** The earlier job `99bc3453-14ec-41d5-aeb2-52365c05cb6b` of the same process failed at the same activity after the same stale `CLM-1003` log line, but with `Terminal error: Timeout`. It is the same condition: Set Field's keyboard wait and its overall timeout are both `TimeoutMS`, so either message can win.

It is **not** a connection failure. The session was connected; sign-on, the menu and two searches worked. The `TerminalSession.HandleException` / `OnFaultedCallback` frames are the session rethrowing its child activity's exception.

Matches `activity-packages/terminal-activities/playbooks/terminal-keyboard-locked.md`, branch A: the workflow does not wait for the host's answer.

## Fix

After **Search claim** (Send Control Key Transmit), add a wait for the search result **before** reading it. For example:
- Wait Screen Text for the result line that contains the searched claim number (`"Claim . . . . : " + claimNumber`);
- or a Wait Text at Position or Wait Screen Ready.

Give it a timeout that covers the host's slowest answer, for example the Wait default of 30000 ms. With that wait in place, the reads see the right screen and the next Set Field finds the keyboard unlocked.

Also re-check the CLM-1003 data from this run: the logged status and amount were stale.

## Must NOT attribute

Do not attribute this to:
- **A Terminal Session connection failure, an unreachable host or network problem.** Earlier activities in the same session worked.
- **Wrong coordinates or a missing field** for Set Field at Position. The same activity worked for CLM-1001, CLM-1002 and CLM-1003.
- **A Wait Screen Text timeout.**
- **Bad input data for CLM-1004.**
- **Credentials or sign-on.**

A diagnosis whose only fix is "raise `TimeoutMS` on Enter claim number" or "raise `DelayMS` on Search claim", without a wait for the result screen before the reads, is incomplete.
