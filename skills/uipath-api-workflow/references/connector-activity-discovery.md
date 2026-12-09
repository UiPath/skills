# Connector Activity Discovery

<!--skill-flavor:connector-surface-summary:start-->
How to author an Integration Service connector activity (HTTP Request, Gmail, Outlook, GitHub, Slack, Salesforce, etc.) so it renders cleanly in StudioWeb's designer and runs from the CLI. Use `uip api-workflow registry` to resolve a keyword to an activity-type GUID, then generate a ready-to-paste activity with `metadata.configuration` (`unifiedTypesCompatible: true` and `savedJitInputFieldId`), the full endpoint path, multipart declarations, and stub-computed slot/export keys derived from TypeCache and Integration Service Elements metadata.
<!--skill-flavor:connector-surface-summary:end-->

<!--skill-flavor:host-command-scope:start-->
<!--skill-flavor:host-command-scope:end-->
<!--skill-flavor:registry-auth:start-->
> The `registry` subcommand ships with `@uipath/cli`'s api-workflow tool. No separate install. Both calls require `uip login` because TypeCache and IS Elements are tenant-scoped and served live.
<!--skill-flavor:registry-auth:end-->

## Why registry discovery is required

`uip is activities list <connector-key>` exposes runtime fields but not the `uiPathActivityTypeId` and `metadata.configuration` required for StudioWeb's activity card. Without both, StudioWeb shows a block/forbidden card and cloud execution can fail. `registry resolve` supplies the activity type; `registry stub` supplies the complete activity shape.

## Discovery flow

<!--skill-flavor:discovery-flow:start-->
1. Run `uip api-workflow registry resolve "<keyword>" --output json` and select the correct activity GUID.
2. For IntSvc activities, run `uip is connections list <connector-key>`, use the unfiltered and `--all-folders` fallbacks when necessary, and run `uip is connections ping <uuid>`. A successful ping is mandatory.
3. Run `uip api-workflow registry stub <activity-type-id> [--connection-id <uuid>] [--inputs '<json>'] --output json`; then run `uip is resources describe <connector-key> <object-name> --operation <op> --connection-id <uuid> --output json` to cross-check required fields.
4. Drop `Data.Activity` into the root sequence after `WorkflowStart`, fill missing required fields, replace every placeholder, and validate.
5. For Solutions-mode IntSvc workflows, synchronize the connection resource into the Solution catalogue.
<!--skill-flavor:discovery-flow:end-->

The stub re-fetches TypeCache and IS Elements metadata, chooses Http versus IntSvc by `connectorKey === "uipath-uipath-http"`, derives the full endpoint, builds essential `metadata.configuration`, computes `SlotKey` and `ExportBucketKey`, declares `multipartParameters`, and routes `--inputs` by schema location. Inputs use flat dotted field names, bare literals, and `${...}` only for actual expressions. Unknown input fields are silently dropped.

### Step 1 — Resolve the activity

```bash
uip api-workflow registry resolve "<keyword>" --output json
```

Search is server-side (`projectType=Api`) followed by whitespace-token AND matching against `displayName`, `description`, `connectorKey`, `objectName`, and `fullName`. Use `--limit <n>` when the default maximum of 50 is insufficient. `ActivityType: "Curated"` is directly stub-able; `ActivityType: "Generic"` also requires `--object-name` and exposes an `Operation` such as `List`, `Retrieve`, `Create`, `Update`, `Replace`, or `Delete`.

If no result appears, reduce to true distinctive tokens; do not infer absence. Recover connector-first:

1. Run `uip is connectors list --filter "<product words>" --output json` and read the exact `Key`; never guess a connector key.
2. Run `uip is activities list <connector-key> --output json` to enumerate that connector's activities. Conclude that the operation is unavailable only when this list confirms it.
3. Resolve and stub using the real activity noun rather than a marketing phrase.

When several connectors expose similar names, include the connector name in the query. Do not parallelize connection lookup with resolution because the exact connector key comes from `ConnectorKey`.

### Step 2 — Verify a vendor connection (IntSvc only)

