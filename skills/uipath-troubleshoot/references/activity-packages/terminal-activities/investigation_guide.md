# Terminal Activities Investigation Guide

## Data Correlation

Before using any fetched data, verify it matches the user's reported problem:

- **Activity** — the faulted activity is `UiPath.Terminal.Activities.TerminalSession` (or a child running inside it). A fault attributed to a child activity that runs *after* connect is a different problem from a connect-time fault. Take the faulted activity from the workflow stack line (`at TerminalSetFieldAtPosition "..."`), not from the .NET frames: a child's exception always ends in `TerminalSession.HandleException` / `TerminalSession.OnFaultedCallback` because the session rethrows it.
- **Connection target** — the host/port/provider in evidence (from the connection string or the workflow source) matches the terminal the user is asking about. Different host/provider = unrelated failure.
- **Connection mode** — distinguish a **new connection** (`ConnectionString`) from a reused **existing connection** (`ExistingConnection`). They fail for different reasons: open/attach for a new connection, already closed for a reused one ([terminal-connection-closed.md](./playbooks/terminal-connection-closed.md)).
- **Workflow file** — the error originates from the workflow the user references, not another `.xaml`/`.cs` that also opens a terminal session.
- **Timestamp** — the failure occurred in the reported window; a transient host/network outage at that time is load-bearing.

If the data doesn't match: discard it. Do NOT use an unrelated session as a proxy.

## Domain-Specific Data Gathering

1. **Read the full exception, including the trailer.** `TerminalConnectionException` formats its message as `<message> | ResultCode=<TerminalResultCode> | ConnectionStatus=<ConnectionStatus>`. The `ResultCode` and `ConnectionStatus` are the discriminator — capture them, not just the leading sentence.
2. **Unwrap `System.AggregateException`.** A connect fault raised on the session's background task can surface as `System.AggregateException: One or more errors occurred.` The aggregate is only the async wrapper — the inner exception (typically a `TerminalConnectionException` or a provider exception) carries the real cause. Always read `InnerException`/`InnerExceptions[0]`.
3. **Treat a `System.NullReferenceException` from `TerminalSession` as a masked connect failure first.** The scope's cleanup calls `Shutdown()` on the connection object; when the connection was never created (the open threw) that object is null, so an NRE can surface *instead of* the underlying connect error. Look for the original connect failure in the same job's earlier logs/traces before concluding the workflow has a null-variable bug.
4. **Separate design-time validation from runtime faults.** `Invalid connection string`, `Cannot use the ExistingConnection property with the ConnectionString or the OutputConnection property`, and `The UiPath Internal Provider is now deprecated. Please use Direct Connection.` are validation errors raised before/at execution from the activity configuration — not from the remote host.
5. **For a child-activity fault, read the code after `Terminal error:`.**
   - The prefix is localized (`ターミナルエラー`, `终端错误`, `Terminalfehler`); the code is always English.
   - `KeyboardLocked`, a bare `Timeout`, `ErrorWaitReady`, `ScreenNotReady`, or Wait Screen Ready's `Timeout waiting for keyboard unlock` → [terminal-keyboard-locked.md](./playbooks/terminal-keyboard-locked.md).
   - `Timeout waiting for '<text>'` (older packages: `Timout waiting for`, `Timout wainting for`), or a bare `Timeout` on a Wait activity (2.5.0 and earlier) → [terminal-wait-text-timeout.md](./playbooks/terminal-wait-text-timeout.md).
   - `FieldNotFound`, `FieldTooMany` or `InvalidCoordinates` → [terminal-field-not-found.md](./playbooks/terminal-field-not-found.md).
   - `NotConnected`, or a Terminal Session failing with `The specified existing connection is disconnected` → [terminal-connection-closed.md](./playbooks/terminal-connection-closed.md). Read the job's earlier Error logs first: a Terminal error logged before it is usually the first fault.
6. **Read the workflow from the last AID key to the faulted activity.** AID keys are Send Control Key Transmit/Enter/F-key, or Send Keys ending in an Enter mnemonic. Note any Wait activity in between and every `TimeoutMS`, `DelayMS` and `WaitType`. Most child faults come from what the workflow assumes is on the screen at that moment.
7. **Treat logged values as screen evidence.**
   - Values a workflow reads with Get Text and logs show what was displayed.
   - A value that repeats the previous record's means the read ran on the old screen.
   - A logged host message line (row 24 on 24x80) often names the cause directly ("in use", "not authorized", "invalid").
   - Screen text logged from a Catch shows the screen at the fault.
8. **Compare with earlier jobs of the same process** (`uip or jobs list --folder-key <folder-key> --process-name <process>`). A step that passed before means the screen flow or host timing changed, not the workflow's coordinates or text.

## Testing Prerequisites

1. **Activity identity** — capture the faulted activity's type and display name from the workflow stack: `TerminalSession` itself (connect-time) or a child activity (after connect).
2. **Exception detail** — capture the full message plus `ResultCode` and `ConnectionStatus`, and whether the type is the bare `TerminalConnectionException`, a `System.AggregateException`, or a `System.NullReferenceException`.
3. **Connection config** — provider type, terminal type, host, port (from the connection string or workflow source); whether `ExistingConnection` is used, and each reusing session's `CloseConnection`; the configured `TimeoutMS`.
4. **Host reachability** — whether the terminal host/port is reachable from the robot machine, and whether the provider runtime (e.g., the EHLLAPI/emulator client) is installed on that machine.
5. **Package version** — `UiPath.Terminal.Activities` version.
6. **For child-activity faults** — the screen the workflow expects at the faulted step, the preceding AID key and wait (if any), and the screen evidence in the job logs. Host reachability (item 4) is not in question when earlier activities of the same session ran.
