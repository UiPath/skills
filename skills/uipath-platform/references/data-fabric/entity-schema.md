# Entity Schema Reference

## Creating an Entity

Before invoking `entities create`, or `entities update` to add, update, or remove fields, render the complete proposed schema—entity name, displayName, description, every field with normalized type and all extras—as a table or formatted JSON block and wait for explicit user approval. Do not run the CLI before approval (data-fabric.md Rule 14).

```bash
uip df entities create "MyEntity" \
  --body '{
    "displayName": "My Entity",
    "description": "Optional description",
    "fields": [
      {"name": "Title", "type": "STRING", "isRequired": true},
      {"name": "Score", "type": "DECIMAL", "decimalPrecision": 0},
      {"name": "Active", "type": "BOOLEAN"},
      {"name": "CreatedDate", "type": "DATE"}
    ]
  }' \
  --output json
```

`fields` is required and each entry requires `name`. Optional top-level keys: `displayName`, `description`, `isRbacEnabled`. Response: `{ Code: "EntityCreated", Data: { Id: "<entity-id>" } }`; save `Data.Id`. Alternatively pass `--file <path>` containing the same JSON structure.

## Supported Field Types

**Only use types from this table.** Pass only an exact, case-sensitive uppercase `EntityFieldDataType`:

| CLI type | SQL | Contract |
|---|---|---|
| `STRING` | NVARCHAR | Short text; `lengthLimit` ≤4000 |
| `MULTILINE_TEXT` | NVARCHAR(MAX) | Long text; `lengthLimit` ≤10000 |
| `MULTILINE_MAX` | NVARCHAR(MAX) | UTF-16-byte `lengthLimit` 1–131072 (default 128 KB ≈65,536 chars); no filter/sort; preview on list/query; see [MULTILINE_MAX fields](#multiline_max-fields) |
| `DECIMAL` | DECIMAL | All numbers; `decimalPrecision: 0` whole, `2` money |
| `BOOLEAN` | BIT | true/false |
| `DATE` | DATE | Date only |
| `DATETIME_WITH_TZ` | DATETIMEOFFSET | Date/time/timezone; only UI-compatible timestamp |
| `FILE` | UNIQUEIDENTIFIER | Attachment; no reference fields, server auto-wires; see [FILE Fields](#file-fields) |
| `CHOICE_SET_SINGLE` | INT | Requires `choiceSetId`; only valid `INT`-backed field |
| `CHOICE_SET_MULTIPLE` | NVARCHAR | Requires `choiceSetId` |
| `AUTO_NUMBER` | DECIMAL | Auto-incrementing number |
| `RELATIONSHIP` | UNIQUEIDENTIFIER | Requires `referenceEntityId` and `referenceFieldId`; see [Relationship Fields](#relationship-fields) |

### UI-broken types — do NOT use

CLI accepts these and `entities create` returns `Success`, but the UI cannot render/edit/filter them. Substitute in the Rule 14 preview and obtain approval, even when the user names one:

| Never emit | Substitute |
|---|---|
| `INTEGER` / `BIG_INTEGER` | `DECIMAL` with `decimalPrecision: 0` |
| `FLOAT` / `DOUBLE` | `DECIMAL` with required `decimalPrecision` |
| `UUID` | `RELATIONSHIP` if FK or `STRING` for an opaque id; ask |
| `DATETIME` (no TZ) | `DATETIME_WITH_TZ` |

### Normalizing user-facing type names

Silently case-fold only when the word matches a UI-compatible type (`boolean`→`BOOLEAN`, `decimal`→`DECIMAL`, `file`→`FILE`, `relationship`→`RELATIONSHIP`, etc.). Substitute and confirm UI-broken or ambiguous mappings:

| User phrasing | Ask |
|---|---|
| `text` / `long text` / `paragraph` / `document body` | `STRING` (≤4000), `MULTILINE_TEXT` (≤10000), or `MULTILINE_MAX` (up to ≈65,536 chars, no filter/sort—see [MULTILINE_MAX fields](#multiline_max-fields)); expected length? |
| `number` / `int` / `integer` / `float` / `double` | `DECIMAL`; decimal places? (`0` whole, `2` money) |
| `money` / `price` / `amount` | Default `DECIMAL` with `decimalPrecision: 2`; confirm |
| `timestamp` / `datetime` | Default `DATETIME_WITH_TZ`; confirm |
| `choice` / `enum` / `picklist` | `CHOICE_SET_SINGLE` or `CHOICE_SET_MULTIPLE`; one or many? |
| `tags` / `labels` | Default `CHOICE_SET_MULTIPLE`; confirm |
| `link to X` / `belongs to` / `foreign key` | `RELATIONSHIP`; [pick-or-create](#relationship-fields) target |
| `attachment` / `upload` / `document` | `FILE`; confirm |
| `uuid` / `guid` | `RELATIONSHIP` if FK, otherwise `STRING`; ask |

If `--body` fails with *"Cannot read properties of undefined (reading 'sqlTypeName')"*, re-emit the exact uppercase table value; the type was not a known enum, usually due to casing.

### MULTILINE_MAX fields

1. Never use `MULTILINE_MAX` in filter/sort predicates. Naming it in `queryFilters` or `sortOptions` returns 400: *"Field '<name>' is of type MULTILINE_MAX and cannot be used in filters."* or *"Sort field '<name>' is of type MULTILINE_MAX and cannot be used for sorting."* See [filter contract](filter-platform-contract.md#operator-support-by-field-type).
2. `records list` and `records query` return a value truncated to 10,000 characters with `...[Truncated]`, or a marker beginning `HasValue=true Length=N` (sometimes with a trailing hint). Encrypted fields return `HasValue=true Encrypted=true`. Only `records get <entity-id> <record-id>` returns the full value. Follow [records-query.md → MULTILINE_MAX fields](records-query.md#multiline_max-fields--preview-vs-full-content) for read/write-back.
3. If `entities create` or `addFields` returns a type-naming 400, surface it verbatim; do not retry or silently substitute `MULTILINE_TEXT` (Rule 18).

```bash
uip df entities create "Documents" \
  --body '{"fields":[{"name":"Title","type":"STRING","isRequired":true},{"name":"Body","type":"MULTILINE_MAX"}]}' \
  --output json
```

`lengthLimit` is optional: UTF-16 **byte** budget, 1–131072; omitted means 131072 (≈65,536 chars; 65,536 succeeds and 65,537 is rejected with *"value … is 131074 bytes, exceeds the 131072-byte limit"*).

## Field Definition Object

### Name Validation

Creating is stricter than reading. Both shapes start with a letter.

| | Creating | Already stored |
|---|---|---|
| Entity, choice set | `^[a-zA-Z][a-zA-Z0-9]{2,63}$` — **no underscore**, 3–64 | `^[a-zA-Z][a-zA-Z0-9_]{2,99}$` — underscore, up to 100 |
| Field | `^[a-zA-Z][a-zA-Z0-9]{2,63}$` | same shape — a field name never took an underscore |

3–64 is the rule the Data Fabric UI enforces. A stored name keeps the older one and reads, updates, packs and deploys unchanged; names are immutable after creation, so an entity created under the old rule can never be brought into the new one. Work with it as it is — never rename, never refuse.

A field name also cannot equal its entity name, ignoring case.

**Reserved words.** C#/VB keywords are refused for entity, field and choice-set names, case-insensitively; a choice **value** is checked against the same list case-sensitively, so `new` is refused where `New` is taken. Entity and field names are additionally refused against the 103 Apache Calcite SQL words, because a federated query emits them unquoted; choice sets are exempt, as they are on the server. Surface the actual validation error and ask for a domain-specific rename; do not maintain a speculative local keyword list.

| Name | Entity / field | Choice set | Choice value |
|---|---|---|---|
| `Status`, `Key`, `Type` | ok | ok | ok |
| `Order`, `Group`, `Row` | refused (SQL) | **ok** | ok |
| `Case`, `Date`, `Set`, `Select` | refused | refused (C#/VB) | ok |
| `new`, `internal`, `class` | refused | refused | refused |
| `New`, `Internal`, `Class` | refused | refused | **ok** — this validator is case-sensitive |

**Reserved field names** (case-insensitive): `Id`, `CreatedBy`, `CreateTime`, `UpdatedBy`, `UpdateTime`, `RecordOwner`

Within one create/add batch, field names and effective display names must each be unique ignoring case. An entity supports at most 10 `MULTILINE_MAX` fields.

### All Field Options

```json
{
  "name": "AccountNumber",
  "type": "STRING",
  "displayName": "Account Number",
  "description": "Customer bank account number",
  "isRequired": true,
  "isUnique": false,
  "isRbacEnabled": false,
  "isEncrypted": false,
  "defaultValue": "",
  "lengthLimit": 200
}
```

| Option | Type/default | Contract |
|---|---|---|
| `name` | string, required | 3–64 chars when new, starts with letter, letters/digits only |
| `type` | `EntityFieldDataType`, default `STRING` | See [Supported Field Types](#supported-field-types) |
| `displayName` | string, default name | Max 128 chars |
| `description` | string, default `""` | Max 512 chars |
| `isRequired` | boolean, default `false` | Required on insert |
| `isUnique` | boolean, default `false` | Unique across records; after creation it can be turned off, never on |
| `isRbacEnabled` | boolean, default `false` | Field RBAC |
| `isEncrypted` | boolean, default `false` | Encrypted at rest |
| `defaultValue` | string | Always a string representation |
| `lengthLimit`, `maxValue`, `minValue`, `decimalPrecision` | number, type-specific | See [Advanced Field Constraints](#advanced-field-constraints) |

### Round-trip: `get` shape into `create` / `update`

Paste a field from `entities get` into create `fields` or update `addFields`; the CLI normalizes read to write shape. Keep each object wholly one shape. Read-only keys (`Id`, `System`, `PrimaryKey`, …) are dropped.

| Read | Write |
|---|---|
| `Name` | `name` |
| `FieldDataType.Name` | `type` |
| `FieldDataType.{LengthLimit,MaxValue,MinValue,DecimalPrecision}` | `lengthLimit`/`maxValue`/`minValue`/`decimalPrecision` |
| `DisplayName`, `Description`, `DefaultValue` | `displayName`, `description`, `defaultValue` |
| `IsRequired`, `IsUnique`, `IsRbacEnabled`, `IsEncrypted`, `IsHiddenField` | `isRequired`, `isUnique`, `isRbacEnabled`, `isEncrypted`, `isHiddenField` |
| `ReferenceEntity.Id`, `ReferenceField.Id`, `ReferenceChoiceSet.Id` | `referenceEntityId`, `referenceFieldId`, `choiceSetId` |

### Advanced Field Constraints

Accepted on `entities create`, `addFields`, and `updateFields` in `entities update`; unsupported combinations error with *"Field '<name>' of type <TYPE> does not accept <option>"*. Require `minValue` ≤ `maxValue`.

| Constraint | Allowed type | Range |
|---|---|---|
| `lengthLimit` | `STRING`, `MULTILINE_TEXT`, `MULTILINE_MAX` | 1–4000, 1–10000, 1–131072 respectively; `MULTILINE_MAX` is UTF-16 bytes (≈2/char; 131072 ⇒65,536 chars) |
| `maxValue` / `minValue` | `DECIMAL` | ±9,007,199,254,740,991 |
| `decimalPrecision` | `DECIMAL` | 0–10; `0` whole, `2` money |

```bash
uip df entities create "Orders" \
  --body '{
    "fields": [
      {"name": "ProductName", "type": "STRING",  "lengthLimit": 500, "isRequired": true},
      {"name": "Price",       "type": "DECIMAL", "decimalPrecision": 4, "maxValue": 999999, "minValue": 0},
      {"name": "Quantity",    "type": "DECIMAL", "decimalPrecision": 0, "maxValue": 10000, "minValue": 1}
    ]
  }' \
  --output json
```

Change constraints with `updateFields`, using the field UUID from `entities get`; run:

```bash
uip df entities update <entity-id> \
  --body '{"updateFields":[{"id":"<field-id>","lengthLimit":1000}]}' \
  --output json
```

`entities get` echoes current values under `Fields[].FieldDataType.{LengthLimit,MaxValue,MinValue,DecimalPrecision}`; read them before authoring `updateFields`.

### Choice Set Fields

`CHOICE_SET_SINGLE` and `CHOICE_SET_MULTIPLE` require the UUID `choiceSetId` from `uip df choice-sets list`. If absent, ask the user, then author `choice-sets create` plus `choice-set-values create`; never fall back to `STRING`. Record values are integer `NumberId` (single) or an integer array (multiple) from `choice-sets list-values`. Filtering, including multiple `=` versus `contains`, is in [records-query.md](records-query.md#filtering-on-choice-set-fields); full workflow is in [`choice-sets.md`](choice-sets.md).

### Relationship Fields

```json
{ "name": "customerId", "type": "RELATIONSHIP", "referenceEntityId": "<target-entity-uuid>", "referenceFieldId": "<target-field-uuid>" }
```

- `referenceEntityId` is the target UUID from `entities list --native-only`; the target must exist and be native.
- `referenceFieldId` is the target **display field**, controlling pickers, lists, and UI rendering. Always ask which human-readable field to display (`Name`, `Email`, `Title`, etc.); list candidates from `entities get <target-entity-id>` (`Fields[].Name`/`DisplayName`) and use an `AskUserQuestion` dropdown if more than one fits. Never default to target `Id`. Auto Mode does not waive confirmation. Stored value is target record UUID `Id`; `referenceFieldId` is only a join/render hint.
- `referenceFolderKey` applies only to `RELATIONSHIP`; pass it whenever the target is folder-scoped, including same-folder targets; omit it for tenant-level targets. `CHOICE_SET_*` resolves scope from `choiceSetId`; `FILE` is auto-wired and takes no reference fields. See [Cross-folder references](#cross-folder-references).
- The field is on the child (many-side) and points to the parent (one-side); do not add a reverse parent field.
- Resolve a supplied email/label by running `records query` on the target before writing the target UUID.
- `FILE` fields take no reference fields; the server auto-wires them. See [FILE Fields](#file-fields).
- Phrases such as *"each order has a Customer"*, *"each report has a Supplier"*, and *"each issue belongs to a Project"* signal `RELATIONSHIP`; never substitute `STRING`/`UUID` (data-fabric.md Rule 12).
- If no target is named or it does not exist, follow data-fabric.md Rule 13: list candidates with `entities list --native-only`, ask, and create only with approval.

### Cross-folder references

`RELATIONSHIP` and `CHOICE_SET_*` require parent and target to share scope class (both tenant-level or both folder-scoped). Folder-to-folder across different folders is allowed; tenant/folder crossing is not. `FILE` is excluded because it binds to the platform-managed attachment entity.

- `RELATIONSHIP`: pass `referenceFolderKey` for every folder-scoped target, including same-folder; omission makes the server treat it as tenant-level and reject it.
- `CHOICE_SET_SINGLE` / `CHOICE_SET_MULTIPLE`: do not pass `referenceFolderKey`; the backend resolves it from `choiceSetId`, and passing it may be rejected.

| Parent | Target | Allowed | `referenceFolderKey` RELATIONSHIP | `referenceFolderKey` CHOICE_SET_* |
|---|---|---|---|---|
| Tenant | Tenant | ✅ | Omit | Omit |
| Folder A | Folder A | ✅ | `<folder-A-guid>` required | Omit |
| Folder A | Folder B | ✅ | `<folder-B-guid>` | Omit |
| Folder | Tenant user-authored entity / choice set | ❌ | n/a | n/a |
| Tenant | Folder | ❌ | n/a | n/a |

Before `entities create` / `addFields`, surface opposite tenant↔folder scope to the user; never silently use another type (Rule 18).

### FILE Fields

Never include a FILE key in `records insert` or `records update` payloads (data-fabric.md Rule 6). The platform silently strips UUID, path, filename, base64, or `null`, returns `Result: Success`, and changes nothing; `records update receipt:null` does not clear and `receipt:"<uuid>"` does not swap. Attach/replace with `files upload`, clear with `files delete`, and retrieve with `files download`. Seed a row by running `records insert` without the FILE column, then run `files upload <entity-id> <record-id> <field-name> --file <path>` using the returned `Id`. CSV `records import` also drops FILE columns (Rule 20).

A FILE field has no accepted reference fields: the server auto-wires tenant `EntityAttachment`; SDK-stripped `referenceEntityId`/`referenceFieldId` are not user choices. Do not ask for a display field; Rule 14's display-field dropdown applies only to `RELATIONSHIP`.

Write sequence: run `entities create` (FILE field, no refs), run `records insert` (no FILE column, Rule 6), then run `files upload <entity-id> <record-id> <field-name> --file <path>`. See [`file-attachments.md`](file-attachments.md).

## Deleting an Entity

Run:

```bash
uip df entities delete <entity-id> [--folder-key <…>] --yes --reason '<why>' --output json
```

This is irreversible and deletes the entity and all records. Before invoking:

1. Run `entities list --output json`; find entries with `Fields[].ReferenceEntity.Id == <entity-id>`. For each inbound FK, ask: *"Entity X has a `<field>` field pointing at this one — delete X, leave it (with dangling FKs), or stop?"*
2. Run `entities get <entity-id>`; for every `Fields[].ChoiceSetId`, ask: *"Choice set Y is used by this entity's `<field>`. Delete it too (it may be in use by other entities), leave it, or stop?"*

Apply only confirmed choices; never cascade silently. If the user is uncertain about any dependent, default to "leave it" rather than deleting.

## Deleting a Field

Run:

```bash
uip df entities update <entity-id> \
  [--folder-key <…>] \
  --body '{"removeFields":[{"name":"<exact-field-name>"}]}' \
  --yes --reason '<why>' \
  --output json
```

This is irreversible and drops the column and values. `removeFields` requires `{"name":"..."}`, not `{"id":"..."}` (the latter is for `updateFields`); mixing them returns *"Each field in removeFields must include a non-empty 'name' string"*. Before invoking, surface impact and run the cascade-ask (data-fabric.md Rule 11):

- **`CHOICE_SET_*`**: resolve `Fields[].ChoiceSetId` with `entities get <id>`; find other bindings via `entities list --output json` and matching `Fields[].ChoiceSetId`; ask an `AskUserQuestion` dropdown: `Delete only the field` · `Also delete choice set <Name> (<id>)` · `Stop`. For the second choice, run [`choice-sets.md` → Deleting a choice set](choice-sets.md#deleting-a-choice-set) with its dependent discovery.
- **`RELATIONSHIP`**: warn consumers may depend on it; resolve `Fields[].ReferenceEntity.Id`, find inbound references via `entities list --output json` → entries whose `Fields[].ReferenceEntity.Id == <id>`, and raise an `AskUserQuestion` dropdown: `Delete only the field` · `Also delete target entity <Name> (<id>)` · `Stop`. For the second choice, run the entity-delete flow (Rule 10) with dependent discovery.
- **`FILE`**: drop only the column; do not offer deletion of platform-managed FILE storage.
- **System fields** (`Id`, `CreatedBy`, …) cannot be removed.

Response: `{ Code: "EntityUpdated", Data: { Id, RemovedFields: ["<name>"], Reason } }`.

## Not Supported

| Operation | Action |
|---|---|
| Change a field data type | Type is fixed at creation and cannot change via `updateFields`. |
| Turn on `isUnique` for an existing field | `updateFields` with `isUnique: true` is refused by the CLI, because the platform ignores it. (`isUnique: false` works.) To enforce uniqueness while the entity has at most one record: confirm recreation, `removeFields` (drops the value; Rule 11), then `addFields` with `isUnique: true` in a second call. With more records, never remove the field: the platform refuses the new one (*"Cannot create unique constraint field when there are already data in entity!"*) after the old values are gone. Create a new entity with the unique field and copy the records. Verify with `entities get` as described in [Verify-after-update — never trust the Success response alone](#verify-after-update--never-trust-the-success-response-alone). |
| Reserved field/entity keyword | C#/VB keywords return `RESERVED_LANGUAGE_KEYWORDS`; entity and field names are also checked against the 103 Apache Calcite SQL words (`Order`, `Group`, `Case`, `Date`, `Row`, `Select`, …), while `Status`, `Key` and `Type` work. Surface the actual error and request a domain-specific rename. |
| Rename an entity | Entity `name` is fixed. `entities update` changes only `displayName`/`description`; top-level `name` is rejected. Create a new entity instead. |

Record writes against FILE fields (insert/update/import) are anti-patterns under data-fabric.md Rule 6 and [`records-query.md` → FILE fields](records-query.md#file-fields); this file covers schema only.

## Updating an Entity

Use `entities update` to add fields, update field metadata, or update entity properties. Add-field entries use the create shape.

```bash
uip df entities update <entity-id> \
  --body '{"addFields":[{"name":"Priority","type":"DECIMAL","decimalPrecision":0},{"name":"Tags","type":"STRING"}]}' \
  --output json

uip df entities update <entity-id> \
  --body '{"displayName":"Updated Name","description":"New description"}' \
  --output json

# Add fields and update metadata in one call
uip df entities update <entity-id> \
  --body '{
    "addFields": [{"name":"Region","type":"STRING"}],
    "displayName": "Regional Entity"
  }' \
  --output json
```

A metadata update (`description`, `isRbacEnabled`) must include the current `displayName`; read it from `entities get`. Field-only `addFields`/`updateFields`/`removeFields` calls do not.

### Updating Existing Field Metadata (`updateFields`)

Identify fields by UUID, not name. Run `entities get <entity-id> --output json`, take `Fields[].Id`, and emit lowercase `id`; `Id` is silently treated as missing.

```bash
uip df entities update <entity-id> \
  --body '{"updateFields":[{"id":"<field-id>","displayName":"Unit Price","isRequired":true}]}' \
  --output json
```

Supported keys: `id` (required), `displayName`, `description`, `isRequired`, `isUnique` (`false` only), `isRbacEnabled`, `defaultValue`, `lengthLimit`, `maxValue`, `minValue`, `decimalPrecision`; constraints follow [Advanced Field Constraints](#advanced-field-constraints). `isEncrypted` is accepted but not applied: set it when you create the field. `isUnique: false` removes uniqueness and cannot be undone, so confirm it with the user. To add uniqueness, recreate the field only while the entity has at most one record, with explicit user confirmation; with more records, create a new entity and copy the records (see [Not Supported](#not-supported)).

#### Verify-after-update — never trust the Success response alone

After **every** `updateFields`, run `entities get <entity-id> --output json` and compare every attempted key with the response. If any differs, surface it verbatim, e.g. *"The platform accepted the request but did not apply `isEncrypted: true` on field X."* Do not report application based only on exit code 0.

### Supported `entities update` Body Keys

| Key | Contract |
|---|---|
| `addFields` | Field definition objects, same shape as create |
| `updateFields` | Updates; every entry requires field UUID `id` |
| `removeFields` | Entries require `{"name":"..."}`; see [Deleting a Field](#deleting-a-field) |
| `displayName` | New entity display name |
| `description` | New description |
| `isRbacEnabled` | Entity RBAC toggle |

## System Fields

Every entity has auto-created, read-only fields: `Id`, `CreatedBy`, `CreateTime`, `UpdatedBy`, `UpdateTime`, `RecordOwner`. Do not include them in field definitions or CSV imports.

## Listing and Inspecting Entities

Run:

```bash
uip df entities list --output json
uip df entities list --native-only --output json
uip df entities get <entity-id> --output json
```

`entities list` fields: `Id` (UUID required for record/entity commands), `Name`, `DisplayName`, `EntityType`, `EntityClass`, `EntityTypeId`, `FolderId` (folder GUID or all-zeros UUID for tenant), `RecordCount`, `StorageSizeInMB`, and `UsedStorageSizeInMB`.

`EntityType` is kind: `Entity`, `SystemEntity` (e.g. `SystemUser`, hidden by `--native-only`), `ChoiceSet`, or `InternalEntity`; both native and federated rows use `Entity`. `EntityClass` is classification: `Native`, `Federated`, or `Case`; it distinguishes them, and there is no `Source` field. A federated row is `EntityType: "Entity"` plus `EntityClass: "Federated"`.

`entities get <id>` fields: `Fields[].Name` (exact case-sensitive JSON name), `Fields[].DisplayName` (exact CSV header), `Fields[].FieldDataType.Name` (not flat `Type`; legacy values may be UI-broken), `Fields[].FieldDataType.{LengthLimit,MaxValue,MinValue,DecimalPrecision}`, `Fields[].Id`, `Fields[].IsRequired`, `Fields[].ChoiceSetId`, `Fields[].ReferenceEntity.Id` + `Fields[].ReferenceField.Id` (set on `RELATIONSHIP` / `FILE` fields), `Fields[].FieldDisplayType` (render hint: `ChoiceSetSingle`, `ChoiceSetMultiple`, `File`, …; set on complex fields), and `Fields[].IsForeignKey` (`true` on `RELATIONSHIP` / `FILE` fields).

Before record writes, identify complex fields by `FieldDataType.Name`: resolve `CHOICE_SET_*` through `choice-sets list-values <choice-set-id>` for `NumberId`s and `RELATIONSHIP` through `records query` on `ReferenceEntity.Id` for target UUIDs.

## Native vs Federated Entities

Each list/get row has `EntityType` and `EntityClass`, not `Source`:

- `EntityType`: `Entity` for normal native and federated entities, `SystemEntity`, `ChoiceSet`, or `InternalEntity`.
- `EntityClass`: `Native` (stored in Data Fabric, full read/write), `Federated` (read-only unified external/other-source view), or `Case`. Do not detect federation from `EntityType`.
- Use `--federated-only` / `--native-only` to filter; omit both for all. `--native-only` also removes `SystemEntity`.

Only native entities support record creation, update, delete, and import. Federated entities support read through `records list` or `records query` (filter/sort/projection, but not aggregates or multi-entity joins; see federated-entity-creation.md Rule 9).

Creating a federated entity from an Integration Service connector on the tenant federated allow-list (`uip df connectors list`) or another DF entity is supported; see [`federated-entity-creation.md`](federated-entity-creation.md) for create payload, field mapping, `EntityClass: "Federated"`, and `--federated-only`. Only record writes to federated entities are unsupported because data remains in the source.
