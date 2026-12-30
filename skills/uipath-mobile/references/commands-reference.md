# Commands Reference

Every `uip mobile` command with its options, limits and output fields. Rules for using them: [../SKILL.md](../SKILL.md).

## Contents

- [Common Options and Output](#common-options-and-output)
- [Sessions](#sessions)
- [Screens](#screens)
- [Elements](#elements)
- [Keys](#keys)
- [Gestures](#gestures)
- [Links](#links)
- [Apps](#apps)
- [Contexts](#contexts)
- [Traces](#traces)

## Common Options and Output

| Option | On | Meaning |
| --- | --- | --- |
| `--output json` | Every command | JSON result on stdout. |
| `--session <SESSION_NAME>` | Every command but `sessions` | Required. The session the command acts on. |
| `--description '<DESCRIPTION>'` | Every action | Required. What the action does for the task or the test step. |
| `--state-dir <STATE_DIR>` | Every command | Optional. Folder that holds one folder per session; default `~/.uipath/mobile`. Pass the same one on every command of a session. |

A session name is up to 64 letters, digits, `-` and `_`, matched in exact case.

Result shape:

```json
{
  "Result": "Success",
  "Code": "<COMMAND_CODE>",
  "Data": {},
  "Instructions": "<NEXT_STEP_TEXT>"
}
```

- `Result`: `Success` (exit 0), `Failure` (exit 1), `ValidationError` (exit 3).
- `Instructions`: present when the command has a next step to name, on success too.
- A list command (`sessions list`, `elements list`, `contexts list`) returns `Data` as an array, with `Pagination`: `Returned`, `Limit`, `Offset`, `Total`, `HasMore`. Page with `--limit <N>` and `--offset <N>`.
- A failure adds `ErrorCode`, `Message` and `Retry` (`RetryWillNotFix`, `RetryLater`, `RetryAfter10Seconds`). A failed server call adds `Context.HttpStatus` and `Context.WebDriverError`. A failed action adds the screen as it is then in `Data`.

**Screen shape.** `screens get` and every action return it in `Data`:

| Field | Meaning |
| --- | --- |
| `Session`, `Platform`, `AppId` | Session name, `Android` or `iOS`, the app in front. |
| `Width`, `Height` | Size of the screen, in the units of `X` and `Y`. |
| `ElementCount`, `HiddenRows` | Elements on the screen, and how many the table leaves out. |
| `WebViews` | Web views on a native screen. Above 0: a page can be reached with `contexts switch`. |
| `Elements.Columns`, `Elements.Rows` | The table: `Ref`, `Class`, `Text`, `Id`, `Description`, `X`, `Y`, `Flags`. `X` and `Y` are the element's centre. |
| `Screenshot` | Path of a PNG of the screen, `<STATE_DIR>/<SESSION_NAME>/screens/NNNN.png`. |
| `Context`, `Url`, `Title` | On a page only. |
| `Action`, `SettledMs` | On an action only: what was done, and how long the screen took to settle. |
| `Source` | With `--detail full` on a native screen: path of the saved page source. |

`Flags` is a space-separated list of `clickable`, `long-clickable`, `focusable`, `scrollable`, `checked`, `unchecked`, `password`, `focused`, `selected`, `covered`, `disabled`.

## Sessions

### sessions create

```bash
uip mobile sessions create '<SESSION_NAME>' --server-url '<APPIUM_SERVER_URL>' --input <CAPABILITIES_FILE> --output json
```

| Option | Required | Meaning |
| --- | --- | --- |
| `--server-url <APPIUM_SERVER_URL>` | Yes | Base URL of the Appium server. A user name, a key, a query or a fragment in it is refused. |
| `--input <CAPABILITIES_FILE>` | Yes | JSON file of W3C capabilities with a `platformName`. |
| `--timeout <SECONDS>` | No | Seconds to wait for a device; default 600. |

- `Data`: `Name`, `Status` (`Open`), `Platform`, `AppId`, `Context`, `SessionId`, `ServerUrl`, `CreatedAt`, usage counts.
- The name of an open session is refused. A closed session's name can be used again.
- Without `appium:newCommandTimeout` in the file the server keeps the device for 300 seconds between commands. A farm can have a shorter idle limit of its own.
- A create that got no answer can still open a session on the server: have the user check the server or the farm before creating again.
- While `UIPATH_MOBILE_FARM_AUTHORIZATION` is set, an `http:` server URL is refused, except a server on the same machine.

### sessions get

```bash
uip mobile sessions get '<SESSION_NAME>' --output json
```

Reads the state folder only. `Data`: as `sessions create`, with `ClosedAt` on a closed session. `Status: Open` says what the state folder holds: a session the server ended still shows `Open` until `sessions delete` closes it here.

### sessions list

```bash
uip mobile sessions list --output json
```

Reads the state folder only. Newest first, open and closed; 20 a page. Each row: `Name`, `Status`, `Platform`, `AppId`, `CreatedAt`.

### sessions delete

```bash
uip mobile sessions delete '<SESSION_NAME>' --yes --output json
```

| Option | Required | Meaning |
| --- | --- | --- |
| `--yes` | Yes | Confirms. Without it: `confirmation_required`. The command never prompts. |
| `--purge` | No | Also removes the session's folder: screenshots, trace and step files. |
| `--stale` | No | In place of a name: ends every open session of the state folder with no command for `--idle-seconds`. |
| `--idle-seconds <SECONDS>` | No | With `--stale`: 60 to 86,400; default 1,800. |

- Ends the session on its server, which frees the device, and marks it closed; the folder stays unless `--purge`.
- A session the server no longer knows is marked closed. A session whose server cannot be reached stays open: run the command again later.
- `--stale` and `--purge` only when the user asks: `--stale` ends other runs' sessions, `--purge` removes files a report may need.

## Screens

### screens get

```bash
uip mobile screens get --session '<SESSION_NAME>' --output json
```

| Option | Required | Meaning |
| --- | --- | --- |
| `--detail <summary\|full>` | No | `summary` (default) lists 80 elements; `full` lists up to 1,000 and saves the page source of a native screen. |

When `HiddenRows` is above 0, `Instructions` says how to list the rest. Prefer `elements list --search` over `--detail full`: it returns only the rows that match.

## Elements

### elements tap

```bash
uip mobile elements tap <REF> --session '<SESSION_NAME>' --description '<DESCRIPTION>' --output json
```

One kind of target per command:

| Target | Form |
| --- | --- |
| Ref | `<REF>` before the options |
| Locator | `--locator '<LOCATOR>' --strategy <STRATEGY>` |
| Point | `--x <X> --y <Y>`, in the units of the `X` and `Y` columns, inside the latest screen |

| Option | Meaning |
| --- | --- |
| `--strategy <STRATEGY>` | Native screen: `accessibility-id`, `id`, `xpath`, `uiautomator` (Android), `class-chain` (iOS). Page: `css`, `xpath`. |
| `--count <N>` | 1 to 5 taps; `2` is a double tap. Default 1. |
| `--duration <MS>` | Milliseconds each tap is held, up to 10,000; `2000` is a long press. Refused on a page. |
| `--force` | Page only: clicks an element another one covers, by a script. Refused on a native screen. |

`Data.Action`: `Name` (`tap`), and `X`, `Y` on a native screen.

### elements set-text

```bash
uip mobile elements set-text <REF> --text '<TEXT>' --session '<SESSION_NAME>' --description '<DESCRIPTION>' --output json
```

Replaces the text of a field. Exactly one of `--text '<TEXT>'` and `--text-file <SECRET_FILE>`, at most 10,000 characters. `--text` on a password field is refused (exit 3). Text from a file shows as `<masked>` in this command's output; a line break at the end of the file is dropped.

### elements clear

```bash
uip mobile elements clear <REF> --session '<SESSION_NAME>' --description '<DESCRIPTION>' --output json
```

### elements get

```bash
uip mobile elements get <REF> --session '<SESSION_NAME>' --output json
```

`Data`: `Ref`, `Attribute`, `Value`. Without `--attribute` the value is the element's whole text. `--attribute <ATTRIBUTE_NAME>` reads one attribute, as the driver names it (`enabled`, `content-desc`). A password field answers `<masked>`.

### elements list

```bash
uip mobile elements list --search '<TEXT>' --session '<SESSION_NAME>' --output json
```

Reads the screen again, so its refs replace the earlier ones. `--search` keeps the elements whose text, description or id holds the text, in any case; without it, every element. 50 a page. Each row is an object with the table's columns as keys. No match: `Data` is `[]` and `Instructions` says so.

## Keys

### keys type

```bash
uip mobile keys type --text '<TEXT>' --session '<SESSION_NAME>' --description '<DESCRIPTION>' --output json
```

Types into the field that has the focus. `--ref <REF>` taps an element first to give it the focus; on a page it types into that element with no tap. Exactly one of `--text` and `--text-file <SECRET_FILE>`; `--text` into a password field is refused.

### keys press

```bash
uip mobile keys press --key <KEY> --session '<SESSION_NAME>' --description '<DESCRIPTION>' --output json
```

`<KEY>`: `back`, `home`, `enter`, `app-switch`, `del`. Android has all five. iOS has `home` and `enter`; the other three fail with `not_supported`. On a page `back` is a step back in its history, on iOS too, and `enter` presses Enter in the field that has the focus.

### keys hide-keyboard

```bash
uip mobile keys hide-keyboard --session '<SESSION_NAME>' --description '<DESCRIPTION>' --output json
```

On iOS it fails with `execution_failed` when the keyboard has no key that hides it: tap outside the field, above the keyboard, or use the app's own control.

## Gestures

### gestures swipe

```bash
uip mobile gestures swipe --direction <DIRECTION> --session '<SESSION_NAME>' --description '<DESCRIPTION>' --output json
```

`<DIRECTION>` is the way the finger moves: `up`, `down`, `left`, `right`. `up` shows what is further down. A swipe covers 65% of the screen through its centre; `<REF>` before the options swipes inside that element. `Data.Action`: `Direction`, `FromX`, `FromY`, `ToX`, `ToY`; on a page `ScrollX`, `ScrollY`. When the new screen lists the same elements as before, `Instructions` says what to try.

## Links

### links open

```bash
uip mobile links open '<URL>' --session '<SESSION_NAME>' --description '<DESCRIPTION>' --output json
```

App session: sends the link to the device as a deep link, for the session's app or the app `--app-id <APP_ID>` names. Browser session: loads the link in the page; the session must be in the page's context, in `NATIVE_APP` it fails with `not_supported`. The link is never printed, and is masked where the new screen shows it.

## Apps

### apps activate

```bash
uip mobile apps activate --session '<SESSION_NAME>' --description '<DESCRIPTION>' --output json
```

Brings the session's app to the front and starts it when it does not run. `<APP_ID>` before the options names another app: an Android package or an iOS bundle id.

### apps terminate

```bash
uip mobile apps terminate --session '<SESSION_NAME>' --description '<DESCRIPTION>' --output json
```

Stops the session's app, or the app `<APP_ID>` names. Terminate then activate starts the app fresh.

## Contexts

### contexts list

```bash
uip mobile contexts list --session '<SESSION_NAME>' --output json
```

Each row: `Name`, `Current`. `NATIVE_APP` is the native screen; every other name is the page of a web view or a browser. A web view is listed only while the app shows it.

### contexts switch

```bash
uip mobile contexts switch '<CONTEXT_NAME>' --session '<SESSION_NAME>' --output json
```

Not an action: takes no `--description` and returns no screen. `Data`: `Session`, `Context`. The earlier refs no longer apply: read the screen next. A name the session does not have fails with `not_found`.

## Traces

### traces start

```bash
uip mobile traces start --session '<SESSION_NAME>' --input <TRACE_INPUT_FILE> --output json
```

The input file:

| Key | Required | Limits |
| --- | --- | --- |
| `traceId` | Yes | 1 to 100 characters |
| `title` | Yes | 1 to 500 characters |
| `stepCount` | Yes | 1 to 1,000 |
| `properties` | No | Object of strings, copied into each step file |

Needs an open session. `Data`: `TraceId`, `Title`, `StepCount`, `OpenStep` (1), `StartedAt`. A session has one open trace: a second start is refused until `traces finish`.

### traces checkpoint

```bash
uip mobile traces checkpoint --session '<SESSION_NAME>' --step <STEP_NUMBER> --result <Passed|Failed> --comment '<COMMENT>' --output json
```

| Option | Required | Meaning |
| --- | --- | --- |
| `--step <STEP_NUMBER>` | Yes | The open step, from 1. Another number is refused (exit 3). |
| `--result <Passed\|Failed>` | Yes | Result of the step. |
| `--comment '<COMMENT>'` | No | Why it passed or failed; up to 2,000 characters. |

`Data`: `Step`, `Result`, `Comment`, `Actions` (actions recorded in the step), `StepFile`, `OpenStep` (the next step), `StepCount`. Works on a session that has ended.

### traces finish

```bash
uip mobile traces finish --session '<SESSION_NAME>' --output json
```

`Data`: `StepCount`, `ActionCount`, `UnassignedActions` (actions sent after the last step closed), `Steps` (each closed step with `Result` and `StepFile`), `Manifest`, `FinishedAt`. Run it before or after `sessions delete`. A second finish writes nothing and answers the same.
