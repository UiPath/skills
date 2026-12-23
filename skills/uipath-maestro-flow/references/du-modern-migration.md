# DU modern migration

Rebuild what a Document Understanding (DU) modern project extracts as Extract document nodes (`dynamicExtract()`), one per document type. For a migration, [Conversion rules](#conversion-rules) replace the design steps and type advice of [extract-document-taxonomy.md](extract-document-taxonomy.md): use that guide only for the format, the limits and the check codes.

## Rules

1. **Read only.** Never change the DU project.
2. **Convert by the rules below, nothing else.** Never invent a format, value or example, and never ask for sample documents first.
3. **Build one Extract document node per document type,** all reading the same file input. Build no IXP project, published-model node, classifier or routing.
4. **Write no ids.** Compile mints them.
5. **Report every DU value you did not carry over** ([Final report](#final-report)).

## Steps

1. **Find the project:** run `get` with the name or id the request gives ([Read the project](#read-the-project)). No name given, or a failure in any step: [Stop conditions](#stop-conditions).
2. **Check the node is available:** `uip maestro flow extraction check --output json`.
3. **Choose the document types.** The request names them, or says all: migrate those. The project has one: migrate it. Otherwise list them and ask which to migrate; say that with several, every document goes through every node, because the flow has no routing. Headless: stop and report the list.
4. **Read the definition** with `get-taxonomy`. Not migrating every type: run it once per chosen type, with `--document-type`.
5. **Convert** each chosen type into a complete `schema`: `prompt`, every group, and `$defs` with the six built-in types plus each Choice ([The document](extract-document-taxonomy.md#the-document)).
6. **Build** in the [target flow](#target-flow) through [The loop](extract-document-node.md#the-loop), steps 2 to 7, with the [Names in the flow](#names-in-the-flow). Chain the nodes one after another. `validate` must return `Valid`.
7. **Report** ([Final report](#final-report)). Never publish, deploy, debug or run the flow unasked.
<!--skill-flavor:du-modern-upload-step:start-->
8. **Ask whether to upload the solution to Studio Web,** as the last line of the report. On a yes, run the [refresh](operate.md#refresh-solution-resources-first), then `uip solution upload "<SolutionDir>" --output json`, and give the user `Data.DesignerUrl`. When the request already asks for the upload, upload before the report and do not ask. Headless without that request: do not upload; the report says the upload waits for the user's yes.
<!--skill-flavor:du-modern-upload-step:end-->

## Read the project

```bash
uip du projects get "<PROJECT>" --output json
uip du projects list --output json
```

`<PROJECT>` is a name or an id. `get` lists the project's `DocumentTypes`. `list` returns at most 50 rows by default: when 50 come back, page on with `--offset 50`.

<!--skill-flavor:du-modern-definition-file:start-->
```bash
uip du projects get-taxonomy "<PROJECT>" --output-file "<DEFINITION_FILE>" --output json
```

`<DEFINITION_FILE>` is a `.json` path outside every solution folder, so an upload never carries it; each run needs its own, because an existing file is overwritten. Read the file at `Data.Path`.
<!--skill-flavor:du-modern-definition-file:end-->

Add `--document-type "<DOCUMENT_TYPE>"` to read one type. The definition is the current design-time one, which can differ from the last published version:

```text
{ Project: { Id, Name, Description },
  DocumentTypes: [{ Id, Name, Description, Status, BaseModelId, BaseModelVersion, LanguagesCount, LayoutsCount,
    ExtractionFields: [{ Name, DisplayName, Section, Type, MultiValued, MultiLine, DmyParsing, PostProcessing, Scoring, Ordinal }],
    ClassificationFields: [{ Name, DisplayName, Ordinal, Classes: [{ Name, Description, Ordinal }] }] }] }
```

## Conversion rules

`<DOC_TYPE>` is the document type's name and `<FIELD_NAME>` a field's name, both after [Names](#names).

### Structure

| DU modern | Extract document taxonomy |
|---|---|
| Project and document type | `prompt`: `Extract the fields below from <DOC_TYPE>.`, then the project `Description` when not empty. Leave out its sentences that are only about another document type. |
| Document type | Top-level group `<DOC_TYPE>`, `"type": ["object", "null"]`. `description`: the type's `Description`; empty: `The <DOC_TYPE> fields, found once per document.` |
| `headers` field | Field in the `<DOC_TYPE>` group. |
| `headers` field, `MultiValued: true` | Repeating group `<DOC_TYPE> > <FIELD_NAME>` (`"type": "array"`, description `One entry per value of <FIELD_NAME>.`) holding one field of the same name. |
| `items` fields | One repeating group `<DOC_TYPE> > Items` (description `One entry per row of the <DOC_TYPE> table.`), one field per column. |
| Classification field | Field in the `<DOC_TYPE>` group, after the `headers` fields ([Classification fields](#classification-fields)). |
| Field of any other `Section` | Not migrated; report it. |

Order the groups `<DOC_TYPE>`, multi-valued, `Items`; keep the definition's field order. Never split a group, also above 25 fields. Every object takes `"additionalProperties": false` and a `required` list naming all its properties.

### Fields

A field's `description` is one short sentence written from its name alone (`The order number.`), then the sentences below that apply, in table order, then the class list of a classification field.

| DU property | Field type (`$ref`) | Sentence |
|---|---|---|
| `Type: string` | `ft-exact-text`, never `ft-inferred-text` | none |
| `Type: number` | `ft-monetary-quantity` when the name says it holds money (amount, total, price, cost, fee, charge, tax, balance, or a currency); otherwise `ft-number` | none |
| `Type: date` | `ft-date` | none |
| `Type: phone` | `ft-exact-text` | `A phone number.` |
| `Type: id-no` | `ft-exact-text` | `An identifier.` |
| `MultiLine: true` on a `string` | | `The value can span several lines.` |
| `DmyParsing: dmy` | | `Dates are written day-month-year.` |
| `DmyParsing: mdy` | | `Dates are written month-day-year.` |
| `PostProcessing: first_span` | | `If the value appears more than once, take the first one.` |
| `PostProcessing: longest_value` | | `If the value appears more than once, take the longest one.` |
| `PostProcessing: largest_value` | | `If several values qualify, take the largest one.` |
| `PostProcessing: highest_confidence` | | `If the value appears more than once, take the one that fits this field best.` |

Any other value, `null` included, adds no sentence. Neither does `PostProcessing` on a `MultiValued: true` field: it picks one value, and that field returns them all.

### Classification fields

1. **Choice:** add a `$defs` entry `ft-<SLUG>`: `<SLUG>` is the DU `Name` in lower case, with `-` for every character other than an ASCII letter or digit, `.`, `_` or `-` (`société` → `ft-soci-t-`). A key already taken gets `-2`. Its `title` is the field name, its `type` `["string", "null"]`, its `enum` the class `Name`s in order, then `null`.
2. **Yes/No pair:** exactly two classes, named `yes` and `no`, or `true` and `false`, in any case and order. Use `ft-boolean`, with no `$defs` entry. Any other classes stay a Choice.
3. **More than 128 classes:** use `ft-inferred-text`, with no `$defs` entry. The class list starts with `Use one of these values: ` and names every class.
4. **Class list:** end the instructions with each class that has a description, in order: `<CLASS>: <CLASS_DESCRIPTION>`, joined by `; `, then `.`. For a Yes/No pair, write `true` and `false` in place of the class names.

### Names

- **Field:** `DisplayName`, trimmed; empty: the DU `Name`. **Group:** the document type's `Name`, trimmed. Reword neither.
- **Table column:** drop a leading `Items - ` (`Items - Usage` → `Usage`), unless two columns would then share a name.
- **Invalid name** ([Names](extract-document-taxonomy.md#names)): change as little as possible. **Same key twice:** append ` (<DU_NAME>)`, the DU `Name`, to each.

### Texts over 4096 characters

The limit holds for the `prompt` and each `description`. Propose the change below and wait for the answer; headless: apply it and report it.

- **Class list:** drop the class descriptions. When the names of a `Use one of these values:` list still do not fit, keep the field as text without the list.
- **Any other text:** shorten it without changing its meaning.

### Names in the flow

| Item | Rule |
|---|---|
| File input | `document`, `{ type: types.file, description: 'The document to extract from.' }`. A flow that already declares a `types.file` input: read that one. |
| Step id | `extract` and `<DOC_TYPE>` in PascalCase, ASCII letters and digits only (`water bill` → `extractWaterBill`). None in the name: `extractDocument<N>`, the first free number from 1 (`請求書` → `extractDocument1`) |
| Step label | `Extract <DOC_TYPE>` |
| Flow output | The step id without `extract`, first letter lowercased (`waterBill`, `document1`); starting with a digit: prefix `document`. `{ type: types.object, description: 'The <DOC_TYPE> fields.' }`, returned as `out('<STEP_ID>', 'result.output')`. |

A step id or output already taken gets `2`, `3`.

### Example

Project without a description; document type `shipping notice`, described as `Notice sent with each delivery.`

| DU `Name` | `DisplayName` | Definition |
|---|---|---|
| `order-no` | Order Number | `headers`, `id-no`, `first_span` |
| `ship-date` | Ship Date | `headers`, `date`, `mdy`, `highest_confidence` |
| `gross-weight` | Gross Weight | `headers`, `number`, `largest_value` |
| `tracking` | Tracking Numbers | `headers`, `string`, `MultiValued: true` |
| `sku` | Items - Item Code | `items`, `string` |
| `carrier` | Carrier | classes `Road` ("Truck or van"), `Rail`, `Air` ("Air freight") |
| `hazmat` | Hazardous | classes `Yes` ("Dangerous goods declared"), `No` |

The `schema`, without the six built-in `$defs` entries it must also carry:

```json
{
  "prompt": "Extract the fields below from shipping notice.",
  "outputSchema": {
    "type": "object",
    "additionalProperties": false,
    "required": ["shipping notice", "shipping notice > Tracking Numbers", "shipping notice > Items"],
    "properties": {
      "shipping notice": {
        "type": ["object", "null"],
        "description": "Notice sent with each delivery.",
        "additionalProperties": false,
        "required": ["Order Number", "Ship Date", "Gross Weight", "Carrier", "Hazardous"],
        "properties": {
          "Order Number": { "$ref": "#/$defs/ft-exact-text", "description": "The order number. An identifier. If the value appears more than once, take the first one." },
          "Ship Date": { "$ref": "#/$defs/ft-date", "description": "The ship date. Dates are written month-day-year. If the value appears more than once, take the one that fits this field best." },
          "Gross Weight": { "$ref": "#/$defs/ft-number", "description": "The gross weight. If several values qualify, take the largest one." },
          "Carrier": { "$ref": "#/$defs/ft-carrier", "description": "The carrier. Road: Truck or van; Air: Air freight." },
          "Hazardous": { "$ref": "#/$defs/ft-boolean", "description": "Whether it is hazardous. true: Dangerous goods declared." }
        }
      },
      "shipping notice > Tracking Numbers": {
        "type": "array",
        "description": "One entry per value of Tracking Numbers.",
        "items": { "type": "object", "additionalProperties": false, "required": ["Tracking Numbers"], "properties": {
          "Tracking Numbers": { "$ref": "#/$defs/ft-exact-text", "description": "A tracking number." }
        } }
      },
      "shipping notice > Items": {
        "type": "array",
        "description": "One entry per row of the shipping notice table.",
        "items": { "type": "object", "additionalProperties": false, "required": ["Item Code"], "properties": {
          "Item Code": { "$ref": "#/$defs/ft-exact-text", "description": "The item code." }
        } }
      }
    },
    "$defs": {
      "ft-carrier": { "title": "Carrier", "type": ["string", "null"], "enum": ["Road", "Rail", "Air", null] }
    }
  }
}
```

## Target flow

<!--skill-flavor:du-modern-target-flow:start-->
- **Existing flow named:** build in it ([SKILL.md, Editing an existing flow](../SKILL.md#editing-an-existing-flow)).
- **Otherwise:** create a flow with the name the user gives, else the project's name. Put it in the solution the user names, else in a new solution named after the project, without asking which solution; this replaces the solution choice of [SKILL.md, Project layout](../SKILL.md#project-layout).

For the new solution's name, drop every `.` and `\ / : * ? " < > |` from the project's name. When that folder exists, append ` 2`, ` 3`.
<!--skill-flavor:du-modern-target-flow:end-->

## Stop conditions

Headless, "ask" means stop and report the choices.

| Answer | Action |
|---|---|
| The request names no project | Run `list`. One project: use it. Several: ask which. None: stop. |
| "is not a DU modern project" or "No DU modern project is named" | Stop: this guide reads DU modern projects only, not classic or IXP. |
| "are named" (several projects or document types share the name) | Ask which, then run again with its id. |
| `not_found` | Project: run `list`. Document type: the answer names them. Exactly one name fits the user's wording: use it and say which. Otherwise show the names and ask. |
<!--skill-flavor:du-modern-another-tenant:start-->
| `not_supported` | Stop: this tenant does not serve the DU API. Tell the user to sign in to the tenant that holds the project (`uip login tenant set <TENANT_NAME>`) and ask again. |
<!--skill-flavor:du-modern-another-tenant:end-->
| `unknown command 'du'` | Stop: this `uip` has no DU commands; a newer one does. |
<!--skill-flavor:du-modern-tool-install:start-->
| `automatic tool installation is disabled` | Ask before running `uip tools install @uipath/du-tool --output json`. |
<!--skill-flavor:du-modern-tool-install:end-->
| "could not read the fields of document type" | Read the other chosen types one by one. Report that type as not migrated. None left: stop. |
| A document type has no fields to migrate | Skip it and report it. None left, or the project has no document types: stop. |
| Any other failure of a `du` command | A wrong flag or path: fix it. Otherwise read `Retry`: `RetryWillNotFix` (expired login, missing permission): stop; any other value: wait as it says, run once more, then stop. |
| The user insists on what this guide cannot do: a classic project, the trained models, the classifier, a value DU does not return | Say once that it is not possible and why, offer what is, and stop. Build no partial or invented version. |
| `extraction check`: `FeatureDisabled`, `ModelUnavailable` or `ServiceUnavailable` | Stop and report `Data.Reason`. Write no flow and put nothing in the node's place. |
| `extraction check`: any other answer than `Available` | It settles nothing. Ask whether to go on; headless, go on and report it. |

To stop: run no further command, keep the files already written, and report the step, the command's `Message` and `Instructions`, any names to choose from, and what the user does next.

## Final report

Put this block in [author.md](author.md#completion-output)'s completion output, after **What was built**. Leave out lines that do not apply.

```markdown
DU modern migration of <PROJECT_NAME>: <N> of <T> document types migrated.
<STUDIO_WEB_STATUS>
- <DOC_TYPE> → `<STEP_ID>`, output `<OUTPUT_NAME>`: <F> fields.

Changed:
- Field instructions: written by the agent; DU modern has none.
- Now `true`/`false` instead of the class name: <FIELD_LIST>.
- Now with a currency (`12.11 USD`): <FIELD_LIST>.
- Renamed: <OLD_NAME> → <NEW_NAME>.
- Typed as text, more than 128 classes: <FIELD_LIST>.
- Shortened or left out: <WHAT>.

Not migrated:
- Trained models (base model <BASE_MODEL_ID>), labelled documents, scoring, OCR method, business rules, classifier and splitting.
- Fields outside `headers` and `items`: <FIELD_LIST>.
- Multi-line setting on fields that are not `string`: <FIELD_LIST>.
- Document types: <DOC_TYPE_LIST>.

Still to do:
- Run each node on sample documents and compare with DU modern, table rows above all.
- Check each node's language setting in Studio Web.
- Several nodes: every document goes through every node; add a Document classify step to route them.
```

<!--skill-flavor:du-modern-report-status:start-->
`<STUDIO_WEB_STATUS>` is the upload's `Data.DesignerUrl`, bare on its own line; or `Not uploaded to Studio Web: <WHY>.`, where a failed refresh or upload gives its `Message`. Step 8's question replaces the completion output's **What's next**.
<!--skill-flavor:du-modern-report-status:end-->
