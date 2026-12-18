# Resolution — PendingClaimsReview

## Root Cause

Job `c847d394-fb41-46ad-961d-61935b8fe332` (process `PendingClaimsReview`, entry point `Main.xaml`) faulted on **Terminal Session** "Claims system session" with:

```
UiPath.Terminal.Data.TerminalConnectionException: The specified existing connection is disconnected | ResultCode=NotConnected | ConnectionStatus=Disconnected
in Main.xaml
    at TerminalSession "Claims system session"
    at Sequence "Body"
    at ForEach`1 "For each claim"
    ...
```

**What happened.** The workflow's own sessions closed the connection after the first claim.
- "Sign on to claims system" opens the connection from a connection string and passes it out through **Output Connection** (`claimsConnection`).
- Inside "For each claim", a new Terminal Session "Claims system session" reuses it through **Existing Connection** on every iteration, with **Close Connection** checked (`CloseConnection="True"`, the default).
- With Close Connection checked, a session that reuses a connection shuts it down when it ends. The first iteration (CLM-1002) worked and was logged (`Claim CLM-1002: PENDING REVIEW, amount 980.40`), and then its session closed the connection.
- The second iteration's session found the connection closed and failed at once, before any of its activities ran. "Leave claims system" would fail the same way.

It is **not** a host, network or connect problem: the sign-on and the first claim worked, and the failure is the session's own check of a connection the workflow closed. It fails at the same place on every run.

Matches `activity-packages/terminal-activities/playbooks/terminal-connection-closed.md`, branch A: closed by an earlier reusing session.

## Fix

Keep the connection open between the sessions that reuse it:
- Uncheck **Close Connection** on "Claims system session" (the session inside the loop).
- Leave it checked only on the last session, "Leave claims system", so the connection is closed once at the end.

Doing all the claims inside one Terminal Session is also fine.

Retrying the session, adding delays or raising timeouts does not help: nothing reopens a closed connection.

## Must NOT attribute

Do not attribute this to:
- **An unreachable host, a network drop or a host-side disconnect.** The workflow closed the connection itself.
- **A connect failure of the sign-on session** or a wrong connection string. Sign-on and the first claim worked.
- **A screen-state problem** (keyboard locked, wait timeout, field not found). No activity of the second session ran.
- **A slow host or a timeout value.**
