# Integration Service Connectors

*Exact signatures, fields, and defaults: `connector()`.*

Call a curated or generic Integration Service operation.

**Some Data Fabric entity operations are Integration Service connector actions.**
"Data Fabric" and "Data Service" name one product; the tenant displays connector key `uipath-uipath-dataservice` as *UiPath Data Fabric*.
CRUD is NATIVE: `core.datafabric.*` has `dataFabricRead()`, `dataFabricCreate()`, `dataFabricUpdate()`, and `dataFabricDelete()`; read covers filters, paging, and sort.
Route here only get-by-id when the whole long-text value is needed (native reads, including `Id` filters, return a 10,000-character preview), file record fields, and Record Created / Updated events; see [`data-fabric.md`](data-fabric.md).

Signatures:

- `connector(descriptor, inputs, opts?)`, the descriptor imported from the typed module `prepare` generates (`./registry/connector/<key>`).
- `connector(key, action, inputs?, { connection, folder, object?, version? })`.
  Always give `connection` and `folder`, by their real names ([registry-loop.md](registry-loop.md#names-not-labels)): a call without them compiles to a node with no connection, and `check` says nothing.

```ts
.step('issue', connector('uipath-atlassian-jira', 'get-issue',
  { issueId: input('issueId'), project: 'IN', issuetype: 'Task' },
  { connection: '<CONNECTION_NAME>', folder: '<FOLDER_NAME>' }))
```

## At a glance

Call a curated or generic operation through a generated descriptor or a key/action pair.
Use connector `uipath-uipath-dataservice` for file record fields, Record Created/Updated events, or scenarios naming the connector; record CRUD is native ([Data Fabric](data-fabric.md)).
Discover tenant-specific fields and ids, and preserve every scenario-named input.

**The loop, the names, and every `registry prepare` form: [`registry-loop.md`](registry-loop.md).**

## Author first: `check` names every prepare you owe

Authoring never waits on `prepare`, and no discovery command precedes the source except the search that chooses the node:

1. **Search** and read the operation page ([Discovering operations](#discovering-operations-and-fields)).
2. **Author** the intended fields, `lookup()` tokens for ids, and `{ object: '<name-as-the-task-said-it>' }` for a generic operation.
3. **Run** `uip maestro flow check .flow-sdk/<Name>.flow.ts`.
   Each finding carries a `fix` line.
   `LOOKUP_UNRESOLVED`, `LEDGER_ROW_MISSING`, `CONNECTOR_OBJECT_UNPREPARED`, and `FIELDS_UNPREPARED` print the `registry prepare` command that fills the gap.
   `CONNECTOR_NOT_IN_LIBRARY` (the lock has no entry for the node type) prints `registry prepare <node type>`.
   `CONNECTOR_OBJECT_REQUIRED` and `CONNECTOR_OBJECT_NOT_GENERIC` mean the operation itself does not resolve; no prepare fixes them.
   Edit the source and re-run `check`:
   - `CONNECTOR_OBJECT_REQUIRED`: add `{ object: '<name>' }`; the message lists the objects.
   - `CONNECTOR_OBJECT_NOT_GENERIC`: remove `object` from a single, non-generic operation.
   - `CONNECTOR_INPUT_UNKNOWN` names the inputs the operation has: fix the name, or `prepare --refresh` when the operation changed.
     `CONNECTOR_INPUT_MISSING` names a required input you left out.
4. **Run each printed command**, then `check` again, then `compile`.

## Three contracts to settle before authoring

1. Runtime strings use `tmpl`, not `js`: ``where: tmpl`invoiceNumber = '${input('invoiceNumber')}'` `` builds a string; ``js`invoiceNumber = '${input('invoiceNumber')}'` `` evaluates to only the assigned value.
   See [Structured filters](#structured-filters-ceql).
2. Schema-dynamic fields need a prepared field list; parent values alone are not enough.
   Run the `registry prepare ... -f <parent>=<value>` command that `check` or the page prints, with every parent.
   See [the parent-field loop](#schema-dynamic-operations-the-parent-field-loop).
3. Paged reference lookups use exactly `nextPage`: when `Pagination.HasMore` is true, pass `Pagination.NextPageToken` as `--query 'nextPage=<token>'`; never use `page`, `pageToken`, or `nextPageToken`.
   See [Finding a value by hand](#finding-a-value-by-hand).

## Discovering operations and fields

Search the family's registry, then read the operation's page:

```bash
uip maestro registry search 'send email'
uip maestro registry prepare uipath.connector.uipath-microsoft-outlook365.send-email
uip maestro registry describe uipath.connector.uipath-microsoft-outlook365.send-email
```

- `search` answers from the optional connector library when one is cached and otherwise from the tenant's Flow registry; a row from the library carries a `markdownPath` page you may read before preparing.
  Which one answered is the result's `source`.
- `describe` prints the page from the lock, so the entry must be prepared first (`REGISTRY_DESCRIBE_NOT_PREPARED` prints the command).
  The page lists the inputs with their types, whether each is required, where it goes (query, path, body), and whether it is a lookup; the parent fields that select a field set; the outputs; the lookup commands; and an example that compiles.
  Write the call the way the example does.
- The lock holds the entry in `.flow-sdk/registry/connector/<key>/`.
  Import the generated descriptor from the source's own folder, with no extension:

```ts
import { SendEmail } from './registry/connector/uipath-microsoft-outlook365';
```

  A plain key/action call needs no import: `check` and `compile` find the operation in the lock by key.
- **`uip maestro registry` is not `uip maestro flow registry`.**
  The first runs the installed builder package (`search`, `describe`, `prepare`, `pull`, `path`) and reads the project's lock; the second is `uip`'s own node catalog (`pull`, `search`, `get`, `list`) for node types such as `uipath.core.function` and `uipath.core.agent.<name>`.
  A connector is found by the first; a published process, agent, or function by the second.
  A miss in one is not evidence about the other, except a tenant's own connector ([below](#a-tenants-own-connector)).
- When `check` rejects a connection-specific field or reports `FIELDS_UNPREPARED`, run the command it prints; do not guess or edit the emitted flow.
  It needs a live Integration Service connection and a logged-in `uip`; otherwise author only the fields the page lists.

### A generic operation names its object

A generic operation (`list-records`, `insert-record`, `update-record`) has no fields until one object is described through a connection.
Write the object as the task said it and let `check` print the command:

```ts
.step('users', connector('uipath-servicenow-servicenow', 'list-records',
  {}, { connection: '<CONNECTION_NAME>', folder: '<FOLDER_NAME>', object: 'acr_user' }))
```

```bash
uip maestro registry prepare <connector-key> --action <operation> --object '<object>' --connection '<name>' --folder '<name>'
```

`--object` matches exact, then case-insensitive API or display names, narrowed to objects that support the action's verb.
Several matches are refused with API name, display name, and operations; `Custom: yes` marks tenant-only objects, and a task that says "custom" means one of those rows.
Pick by the task's wording, or present the candidates and let the user choose, never pick for them, then re-run with the chosen name.
`OBJECT_NOT_FOUND` means the object is not on that connection; report it.
Do not use `uip is resources list` plus `--output-filter` to find it.

## A tenant's own connector

A connector published to one tenant (key `custom-<ORG>-<NAME>`, built with `uip is connectors builder`) is never in the connector library: `uip maestro registry search` can answer `"total": 0` for it.
That is not a reason for `http()`.

1. Find its nodes in the tenant registry.
   The action is the last segment of `NodeType`: `uipath.connector.custom-<ORG>-<NAME>.list-voices` gives `list-voices`.

   ```bash
   uip maestro flow registry search '<CONNECTOR_KEY>' --output json
   ```

2. Prepare each operation the flow uses, from the project folder.

   ```bash
   uip maestro registry prepare uipath.connector.<CONNECTOR_KEY>.<ACTION>
   ```

3. Write each with `connector('<CONNECTOR_KEY>', '<ACTION>', inputs, { connection, folder })` or the imported descriptor.

## Structured filters (CEQL)

List operations accept a server-side filter parameter, usually `where`, sometimes `q`.
A runtime filter, built with `tmpl`, is a plain string the runtime resolves:

```ts
connector('uipath-microsoft-azureactivedirectory', 'list-groups',
  { where: tmpl`displayName = '${input('groupName')}'` },
  { connection: '<CONNECTION_NAME>', folder: '<FOLDER_NAME>' })
```

- CEQL spelling: `=` `!=` `<` `<=` `>` `>=`, `Contains`, `Starts With`, `Ends With`, `Like`, their `Not` forms, and `Is Null` / `Is Not Null`; combine with `AND` or `OR`, parenthesise to nest, and never mix `AND` and `OR` at one level.
- A column is written bare (`accountNumber = 'ACC123'`); a quoted token is a VALUE.
  Double quotes mark a column reference.
  `eq`, `ne`, `gt`, `ge`, `lt`, and `le` are OData and are rejected by the service (a tenant-side `Integration Services bad request`).
- **Not built in this preview: the designer's filter tree.**
  The SDK writes the query and writes `savedFilterTrees: null`, so Studio Web shows no tree for the step, and product `validate` can refuse a literal (non-`tmpl`) filter that has no tree.
  A runtime (`tmpl`) filter is exempt, so write the filter with `tmpl` even for constant text.
  When the task asks for the tree as a separate file, report it as not available from this SDK.

## Schema-dynamic operations: the parent-field loop

For `loadByDefault`, dependent dropdowns, and `customFieldsRequestDetails`, the static definition is not enough.
The operation page's "Resolving the field set" section lists the parent fields; `check` reports `FIELDS_UNPREPARED` (a warning) once every parent value in the call is a known text.
Run the printed command with every parent value:

```bash
uip maestro registry prepare uipath-atlassian-jira --action create-issue \
  -f fields.project.key=<PROJECT_KEY> -f fields.issuetype.id=<ISSUE_TYPE_ID> \
  --connection '<CONNECTION_NAME>' --folder '<FOLDER_NAME>'
```

- A parent field is any input whose `reference.path` holds a `{placeholder}` naming another field; resolve the field a placeholder names first (`fields.project.key` before `fields.issuetype.id`).
- A missing parent is refused (`FIELDS_PARENT_MISSING` names it); a value the connection does not hold passes silently and yields only the parent fields, so treat "I passed `-f` and still got only the parents" as a wrong value, never as "this operation has no other inputs".
- Values are parent-scoped (Jira `Task` is one id in one project and another in a second): never copy ids between projects, connections, or tasks.
  Standard `summary` and `description` are portable; custom fields may not be.
- Do not substitute manual `uip is resources run list` lookups for the prepare, and never work around a refusal with `rawNode`, an edit of the emitted flow, or a hand-written lock file; each produces a node the platform cannot run.
- Data Service (`uipath-uipath-dataservice`) actions such as `create-entity-record` read the entity's schema over `tenantEntityName`; the fix is always the entity name:

  ```bash
  uip maestro registry prepare uipath-uipath-dataservice --action create-entity-record \
    -f tenantEntityName='<ENTITY_NAME>' --connection '<CONNECTION_NAME>' --folder '<FOLDER_NAME>'
  ```

Preparation needs a live connection (or the saved files of [offline inputs](registry-loop.md#offline-inputs)).
For explicitly offline evidence without connection-specific fields, author only the fields the page lists as static; if none are listed pass `{}`.
Offline evidence then proves operation identity and routing, not payload or dispatch.
Prefer curated operations.
For a raw call the curated surface lacks, use the managed HTTP node (`core.action.http.v2`) with the connector's connection and `targetConnector: '<connector-key>'` ([http.md](http.md)).

### File uploads are multipart Flow inputs

When an operation takes a file, pass the upstream file as a connector input:

```ts
.step('send', connector('uipath-microsoft-outlook365', 'send-email', {
  'message.toRecipients': 'ops@example.test',
  'message.subject': 'Weekly report',
  file: input('report'),
}, { connection: '<CONNECTION_NAME>', folder: '<FOLDER_NAME>' }))
```

The compiler emits `multipartParameters`; `uip is resources run` has no multipart flag and is not the execution surface.
Only a **file** part is an input.
String-typed parts (Teams `body`, Gmail `body`, GenAI `RagRequest`) are containers: pass body fields (`'body.content'`, `Body`, `prompt`), never the part itself.
A file value that is not a file reference, a text, or a typed value is refused by name.
A file part inside a prepared field list, and an operation whose required upload sits in a dynamic field set, are not built in this preview: use the managed HTTP node or report the gap.

## Resolving connection-scoped reference values

Lookup fields store ids, not display names.
The page marks a field `lookup: <collection>`; write the name you know and let `prepare` resolve it once:

```ts
import { SendMessageToChannel } from './registry/connector/uipath-salesforce-slack';

channel: lookup(SendMessageToChannel, 'channel').byName('<CHANNEL_NAME>')
// the string form, with no import:
channel: lookup('uipath-salesforce-slack', 'send-message-to-channel', 'channel').by('name', '<CHANNEL_NAME>')
```

- `lookup(Descriptor, field).<helper>(value)` takes the helpers the page lists for the field (`.byName`, `.byId`, `.byEmail`, `.byRealName`, ...) and `.by(name, value)`.
  The string form takes `.by(name, value)` only; an alias such as `.byEmail` there is refused (`LOOKUP_UNKNOWN_ALIAS`).
  The names a field can match on are in the page's "matches on" column; any other is `LOOKUP_UNKNOWN_MATCH_KEY`.
- A list input takes one token per element, with the element path: `lookup('<key>', '<operation>', 'users[*]').by('name', '<NAME>')`, or the same inside a list literal.
- **An identity field is a plain input.**
  Where the value you know is the value sent (the page shows the field with no `lookup:`), write the literal and no `lookup()`; `--resolve` on it is refused (`RESOLVE_FIELD_NO_LOOKUP`).
- A name need not be unique (two Slack users can share a real name): `prepare` refuses several different answers (`RESOLVE_AMBIGUOUS`) and lists them, so use `.byId(...)` when two may share it.
  Slack omits `profile.email` unless the connection's app may read emails, so an e-mail match can find no one; match on a name or the id.
- `check` reports each unresolved token as `LOOKUP_UNRESOLVED` with the exact command:

```bash
uip maestro registry prepare uipath-salesforce-slack --action send-message-to-channel \
  --resolve 'channel:name=<CHANNEL_NAME>' --connection '<CONNECTION_NAME>' --folder '<FOLDER_NAME>'
```

- The connection row must exist first (`LEDGER_ROW_MISSING`'s command).
  `--resolve` is answered on the connection the ledger holds for the two names; `LOOKUP_CONNECTION_MISMATCH` means a token was resolved on a different connection than the node uses: resolve again on this one.
- A lookup that `--resolve` does not list needs its collection as a file: the page prints the exact `uip is resources run list ...` command and the `--records <field>=<file>` form.
- A resolved id is recorded in the ledger (`resolved.json`) and written into the artifact by `compile`; the artifact holds the ids only, and `decompile` prints them as literals.
- A runtime expression in a lookup field is sent as is; a literal id typed in a source is written as given and is correct only for the connection it came from.
- Resolve a required lookup field you have no value for with its helper, never from a look-alike input.
  Run `check` before `compile` so the one expensive prepare call is last.

<!--skill-flavor:connection-user:start-->
**When the task names nobody for a person-shaped required field** (`reporter`, `requester`, `owner`), use the connection's own user: take the account from `uip login status` and resolve by **display name**.
Search only names declared by the field's "matches on" list.
Jira user search hides e-mail addresses, so an e-mail match returns nothing while a display-name match finds the user.
<!--skill-flavor:connection-user:end-->

A folder-tree lookup (OneDrive's `referenceID` by `FullName`) matches a bare name only at the top or one level below; deeper paths start at the root picker's top entry, not drive root:

```ts
referenceID: lookup(DownloadFile, 'referenceID').by('FullName', 'OneDrive/<folder>/<file>')
```

Expect a walk to take four to six minutes; a wrong first segment fails quickly, but a wrong file name fails only after the walk, naming its stopping segment.
Confirm the name first with `uip is resources run list uipath-microsoft-onedrive EventFolderPicker --connection-id <connection-id> --query '{"parentReference":"<folder ReferenceID>","includeFiles":"true"}' --output json`; drop `parentReference` at top level.

Plain strings are correct for enumerated legal values and tenant-invariant collections (country lists, timezones) when the page says so and supplies the accepted-value command.

### Finding a value by hand

Use this only to inspect a collection, or when a field carries no lookup.
Resolve against the same connection the node uses, never by copying an id from another connection or session.
The field's `reference.path` on the page identifies the exact collection and placeholders; use `reference.objectName` only when `uip is resources describe <connector-key> <objectName> --connection-id <id>` reports a matching `Path`.
Never substitute a similar collection.

```bash
uip is resources run list <connector-key> '<object-name>' \
  --connection-id <connection-id> \
  --output-filter '{items:items[].{Id:Id,Name:Name},page:Pagination.{HasMore:HasMore,NextPageToken:NextPageToken}}' \
  --output json
```

`--output-filter` selects from `Data`; replace `Id` and `Name` with the exact reference fields and retain the pagination fields.
When `Data.Pagination.HasMore` is `"true"`, keep the operation and connection and pass the token as `nextPage`: add `--query 'nextPage=<value-from-NextPageToken>'`.
Stop when the target appears; otherwise continue until `HasMore` is `"false"`.
A first-page miss proves nothing; the parameter is `nextPage`, not `nextPageToken`.

## Resource picker fields

A field that picks a solution resource (Data Fabric `folderEntityName` and the like) has a `<FIELD>_folderKey` input beside it on the page.
**Not built in this preview for Flow:** the object form `{ name, folder }` and a `<FIELD>_folderKey` are not written.
Use the tenant-scoped field instead (`entityScope: 'tenant'`, `tenantEntityName: '<ENTITY_NAME>'`, [data-fabric.md](data-fabric.md)), or tell the user to pick the resource in Studio Web.
Never type a `<FIELD>_folderKey` or hand-write a picker's binding rows.

## Response judgments

A get-by-id not-found is a service error.
Add `.onError(...)` when the scenario wants a not-found answer; otherwise failing loud may be intentional.

<!--skill-flavor:output-names:start-->
Output field names are case-sensitive.
`check` verifies an `out('<step>', '<field>')` read only against what the definition declares (`OUTPUT_FIELD_UNDECLARED`); an operation that declares no response fields reads without a finding and may read `null`.
Copy names from the operation page's `## Outputs`, except a file output (`octet-stream`, such as a download's `Response`): it is the whole output, so read it as `out('<step>')`.
<!--skill-flavor:output-names:end-->

For responses without declared fields, read the whole output into a script local before inspecting service properties:

```ts
.step('report', script({ code: `
  const issue = $vars.issue.output;
  return { key: issue.key, status: issue.fields.status.name };
` }))
```

Measured list operations return bare arrays; prefer that for unmeasured lists while allowing live evidence to disprove it.
One call is one page; use operation filtering and paging for narrower or later pages.

## Scenario and evidence boundary

Include every scenario-named input even when the provider schema marks it optional; replay proves threading.
Integration Service live mode proves dispatch and the service response.
Only product Flow debug proves deployed bindings and whole-graph execution.

Generated descriptors provide the typed alternative: `connector(CreateIssue, inputs, opts)`.
Use `opts.object` to disambiguate a generic operation covering several objects.
