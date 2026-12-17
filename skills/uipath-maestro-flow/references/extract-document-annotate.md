# Extract document annotation

*Commands: `uip maestro flow eval sets download`, then `eval sets upload --dry-run` and `eval sets upload`. Their flags, the downloaded folder and every refusal are in [evaluate.md](evaluate.md#annotating-an-extract-document-nodes-test-documents). Value forms: `uipath-python-idp conventions` and `uipath-python-idp normalize` ([Value forms](#value-forms)).*

An Extract document node's test documents each carry an annotation: the values the document should yield, which the node's evaluations score against. This file says how to decide those values. [evaluate.md](evaluate.md#annotating-an-extract-document-nodes-test-documents) says how to download and upload them; read it first and follow it for every command.

The taxonomy is a fixed input here. `schema.json` gives the groups, the fields, each field's type and each field's instructions. To change a group, a field, a type or an instruction, stop annotating and use [extract-document-taxonomy.md](extract-document-taxonomy.md).

## The loop

1. **Download** the node's dataset into a new folder ([Get the documents](#get-the-documents)).
2. **Write `conventions.md`** and read it with `schema.json` ([Value forms](#value-forms)). Then read each document ([Read a document](#read-a-document)).
3. **Fill** every annotation that has no values, one document at a time ([Fill an annotation](#fill-an-annotation)).
4. **Review** every annotation in scope, whoever filled it ([Review an annotation](#review-an-annotation)).
5. **Normalize, then check** the whole folder ([Value forms](#value-forms), [Check before upload](#check-before-upload)).
6. **Dry-run, then upload**, as evaluate.md says. When the request was to propose values, or did not say to save them, show the dry run and ask before uploading. In a headless run, upload only when the request said to save; otherwise report the dry run and mark the upload **[REQUIRED]** in the report.
7. **Report** ([Report](#report)).

Scope is the documents the user named. When the user named none, it is every document in the download. Leave a document outside the scope untouched: an unedited annotation uploads nothing.

## Get the documents

Run `eval sets download` as evaluate.md shows. Each document in scope then has:

| Source | Where | Use it for |
|---|---|---|
| Markdown | `digitization/<documentId>/document.md` | Reading values. Tables keep their rows and columns |
| Layout | `digitization/<documentId>/dom.json` | Each word's page and box, for [attribution](#attribution) |
| The document | `documents/<documentId>.<ext>` | The pages themselves. Read them, not only the markdown ([Read a document](#read-a-document)) |

Digitize each document in scope that has no `document.md`, then fetch its markdown and its layout:

```bash
uip documents uploads create "<FILE_PATH>" [--folder-path "<FOLDER_PATH>"] --output json
uip documents digitize start --document-id "<DOCUMENT_ID>" [--folder-path "<FOLDER_PATH>"] \
  --layout-engine uipath --apply-ocr-on-pdf always --wait --timeout <SECONDS> --output json
uip documents digitize get "<RUN_ID>" --format markdown [--folder-path "<FOLDER_PATH>"] \
  --output-file "<OUTPUT_DIR>/<DOCUMENT_ID>/document.md" --output json
uip documents digitize get "<RUN_ID>" --format dom [--folder-path "<FOLDER_PATH>"] \
  --output-file "<OUTPUT_DIR>/<DOCUMENT_ID>/dom.json" --output json
```

The layout engine keeps tables' rows and columns, and the service takes it only with `--apply-ocr-on-pdf always`. `dom.json` is for [attribution](#attribution). Write `<OUTPUT_DIR>` beside the dataset folder, never inside it. Each `digitize start` is a new billed run: start one per document, and read its result again with `digitize get`, never with a second start. Pass a folder as the uipath-documents skill's Critical Rule 3 says; its [digitize guide](../../uipath-documents/references/digitize-guide.md) covers engines, page ranges and large results. In a headless run, when the call needs a folder nobody gave, do not digitize: annotate from the pages and mark digitizing **[REQUIRED]** in the report. If digitizing fails, annotate from the document's pages alone and say so in the report.

A page with no text is a blank page. It is not a failed digitization.

## Read a document

1. Read every page before writing a value. A value on the last page can change what a field on the first page means.
2. Read the document the way it writes things: its date order, its decimal separator, its currency. Decide these once per document, from the whole document, and apply them to every value you read. Then write each value in the annotation's form, never the printed one ([rules for every value](#rules-for-every-value)): a month-first US date becomes `<YEAR>-<MONTH>-<DAY>`, and a European `1.939,82` becomes `1939.82`.
3. Read the document's pages as well as its markdown: always for a scan, a photo, a table, a form with checkboxes or handwriting, and for any value you are unsure of. When the markdown and the page disagree, the page wins. Markdown can drop a character, merge two columns, split one row in two or miss a ticked box.
4. Treat each document on its own. Never carry a value from one document into another.

## Fill an annotation

An annotation needs filling when every value in its `output` is null, or `output` is empty (`{}`). Build an empty `output` from `schema.json` first: every group present, a repeated group the document lacks as `[]`, a single-record group the document lacks as `null` where the schema allows it, and every record carrying every field, `null` where the document has no value, as the annotation editor saves them. A document that was never annotated can instead start from the node's last prediction: that is a draft, so review it ([Review an annotation](#review-an-annotation)).

Work structure first, then values:

1. For each group, decide whether the document contains it. A group is in the document because of what the group means, not because of where something sits on the page.
2. For a repeated group, count its records: one record per line of the document's table or list, lines with zero amounts included. A record cut by a page break is one record; its remaining lines print at the top of the next page with no label of their own.
3. For each record, fill each field from that record's own line. Never take a value from a neighbouring record to fill a gap.
4. Write every value by the [rules for every value](#rules-for-every-value).

## Review an annotation

Review every annotation in scope, whoever filled it: you in this session, you or another agent in an earlier session, a person, or the node's prediction. Who filled it does not change the checks. Expect invented values, missed values, records in the wrong group, wrong record counts and wrong forms. Check in this order:

1. **Structure**, one group at a time: is the group in the document, and does its record count match the lines of its table or list? Add missing records, remove invented ones, and move a record whose meaning belongs to another group.
2. **Every filled value**: find it in the document. If it is not there, it is invented: set it to null. If it is there but belongs to another field or another record, move it.
3. **Every null value**: search the document for it, using the field's instructions and the labels such a field usually has. Fill it only when the document states it.
4. **Every value's form**, by the [rules for every value](#rules-for-every-value).

Change a value only when you can name the page that shows it is wrong. When the document is ambiguous, keep the existing value and record a judgement call. A value a person saved is not final for that reason alone: check it like any other, and report each one you changed.

## Rules for every value

1. **Keep the shape.** Change values only. Keep every key the file came with, add no key other than those of an empty `output` you build ([Fill an annotation](#fill-an-annotation)), and keep each group an array or an object as `schema.json` declares it. Adding or removing a record in a repeated group is allowed; each record carries every field of the group.
2. **Absent means null.** If the document does not state a value, write `null`. Do not infer, calculate, combine or default a value unless the field's instructions or the node's prompt ask for it; then derive it only from what the document says.
3. **The field's instructions and the node's prompt win.** Where an instruction in `schema.json`, or the node's prompt, when it has one (`conventions.md` prints it under "User instructions (authoritative)"), disagrees with a rule in this file, follow the instruction. The node's extractor is given the same instructions, and the annotation is the answer it is scored against.
4. **Document-level and line-level fields stay apart.** A value printed once in a header or footer belongs to a field of a document-level group. Do not copy it into every record of a line-level group unless that field's instructions say the header value applies to each line. If they do not say, leave the line-level field null and record a judgement call.
5. **Write each value in the form `conventions.md` gives for its field, yourself.** The form matters as much as the value: a monetary value without its currency code, or a date in the printed order, scores as wrong even when the reading is right. Write dates as `<YEAR>-<MONTH>-<DAY>` and amounts with `.` as the decimal separator and no digit grouping; never leave the printed form for `normalize` to parse, because it reads every `,` as grouping and every ambiguous date as day, month, year.
6. **A date means what the document means.** `conventions.md` tells the extractor to read an ambiguous three-part date as day, month, year. Ground truth is the date the document states: on a document that writes month first, such as a US paystub, the first number is the month. Decide the order once per document, from a date that settles it (a day above 12) or from the country, and record a judgement call when nothing settles it.
7. **Find each monetary value's currency in this order.** A higher rule beats a lower one:
   1. A currency code printed with the amount itself.
   2. A currency or symbol mapping in this field's instructions, another field's instructions, or the node's prompt.
   3. The document's currency, settled once per document: named outright, or, when no currency is named, implied by the country the parties' addresses place the document in. A `$` on a Canadian invoice is `CAD`.
   4. The symbol printed with the amount: `$` is `USD`, `£` is `GBP`, `€` is `EUR`, `¥` is `JPY`.
   5. `USD`, when nothing indicates the currency. Record a judgement call.

   This follows ZeroShot, which reads the document's currency before extracting and ranks only printed values and the user's instructions above it.

## Value forms

The node's extractor is told how to write each value by its field's format, and its output is normalized by the same rules. `uipath-python-idp` prints those rules and applies the normalizer, so an annotation takes the form the extractor is scored in. Never write the rules from memory.

Run it with `uvx`, from the folder that holds the dataset folder. `uvx` fetches the package and the Python it needs on first use. Keep the version shown: the rules belong to the extractor release it was cut from.

```bash
uvx uipath-python-idp@0.1.0 conventions \
  --schema ./dataset/schema.json --output ./conventions.md
```

`conventions.md` holds the rules for every value, the rule for each format the schema uses (`date`, `monetary`, `decimal`, `verbatim`, `timestamp`), every group and every field with its description and options, then the node's prompt, when it has one. Pointers in it escape `/` in a name as `~1`. Write it beside the dataset folder, never inside it. Read it before the first document, and again after a summary.

After filling and reviewing, and before the checks, normalize the documents in scope. Pass one `--document <DOCUMENT_ID>` per document in scope, so no other file changes:

```bash
uvx uipath-python-idp@0.1.0 normalize \
  --schema ./dataset/schema.json --annotations ./dataset/annotations --document "<DOCUMENT_ID>" --dry-run
uvx uipath-python-idp@0.1.0 normalize \
  --schema ./dataset/schema.json --annotations ./dataset/annotations --document "<DOCUMENT_ID>"
```

It prints a JSON report: `changedCount` and `unnormalizedCount` for the run, then one entry per document with two lists:

| List | Meaning | Do |
|---|---|---|
| `changed` | Values it rewrote into their field's form: `pointer`, `before`, `after` | Check each `after` against the document. A different number of digits, or a swapped day and month, means the value was left in its printed form: fix it as the [rules for every value](#rules-for-every-value) say |
| `unnormalized` | Values it could not put into their field's form, each with a `reason`, such as a decimal comma, a monetary value with no ISO 4217 code, an unreadable date or number, a choice outside the options, or a key not in the schema | Fix each one from the document and run `normalize` again. After three passes, report what is left as judgement calls |

It never adds or removes keys, records or nulls, and never touches `attribution`, so every pointer stays valid. Verbatim text is left as written.

If `uvx` or the command is not available, tell the user and stop. Do not format values by hand instead.

## Check before upload

Before the dry run, check the whole folder yourself. The dry run only checks shape: an unknown group or field, a wrong type, an option outside its `enum`, an annotation with no values.

1. Every filled value is found in its document.
2. The last `normalize` reported `unnormalizedCount: 0`, or you reported what is left as judgement calls.
3. Each repeated group's record count matches the lines in the document.
4. Where the document prints a total and its lines, they agree. When they do not, re-read the lines. If the document itself is inconsistent, keep what it prints and record a judgement call.
5. Every filled value that the document prints has an attribution entry on the right page, and no entry points at a null value or a removed record.
6. Each file parses: `python3 -m json.tool annotations/<documentId>.json > /dev/null`.
7. `schema.json` and `manifest.json` are unchanged.

## Attribution

`attribution` in each annotation file says where each value sits in the document. It is keyed by the value's JSON pointer in `output`, such as `/<GROUP>/0/<FIELD>`. Keep it true to `output`:

1. **A value you filled or changed** gets an entry for the words you read it from.
2. **A value you kept** keeps its entry, unless its box sits on other words than the value: then replace the entry.
3. **A value you set to null** loses its entry. A record you removed loses the entries of all its fields, and the records after it take new pointers: move their entries with them.
4. **A value the document does not print**, such as one a field's instructions told you to derive, gets no entry.

Build an entry from `dom.json`. Find the value's words on its page and take the smallest box that covers those words and nothing else: not the label, not the neighbouring column. A value printed over two lines takes one box per line.

```json
{
  "sources": [
    {
      "pageNumber": <PAGE_NUMBER>,
      "boundingBoxes": [
        { "label": "<TEXT_AS_PRINTED>", "xMin": <X_MIN>, "xMax": <X_MAX>, "yMin": <Y_MIN>, "yMax": <Y_MAX> }
      ]
    }
  ]
}
```

- `pageNumber` counts from 1.
- `label` is the text as the document prints it, which can differ from the value: a date in the printed order, an amount with its thousands separators.
- The four numbers are on a 0 to 1000 scale of the page, whole numbers. A word's box in `dom.json` is `[top, left, width, height]` in the units of its page's size, so `xMin` is `left / pageWidth * 1000`, `xMax` is `(left + width) / pageWidth * 1000`, `yMin` is `top / pageHeight * 1000`, and `yMax` is `(top + height) / pageHeight * 1000`.
- Keep the other keys an existing entry carries; write only these for a new one.

When you cannot find a value's words in `dom.json`, as with handwriting or a stamp, write the value without an entry and list it in the report.

## Report

Tell the user:

1. One row per document in scope: filled, corrected, confirmed with no change, or left untouched and why.
2. Each judgement call: the document, the field, the page, the readings you chose between and the one you took.
3. Each value a person had saved that you changed, with the page that shows why.
4. The values with no box, and why, so the user can draw them in the annotation editor.
5. What the upload did, from `Data.Documents`, or that nothing was uploaded and why.

Keep the judgement calls in a file beside the dataset folder, never inside it, as you go: one line per call. In a long session, if your earlier work has been summarized, the files are the record. Re-read this file, `conventions.md` and `schema.json`, then continue from the first document in scope whose annotation you have not reviewed.

## What not to do

- Do not leave a date or an amount in its printed form for `normalize` to fix: it reads `,` as grouping and dates as day, month, year.
- Do not run `normalize` without `--document`: it would rewrite annotations outside the scope, which then upload as commits nobody asked for.
- Do not skip the review of an annotation because you filled it, or because a person saved it.
- Do not edit `schema.json`, `manifest.json` or `conventions.md` to make a value fit.
- Do not upload without a dry run of the same folder, including after a conflict.

## Unsupported Capabilities

Recognize the request, give the response, stop. Do not look for another command.

| Request | Response |
|---|---|
| Change how a format's values are written | The rules come from the extractor. Change the field's instructions with [extract-document-taxonomy.md](extract-document-taxonomy.md); the extractor and `conventions.md` both follow them |
| Add, rename or retype a field while annotating | Not part of annotation. Use [extract-document-taxonomy.md](extract-document-taxonomy.md), then download again |
| Save annotations as a draft for review | Upload saves ground truth directly. Show the dry run and ask before uploading instead |
| Add a document to the node, or delete one | `uip maestro flow eval documents`; see [evaluate.md](evaluate.md) |
| Label documents in an IXP project | A different product. Never switch the target to an IXP project |

## Evidence boundary

A successful upload proves that each annotation has the schema's shape and was saved as ground truth. It does not prove that a value is right: nothing checks a value against its document except your reading. Say which documents you digitized yourself or read from the page alone, and which values are judgement calls, so the user knows what to check.
