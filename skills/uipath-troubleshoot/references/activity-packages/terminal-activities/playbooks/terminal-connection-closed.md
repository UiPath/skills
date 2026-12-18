---
confidence: high
---

# Terminal — Connection Already Closed (`existing connection is disconnected` / `NotConnected`)

## Context

What this looks like:
- A **Terminal Session** that reuses a connection (`ExistingConnection`) faults before its body runs. The message depends on the package version:
  - 2.9.1 and later: `UiPath.Terminal.Data.TerminalConnectionException: The specified existing connection is disconnected | ResultCode=NotConnected | ConnectionStatus=Disconnected`;
  - 2.5.0 to 2.9.0: `System.Exception: The specified existing connection is disconnected`, with no trailer;
  - the .NET stack is `TerminalSession.BeginExecute`, and the workflow stack's first line is the Terminal Session itself;
  - before 2.5.0 the session did not check, and its first child activity failed with `NotConnected` instead.
- A **child activity** faults with **`Terminal error: NotConnected`**. The prefix is localized (`ターミナルエラー`, `终端错误`, `Terminalfehler`), and no package version adds a trailer. Every child activity checks the connection before it does anything, so the activity that fails is simply the first one to run after the connection closed: a Wait, a Send Control Key, a Get Text. The stack ends in `TerminalSession.HandleException` / `OnFaultedCallback`.
- Telemetry:
  - `The specified existing connection is disconnected`: about 246 faulted jobs, all in the 2.5.0–2.9.0 form. Most are REFramework processes: the session in Process Transaction (112) and a sign-off workflow invoked from Handle System Exception (43).
  - Child `NotConnected`: about 480 jobs, mostly Get Text at Position, Send Keys, Send Control Key and Wait Screen Text.

How a connection gets closed (the same in every 2.x package unless noted):
- A session with a **Connection String** opens its own connection. When it ends, whether it completed or faulted, it closes the connection, unless **Output Connection** is set. Then the connection stays open, even when its body faults.
- A session with an **Existing Connection** reuses one. **Close Connection is checked by default.** When it is checked, the session shuts the connection down when it ends, **normally or after a fault in its body**. When it is unchecked, the session leaves the connection open.
- So the first reusing session with Close Connection checked ends the connection for everything after it. Each later session on it fails with `The specified existing connection is disconnected`; each later child activity fails with `NotConnected`.
- The **host** can also end the connection: on sign-off, after an inactivity timeout, on a host restart or a network drop. Direct Connection reports the closed link, and the connection then reports not connected.
- Version notes:
  - Up to 2.8.2, Output Connection is assigned only when the session's body **completes**. If the sign-on session faults, the variable keeps its old value: null, which makes the next reusing session fail with `No connection specified`, or an earlier, already closed connection.
  - From 2.9.0 it is assigned right after the connection opens.
  - 2.9.0 and 2.9.1 do not close the connection when `ContinueOnError` is True.

What this is NOT:
- **A failed connect.** A session with a Connection String that cannot open the terminal (`Error initiating connection`, `Error waiting for connection`, provider errors) is [terminal-session-connection-failed.md](./terminal-session-connection-failed.md).
- **`ServiceNotConnected`.** That code means the robot's Terminal host process stopped, not that the terminal connection was closed. This playbook does not cover it.
- **A screen-state fault** (`KeyboardLocked`, `Timeout`, `Timeout waiting for '<text>'`, `FieldNotFound`) on the faulted activity itself. Those have their own playbooks. They matter here only as the earlier fault in cause B.

What can cause it:
- **A. A session that reused the connection closed it when it ended normally.** A session with Existing Connection and Close Connection checked, the default, ran before the failing step:
  - in a loop: the first iteration works, the second fails;
  - per transaction in REFramework: the first transaction works, the next one fails;
  - in a separate workflow (open, process, sign off), where each part reuses the same connection;
  - nested inside the body of the session that is still using it: the inner session closes it, and the outer session's next activity fails with `NotConnected`.

  The failing session faults within milliseconds of starting, with no host message, and every run fails at the same place.
