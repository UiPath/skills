# CLI Reference — `uip documents`

Every command takes `--output json`. Preview builds of `uip` only (SKILL.md Critical Rule 1).

> **Keys are PascalCase.** `Data` is the API's own JSON (`RunId`, `Result.Markdown`, `Digitization.RunId`), and so are its enum values (`Status: "Succeeded"`). Write `--output-filter` expressions against those names, e.g. `--output-filter "Result.PageCount"`.

## Shared options

| Option | On | Meaning |
|---|---|---|
| `--folder-path <path>` | `uploads create`, `digitize start`, `digitize get`, `digitize pages get`, `runs get` (required); `discovery capabilities list` (optional) | Orchestrator folder, e.g. `"Finance/Invoices"`. |
| `--folder-key <key>` | same | Folder key (GUID), instead of `--folder-path`. Passing both is rejected. |
| `-l, --limit <number>` / `--offset <number>` | `* list` | Row window (default 50 / 0). `Pagination` in the envelope carries `Returned`, `Limit`, `Offset`, `Total`, `HasMore`. |

A required folder that is missing fails locally: `Result: ValidationError`, `Message: No folder given.`, nothing sent. `discovery digitization-engines get` takes no folder.

## Discovery

| Command | Output (`Data`) |
|---|---|
| `uip documents discovery capabilities list --output json` | `[{ Name, Route, Status, Description?, Catalog?, Inputs?, Sunset?, Reason? }]`. `Status`: `Available`, `Preview`, `Deprecated` (with `Sunset`), `NotAvailable` (with `Reason`), `Planned`. Tolerate other values. |
| `uip documents discovery digitization-engines get [--kind <ocr\|layout>] --output json` | The API's catalog, `{ Ocr: [...], Layout: [...] }`, each entry `{ Engine, Description? }`; `--kind` returns only that array. OCR engines include `auto`, which picks an engine per page by the page's alphabet. The only layout engine is `uipath`; `Layout` is empty when layout parsing is off for the tenant. |

## Uploads

```bash
uip documents uploads create "<FILE_PATH>" --folder-path "<FOLDER_PATH>" --output json
```

`Data.DocumentId` is the document to pass to `digitize start`; `Data` also carries the file's `Size`.

- One file per call, up to 160 MB; a larger file fails locally with `ValidationError`.
- Accepted: PDF, PNG, JPEG, TIFF, GIF, BMP. The type is read from the file's bytes; anything else answers `unsupported-media-type`.
- No OCR runs on upload.
- The `DocumentId` works only in the folder it was uploaded to.
- There is no command to read, list, download or delete an upload.

## Digitize start

```bash
uip documents digitize start --document-id "<DOCUMENT_ID>" --folder-path "<FOLDER_PATH>" [--page-range <RANGE>] [--ocr-engine <ENGINE>] [--apply-on-pdf <auto|always|never>] [--layout-engine uipath] [--wait] [--timeout <SECONDS>] --output json
```

