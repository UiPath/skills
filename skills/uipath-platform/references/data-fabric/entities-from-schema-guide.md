# Entities from a Schema — create an approved entity set in one run

Creates choice sets, native entities, federated entities over Integration Service connections and federated entities over natives (views) from one approved `entities.json`, in dependency order, through `scripts/entities-compile.mjs`. The script is deterministic: agent decides what the entities are; script only turns the approved file into `uip df` creates and checks what the platform stored.

Use when:

- an entity set (several entities, choice sets, relationships, federated entities) must be created from one approved definition — e.g. the build of a genome whose Data Fabric entities come from a data model;
- the same set must be recreated in another folder, or must ship with a solution (created in a folder, then imported with `--solution`).

Single entity, single field change → [`entity-schema.md`](entity-schema.md). One federated entity over a connector by hand → [`federated-entity-creation.md`](federated-entity-creation.md).

## Critical Rules

1. **The file is approved before `apply`.** Show the user `plan.json`'s `order` and `trace`; run `apply` only after approval.
2. **Every set is created in a folder.** Resolve the folder per [`data-fabric.md`](data-fabric.md) folder-scope rules, pass its key as `--folder-key`. There is no `--local` target: for entities that ship with a solution, pass `--solution <SOLUTION_DIR>` too, and `apply` imports each created resource into it after the read-back matches.
3. **Never edit `plan.json` or `state.json` by hand.** Change `entities.json`, run `plan` again.
4. **On exit 2 fix `entities.json`; never work around a refusal** (rename silently, drop a field, default a length).
5. **On exit 1 report `result.json` `failed` as it is.** Do not retry a step whose `platform.Retry` is `RetryWillNotFix`. Rerun `apply` with the same `--state` only after the cause is fixed: it skips what exists.
6. **A `kind: "review"` entity is a proposal.** Settle it to `native` or `federated` with the user; `plan` refuses it.
7. **A connector source names its connection by id.** `connectionId` is the tenant connection's `Id` from `uip is connections list <CONNECTOR_KEY> --all-folders --refresh --output json`, picked per [`federated-entity-creation.md`](federated-entity-creation.md) Rule 4; never guess one from a name. `connection` keeps the name for messages and `trace`.
8. **The import brings each resource's dependencies.** A native's choice sets and relationship targets, and a federated entity's native sources and connections, are imported with it. A choice set no entity uses is imported on its own step.

## Workflow

```bash
node "<SKILL_DIR>/scripts/entities-compile.mjs" plan --schema "<ENTITIES_JSON>" --out "<PLAN_JSON>"
node "<SKILL_DIR>/scripts/entities-compile.mjs" apply --plan "<PLAN_JSON>" --state "<STATE_JSON>" --out "<RESULT_JSON>" --folder-key "<FOLDER_KEY>"
```

Entities that ship with a solution: the same `apply` with `--solution "<SOLUTION_DIR>"`. After every read-back matches, it runs, for each created resource in plan order:

```bash
uip solution resources add --source remote --kind <Entity|ChoiceSet> --cloud-key "<CREATED_ID>" --solution-folder "<SOLUTION_DIR>" --output json
```

The add is idempotent: a rerun re-imports and reports each resource unchanged. `--local` is refused (exit 2).

**An exception cited in `decisions` needs the ledger.** When any `decisions` list holds an `E<n>`, pass `--ledger "<LEDGER_JSON>"` to `plan`: a JSON object with a `rows` array, where a resolution row (`kind: "resolution"`) names the exception it closes in `closes`. `plan` refuses every cited exception that no resolution closes, all in one response beside any other refusal, and every one when no ledger is named. A value written on an open exception is its recommendation, not a decision, and nothing is created on it. A manifest that cites no `E<n>` needs no ledger.

`apply` accepts `--profile <PROFILE>` for a non-default `uip` login. Keep `<STATE_JSON>` per folder: a state file of another folder is refused.

| Exit | Meaning | Next |
|---|---|---|
| 0 | Done; every read-back matches | Report `result.json` |
| 1 | Platform failed (`failed.platform`, an import included), or stored something other than sent (`readBack.*.differences`; nothing is imported then) | Report; fix cause; rerun with same `--state` |
| 2 | Refused (`refused` in `plan.json`, or `failed.refused` in `result.json`), including a schema, ledger, plan or state file that cannot be read | Fix `entities.json` (or the file named); `plan` again |

