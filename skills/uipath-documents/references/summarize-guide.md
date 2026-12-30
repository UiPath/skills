# Summarize Guide

Summarize writes a summary of an uploaded document with citations: each claim carries an `[n]` marker, or in a JSON summary each field its JSON Pointer, and the run says which pages and boxes on them back it. The prompt says what the summary is for; its markdown headings become the summary's sections.

Summarize follows the shared flow: upload the file once with `uploads create`, start a run on its `DocumentId`, and read or resume the run with `runs get`. What every capability shares (the same folder choice on every call, `--wait` with a lower `--timeout`, never starting a run again to resume it, acting on `Retry` and `ErrorCode`, reporting the output as returned) is in SKILL.md; the shared commands are in the [CLI Reference](cli-reference.md), and the run envelope and errors in the [Results Guide](results-guide.md).

## Rules

1. **Start one run, with `--wait`, and resume it with `runs get`.** On `Result: TimeoutError` the run keeps going: run the `runs get … --wait` command printed in `Instructions`, with your own `--timeout` (SKILL.md Critical Rules 5 and 6). Never call `summarization start` again to get the same summary.
2. **Ask for the prompt when the user gave none.** `--prompt` is required: one line on what the summary is for and who reads it. Do not invent a purpose. Pass the user's words as written; when they ask for sections, write them as markdown headings in the prompt (`# Parties`, `# Amounts`).
3. **Write every value into the prompt yourself.** There is no `--variable` and no template syntax: `{{name}}` reaches the model as literal text. When the user's prompt holds a placeholder, replace it with the value they gave before passing `--prompt`, and do the same in a schema's descriptions. When they gave no value for a placeholder, ask.
4. **Present a cited claim with its pages.** Keep each `[n]` marker (or JSON field) next to the pages its entry in `Citations` lists. Do not move markers, merge claims, or add claims the summary does not make (SKILL.md Critical Rule 8).
5. **Summarize can be off for a tenant.** `Context.ErrorCode: capability-disabled-for-tenant` means it is turned off: report it, and that an administrator has to turn it on. `not-supported-yet` means the tenant doesn't have it yet, unless `Instructions` names the document: then only that document isn't supported, for example because it is encrypted. Report which. Do not retry, and do not offer a digitized text as if it were a Summarize summary.

## Task Navigation