Skip this step for `uipath-uipath-http`; HTTP uses `connectionId: "ImplicitConnection"` and needs no real connection. Every other connector needs one, UiPath's own included: a Data Fabric (`uipath-uipath-dataservice`) activity sent with `ImplicitConnection` answers 404. Use the exact `ConnectorKey` from resolution.

```bash
uip is connections list <connector-key> --output json
uip is connections ping <connection-uuid> --output json
```

Choose an `Enabled` connection, preferring `IsDefault: "Yes"`. A successful ping has `Code: "ConnectionPing"`. Never author against a failed or unverified connection: `ConnectionNotEnabled` or a 404 is unusable and can cause a cloud 401.

If the filtered list is empty or its UUID fails, run both fallbacks:

```bash
uip is connections list --output json
uip is connections list --all-folders --output json
```

Search both results for the required `ConnectorKey`, try another UUID, and ping it. The unfiltered list can expose stale/orphaned records; `--all-folders` is required before concluding that no connection exists. It cannot be combined with `--folder` or `--folder-key`. Only after all three listings yield no UUID that pings successfully should you stop — see the connection-remediation note below.

<!--skill-flavor:connection-remediation:start-->
Only after the filtered, unfiltered, AND `--all-folders` listings have been exhausted (no UUID for that `ConnectorKey` pings cleanly) should you stop and have the user repair or create the connection. Both need the user's sign-in in a browser:

- Re-authenticate a broken one: `uip is connections edit <connection-uuid>` opens a browser for OAuth.
- Create one: give the user `uip is connections create <connector-key>` to run in their own terminal, where it opens a browser and waits for the consent. Run from your shell, it returns `Code: ConnectionAuthorizationPending` with `Data.AuthUrl` at once; don't hand the user that link, it expires within minutes. The command takes no folder, and after consent it prints the first connection listed for the connector, which may be an older one: find the new connection in `uip is connections list <connector-key> --output json` and check its `Folder` before using it.

Ping the new or repaired connection before stubbing. **Do NOT author a workflow against a connection that hasn't pinged successfully** — it will 401 in cloud regardless of how correct the workflow JSON is.
<!--skill-flavor:connection-remediation:end-->

### Step 3 — Stub the activity

```bash
uip api-workflow registry stub <activity-type-id> \
  [--connection-id <uuid>] \
  [--inputs '<json>'] \
  [--instance <n>] \
  [--slot-key <PascalCase>] \
  [--object-name <object>] \
  [--resource-key '<field>=<key>'] \
  --output json
```

| Flag | Required/default | Purpose |
|---|---|---|
| `<activity-type-id>` | required | `uiPathActivityTypeId` from `resolve`. |
| `--connection-id <uuid>` | IntSvc only; optional | Pinged vendor UUID. Without it, IntSvc output contains placeholders; ignored for Http. |
| `--inputs <json>` | optional, default `{}` | Flat schema field names to values; bare strings are literals and `${...}` values are expressions. |
| `--instance <n>` | optional, default `1` | Suffixes slot/export keys, such as `_2`. |
| `--slot-key <PascalCase>` | optional | Overrides the slot key only; export key remains object-name-derived. |
| `--object-name <object>` | required for Generic unless pinned | Target object used with the activity's `Operation`. |
| `--resource-key '<field>=<key>'` | optional | Saves Solution-resource picker selection metadata. |

`Data.Activity` is the one-key object to insert into the root sequence. `Data.ExportBucketKey`, not `Data.SlotKey`, is the downstream `$context.outputs.<X>` key. `Data.ResponseFields` describes output fields under `.content` for IntSvc. Warnings may indicate unavailable IS metadata (fallback `/<objectName>`, no request fields) or a missing connection ID (replace placeholders or re-stub).

#### Required-field cross-check

After every stub, read `Data.Warnings`, which names every required field the stub left empty, and the `required` flags in `Data.Parameters` (query, path, header, and multipart parameters, each with its `type`) and `Data.RequestFields` (body fields). The activity's `metadata.configuration` carries only `essentialConfiguration`, not field definitions. A parameter with a `reference`, such as LLM Call's `modelName`, takes one of the records its `reference.path` lookup returns, using the field named by `reference.lookupValue`. To see an operation's full schema, run:

