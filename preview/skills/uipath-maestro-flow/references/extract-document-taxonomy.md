# Extract document taxonomy

*Commands: the SDK loop: `uip maestro flow decompile`, `check`, then `merge` (existing flow) or `compile` (new flow), and `validate`.*

An Extract document node (`uipath.ixp.extract-document-builder`) extracts from the inline taxonomy at `inputs.schemaDocument` in the `.flow`: groups, fields, field types, and model instructions. In source it is the `schema` of the node's `dynamicExtract()` step. Read it in the decompiled source, edit it there, and write it back:

```bash
uip maestro flow decompile <Name>.flow -o .flow-sdk/<Name>.flow.ts   # prints each step's schema, ids included
# edit the step's schema in .flow-sdk/<Name>.flow.ts
uip maestro flow check .flow-sdk/<Name>.flow.ts                            # the type check and the node's wiring; not the taxonomy
uip maestro flow merge .flow-sdk/<Name>.flow.ts --original <Name>.flow
uip maestro flow validate <Name>.flow --output json
```

Run them from the project folder, with the cleanup step before `decompile` that [SKILL.md, Editing an existing flow](../SKILL.md#editing-an-existing-flow) gives. Everything here is offline; no login.

This guide assumes the node exists. For adding it, wiring `fileRef`, and when it applies over a published IXP model, see [extract-document-node.md](extract-document-node.md).

## Starting from a flow in Studio Web

<!--skill-flavor:extract-brownfield:start-->
For a Studio Web flow, work on a local copy: download, edit, and upload it. Identify it by solution id or the Studio Web URL's `solutionId` query parameter. If neither was provided, ask for either; if Studio Web was not mentioned and no local `.flow` exists, ask whether the flow is in Studio Web. **When in doubt, ask, rather than working it out.** Nothing lists Studio Web: `uip solution` downloads, uploads, and deletes only by id. Search endpoints and stored CLI credentials are not ways around asking; say either a link or an id works, and continue once it arrives.

Run:

```bash
uip login status --output json
uip solution download <solution-id>
```

The download creates a directory named for the id containing the flow project. Run this guide's loop in that project folder, against its `.flow`. If login expired, report it and ask the user to log in with `uip login`.

Push the finished taxonomy with `uip solution upload` from the downloaded solution root and tell the user where to find the updated flow.
<!--skill-flavor:extract-brownfield:end-->

### The documents uploaded to the node

<!--skill-flavor:extract-eval-files-path:start-->
Studio Web sample documents are downloaded under:

```
<Project>/evals/<dataset-id>/eval-files/
```
<!--skill-flavor:extract-eval-files-path:end-->

List `evals/` rather than guessing its GUID dataset directory. Files retain their extensions but contain:

```
BINARY_FILE:application/pdf:2073
---BASE64---
JVBERi0xLjMKJe…
```

Drop the first two lines and decode before reading:

```bash
mkdir -p decoded
for f in <Project>/evals/*/eval-files/*; do
  tail -n +3 "$f" | base64 -d > "decoded/$(basename "$f")"
done
```

Decode per dataset directory when multiple datasets contain duplicate filenames, then read the decoded copies.

## At a glance

Read sample documents, design and write the taxonomy, fix rejections, and validate. The step's `schema` is the whole document, not a patch ([What compile and merge do for you](#what-compile-and-merge-do-for-you)):

```ts
.step('extractDocument1', dynamicExtract({
  fileRef: input('invoice'),
  schema: { prompt: '…', outputSchema: { type: 'object', properties: { /* groups */ }, $defs: { /* field types */ } } },
}), { label: 'Extract Invoice' })
```

Read documents first: relying only on the user's sentence misses actual fields and invents absent ones.

## The loop

1. **Collect samples.** Check and decode uploaded documents ([The documents uploaded to the node](#the-documents-uploaded-to-the-node)). Without samples, ask for representative documents even if fields were listed; if none are supplied, design from the stated fields and say so in the report.
2. **Read them.** Perform one full `Read` per decoded document; it returns text and image for digital and scanned files, so PDF tooling is unnecessary.
3. **Design** the taxonomy under the rules below.
4. **Write it** into the step's `schema` in the source: the complete document, every existing group, field, id, and field type included ([Editing a taxonomy that already exists](#editing-a-taxonomy-that-already-exists)). A taxonomy the user supplied as a file is pasted in as the value of `schema`.
5. **Check.** Run `check`. In this build it does not read the taxonomy ([What check does not do](#what-check-does-not-do)): re-read your document against the rules below before writing the `.flow`.
6. **Write the `.flow`:** `merge` (existing flow) or `compile` (new flow), as [SKILL.md](../SKILL.md#lifecycle) says. Then run `uip maestro flow validate <file> --output json`; it must return `Valid`.
7. **Report** what was created. In this build compile and merge write the taxonomy into the node (`inputs.schemaDocument`) and a processor key, and write no processor resource file ([extract-document-node.md](extract-document-node.md#making-it-actually-extract)). Taking the node live is the user's decision.

## The document

The written document has `prompt` (overall extraction instructions) and `outputSchema` (an OpenAI structured-outputs JSON Schema whose top-level `properties` are groups and `$defs` are field types). `config` is the node's copy of its own model settings (`inputs.modelConfig`): keep the one decompile printed for this step unchanged, and never copy another node's. A document with no `config` gets one built from the step's model settings at compile.

Here's a worked invoice taxonomy example, which illustrates the format specification:

```json
{
  "prompt": "Extract the header of the invoice and every billed line. Values are on the page; do not compute totals yourself.",
  "outputSchema": {
    "type": "object",
    "additionalProperties": false,
    "required": ["Invoice", "Invoice > Line Items"],
    "properties": {
      "Invoice": {
        "type": ["object", "null"],
        "description": "The invoice header, which appears once per document.",
        "additionalProperties": false,
        "required": ["Invoice Number", "Invoice Date", "Total"],
        "properties": {
          "Invoice Number": {
            "$ref": "#/$defs/ft-exact-text",
            "description": "The invoice number as printed, without a leading # or the word 'Invoice'."
          },
          "Invoice Date": {
            "$ref": "#/$defs/ft-date",
            "description": "The date the invoice was issued, not the due date and not the delivery date."
          },
          "Total": {
            "$ref": "#/$defs/ft-monetary-quantity",
            "description": "The amount payable including tax, usually the last line of the summary block."
          }
        }
      },
      "Invoice > Line Items": {
        "type": "array",
        "description": "One entry per billed line in the table of charges.",
        "items": {
          "type": "object",
          "additionalProperties": false,
          "required": ["Description", "Quantity", "Amount"],
          "properties": {
            "Description": {
              "$ref": "#/$defs/ft-inferred-text",
              "description": "What was billed, from the line's description column."
            },
            "Quantity": {
              "$ref": "#/$defs/ft-number",
              "description": "How many units the line bills for. Leave empty where the line has no quantity."
            },
            "Amount": {
              "$ref": "#/$defs/ft-monetary-quantity",
              "description": "The line total, not the unit price."
            }
          }
        }
      }
    },
    "$defs": {
      "ft-exact-text": { "title": "Exact Text", "type": ["string", "null"], "format": "verbatim" },
      "ft-inferred-text": { "title": "Inferred Text", "type": ["string", "null"] },
      "ft-date": { "title": "Date", "type": ["string", "null"], "format": "date" },
      "ft-number": { "title": "Number", "type": ["string", "null"], "format": "decimal" },
      "ft-monetary-quantity": { "title": "Monetary Quantity", "type": ["string", "null"], "format": "monetary" },
      "ft-boolean": { "title": "Boolean", "type": ["boolean", "null"] }
    }
  }
}
```

### Field groups

Each `outputSchema.properties` entry is a group. A single-occurrence group is `"type": ["object", "null"]` with fields directly under `properties`; a repeating group is `"type": "array"` with fields under `items.properties`. Model repeating tables as arrays.

Nesting is by property name: `Invoice > Line Items` is a child of `Invoice`; both remain top-level properties, separated by space-greater-than-space. Compile derives and stores the parent back-reference, so do not write it. A top-level group names no parent. Start with one document-type group and put each table or section beneath it.

### Field types

Fields use `$ref` entries in `outputSchema.$defs`; the node initially provides:

| Use it for | `$defs` key | Returns |
| --- | --- | --- |
| Exact printed value | `ft-exact-text` | verbatim text |
| Derived, summarized, ambiguous, or plain text | `ft-inferred-text` | text |
| Date | `ft-date` | calendar date |
| Non-money count or quantity | `ft-number` | decimal, preserving printed scale |
| Currency amount | `ft-monetary-quantity` | amount with currency |
| Yes/no | `ft-boolean` | true or false |

Carry the whole `$defs` block through unchanged. The step's `schema` replaces the document; omitting an entry removes that type, and every `$ref` must resolve within the same block. Prefer a stricter type only when certain; otherwise use `ft-inferred-text`.

A Choice is the only type you add; add one only when its complete set of allowed values is small, fixed, and evident from documents or user instructions — a status column, not a description column. Use an `ft-` key with a URL-safe suffix (letters, digits, `.`, `_` or `-` only, so the `$ref` naming it needs no escaping) and give every entry a `title`, for example:

```json
"ft-payment-status": { "title": "Payment Status", "type": ["string", "null"], "enum": ["Paid", "Unpaid", "Partially paid"] }
```

Never infer enum values from what appears in the samples: a value they did not show still extracts, and an enum that omits it loses it. For large or open sets, use `ft-inferred-text` and list likely values in field instructions.

### Names

Group and field property keys, and field-type `title` values, must be **128 characters or fewer**, counting spaces. The entire nested key, including ` > `, counts. Names must not be empty, begin with punctuation, a symbol, or a space, and must be unique among siblings. Prefer short wording from the document.

### Instructions

The document `prompt`, every group `description`, and every field `description` must be **4096 characters or fewer**. Write all three: types describe value shape; instructions identify the correct value on the page. `"The date the invoice was issued, not the due date"` earns its place; `"The invoice date"` repeats the field name and tells the model nothing. User instructions for a field outrank document inference; record them even if every sample contradicts them (e.g. a reference number said to exclude a branch prefix).

### Size

These limits are not enforced by `check` but improve extraction:

- Keep groups to a readable number of fields; 25 is a reasonable ceiling (the IXP taxonomy quota, which this node does not share, caps groups at 25).
- Keep distinct field types few; each distinct Choice is another type.
- A long Choice is usually a text field in disguise.

## What compile and merge do for you

- **The document is written as given:** the step's `schema` becomes `inputs.schemaDocument`. Compile and merge mint no group or field ids and run no taxonomy rule: write the document the rules below describe, and keep every id a decompiled source carries (`x-uipath-field-group-id`, `x-uipath-field-id`: annotations, evaluator settings and taxonomy history point at them).
- **Model settings:** `config` is the node's copy of `inputs.modelConfig`; keep the one decompile printed.
- **The processor:** Compile and merge give the node a processor key and a `source`; they write no processor resource file and no binding row in this build ([extract-document-node.md](extract-document-node.md#making-it-actually-extract)).
- **Draft protection:** When someone left an editing session in Studio Web that was not valid yet, the node's schema carries that draft (`x-uipath-schema-editor-draft`, with the editor's problems in `x-uipath-schema-editor-issues`), and decompile prints both in the step's `schema`. While that key is in the step's `schema`, do not edit the schema and do not merge a change to it until the user, in this conversation, says to replace the draft.

## Editing a taxonomy that already exists

Decompile first, then edit the step's `schema` in place and keep the complete document. Preserve every existing id, including through renames: a renamed entry keeps its `x-uipath-field-id` (or `x-uipath-field-group-id`) on the new name, because matching by name would mint a new id and detach the annotations and evaluator settings stored against the old one. Preserve every existing group and field's `description`, type, and id exactly as decompiled; add information only in new groups, fields, or `prompt`. Keep all groups, `$defs`, and the overall prompt, because the `schema` replaces rather than patches. Never write from scratch over existing content; if the user wants a fresh start, first say what will be lost.

To copy one node's taxonomy to another, give the target step the source step's `prompt` and `outputSchema`, and keep the target's own `config`, `fileRef`, label and processor: the target gets a processor of its own, never the source's key.

## Reading the output

The decompiled step's `schema` is the stored document with original key casing, so it can be edited in place. A `x-uipath-schema-editor-draft` key in it is an unsaved Studio Web edit; `x-uipath-schema-editor-issues` says what the editor found wrong with that draft.

On an edit, compare the merged node's ids with the decompiled ones before reporting success: an id that is gone where a rename was intended means annotations no longer point at the field. Put the old id back on the renamed entry in the source, and merge again.

## What check does not do

`check` type-checks the source and judges the node's wiring (`fileRef`, the option names); it does not read the taxonomy.
A bare JSON-Schema object, the superseded `{taxonomy, fieldTypes}` form, a `$ref` that resolves nowhere, a name longer than 128 characters, and a duplicated id all pass `check` and compile in this build, and the processor gets no fields from the first two.
So the rules above are yours to keep: `{ prompt, outputSchema }` only; nesting by name (`A > B` needs a group `A`); every field names a field type and every `$ref` resolves inside `$defs`; names within 128 characters (a nested group's whole composed key included); instructions within 4096; no id on two entries.
`flow validate` is the product's own check on the compiled file; run it and read what it says.

## Evidence boundary

Everything here is offline. `check` and `flow validate` prove schema shape, resolved references, and name/instruction limits—not extraction accuracy. Only running the node on real documents shows that; expect a round of tightening afterwards, mostly in the instructions.

The processor of the node (`processorKey`) is created by the product, not by compile or merge in this build; a read-only mirror (`processorReadOnly`) and a tenant-published processor (`processorFolderPath`) have no copy of their own, so a `schema` on them never reaches deployed extraction. Report these. Taking the node live is the user's decision.
