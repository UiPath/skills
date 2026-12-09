# Summarize Guide

Summarize writes a summary of a local PDF with citations: each claim carries an `[n]` marker, or in a JSON summary each field its JSON Pointer, and the output says which pages and boxes on them back it. The prompt says what the summary is for; its markdown headings become the summary's sections.

Summarize runs on a different service from Digitize, so three of SKILL.md's shared rules work differently here. Read [How Summarize differs](#how-summarize-differs) first. What stays the same (the folder on every call, `--wait` with a lower `--timeout`, never starting a run again to resume it, acting on `Retry` and `ErrorCode`, reporting the output as returned) is in SKILL.md.

## How Summarize differs

| Digitize | Summarize |
|---|---|
| `uploads create`, then `--document-id` | `summarize --input <FILE_PATH>`: the command uploads the file itself. A `DocumentId` from `uploads create` cannot feed it |
| `--idempotency-key` | None: every `summarize` call starts a new run, and uploads the file again |
| Resumed and read with `runs get` | Resumed and read with `summarize get <RUN_ID>`. `runs get` cannot read a Summarize run |
| Final `Status`: `Succeeded` | Final `Status`: `Successful` (or `Failed`) |

## Rules

1. **Start one run, with `--wait`, and resume it with `summarize get`.** On `Result: TimeoutError` the run keeps going: run the `summarize get … --wait` command printed in `Instructions`, with your own `--timeout` (SKILL.md Critical Rule 6). Never call `summarize` again to get the same summary.
2. **Ask for the prompt when the user gave none.** `--prompt` is required: one line on what the summary is for and who reads it. Do not invent a purpose. Pass the user's words as written; when they ask for sections, write them as markdown headings in the prompt (`# Parties`, `# Amounts`).
3. **Fill every `{{name}}` placeholder with `--variable`, and pass no others.** ECS refuses a run whose prompt or schema has a placeholder no variable fills, and a variable nothing uses. When the prompt has a placeholder and the user gave no value, ask.
4. **Present a cited claim with its pages.** Keep each `[n]` marker (or JSON field) next to the pages its entry in `Citations` lists. Do not move markers, merge claims, or add claims the summary does not make (SKILL.md Critical Rule 8).
5. **Summarize is a preview feature behind a tenant flag.** `ErrorCode: not_supported` means it is off for this tenant: report it, and that an administrator has to turn it on. Do not retry, and do not offer a digitized text as if it were a Summarize summary.

## Task Navigation