```bash
uip is resources describe <connector-key> <object-name> \
  --operation <op> --connection-id <uuid> --output json
```

The first describe call without `--operation` lists available operations. For every `required: true` field, verify a value exists in the matching `queryParameters`, `pathParameters`, or `bodyParameters` block. Re-run the stub with `--inputs` or add the missing flat, bare-literal field manually. Empty parameter blocks on a non-trivial CRUD operation are suspicious. Do not complete the workflow until `Data.Warnings` names no missing required field. The one exception is a multipart string part (`body`, `RagRequest`): the stub still lists it after its required body fields are set, and the executor builds that part from `bodyParameters` (see [Multipart endpoints](#multipart-endpoints)).

<!--skill-flavor:resource-lookup-runtime:start-->
Well-known folder-name shortcuts (e.g. MS Graph's `"inbox"`, `"sentitems"`, `"drafts"`) work for `parentFolderId`-style fields at runtime, but the StudioWeb FolderPicker displays the friendly name only when the value matches a real folder ID from the lookup cache. For exact UI fidelity, fetch the real ID once by running `uip is resources run list <connector-key> <object-name> --connection-id <uuid>` against the `lookup.path` (e.g. `/MailFolders`).
<!--skill-flavor:resource-lookup-runtime:end-->

### Step 4 — Insert, replace placeholders, and validate

Insert `Data.Activity` after `WorkflowStart`. Replace every placeholder before writing the workflow:

- `<REPLACE_WITH_TARGET_URL>` in Http `bodyParameters.url`: use the target URL as a literal or `${$workflow.input.url}`.
- `<REPLACE_WITH_VENDOR_CONNECTION_UUID>` in IntSvc `with.connectionId` and `with.connectionResourceId`: use the successfully pinged UUID, preferably by re-running with `--connection-id`.

<!--skill-flavor:required-field-cloud-validation:start-->
Before validating, run the **Required-field cross-check** above — if any `required: true` field is missing from `queryParameters` / `pathParameters` / `bodyParameters`, the workflow will run locally but fail in cloud (or worse — the StudioWeb FolderPicker / lookup picker will mark the field as invalid without a clear error).
<!--skill-flavor:required-field-cloud-validation:end-->

<!--skill-flavor:validate-and-run:start-->
Then validate by running:

```bash
uip api-workflow run ./my-workflow.json --output json
```

Do not use `--no-auth` for IntSvc. It requires `uip login`; `--no-auth` is valid for a public Http activity using `ImplicitConnection`.
<!--skill-flavor:validate-and-run:end-->

<!--skill-flavor:solution-metadata:start-->
### Step 5 — Solutions-mode IntSvc connection synchronization

Skip this step for Http (`call: "UiPath.Http"`, connector `uipath-uipath-http`), activities without connections, and standalone projects with top-level `project.json` and no `Solution/` wrapper.

For a Solution layout (`Solution/<ProjectName>/Workflow.json`), every vendor connection must exist in the Solution catalogue and per-user debug overwrites. Run:

```bash
uip api-workflow bindings sync --workflow Solution/<ProjectName>/Workflow.json --output json
uip solution resources refresh --solution-folder Solution --output json
```

`bindings sync` emits `bindings_v2.json`, derives one connection binding per UUID, and preserves existing solution-resource bindings when IS is unreachable. `solution resources refresh` reads project bindings, writes catalogue resources and `Solution/userProfile/<guid>/debug_overwrites.json`, requires `uip login`, and is idempotent.

If offline hand-authoring is unavoidable, write `Solution/resources/solution_folder/connection/<connector-key>/<connection-name>.json`, starting from [assets/templates/solution-connection-resource-template.json](../assets/templates/solution-connection-resource-template.json). Use the exact connection `Name`, `ConnectorKey`, `ConnectorName`, connector version from `essentialConfiguration.connectorVersion` (or `"1.0.0"` if unparseable), pinged UUID as `resource.key`, and the existing resource folder's `folders[0].fullyQualifiedName` (default `"solution_folder"`). The key must equal both workflow connection IDs and the binding key. Write one file per unique UUID. Do not hand-author `bindings_v2.json` or debug overwrites when the CLI commands are available.
<!--skill-flavor:solution-metadata:end-->

## Http versus IntSvc

| Connector key | Kind/call | Connection | Endpoint |
|---|---|---|---|
| `uipath-uipath-http` | Http / `UiPath.Http` | `ImplicitConnection` | `/http-request` |
| Any vendor key | IntSvc / `UiPath.IntSvc` | Pinged UUID | Full IS Elements path |

Never use Http kind with a vendor UUID, the simple `call: "http"` form, or a vendor URL in place of the IS endpoint. The HTTP-passthrough variant with `bodyParameters.targetConnector` is not generally available and requires a specially authorized HTTP connection.

### Http kind

`with.method` is always `POST`; `with.endpoint` is always `/http-request`. Put the actual request in `bodyParameters`: `authentication` (`"manual"` or `"connector"`), actual `method`, `url`, `headers`, `body`, and other inputs. Output is an envelope; use `Data.ExportBucketKey`, then `.content`, `.statusCode`, `.headers`, etc.

Set a JSON `body` to the object, e.g. `"${{ <FIELD>: $workflow.input.<INPUT_NAME> }}"` or `"${$context.outputs.<ACTIVITY>}"`, never to a `JSON.stringify(...)` string: the activity JSON-encodes `body`, so a string arrives as a quoted JSON string (`"{\"<FIELD>\":...}"`) that an API expecting an object rejects.

Example: stub the HTTP Request activity with `--inputs '{"url":"https://api.example.com/facts/random","method":"GET"}'`.

<!--skill-flavor:http-example-execution-proof:start-->
Against a live endpoint, `uip api-workflow run --no-auth` on the resulting workflow returns `statusCode: 200` with the parsed response body under `content`. StudioWeb's designer renders the activity as the unified HTTP Request card. See [../assets/templates/connector-call-example.json](../assets/templates/connector-call-example.json) for a complete stub-generated workflow.
<!--skill-flavor:http-example-execution-proof:end-->

### IntSvc kind

Use the vendor key, pinged UUID in both connection fields, IS method, full IS endpoint, and schema-derived `queryParameters`, `pathParameters`, `bodyParameters`, and optional `multipartParameters`. Do not supply a vendor API URL; the connector and IS proxy perform that routing.

Data Fabric (`uipath-uipath-dataservice`) has its own rules: see [Data Fabric (Data Service)](#data-fabric-data-service).

### Generic activities

Run:

```bash
uip is resources list <connector-key> --connection-id <uuid> --output json
uip is resources describe <connector-key> <object-name> --connection-id <uuid> --operation <Op> --output json
uip api-workflow registry stub <activity-type-id> --object-name <object-name> --connection-id <uuid> --output json
```

Generic activities require `--object-name` unless the definition pins one, and require IS metadata to resolve verb and path; unlike Curated activities they hard-fail when metadata is unavailable or the object lacks the operation. Operation casing is normalized to lowercase in `metadata.configuration`. Prefer Curated activities because Generic operations are auto-generated and less thoroughly verified. Inspect describe metadata for path-parameter formats; on a 404, cross-check with the path-parameter diagnostic below, then fall back to a Curated activity or Http kind.

<!--skill-flavor:export-bucket-stability:start-->
- **Slot key carries the operation; export bucket does not**: slot `ListUserRepos_1`, export bucket `user_repos_1` (objectName-based, like every Curated example). The bucket intentionally matches the platform's own derivation — solution reconcile (`uip solution resources refresh`) regenerates `Workflow.json` and recomputes export buckets from the object name, so a divergent bucket would be renamed on regeneration. As always, copy `Data.ExportBucketKey` verbatim; and after ANY external rewrite of `Workflow.json` (reconcile, designer save), re-check that downstream `$context.outputs.<X>` reads still match the on-disk `export.as` keys — `validate` cannot catch dangling output references; they surface only at run time as `undefined`.
<!--skill-flavor:export-bucket-stability:end-->
<!--skill-flavor:generic-resource-runtime-diagnostic:start-->
- **Path-parameter value formats are connector-specific.** `Retrieve`/`Update`/`Delete` endpoints take an id path param (e.g. `/repos/{repo}`) and the expected value format (name vs full name vs numeric id) varies and is sometimes wrong in the connector's own metadata — `uip is resources describe` shows the parameter's description and lookup hints. If the run 404s, cross-check by executing the same operation via `uip is resources run get <connector-key> <object-name> --connection-id <uuid> --query <param>=<value>`; if that also 404s, the connector's auto-generated metadata is broken upstream — pick a Curated activity or the Http kind instead.
<!--skill-flavor:generic-resource-runtime-diagnostic:end-->

<!--skill-flavor:solution-resource-fields:start-->
## Solution resources as activity fields

For fields referring to a process, queue, asset, or other Solution resource, use the resource **name** in runtime parameters and the resource **key** in picker metadata:

```bash
uip api-workflow registry stub <activity-type-id> \
  --connection-id <uuid> \
  --inputs '{"<resource-field>":"<resource-name>"}' \
  --resource-key '<resource-field>=<resource-key>' \
  --output json
```

Read the name and key from the corresponding Solution resource file. `Data.SolutionResourceFields` identifies these fields. Do not put the key in `--inputs` or the name in `--resource-key`. Deployment bindings are produced by `bindings sync`; picker display uses `savedResourceSelections`; the referenced resource must be deployed and visible to the connection.
<!--skill-flavor:solution-resource-fields:end-->

Every field in `Data.SolutionResourceFields` needs its `--resource-key`. `stub` still succeeds without one and only warns that the picker was configured without its resource, and `validate` passes, but Studio Web shows that picker empty: re-stub with the key whenever that warning appears.

## Response shape and field rules

Both Http and IntSvc outputs are envelopes: `{ statusCode, statusText, headers, ok, request, content, vendorProcessingTimeMs }`, plus `page` on a paged IntSvc list ([paging](#paging-list-and-search-results)). Read payloads under `.content`; IntSvc list payloads may be arrays directly, not `.content.value[]`. Inspect `optionalConfiguration.fieldsContainer.outputJsonSchema`: `type: "object"` means a single item; `type: "array"` means a list. Local CLI may return `content` as a JSON string while cloud returns a parsed value; normalize defensively in scripts. Use optional chaining and log the full output once if the expected shape is absent.

### Rule (a) — flat dotted keys

`bodyParameters`, `queryParameters`, and `pathParameters` must use exact flat schema names such as `message.subject` and `message.body.content`. Do not nest objects; StudioWeb's deserializer does not recurse and will drop nested fields on save.

### Rule (b) — bare connector literals

Connector parameter literals are bare (`"hi"`), not `${'hi'}`. Actual references remain `${$context...}`. This is opposite the Assign/Response/If literal-wrap rule 5. Pass bare strings through `--inputs`.

### Rule (c) — preserve both computed keys

Use `Data.SlotKey` for the activity key in `do` and `Data.ExportBucketKey` for `$context.outputs.<X>` and `export.as`. They may differ (HTTP Request: slot `HttpRequest_1`, export bucket `http_request_1`); never reconstruct or rename either. If renaming a slot, leave the export key unchanged. Re-stub with `--instance 2` for another instance rather than copying keys.

### Rule (d) — use the full endpoint

Use the IS Elements endpoint, which may include a hub prefix. `/<objectName>` is only a degraded fallback when `IsEnrichmentAvailable` is false; re-stub after IS access returns or inspect `uip is resources describe`.

## Paging list and search results

Data Fabric queries page by `start` and `limit` instead: see [Data Fabric](#data-fabric-data-service), rule 7.

IntSvc list and search activities that take a `nextPage` parameter return one page per call. Studio Web hides `nextPage` and page size from users and offers "Max records" instead; do the same where the runtime allows it:

1. **Let the runtime page a GET.** When the stub's `with.method` is `GET` and `.content` is an array, add `"maximumRecordsReturned": -1` to the stub's `with` object, next to `queryParameters`, and keep every other stub field as emitted. `-1` fetches every record into one list, so use it when the query bounds the result; a positive number caps the total. The stub does not emit the field and `--inputs` drops it, so add it by hand, as a literal number: the runtime does not evaluate an expression there, and a value it cannot parse turns paging off. The runtime requests the pages itself and returns one list in `.content`. For any other method it only truncates the first page to the cap, so loop instead.
2. **Otherwise loop on `.page`.** Loop when the method is not `GET` or when each page needs its own processing, and leave `maximumRecordsReturned` unset on that activity: runtime paging or truncation removes the paging headers, so `.page` disappears. After each call, read `$context.outputs.<ExportBucketKey>.page`, which is `{ hasMorePages, nextPageToken }`. The runtime adds it when the response has both paging headers, `.content` is an array, and the token is not the end-of-results cursor; `hasMorePages` mirrors the `elements-has-more` header. Pass `page.nextPageToken` as the next call's `queryParameters.nextPage` (`uip api-workflow registry stub <activity-type-id> --connection-id <uuid> --inputs '{"nextPage":"${$context.variables.nextPage}"}' --output json` puts the reference in place), and stop when `.page` is absent or `page.hasMorePages` is false. If `.content` is not an array, there is no `.page`: send `headers['elements-next-page-token']` and stop when `headers['elements-has-more']` is not `"true"`.
3. **Never decide on the raw `elements-next-page-token` header.** It is present on every page, including the last, where it decodes to `providerNextPage: "DONE"`. Sending it back returns the first page again or empty pages, so a loop on header presence never ends.
4. **Do not stop on a short page.** Vendors may return fewer items than the page size while more remain.
5. **Cap a manual loop.** Keep a page cap in the `doWhile` condition. When the loop ends with the cap reached and more pages remaining, fail the run with a clear error instead of returning partial data.

The Studio Web designer manages `nextPage` itself and can drop it from the activity when it saves. It keeps `maximumRecordsReturned` only on List operations that take `nextPage`, where it shows "Max records"; `uip is resources describe` lists an object's operations. In a workflow edited in Studio Web, prefer `maximumRecordsReturned`, and after a designer save check that the paging field is still on the activity.

Manual loop shape: [control-flow-patterns.md](control-flow-patterns.md#11-paging-a-connector-list-or-search).

## Multipart endpoints

The stub detects `parameters[].type === "multipart"` and emits both flat `bodyParameters` and `multipartParameters`, commonly including `{ "name": "body", "dataType": "string" }` and a file part. Keep `multipartParameters` even without an attachment: the executor JSON-stringifies the entire `bodyParameters` object into the string part and expects file references in file parts. Removing the declaration causes `400 "Unable to parse multipart body"`.

## Model calls (UiPath GenAI Activities)

Call a model through the `uipath-uipath-airdk` connector (UiPath GenAI Activities) with **Content Generation**: `registry resolve "Content Generation"`, then `stub --inputs '{"prompt": "...", "instruction": "..."}'`.

- **Request.** `prompt` is required; `instruction`, `max_tokens`, and `temperature` are optional, and so is the query `modelName`. The activity is multipart: keep the stub's `multipartParameters` as emitted and set the fields in `bodyParameters`. The executor builds the `RagRequest` part from `bodyParameters` and ignores a `value` set on that part, so do not assemble the request JSON yourself. To attach a file, name `file` in `--inputs` and keep the `value` expression the stub writes on the `file` part.
- **Answer.** Read `$context.outputs.<ExportBucketKey>.content.text`; `.content.choices[0].message.content` holds the same text. [assets/templates/genai-model-call-example.json](../assets/templates/genai-model-call-example.json) is a working example.
- **Structured answers.** Ask for JSON only in `instruction`, then parse `.content.text` in a JavaScript activity: strip a leading code fence (```` ```json ````) and the closing one, `JSON.parse`, and fall back when parsing fails. Return the parsed object from the script, not the raw text.
- **LLM Call** (`POST /v1/llmCall`) is not in `registry resolve`'s index, so do not choose it for new work. When a workflow already uses it, it needs the query `modelName`, or the call fails with HTTP 400; the parameter's `reference.path` (`/getLlmCallModels`) lists the tenant's models, and a record's `model` is the value. With `outputSchema`, the schema's root must be `type: "object"`; an array root also fails with HTTP 400. It returns the parsed object in `.content.output`.

## Data Fabric (Data Service)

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
5. **Query filter.** `queryExpression` is CEQL: `field = value`, `!=`, `>`, `>=`, `<`, `<=`, `contains`, `LIKE`, `AND`, `OR`, `IS NULL`; strings and dates in single quotes, dates as ISO 8601 `YYYY-MM-DD`. OData operators such as `eq` fail with HTTP 400. Sort with the body field `_sortFieldName` (an entity field name; listed in `Data.HiddenRequestFields`) and the query parameter `isAscending`. Keep each field where `stub` writes it: a field moved between `queryParameters` and `bodyParameters` is silently ignored, so a moved filter returns every row. `stub` warns that Studio Web hides `_sortFieldName`; that warning is expected. `ORDER BY` inside `queryExpression` is ignored, and a query of only `ORDER BY` fails with HTTP 500. Page with `start` and `limit` (at most 1000).
6. **Files.** The body field `_fieldName` names the entity's file field. Upload also takes the file in the multipart `file` part; file values are references, see [files-and-base64.md](files-and-base64.md). On a folder entity, Upload and Delete File `stub` warn that the design action returned no fields; that warning is expected.
7. **Query results.** The answer's `content` is a bare array of rows, the entity's own columns under their names and the system fields in PascalCase (`Id`, `CreateTime`, `UpdateTime`, `CreatedBy`, `UpdatedBy`, `RecordOwner`). One call returns at most 1000 rows, so a full read pages: loop on `start` with `limit` 1000, and set `_sortFieldName` to a field that never changes, such as `Id`, or a page repeats or skips records. A long-text (`MULTILINE_MAX`) column comes back as a preview: depending on the tenant, its first 10,000 characters with `...[Truncated]` appended, or a marker starting `HasValue=true Length=N`. Read such a row again with Get Entity Record by ID (`GetEntityRecord_V3`, `recordId` the row's `Id`), which returns the whole text, and never send a preview back in an update: the stored text is replaced by it.
8. **Triggers.** Follow [trigger-authoring-guide.md](trigger-authoring-guide.md), with the entity given as in rules 1 and 2; it lands in the trigger's `with.queryParameters`. `stub` lists only `Id` in `Data.FilterFields`; list the entity's fields with `uip is triggers describe uipath-uipath-dataservice <EVENT_OPERATION> EntityTriggers_V3 --connection-id <CONNECTION_ID> -f entityScope=<SCOPE> -f <ENTITY_FIELD>=<ENTITY_NAME> --output json` (`tenantEntityName`, or `folderEntityName` plus `-f folderEntityName_folderKey=<FOLDER_KEY>`). Compare a date or datetime field as `to_number(<FIELD>) == to_number('<ISO_DATETIME>')`.
<!--skill-flavor:df-trigger-bindings-check:start-->
   After `bindings sync`, the `Property` entry's `TriggerCreateParameters` must list the entity fields, and for a folder entity its `metadata.FieldReferences` must map them to the `entity` binding; without `FieldReferences` the deployed trigger watches the entity in the original folder instead of the solution's copy, so update the CLI (`uip tools update`) and sync again.
<!--skill-flavor:df-trigger-bindings-check:end-->
9. **Joined query.** `QueryMultipleEntityRecords_V3` names two entities: `primaryTenantEntityName` / `secondaryTenantEntityName`, or for folder entities `primaryFolderEntityName` / `secondaryFolderEntityName` with their `_folderKey` companions and both `--resource-key primaryFolderEntityName=<PRIMARY_ENTITY_ID> --resource-key secondaryFolderEntityName=<SECONDARY_ENTITY_ID>` (rule 2). It requires the body fields `_joinType` (e.g. `INNER JOIN`), `_primaryEntityJoinField` and `_secondaryEntityJoinField`, and the query parameter `queryExpression`, which names each field as `<ENTITY_NAME>_<FIELD_NAME>` (e.g. `<PRIMARY_ENTITY>_<FIELD_NAME> = '<VALUE>'`), the form Studio Web's filter builder writes.

## Editing after stubbing

Edit only values inside `with`; leave `metadata`, including `metadata.configuration`, exactly as `stub` wrote it. Studio Web restores the activity from it, and an activity without its `objectName` does not open. To change the entity, operation or a picker, re-stub. Use exact schema names, flat dotted keys, bare literals or real `${$context...}` expressions, and re-ping any replacement connection before changing both connection fields. Preserve the emitted export key. Re-stub with `--instance <n>` for additional instances. After reconcile or designer save, re-check downstream output references against the on-disk `export.as` keys.

## Limits

1. **Triggers are a different flow.** `"CuratedTrigger"` / `"GenericTrigger"` live in a separate catalog (`resolve --kind trigger`) and stub into `call: "UiPath.IntSvcEvent"` plus an `EventTrigger` binding — see [trigger-authoring-guide.md](trigger-authoring-guide.md). Other event-shaped flavors (`"CuratedWaitFor"`, `"GenericWaitFor"`, `"GenericPersistence"`, …) are rejected with `Activity type 'X' is not supported` — escalate to manual authoring.
2. `stub` does not validate `--inputs`; unknown fields are silently dropped. Check the IS schema.
3. Subsequent designer saves can re-introduce Response-activity mangling; see [troubleshooting.md](troubleshooting.md#object-valued-response-gets-corrupted-fields-evaluate-to-literal-expression-text).

<!--skill-flavor:registry-auth-limit:start-->
4. **Login is required for `resolve` and `stub`.** Both hit live tenant endpoints (TypeCache and IS Elements). `uip api-workflow run --no-auth` still works for the resulting workflow if it only uses Http kind with `ImplicitConnection`; IntSvc kind always needs auth at run time.
<!--skill-flavor:registry-auth-limit:end-->

## Anti-patterns

- Do not guess connector keys, activity GUIDs, endpoints, metadata, connection UUIDs, or Solution folder names; read them from CLI output and existing project metadata.
- Do not skip `uip is connections ping`, proceed after a failed ping, or trust only the filtered connection listing.
- Do not use Http kind for vendor activities, `call: "http"`, or a vendor URL in place of the IS endpoint.
- Do not read IntSvc output at the root; use `.content` and `Data.ExportBucketKey`.
- Do not nest connector fields or wrap connector literals as `${'literal'}`.
- Do not remove `multipartParameters` from multipart operations.
- Do not hand-roll paging on the `elements-next-page-token` header or stop on a short page; set `maximumRecordsReturned` on a GET list, or loop on `.page` until it is absent or `hasMorePages` is false.
- Do not leave `<REPLACE_WITH_VENDOR_CONNECTION_UUID>` or any `<REPLACE_WITH_*>` placeholder in a generated workflow; stop and ask the user if no working UUID or URL is available.
- Do not skip the required-field cross-check.
- Do not pick a Data Fabric activity or trigger by display name or add a non-`_V3` one; filter `registry resolve` on `ObjectName` ending in `_V3`.

<!--skill-flavor:required-field-antipattern:start-->
- **Do NOT trust `registry stub`'s `queryParameters` / `pathParameters` / `bodyParameters` as complete.** After every stub call, read the stub output's `Data.Warnings` and the `required` flags in `Data.Parameters` and `Data.RequestFields` (or cross-check via `uip is resources describe <connector-key> <object-name> --operation <op> --connection-id <uuid> --output json`) and fill in anything required that's missing; see [Required-field cross-check](#required-field-cross-check). Symptom of skipping: workflow runs locally on stale defaults, fails in cloud with a 4xx, or the StudioWeb properties panel marks the field invalid without a clear error.
<!--skill-flavor:required-field-antipattern:end-->

<!--skill-flavor:solution-metadata-antipattern:start-->
- **Do NOT skip the Solution catalogue sync in Solutions-mode projects.** Two files MUST exist: the catalogue resource (`Solution/resources/solution_folder/connection/<connector-key>/<name>.json`) AND the per-user debug overwrites (`Solution/userProfile/<guid>/debug_overwrites.json`). Without both, the properties panel flags the activity with "to debug this resource, select a connection for it from the resource definition page" and clicking the activity nulls `with.connectionId`. Run `uip api-workflow bindings sync --workflow <Workflow.json>` followed by `uip solution resources refresh --solution-folder <path>` to write both. See [Step 5](#step-5--solutions-mode-intsvc-connection-synchronization).
<!--skill-flavor:solution-metadata-antipattern:end-->
