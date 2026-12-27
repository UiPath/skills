# Extraction Guide

Extraction reads the fields of a JSON schema you write from a document. Each value comes with the model's confidence, the OCR confidence of the words it was read from, and the page and box it was found in.

This guide covers `extraction start`, the schema, the prompt and the extraction result. What every capability shares is in two other files:

- [CLI Reference](cli-reference.md): `uploads create`, `runs get`, shared options and exit codes
- [Results Guide](results-guide.md): the run envelope and errors

## Rules

1. **Write the schema from the fields the user named, or pass theirs.** Add no field they did not ask for. When they named none, ask which fields they want. Say in a field's `description` what to look for whenever its name leaves room for doubt (which date, which total).
2. **Pass the schema as a file.** Save it as a UTF-8 JSON file and pass `--output-schema-file <path>`; it works in every shell. Inline `--output-schema '<json>'` loses its quotes in Windows PowerShell and cmd.
3. **Start the extraction on the upload.** Extraction is an operation of its own, independent of digitization: it needs only the upload's `DocumentId`, never a digitize run first. Discovery is not a prerequisite either. When `discovery capabilities list` shows `Extract` as `NotAvailable`, report its `Reason` instead of starting a run.
4. **Report each value as returned.** A `null` `Value` means the extraction found no such value: report the field as not found, not as absent from the document. A `boolean` field is the exception: with nothing found it comes back `false` with an empty `Attribution`, so report such a `false` as not found, not as read. Never fill a value from the file or a digitized text, and never correct a value (SKILL.md Critical Rule 8). When the user says the value is there, offer one new run with a sharper `description` for that field, a `--prompt`, or the right `--page-range`.

## Task Navigation

