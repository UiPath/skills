# DU modern migration

*Commands: `uip ixp modern-projects list`, `get` and `get-taxonomy` (read-only), `uip maestro flow extraction check`, then the Extract document loop ([extract-document-node.md](extract-document-node.md#the-loop)).*

Rebuild what a Document Understanding (DU) modern project extracts as Extract document nodes (`dynamicExtract()`), one per document type. A DU modern project holds document types with trained extractors; the Extract document node trains nothing: a model reads each document against the node's inline taxonomy. The CLI reads the project, this guide converts its fields by fixed rules, [extract-document-node.md](extract-document-node.md) adds and wires the node, and [extract-document-taxonomy.md](extract-document-taxonomy.md) owns the taxonomy format and its limits.

## When it applies

A request to migrate, convert or move a DU modern project, or some of its document types, to IXP, IXP converged, a flow or the Extract document node. That request names the node ([which extraction node](extract-document-node.md#which-extraction-node-the-user-wants)): build no IXP project and no published-model node for it.

A DU classic or IXP project is not migrated here: `get` refuses it ([Stop conditions](#stop-conditions)).

## Rules

1. **Read only.** The `modern-projects` commands change nothing; never change the DU project another way.
2. **Convert by the tables below, nothing else.** Never reword a display name, never add, remove or rename a class, never invent a format, value or example.
3. **One Extract document node per document type,** every node reading the same file input. Build no classifier and no routing.
4. **Write no ids.** Compile mints every group and field id ([What compile and merge do for you](extract-document-taxonomy.md#what-compile-and-merge-do-for-you)).
5. **Keep every DU value.** A property the taxonomy has no slot for becomes a sentence in the field's instructions or a line in the report, never nothing.
6. **Report with [the template](#final-report)**, also when stopping.

## Read the project

```bash
uip ixp modern-projects list --output json
uip ixp modern-projects get "<PROJECT>" --output json
```

The commands read the project's current design-time definition, not a published version or tag: edits made since the last publish are included. `<PROJECT>` is a name or an id; a name matches exactly first, then in any case. `list` returns `Data: [{ Id, Name, Description, CreatedOn }]`, DU modern projects only (`--limit`, default 50, and `--offset` page it). `get` returns `Data: { Id, Name, Description, CreatedOn, DocumentTypes: [{ Id, Name, Description, Status, BaseModelId, BaseModelVersion, LanguagesCount, LayoutsCount }] }`.

<!--skill-flavor:du-modern-definition-file:start-->
```bash
uip ixp modern-projects get-taxonomy "<PROJECT>" --output-file "<DEFINITION_FILE>" --output json
```

`<DEFINITION_FILE>` is a path outside every solution folder, such as `du-modern/<PROJECT_NAME>.json` in the working directory, so pack and upload never carry it. The command writes the definition there (`.json` is added to a path without an extension) and prints `Data: { Project, Path }`; read the file at `Data.Path`.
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

### Structure

| DU modern | Extract document taxonomy |
|---|---|
| Project | No taxonomy object. Its `Name` and `Description` go to the `prompt` and the report. |
| Document type | One Extract document node, labelled `Extract <DocType>`, and in its taxonomy one top-level group keyed by the type's `Name`, `"type": ["object", "null"]`. |
| Document type `Description` | That group's `description`. Empty: `The <DocType> fields, found once per document.` |
| `headers` field, `MultiValued: false` | Field in the document-type group. |
| `headers` field, `MultiValued: true` | Repeating group `<DocType> > <FieldName>` (`"type": "array"`, description `One entry per value of <FieldName>.`) holding one field of the same name. |
| `items` fields | One repeating group `<DocType> > Items` (`"type": "array"`, description `One entry per row of the <DocType> table.`), one field per column. No `items` fields: no group. |
| Field of any other `Section` (`special_fields`) | Not migrated. The report lists it. |
| Classification field | Field in the document-type group, after the regular fields, typed by its own Choice ([Classification fields](#classification-fields)). |
| Field order | `Ordinal` order, as the definition lists them. Groups: the document-type group, its continuation groups ([Field count](#field-count)), the multi-valued groups, then `Items`. |
| Overall instructions | `prompt`: `Extract the fields below from <DocType>.`, then the project `Description` and the type `Description`, each when not empty. |

`<DocType>` is the group name and `<FieldName>` the field name, both after [Names](#names).

### Field types

| DU `Type` | Field type (`$ref`) | Sentence added to the instructions |
|---|---|---|
| `string` | `ft-exact-text` | none |
| `number` | `ft-number` | none |
| `date` | `ft-date` | none |
| `phone` | `ft-exact-text` | `A phone number, as printed.` |
| `id-no` | `ft-exact-text` | `An identifier. Keep every character as printed.` |
| classification field | its Choice | [Classification fields](#classification-fields) |

| DU property | Value | Sentence added to the instructions |
|---|---|---|
| `MultiLine` (`string`) | `true` | `The value can span several lines.` |
| `DmyParsing` (`date`) | `dmy` | `Dates are written day-month-year.` |
| `DmyParsing` (`date`) | `mdy` | `Dates are written month-day-year.` |
| `DmyParsing` | `auto`, `null` | none |
| `PostProcessing` | `first_span` | `If the value appears more than once, take the first one.` |
| `PostProcessing` | `longest_value` | `If the value appears more than once, take the longest one.` |
| `PostProcessing` | `largest_value` | `If several values qualify, take the largest one.` |
| `PostProcessing` | `highest_confidence`, `null` | none |

Two fixed choices:

- **Text is `ft-exact-text`, never `ft-inferred-text`.** A DU modern extractor returns the text printed on the page.
- **`number` stays `ft-number`, amounts included.** DU numbers carry no currency, and `ft-monetary-quantity` changes the value's format (`12.11 USD`). Offer `ft-monetary-quantity` for amount fields; switch only when the user agrees.

### Classification fields

1. One `$defs` entry per classification field: key `ft-<slug>`, where `<slug>` is the DU `Name` lowercased with every character other than a letter, digit, `.`, `_` or `-` replaced by `-`; `title` is the field name; `"type": ["string", "null"]`.
2. `enum` is the class `Name`s in `Ordinal` order, then `null`.
3. Class descriptions have no slot in the `enum`. The field's instructions end with every class that has one, in `Ordinal` order, as `<Class>: <Description>` joined by `; `, then `.`. No class has one: no list.
4. More than 128 classes: type the field `ft-inferred-text`, add no `$defs` entry, and end its instructions with `Use one of these values: ` and every class, as `<Class>` or `<Class>: <Description>`, joined by `; `. Report it.
5. A key already in `$defs` (a built-in type or another Choice): append `-2`, `-3`, and so on. Report it.

### Names

| Item | Rule |
|---|---|
| Field name | `DisplayName`, trimmed; empty or `null`: the DU `Name`. Never reworded. |
| Group name | The document type's `Name`, trimmed. |
| Invalid name | A name starts with a letter or digit and holds no ` > `; a field name and a whole group key (` > ` included) are at most 128 characters ([Names](extract-document-taxonomy.md#names)). Fix by rule: strip leading characters that are not letters or digits, replace ` > ` with ` - `, then cut the end of the name (in a nested key, its last part) until the whole key fits. Report each fix. |
| Same name twice | Two fields in one group, or two groups, with one name: append ` (<Name>)`, the DU `Name`, to each. Report it. |

### Instructions

Each field's `description` is one short sentence you write from the field name and the document type (`The order number on the shipping notice.`), then the sentences from [Field types](#field-types) in this order: type, `MultiLine`, `DmyParsing`, `PostProcessing`, class list. DU modern has no field instructions, so add nothing else: no formats, values or examples the definition does not give. The report says these sentences were written by you.

Every `description` and the `prompt` stay within 4096 characters ([Instructions](extract-document-taxonomy.md#instructions)). A class list that passes it: drop the class descriptions (the `enum` keeps the values) and report it. A `Use one of these values:` list that passes it on its own: stop and ask.

### Field count

A group holds at most 25 fields, the ceiling [Size](extract-document-taxonomy.md#size) gives. When the document-type group would hold more, it keeps its classification fields and the first regular fields in `Ordinal` order, up to 25; the rest go, 25 at a time in `Ordinal` order, to top-level groups `<DocType> (2)`, `<DocType> (3)`, and so on, each `"type": ["object", "null"]` with description `More fields of <DocType>.` A repeating group is never split: an `Items` group of more than 25 columns stays whole and is reported.

### Example

A `shipping notice` type described as `Notice sent with each delivery.`, in a project with no description. Headers: `order-no` "Order Number" (`id-no`, `first_span`), `ship-date` "Ship Date" (`date`, `mdy`), `tracking` "Tracking Numbers" (`string`, `MultiValued: true`). Items: `sku` "Item Code" (`string`), `qty` "Quantity" (`number`). Classification: `carrier` "Carrier", classes `Road` ("Truck or van"), `Rail` (no description), `Air` ("Air freight"). The step's `schema`, without the six built-in `$defs` entries it must still carry ([Field types](extract-document-taxonomy.md#field-types)):

```json
{
  "prompt": "Extract the fields below from shipping notice. Notice sent with each delivery.",
  "outputSchema": {
    "type": "object",
    "properties": {
      "shipping notice": {
        "type": ["object", "null"],
        "description": "Notice sent with each delivery.",
        "properties": {
          "Order Number": { "$ref": "#/$defs/ft-exact-text", "description": "The order number on the shipping notice. An identifier. Keep every character as printed. If the value appears more than once, take the first one." },
          "Ship Date": { "$ref": "#/$defs/ft-date", "description": "The date the order was shipped. Dates are written month-day-year." },
          "Carrier": { "$ref": "#/$defs/ft-carrier", "description": "The carrier that moves the order. Road: Truck or van; Air: Air freight." }
        }
      },
      "shipping notice > Tracking Numbers": {
        "type": "array",
        "description": "One entry per value of Tracking Numbers.",
        "items": { "type": "object", "properties": {
          "Tracking Numbers": { "$ref": "#/$defs/ft-exact-text", "description": "A tracking number on the shipping notice." }
        } }
      },
      "shipping notice > Items": {
        "type": "array",
        "description": "One entry per row of the shipping notice table.",
        "items": { "type": "object", "properties": {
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
| `ErrorCode: invalid_argument`, "is not a DU modern project" | Stop. The project is DU classic or IXP (the message names the type); this guide reads DU modern projects only. |
| `ErrorCode: invalid_argument`, "are named" | Several projects, or document types, share the name: run again with one of the ids the message lists, after asking which one when a user can answer. |
| `ErrorCode: not_found` | Pick from the names you have: the `list` answer for a project, `get`'s `DocumentTypes` for a document type. Exactly one matches the user's wording: use it. Otherwise ask with the names; headless, stop and report them. |
| `ErrorCode: not_supported` | Stop. The tenant you are signed in to has no DU modern projects service: the project lives on another tenant. Do not change the sign-in yourself ([Another tenant](#another-tenant)). |
| `uip` does not know `modern-projects` | Stop: the migration needs a newer `uip`. Tell the user. |
| The project has no document types | Stop and report it. |
| A document type has no `headers`, `items` or classification fields | Skip that type and report it. |
| `extraction check` other than `Available` | Follow [Check the tenant can run it](extract-document-node.md#check-the-tenant-can-run-it): a settled failure adds no node and no `mock()` in its place. |

### Another tenant

<!--skill-flavor:du-modern-another-tenant:start-->
Tell the user to sign in to the tenant that holds the project, `uip login tenant set <TENANT_NAME>` (or `uip login` for another organization), and ask again.
<!--skill-flavor:du-modern-another-tenant:end-->

## Target flow

<!--skill-flavor:du-modern-target-flow:start-->
Build in the flow the user names: decompile it and merge ([SKILL.md, Editing an existing flow](../SKILL.md#editing-an-existing-flow)). Otherwise build a new flow named after the project, in the solution [SKILL.md, Project layout](../SKILL.md#project-layout) chooses or creates.
<!--skill-flavor:du-modern-target-flow:end-->

## Steps

1. **Find the project.** Run `list`, then `get "<PROJECT>"` with the name or id the user gave ([Read the project](#read-the-project)). Apply [Stop conditions](#stop-conditions).
2. **Read the definition** with `get-taxonomy` ([Read the project](#read-the-project)) and read it whole.
3. **Choose document types.** One type: continue. Several: ask which to migrate, list them all, and suggest starting with one. Headless: migrate every type and list that choice under Open questions as **[REQUIRED]**.
4. **Convert** each chosen type by [Conversion rules](#conversion-rules) into a complete `schema`: `prompt`, every group, and `$defs` with the six built-in types plus each Choice ([The document](extract-document-taxonomy.md#the-document)).
5. **Check the node is available:** `uip maestro flow extraction check --output json` ([Check the tenant can run it](extract-document-node.md#check-the-tenant-can-run-it)).
6. **Write the nodes** in the [target flow](#target-flow) through [The loop](extract-document-node.md#the-loop), steps 2 to 7: one file input, declared once and read by every node; one `dynamicExtract()` step per type, chained one after another, each with its `schema` and label; each node's result returned as its own flow output ([Returning the result](extract-document-node.md#returning-the-result)). `check`, then `compile` or `merge`, then `validate` must return `Valid`.
7. **Report** with [the template](#final-report).

## Final report

End with this report, in place of [author.md](author.md#completion-output)'s completion output. Use these blocks only; drop the lines marked as conditional when they do not apply. Report each node's processor as [The loop](extract-document-node.md#the-loop), step 8, says.

```markdown
## DU modern migration: <PROJECT_NAME>
<N> of <T> document types migrated into <FLOW_PATH>. `uip maestro flow validate`: <Valid | the failure>. Processor: <each node's processor, as The loop's step 8 reports it>.
The taxonomy follows the project's current design-time definition, which can differ from its last published version if the project was edited since.

### <DOC_TYPE> → `<STEP_ID>` (<F> fields)                  <- one block per migrated type
| DU field (`Name`) | DU type | New field | Group | Field type | Sentences added |
|---|---|---|---|---|---|
| <Name> | <Type>[, multi-valued][, items][, <K> classes] | <field name> | <group key> | <$ref key> | <type, MultiLine, DmyParsing, PostProcessing, classes, or none> |

Every field instruction was written by the agent: DU modern has none.

### Changed by rule
- <each name fix, duplicate suffix, Choice key suffix, continuation group, table over 25 columns, Choice over 128 classes, dropped class descriptions>   <- "None." when empty

### Not migrated
- Trained models and labelled documents: the node does not train.
- Status, languages and layouts counts, scoring: DU-only settings.
- <each field whose section is neither headers nor items, as `<Name>` (<Section>)>.   <- only when there are any
- Base model <BaseModelId> <BaseModelVersion>: no equivalent.   <- only when not null
- <document types not chosen>.                             <- only when some were left out
- Project classifier, document splitting, business rules.

### Still to do
- Run each node on sample documents and compare with the DU modern results: the mapping does not prove extraction quality.
- Check each node's language setting in Studio Web: the OCR method was not migrated.
- Every document passes through every node: add a Document classify step to route documents by type.   <- only with several nodes
- Taking the flow live is your step.

Open questions: <each decision the request left open, marked [REQUIRED] or [OPTIONAL]>   <- only when there are any
```

## Anti-patterns

- Creating an IXP project, or a published-model node, for a migration request.
- Typing DU text as `ft-inferred-text`, or a DU number as `ft-monetary-quantity` without the user's yes.
- "Improving" a display name, or adding, removing or renaming a class, including from what sample documents show.
- A multi-valued `headers` field as a plain field, or `items` columns in the document-type group.
- A Choice `enum` without its closing `null`.
- Copying `Scoring`, `LanguagesCount`, `LayoutsCount` or a base model into the taxonomy.
- Hand-writing a group id, field id or `processorKey`.
- Adding a Document classify step, or routing, that the user did not ask for.
