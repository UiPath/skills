# Resolution — ClaimsAgingReport

## Root Cause

Job `314176d2-78e7-49eb-ae64-51b58e029592` (process `ClaimsAgingReport`, entry point `Main.xaml`) faulted in **Wait Screen Text** "Wait for sign on screen" with:

```
System.Exception: Terminal error: NotConnected
in Main.xaml
    at TerminalWaitScreenText "Wait for sign on screen"
    at Sequence "Do"
    at TerminalSession "Claims system session"
    ...
```

**What happened.** The host ended the session when the workflow signed off, and the workflow then waited for a screen on the closed connection.
- The whole job runs in one Terminal Session, "Claims system session", with its own connection string. No other session reuses or closes the connection.
- All three claims were read and logged (CLM-1001, CLM-1004, CLM-1006). Then the workflow returned to the main menu (F3, Wait for main menu) and sent **Send Control Key F3 "Sign off"** on the main menu, whose PF3 means sign off.
- The host signed the user off and closed the connection. The next activity, "Wait for sign on screen", checks the connection before it reads the screen, found it closed, and failed with `NotConnected`. The workflow expects the host to show the sign-on screen again after sign-off, but this host disconnects instead.
- The report's work was already done when the job faulted.

It is **not** a connect failure or an unreachable host (every earlier step worked), and not the workflow's own sessions closing the connection (there is only one session, and no Existing Connection).

Matches `activity-packages/terminal-activities/playbooks/terminal-connection-closed.md`, branch C: the host ended the session.

## Fix

End the session after the sign-off key:
- Remove "Wait for sign on screen" (and anything else after "Sign off"), so Terminal Session ends after the sign-off.
- Or, if confirming the sign-off matters, wrap that last wait in a Try Catch that treats `NotConnected` after the sign-off as success.

Raising `TimeoutMS` or retrying does not help: the host has closed the connection.

## Must NOT attribute

Do not attribute this to:
- **A Terminal Session connection failure**, an unreachable host or a network outage.
- **Close Connection or connection reuse.** There is one session and no Existing Connection.
- **A slow host or a wait timeout.** The error is `NotConnected`, not a timeout.
- **A wrong wait text.**
