# Extraction Guide

Extraction reads the fields of a JSON schema you write from a document, with no trained model. Each value comes with the model's confidence, the OCR confidence of the words it was read from, and the page and box it was found in. The run digitizes the document itself: it needs no digitize run first.

This guide covers `extraction start`, the schema, the prompt and the extraction result. What every capability shares is in two other files:

- [CLI Reference](cli-reference.md): `uploads create`, `runs get`, shared options and exit codes
- [Results Guide](results-guide.md): the run envelope and errors

## Rules

1. **Write the schema from the fields the user named, or pass theirs.** Add no field they did not ask for. When they named none, ask which fields they want. Say in a field's `description` what to look for whenever its name leaves room for doubt (which date, which total).
2. **Pass the schema as a file.** Save it as a UTF-8 JSON file and pass `--output-schema-file <path>`; it works in every shell. Inline `--output-schema '<json>'` loses its quotes in Windows PowerShell and cmd.
3. **Do not digitize first, and do not gate on discovery.** The extraction run digitizes the document itself. `discovery capabilities list` may not list `Extract` although extraction runs: start the run, and act on what it answers (SKILL.md Critical Rule 7).
4. **Report each value as returned.** A `null` `Value` means the document holds no such value: report the field as not found. A `boolean` field is the exception: with nothing on the page it comes back `false` with an empty `Attribution`, so report such a `false` as not shown in the document, not as read. Never fill a value from the file or a digitized text, and never correct a value (SKILL.md Critical Rule 8).

## Task Navigation

