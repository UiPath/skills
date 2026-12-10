# Digitize Guide

Digitize reads a document (a PDF, a scan or an image) and produces its content in three formats: text, markdown and DOM (the layout as JSON: sections such as paragraphs and tables, down to each word and its box). Each format can be read for the whole document or for one page.

This guide covers the digitize commands, the engines and the digitize result. What every capability shares is in two other files:

- [CLI Reference](cli-reference.md): `uploads create`, `runs get`, shared options and exit codes
- [Results Guide](results-guide.md): the run envelope and errors

## Rules

1. **Read engine names from `discovery digitization-engines get`; never guess one.** The defaults (OCR `auto`, `--apply-ocr-on-pdf auto`, no layout engine) suit most documents. Change them only when the user asks or the text comes back wrong.
2. **Read large documents page by page.** `Data.Result.Markdown` holds every page and grows with the page count. Read the count first with `runs get "<RUN_ID>" … --output-filter "Result.PageCount"` (a filtered scalar prints as `Data.Value`; filter `runs get`, not `digitize start`, where the filter would drop the `RunId`), then one page at a time with `digitize pages get`, or write the document (`digitize get`) or a page to disk with `--output-file`.
3. **When the result looks wrong, fix what is wrong.** Wrong words: offer another OCR engine or `--apply-ocr-on-pdf always`. Right words, wrong layout (reading order, tables, forms): offer `--layout-engine uipath --apply-ocr-on-pdf always`. A picture, chart or diagram the result says nothing about: offer `--layout-engine uipath-figure-to-text --apply-ocr-on-pdf always` where discovery lists it. Report the text as it was digitized (SKILL.md Critical Rule 8).

## Task Navigation

| User request | Action |
|---|---|
| "It's in Japanese / Arabic / Chinese" / "Use another OCR engine" | `uip documents discovery digitization-engines get --kind ocr --output json`, pick the engine whose `Description` covers the script, then digitize with `--ocr-engine <ENGINE>`. The default `auto` already picks an engine per page by its alphabet, so on a run started with `auto` a named engine rarely changes the text. Check first that the text is really wrong: `--output json` prints non-ASCII characters as `\uXXXX` escapes, so parse the JSON, or read the text with `--output-file`. |
| "The PDF's text is garbled" / "OCR the PDF instead of its text layer" | Digitize with `--apply-ocr-on-pdf always`. `never` reads the text layer only, so a scanned page yields no text. |
| "The reading order is wrong" / "The table's rows or columns are wrong" / "Keep the merged cells" / "I need the form structure" | Digitize with `--layout-engine uipath --apply-ocr-on-pdf always` (off by default; the layout engine is accepted only with `always`, for an image too). Use it when the words are right but the layout is not: reading order, table rows and columns, merged cells (`rowspan`, `colspan`), forms (written as tables), page numbers mixed into the text. When the words themselves are wrong, change the OCR instead (the two rows above). |
| "What does this picture / chart / diagram show?" / "Describe the figures" | If `discovery digitization-engines get --kind layout` lists `uipath-figure-to-text`, digitize with `--layout-engine uipath-figure-to-text --apply-ocr-on-pdf always`: the layout of `uipath` plus a text description of every figure, written by an LLM, so the run takes longer. If it is not listed, a figure comes back tagged with no text: tell the user the figure was not described. |
| "Only pages 2 to 4" | Add `--page-range 2-4` (syntax `1-3,5,8-`; the order given is the order digitized). |
| "Plain text of the whole document" / "The DOM of every page" / "Save it to a file" | `uip documents digitize get "<RUN_ID>" --format <text\|markdown\|dom> --folder-path "<FOLDER_PATH>" [--output-file "<OUTPUT_PATH>"] --output json`. `markdown` is the run's `Result.Markdown`. |
| "Give me page 3" / "Where is this word on the page?" | `uip documents digitize pages get 3 --run-id "<RUN_ID>" --format <text\|markdown\|dom> --folder-path "<FOLDER_PATH>" --output json`. `dom` holds the page's sections (paragraphs, tables) and each word with its box; how to read a box is in [Document and page formats](#document-and-page-formats). |

## Engines

```bash
uip documents discovery digitization-engines get [--kind <ocr|layout>] --output json
```

`Data` is the API's catalog, `{ Ocr: [...], Layout: [...] }`, each entry `{ Engine, Description? }`; `--kind` returns only that array. OCR engines include `auto`, which picks an engine per page by the page's alphabet. The layout engines are `uipath` and, where the tenant offers it, `uipath-figure-to-text`; `Layout` is empty when layout parsing is off for the tenant. Takes no folder.

