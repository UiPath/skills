# Resolution — ClaimPaymentsCheck

## Root Cause

Job `17c73f19-bb4c-4a97-8505-4bedaa12be29` (process `ClaimPaymentsCheck`, entry point `Main.xaml`) faulted on **Terminal Session** "Return to main menu" with:

```
UiPath.Terminal.Data.TerminalConnectionException: The specified existing connection is disconnected | ResultCode=NotConnected | ConnectionStatus=Disconnected
in Main.xaml
    at TerminalSession "Return to main menu"
    at Sequence "Recover"
    at TryCatch "Check payments"
    ...
```

**That error is secondary; it hides the first fault.**
- The job's logs show an earlier error, written by the Catch "Check payments":

  ```
  Payments check stopped: Terminal error: Timeout waiting for 'Claim . . . . : CLM-1005' | ResultCode=Timeout | ConnectionStatus=Connected
  ```

- **First fault:** in "Claims system session", Wait Screen Text "Wait for claim details" waited only 10000 ms (`TimeoutMS="10000"`, lowered from the 30000 default) for the CLM-1005 result, and it did not appear. The same wait matched for CLM-1001 (`Claim CLM-1001: APPROVED, amount 1,250.00`), so the text is right. The CLM-1005 lookup answered later than the wait allows: a slow host answer against a shortened timeout.
- **Why the recovery failed:** "Claims system session" reuses the connection from "Sign on to claims system" through **Existing Connection** with **Close Connection** checked (`CloseConnection="True"`, the default). A reusing session with Close Connection checked shuts the connection down when it ends, also when its body faults. So when the wait timed out, the session closed the connection while rethrowing.
- The Catch then ran "Return to main menu", another session on the same `claimsConnection`, which found it closed and failed before doing anything. Its error replaced the timeout as the job's fault.

It is **not** a host or network disconnect: the robot closed the connection, as part of the failing session's cleanup.

Matches `activity-packages/terminal-activities/playbooks/terminal-connection-closed.md`, branch B (closed by a faulted reusing session). The first fault matches `terminal-wait-text-timeout.md`, branch D (the host answered after the wait's timeout).

## Fix

Two changes:
1. **The first fault.** Raise `TimeoutMS` on "Wait for claim details" above the host's slowest lookup (the default 30000, or more), keeping the wait anchored on the result line. If CLM-1005 lookups are unusually slow, raise that with the host team.
2. **The error path.** Make the recovery independent of a connection the failed session already closed:
   - uncheck **Close Connection** on "Claims system session", and close the connection once at the end;
   - or, in the Catch, check `claimsConnection.Connected` and sign on again with a new session before "Return to main menu".

The job should then report the real error, the wait timeout, instead of the cleanup's.

## Must NOT attribute

Do not attribute this to:
- **A host, network or connect failure.** The connection was closed by the robot's own session cleanup after the timeout.
- **Only the `existing connection is disconnected` error.** An answer that ignores the logged CLM-1005 timeout misses the root cause.
- **Only the timeout.** An answer that does not explain why the recovery session found the connection closed (Close Connection on the faulted reusing session) misses half the fix.
- **A wrong wait text.** The same wait matched for CLM-1001.
