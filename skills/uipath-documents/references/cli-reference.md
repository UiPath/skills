# CLI Reference — `uip documents`

The commands every capability shares: discovery, uploads and runs. Every command takes `--output json`. Preview builds of `uip` only (SKILL.md Critical Rule 1).

## Capability commands

A capability's own commands are not in this file. Read its guide before running them:

| Capability | Commands | Guide |
|---|---|---|
| Digitize | `digitize start`, `digitize get`, `digitize pages get`, `discovery digitization-engines get` | [Digitize Guide](digitize-guide.md) |
| Extraction | `extraction start` | [Extraction Guide](extraction-guide.md) |
| Summarize | `summarization start` | [Summarize Guide](summarize-guide.md) |
| Summarize evals | `summarization checklist draft`, `summarization judge` | [Summarize Evals Guide](summarize-evals-guide.md) |

> **Keys are PascalCase.** `Data` is the API's own JSON (`RunId`, `Result.Markdown`, `Digitization.RunId`), and so are its enum values (`Status: "Succeeded"`). Write `--output-filter` expressions against those names, e.g. `--output-filter "Result.PageCount"`. A filtered scalar prints as `Data.Value`.

## Shared options

| Option | On | Meaning |
|---|---|---|
| `--folder-path <path>` | `uploads create`, `runs get` and every capability command (`digitize start`, `digitize get`, `digitize pages get`, `extraction start`, `summarization start`, `summarization checklist draft`, `summarization judge`), `discovery capabilities list` | Orchestrator folder, e.g. `"Finance/Invoices"`. Optional (SKILL.md Critical Rule 3). |
| `--folder-key <key>` | same | Folder key (GUID), instead of `--folder-path`. Passing both is rejected. |
| `-l, --limit <number>` / `--offset <number>` | `* list` | Row window (default 50 / 0). `Pagination` in the envelope carries `Returned`, `Limit`, `Offset`, `Total`, `HasMore`. |

With no folder, an upload or a run goes to the signed-in user's Personal Workspace; a caller without one gets `settings-invalid` (`X-UiPath-FolderKey is required`). `discovery digitization-engines get` takes no folder.

## Discovery

```bash
uip documents discovery capabilities list --output json
```

`Data` is `[{ Name, Route, Status, Description?, Catalog?, Inputs?, Sunset?, Reason? }]`. `Status`: `Available`, `Preview`, `Deprecated` (with `Sunset`), `NotAvailable` (with `Reason`), `Planned`. Tolerate other values. A capability's own catalog is in its guide ([Digitize Guide § Engines](digitize-guide.md#engines)).

## Uploads

```bash
uip documents uploads create "<FILE_PATH>" [--folder-path '<FOLDER_PATH>'] --output json
```

`Data.DocumentId` is the document to pass to a capability's start command (`digitize start --document-id`, `extraction start --document-id`, `summarization start --document-id`); `Data` also carries the file's `Size`, and `CreatedAt` and `ExpiresAt`: an upload is kept for 7 days.

- One file per call, up to 160 MB; a larger file fails locally with `ValidationError`.
- Accepted: PDF, PNG, JPEG, TIFF. The type is read from the file's bytes; anything else answers `unsupported-media-type`.
- No capability runs on upload.
- The `DocumentId` works only in the folder it was uploaded to.
- There is no command to read, list, download or delete an upload.

## Runs

```bash
uip documents runs get "<RUN_ID>" [--folder-path '<FOLDER_PATH>'] [--wait] [--timeout <SECONDS>] --output json
```

**`runs get`** prints the run envelope, the same shape as the start command ([Results Guide § Run envelope](results-guide.md#run-envelope)). A run is a digitize, extraction, Summarize, judge, or checklist-drafting run, and `Data.Capability` says which: `Digitize`, `Extract`, `Summarize`, `JudgeSummary`, or `DraftSummaryChecklist`. Their `Data.Result` differs: a digitize run's holds the document's markdown and pages ([Digitize Guide § Digitize result](digitize-guide.md#digitize-result)), an extraction run's the `Output` of its schema ([Extraction Guide § Extraction result](extraction-guide.md#extraction-result)), a Summarize run's the `Summary` and its `Citations` ([Summarize Guide](summarize-guide.md)), and a judge or drafting run's the judgement or the checklist ([Summarize Evals Guide](summarize-evals-guide.md)). A final run prints as it does under `--wait` (a failed run is `Result: Failure`). Pass the folder the run was started in; another folder answers `run-not-found`. `--wait` and `--timeout` work as on the start command (SKILL.md Critical Rules 5 and 6).

## Exit codes

| Exit | `Result` | When |
|---|---|---|
| 0 | `Success` | Includes a not-yet-final run printed without `--wait` |
| 1 | `Failure` | A `Failed` run, or an error other than the ones below: an API error, a folder that does not resolve, a file that cannot be read, no login (`ErrorCode: authentication_required`: log in first), or a start command the API does not support for this tenant or document (`ErrorCode: not_supported`: [Results Guide § Errors](results-guide.md#errors)) |
| 2 | `AuthenticationError` | The API answered 401 or 403, except `capability-disabled-for-tenant` on a start command (exit 1). With `Context.ErrorCode: folder-access-denied` the folder is not the caller's to use: report it. Otherwise the token was refused: run `uip login` |
| 3 | `ValidationError` | Bad or missing options, caught locally (nothing sent), or the API rejected the request as invalid, except `not-supported-yet` on a start command (exit 1) |
| 4 | `TimeoutError` | `--wait` ran out; the run keeps going: read it with `runs get --wait` |
