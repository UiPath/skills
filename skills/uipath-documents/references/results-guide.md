# Results Guide

What `uip documents` prints for every capability: the run envelope, errors and the retry map. A capability's own `Data.Result` is in its guide: a digitize run's in [Digitize Guide § Digitize result](digitize-guide.md#digitize-result), an extraction run's in [Extraction Guide § Extraction result](extraction-guide.md#extraction-result), a summarize run's in [Summarize Guide § Summarize result](summarize-guide.md#summarize-result). Commands: [CLI Reference](cli-reference.md).

## Run envelope

A capability's start command (`digitize start`, `extraction start`, `summarization start`) and `runs get` print the run as `Data`. The example is a digitize run; an extraction run's `Result` is in [Extraction Guide § Extraction result](extraction-guide.md#extraction-result). Every key is always present; keys that depend on the run's state are `null` until then.

```json
{
  "Result": "Success",
  "Code": "DocumentsDigitizeStart",
  "Data": {
    "RunId": "<RUN_ID>",
    "Capability": "Digitize",
    "Status": "Succeeded",
    "Engine": { "Ocr": { "Engine": "auto", "ApplyOcrOnPdf": "Auto" }, "Layout": { "Engine": null } },
    "Result": { "PageCount": 2, "Markdown": "<MARKDOWN>", "Pages": [] },
    "Digitization": { "RunId": "<RUN_ID>" },
    "RunUrl": "<RUN_URL>",
    "Error": null,
    "CreatedAt": "<CREATED_AT>",
    "CompletedAt": "<COMPLETED_AT>"
  }
}
```

| Field | Meaning |
|---|---|
| `Status` | Closed set. `Queued`, `Running` → not final. `Succeeded`, `Failed` → final, never changes again. A run succeeds or fails for the whole document. |
| `Result` | `null` unless `Succeeded`. Always the full result, inline. Not the envelope's `Result`: this one is `Data.Result`. |
| `Capability` | The capability that ran: `Digitize`, `Extract` for `extraction start`, `Summarize` for `summarization start`, or `JudgeSummary` and `DraftSummaryChecklist` for `summarization judge` and `summarization checklist draft`. A digitize run's own keys (`Engine`, `Digitization`) are in [Digitize Guide § Digitize run fields](digitize-guide.md#digitize-run-fields); on an extraction run `Digitization` is `null` ([Extraction Guide § Extraction result](extraction-guide.md#extraction-result)). |
| `Error` | `null` unless `Failed`: the problem that failed the run ([Errors](#errors)). |
| `RunUrl` | The API route of the run. Read the run with `runs get`, not with curl (SKILL.md Critical Rule 1). |

How the run maps to the CLI result:

| `Data.Status` | `Result` | Envelope extras | Next step |
|---|---|---|---|
| `Queued` / `Running` (no `--wait`) | `Success` | `Instructions`: the `runs get … --wait` command, with the folder the start named | Run it |
| `Succeeded` | `Success` | none | Read `Data.Result` (the capability's guide) |
| `Failed` | `Failure` | `Message` (`… failed: <Code>: <Detail>`), `ErrorCode`, `Retry`, `Instructions`, `Context.ErrorCode` | [Errors](#errors) |
| still running at `--timeout` | `TimeoutError` | The last-seen run in `Data`; `Instructions`: the `runs get … --wait` command | Run it (SKILL.md Critical Rule 5) |

## Errors

The API answers a problem with a `Code`, a `Retry` class and a `Detail`. The CLI shows it in one of two places:

- a **failed run**: `Result: Failure`, the problem in `Data.Error`, `<Code>: <Detail>` in `Message`, the code in `Context.ErrorCode`, the next step in `Instructions`;
- a **rejected request** (a start command, `runs get`, a read command such as `digitize get`, `uploads create`, a discovery call): `Result: Failure` or `ValidationError`, `Instructions` carrying `HTTP <status>: <title>: <detail>`, the code in `Context.ErrorCode`, the status in `Context.HttpStatus`. A start command refused with `capability-disabled-for-tenant` or `not-supported-yet` is `Result: Failure`, `ErrorCode: not_supported`, `Retry: RetryWillNotFix`, exit 1, the reason alone in `Instructions`. Any other 403 is `Result: AuthenticationError` and, like a 413, has a generic text in `Instructions`: go by `Context.ErrorCode`.

Act on the `Retry` of a failed run or a rejected request. A `TimeoutError` is neither, whatever its `Retry`: resume it with the `runs get` command in `Instructions` (SKILL.md Critical Rule 5) and never start the run again.

| `Data.Error.Retry` | CLI `ErrorCode` / `Retry` on a failed run | Do |
|---|---|---|
| `FixInput` | `invalid_argument` / `RetryWillNotFix` | Change the request using `Detail`, then start one new run |
| `Later` | `server_error` / `RetryLater` | Wait, then send the same request once more; on a second `Later`, report it |
| `Never` | `execution_failed` / `RetryWillNotFix` | Do not retry; report the code and the `RunId` |

Common codes (an open set: expect others):

| Code | Cause | Fix |
|---|---|---|
| `settings-invalid` | An unknown OCR or layout engine, a layout engine without `--apply-ocr-on-pdf always`, a malformed `--page-range`, or an output schema `extraction start` cannot run (a key outside the subset, a field of type `object`, no field), or a Summarize output schema the service cannot use | `Detail` names the fault; for an engine, re-read `discovery digitization-engines get`; for an Extraction schema, [Extraction Guide § Write the schema](extraction-guide.md#write-the-schema); for a Summarize schema, fix the part `Instructions` names ([Summarize Guide § Summarize errors](summarize-guide.md#summarize-errors)) |
| `page-range-invalid` | A page outside the digitization on `digitize pages get` | `Detail` states the page count; fix the page number |
| `digitization-failed` | The run failed in the digitizer; `Detail` names why: a password-protected PDF, an image under 50 x 50 px, a `--page-range` outside the document | It carries `Retry: Never`: report it with `Detail`. A new run needs a changed input (another page range, the PDF without its password) |
| `extraction-failed` | The extraction run failed; `Detail` names why, such as `The page range is not valid.` for a `--page-range` past the last page. A generic `An internal error occurred…` most often means a group inside a group's row | It carries `Retry: Never`: report it with `Detail`. A new run needs a changed input ([Extraction Guide § Common Pitfalls](extraction-guide.md#common-pitfalls)) |
| `internal-error` | HTTP 500 with `Retry: RetryLater`. On `extraction start`, two property names that differ only by case cause it every time | Check the schema for such names first ([Extraction Guide § Write the schema](extraction-guide.md#write-the-schema)); otherwise wait, then send the same request once more |
| `document-not-found` | The upload expired (7 days after it was made), or it was uploaded to another folder | Use its folder; upload again only when it expired |
| `run-not-found` | A wrong id, another folder, or a run whose output has expired | Pass the folder the run was started in, or none when it was started without one |
| `run-not-final` | `digitize get` or `digitize pages get` while the digitization is running, or `summarization judge` or `checklist draft` on a Summarize run still going | `digitize get --wait`, or `runs get --wait` and then read the page or start the judge or draft |
| `run-failed` | `digitize get` or `digitize pages get` on a failed digitization, or `summarization judge` or `checklist draft` on a failed Summarize run | Read its error with `runs get`; start a new run only when the cause is fixed |
| `unsupported-media-type`, `file-too-large` | The upload was rejected | Convert to PDF or an image; split a file over 160 MB |
| `capability-disabled-for-tenant` | The capability is turned off for the tenant (`Retry: RetryWillNotFix`) | Report it: an administrator has to turn it on. Do not retry |
| `not-supported-yet` | The tenant doesn't have the capability yet (`Instructions` says it isn't turned on for this tenant). When the API's answer carries a `Pointer`, which the CLI does not print, `Instructions` names a document instead, and only that document isn't supported, for example because it is encrypted | Report the reason in `Instructions`. Do not retry |
| `upload-unavailable-for-tenant` | Uploads are not enabled for the tenant | Report it: an upload is the only way to pass a document |
| `folder-access-denied` | The caller may not use that folder. It prints as `Result: AuthenticationError`, exit 2 | Report it; a person must grant access. Logging in again does not help |
| `unauthenticated` | The token was refused | Run `uip login`, then send the same request once more |
| `api-version-invalid` | The CLI and the API disagree on the API version | Update `uip`; do not work around it |
| `rate-limited`, `discovery-unavailable` | Transient | Wait, retry once |
| `upstream-rejected` | A fault inside the service, not in the request | Report the code and the `RunId`; do not retry |
