---
name: uipath-documents
description: "UiPath document capabilities via `uip documents`. Discovery: list the capabilities a tenant can call (`discovery capabilities list`) and the OCR and layout engines (`discovery digitization-engines get`). Operations: upload a PDF or image to a folder (`uploads create`), digitize it with OCR (`digitize start`), read the whole document or one page as text, markdown or DOM with layout and word boxes (`digitize get`, `digitize pages get`), wait on a run (`runs get --wait`). Summarize a PDF with citations, as markdown or JSON to a schema (`summarize`, `summarize get`); draft a checklist for a summary and judge it (`summarize checklist draft`, `summarize judge`). For training, labelling, publishing or deploying an IXP extraction model→uipath-ixp. For document nodes in a .flow→uipath-maestro-flow. For Document Understanding activities in XAML→uipath-rpa."
---

# UiPath Documents

Run UiPath document capabilities with `uip documents`: upload a file to a folder once, run a capability on it, and read its output. This file holds what every capability shares; each capability has its own guide in `references/`. This skill reads and summarizes documents; it does not train or run extraction models.

## When to Use This Skill

- User has a document (PDF, scan, image) and wants its text, markdown, or its layout and words with their boxes
- User wants OCR with a specific engine (non-Latin scripts), a PDF's text layer re-OCR'd, or layout parsing (merged table cells, forms, figures)
- User asks which document capabilities or digitization engines a tenant has
- User holds a `RunId` or `DocumentId` from an earlier call and wants its result or pages
- User wants a summary of a PDF with citations to its pages, or the document's facts as JSON that follows a schema

## When NOT to Use This Skill

- **Creating, labelling, improving, publishing or deploying an extraction model** → `uipath-ixp`.
- **Adding a document node to a `.flow`** → `uipath-maestro-flow`.
- **Document Understanding activities inside an RPA workflow** → `uipath-rpa`.

## Capabilities

Each capability's commands, options, rules and result are in its guide. **Read the guide before running any of its commands.**

| Capability | What it does | Commands | Guide |
|---|---|---|---|
| Digitize | OCR a document, scans included, into markdown; read the whole document or one page as text, markdown or DOM | `digitize start`, `digitize get`, `digitize pages get`, `discovery digitization-engines get` | [Digitize Guide](references/digitize-guide.md) |
| Summarize | Summarize a local PDF with citations to its pages, as markdown, HTML, text, or JSON that follows a schema | `summarize`, `summarize get` | [Summarize Guide](references/summarize-guide.md) |
| Summarize evals | Draft a checklist from Summarize runs, and judge a summary against it: key facts covered, unsupported and forbidden claims, rubric, sections | `summarize checklist draft`, `summarize judge` | [Summarize Evals Guide](references/summarize-evals-guide.md) |