## `entities.json`

Format: [`entities.schema.json`](entities.schema.json). Unknown keys are refused.

```json
{
  "version": 2,
  "model": "club",
  "namespace": "https://example.org/club#",
  "choiceSets": {
    "EventType": { "displayName": "Event type", "values": [{ "name": "Meeting", "displayName": "Meeting" }] }
  },
  "entities": {
    "clubEvent": {
      "kind": "native",
      "description": "A club event.",
      "decisions": ["E1"],
      "realizes": [{ "class": "Event", "role": "owner" }],
      "fields": {
        "eventName": { "type": "STRING", "length": 80, "required": true, "description": "Public title.", "decisions": ["D4"], "property": "Event.name" },
        "type": { "type": "CHOICE_SET_SINGLE", "choiceSet": "EventType", "required": true, "property": "Event.type" },
        "budget": { "type": "DECIMAL", "precision": 2, "property": "Event.budget" }
      }
    },
    "clubEventDetail": { "kind": "native", "realizes": [{ "class": "Event", "role": "part", "key": "eventName" }],
      "fields": { "eventName": { "type": "STRING", "length": 80, "required": true, "unique": true }, "room": { "type": "STRING", "length": 20 } } },
    "clubEventView": {
      "kind": "federated",
      "realizes": [{ "class": "Event", "role": "view" }],
      "primary": { "entity": "clubEvent", "fields": { "eventName": "eventName" } },
      "sources": [{ "entity": "clubEventDetail", "join": "eventName", "fields": { "eventName": "detailEventName", "room": "room" } }]
    },
    "clubEventExt": { "kind": "native", "realizes": [{ "class": "Event", "role": "extension", "key": "crmEventId" }],
      "fields": { "crmEventId": { "type": "STRING", "length": 40, "required": true, "unique": true }, "score": { "type": "DECIMAL", "precision": 0, "property": "Event.score" } } },
    "clubEventCrm": {
      "kind": "federated",
      "realizes": [{ "class": "Event", "role": "view" }],
      "primary": { "connection": "<CONNECTION_NAME>", "connectionId": "<CONNECTION_ID>", "connector": "<CONNECTOR_KEY>", "object": "Campaign", "fields": ["Id", "Name"], "properties": { "Name": "Event.name" } },
      "sources": [{ "entity": "clubEventExt", "join": { "primaryField": "Id", "field": "crmEventId" }, "fields": { "crmEventId": "crmEventId", "score": "score" } }]
    }
  }
}
```

