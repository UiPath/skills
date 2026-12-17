# DU modern migration

*Commands: `uip du projects list` and `get`, then `uip maestro flow extraction check`, then `get-taxonomy` (`list`, `get` and `get-taxonomy` are read-only), then the Extract document loop ([extract-document-node.md](extract-document-node.md#the-loop)).*
<!--skill-flavor:du-modern-commands-upload:start-->
*Last, the resources refresh and `uip solution upload` put the solution in Studio Web ([Steps](#steps), step 7).*
<!--skill-flavor:du-modern-commands-upload:end-->

Rebuild what a Document Understanding (DU) modern project extracts as Extract document nodes (`dynamicExtract()`), one per document type. A DU modern project holds document types with trained extractors; the Extract document node trains nothing: a model reads each document against the node's inline taxonomy. The CLI reads the project, this guide converts its fields by fixed rules, [extract-document-node.md](extract-document-node.md) adds and wires the node, and [extract-document-taxonomy.md](extract-document-taxonomy.md) owns the taxonomy format and its limits.

For a migration, [Conversion rules](#conversion-rules) replace the design steps and type-choice advice of [extract-document-taxonomy.md](extract-document-taxonomy.md) (collecting samples, reading documents first, preferring `ft-inferred-text`, adding a Choice only when small): use that guide only for the format, the limits and the check codes. Do not ask for sample documents before converting.

## Contents

- [When it applies](#when-it-applies)
- [Rules](#rules)
- [Read the project](#read-the-project)
- [Conversion rules](#conversion-rules)
- [What is not migrated](#what-is-not-migrated)
- [Stop conditions](#stop-conditions)
- [Target flow](#target-flow)
- [Steps](#steps)
- [Final report](#final-report)
- [Anti-patterns](#anti-patterns)

## When it applies

A request to migrate, convert or move a DU modern project, or some of its document types, to IXP, IXP converged, a flow or the Extract document node. That request names the node ([which extraction node](extract-document-node.md#which-extraction-node-the-user-wants)): build no IXP project and no published-model node for it. A DU classic or IXP project is not migrated here: `get` refuses it ([Stop conditions](#stop-conditions)).
<!--skill-flavor:du-modern-upload-request:start-->
It also names Studio Web as the destination of a solution this run creates, as [Publish](operate.md#publish) requires before an upload: upload that solution without asking ([Steps](#steps), step 7).
<!--skill-flavor:du-modern-upload-request:end-->

## Rules

1. **Read only.** `list`, `get` and `get-taxonomy` change nothing; never change the DU project another way.
<!--skill-flavor:du-modern-one-write:start-->
   The migration's one tenant write is the upload of the solution to Studio Web ([Steps](#steps), step 7).
<!--skill-flavor:du-modern-one-write:end-->
2. **Convert by the tables below, nothing else.** Never reword a display name, or add, remove or rename a class, beyond what [Names](#names) and [Classification fields](#classification-fields) say; never invent a format, value or example.
3. **One Extract document node per document type,** every node reading the same file input. Build no classifier and no routing.
4. **Write no ids.** Compile mints every group and field id ([What compile and merge do for you](extract-document-taxonomy.md#what-compile-and-merge-do-for-you)).
5. **Keep every DU value.** A property the taxonomy has no slot for becomes a sentence in the field's or the overall instructions, or a line in the report, never nothing.
6. **Report as [Final report](#final-report) says**, also when stopping.

## Read the project

```bash
uip du projects list --output json
uip du projects get "<PROJECT>" --output json
```

They are not the `ixp projects` commands of the same names, which read IXP projects. The commands read the project's current design-time definition, not a published version or tag: edits made since the last publish are included. `<PROJECT>` is a name or an id; a name matches exactly first, then in any case. `list` returns `Data: [{ Id, Name, Description, CreatedOn }]`, DU modern projects only, at most 50 rows by default: when 50 come back, page on with `--offset 50` (or raise `--limit`) before concluding a project is missing. `get` returns `Data: { Id, Name, Description, CreatedOn, DocumentTypes: [{ Id, Name, Description, Status, BaseModelId, BaseModelVersion, LanguagesCount, LayoutsCount }] }`.

<!--skill-flavor:du-modern-definition-file:start-->
```bash
uip du projects get-taxonomy "<PROJECT>" --output-file "<DEFINITION_FILE>" --output json
```

`<DEFINITION_FILE>` is a path outside every solution folder, such as `du-modern/<FOLDER_NAME>.json` in the working directory, so pack and upload never carry it; `<FOLDER_NAME>` is the project's **folder name** ([Target flow](#target-flow)). The command writes the definition there (`.json` is added to a path without an extension) and prints `Data: { Project, Path }`; read the file at `Data.Path`.
<!--skill-flavor:du-modern-definition-file:end-->

Add `--document-type "<DOCUMENT_TYPE>"` (name or id) to read one type. The definition:

```text
{ Project: { Id, Name, Description },
  DocumentTypes: [{ Id, Name, Description, Status, BaseModelId, BaseModelVersion, LanguagesCount, LayoutsCount,
    ExtractionFields: [{ Name, DisplayName, Section, Type, MultiValued, MultiLine, DmyParsing, PostProcessing, Scoring, Ordinal }],
    ClassificationFields: [{ Name, DisplayName, Ordinal, Classes: [{ Name, Description, Ordinal }] }] }] }
```

Values are the DU service's own: `Section` is `headers`, `items` or `special_fields`; `Type` is `string`, `number`, `date`, `phone` or `id-no`; `DmyParsing` is `null`, `auto`, `dmy` or `mdy`; `PostProcessing` is `null`, `highest_confidence`, `first_span`, `longest_value` or `largest_value`; `MultiLine` is `null` on `items` fields; any `Description` and `DisplayName` can be `null`. `ExtractionFields` come `headers` first, then `items`, then any other section, each in `Ordinal` order; classification fields and their classes come in `Ordinal` order.

## Conversion rules

`<DOC_TYPE>` is the document-type group name and `<FIELD_NAME>` a field name, both after [Names](#names); `<DU_NAME>` is a field's DU `Name`.

### Structure

| DU modern | Extract document taxonomy |
|---|---|
| Project | No taxonomy object. Its `Description` goes to the `prompt` (Overall instructions, below); its `Name` goes to the report. |
| Document type | One Extract document node ([Names in the flow](#names-in-the-flow)), and in its taxonomy one top-level group keyed `<DOC_TYPE>`, `"type": ["object", "null"]`. |
| Document type `Description` | That group's `description`, as written. Empty: `The <DOC_TYPE> fields, found once per document.` |
| `headers` field, `MultiValued: false` | Field in the document-type group. |
| `headers` field, `MultiValued: true` | Repeating group `<DOC_TYPE> > <FIELD_NAME>` (`"type": "array"`, description `One entry per value of <FIELD_NAME>.`) holding one field of the same name. |
| `items` fields | One repeating group `<DOC_TYPE> > Items` (`"type": "array"`, description `One entry per row of the <DOC_TYPE> table.`), one field per column. No `items` fields: no group. |
| Field of any other `Section` (`special_fields`) | Not migrated. The report lists it. |
| Classification field | Field in the document-type group, after the regular fields, typed by its own Choice, or by `ft-boolean` for a Yes/No pair ([Classification fields](#classification-fields)). |
| Field order | `Ordinal` order, as the definition lists them. Groups: the document-type group, its continuation groups ([Field count](#field-count)), the multi-valued groups, then `Items`. |
| Overall instructions | `prompt`: `Extract the fields below from <DOC_TYPE>.`, then the project `Description`, then the type `Description`, each as written and only when not empty, then the shared post-processing sentence when there is one ([Post-processing](#post-processing)), joined by single spaces. |
| Objects | `"additionalProperties": false` and a `required` list naming every property, on the root, on each plain group and on each repeating group's `items`, as [The document](extract-document-taxonomy.md#the-document) example shows. |

### Field types

| DU `Type` | Field type (`$ref`) | Sentence added to the instructions |
|---|---|---|
| `string` | `ft-exact-text` | none |
| `number` | `ft-number` | none |
| `date` | `ft-date` | none |
| `phone` | `ft-exact-text` | `A phone number.` |
| `id-no` | `ft-exact-text` | `An identifier.` |
| classification field | its Choice; `ft-boolean` for a Yes/No pair | [Classification fields](#classification-fields) |

| DU property | Value | Sentence added to the instructions |
|---|---|---|
| `MultiLine` (`string`) | `true` | `The value can span several lines.` |
| `MultiLine` (any other `Type`) | `true` | none; the report lists the field under Not migrated, and it is not an open question |
| `MultiLine` | `false`, `null` | none |
| `DmyParsing` (`date`) | `dmy` | `Dates are written day-month-year.` |
| `DmyParsing` (`date`) | `mdy` | `Dates are written month-day-year.` |
| `DmyParsing` | `auto`, `null` | none |
| `PostProcessing` | any | [Post-processing](#post-processing) |

Two fixed choices:

- **Text is `ft-exact-text`, never `ft-inferred-text`.** A DU modern extractor returns the text printed on the page.
- **`number` stays `ft-number`, amounts included.** DU numbers carry no currency, and `ft-monetary-quantity` changes the value's format (`12.11 USD`). Offer `ft-monetary-quantity` once, in step 4 ([Steps](#steps)), for each `number` field whose name says it holds money (amount, total, price, cost, fee, charge, tax, balance, or a currency); switch only the fields the user agrees to. When nobody can answer, keep `ft-number` and list the offer under Open questions as **[OPTIONAL]**.

### Post-processing

A document type's **counted fields** are its `headers` fields with `MultiValued: false`; multi-valued fields, `items` fields and classification fields are not counted. A DU `PostProcessing` value becomes a sentence in a field's instructions, or one sentence in the `prompt` when more than half of the counted fields carry it.

1. **Count** the counted fields, and how many of them carry each of `first_span`, `longest_value` and `largest_value`.
2. **Find the shared value:** the one that more than half of the counted fields carry. Exactly half does not count (4 of 8 shares nothing). Fewer than two counted fields, or no value past half: no shared value.
3. **Check the length:** if the `prompt` with the shared sentence would pass 4096 characters, share no value, and report it under Changed by rule.
4. **Write the sentences.** With a shared value, the `prompt` ends with its sentence from the first table below, and each counted field takes the "Counted field, value shared" column of the second. Multi-valued and `items` fields, and every field when no value is shared, take the "No shared value" column. A classification field never gets a post-processing sentence, shared value or not, also when it is typed `ft-boolean` or, for having more than 128 classes, `ft-inferred-text`.

| Shared value | Last sentence of the `prompt` |
|---|---|
| `first_span` | `For a field with one value per document, other than a choice from a list: if the value appears more than once, take the first one, unless the field says otherwise.` |
| `longest_value` | `For a field with one value per document, other than a choice from a list: if the value appears more than once, take the longest one, unless the field says otherwise.` |
| `largest_value` | `For a field with one value per document, other than a choice from a list: if several values qualify, take the largest one, unless the field says otherwise.` |

When the document type has a classification field typed `ft-boolean` ([Classification fields](#classification-fields)), each sentence above says `other than a choice from a list or a true/false field` in place of `other than a choice from a list`.

| `PostProcessing` | No shared value | Counted field, value shared |
|---|---|---|
| `first_span` | `If the value appears more than once, take the first one.` | none when it is the shared value; otherwise the sentence to its left |
| `longest_value` | `If the value appears more than once, take the longest one.` | none when it is the shared value; otherwise the sentence to its left |
| `largest_value` | `If several values qualify, take the largest one.` | none when it is the shared value; otherwise the sentence to its left |
| `highest_confidence`, `null` | none | `If the value appears more than once, take the one that fits this field best.` |

### Classification fields

1. One `$defs` entry per classification field (none for items 4 and 5): key `ft-<SLUG>`, where `<SLUG>` is the DU `Name` lowercased with every character other than an ASCII letter, a digit, `.`, `_` or `-` replaced by `-` (the SDK's key pattern is `^[A-Za-z0-9._-]+$`); `title` is the field name; `"type": ["string", "null"]`.
2. `enum` is the class `Name`s in `Ordinal` order, then `null`.
3. Class descriptions have no slot in the `enum`. The field's instructions end with every class that has one, in `Ordinal` order, as `<CLASS>: <CLASS_DESCRIPTION>` joined by `; `, then `.`. No class has one: no list.
4. **Yes/No pair:** exactly two classes whose `Name`s, trimmed and compared without case, are `yes` and `no`, or `true` and `false`, in either order. Type the field `ft-boolean`, with no `$defs` entry and no `enum`: the `yes` or `true` class is true, the other false. Its instructions end with each class that has a description, in `Ordinal` order, written `true: <CLASS_DESCRIPTION>` for the `yes` or `true` class and `false: <CLASS_DESCRIPTION>` for the other, joined by `; `, then `.`. No class has one: no list. Any other two classes (`Approved` and `Rejected`, `Y` and `N`), or a third class, keep a Choice. Report it.
5. More than 128 classes: type the field `ft-inferred-text`, add no `$defs` entry, and end its instructions with `Use one of these values: `, then every class in `Ordinal` order, as `<CLASS>`, or `<CLASS>: <CLASS_DESCRIPTION>` when it has one, joined by `; `, then `.`. Report it.
6. A key already in `$defs` (a built-in type or another Choice): append `-2`, `-3`, and so on. Report it.

### Names

| Item | Rule |
|---|---|
| Field name | `DisplayName`, trimmed; empty or `null`: the DU `Name`. Never reworded, except as Table column says. |
| Table column | An `items` field whose name starts with `Items - `, compared without case, with text after it: drop that prefix and trim, rewording nothing else (`Items - Descriptions` → `Descriptions`); the `<DOC_TYPE> > Items` group already says it. When two columns of the type would then have the same name, those columns keep their full names. A `headers` field, multi-valued or not, keeps its name. Applied before Invalid name and Same name twice; the column's instructions are written from the shortened name. Report it. |
| Group name | The document type's `Name`, trimmed. |
| Invalid name | A name starts with a letter or digit and holds no ` > `; a field name and a whole group key (` > ` included) are at most 128 characters ([Names](extract-document-taxonomy.md#names)). Fix by rule, in this order: strip leading characters that are not letters or digits; replace ` > ` with ` - `; add any suffix the next row asks for; then cut the end of the name, before its suffix (in a nested key, of its last part), until the whole key fits. Report each fix. |
| Same name twice | Two fields in one group, or two groups, with one key: append ` (<DU_NAME>)` to each. A multi-valued field named `Items`, in a type with `items` fields, would give the table group's key: its group and field take ` (<DU_NAME>)`, and the table group keeps `<DOC_TYPE> > Items`. Report it. |

### Instructions

Each field's `description` is one short sentence you write from the field name and the document type (`The order number on the shipping notice.`), then the sentences from [Field types](#field-types) in this order: type, `MultiLine`, `DmyParsing`, `PostProcessing` ([Post-processing](#post-processing)), class list. DU modern has no field instructions, so add nothing else: no formats, values or examples the definition does not give. The report says these sentences were written by you.

Every `description` and the `prompt` stay within 4096 characters ([Instructions](extract-document-taxonomy.md#instructions)). A class list that passes it: drop the class descriptions (the `enum`, or the value list, keeps every value) and report it. A `Use one of these values:` list that still passes it without descriptions: stop and ask; headless, stop and report it.

### Field count

A group holds at most 25 fields, the ceiling [Size](extract-document-taxonomy.md#size) gives. When the document-type group would hold more, it keeps its classification fields and the first regular fields in `Ordinal` order, up to 25; the rest go, 25 at a time in `Ordinal` order, to top-level groups `<DOC_TYPE> (2)`, `<DOC_TYPE> (3)`, and so on, each `"type": ["object", "null"]` with description `More fields of <DOC_TYPE>.` A repeating group is never split: an `Items` group of more than 25 columns stays whole and is reported.

### Names in the flow

| Item | Rule |
|---|---|
| File input | One input for every node: `document`, `{ type: types.file, description: 'The document to extract from.' }`, read as `input('document')`. A target flow that already declares a `types.file` input: read that one. |
| Step id | `extract`, then `<DOC_TYPE>` in PascalCase: split it on every character that is not an ASCII letter or digit, capitalize the first letter of each part, join (`water bill` → `extractWaterBill`). Nothing left: `extractDocumentType<N>`, `<N>` being the type's position in the definition. An id already taken: append `2`, `3`. |
| Step label | `Extract <DOC_TYPE>`. |
| Flow output | The step id without `extract`, first letter lowercased (`waterBill`); one that starts with a digit takes the prefix `document` (`document1099Form`); one already taken: append `2`, `3`. `{ type: types.object, description: 'The <DOC_TYPE> fields.' }`, returned as `out('<STEP_ID>', 'result.output')`. Every step id and output name then matches `^[A-Za-z_][A-Za-z0-9_]*$`, as a `$vars` expression needs. |

### Example

A `shipping notice` type described as `Notice sent with each delivery.`, in a project with no description. Headers: `order-no` "Order Number" (`id-no`, `first_span`), `ship-date` "Ship Date" (`date`, `mdy`, `first_span`), `consignee` "Consignee" (`string`, `first_span`), `gross-weight` "Gross Weight" (`number`, `largest_value`), `packages` "Package Count" (`number`, `highest_confidence`), `tracking` "Tracking Numbers" (`string`, `MultiValued: true`). Items: `sku` "Items - Item Code" (`string`), `qty` "Quantity" (`number`). Classification: `carrier` "Carrier", classes `Road` ("Truck or van"), `Rail` (no description), `Air` ("Air freight"); `hazmat` "Hazardous", classes `Yes` ("Dangerous goods declared"), `No` (no description). Step `extractShippingNotice`, labelled `Extract shipping notice`, returned as output `shippingNotice`. Three of the five counted fields carry `first_span`: the `prompt` says it once, with `or a true/false field` because Hazardous is a Yes/No pair, Gross Weight keeps its own sentence, and Package Count gets the "fits this field best" one. `Items - Item Code` becomes `Item Code`. Its `schema`, without the six built-in `$defs` entries it must still carry ([Field types](extract-document-taxonomy.md#field-types)):

```json
{
  "prompt": "Extract the fields below from shipping notice. Notice sent with each delivery. For a field with one value per document, other than a choice from a list or a true/false field: if the value appears more than once, take the first one, unless the field says otherwise.",
  "outputSchema": {
    "type": "object",
    "additionalProperties": false,
    "required": ["shipping notice", "shipping notice > Tracking Numbers", "shipping notice > Items"],
    "properties": {
      "shipping notice": {
        "type": ["object", "null"],
        "description": "Notice sent with each delivery.",
        "additionalProperties": false,
        "required": ["Order Number", "Ship Date", "Consignee", "Gross Weight", "Package Count", "Carrier", "Hazardous"],
        "properties": {
          "Order Number": { "$ref": "#/$defs/ft-exact-text", "description": "The order number on the shipping notice. An identifier." },
          "Ship Date": { "$ref": "#/$defs/ft-date", "description": "The date the order was shipped. Dates are written month-day-year." },
          "Consignee": { "$ref": "#/$defs/ft-exact-text", "description": "The consignee named on the shipping notice." },
          "Gross Weight": { "$ref": "#/$defs/ft-number", "description": "The gross weight on the shipping notice. If several values qualify, take the largest one." },
          "Package Count": { "$ref": "#/$defs/ft-number", "description": "The number of packages on the shipping notice. If the value appears more than once, take the one that fits this field best." },
          "Carrier": { "$ref": "#/$defs/ft-carrier", "description": "The carrier that moves the order. Road: Truck or van; Air: Air freight." },
          "Hazardous": { "$ref": "#/$defs/ft-boolean", "description": "Whether the shipment holds hazardous goods. true: Dangerous goods declared." }
        }
      },
      "shipping notice > Tracking Numbers": {
        "type": "array",
        "description": "One entry per value of Tracking Numbers.",
        "items": { "type": "object", "additionalProperties": false, "required": ["Tracking Numbers"], "properties": {
          "Tracking Numbers": { "$ref": "#/$defs/ft-exact-text", "description": "A tracking number on the shipping notice." }
        } }
      },
      "shipping notice > Items": {
        "type": "array",
        "description": "One entry per row of the shipping notice table.",
        "items": { "type": "object", "additionalProperties": false, "required": ["Item Code", "Quantity"], "properties": {
          "Item Code": { "$ref": "#/$defs/ft-exact-text", "description": "The item code of the row." },
          "Quantity": { "$ref": "#/$defs/ft-number", "description": "The quantity of the row." }
        } }
      }
    },
    "$defs": {
      "ft-carrier": { "title": "Carrier", "type": ["string", "null"], "enum": ["Road", "Rail", "Air", null] }
    }
  }
}
```

## What is not migrated

Name each of these in the report.

| DU modern item | Why |
|---|---|
| Trained models, labelled documents | The node does not train. Extraction quality must be checked again on sample documents. |
| Fields whose `Section` is neither `headers` nor `items` | The service's `special_fields` section has no counterpart in the taxonomy. List each field. |
| `Status`, `LanguagesCount`, `LayoutsCount` | Design-time state; the counts feed only DU's recommended-dataset-size calculator. Nothing at run time reads them. |
| `Scoring` (and the labelling colors and hotkeys, which the CLI does not return) | A training metric and labelling settings. |
| `BaseModelId`, `BaseModelVersion` | The pre-trained model the type started from; no equivalent. Report the values. |
| OCR method | The node has a language setting, changed in Studio Web. Tell the user to check it. |
| Field and document type ids | New ids are minted; the field map pairs each DU `Name` with its new field. |
| Business rules | The commands do not read them. |
| Project classifier, document splitting | Not built. With several nodes, every document passes through every node until a Document classify step routes it. |

## Stop conditions

| Answer | Action |
|---|---|
| The request names no project | Run `list`. One project: use it. Several: ask which, listing the names; headless, stop and report the names. None: stop. |
| `ErrorCode: invalid_argument`, "is not a DU modern project" or "No DU modern project is named" | Stop. The project is DU classic or IXP; the message names the type (the built-in `Predefined` project is Classic). This guide reads DU modern projects only. |
| `ErrorCode: invalid_argument`, "are named" | Several projects, or document types, share the name: run again with one of the ids the message lists, after asking which one when a user can answer. |
| `ErrorCode: not_found` | Pick from the names you have: the `list` answer for a project, `get`'s `DocumentTypes` for a document type. Exactly one matches the user's wording: use it. Otherwise ask with the names; headless, stop and report them. |
| `ErrorCode: not_supported` | Stop. The tenant you are signed in to does not serve the DU API these commands read: the project lives on another tenant. Do not change the sign-in yourself ([Another tenant](#another-tenant)). |
| `unknown command 'du'` | Stop and tell the user this `uip` does not have the DU project commands; on a desktop, a newer `uip` has them. |
<!--skill-flavor:du-modern-tool-install:start-->
| `automatic tool installation is disabled` | `uip` installs the DU tool on first use, and the user turned that off. Show the `Message` and ask before running `uip tools install @uipath/du-tool --output json`, then run the command again; headless, stop and report the message. |
<!--skill-flavor:du-modern-tool-install:end-->
| The project has no document types | Stop and report it. |
| A document type has no `headers`, `items` or classification fields | Skip that type and report it. |
| `extraction check`: `FeatureDisabled`, `ModelUnavailable` or `ServiceUnavailable` | Stop the migration and report the status and `Data.Reason`. Write no flow and add no node, no `mock()` and no published IXP model in its place. |
| `extraction check`: `Unknown`, a non-zero exit or an expired login | It settles nothing: report it and ask whether to go on; headless, go on and report that the check settled nothing. |

### Another tenant

<!--skill-flavor:du-modern-another-tenant:start-->
Tell the user to sign in to the tenant that holds the project, `uip login tenant set <TENANT_NAME>` (or `uip login` for another organization), and ask again.
<!--skill-flavor:du-modern-another-tenant:end-->

## Target flow

<!--skill-flavor:du-modern-target-flow:start-->
- **The user names an existing flow:** build in it; decompile it and merge ([SKILL.md, Editing an existing flow](../SKILL.md#editing-an-existing-flow)).
- **The user names a new flow:** create it with that name.
- **Otherwise,** also when the user asks for a new flow without naming it: create a new flow named after the project.

A new flow's name is normalized as [SKILL.md, Project layout](../SKILL.md#project-layout) says. It goes in the solution the user names, new or existing; otherwise in a new solution named by the two rules below. Do not ask which solution, also when the working directory holds others: for a migration, this replaces the solution choice of [SKILL.md, Project layout](../SKILL.md#project-layout) and [author.md](author.md#critical-rules) rule 10.

- **Folder name:** the project's `Name` without any `.` or any of `\ / : * ? " < > |`, trimmed of spaces (`uip solution init` reads the text after a dot as the manifest's extension); when nothing is left, `DU migration`.
- **Free name:** when a folder of that name exists where `uip solution init` runs, add ` 2`, ` 3`, and so on: the first free one.

Report a name these rules changed under Changed by rule. The existing flow's solution, or an existing solution the user names, was not created by this run: upload it only under the consent rule of [Upload the built flow](final-report-template.md#upload-the-built-flow).
<!--skill-flavor:du-modern-target-flow:end-->

## Steps

1. **Find the project.** Run `list`, then `get "<PROJECT>"` with the name or id the user gave ([Read the project](#read-the-project)). Apply [Stop conditions](#stop-conditions).
2. **Check the node is available,** before any conversion work: `uip maestro flow extraction check --output json`. Apply [Stop conditions](#stop-conditions).
3. **Read the definition** with `get-taxonomy` ([Read the project](#read-the-project)) and read it whole.
4. **Choose document types.** One type: migrate it, with nothing to ask or list. Several: ask which to migrate, list them all, and suggest starting with one; headless, migrate every type and list that choice under Open questions as **[REQUIRED]**. Make the `ft-monetary-quantity` offer ([Field types](#field-types)) in the same question, or on its own for one type, when a field qualifies; headless, keep `ft-number`.
5. **Convert** each chosen type by [Conversion rules](#conversion-rules) into a complete `schema`: `prompt`, every group, and `$defs` with the six built-in types plus each Choice ([The document](extract-document-taxonomy.md#the-document)).
6. **Write the nodes** in the [target flow](#target-flow) through [The loop](extract-document-node.md#the-loop), steps 2 to 7 (its step 1, the tenant check, is step 2 here): the input, steps and outputs of [Names in the flow](#names-in-the-flow); one `dynamicExtract()` step per type, chained one after another; each node's result returned as its own flow output ([Returning the result](extract-document-node.md#returning-the-result)). `check`, then `compile` or `merge`, then `validate` must return `Valid`.
<!--skill-flavor:du-modern-upload-step:start-->
7. **Upload** once `validate` returns `Valid`: run the [refresh](operate.md#refresh-solution-resources-first), then `uip solution upload "<SolutionDir>" --output json` ([Publish](operate.md#publish)), and keep `Data.DesignerUrl`. A solution this run did not create waits for consent ([Target flow](#target-flow)). When the refresh or the upload fails, report the migration all the same ([Final report](#final-report)).
<!--skill-flavor:du-modern-upload-step:end-->
   Never publish, deploy, debug or run the flow for a migration: each needs its own request.
8. **Report** as [Final report](#final-report) says.

## Final report

End with [author.md](author.md#completion-output)'s completion output, in its order, with the block below right after its item 2, **What was built**. Its item 6, **Open questions**, also lists each choice you made because the request left it open and nobody could answer: every document type migrated, when the project has several (**[REQUIRED]**); the flow name and the `ft-monetary-quantity` offer (**[OPTIONAL]**). What a rule in this guide settles is not an open question. Report each node's processor as [The loop](extract-document-node.md#the-loop), step 8, says. Drop the lines marked as conditional when they do not apply.

```markdown
DU modern migration of <PROJECT_NAME>: <N> of <T> document types migrated.
<!--skill-flavor:du-modern-report-link:start-->
<DESIGNER_URL>                                                          <- after an upload, bare, on its own line
Not uploaded to Studio Web: <WHY>. Local flow: <FLOW_PATH>              <- in its place when no upload succeeded
<!--skill-flavor:du-modern-report-link:end-->
The taxonomy follows the project's current design-time definition, which can differ from its last published version if the project was edited since.

<DOC_TYPE> → `<STEP_ID>`, output `<OUTPUT_NAME>`, <F> fields:       <- one line and one table per migrated type
| DU field (`Name`) | DU type | New field | Group | Field type | Sentences added |
|---|---|---|---|---|---|
| <DU_NAME> | <DU_TYPE> | <FIELD_NAME> | <GROUP_KEY> | <REF_KEY> | <SENTENCES> |

Every field instruction was written by the agent: DU modern has none.
Post-processing written once, in the <DOC_TYPE> overall instructions: `<SHARED_VALUE>`, carried by <S> of <C> counted fields; own rule instead: <each counted field that does not carry it, or "none">.   <- one line per type with a shared value

Changed by rule:                                                        <- "Changed by rule: none." when no line below applies
<!--skill-flavor:du-modern-report-name:start-->
- <PROJECT_NAME> as a folder name: `<FOLDER_NAME>`; new solution `<SOLUTION_NAME>`.   <- only when a Target flow name rule changed a name; the solution part only for a new solution
<!--skill-flavor:du-modern-report-name:end-->
- <FIELD_NAME> (<DOC_TYPE>): classes <TRUE_CLASS> and <FALSE_CLASS> became a Boolean, <TRUE_CLASS> true and <FALSE_CLASS> false.   <- one line per Yes/No pair
- Table columns (<DOC_TYPE>) without the DU `Items - ` prefix: <OLD_NAME> → <NEW_NAME>; <OLD_NAME> → <NEW_NAME>.   <- one line per type, when a column was shortened
- <each name fix, duplicate suffix, Choice key suffix, continuation group, table over 25 columns, Choice over 128 classes, dropped class descriptions, post-processing value not shared because the `prompt` would pass 4096 characters>.   <- one line each

Not migrated:
- Trained models and labelled documents: the node does not train.
- Status, languages and layouts counts, scoring: DU-only settings.
- `<DU_NAME>` (<SECTION>), for each field outside headers and items.   <- only when there are any
- Multi-line setting on <FIELD_LIST>: it applies to `string` fields only.   <- only when a field of another type has it
- Base model <BASE_MODEL_ID> <BASE_MODEL_VERSION>: no equivalent.      <- only when the id is not null; the id alone when the version is null
- Document types not chosen: <DOC_TYPE_LIST>.                           <- only when some were left out
- Document types skipped, no fields to migrate: <DOC_TYPE_LIST>.        <- only when some were skipped
- Project classifier, document splitting, business rules.

Still to do:
- Run each node on sample documents and compare with the DU modern results: the mapping does not prove extraction quality.
- Check each node's language setting in Studio Web: the OCR method was not migrated.
- Check the `<DOC_TYPE> > Items` rows on sample documents, especially rows that wrap onto several lines, subtotal rows and tables that continue on the next page: DU modern learned what a row is from labelled documents, while the node knows only that group's description. If rows split or merge differently, describe one row in that description.   <- only when a migrated type has `items` fields
- Every document passes through every node: add a Document classify step to route documents by type.   <- only with several nodes
- Update whatever reads <FIELD_LIST>: the node returns `true` or `false` where DU modern returned the class name.   <- only when a Yes/No pair became `ft-boolean`
```

`<F>` counts the rows, which follow the taxonomy's order: regular fields, classification fields, multi-valued fields, then `items` columns. `<DU_TYPE>` is the field's `Type`, plus `, multi-valued` or `, items` when it applies; a classification field's is `classification, <K> classes`. `<SENTENCES>` names the sentences added (type, multi-line, date order, post-processing, class list) or says `none`.
<!--skill-flavor:du-modern-report-upload:start-->

`<DESIGNER_URL>` is the upload's `Data.DesignerUrl`, never a link you build: a successful upload without one gives `Uploaded to Studio Web as solution <SOLUTION_ID>.` in its place. `<WHY>` is one of: `the upload failed: <MESSAGE>; nothing reached Studio Web`, with the failed refresh's or upload's `Message`; `the solution existed before this run, so the upload waits for your yes`; `validate did not return Valid`. The request named the next step, the upload ([When it applies](#when-it-applies)), so [author.md](author.md#completion-output)'s item 7, **What's next**, asks nothing: **Still to do** lists the rest.
<!--skill-flavor:du-modern-report-upload:end-->

When the migration stops before a flow is written, send only this form. `<PROJECT>` is the project as the user named it, or `(none named)`.

```markdown
DU modern migration of <PROJECT>: stopped at step <STEP_NUMBER>, <STEP_NAME>.
Cause: `<COMMAND>` answered <ERROR_CODE_OR_STATUS>: "<INSTRUCTIONS_OR_REASON>".
Choices: <NAMES_TO_CHOOSE_FROM>.        <- only when the stop lists names
No flow was written.
Next: <WHAT_THE_USER_DOES>.
```

## Anti-patterns

- Creating an IXP project, or a published-model node, for a migration request, including when `extraction check` fails.
- Asking for sample documents, or reading them to choose types, before converting.
- Typing DU text as `ft-inferred-text`, or a DU number as `ft-monetary-quantity` without the user's yes.
- "Improving" a display name, or adding, removing or renaming a class, beyond the [Names](#names) and [Classification fields](#classification-fields) rules, including from what sample documents show.
- A multi-valued `headers` field as a plain field, or `items` columns in the document-type group.
- A Choice `enum` without its closing `null`.
- A Choice for a Yes/No pair, `ft-boolean` for any other classes, or a `$defs` entry for an `ft-boolean` field.
- A table column that keeps the DU `Items - ` prefix when its shortened name clashes with no other column.
- Repeating the shared post-processing rule on the counted fields that carry it, writing one in the `prompt` when no value is shared, or giving a classification field a post-processing sentence.
- Copying `Scoring`, `LanguagesCount`, `LayoutsCount` or a base model into the taxonomy.
- Hand-writing a group id, field id or `processorKey`.
- Adding a Document classify step, or routing, that the user did not ask for.
<!--skill-flavor:du-modern-upload-anti-patterns:start-->
- Stopping at the local files, or asking before the upload, when this run created the solution.
- Uploading a solution this run did not create without the user's yes.
<!--skill-flavor:du-modern-upload-anti-patterns:end-->
- Publishing, deploying, debugging or running the migrated flow unasked.