Starts one run and prints the run envelope ([Results Guide](results-guide.md#run-envelope)). Start it with `--wait` (SKILL.md Critical Rule 5).

**Document input:**

| Option | Document |
|---|---|
| `--document-id <id>` (required) | A file from `uploads create`, in the same folder |
| `--page-range <range>` (optional) | Pages to read, `1-3,5,8-` syntax; default every page. Order matters: `1,3,2` reads the pages in that order |

**Digitization options:**

| Option | Default | Meaning |
|---|---|---|
| `--ocr-engine <engine>` | `auto` | An `Engine` from `discovery digitization-engines get --kind ocr`. `auto` picks per page by the page's alphabet and is reported as `auto` in `Data.Engine.Ocr.Engine`. |
| `--apply-on-pdf <mode>` | `auto` | Whether PDF pages go through OCR. `auto` reads the text layer where a page has one and OCRs the rest; `always` OCRs every page (for a PDF whose text layer is wrong); `never` reads the text layer only, so a scanned page yields no text. Images are always OCR'd. The option takes lowercase values; the run reports `Auto`, `Always` or `Never` in `Data.Engine.Ocr.ApplyOnPdf`. |
| `--layout-engine <engine>` | none | Only `uipath`: tables as HTML `<table>` with row and column spans, forms, tagged figures and page furniture, in layout reading order. Without it, markdown is still produced and tables come as lines of text. Runs on OCR output, so not with `--apply-on-pdf never` (`settings-invalid`). |

**Run options:**

| Option | Default | Meaning |
|---|---|---|
| `--wait` | off | Poll until the run is final, then print it. Without it the run prints as `Queued` or `Running`, with the `runs get` command to read it later in `Instructions`. |
| `--timeout <seconds>` | `300` | With `--wait`: give up after this long (`0` = no limit). `Result: TimeoutError`, exit 4, the last-seen run in `Data`. The run continues on the server (SKILL.md Critical Rules 5 and 6). |
| `--idempotency-key <key>` | none | Up to 128 characters. Asks the service to answer the run already started for the same key and body within 24 hours, instead of starting a new one. |

`Data.RunId` is the digitized document: pass it to `digitize get` and `digitize pages get --run-id`.

## Runs, documents and pages

```bash
uip documents runs get "<RUN_ID>" --folder-path "<FOLDER_PATH>" [--wait] [--timeout <SECONDS>] --output json
uip documents digitize get "<RUN_ID>" --format <text|markdown|dom> --folder-path "<FOLDER_PATH>" [--output-file "<OUTPUT_PATH>"] [--wait] [--timeout <SECONDS>] --output json
uip documents digitize pages get <PAGE_NUMBER> --run-id "<RUN_ID>" --format <text|markdown|dom> --folder-path "<FOLDER_PATH>" [--output-file "<OUTPUT_PATH>"] --output json
```

**`runs get`** prints the run envelope, the same shape as the start call. A final run prints as it does under `--wait` (a failed run is `Result: Failure`). Pass the folder the run was started in; another folder answers `run-not-found`.

**`digitize get`** reads the whole digitized document; **`digitize pages get`** reads one page of it. Both only read: neither starts a run.

| Part | Meaning |
|---|---|
| `<run-id>` (`digitize get`), `--run-id <id>` (`digitize pages get`) | A digitize run's `RunId` (equal to its `Digitization.RunId`). |
| `<page-number>` (`digitize pages get`) | Counts within the digitization, from 1 in the order digitized (`Result.Pages[].Number`). A `--page-range` digitization is a document of its own: the file's page numbers are not reported. |
| `--format text` | Plain text. |
| `--format markdown` | Markdown: the document's is `Result.Markdown`, a page's is its part of it. |
| `--format dom` | The DOM: the words with their boxes. |
| `--output-file <path>` | Write the content to this file instead of printing it; the DOM is written as JSON. |
| `--wait`, `--timeout <seconds>` (`digitize get`) | Poll the run until it is final, then read the document. A `Failed` run prints as on `runs get`; a wait that runs out is `TimeoutError` with the `runs get` command in `Instructions`. |

`Data` without `--output-file`: `{ RunId, Format, Content }`, plus `Page` from `digitize pages get`. With it: `Path` and `SizeBytes` in place of `Content`.

A digitization still running answers `run-not-final` (`Retry: RetryLater`; pass `--wait` to `digitize get`, or wait with `runs get --wait`); a failed one answers `run-failed`; a page outside the digitization answers `page-range-invalid`.

## Exit codes

| Exit | `Result` | When |
|---|---|---|
| 0 | `Success` | Includes a not-yet-final run printed without `--wait` |
| 1 | `Failure` | A `Failed` run, or an API error other than the ones below |
| 2 | `AuthenticationError` | Not logged in, or the token was refused: run `uip login` |
| 3 | `ValidationError` | Bad or missing options, a missing folder included, caught locally (nothing sent), or the API rejected the request as invalid |
| 4 | `TimeoutError` | `--wait` ran out; the run keeps going: read it with `runs get --wait` |