| Key | Holds |
|---|---|
| top `model`, `namespace` | Optional. `namespace` ends in `#` or `/`; with it every `trace` row gets `iri` = namespace + property |
| `kind` | `native`, `federated`, or `review` (proposal, refused by `plan`) |
| `description`, `decisions` | Optional, entity and field. `description` is sent (entity default: generated). `decisions`: ledger ids `^[DER][0-9]+$`; listed on the step beside `body`, never in it. An `E<n>` is refused unless `--ledger` closes it |
| `realizes` | Classes of the data model the entity carries; `role`: `owner`, `part` (more fields of a class on the same key), `copy`, `junction` (many-to-many link), `view`, `extension` (native entity holding columns the process writes for an externally held class; needs `key`: its field holding the external key value, a field of the entity) |
| field `type` | `STRING` (`length` 1-4000), `MULTILINE_TEXT` (`length` 1-10000), `DECIMAL` (needs `precision`; 0 for integers), `BOOLEAN`, `DATE`, `DATETIME_WITH_TZ`, `CHOICE_SET_SINGLE` / `CHOICE_SET_MULTIPLE` (need `choiceSet`), `RELATIONSHIP` (needs `target`, a native of the file, and `display`) |
| field `display` | `RELATIONSHIP` only: the target's field shown for a related record (`Id` or a field of the target). Sent as `referenceFieldId`. A user-visible choice: ask, never default |
| field `required`, `unique` | `true` / `false`; absent = `false` |
| field `property` | Data-model property the field carries; feeds `trace` |
| federated `primary`, `sources[]` | Max 6 counting the primary. Each is a native `{ entity, fields: { <from>: <as> } }` (`<from>` a field of the native, or `Id`, its system primary key, selected under a name of its own such as `memberRef` because the view has its own `Id`) or a connector `{ connection, connectionId, connector, object, fields: [<FIELD>…], properties: { <FIELD>: <Class.prop> }, primaryKey }` (`connectionId` the tenant connection's id, a GUID; `properties` and `primaryKey` optional, keys in `fields`, feeds `trace`); never both. `sources` may be omitted only when the primary is a connector: one external object is an entity of its own, with no joins |
| connector source `primaryKey` | Optional. The external field (or fields, comma-separated) that keys a source whose connector reports no key, as Snowflake and JDBC do. Each part must be in `fields`. Sent as written; the CLI refuses one that is not a field of the object or contradicts a key the connector reports. |
| source `join` | Every non-primary source. String: same field name on both sides. Object `{ primaryField, field }`: field of the primary / of this source, as selected (native: the `from` name). Selected on both sides |

## Gates (`plan` exit 2)

| Refused | Why |
|---|---|
| Entity name with anything but letters and digits, or under 3 characters (`customer_order`) | Platform rejects: "Entity name must start with a letter, use only letters and numbers, and be 3-100 characters" |
| Entity or field name `order` or `group`, any case | Platform rejects: "a reserved SQL word and cannot be used as an entity or field name". Other SQL words (`Transaction`, `key`, `percent`) are ordinary names |
| Entity or field `description` over 512 characters | Platform rejects: "Entity 'description' exceeds 512 characters". A description the compiler writes itself is cut to fit |
| Entity name a C# or VB keyword, any case (`Event`, `Class`, `Case`) | Platform rejects: "NAME_RESERVED: Entity name 'Event' is a reserved C# or VB keyword" |
| Field name a C# or VB keyword, any case (`event`, `virtual`, `date`) | Platform rejects: `RESERVED_LANGUAGE_KEYWORDS` |
| Field name with anything but letters and digits, or under 3 characters (`event_id`, `no`) — a native field or a native source's selected name | Platform rejects: "Field names must start with a letter, contain only letters and digits (no underscores), and be 3-100 characters long"; derive a name and keep the model's in `property` |
| Field name of a system field, any case (`Id`, `id`, `CreateTime`, `Version`, …) — a native field or a native source's selected name | Platform rejects: "reserved by the platform (case-insensitive): Id, CreatedBy, CreateTime, UpdatedBy, UpdateTime, RecordOwner, Version" |
| Two fields of one entity with one name, or one display name (the name when none is given), any case | Platform rejects: "Duplicate field name 'ABCD' (case-insensitive)", "Duplicate field display name 'same' (case-insensitive)" |
| `displayName` empty or over 128 characters (entity, field, choice set) | Platform rejects: "exceeds 128 characters" |
| Field named like its entity, any case: a native field (`school` in entity `School`), a native source's selected name, or a connector source's field | Platform rejects: "Field name 'school' cannot match entity name 'School'" |
| Two resources of the folder with one name, or with one display name, any case, where entities and choice sets count together (`CardType` and `ZipCodeType` both shown as `Type`; an entity and a choice set both shown as `Card`) | A choice set is stored as an entity, with one unique index on the name and one on the display name per folder: "An entity with the same name 'ZipCodeType' or display name 'Type' already exists in this folder/environment" |
| Choice-set name with anything but letters and digits, under 3 characters, starting with a digit, or a C# or VB keyword in any case (`Ty`, `1Type`, `Class`) | Platform rejects: "Choice set names must start with a letter, contain only letters and digits (no underscores), and be 3-100 characters long"; "Choice set name 'Class' is a reserved C# or VB keyword" |
| Choice value name not starting with a letter, or with symbols, or a C# or VB keyword as written (`true`, `false`; `IsTrue` passes) | Platform rejects; keep the code as `displayName` |
| Choice value name under 3 or over 64 characters (`F`, `br`) | Some tenants reject it at create, after the set exists: "Choiceset member name 'b' should be between 3 and 64 characters"; others accept it. `plan` refuses it everywhere, so one manifest creates on any tenant; give a longer name and keep the code as `displayName` |
| `STRING` without `length`, `DECIMAL` without `precision` | No default is invented |
| `RELATIONSHIP` to a federated entity or to an entity not in the file | Relationship needs a native target created first |
| `RELATIONSHIP` without `display`, or a `display` the target does not have | The display field is the user's choice, never defaulted |
| Relationships forming a cycle across two or more entities | Each target must exist before the field pointing at it. A relationship to the entity itself (an employee's manager) is no cycle: `apply` creates the entity without it, then adds it with `uip df entities update <ID> --file <addFields>` and reads the whole entity back; a failure there is step `<STEP_ID> add fields` |
| `junction` role with fewer than two relationships | A junction links two sides |
| Native federated source not a native of the file | `entity` must name a native of the file |
| Same name selected twice by native sources, or by a native source and a connector source, any case (`as` names; connector columns keep their external names and are matched by them on read-back) | Tenant refuses the create (`Failed to open all connection(s)`) for two natives, and the CLI renames the later in any case, which leaves the trace naming the wrong column; select the native's under another name |
| Source with both `entity` and `connection`, or neither; unknown source key | A source is native or connector |
| More than 6 sources; a (`connectionId`, `object`) pair or a native `entity` twice | Platform limit; one selection per source |
| Connector source without `connectionId`, or one that is not a GUID | The folder create names the connection by id |
| `properties` key not in `fields`; empty or duplicate connector `fields` | Trace must name selected fields |
| `length` outside 1-4000 (`STRING`) or 1-10000 (`MULTILINE_TEXT`) | Platform range |
| `extension` without `key`, or `key` not a field of the entity | Extension is addressed by the external key |
| `version` 1 | Move to version 2 |
| Join field not selected on primary and source | The CLI would add it to the entity unlisted; every column stays in the manifest |

## Responses

`plan.json`: `schemaHash`, `target` (`folder`), `order` (choice sets, natives with each relationship target first, federated last), `connections[]` (distinct connection names, sorted), `steps[]` (one `uip df` create each: `id`, `dependsOn` (native sources only for a federated step), `decisions` (sorted union of entity and field ids), `body`; body ids as `{{entity X.id}}`, `{{entity X.field <DISPLAY>}}` (the target's display field id), `{{choiceSet X.id}}`, `{{folderKey}}`; `body` goes to `uip df entities create --file` unchanged, written to a temporary file; `addFields`, on a native with a relationship to itself only: those fields, sent by `uip df entities update` after the create), `trace[]` (property → entity field, role, `iri` when `namespace` is set; connector rows: `role: "federated"`, `source` `<CONNECTION>/<OBJECT>`, `connectionId`, `object`, `sourceField`, `field: null`), `refused[]`.

Federated body: `externalFields` (primary first, then sources in file order; connector `{ connectionId, object, primaryKey?, fields }`, native `{ entityId, folderKey, fields }`), `joins[]` (`source` is always the primary; connector side names the object and its connection id, native side the entity and its id as `sourceConnectionId` / `relatedConnectionId`), absent on a single-source entity.

`result.json`: `created` (ids per step; also kept in `--state`), `readBack` (per entity: field count, `differences[]`, `columns`: one `{ name }` per stored field, plus `externalField` and `externalObjectId` for a field mapped from a connector, and its source's `object` and `connectionId` when the read names them), `trace` (the plan's trace; connector rows get `field` from the column of their own source that carries the external name, or `field: null` + `ambiguous: true` when more than one does), `failed` (`step` + `platform` response as returned, or `refused`; an import failure's step is `<STEP_ID> import`), with `--solution` also `solution` and `imported` (per step: `key`, `status` as the add returned it). A rerun creates only what `--state` lacks and reads every entity back, so `readBack` and `trace` cover the whole set.

Read-back compares type, length, precision, required, unique, relationship target and display field, and choice set, each by id. Federated read-back checks every selected native name exists, and every selected connector field is some stored field's `ExternalFieldMappingDetail.ExternalFieldName`.

## Known Platform Failure

A federated create can fail with `Failed to open all connection(s)` even with a valid body: the platform validates native sources in parallel inside one transaction. `result.json` records it; do not retry in a loop. Report it with the step and the `platform` response.

## Anti-patterns

- Calling `uip df entities create` by hand for some entities of the set and the script for others — `state.json` then misses ids and later relationships cannot resolve.
- Reusing one `--state` file across folders.
- Writing the set into a solution with `uip df entities create --local`: the compiler creates in a folder and imports.
- Fixing a refusal by editing `plan.json`.
