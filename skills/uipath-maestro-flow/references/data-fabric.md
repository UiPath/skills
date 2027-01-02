# Data Fabric

*Exact signatures, fields, and defaults: `dataFabricRead()`, `dataFabricCreate()`, `dataFabricUpdate()` and `dataFabricDelete()` for native CRUD, and `connector()` for operations the native family does not cover.*

## At a glance

```ts
.step('open', dataFabricRead({ entity: 'Invoices', resultMode: 'multiple',
  filters: [{ field: 'Status', value: 'Open' }], limit: 200, sort: { field: 'CreateTime' } }))
```

`resultMode: 'multiple'` publishes matches under `output.results` and selects read 1.4; plain `dataFabricRead()` reads one record on SDK-pinned 1.0. Wrong columns are dropped **SILENTLY**; `validate` passing is not evidence, so resolve columns with `uip df entities get` first. Delete publishes nothing. `Id`, `CreateTime`, `CreatedBy`, `UpdateTime`, and `UpdatedBy` are never writable. `fromRead` requires a single-record read. Folder-scoped entities use `entity: { name, folder: '<folder path>' }`; `check` prints the `prepare` command that records their keys ([below](#a-folder-scoped-entity-name-it-and-its-folder)).

Still connector-only: get-by-id when the whole long-text value is needed (native reads return a 10,000-character preview, [see below](#long-text-queries-return-a-10000-character-preview)), file record fields, and Record Created/Updated events. Use `connector('uipath-uipath-dataservice', …)` plus `registry prepare -f tenantEntityName=<ENTITY_NAME>` (folder entity: `-f folderEntityName=<ENTITY_NAME>`).

## One product, two surfaces

"Data Fabric" and "Data Service" are the same product: the tenant lists connector key `uipath-uipath-dataservice` as **UiPath Data Fabric**, and `uip df entities` manages both. Native `core.datafabric.*` covers all four CRUD verbs and needs neither connection binding nor `prepare`; use the connector only for unsupported operations.

| Operation | Surface |
| --- | --- |
| Query records, filters, limit, paging, sort | `dataFabricRead({ entity, filters, resultMode, limit, skip, sort, fields })` |
| Create | `dataFabricCreate({ entity, values })` |
| Update | `dataFabricUpdate({ entity, record, set })` |
| Delete | `dataFabricDelete({ entity, record })` |
| Get by id, whole field values | `connector('uipath-uipath-dataservice', 'get-entity-record-by-id', …)` ([Long text](#long-text-queries-return-a-10000-character-preview)) |
| File record field upload/download/delete | `connector('uipath-uipath-dataservice', 'upload-file-to-record-field' / 'download-file-from-record-field' / 'delete-file-from-record-field', …)` ([example](#a-file-field-connector-example)) |
| Record Created/Updated events | `onEvent(…)` on the same connector |

Only the bottom three are connector work. Route an entity needing one through the connector rather than mixing surfaces: mixing requires connection binding, a second payload shape, and separate debugging.

To let an inline agent query entities while it reasons, not in a flow step, use `inlineAgent({ entities })` ([inline-agent.md](inline-agent.md#data-fabric-entities)).

Data Fabric **events** (Record Created / Record Updated on an entity) are
Integration Service connector events on `uipath-uipath-dataservice`, not this
node family. They are curated events with the object built in, so do not pass
`object`: write `record-created` or `record-updated`. When `check` refuses
one with `EVENT_UNKNOWN` listing `record-created-preview-`, the SDK predates
plain event names: write that `-preview-` spelling. Record and file activities
(`get-entity-record-by-id`, `upload-file-to-record-field`, …) compile to their
`_V3` operation. Write the plain key, and run `uip maestro registry prepare
uipath-uipath-dataservice --action <KEY>` for each Data Fabric action and event
before `compile`, even when `check` passes (the one `prepare` to run
unasked): it records the spelling the tenant serves (alpha: `<KEY>-preview-`).
Without it, a plain key on alpha gets a node type alpha serves as v2 and
`validate` passes. Select the entity with
`{ entityScope: 'tenant', tenantEntityName: '<ENTITY_NAME>' }` or
`{ entityScope: 'folder', folderEntityName: { name, folder } }`, never
`entityName`. Keep v2 only for a step decompile already wrote with `object`;
it compiles unchanged, so leave it:

```ts
connector('uipath-uipath-dataservice', 'query-entity-records',
  { queryExpression, entityName: 'BillingDisputeCRM' },
  { connection, folder, object: 'QueryEntityRecordsCurated' })
```

A new step uses V3. When `check` refuses `entityName` on a step you write,
switch it to those inputs.
<!--skill-flavor:sdk-df-v3:start-->
If `check` reports `CONNECTOR_INPUT` missing required input `entityName` on a
plain key, the SDK resolves it to the old v2 operation: upgrade the SDK copy `uip` uses (workspace copy, else global) and check again; never
switch to `entityName`.
<!--skill-flavor:sdk-df-v3:end-->
See also
[`event-trigger.md`](event-trigger.md#tenant-discovery--check-names-it-prepare-does-it).

- **Events.** The entity is plain fields in `where`; `waitForEvent` takes
  `where` the same way:
  - tenant: `onEvent({ connector: 'uipath-uipath-dataservice', event: 'record-created', connection, folder, where: { entityScope: 'tenant', tenantEntityName: '<ENTITY_NAME>' } })`;
  - folder: `where: { entityScope: 'folder', folderEntityName: { name: '<ENTITY_NAME>', folder: '<FOLDER_PATH>' } }`, or the token `entity('<ENTITY_NAME>', { folder: '<FOLDER_PATH>' })`.

  `check` may warn `LOOKUP_LITERAL_ID` on `entityScope` and `tenantEntityName`:
  expected for these fields, so keep them as text.
- **Activities.** A `_V3` activity's inputs take the same
  `{ entityScope: 'folder', folderEntityName: { name, folder } }` or
  `{ entityScope: 'tenant', tenantEntityName: '<ENTITY_NAME>' }`.
  `registry prepare` may list `entityScope`, the entity fields and their
  `_folderKey` as lookup fields to resolve: keep them as written here, with
  no `lookup()` and no `--resolve`.
- **The picker.** `folderEntityName` is a solution-resource picker, so it
  follows the rule for every picker field
  ([connector-params.md](connector-params.md#resource-picker-fields)). It
  compiles to the picker Studio Web saves, so packaging declares the entity in
  the solution, and a deploy provisions its own copy of the entity in the
  deployment folder and re-points every picker there: test records go into that
  copy, not the source folder's entity. Decompile writes it back as
  `{ name, folderKey, resourceKey }`, which recompiles as is.
- **Two-entity query** (`query-multiple-entity-records`):
  - two pickers, `primaryFolderEntityName` and `secondaryFolderEntityName`
    (tenant: `primaryTenantEntityName` / `secondaryTenantEntityName`);
  - `queryExpression` is a filter, not a query: name each field
    `<ENTITY>_<FIELD>` (`Movie_Genre = 'Drama'`), as Studio Web's filter builder
    writes it, with `=` or `!=` joined by `AND`/`OR`. A dotted field or an
    `IS NULL` check runs, but the designer shows no conditions;
  - after its `prepare` it also requires `_joinType` (`INNER JOIN` or
    `LEFT JOIN`), `_primaryEntityJoinField` and `_secondaryEntityJoinField` (a
    field of each entity, e.g. `Id`); `registry describe` lists their values.
- **Record fields** come from `registry prepare uipath-uipath-dataservice
  --action <OPERATION>` given ONE scope's fields: `-f
  folderEntityName=<ENTITY_NAME>` or `-f tenantEntityName=<ENTITY_NAME>` (the
  two-entity query: `-f primaryFolderEntityName=<ENTITY_A> -f
  secondaryFolderEntityName=<ENTITY_B>`). Without them compile refuses a record
  field as an unknown input. When several folders hold the name, `prepare` says
  so: add `-f <PICKER>_folderKey=<FOLDER_KEY>` on that command for the picker
  that names it (`folderEntityName_folderKey`, or on the two-entity query
  `primaryFolderEntityName_folderKey` / `secondaryFolderEntityName_folderKey`),
  the only place the `_folderKey` is written. It takes the folder's key, not its path:
  `uip solution resources list --source remote --kind Entity --search
  <ENTITY_NAME>` prints each one's `FolderKey`.
- **Codes.** Run what each prints, then `check` again:

  | Code | Meaning | Do |
  |---|---|---|
  | `RESOURCE_PICKER_COMPANION` | `folderEntityName_folderKey` written in source | remove it |
  | `EVENT_PARAMETER_CLEARED` | the other scope's field is set | remove it |
  | `RESOURCE_UNRESOLVED` | the folder entity's keys are not recorded | run the `uip maestro registry prepare --entity <ENTITY_NAME> --folder-path <FOLDER_PATH>` it prints |
  | `EVENT_RULES_UNPREPARED` (warning) | the event's field rules are missing | run the `uip maestro registry prepare uipath-uipath-dataservice --action <EVENT>` it prints |
  | `RESOURCE_PICKER_KIND_UNKNOWN` | the operation was prepared before its picker was recorded | run the `prepare` it prints |
  | `FLOW_UNKNOWN_OPTION` / `CASE_UNKNOWN_OPTION` | an `entity` option on `onEvent`/`waitForEvent` or a Case subscription | use `where` |

- **Version.** The resource form needs `@uipath/maestro-builder-sdk` 6.127.0 or
  later. An older SDK cannot write the picker: `check` reports a type error on
  the object, or the field compiles to a plain value with no binding pair.
  Tenant fields work on both. Flow never had an `entity` option on events, so
  there is no older form to fall back to.
<!--skill-flavor:event-entity-sdk-upgrade:start-->
  From the directory you run `uip` in (the workspace root), print the copy `uip`
  resolves and its version:
  `node -p "const p=require.resolve('@uipath/maestro-builder-sdk/package.json',{paths:[process.cwd()]}); p+' '+require(p).version"`.
  On error the copy is global (`npm ls -g @uipath/maestro-builder-sdk`). Below
  6.127.0, upgrade that copy: when a `package.json` sits beside the
  `node_modules` holding it (possibly in a parent directory), upgrade it there; otherwise
  tell the user the path, and never create a `package.json`. A global copy: upgrade it. Then run `check` again.
  When you cannot upgrade, tell the user that this SDK cannot write a folder
  entity's picker; tenant fields need no upgrade.
<!--skill-flavor:event-entity-sdk-upgrade:end-->

## Long text: queries return a 10,000-character preview

`dataFabricRead` is a query, including read-one with an `Id` filter. For `MULTILINE_MAX`, it returns the first 10,000 characters plus `...[Truncated]`; nothing flags this, and `check`, `validate`, the run, and downstream steps succeed on cut text. `dataFabricCreate`'s `output` is also the preview. Never write that preview through `dataFabricUpdate`; omit the field from `set`, or the stored value becomes truncated and includes `...[Truncated]`.

For a 15,551-character value:

| Read path | Characters |
| --- | --- |
| `$vars.<create step>.output.<field>` | 10,014 (preview) |
| `dataFabricRead({ resultMode: 'multiple' })` → `output.results[i].<field>` | 10,014 (preview) |
| `dataFabricRead({ filters: [{ field: 'Id', value: … }] })` → `output.<field>` | 10,014 (preview) |
| `connector('uipath-uipath-dataservice', 'get-entity-record-by-id', …)` → `output.<field>` | 15,551 (whole) |

Read potentially long fields with connector `get-entity-record-by-id` ([The connector path](#the-connector-path-end-to-end)); short fields are whole through every path.

## The four verbs

```ts
.step('lookup', dataFabricRead({ entity: 'Invoices',
  filters: [{ field: 'InvoiceId', value: input('invoiceId') }] }))
.step('markPaid', dataFabricUpdate({ entity: 'Invoices',
  record: { fromRead: 'lookup' }, set: { Status: 'Paid', PaidBy: js`$vars.lookup.output.Approver` } }))
.step('logIt', dataFabricCreate({ entity: 'PaymentLog', values: { InvoiceId: input('invoiceId'), PaidOn: js`new Date().toISOString()` } }))
.step('purge', dataFabricDelete({ entity: 'Drafts', record: { byId: input('draftId') } }))
```

## Filters and targeting

A filter is `{ field, operator?, value, or? }`; `operator` defaults to `'='` and must be exactly one of `=` `!=` `>` `>=` `<` `<=` `contains` `starts with` `ends with` `in`. There is no `not in`, `not contains`, or null check; unsupported serialization takes down the whole query. `in` works only with `resultMode: 'multiple'`.

**A single-record read takes exactly one `=` filter, on `Id` or another unique field.** If several rows match, the run faults. Extra filters are dropped when packed and any operator becomes `=`, so the read can return a record the request excluded. `validate` refuses that only under a `fromRead` write (`ENTITY_WRITE_READ_NODE_FILTER_INCOMPLETE`); `byId` on the same read hides the error and writes to that record. For anything else, use a multiple read and write only when exactly one row came back:

```ts
.step('open', dataFabricRead({ entity: 'Invoices', resultMode: 'multiple',
  filters: [{ field: 'InvoiceId', value: input('invoiceId') },
    { field: 'Status', operator: '!=', value: 'Paid' }] }))
.branch('exactlyOne', js`$vars.open.output.results.length === 1`,
  (b) => b.step('markPaid', dataFabricUpdate({ entity: 'Invoices',
    record: { byId: js`$vars.open.output.results[0].Id` }, set: { Status: 'Paid' } })))
```

Otherwise stop, or do what the request says for several rows; never pick one. Every reference to a read runs its query again, so after the update or delete the row no longer matches: copy what you still need in a script step before the write.

In a multiple read the query is disjunctive: `or: true` starts an alternative rather than joining one row to the one before it (ignored on the first row), each alternative ANDs its rows, and results are `alt1 OR alt2 OR …`. Express `(A OR B) AND C` as `(A AND C) OR (B AND C)`. Filter values cannot be blank or reference `$self`; either makes serialization refuse the whole query, publishes nothing, and strands downstream `$vars` reads; `check` rejects both. Choice-set filters require numeric `numberId`, never the label; labels silently match nothing.

`record` targets update and delete and takes exactly one of `{ byId: '<record id>' }` (literal or expression) or `{ fromRead: '<step name>' }` (the preceding single-record `dataFabricRead` result). A multiple-record query is refused as a write target as a no-op: validation and run are green, but nothing writes. `check` reports `DATAFABRIC_FROMREAD_UNKNOWN` for a nonexistent read step and `DATAFABRIC_FROMREAD_MULTIPLE` for a multiple read.

`set` and `values` map fields to literals or expressions and are rejected when empty. `values` is also rejected when every value is BLANK. Blank create values are omitted so defaults apply; an all-blank create writes nothing and runs green. Use a real value, not a placeholder.

Type each flow input by its destination field. Run `uip df entities get <id> --output json`; types are at `Data.Fields[].FieldDataType.Name`, and use `input('<name>')`:

| Field type | Flow input |
| --- | --- |
| `STRING`, `MULTILINE_TEXT`, `UUID`, `DATE`, `DATETIME` | `types.string` |
| `DECIMAL`, `INTEGER` | `types.number` |
| `BOOLEAN` | `types.boolean` |
| `FILE` | none — declare `types.file` and upload with connector `upload-file-to-record-field` ([example](#a-file-field-connector-example)) |

System columns `Id`, `CreateTime`, `CreatedBy`, `UpdateTime`, and `UpdatedBy` are never writable. Writes to them are rejected, logged only, leave the row unchanged, and run green; `check` reports `DATAFABRIC_SYSTEM_COLUMN`. Blank create values are omitted; blank update values write explicit `null`, which non-nullable columns reject. Check nullability with `uip df entities get`.

## Query-many needs `resultMode`, and `resultMode` needs 1.4

`core.datafabric.read` began as read-one ("Read entity") and became read-one-or-many at **1.4** ("Query entity records"). `resultMode: 'single'` publishes one record under `output`; `resultMode: 'multiple'` publishes records under `output.results`. Plain `dataFabricRead()` emits SDK-pinned 1.0; passing `resultMode` selects 1.4. `dataFabricRead({ resultMode }, { version: '1.0' })` is refused at compile time.

```ts
.step('open', dataFabricRead({ entity: 'Invoices', resultMode: 'multiple',
  filters: [{ field: 'Status', value: 'Open' }] })) // → core.datafabric.read@1.4
.loop('each', js`$vars.open.output.results`, (b) => b./* … */)
```

## Paging a list query

`limit` is always applied — omitting it resolves to **100** — and **1000 is a
hard ceiling**: `check` refuses a larger value (`DATAFABRIC_LIMIT_RANGE`),
because the run would silently return only 1000. Cover a bigger entity by
paging with `skip`, and pair any limit with `sort` or the slice is arbitrary.

`limit`, `skip`, `sort`, and `fields` are list-query options; `check` refuses them on single-record reads.

```ts
.step('page1', dataFabricRead({ entity: 'Invoices', resultMode: 'multiple',
  limit: 1000, skip: 0, sort: { field: 'CreateTime', direction: 'desc' },
  fields: ['Id', 'Status'] }))
```

Audit columns are `Id`, `CreateTime`, `CreatedBy`, `UpdateTime`, `UpdatedBy`; there is no `CreatedAt`. `validate` does not catch a nonexistent sort column.

## A folder-scoped entity: name it and its folder

Tenant-scoped entities use `entity: '<Name>'`; folder-scoped entities use the Orchestrator folder **path**, never keys:

```ts
.step('read', dataFabricRead({ entity: { name: 'Orders', folder: 'Finance/Prod' }, resultMode: 'multiple' }))
```

SDK 6.73.0 or later is required. An older SDK refuses `{ name, folder }` and has no key-less `prepare`,
<!--skill-flavor:data-fabric-entity-ref-sdk:start-->
so upgrade the SDK copy `uip` uses (workspace copy, else global).
If `uip maestro registry prepare --entity …` says `missing required argument 'connector-key'`, run the same command as `npx flow-sdk registry prepare --entity …`.
<!--skill-flavor:data-fabric-entity-ref-sdk:end-->

`check` reports `RESOURCE_UNRESOLVED` and prints the command recording keys. Run it, then run `check` again:

```bash
uip maestro registry prepare --entity Orders --folder-path Finance/Prod
# Entity    Orders   (Finance/Prod, remote)
# Recorded  ./.flow-sdk/resources.json
```

For the native read, create, update and delete nodes, `compile` writes the folder key, resource key, two `resource: 'Entity'` binding rows, and the entity row in `bindings_v2.json`. For an event or a `_V3` connector activity, it writes one lowercase `entity` pair that every such node on the same entity shares, plus a `Property` row per event. Either way, the solution's resource refresh (the `uipath-solution` skill) then declares it in the solution. Do not type keys; compile refuses an unrecorded entity.

Run `prepare` from the directory used for `check` and `compile`, normally `<Solution>/<Name>/`; it records `./.flow-sdk/resources.json`. Within a solution (a `.uipx` in that folder or above), it searches the solution before the tenant.

`prepare` lists and stops; it never picks:

- **No `folder`:** it searches every folder. One match records the folder and names it to pin in source. Multiple matches list each `folder:`; write the intended one and run `prepare` again.
- **Tenant-level match:** no `prepare`. On a native node, write `entity: '<ENTITY_NAME>'` as output says; on an event or a `_V3` connector activity, write `{ entityScope: 'tenant', tenantEntityName: '<ENTITY_NAME>' }`.
- **Matching:** a name matches exactly, case included; a `folder` path ignores case and a leading or trailing slash. A folder without that entity returns `RESOURCE_NOT_IN_FOLDER` and lists folders containing it.
- **No match:** it lists near misses and listings to check. If none is intended, ask the user; never create an entity unless the user asks. Creating one in the requested scope follows the `uipath-platform` skill (Data Fabric), then run `prepare` again.
- **Recorded row older than a day:** it counts as missing; `check` asks for `prepare` again.

### An entity the solution authors itself

An entity from `uip df entities create <Name> --local` exists only in the solution until deployment and resolves the same way. Write `{ name: '<Name>' }`; from the Flow project folder, run `uip maestro registry prepare --entity <Name> --resource-source local --output json`. `check` prints that `prepare` without `--resource-source local`, which refuses with `RESOURCE_AMBIGUOUS` when a tenant entity has the same name; add the flag whenever you run or rerun `prepare`. `prepare` reads the solution, records the entity in placeholder folder `99999999-9999-9999-9999-999999999999` (replaced by `flow debug` and `solution deploy`), and names `folder: 'solution_folder'` to pin.

Do not look it up on the tenant before deploy. Skipping that `prepare` leaves the keys out and makes it tenant-scoped; the run fails with `Entity <Name> does not exist`, naming an entity that does exist, and `flow validate` reports `INLINE_ENTITY_UNBOUND`. Fix it in `.flow.ts`, not in the compiled `.flow`, or the next `compile` reverts it. Creating and modelling follows the `uipath-platform` skill (Data Fabric, solution entities).

A decompiled flow uses `folderKey` and `resourceKey`; leave that form unless the entity changes.

<!--skill-flavor:local-entity-debugging:start-->
**Debugging:** `uip maestro flow debug` runs a solution with a local entity as often as needed. Studio Web imports and overwrites Entity projects, so every run uploads the Entity project with the flow and provisions the entity into the `Debug_<project>` folder. If the upload fails with `20039` and `This type of project has no import functionality implemented`, that Studio Web does not import Entity projects yet, so debug cannot run there; `pack` / `publish` / `deploy run` are unaffected.
<!--skill-flavor:local-entity-debugging:end-->

## A delete publishes nothing

`core.datafabric.delete` declares no outputs. `$vars.<delete>.output` is undefined, and `check` rejects that read with `DATAFABRIC_DELETE_HAS_NO_OUTPUT`. Take needed data from the `dataFabricRead` step that found the record, before deletion.

## The connector path, end to end

Connector entity-operation body fields come from the entity, so the static library cannot carry them. Resolve the schema once; otherwise `compile` refuses unknown inputs:

```bash
uip maestro registry prepare uipath-uipath-dataservice --action get-entity-record-by-id \
  -f tenantEntityName=ContractRegistry
# → .flow-sdk/connectors-local/ + .flow-sdk/bindings.json, with the entity's own fields as inputs
```

```ts
.step('byId', connector('uipath-uipath-dataservice', 'get-entity-record-by-id',
  { entityScope: 'tenant', tenantEntityName: 'ContractRegistry', recordId: input('id') },
  { connection: 'dataservice', folder: 'shared' }))
```

A folder entity is `-f folderEntityName=<ENTITY_NAME>` and `{ entityScope: 'folder', folderEntityName: { name, folder } }` ([activities](#one-product-two-surfaces)). Full rules, including parent-field shapes: [`connector-params.md`](connector-params.md).

For create/update, pass the prepared entity columns directly as connector inputs, alongside the scope fields: `{ entityScope: 'tenant', tenantEntityName: 'Orders', title: 'Sample', description: 'Sample record', score: 42.5 }`. Do not wrap those columns in `body: { ... }`: that can emit `detail.bodyParameters.body`, which validates but sends the wrong record shape. After compile, check that `detail.bodyParameters` contains the columns themselves, with their intended types.

If `prepare` reports that a plain action resolves to `_V3` and rejects `entityName`, use the reported action spelling and `-f tenantEntityName=<ENTITY_NAME>` (or the folder equivalent), remove the legacy `object` option, and retry. A failed prepare discards even bindings it reported staging. Do not retain a legacy object or invent a nested body to bypass that failure; check and compile against the successfully prepared operation. Names such as `DownloadFileFromRecordFieldV2` in a request describe file operations; use the supported registry operation for that behavior.

### A file field: connector example

File-record-field operations take a Flow file input ([`connector-params.md` § file uploads](connector-params.md#file-uploads-are-multipart-flow-inputs)):

```bash
uip maestro registry prepare uipath-uipath-dataservice \
  --action upload-file-to-record-field -f tenantEntityName=LoanApplication
```

```ts
const DF = 'uipath-uipath-dataservice';
const BIND = { connection: 'dataservice', folder: 'shared' } as const;
const LOAN = { entityScope: 'tenant', tenantEntityName: 'LoanApplication' } as const;

.input({ recordId: types.string, doc: types.file })
.step('attach', connector(DF, 'upload-file-to-record-field', {
  ...LOAN, recordId: input('recordId'), _fieldName: 'Contract', file: input('doc'),
}, BIND))
.step('fetch', connector(DF, 'download-file-from-record-field', {
  ...LOAN, recordId: input('recordId'), _fieldName: 'Contract',
}, BIND))
```

Prepare each file action once; it adds `_fieldName`, whose values are the entity's FILE fields. `_fieldName` keeps its leading underscore; `fieldName` fails `check`. Debug CLI uploads with `--attachment doc=<path>` ([`operate.md` § types.file](operate.md)); a download's output is the file reference itself: `out('fetch')`. `out('fetch', 'Response')` is empty at run time, so the upload fails with 400 `Expected a multipart/form-data request`. Delete has the same shape as download with action `delete-file-from-record-field`.

`file:` accepts any upstream file reference, including `out('fetch')`:

```ts
.step('mirror', connector(DF, 'upload-file-to-record-field', {
  ...LOAN, recordId: input('mirrorId'), _fieldName: 'Contract', file: out('fetch'),
}, BIND))
```

The same source rule applies to `documentClassify`, `dynamicExtract`, `ixpExtract`, `summarize`, and `batchTransform`: the file field accepts a `types.file` input, `out('<step>', '<fileField>')`, or any step whose declared output is a file. Runtime values are file references, never bytes.

<!--skill-flavor:operation-doc:start-->
**Read the operation's own doc before guessing anything.**
Run:
```bash
uip maestro registry describe uipath.connector.uipath-uipath-dataservice.create-entity-record
```
It prints the connector page (UiPath Data Fabric), the `_V3` HTTP route, and the exact `prepare` line before anything is inferred.
<!--skill-flavor:operation-doc:end-->

## Evidence boundary

Entity and field names are tenant data: copy them from the scenario or tenant, never invent them. Names are case-sensitive; unmatched columns are dropped rather than rejected, so a wrong name validates green and writes nothing. Resolve first:

```bash
uip df entities list --native-only --include-folders --output json  # writes need a NATIVE entity
uip df entities get <entity-id> --output json                       # exact column names and types
```

The platform documents `limit`/`skip`/`sort`, but the local engine's converter does not apply them; they reach the file as `_recordLimit`/`_skip`/`_sort` and are read at run time, so `flow-debug` is not evidence either way.

Offline `validate` proves only emitted `entityConfig` shape. It does not verify column existence, writability, value type, native versus federated entity, or whether a `byId` id matches; all validate clean and can fail silently at runtime. The tenant is evidence.

Typed columns also need the canvas `_outputSchema` snapshot for coercion, and dotted related paths need `_entityFields`. SDK authors provide neither: keep from-scratch nodes to the entity's own columns with string or expression values, and let the designer populate snapshots on first open.