| User request | Action |
|---|---|
| "Extract the invoice number and the total" / "Get these fields as JSON" | Write a schema with those fields ([Write the schema](#write-the-schema)), then [extraction start](#extraction-start) with `--wait`. |
| "Use my schema" / "Fill invoice.schema.json" | Pass the user's file with `--output-schema-file`. If it carries `required`, `title`, `$schema` or `additionalProperties`, strip them at every level, inside each group's `items` too, in a copy before the first start, and say what you changed: the service reports one refused key per answer and does not say where it sits. On `settings-invalid`, fix the schema from the reason in `Instructions`; it does not always name the property. |
| "Every line item" / "Each row of the table" | A group: `"type": "array"` whose `items` is an object of fields, one level deep. Rows inside a row (taxes per line) go in a second top-level group, or become fields of the row. |
| "Dates as ISO 8601" | Give each date field `"type": "string", "format": "date"`: it comes back as `YYYY-MM-DD`. A `--prompt` does not reformat values. |
| "Amounts are in USD" / context for the whole document | `--prompt "<INSTRUCTIONS>"`. Context for one field goes in that field's `description`. |
| "Only pages 2 to 4" | `--page-range 2-4` (syntax `1-3,5,8-`). `Attribution[].Page` still counts pages in the uploaded file. |
| "Where on the page is the total?" / "Highlight the values" | The field's `Attribution[]` ([Read the attribution](#read-the-attribution)). |
| "Check on extraction run X" / the wait timed out | [Read the run again](#read-the-run-again). |

## extraction start

```bash
uip documents extraction start --document-id "<DOCUMENT_ID>" --output-schema-file "<SCHEMA_PATH>" [--folder-path "<FOLDER_PATH>"] [--prompt "<PROMPT>"] [--page-range <RANGE>] [--wait] [--timeout <SECONDS>] --output json
```

Starts one run and prints the run envelope ([Results Guide § Run envelope](results-guide.md#run-envelope)). Start it with `--wait` (SKILL.md Critical Rule 5). There is no `--idempotency-key`: every call starts a new run.

| Option | Default | Meaning |
|---|---|---|
| `--document-id <id>` | required | A file from `uploads create`, in the same folder. |
| `--output-schema-file <path>` | one of the two | The schema as a JSON file ([Write the schema](#write-the-schema)). |
| `--output-schema <json>` | one of the two | The same schema inline; passing both is refused (Rule 2). |
| `--prompt <text>` | none | Instructions for the whole document, read next to each field's `description`. It does not reformat values: a string field comes back as printed whatever the prompt asks; for ISO dates use `"format": "date"`. An empty prompt is refused: leave it out instead. |
| `--page-range <range>` | every page | Pages to read, `1-3,5,8-` syntax. A malformed range is refused with `settings-invalid`; a range past the last page starts a run that fails with `extraction-failed` (`The page range is not valid.`). |
| `--wait` | off | Poll until the run is final, then print it. Without it the run prints as `Queued`, with the `runs get` command to read it in `Instructions`. |
| `--timeout <seconds>` | `300` | With `--wait`: give up after this long (`0` = no limit). `Result: TimeoutError`, exit 4; the run continues on the server (SKILL.md Critical Rules 5 and 6). Without `--wait` it is ignored and the run starts all the same. |
| `--folder-path` / `--folder-key` | the Personal Workspace | SKILL.md Critical Rule 3. |

The CLI checks only that the schema is a JSON object; the service checks the rest and refuses what it cannot run with `settings-invalid` (exit 3), the reason in `Instructions`.

## Write the schema

A JSON Schema object, `"type": "object"`, whose `properties` are what to extract. Each property is one of:

- a **field**: `"type"` is `string`, `number`, `integer` or `boolean`, or `string` with `"format": "date"`;
- a **group**: `"type": "array"` whose `items` is an object of fields, one row per entry (line items, table rows).

Any field or group may carry a `description`: what the model looks for. Those are the only keys accepted. Anything else (`required`, `title`, `$schema`, `additionalProperties`, `enum`, …), a field of type `object` or an empty `properties` is refused with `settings-invalid`. The service reports one refused key per answer, so strip `required`, `title`, `$schema` and `additionalProperties` from a generated schema before the first start, at every level (generators repeat them inside each group's `items`), not one per run.

Three more limits. The service does not name the fault for the first two, so check them before the first start:

- Give each property a name unique regardless of case: `Total` next to `total` in one object is answered HTTP 500 `internal-error` with `Retry: RetryLater`, every time. It looks transient; rename one of the two instead of retrying.
- Keep groups one level deep: a group inside a group's row is accepted at the start, then the run fails with `extraction-failed` and a `Detail` that does not mention the nesting (`An internal error occurred while processing the structured extraction.`).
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
- `Value` is typed by the schema: a JSON number for `number` and `integer`, `YYYY-MM-DD` for a date. `null` when the extraction found no such value, except a `boolean`, which comes back `false` with no attribution (Rule 4).
- `Confidence` is the model's score for the value, but it comes back as `1` on every value: do not rank or filter values on it. `OcrConfidence` is the score worth checking: the lowest OCR confidence among the words the value was read from, low when the page was poorly read.
- On an extraction run, `Data.Capability` is `Extract` and `Data.Digitization` is `null`. An extraction run holds no text or DOM: for those, start a digitize run ([Digitize Guide](digitize-guide.md)).

## Read the attribution

`Attribution[]` says where a value was read: one entry per OCR word, so a value of several words has several entries. It can be empty.

- `Page` is the page's number in the uploaded file, from 1. With `--page-range` it is still the file's number: `--page-range 3` reports `Page: 3`.
- `Box` is `{ X, Y, Width, Height }`, from the page's top-left corner, in the page's own units: points on a PDF page with a text layer, pixels on an image.
- `Text` is meant to hold the words the value was read from, and `TextOffset` and `TextLength` where those words sit in the document's text. Today all three come back `null`: take the words from `Value` and their place from `Page` and `Box`.

## Read the run again

`runs get "<RUN_ID>" [--folder-path "<FOLDER_PATH>"] --wait --timeout <SECONDS> --output json` ([CLI Reference § Runs](cli-reference.md#runs)) reads an extraction run as it reads a digitize run: the same envelope, with `Result.Output` once the run has `Succeeded`. Use it on a `TimeoutError` (the command is in `Instructions`, with the folder; add your `--timeout`), after a start without `--wait`, or to read the values again. Never start the extraction again for that: the first run is still going, and a second `extraction start` is a second, billed run (SKILL.md Critical Rule 5).

## Common Pitfalls

| Symptom | Cause | Fix |
|---|---|---|
| `ValidationError`: `--output-schema is not valid JSON`, from an inline schema on Windows | PowerShell or cmd stripped the quotes | Save the schema to a file and pass `--output-schema-file` (Rule 2). |
| `ValidationError`: `The output schema must be a JSON object.` | The schema is an array, a string or a number; nothing was sent | Wrap the fields in `{ "type": "object", "properties": { … } }`. |
| `settings-invalid` on `extraction start` | A key outside the schema subset (`required`, …), a field of type `object`, an empty `properties`, an empty `--prompt` or a malformed `--page-range` | `Instructions` carries the service's reason, not always the property it applies to. Fix the schema from that reason (strip every unsupported key at once, at every level), then start one new run. |
| `internal-error` (HTTP 500) with `Retry: RetryLater` on `extraction start`, no `RunId` | Two property names in one object that differ only by case (`Total`, `total`); otherwise a transient fault | Look for such names first and rename one; only when there are none, treat it as the row below. |
| `Result: Failure` with `Retry: RetryLater` | A transient fault in the service; the run did not finish | Wait, then start the same extraction, with the same schema file, once more. On a second `RetryLater`, report it (SKILL.md Critical Rule 7). |
| `Result: Failure`, `extraction-failed`: `An internal error occurred while processing the structured extraction.` | Often a group inside a group's row | Flatten it (a second top-level group, or fields of the row), then start one new run. If the schema has no such group, report the code and the `RunId`. |
| `Result: Failure`, `extraction-failed`: `The page range is not valid.` | `--page-range` goes past the document's last page | Fix the range before a new run. |
| `Result: Failure`, `extraction-failed`: `The document's file type is not supported.` | The upload is a type extraction does not read, such as TIFF, although digitize reads it | Use the document as PDF, PNG or JPEG. |
| `document-not-found` (HTTP 404) | A wrong `DocumentId`, an upload in another folder, or one older than 7 days | Use the folder it was uploaded to; upload again only when it expired. |
