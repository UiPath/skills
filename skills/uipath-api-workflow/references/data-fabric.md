# Data Fabric (Data Service)

Data Fabric records, record files and record events go through `uipath-uipath-dataservice`. Always use the activity or trigger whose `ObjectName` ends in `_V3`. Display names differ by environment, so never choose by display name. When changing an existing non-`_V3` Data Fabric activity, edit it in place; switch it to `_V3` only when the user asks.

Keep only the `_V3` rows of the resolve result. Keyword `"entity record"` finds the record operations and, with `--kind trigger`, the triggers; `"record field"` finds the file operations. The connector key and `_V3` match nothing:

```bash
uip api-workflow registry resolve "entity record" --limit 50 --output json \
  --output-filter "Matches[?ConnectorKey=='uipath-uipath-dataservice' && ends_with(ObjectName, '_V3')].{Id: UiPathActivityTypeId, ObjectName: ObjectName, EventOperation: EventOperation}"
```

| Operation | `ObjectName` |
|---|---|
| Create / Get by ID / Update / Delete record | `CreateEntityRecord_V3`, `GetEntityRecord_V3`, `UpdateEntityRecord_V3`, `DeleteEntityRecord_V3` |
| Query one entity / two joined entities | `QueryEntityRecords_V3`, `QueryMultipleEntityRecords_V3` |
| Upload / download / delete a record's file | `UploadFileToRecordField_V3`, `DownloadFileFromRecordField_V3`, `DeleteFileFromRecordField_V3` |
| Record created / updated (trigger) | `EntityTriggers_V3`, `EventOperation` `CREATED_V3` / `UPDATED_V3` |

1. **Tenant entity.** Every operation and trigger takes the required query parameter `entityScope`. For a tenant entity pass `"entityScope":"tenant","tenantEntityName":"<ENTITY_NAME>"` in `--inputs`, with the record fields. `stub` then loads the entity's fields into `Data.RequestFields`. Empty `RequestFields` on Create or Update means the name did not resolve: check the entity name.
2. **Folder entity.** Pass `"entityScope":"folder","folderEntityName":"<ENTITY_NAME>","folderEntityName_folderKey":"<FOLDER_KEY>"` in `--inputs` and `--resource-key folderEntityName=<ENTITY_ID>`, and run `stub` from a folder inside the solution; otherwise the entity's fields do not load and the record fields are dropped. `<ENTITY_ID>` is the entity's GUID (its `Id` from `uip df entities list --folder-key <FOLDER_KEY> --output json`), not its name.
<!--skill-flavor:df-folder-entity-resources:start-->
   `bindings sync` then writes the `entity` binding with the folder key, and `uip solution resources refresh` adds the entity to the solution.
<!--skill-flavor:df-folder-entity-resources:end-->
3. **Record id.** Get, Update, Delete and the file operations take the query parameter `recordId`. To act on a record created earlier in the workflow, bind it to `${$context.outputs.<CREATE_EXPORT_BUCKET_KEY>.content.Id}`.
4. **Update.** Send only the fields that change in `bodyParameters`; every field sent is written.
5. **Query filter.** `queryExpression` is CEQL: `field = value`, `!=`, `>`, `>=`, `<`, `<=`, `contains`, `LIKE`, `AND`, `OR`, `IS NULL`; strings and dates in single quotes, dates as ISO 8601 `YYYY-MM-DD`. OData operators such as `eq` fail with HTTP 400. Sort with the body field `_sortFieldName` (an entity field name; listed in `Data.HiddenRequestFields`) and the query parameter `isAscending`. Keep each field where `stub` writes it: a field moved between `queryParameters` and `bodyParameters` is silently ignored, so a moved filter returns every row. Studio Web shows `_sortFieldName` as the sort field once the entity is selected, although `stub` warns that Studio Web hides it; that warning is expected. `ORDER BY` inside `queryExpression` is ignored, and a query of only `ORDER BY` fails with HTTP 500. Page as in rule 7.
6. **Files.** The body field `_fieldName` names the entity's file field. Upload also takes the file in the multipart `file` part; file values are references, see [files-and-base64.md](files-and-base64.md). Upload and Delete File return nothing, so the current `stub` warns that the design action returned no fields even for a valid entity: when `Data.RequestFields` lists `_fieldName`, the entity resolved and the warning can be set aside; when it is empty, check the entity name.
7. **Query results.** The answer's `content` is a bare array of rows, the entity's own columns under their names and the system fields in PascalCase (`Id`, `CreateTime`, `UpdateTime`, `CreatedBy`, `UpdatedBy`, `RecordOwner`). One call returns at most 1000 rows, so a full read pages: loop on `start` with `limit` 1000, and set `_sortFieldName` to a field that never changes, such as `Id`, or a page repeats or skips records. A long-text (`MULTILINE_MAX`) column comes back as a preview: depending on the tenant, its first 10,000 characters with `...[Truncated]` appended, or a marker starting `HasValue=true Length=N`. Read such a row again with Get Entity Record by ID (`GetEntityRecord_V3`, `recordId` the row's `Id`), which returns the whole text, and never send a preview back in an update: the stored text is replaced by it.
8. **Triggers.** Follow [trigger-authoring-guide.md](trigger-authoring-guide.md), with the entity given as in rules 1 and 2; it lands in the trigger's `with.queryParameters`. `stub` lists only `Id` in `Data.FilterFields`; list the entity's fields with `uip is triggers describe uipath-uipath-dataservice <EVENT_OPERATION> EntityTriggers_V3 --connection-id <CONNECTION_ID> -f entityScope=<SCOPE> -f <ENTITY_FIELD>=<ENTITY_NAME> --output json` (`tenantEntityName`, or `folderEntityName` plus `-f folderEntityName_folderKey=<FOLDER_KEY>`). Compare a date or datetime field as `to_number(<FIELD>) == to_number('<ISO_DATETIME>')`.
<!--skill-flavor:df-trigger-bindings-check:start-->
   After `bindings sync`, the `Property` entry's `TriggerCreateParameters` must list the entity fields, and for a folder entity its `metadata.FieldReferences` must map them to the `entity` binding; without `FieldReferences` the deployed trigger watches the entity in the original folder instead of the solution's copy, so update the CLI (`uip tools update`) and sync again.
<!--skill-flavor:df-trigger-bindings-check:end-->
9. **Joined query.** `QueryMultipleEntityRecords_V3` names two entities: `primaryTenantEntityName` / `secondaryTenantEntityName`, or for folder entities `primaryFolderEntityName` / `secondaryFolderEntityName` with their `_folderKey` companions and both `--resource-key primaryFolderEntityName=<PRIMARY_ENTITY_ID> --resource-key secondaryFolderEntityName=<SECONDARY_ENTITY_ID>` (rule 2). It requires the body fields `_joinType` (e.g. `INNER JOIN`), `_primaryEntityJoinField` and `_secondaryEntityJoinField`, and the query parameter `queryExpression`, which names each field as `<ENTITY_NAME>_<FIELD_NAME>` (e.g. `<PRIMARY_ENTITY>_<FIELD_NAME> = '<VALUE>'`), the form Studio Web's filter builder writes.

## Anti-patterns

- Do not pick a Data Fabric activity or trigger by display name or add a non-`_V3` one; filter `registry resolve` on `ObjectName` ending in `_V3`.