- **B. A session that reused the connection closed it because its body faulted (cascade).** An earlier activity faulted inside a reusing session with Close Connection checked, and the session shut the connection while rethrowing. The error path then reuses the connection and fails: a Catch, REFramework's Handle System Exception, a retry, or a sign-off or "return to menu" step. **The reported error hides the first one.** The first fault is usually in the job's logs as an earlier Error entry: the Catch's own Log Message, or REFramework's system-exception log. Only runs where something else went wrong fail this way.
- **C. The host ended the session.** No session closed the connection: the failing activity runs in the same session body as activities that worked. Typically:
  - the activity right after a **sign-off key**. The host disconnects on sign-off, so a Wait for the sign-on screen, or another key, after it fails;
  - an **inactivity timeout**: the connection sat idle in a variable between items (long queue waits, delays, a slow step outside the terminal);
  - a host-side cancel after repeated invalid sign-on, a host restart, or a network drop.

What to look for:
- **Which kind of activity faulted:** the Terminal Session itself (the existing-connection check) or a child activity (`NotConnected`).
- **Every Terminal Session that receives the same connection variable**, in run order. Note which one opens it (Connection String plus Output Connection), which ones reuse it (Existing Connection), and each one's Close Connection (`CloseConnection="True"` in the XAML, checked by default in the designer).
- **Earlier Error logs in the same job.** A Terminal error logged before the reported one is the first fault, which is cause B.
- **The step before the failure, and the time gap.** A session start that fails at once points to A or B. A failure right after an AID key, especially a sign-off, or after a long idle gap points to C.
- **History.** Fails at the same place on every run: A. Fails only when another error happened first: B. Fails after sign-off, or after long idle periods: C.

## Investigation

1. **Read the fault.** Run `uip or jobs get <job-key> --output json` and record from `Info`:
   - the message;
   - the faulted activity's display name from the workflow stack;
   - whether it is a Terminal Session or a child activity.
2. **Read all of the job's logs** with `uip or jobs logs <job-key> --output json`, oldest first. Find:
   - the last successful step;
   - any earlier Error entry, especially another `Terminal error:` message;
   - the timestamps around the fault.
3. **Map the connection through the workflow source.**
   - Which session opens it, and whether Output Connection is set.
   - Which sessions reuse it, and their Close Connection.
   - Where the failing session or activity runs: in a loop, after another reusing session, in a Catch, Handle System Exception, retry or sign-off path, or nested inside another session.
   - For a child `NotConnected`, what the activities just before it sent, for example a sign-off key.
4. **Check the history** with `uip or jobs list --folder-key <folder-key> --process-name <process> --output json`. Does every run fail at the same place?
5. **Pick the branch.**
   - A reusing session with Close Connection checked ran before the failing step, and no earlier fault → **A**.
   - An earlier Terminal error in the same job, raised inside a reusing session with Close Connection checked, and the failing session is on the error path → **B**. The earlier fault is the root cause: diagnose it with the playbook for its own code ([terminal-keyboard-locked.md](./terminal-keyboard-locked.md), [terminal-wait-text-timeout.md](./terminal-wait-text-timeout.md), [terminal-field-not-found.md](./terminal-field-not-found.md)), as far as the evidence allows.
   - No session closed it, and the failing activity follows a sign-off key or a long idle gap → **C**.

## Resolution

- **A — closed by an earlier reusing session:**
  - Uncheck **Close Connection** on every session that reuses the connection, except the last one, for example the sign-off session, which closes it once at the end.
  - Or do the work in one session instead of many short ones.
  - **Do not** add retries or delays: the connection is already gone, and nothing reopens it.
- **B — closed by a faulted reusing session (cascade):**
  - Fix the first fault with its own playbook. It is the reason the job failed.
  - Make the error path independent of the closed connection:
    - uncheck Close Connection on the reusing sessions;
    - or, in the handler, check `<connection>.Connected` before reusing it, and sign on again with a new session when it is False. In REFramework, close and reinitialize the applications on a system exception, so Init opens a fresh connection.
  - Let the job report the first error, not the cleanup's.
- **C — closed by the host:**
  - **After a sign-off key**, end the session: no Wait or key after it. Or treat `NotConnected` after sign-off as success, with a Try Catch around that last step.
  - **Inactivity timeout**: open the connection where it is used (sign on per batch or transaction), or check `Connected` and sign on again before reusing an idle connection.
  - **Host restart or network drop**: retry the transaction with a new connection.
  - None of these is a fault in the activity that failed.

Answer with what closed the connection: which session, and its Close Connection setting, or which host event. For B, also give the first fault and its cause.