| User request | Action |
|---|---|
| "Summarize this PDF" / "Give me a summary with sources" | `uploads create`, then [summarization start](#summarization-start) with `--wait`. Skip the upload when the user already gave a `DocumentId`. |
| "Use these sections" / "Cover parties, amounts and dates" | Put each section in `--prompt` as a markdown heading. |
| "Give it to me as JSON" / "The vendor and total as JSON, with sources" | `--format json`, and `--output-schema-file <FILE_PATH>` when the user has a schema or names the fields. Write the schema file only from fields the user named. |
| "Summarize it for ACME" with a prompt holding `{{customer}}` | Replace `{{customer}}` with `ACME` in the prompt you pass (Rule 3). |
| "Only pages 2 to 4" | `--page-range 2-4` (syntax `1-3,5,8-`). |
| "Draw the boxes on the page" / "Scale a citation's box" | [Citation boxes](#citation-boxes). |
| "Check on summarize run X" / the wait timed out | `uip documents runs get "<RUN_ID>" [--folder-path '<FOLDER_PATH>'] --wait --timeout <SECONDS> --output json`. |
| "Is this summary any good?" / "Judge it against a checklist" | [Summarize Evals Guide](summarize-evals-guide.md). Keep the `RunId`, the exact `--prompt`, and any output schema: drafting needs the first two, and judging all three. |

## summarization start

```bash
uip documents summarization start --document-id "<DOCUMENT_ID>" --prompt '<PROMPT>' [--folder-path '<FOLDER_PATH>'] [--format <markdown|html|text|json>] [--output-schema-file "<SCHEMA_PATH>" | --output-schema '<SCHEMA_JSON>'] [--page-range <RANGE>] [--wait] [--timeout <SECONDS>] --output json
```

Starts one run on an uploaded document. It takes no file: upload it first with `uploads create` ([CLI Reference § Uploads](cli-reference.md#uploads)), in the same folder.

| Option | Default | Meaning |
|---|---|---|
| `--document-id <id>` | required | `Data.DocumentId` from `uploads create`, in the same folder. |
| `--prompt <text>` | required | What the summary is for and what it covers. Markdown headings become the summary's sections. Single-quote it and write each `'` in it as `'\''` (PowerShell: `''`). For a long prompt, keep it in a file and pass `--prompt "$(cat <PROMPT_PATH>)"`. |
| `--format <format>` | `markdown` | `markdown`, `html`, `text` or `json`. |
| `--output-schema-file <path>` | none | A JSON Schema object the JSON summary follows. Needs `--format json`. |
| `--output-schema <json>` | none | The same schema inline. Pass one of the two, never both. |
| `--page-range <range>` | every page | Pages to read, `1-3,5,8-` syntax. |
| `--wait`, `--timeout <seconds>` | off, `300` | Poll until the run is final (Rule 1). |
| `--folder-path` / `--folder-key` | the Personal Workspace | SKILL.md Critical Rule 3. |

The CLI checks before any call that a schema is a JSON object and comes with `--format json`. The service checks the schema's shape and answers `settings-invalid`, naming the part of the schema to fix.

Without `--wait`, `Data` is the run with `Status` `Queued` or `Running`, and `Instructions` holds the `runs get` command to read it.

## Summarize result

`summarization start --wait` and `runs get` print the run envelope ([Results Guide § Run envelope](results-guide.md#run-envelope)). A finished Summarize run:

```json
{
  "Result": "Success",
  "Code": "DocumentsSummarizationStart",
  "Data": {
    "RunId": "<RUN_ID>",
    "Capability": "Summarize",
    "Status": "Succeeded",
    "Result": {
      "MimeType": "text/markdown",
      "Summary": "# Amounts\nThe invoice total is $1,240.00 [1], due in 30 days [2].",
      "Citations": [
        {
          "Marker": 1,
          "Path": null,
          "Attribution": [
            { "Page": 1, "Box": { "X": 72, "Y": 96.5, "Width": 210.4, "Height": 14.2 }, "Text": null, "TextOffset": null, "TextLength": null }
          ]
        }
      ]
    },
    "Digitization": null
  }
}
```

| Field | Meaning |
|---|---|
| `Result.MimeType` | The summary's type, from `--format`: `text/markdown` by default, `application/json` for `--format json`. |
| `Result.Summary` | The summary text with `[n]` markers after the claims they cite; with `--format json`, the JSON value itself. |
| `Result.Citations[]` | One entry per marker, or for JSON one per cited field. Exactly one of `Marker` (the `n` of `[n]`) and `Path` (a JSON Pointer such as `/line_items/0/amount`) is set; the other is `null`. |
| `Attribution[]` | The passages behind the citation: `Page` (the page's number in the uploaded file, also with `--page-range`), `Box` (`X`, `Y`, `Width`, `Height`, in the page's own units), and, when the service sends them, `Text`, `TextOffset` and `TextLength`. |
| `Digitization` | Always `null` on a Summarize run. |

A marker with no entry in `Citations`, or an entry with an empty `Attribution`, is a claim the service did not back with a passage: report it as uncited, do not drop it.

## Citation boxes

`Box` is in the page's own units: points on a PDF page with a text layer, pixels on an image. The run carries no page size. To place a box on a page image, digitize the same `DocumentId` with no `--page-range` (`digitize start`), read the citation's `Page` with `digitize pages get --format dom`, and take the page's `Size` (`[0, 0, width, height]`), in the same units as the box ([Digitize Guide § Document and page formats](digitize-guide.md#document-and-page-formats)). Multiply `X` and `Width` by the image's width over the `Size` width, and `Y` and `Height` by the image's height over the `Size` height. Do not use `Width` and `Height` of `Result.Pages[]` as the page's size: they are the page image's size in pixels. Offer this only when the user wants the boxes drawn or scaled; the pages alone answer "where does this come from".

## Summarize errors

| `Result` / code | Cause | Do |
|---|---|---|
| `ValidationError` / `invalid_argument`, before any call | Missing `--document-id` or `--prompt`, a schema without `--format json` or not a JSON object, an unreadable schema file, both schema options | Fix what `Message` names. |
| `Context.ErrorCode: settings-invalid` | The service refused the schema's shape, or a malformed `--page-range` | Fix the part `Instructions` names, then start one new run. |
| `Context.ErrorCode: document-not-found` | The upload expired, or it lives in another folder | Use its folder; upload again only when it expired. |
| `Failure` / `not_supported`, `Context.ErrorCode: capability-disabled-for-tenant` | Summarize is turned off for the tenant | Report it (Rule 5). |
| `Failure` / `not_supported`, `Context.ErrorCode: not-supported-yet` | The tenant doesn't have Summarize yet, or `Instructions` names a document it can't take, such as an encrypted one | Report which (Rule 5). |
| `Failure` on a `Failed` run, `Retry: RetryLater` | A transient fault in the service; the run did not finish | Wait, then start the same summarization once more. On a second `RetryLater`, report it (SKILL.md Critical Rule 7). |
| `Failure` on a `Failed` run, `Retry: RetryWillNotFix` | The run failed; `Message` carries the service's code and reason (`The summarize run <RUN_ID> failed: <CODE>: <DETAIL>`), `Data` the run | Report the reason and the `RunId`; start a new run only after the document or prompt changed. |
| `TimeoutError` | The wait ran out; the run keeps going | Rule 1. |

Exit codes are the shared ones ([CLI Reference § Exit codes](cli-reference.md#exit-codes)).
