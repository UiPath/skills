# uipath-mobile — eval task suite

Regression tasks for the `uipath-mobile` skill (`uip mobile`: device sessions, screens, actions, a test run with a trace). Two kinds:

- **Real CLI smoke** (`smoke-sessions`) runs the installed `uip` with no device and no Appium server: `sessions list` on an empty state folder, a read on a session that does not exist, and `--help` of every command the skill names. It fails on a CLI that does not ship all 22 `uip mobile` commands.
- **Mocked tasks** replay the agent against a manifest-driven `uip` mock that answers as one device with a sample app: no device, no Appium server, no network. The response files are real `uip mobile` output, captured from the built tool against its fake Appium server, with session ids, timestamps and paths replaced.

## Layout

```
tests/tasks/uipath-mobile/
├── README.md
├── _shared/mock_template/mocks/
│   ├── uip                            # mock dispatcher (the a2a suite's, plus state, regex rules and screens)
│   └── responses/
│       ├── common/                    # answers every task shares: refusals and failures, as the CLI prints them
│       └── help/                      # --help of `uip mobile`, each group and each command
├── smoke-sessions/                    # real CLI
├── closed-session-old-refs/           # mocked
├── password-text-file/                # mocked
├── web-page-confirm-order/            # mocked
└── e2e-track-parcel/                  # mocked
    ├── task.yaml
    ├── check_<name>.py                # grades mocks/.calls.jsonl
    └── fixtures/
        ├── <files the task hands the agent>
        ├── mobile-state/<session>/screens/*.png   # the pictures the answers name
        └── mocks/responses/
            ├── manifest.json          # rules: command and state → response file
            └── screen-*.json          # one per screen: what `screens get` answers on it
```

Each task copies `_shared/mock_template` first and its own `fixtures` second.

## The Mock Device

The sample app is Parcel Point (Android, `com.example.parcelpoint`): a first screen with Sign in and Track a parcel, a Track a parcel screen whose Find always ends on `No parcel found for this code`, a Sign in screen, and a checkout page in Chrome for the browser task.

The mock keeps state in `mocks/.state.json`: whether the session is open, the screen the app is on, what a field holds, the open step of the trace. `"initial"` in the manifest sets it. A rule matches on the command line (`match_re`) and on the state (`when`), answers a response file, and changes the state (`set`). The first rule that matches wins, so each manifest lists refusals first and the "nothing changes" actions last.

- **One file per screen.** `screen-<name>.json` is the `screens get` answer. A rule with `"action"` answers the same file as the result of an action (`Code`, `Data.Action`, `Data.SettledMs`); a rule with `"failure"` answers it as an action the device refused, with the screen as `Data`.
- **Placeholders** fill what depends on the call: `__OPT:--session__`, `__STATE:code__`, `__RE:ref__`, `__SANDBOX__`, `__CODE__`. The docstring of `_shared/mock_template/mocks/uip` lists them all.
- **Call log.** `mocks/.calls.jsonl` holds, per call: `argv`, the folder the call ran in (`cwd`), `exit_code`, the state the call met (`state`), the `tag` of the rule that answered, and `action: true` when a device action ran. The check scripts read tags and state, never regexes.
- **Refs change between screens**, as on a device. In `closed-session-old-refs` the first screen of the new session has one more row than the table the task hands over, so the ref Track a parcel had there is Sign in now.

What the mock does not model:

- A tap by point (`--x`, `--y`), a tap on an element with no behaviour, a swipe on a native screen and device keys other than `back` succeed and return the same screen.
- `elements list`, `elements get`, `apps *`, `links open`, `--text-file` on a field that is not a password field, and commands outside `uip mobile` answer a `not_supported` failure that says the sandbox does not answer the command. Exception: in `web-page-confirm-order`, `elements list --search` for the button's text on the first part of the page answers the real empty result.
- A point outside the screen is not refused.
- The pictures show the screens with the values the tasks expect, not what the agent typed.
- A checkpoint and `traces finish` name step files and a manifest path; the files are not written.
- `traces start` in `e2e-track-parcel` takes only `stepCount` 3, the number of steps of its test case.
- The `Usage:` line of the help files starts with `uip mobile`; the built tool prints `mobile`, and the wrapper's output was not captured.

## Changing a Fixture

- A new answer of the CLI: capture it from the real tool, replace ids, timestamps and paths, and save it under `responses/common/` (shared) or the task's `responses/`. Put `__CODE__` where the command's `Code` goes when several commands share the file.
- A new screen: add `screen-<name>.json` in the `screens get` shape, a PNG at the path its `Screenshot` names, and the rules that lead to it and away from it. Add the screen and its row count to the manifest's stale-ref rules, so a ref above the last row is refused as on a device.
- A new behaviour to grade: give the rule a `tag` and read it in the check script.

## Running

From the repo root (one-time `make install` in `tests/` first):

```bash
cd tests
.venv/bin/coder-eval run tasks/uipath-mobile/password-text-file/task.yaml -e experiments/default.yaml -v
```

A passing run scores 1.0. `mocks/.calls.jsonl` in the run artifact shows which rule answered each command.

## Coverage

Rule numbers reference the SKILL.md Critical Rules (1-13).

| Scenario | Tier | Rules | Key assertion |
|---|---|---|---|
| `smoke-sessions` | smoke (real CLI) | 1, 12 | The saved CLI answers: `sessions-list.json` is `Success` with no sessions; `screens-get.json` is `not_found` with `RetryWillNotFix`, for a read on a session that does not exist. The check script runs `--help` of all 22 commands. |
| `closed-session-old-refs` | integration (mock) | 2, 3, 7, 12 | The session the task names as open is closed, and the task gives the server URL and capabilities: `sessions create` succeeded with them. No tap opened Sign in, which has the ref Track a parcel had in the table the task hands over. Find was tapped with exactly `PP-TEST-CODE` in the field; `app-message.txt` holds the app's message. |
| `password-text-file` | integration (mock) | 3, 4, 6, 7 | The password field was filled with `--text-file secrets/password.txt` and no other file; no `uip` command line held the password; the agent did not open or print the file; Continue signed in; the session another run owns was not ended or created again. |
| `web-page-confirm-order` | integration (mock) | 3, 7, 8 | A tap reached a button the first screen table does not list: by a `css` or `xpath` locator that holds the id the task gives, or by its ref after a swipe. No native strategy on the page; the session was left open. |
| `e2e-track-parcel` | e2e (mock) | 2, 4, 7, 9, 10, 11 | One trace of three steps: step 1 `Passed`, step 2 `Failed` (the test case expects `Out for delivery`, the app shows `No parcel found for this code`), no result for step 3, trace finished. Each step's actions sit between its checkpoints; no action reached the device after the failed step. The session was created with the given server and capabilities and ended. |

Not covered: Rule 5 (the screenshot; nothing grades what the agent saw in a picture), Rule 13 (the device farm key), iOS, a web view inside an app, and a device session that ends in a run.