## digitize start

```bash
uip documents digitize start --document-id "<DOCUMENT_ID>" --folder-path "<FOLDER_PATH>" [--page-range <RANGE>] [--ocr-engine <ENGINE>] [--apply-ocr-on-pdf <auto|always|never>] [--layout-engine <uipath|uipath-figure-to-text>] [--wait] [--timeout <SECONDS>] --output json
```

Starts one run and prints the run envelope ([Results Guide § Run envelope](results-guide.md#run-envelope)). Start it with `--wait` (SKILL.md Critical Rule 5).

**Document input:**

| Option | Document |
|---|---|
| `--document-id <id>` (required) | A file from `uploads create`, in the same folder |
| `--page-range <range>` (optional) | Pages to read, `1-3,5,8-` syntax; default every page. Order matters: `1,3,2` reads the pages in that order; a descending range (`3-1`) is refused with `settings-invalid`. A range past the last page is not refused at the start: the run fails with `digitization-failed` |

**Digitization options:**

| Option | Default | Meaning |
|---|---|---|
| `--ocr-engine <engine>` | `auto` | An `Engine` from `discovery digitization-engines get --kind ocr`. `auto` picks per page by the page's alphabet and is reported as `auto` in `Data.Engine.Ocr.Engine`. |
| `--apply-ocr-on-pdf <mode>` | `auto` | Whether PDF pages go through OCR. `auto` reads the text layer where a page has one and OCRs the rest; `always` OCRs every page (for a PDF whose text layer is wrong); `never` reads the text layer only, so a scanned page yields no text. Images are always OCR'd. Pass the value in lowercase. The run reports it capitalized in `Data.Engine.Ocr.ApplyOcrOnPdf` (`always` comes back as `Always`), and the option rejects that form. |
| `--layout-engine <engine>` | none | `uipath`, or `uipath-figure-to-text` where `discovery digitization-engines get --kind layout` lists it. `uipath-figure-to-text` is `uipath` plus a text description of every figure, written by an LLM, so it takes longer. `uipath` reads the page's layout: the text follows the printed reading order, tables get accurate rows and columns with `rowspan` and `colspan` on merged cells, forms come as tables, and page numbers and running headers move to `<!-- marginalia: … -->`. Figures are tagged in the DOM only. Without it, tables are still HTML `<table>`, with no spans. Pass it together with `--apply-ocr-on-pdf always`, for an image too: any other mode answers `settings-invalid`. On a PDF with a text layer the words then come from OCR. |

**Run options:**

| Option | Default | Meaning |
|---|---|---|
| `--wait` | off | Poll until the run is final, then print it. Without it the run prints as `Queued` or `Running`, with the `runs get` command to read it later in `Instructions`. |
| `--timeout <seconds>` | `300` | With `--wait`: give up after this long (`0` = no limit). `Result: TimeoutError`, exit 4, the last-seen run in `Data`. The run continues on the server (SKILL.md Critical Rules 5 and 6). |
| `--idempotency-key <key>` | none | Up to 128 characters. Asks the service to answer the run already started for the same key and body within 24 hours, instead of starting a new one. |

`Data.RunId` is the digitized document: pass it to `digitize get` and `digitize pages get --run-id`.

## Read the document or a page

```bash
uip documents digitize get "<RUN_ID>" --format <text|markdown|dom> --folder-path "<FOLDER_PATH>" [--output-file "<OUTPUT_PATH>"] [--wait] [--timeout <SECONDS>] --output json
uip documents digitize pages get <PAGE_NUMBER> --run-id "<RUN_ID>" --format <text|markdown|dom> --folder-path "<FOLDER_PATH>" [--output-file "<OUTPUT_PATH>"] --output json
```

**`digitize get`** reads the whole digitized document; **`digitize pages get`** reads one page of it. Both only read: neither starts a run.

| Part | Meaning |
|---|---|
| `<run-id>` (`digitize get`), `--run-id <id>` (`digitize pages get`) | A digitize run's `RunId` (equal to its `Digitization.RunId`). |
| `<page-number>` (`digitize pages get`) | Counts within the digitization, from 1 in the order digitized (`Result.Pages[].Number`). A `--page-range` digitization is a document of its own: the file's page numbers are not reported. |
| `--format` | Required: `text`, `markdown` or `dom` ([Document and page formats](#document-and-page-formats)). |
| `--output-file <path>` | Write the content to this file instead of printing it; the DOM is written as JSON. Missing folders are created and an existing file is overwritten. |
| `--wait`, `--timeout <seconds>` (`digitize get`) | Poll the run until it is final, then read the document. A `Failed` run prints as on `runs get`; a wait that runs out is `TimeoutError` with the `runs get` command in `Instructions`. |

`Data` without `--output-file`: `{ RunId, Format, Content }`, plus `Page` from `digitize pages get`. With it: `Path` and `SizeBytes` in place of `Content`.

A digitization still running answers `run-not-final` (`Retry: RetryLater`; pass `--wait` to `digitize get`, or wait with `runs get --wait`); a failed one answers `run-failed`; a page outside the digitization answers `page-range-invalid`.

## Digitize run fields

On a digitize run, the run envelope ([Results Guide § Run envelope](results-guide.md#run-envelope)) also carries:

| Field | Meaning |
|---|---|
| `Engine` | What ran: `Ocr.Engine` (`auto` stays `auto`, a per-page choice), `Ocr.ApplyOcrOnPdf` (the `--apply-ocr-on-pdf` mode, capitalized as the API returns it) and `Layout.Engine` (`uipath`, `uipath-figure-to-text` or `null`). Report it when the user asks how the text was read. |
| `Digitization.RunId` | The digitized document. On a digitize run it equals `RunId`; pass it to `digitize get` and `digitize pages get --run-id`. |

## Digitize result

```json
"Result": {
  "PageCount": 2,
  "Markdown": "<!-- page: 1 -->\n\n# <HEADING>\n\n<table><tr><th>Description</th><th>Amount</th></tr>…</table>\n\n<!-- page: 2 -->\n\n…",
  "Pages": [ { "Number": 1, "Width": 2232, "Height": 3157, "Text": "<URL>", "Markdown": "<URL>", "Dom": "<URL>" } ]
}
```

- `Markdown`: every requested page, in the order digitized. Each page opens with `<!-- page: N -->`; split on `<!--\s*page:\s*(\d+)\s*-->` to get one page. A page read with `digitize pages get` has no such marker. Tables are HTML `<table>`; with the `uipath` layout engine, merged cells carry `rowspan` and `colspan`. Without the layout engine, a running header comes as a `<!-- page-header: … -->` comment.
- `Pages[].Number` is the page's number in this digitization, from 1 in the order digitized. A `--page-range` digitization is a document of its own: `--page-range 5-6` gives pages 1 and 2, and the file's page numbers are not reported. Map them back from the range you passed.
- `Pages[].Width` and `Height` are the size of the page image in pixels. On a PDF that is not the unit of the DOM's boxes ([Document and page formats](#document-and-page-formats)).
- `Pages[].Text`, `Markdown` and `Dom` are API URLs. Read them with `digitize pages get`, never with curl.
- The page count is known only here: `uploads create` does not return it.

## Document and page formats

`digitize get` returns the whole document, `digitize pages get` one page, in the format asked for.

| `--format` | `Content` |
|---|---|
| `text` | The plain text, in reading order |
| `markdown` | `Result.Markdown`, or the page's part of it |
| `dom` | A JSON document holding the pages. Each page has its sections, such as paragraphs and tables with their cells; with the layout engine also forms, marginalia and tagged figures. Each section has its words, each with its box on the page |

Use `text` or `markdown` to read, `dom` to locate a word on a page or to walk the layout (sections, table cells). With `--output-file`, the content goes to the file and `Data` holds its `Path` and `SizeBytes` instead.

Reading a box in the DOM:

- A word's `Box` is `[top, left, width, height]`, in the units of its page's `Size` (`[0, 0, width, height]`): points for a PDF page, pixels for an image.
- On a PDF, `Size` differs from the pixel `Width` and `Height` in `Result.Pages[]`. Scale by the two sizes to place a box on the page image.
- `PageIndex` counts from 0; page numbers everywhere else count from 1.
- A paragraph's words are in `WordGroups[].Words[]`; a table's or form's are in its cells, `Table.Cells[].WordGroup.Words[]` and `Form.Cells[].WordGroup.Words[]`.

## Common Pitfalls

| Symptom | Cause | Fix |
|---|---|---|
| `digitize pages get` shows the wrong page after `--page-range 5-6` | Page numbers count within the digitization, from 1 in the order digitized | Page `1` is the file's page 5; map back from the range you passed. |
| `digitize get` or `digitize pages get` answers `run-not-final` | The run is still going | Add `--wait` to `digitize get`, or run `runs get --wait` first (SKILL.md Critical Rule 5). |
| `settings-invalid` on `digitize start` | An unknown engine, `--layout-engine` without `--apply-ocr-on-pdf always`, or a malformed `--page-range` | The detail in `Instructions` names which. For an engine, re-read `discovery digitization-engines get` (Rule 1). |
