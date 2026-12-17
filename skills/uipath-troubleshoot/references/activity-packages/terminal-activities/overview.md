# Terminal Activities

Activities from the `UiPath.Terminal.Activities` package for automating terminal/mainframe emulators (IBM 3270/5250 via EHLLAPI, VT, and other providers). All work happens inside a **Terminal Session** (`TerminalSession`) scope: it opens a connection, runs its child activities against the live screen, then closes the connection.

## How Terminal Session Works

`TerminalSession` is an `AsyncNativeActivity`. On execute it:

1. Resolves the connection — either a new connection from a serialized **connection string** (provider type, terminal type, host, port, SSH credentials) or a passed-in **existing connection** (`ExistingConnection`).
2. Opens it on a background task: `provider.CreateConnection(...)` → `connection.Start(...)` → `connection.WaitConnected(timeout)`. The provider launches/attaches the emulator host process and negotiates the session.
3. Runs the child `Body` against the connected session, then closes the connection, whether the body completed or faulted. A session that opened the connection keeps it open only when `OutputConnection` is set. A session that reused one closes it unless `CloseConnection`, checked by default, is unchecked.

Faults come from two places:

- **The connection step.** The emulator host is external (a separate process, DLL or remote host), so an unreachable host, a wrong provider or port, a missing provider DLL, or a slow negotiation surface here, before any screen interaction runs.
- **The child activities, after the session is connected.** These are more common in telemetry than connect faults, about 4 to 1 among faults that carry a message. A child activity's exception is caught by the session, which closes the connection (unless it is kept open, as above) and rethrows it. The stack therefore ends in `TerminalSession.HandleException` / `TerminalSession.OnFaultedCallback` even though the session itself did not fail. The faulted activity is the one in the workflow stack line (`at TerminalSetFieldAtPosition "..."`).

## How Child Activities Interact With the Screen

- The robot works against the screen the host last sent. Sending an **AID key** (Transmit/Enter, F1–F24, Clear, PA1–PA3) on a 3270/5250 host locks the keyboard until the host sends its answer.
- **Send Control Key does not wait for that answer.** Its `DelayMS` (default 1000) is a fixed sleep.
- **Write activities wait briefly for the unlock, then fail** with `KeyboardLocked` or `Timeout`: Set Field, Set Field at Position, Send Keys, Move Cursor. The default `TimeoutMS` is 5000.
- **Read activities do not fail on a locked keyboard.** Get Text and Get Text at Position read the old screen.
- **Wait Screen Text, Wait Field Text, Wait Text at Position and Wait Screen Ready** are how a workflow synchronizes with the host. Their default `TimeoutMS` is 30000.
- **Messages.** Child errors read `Terminal error: <code>`, with the prefix localized and the code in English. Wait activities add ` | ResultCode=<code> | ConnectionStatus=<status>` from package 2.9.1 on.

## Key Properties

- **ConnectionString** — serialized connection config (provider type, terminal type, host, port). Mutually exclusive with `ExistingConnection`/`OutputConnection`.
- **ExistingConnection** — reuse a `TerminalConnection` opened by an earlier session. Must still be `Connected`.
- **CloseConnection** — for a session with `ExistingConnection`: shut the connection down when the session ends, normally or after a fault. Checked by default, so the first reusing session ends the connection for every later one.
- **OutputConnection** — emit the opened connection for reuse; keeps it alive after the scope.
- **TimeoutMS** — connect / wait-connected timeout. **DelayMS** — post-connect settle delay.
- **ContinueOnError** — when true, swallows the fault and continues.

## Common Failure Patterns

- **Connection failed** — the session cannot open or attach the terminal: unreachable host / wrong port, invalid connection string, the provider host process/DLL is missing, the terminal service is unavailable, or the connect/wait times out. Surfaces as a `TerminalConnectionException` (a `System.Exception`) carrying `... | ResultCode=<code> | ConnectionStatus=<status>`, or its async-wrapped `System.AggregateException` form. See [terminal-session-connection-failed.md](./playbooks/terminal-session-connection-failed.md).
- **NullReferenceException on a never-opened session** — a `System.NullReferenceException` raised while the scope cleans up a connection that was never established (the real connect error is masked by the cleanup NRE), or because a passed `ExistingConnection` is null/disposed. See [terminal-session-null-reference.md](./playbooks/terminal-session-null-reference.md).
- **Host has not answered yet** — `Terminal error: KeyboardLocked`, a bare `Terminal error: Timeout`, `ErrorWaitReady` or `ScreenNotReady` on an input or read activity, or Wait Screen Ready's `Timeout waiting for keyboard unlock`. Usually an AID key not followed by a wait for the result screen. See [terminal-keyboard-locked.md](./playbooks/terminal-keyboard-locked.md).
- **Wait activity timed out** — `Terminal error: Timeout waiting for '<text>'` (older packages: `Timout waiting for`, or a bare `Timeout` on the Wait activity in 2.5.0 and earlier). The expected text never appeared. See [terminal-wait-text-timeout.md](./playbooks/terminal-wait-text-timeout.md).
- **Connection already closed** — a reusing session fails with `The specified existing connection is disconnected`, or a child activity with `Terminal error: NotConnected`. An earlier reusing session closed the connection (Close Connection is checked by default), a session closed it when its body faulted (the reported error then hides the first one), or the host ended the session (sign-off, inactivity timeout). See [terminal-connection-closed.md](./playbooks/terminal-connection-closed.md).
- **Field not found** — `Terminal error: FieldNotFound` / `FieldTooMany` / `InvalidCoordinates`. No input field at that position or with that label on the displayed screen. See [terminal-field-not-found.md](./playbooks/terminal-field-not-found.md).

## Package

NuGet: `UiPath.Terminal.Activities`