Every capability shares `discovery capabilities list` ([CLI Reference](references/cli-reference.md)). Digitize also uses `uploads create` and `runs get` (same file), and the run envelope and errors ([Results Guide](references/results-guide.md)). Summarize runs on another service: it uploads its own file, and its runs are read with `summarize get`, not `runs get` ([Summarize Guide § How Summarize differs](references/summarize-guide.md#how-summarize-differs)).

## Critical Rules

1. **Verify `uip documents` syntax before running a command**: `digitize` commands and `discovery digitization-engines get` in the [Digitize Guide](references/digitize-guide.md); `summarize` and `summarize get` in the [Summarize Guide](references/summarize-guide.md); `summarize checklist draft` and `summarize judge` in the [Summarize Evals Guide](references/summarize-evals-guide.md); `discovery capabilities list`, `uploads create` and `runs get` in the [CLI Reference](references/cli-reference.md). Copy the exact subcommand and options; never guess. Do NOT call the REST API with curl, and do NOT read CLI source. The tool ships in **preview builds of `uip` only**: if `uip documents` answers `unknown command`, report that this `uip` build has no Documents tool and stop.
2. **Always pass `--output json`** and parse the envelope: `Result`, plus `Code`, `Data`, `Message`, `Instructions`, `ErrorCode`, `Retry` and `Context` when present (a rejected request has no `Code` and no `Data`). `Data` keeps the API's PascalCase keys and values (`RunId`, `Result.Markdown`, `Status: "Succeeded"`), so `--output-filter` expressions use those exact names.
3. **Name the folder on every folder-scoped call, and keep it the same.** `uploads create`, `runs get` and every capability command (`digitize start`, `digitize get`, `digitize pages get`, `summarize`, `summarize get`, `summarize checklist draft`, `summarize judge`) need `--folder-path "<FOLDER_PATH>"` or `--folder-key "<FOLDER_KEY>"` (one, never both); without it they fail locally with `ValidationError` (`No folder given.`). An upload and its runs are visible only from their folder. When the user has not named a folder, ask; do not guess one.
4. **Upload a file once and reuse its `DocumentId`.** Another page range, engine or capability is a new run on the same `DocumentId`, in the same folder. An upload is kept for 7 days (`Data.ExpiresAt`) and cannot be read back or deleted from the CLI. Summarize is the exception: it takes the local file (`--input`), uploads it on every call, and cannot use a `DocumentId`.
5. **Start a run once, with `--wait`, and resume it with its read command (`runs get`; `summarize get` for Summarize). Never start it again.** Every start command (`digitize start`, `summarize`, `summarize checklist draft`, `summarize judge`) starts a new run; `runs get` and the read commands (`digitize get`, `digitize pages get`, `summarize get`) only read. On `Result: TimeoutError` the run is still going on the server: run the command printed in `Instructions` (`runs get`, or `summarize get` for a Summarize, drafting or judge run), which already carries the folder. It has no `--timeout`: add yours (Rule 6).
6. **Keep `--timeout` under your shell's own command timeout.** `--wait` gives up after 300 seconds by default; a tool runner that kills commands sooner loses the output. Pass a lower `--timeout <SECONDS>` and resume as in Rule 5. Never poll in a shell loop.
7. **Act on a failed run or a rejected request by its `Retry` and `ErrorCode`, not by guessing.** The map is in [Results Guide § Errors](references/results-guide.md#errors). Never send a `RetryWillNotFix` request again unchanged, and send a `RetryLater` one again only once. A `TimeoutError` also carries `Retry: RetryLater` but is not a failure: resume it as in Rule 5, never with a second start command. A run succeeds or fails for the whole document; there is no partial status.
8. **Report the output as the service returned it.** Do not correct, complete or translate it unless the user asks. When it looks wrong, say so and offer what the capability's guide lists for that case.

## Quick Start

The common case: digitize one file and get its text back as markdown. Engines, page ranges and output formats: [Digitize Guide](references/digitize-guide.md).

```bash
uip documents uploads create "<FILE_PATH>" --folder-path "<FOLDER_PATH>" --output json
uip documents digitize start --document-id "<DOCUMENT_ID>" --folder-path "<FOLDER_PATH>" --wait --timeout <SECONDS> --output json
uip documents digitize pages get <PAGE_NUMBER> --run-id "<RUN_ID>" --format markdown --folder-path "<FOLDER_PATH>" --output json
```

1. **Upload** → keep `Data.DocumentId`. Skip this step when the user already gave a `DocumentId`.
2. **Digitize** → check `Result` and `Data.Status` ([Results Guide § Run envelope](references/results-guide.md#run-envelope)). `Data.Result.Markdown` is the whole document, each page opening with `<!-- page: N -->`. Keep `Data.RunId` for the pages.
3. **Read the document or a page** (optional) → `digitize get` for the whole document, `digitize pages get` for one page, as `text`, `markdown` or `dom` ([Digitize Guide § Read the document or a page](references/digitize-guide.md#read-the-document-or-a-page)).
4. **On `TimeoutError`** → the `runs get` command in `Instructions`, repeated while it keeps timing out (cap: 10 tries, then report the `RunId` and stop).

## Task Navigation

| User request | Action |
|---|---|
| "What can I do here?" / "Is digitize available?" | `uip documents discovery capabilities list --output json`. Each row's `Status` is `Available`, `Preview`, `Deprecated`, `NotAvailable` (with `Reason`) or `Planned`. Call only `Available` and `Preview` ones. |
| "Get the text / markdown of this document" / "OCR this" | [Quick Start](#quick-start). |
| Another OCR engine, a garbled PDF, tables and forms, a page range, one page, the whole document as text or DOM | [Digitize Guide § Task Navigation](references/digitize-guide.md#task-navigation). |
| "Summarize this PDF" / "Summary with sources" / "Answer as JSON that follows this schema" | [Summarize Guide](references/summarize-guide.md). |
| "Is this summary any good?" / "Judge it against a checklist" / "Draft a checklist" | [Summarize Evals Guide](references/summarize-evals-guide.md). A checklist you drafted goes to the user for review before any judge run, unless they asked you to judge with the draft. |
| "Check on run X" / the wait timed out | `uip documents runs get "<RUN_ID>" --folder-path "<FOLDER_PATH>" --wait --timeout <SECONDS> --output json` (Critical Rule 5); for a Summarize run, `summarize get` instead. |

## Common Pitfalls

| Symptom | Cause | Fix |
|---|---|---|
| `ValidationError`: `No folder given.` | A folder-scoped command ran without a folder | Add `--folder-path` or `--folder-key` (Critical Rule 3). |
| `runs get` answers `run-not-found` for a run `summarize` started | Summarize runs are read with `summarize get` | `uip documents summarize get "<RUN_ID>" --folder-path "<FOLDER_PATH>" --wait --output json`. |
| `summarize` answers `ErrorCode: not_supported` | Summarize is off for this tenant | Report it; an administrator has to turn it on. Do not retry. |
| `summarize judge` or `checklist draft` answers `ValidationError` naming the run | The run id is not a successful Summarize run, or is from another folder | Pass the `RunId` of a successful `summarize` run, with its folder ([Summarize Evals Guide](references/summarize-evals-guide.md) Rule 1). |
| `--output-filter "result.markdown"` returns nothing | `Data` keys are PascalCase | Use `Result.Markdown`, `Result.PageCount`, … as printed. |
| `Result: Failure`, `ValidationError` or `AuthenticationError` with a code in `Context.ErrorCode` (`run-not-found`, `document-not-found`, `settings-invalid`, …) | The API rejected the request or failed the run | Look the code up in [Results Guide § Errors](references/results-guide.md#errors). |

## Unsupported Capabilities

Recognise the request, give the response, stop. Do NOT go looking for an endpoint.

| User request | Response |
|---|---|
| "Extract the fields" / "Classify this" / "Split this packet" | `uip documents` has no such command. Run `discovery capabilities list` and report that capability's `Status`. Offer the digitized text instead, or a Summarize run with `--format json --schema` when the user wants named fields with citations ([Summarize Guide](references/summarize-guide.md)); never present either as a model's extraction. |
| "Train / label / publish / deploy a model" | Out of this skill: hand off to `uipath-ixp`. |
| "Cancel this run" | No cancel exists; the run finishes on its own. Do not start a new one to replace it. |
| "List my runs" / "List my uploads" | No list exists: a run is read only by its `RunId`. Ask for the id. |
| "Download / delete the uploaded file" | Not possible from the CLI. |

## Reference Navigation

- [Digitize Guide](references/digitize-guide.md) — digitize commands and options, engines, page ranges, the digitize result, document and page formats
- [Summarize Guide](references/summarize-guide.md) — how Summarize differs, its commands and options, the summary and its citations, its errors
- [Summarize Evals Guide](references/summarize-evals-guide.md) — drafting a checklist from Summarize runs, judging a summary against it, the checklist and judgement fields, their errors
- [CLI Reference](references/cli-reference.md) — the commands every capability shares (discovery, uploads, runs), shared options and exit codes
- [Results Guide](references/results-guide.md) — the run envelope, errors and the retry map
