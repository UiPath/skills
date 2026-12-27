# Troubleshooting Guide

`uip mobile` failures with their cause and fix. Read `Instructions` first: it names the next command. Rules: [../SKILL.md](../SKILL.md).

## Reading a Failure

```json
{
  "Result": "Failure",
  "Code": "ScreensGet",
  "ErrorCode": "not_found",
  "Message": "No open session named '<SESSION_NAME>'.",
  "Instructions": "Create one with 'uip mobile sessions create <SESSION_NAME> --server-url <url> --input <path>', or list sessions with 'uip mobile sessions list'.",
  "Retry": "RetryWillNotFix"
}
```

| Field | Use |
| --- | --- |
| `Result` | `Failure` (exit 1): the command ran and failed. `ValidationError` (exit 3): refused before anything was sent, so the device did nothing. |
| `ErrorCode` | The kind of failure ([SKILL.md table](../SKILL.md#troubleshooting)). |
| `Message` | What failed. Secrets in it show as `<masked>`. |
| `Instructions` | The next command. |
| `Retry` | `RetryWillNotFix`: the same command fails again. `RetryLater`, `RetryAfter10Seconds`: send it again, at most three times. |
| `Context` | `HttpStatus` and `WebDriverError` of a failed server call. |
| `Data` | On a failed action: the screen as it is then. |

A message with no JSON, such as `error: required option '--description <text>' not specified`, means a required option is missing: add it.

## Sessions

| Message | Cause | Fix |
| --- | --- | --- |
| `No open session named '<SESSION_NAME>'.` | No session of that name, or it is closed. | `uip mobile sessions list --output json`. A session the task says is open and is not: tell the user; create one only when the task gives the server URL and capabilities. |
| `Could not read the screen of session …: … HTTP 404 …`, `Instructions`: `The device session has ended.` | The server ended the device session: its idle limit passed, or someone ended it there. | Outside a test run, for a session you created: `uip mobile sessions delete <SESSION_NAME> --yes --output json`, create it again, and start from the app's first screen. In a test run: [When the Session Ends in a Run](test-run-guide.md#when-the-session-ends-in-a-run). A session that is not yours: tell the user. |
| `Confirmation required: this will end session …` (`confirmation_required`) | `sessions delete` without `--yes`. | Add `--yes`. |
| A session name is refused on `sessions create` | A session of that name is open, or the name differs only by case from an existing one, or it has a character other than letters, digits, `-` and `_`. | Use another name, or end the open session when it is yours. |
| `execution_failed`, `Instructions`: `Wait for the other command on this session to finish…` | Two commands ran on one session at once. | Wait, send it again (`RetryAfter10Seconds`). Run one command at a time. |

`sessions get` and `sessions list` read the state folder only: `Status: Open` does not prove the device session still runs. The next command that calls the server tells.

## Creating a Session

| Message | Cause | Fix |
| --- | --- | --- |
| `--server-url cannot be used: it holds a user name or key…` | Credentials in the URL. | Pass the server's base URL only. The key goes in `UIPATH_MOBILE_FARM_AUTHORIZATION`, set by the user. |
| `--server-url` refused for a query or a fragment | `?` or `#` in the URL. | Pass the server's base URL only. |
| `--input … cannot be used: platformName: expected a string such as Android or iOS.` | The capabilities file has no `platformName`. | Add it. |
| `… could not reach the Appium server …` (`network_error`) | Wrong URL, or the server is not running. | Have the user check the URL and the server. The server may still have opened a session: check it or the farm's dashboard before creating again. |
| `permission_denied` | The farm answered 401 or 403: the key is missing or wrong. | Stop. Ask the user to set `UIPATH_MOBILE_FARM_AUTHORIZATION` in their shell and start again. Never ask for the key itself. |
| An `http:` server URL is refused (exit 3) | The farm key is set, and would cross the network as plain text. | Use the farm's `https:` URL. For a local server that needs no key, the user unsets the variable. |
| `configuration_error` naming a redirect | The server URL redirects. | Create the session with the server's final URL. |
| No answer within `--timeout` | The server allocated no device in time. | Ask the user before waiting again; check the farm for a session left running. |

## Refs and Targets

| Message | Cause | Fix |
| --- | --- | --- |
| `No element '<REF>' on the latest screen of session …` (`not_found`) | The ref is from an earlier screen, or was never in the table. Nothing was sent. | Take the ref from the latest screen: the one the last action or read returned. Read it again with `screens get` when unsure. Never send the same ref again unchanged. |
| `'<VALUE>' is not an element ref: a ref looks like e5.` (exit 3) | A value that is not a ref: wrong case, a name, a number. | Use the `Ref` column as printed. |
| `--strategy <STRATEGY> cannot be used on a web page.` (exit 3) | A native strategy in the context of a page. | `--strategy css` or `xpath`, or a ref. |
| A point is refused (exit 3) | `--x`, `--y` outside the latest screen. | Use the `X`, `Y` units of the table, inside `Width` and `Height`. |
| `--force` or `--duration` refused (exit 3) | `--force` on a native screen; `--duration` on a page. | Drop the option. |
| `Data` is `[]` on `elements list --search` | No element of the screen holds that text. | Try a shorter text, swipe, or open the screenshot: the text may be drawn in an image. |

## Text

| Message | Cause | Fix |
| --- | --- | --- |
| `'<REF>' is a password field: its text cannot be passed with --text.` (exit 3) | `--text` on a password field. | `--text-file <SECRET_FILE>`, with the file the user or the task names. No file given: ask the user to save the value to a file and name its path. |
| Both or neither of `--text` and `--text-file` refused | Exactly one is needed. | Pass one. |
| The field shows `<masked>` after typing | Text from a file, or a password field. | Expected. Judge the action by its `Result`. |
| A field keeps part of the text | The device refused part of the typing; `Message` says how much was typed. | `elements clear`, then set the text again once. |

## Actions

| Situation | Cause | Fix |
| --- | --- | --- |
| `timeout` or `network_error` on an action, `Retry: RetryWillNotFix` | The server gave no answer. The action may have run. | `uip mobile screens get --session <SESSION_NAME> --output json`, then decide from the screen whether to send it again. |
| `Instructions` says not to send the action again | The action went out, but the new screen could not be read. | Read the screen with `screens get` first. |
| `execution_failed` on a tap on a page | Something covers the element. | [Covered elements](web-pages-guide.md#covered-elements). |
| `not_supported` on `keys press` | iOS has `home` and `enter` only. | Use the app's own control: its back button, its delete key. |
| `execution_failed` on `keys hide-keyboard` (iOS) | The keyboard has no key that hides it. | Tap outside the field, above the keyboard. |
| A swipe returns the same rows | The screen is at its end that way, or the swipe began on a part that does not scroll. | Swipe inside the `scrollable` element by its ref, or stop looking that way. |
| An action returns a screen with no rows | The app is still starting or loading. | Read the screen again, at most three times, then open the screenshot. |

## Traces

| Message | Cause | Fix |
| --- | --- | --- |
| `Step <N> is not the open step: step <M> is.` (exit 3) | A checkpoint for a step that is not open. | Close step `<M>` with its real result first. |
| `traces start` refused (exit 3) | The session has an open trace. | When it is yours, `traces finish`, then start. When it is the task's, use it. |
| A checkpoint answers no `StepFile` | The step had no action and no screen was read in the session. | Read the screen once at the start of a run. |
| `configuration_error` naming `trace.json` or `trace.ndjson` | A trace file of the session is not a trace record. | Tell the user which file `Message` names. Do not edit it. |

## Device Farms

- The key: the `Authorization` header value the farm expects, in `UIPATH_MOBILE_FARM_AUTHORIZATION`. The user or the host sets it. It is sent only to the server the session was created on.
- A command run with another key than the session's fails with `permission_denied` before anything is sent: the environment changed since `sessions create`. Tell the user.
- A farm ends an idle device session by its own limit. Long gaps between commands lose the session: see "The device session has ended" in [Sessions](#sessions).
- An open session holds a device of the farm. End every session you created, also after a failure.
- `uip mobile sessions delete --stale --yes --output json` ends every open session of the state folder with no command for 30 minutes. It ends other runs' sessions too: run it only when the user asks.