| User request | Action |
|---|---|
| "Summarize this PDF" / "Give me a summary with sources" | [summarize](#summarize) with `--wait`. |
| "Use these sections" / "Cover parties, amounts and dates" | Put each section in `--prompt` as a markdown heading. |
| "Give it to me as JSON" / "The vendor and total as JSON, with sources" | `--format json`, and `--schema <FILE_PATH>` when the user has a schema or names the fields. Write the schema file only from fields the user named. |
| "Summarize it for ACME" with a prompt holding `{{customer}}` | `--variable customer=ACME`, once per placeholder. |
| "Only pages 2 to 4" | `--page-range 2-4` (syntax `1-3,5,8-`). |
| "Use another model" | `--model <MODEL>`, only when the user names one. |
| "Check on summarize run X" / the wait timed out | `uip documents summarize get "<RUN_ID>" --folder-path "<FOLDER_PATH>" --wait --timeout <SECONDS> --output json`. |
| "Is this summary any good?" / "Judge it against a checklist" | [Summarize Evals Guide](summarize-evals-guide.md). Keep the `RunId`, the exact `--prompt`, and any `--schema`: drafting needs the first two, and judging all three. |

## summarize

```bash
uip documents summarize --input "<FILE_PATH>" --prompt "<PROMPT>" --folder-path "<FOLDER_PATH>" [--format <markdown|html|text|json>] [--schema "<SCHEMA_PATH>"] [--variable <NAME>=<VALUE>]… [--page-range <RANGE>] [--model <MODEL>] [--wait] [--timeout <SECONDS>] --output json
```

Uploads the file as an Orchestrator attachment in the folder, then starts one run.

| Option | Default | Meaning |
|---|---|---|
| `--input <path>` | required | A local PDF. A missing or empty file fails locally with `ValidationError`, nothing sent. |
| `--prompt <prompt>` | required | What the summary is for and what it covers. Markdown headings become the summary's sections. For a long prompt, keep it in a file and pass `--prompt "$(cat <PROMPT_PATH>)"`. |
| `--format <format>` | `markdown` | `markdown`, `html`, `text` or `json`. |
| `--schema <path>` | none | A JSON Schema object the JSON summary follows. Needs `--format json`; checked before any call. |
| `--variable <name=value>` | none | Fills a `{{name}}` placeholder in `--prompt` or `--schema`. Repeat once per name; split on the first `=`; names may be dotted (`customer.name`). A malformed or repeated name fails locally. |
| `--page-range <range>` | every page | Pages to read, `1-3,5,8-` syntax. |
| `--model <model>` | the processor's default | Another model. |
| `--wait`, `--timeout <seconds>` | off, `300` | Poll until the run is final (Rule 1). |
| `--folder-path` / `--folder-key` | required | SKILL.md Critical Rule 3. |

Without `--wait`, `Data` is `{ RunId, Status, AttachmentId }` and `Instructions` holds the `summarize get` command to read it.

## summarize get

```bash
uip documents summarize get "<RUN_ID>" --folder-path "<FOLDER_PATH>" [--wait] [--timeout <SECONDS>] --output json
```

Only reads: it never starts a run. Pass the folder the run was started in. A finished run prints as `summarize --wait` does.

## Summarize result

```json
{
  "Result": "Success",
  "Code": "DocumentsSummarize",
  "Data": {
    "RunId": "<RUN_ID>",
    "Status": "Successful",
    "MimeType": "text/markdown",
    "Summary": "# Amounts\nThe invoice total is $1,240.00 [1], due in 30 days [2].",
    "Citations": [
      {
        "Marker": 1,
        "Pages": [1],
        "Sources": [
          { "AttachmentId": "<ATTACHMENT_ID>", "Page": 1, "PageWidth": 612, "PageHeight": 792, "References": [] }
        ]
      }
    ]
  }
}
```

| Field | Meaning |
|---|---|
| `Status` | `Successful` or `Failed` are final. Anything else (`Queued`, …) is not: read it with `summarize get --wait`. |
| `MimeType` | The summary's type, from `--format`: `text/markdown` by default, `application/json` for `--format json`. |
| `Summary` | The summary text with `[n]` markers after the claims they cite; with `--format json`, a JSON value. |
| `Citations` | One entry per marker, sorted by `Marker`; for JSON, one per cited field, with `Path` (a JSON Pointer such as `/line_items/0/amount`) instead of `Marker`. `Pages` is the sorted pages the entry cites. |
| `Sources[]` | The page each passage is on (`Page`, from 1), the page's size (`PageWidth`, `PageHeight`), and `References`: the boxes on that page (`kind`, `box`, `ocrConfidence`). |

A marker with no entry in `Citations`, or an entry with no `Sources`, is a claim the service did not back with a passage: report it as uncited, do not drop it.

## Summarize errors

| `Result` / `ErrorCode` | Cause | Do |
|---|---|---|
| `ValidationError` / `invalid_argument`, before any call | Missing `--input` or `--prompt`, an unreadable file, `--schema` without `--format json` or not a JSON object, a malformed `--variable`, no folder | Fix what `Message` names. |
| `ValidationError` / `invalid_argument`, from ECS | A placeholder no `--variable` fills, or a variable nothing uses | Fix the variables (Rule 3), then start one new run. |
| `not_supported` (exit 2), `Retry: RetryWillNotFix` | Summarize is off for the tenant | Report it (Rule 5). |
| `Failure` / `execution_failed` | The run failed; `Message` carries ECS's reason, `Data` the run | Report the reason and the `RunId`. Start a new run only after the document or prompt changed. |
| `TimeoutError` | The wait ran out; the run keeps going | Rule 1. |
| `Failure`, "succeeded, but its summary could not be read" | The summary's download failed | Run the `summarize get` command in `Instructions`. Do not start a new run. |

Exit codes: 0 success (a not-final run without `--wait` included), 1 failure, 2 not supported or authentication, 3 validation, 4 timeout. The uploaded attachment is not deleted; Orchestrator's retention reclaims it.