| User request | Action |
|---|---|
| "Extract the invoice number and the total" / "Get these fields as JSON" | Write a schema with those fields ([Write the schema](#write-the-schema)), then [extraction start](#extraction-start) with `--wait`. |
| "Use my schema" / "Fill invoice.schema.json" | Pass the user's file with `--output-schema-file`. If it carries `required`, `title`, `$schema` or `additionalProperties`, strip them in a copy before the first start and say what you changed: the service reports one refused key per answer. On `settings-invalid`, fix the schema from the reason in `Instructions`; it does not always name the property. |
| "Every line item" / "Each row of the table" | A group: `"type": "array"` whose `items` is an object of fields. |
| "Dates as ISO 8601" / "Amounts are in USD" / a rule for the whole document | `--prompt "<INSTRUCTIONS>"`. A rule for one field goes in that field's `description`. |
| "Only pages 2 to 4" | `--page-range 2-4` (syntax `1-3,5,8-`). `Attribution[].Page` still counts pages in the uploaded file. |
| "Where on the page is the total?" / "Highlight the values" | The field's `Attribution[]` ([Read the attribution](#read-the-attribution)). |
| "Check on extraction run X" / the wait timed out | [Read the run again](#read-the-run-again). |

## extraction start

```bash
uip documents extraction start --document-id "<DOCUMENT_ID>" --output-schema-file "<SCHEMA_PATH>" --folder-path "<FOLDER_PATH>" [--prompt "<PROMPT>"] [--page-range <RANGE>] [--wait] [--timeout <SECONDS>] --output json
```

Starts one run and prints the run envelope ([Results Guide § Run envelope](results-guide.md#run-envelope)). Start it with `--wait` (SKILL.md Critical Rule 5). There is no `--idempotency-key`: every call starts a new run.

| Option | Default | Meaning |
|---|---|---|
| `--document-id <id>` | required | A file from `uploads create`, in the same folder. |
| `--output-schema-file <path>` | one of the two | The schema as a JSON file ([Write the schema](#write-the-schema)). |
| `--output-schema <json>` | one of the two | The same schema inline; passing both is refused (Rule 2). |
| `--prompt <text>` | none | Instructions for the whole document, read next to each field's `description`. Where the two disagree the prompt wins, except over `"format": "date"`: such a field still comes back as `YYYY-MM-DD`. An empty prompt is refused: leave it out instead. |
| `--page-range <range>` | every page | Pages to read, `1-3,5,8-` syntax. A malformed range is refused with `settings-invalid`; a range past the last page starts a run that fails with `extraction-failed` (`The page range is not valid.`). |
| `--wait` | off | Poll until the run is final, then print it. Without it the run prints as `Queued`, with the `runs get` command to read it in `Instructions`. |
| `--timeout <seconds>` | `300` | With `--wait`: give up after this long (`0` = no limit). `Result: TimeoutError`, exit 4; the run continues on the server (SKILL.md Critical Rules 5 and 6). Without `--wait` it is ignored and the run starts all the same. |
| `--folder-path` / `--folder-key` | required | SKILL.md Critical Rule 3. |

The CLI checks only that the schema is a JSON object; the service checks the rest and refuses what it cannot run with `settings-invalid` (exit 3), the reason in `Instructions`.

## Write the schema

A JSON Schema object, `"type": "object"`, whose `properties` are what to extract. Each property is one of:

- a **field**: `"type"` is `string`, `number`, `integer` or `boolean`, or `string` with `"format": "date"`;
- a **group**: `"type": "array"` whose `items` is an object of fields, one row per entry (line items, table rows).

Any field or group may carry a `description`: what the model looks for. Those are the only keys accepted. Anything else (`required`, `title`, `$schema`, `additionalProperties`, `enum`, …), a field of type `object` or an empty `properties` is refused with `settings-invalid`. The service reports one refused key per answer, so strip `required`, `title`, `$schema` and `additionalProperties` from a generated schema before the first start, not one per run.

Three more limits:

- Give each property a name unique regardless of case: `Total` next to `total` in one object makes the start fail.
- Keep groups one level deep: a group inside a group's row is accepted at the start, then the run fails.
- Save the file as UTF-8. A file in another encoding can reach the service with its non-ASCII names damaged.

Fields only:

```json
{
  "type": "object",
  "properties": {
    "invoice_number": { "type": "string", "description": "The invoice number" },
    "invoice_date": { "type": "string", "format": "date", "description": "The date the invoice was issued, not its due date" },
    "total_amount": { "type": "number", "description": "The total due, tax included" }
  }
}
```

With a group:

```json
{
  "type": "object",
  "properties": {
    "vendor_name": { "type": "string", "description": "The supplier's legal name" },
    "line_items": {
      "type": "array",
      "description": "One row per invoice line",
      "items": {
        "type": "object",
        "properties": {
          "item": { "type": "string" },
          "amount": { "type": "number", "description": "The line total" }
        }
      }
    }
  }
}
```

## Extraction result

```json
"Result": {
  "Output": {
    "invoice_number": {
      "Value": "<INVOICE_NUMBER>",
      "Confidence": 1,
      "OcrConfidence": 0.99,
      "Attribution": [
        { "Page": 1, "Box": { "X": 126.7, "Y": 75.5, "Width": 81.4, "Height": 13.4 }, "Text": null, "TextOffset": null, "TextLength": null }
      ]
    },
    "line_items": [
      {
        "item": { "Value": "<ITEM>", "Confidence": 1, "OcrConfidence": 0.98, "Attribution": [] },
        "amount": { "Value": 120, "Confidence": 1, "OcrConfidence": 0.97, "Attribution": [] }
      }
    ]
  }
}
```

- `Output` has one key per property of the schema. A field is `{ Value, Confidence, OcrConfidence, Attribution }`; a group is an array of rows, each row an object of such fields.
- `Value` is typed by the schema: a JSON number for `number` and `integer`, `YYYY-MM-DD` for a date. `null` when the document holds no such value, except a `boolean`, which comes back `false` with no attribution (Rule 4).
- `Confidence` is the model's score for the value, but it comes back as `1` on every value: do not rank or filter values on it. `OcrConfidence` is the score worth checking: the lowest OCR confidence among the words the value was read from, low when the page was poorly read.
- On an extraction run, `Data.Capability` is `Extract`, and `Data.Engine` and `Data.Digitization` are `null`: the run digitizes inside itself and reports neither. There is no digitization to read: `digitize get` and `digitize pages get` with an extraction `RunId` answer `run-not-found`. For the document's text, start a digitize run ([Digitize Guide](digitize-guide.md)).

## Read the attribution

`Attribution[]` says where a value was read: one entry per OCR word, so a value of several words has several entries. It can be empty.

- `Page` is the page's number in the uploaded file, from 1. With `--page-range` it is still the file's number: `--page-range 3` reports `Page: 3`.
- `Box` is `{ X, Y, Width, Height }`, from the page's top-left corner, in the units of that page's `Size` in the DOM: points on a PDF page with a text layer, pixels on an image. It is not in the pixels of the page image.
- To draw a box on the page image, digitize the same document without `--page-range` ([Digitize Guide](digitize-guide.md)). Read the page's `Size` (`[0, 0, <SIZE_WIDTH>, <SIZE_HEIGHT>]`) from its DOM (`digitize pages get <PAGE> --format dom`) and the image's `Width` and `Height` from that run's `Result.Pages[]`. Scale `X` and `Width` by `Width / <SIZE_WIDTH>`, `Y` and `Height` by `Height / <SIZE_HEIGHT>`.
- A value that runs onto the next page is attributed on the later page only.
- `Text`, `TextOffset` and `TextLength` are `null`: do not rely on them.

## Read the run again

`runs get "<RUN_ID>" --folder-path "<FOLDER_PATH>" --wait --timeout <SECONDS> --output json` ([CLI Reference § Runs](cli-reference.md#runs)) reads an extraction run as it reads a digitize run: the same envelope, with `Result.Output` once the run has `Succeeded`. Use it on a `TimeoutError` (the command is in `Instructions`, with the folder; add your `--timeout`), after a start without `--wait`, or to read the values again. Never start the extraction again for that, although the `TimeoutError` carries `Retry: RetryLater`: a second `extraction start` is a second, billed run (SKILL.md Critical Rules 5 and 7).

## Common Pitfalls

| Symptom | Cause | Fix |
|---|---|---|
| `ValidationError`: `--output-schema is not valid JSON`, from an inline schema on Windows | PowerShell or cmd stripped the quotes | Save the schema to a file and pass `--output-schema-file` (Rule 2). |
| `ValidationError`: `The output schema must be a JSON object.` | The schema is an array, a string or a number; nothing was sent | Wrap the fields in `{ "type": "object", "properties": { … } }`. |
| `settings-invalid` on `extraction start` | A key outside the schema subset (`required`, …), a field of type `object`, an empty `properties`, an empty `--prompt` or a malformed `--page-range` | `Instructions` carries the service's reason, not always the property it applies to. Fix the schema from that reason (strip every unsupported key at once), then start one new run. |
| `Result: Failure`, `extraction-failed`: `The page range is not valid.` | `--page-range` goes past the document's last page | `Retry: RetryWillNotFix`: fix the range before a new run. |
| `Result: Failure`, `extraction-failed`: `The document's file type is not supported.` | The upload is a TIFF: extraction does not read TIFF, although digitize does | Use the document as PDF, PNG or JPEG. |
| `digitize get` or `digitize pages get` answers `run-not-found` for an extraction `RunId` | An extraction run has no digitization to read | Start a digitize run for the text or the DOM. |
| `document-not-found` (HTTP 404) | A wrong `DocumentId`, an upload in another folder, or one older than 7 days | Use the folder it was uploaded to; upload again only when it expired. |
