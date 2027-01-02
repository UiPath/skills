# Connectors: choosing the operation, and the loop that fills it in

An Integration Service connector activity is `.connector(id, key, action, inputs, opts)`.
`key` and `action` identify an operation in the project's registry lock (`.flow-sdk/registry/`); the lock's entry resolves `objectName`, `operation`, `method`, `path`, and path/query placement.
Do not spell those yourself.

## Two registries, near-identical names

| Command | Answers |
| --- | --- |
| `uip maestro registry search` / `prepare` / `describe` | Connector operations for the project's family. `prepare` fills the registry lock, `describe` prints an operation's page from it, `search` finds the connector key and the operations. |
| `uip maestro bpmn registry search` / `get` / `list` | Maestro extension-type catalog: `uipath:*` nodes such as `Intsvc.ActivityExecution`, `Orchestrator.StartJob`, and `Maestro.ReceiveMessageEvent`. |

A connector key is not an extension type.
`uip maestro bpmn registry get uipath-atlassian-jira` returns `Extension type not found. No extension type found matching: uipath-atlassian-jira.`, which is correct and is not evidence the connector is missing; search for the connector with the first command.
`uip maestro registry pull` does nothing in a BPMN project (it warns): the connector library is an optional accelerator for Flow only, and a BPMN project fills its lock from its own registry with `registry prepare`.

## 1. Find the operation

```bash
uip maestro registry search '<BRAND>'
uip maestro registry search '<BRAND>' --connector <CONNECTOR_KEY>
```

A BPMN search lists connectors, one row each with `connectorKey`; name a connector with `--connector <CONNECTOR_KEY>` to list its operations.
Where nothing in the folder says the family, add `--family bpmn`.
The **action** is the final `nodeType` segment of an operation (`uipath.connector.uipath-atlassian-jira.create-issue` has the action `create-issue`), not the label or the REST path.

Then fill the lock entry and read the page, the guide for the operation:

```bash
uip maestro registry prepare uipath.connector.<CONNECTOR_KEY>.<ACTION>
uip maestro registry describe uipath.connector.<CONNECTOR_KEY>.<ACTION>
```

`prepare` is a live call: it reads through a real connection of that connector, so it needs `uip login` and a connection on the tenant.
The page lists required and optional inputs with their types, the lookups and how to resolve them, and an example that compiles; read it instead of guessing input names.
`"total": 0` from a search is a real miss: the step is `http()` or a bare `task()` in a draft (§7).
Connector-mode `http()` calls the vendor method relative to the connection base URL, such as Slack `/emoji.list` for custom emoji; not an Integration Service resource name or `Path` from `uip is resources list`/`describe` (those belong to `.connector()` and `.activity()`), and not an `admin.*` method (Enterprise Grid org admin) unless the request is org administration.
See [HTTP and Orchestrator work](bpmn-runtime.md#http-and-orchestrator-work).

## 2. Write the node

```ts
import { bpmn } from '@uipath/maestro-builder-sdk/bpmn';
import { lookup } from '@uipath/maestro-builder-sdk';

export default bpmn('create-issue')
  .name('CreateIssue')
  .var('summary', 'string')
  .startEvent('start')
  .connector('createIssue', 'uipath-atlassian-jira', 'create-issue',
    {
      'fields.project.key': lookup('uipath-atlassian-jira', 'create-issue', 'fields.project.key').by('name', 'Demo Project'),
      'fields.issuetype.id': '10001',
      'fields.summary': '=js:vars.summary',
    },
    { connection: 'Jira Prod', folder: 'Shared' })
  .endEvent('done')
  .sequenceFlow('start', 'createIssue')
  .sequenceFlow('createIssue', 'done');
```

Use declared names, flat (`fields.project.key`) or naturally nested (`fields: { project: { key } }`); both target the same wire slot.
`connection` and `folder` are the REAL name of a connection and of the Orchestrator folder it lives in, exactly as `uip is connections list <CONNECTOR_KEY> --all-folders --output json` shows them (`Name` and `Folder`); the ledger matches them exactly, with no case folding.
Give both, or one alone (`connection` alone searches every folder).
`registry prepare` turns them into the connection id and folder key; the source never holds an id.
See [Connections and bindings](bpmn-runtime.md#connectors-and-bindings).

- Id fields take `lookup()`, not pasted values; §3 resolves them.
  Import `lookup` from `@uipath/maestro-builder-sdk`, not `/bpmn` (`TS2305`).
  Write `.by('<FIELD>', value)`, where the page's table says which names a field matches on; a `lookup()` may also be an element of a list input.
  An identity field (the value sent is the name you know) is a plain input, written as text.
- A field with a `<FIELD>_folderKey` input beside it in `registry describe` picks a solution resource (a Data Fabric entity, an Orchestrator resource).
  A picker is not verified in this preview: write what the page's example writes, and if `check` refuses the field, write the value as text and tell the user to pick the resource in Studio Web.
- OneDrive/SharePoint file and folder fields (`referenceID`, `parentFolderId`) are picker lookups: `lookup('uipath-microsoft-onedrive', '<ACTION>', 'referenceID').by('FullName', '<ITEM_PATH>')`; then run `uip maestro registry prepare uipath-microsoft-onedrive --action <ACTION> --resolve referenceID:FullName=<ITEM_PATH> --connection <CONNECTION_NAME> --folder <FOLDER_NAME>`.
  Never paste an item id.
- Outlook `send-email` takes one comma-separated string, never an array, for `message.toRecipients`, `ccRecipients`, and `bccRecipients`.
  Always set `saveAsDraft`: `false` to send or `true` to draft; the definition default (`true`) is not compiled, and `status: "success"` does not identify which occurred.
- An `=`-expression is left alone; a plain string is checked against the field's declared type.
- A file input of an operation takes a text (a job-attachment variable such as `=js:vars.<ID>_response`), and an operation whose response is a file declares that variable as a file on compile.
  Read the page for the part names; none of this is compiled offline here.
- Response/failure go to `outputVar` (default `<id>_response`) and `errorVar` (default `<id>_Error`).
  `outputs: { poCount: { source: '=response.Count', name: 'POCount', type: 'integer' } }` adds one mapped output row per extra variable, each declared like the two standard rows.
  `.Count` counts arrays but silently counts object fields; list runtime responses are bare arrays even if `uip is resources run` prints `{ items, Pagination }`.
- The options of `.connector` that are built: `name`, `connection`, `folder`, `outputVar`, `errorVar`, `outputs`, `retry`, `tags`, `errorMapping`.
  Not built: `object`, `updates`, `updateRows`, `skipCondition`, `loop`.

Authoring never waits on discovery beyond §1.
Write the node from the task's own words and let `check` tell you what is missing.

## 3. The loop: author → check → prepare → check → compile

```bash
uip maestro bpmn check <Name>.bpmn.ts
```

`check` reads the registry lock beside the source and judges every connector call against it: `.flow-sdk/registry/connector/<key>/<action>/definition.json` holds the operation, and `.flow-sdk/registry/resolved.json` (the ledger) holds the connection ids, folder keys, and lookup answers that `registry prepare` resolved from the names you wrote.
Run `check`, `compile`, and `merge` from the directory that holds `.flow-sdk/`.
Every finding that has a closing command ends with a `fix:` line naming it; the loop is check, run the printed `fix`, check again, until `0 errors`.

| Code | Meaning | Closing command |
| --- | --- | --- |
| `BPMN_SOURCE_CONNECTOR_NO_DEFINITION` (error) | The lock has no definition of the operation. | `registry prepare uipath.connector.<KEY>.<ACTION>` |
| `BPMN_SOURCE_CONNECTOR_INPUT_MISSING` / `_INPUT_UNKNOWN` (error) | A required input is missing, or the call names an input the operation lacks; the message lists the inputs. | Fix the source; `prepare` does not. |
| `LEDGER_ROW_MISSING` (warning) | The ledger has no row for this connection and folder, so `compile` writes the empty connection id as a placeholder with its two binding rows. | `registry prepare <KEY> --connection <NAME> --folder <FOLDER>` |
| `LOOKUP_UNRESOLVED` (error) | A `lookup()` has no recorded answer; `compile` leaves the field out without saying so. | `registry prepare <KEY> --action <ACTION> --resolve '<FIELD>:<BY>=<VALUE>' --connection <NAME> --folder <FOLDER>` |
| `LOOKUP_CONNECTION_MISMATCH` (warning) | The lookup was resolved on another connection than the node's. | the same command with `--refresh` |
| `FIELDS_UNPREPARED` | The operation has parent fields whose values are known, and the lock has no field list for them. | `registry prepare <KEY> --action <ACTION> -f <PARENT_FIELD>=<VALUE> --connection <NAME> --folder <FOLDER>` |
| `CONNECTION_BINDING_NOT_GUID` (warning) | A `.binding()` connection value is not a connection id (a placeholder). `refresh` refuses it. | Write the real id, or resolve through the ledger instead. |

Run the printed command exactly; through `uip` it is spelled `uip maestro registry prepare …`.
`prepare` never picks among several matches and never creates anything: for a connection name that matches several connections in the folder it lists them (`LEDGER_CONNECTION_AMBIGUOUS`), for a name that matches none it lists the connection names the folder holds (`LEDGER_CONNECTION_ABSENT`), and for a wrong folder it says which folders it saw (`LEDGER_FOLDER_WRONG`).
Ask the user, or rename in the source.
A run answers one row; a rerun with the same answers rewrites nothing, and `--refresh` asks the tenant again.

`--object <OBJECT>` (with `--action` and the connection and folder) describes one object of a generic operation, and `--resolve` and `-f` compose in one invocation, for example:

```bash
uip maestro registry prepare uipath-atlassian-jira --action create-issue \
    --resolve 'fields.project.key:name=Demo Project' --connection 'Jira Prod' --folder Shared
```

The connection row must exist first: `--resolve` and `--object` refuse with the command that writes it.
When `--resolve` reports no matching record, the value is absent on that connection only; try the other Enabled connections of the connector (`uip is connections list <CONNECTOR_KEY> --all-folders`), and treat the value as absent (ask the user, or `Assumed:` as above) only after every one misses.
Never decide a value is absent from `uip is resources run list`: it returns one page, and `Data.Pagination.HasMore: true` means more records exist.
When the tenant cannot list a collection, `prepare` says so and names the `--records <FIELD>=<FILE>` form: save `uip is resources run list …` to a file and hand it over.

If a record key is supplied but the operation also requires unsupplied lookups (for example Jira `get-issue` `project` and `issuetype`), never derive them from the key, and never pin one value while a generic Retrieve (`object:`) whose required inputs are all plain, none a lookup, can read the record instead: use that Retrieve.
List a connector's operations with `uip maestro registry search '<RETRIEVE>' --connector <CONNECTOR_KEY>`.
If none exists, each lookup is an open question: ask the user, or, when the request says nobody will answer, choose one of that lookup's listed values and put it on the final report's `Assumed:` line.

Then `compile` and `merge` write the ids from the ledger, `bindings_v2.json` beside the output, and the binding rows in the process.

**Bind only an Enabled connection.**
`prepare` records a connection that is not `Enabled` and does not judge its state, so list the candidates and check the one you pick:

```bash
uip is connections list <CONNECTOR_KEY> --all-folders --output json   # Id, Name, State, Owner, Folder, FolderKey
uip is connections ping <CONNECTION_ID> --output json                 # Data.Status must be "Enabled"
```

If several Enabled matches exist, ask the user which one when the request does not say; when the request says nobody will answer, bind the Enabled match in the process folder, else `IsDefault: Yes`, else first listed, skipping every connection the next paragraph rules out (including the requester's own personal one), and report it on `Assumed:`.
Write the chosen connection's `Name` and `Folder` in the call.

A connection is a sender's identity, except for Data Fabric activities: a deployed process runs them as the job's account, which needs its own Data Fabric role.
Never bind or offer another person's personal connection (folder `<USER_NAME>'s workspace`).
A shared-folder connection belongs to the team whoever its `Owner` is, even when its Name is an email: a normal candidate, chosen by the preceding rule.
"Use whatever exists" means nobody will answer which one.
Never bind any connection as a stand-in for a mailbox, channel or account the request names (`ar@…`) that has no connection.
Bind the requester's personal connection only when explicitly requested or *Build it* is selected on a draft gate naming it.
If none remains, leave the step unbound (§7; for `http()`, use the next rule) and put the missing connection on `Needs:`.

Bind `http()` only when `uip is connections base-url <CONNECTION_ID> --output json` is the target API host.
A different host is wrong even if sole or named; state that and write manual `.http()` with the absolute URL under `RULE:bpmn.http.manual` in [HTTP and Orchestrator work](bpmn-runtime.md#http-and-orchestrator-work).
It carries no credential; credentialed APIs reject it (Slack can return HTTP 200 with `ok: false`).
Put the missing `<API_HOST>` connection on `Needs:` and say to rebuild as connected `.http()` once it exists.
A connected `.http()` names `connection`, `folder`, and `connectorKey` the same way a `.connector()` does, and draws the same `LEDGER_ROW_MISSING`.

`check`, `compile`, and `refresh` do not reject a non-Enabled connection; `validate` reports `MISSING_BINDING`; `debug` faults `[102002] Integration Services operation failed`.
Never bind one; ask the user to re-authenticate.
Report Name and Folder from the `connections list` row whose `Id` equals the connection `prepare` recorded; `Owner` is a user id.
`uip maestro bpmn validate` checks tenant bindings; outside Studio Web pass the same `--profile` as `prepare`, or a correct binding reports `MISSING_BINDING`.

## 4. When `prepare` cannot reach the operation

A BPMN lock entry is composed from the connector's Integration Service activity list and the BPMN registry's answer for one existing connection, so `prepare` needs a live session and a connection of that connector.
Name the operation as the node type `uipath.connector.<CONNECTOR_KEY>.<ACTION>` with the activity-catalog name in kebab-case (`CreateTestSet` becomes `create-test-set`); list the connector's activities with `uip is activities list <CONNECTOR_KEY> --output json`.
A refusal says what it could not read; fix what it names (log in again only for a session issue) and rerun.
`prepare --definition <FILE>` takes the saved output of the `uip maestro bpmn registry get Intsvc.ActivityExecution …` command that its error message prints, for a host with no tenant access.

Only when `prepare` cannot reach the tenant may you use a hand-filled `.activity(id, 'Intsvc.ActivityExecution', …)`, and only on evidence gathered while the tenant was reachable: the commands below are the same tenant reads `prepare` makes, so they fail for the same reason.
Use a connection id, an activity row and a `registry get` template saved from an earlier session (or carried in the task), never a guess; with none of those, wait for access.
A draft that cannot wait for access takes the form in §7.
`check` does not hold a hand-filled task to the catalog, and `validate` does not either; copy the rows exactly.
The reads that produce that evidence:

```bash
uip is connections list <CONNECTOR_KEY> --all-folders --output json      # the connection id
uip is activities list <CONNECTOR_KEY> --output json                     # Name + ObjectName + MethodName + IsCurated
uip maestro bpmn registry get Intsvc.ActivityExecution \
    --connection-id <id> --object-name '<ObjectName>' --operation <Verb> \
    --input-details '{}' --output json                                     # the V2 element (Data.V2.ElementXml), with the describe
```

The identity comes from the catalog, never from the connector's OpenAPI document.
Use catalog `objectName` (`UploadAttachment`, `TestSet`) and verb `method` (`POST`, `GETBYID`, `PATCH`, `DELETE`), not REST slugs; curated matching is exact.
A node carrying `objectName="v2::attachment::upload"` validates and then dispatches to nothing.
Set the `.activity()` `path` to `Operation.Path` from this describe, saved from an earlier session or run now:

```bash
uip is resources describe <CONNECTOR_KEY> '<OBJECT_NAME>' --operation <VERB> --output json
```

Examples: `/curated_create_issue`, `/curated_get_issue/{issueId}`.
It differs per operation and is not always `/<objectName>` (`issue_properties` is `/issue/{issueIdOrKey}/properties`), so never derive it.

Use the operation-specific route, not the provider's REST route (`/rest/api/2/issue`); provider routes can validate but debug faults `[102002] Integration Services operation failed` (observed Jira Create Issue provider 401).
Copy `<uipath:context>` rows of `Data.V2.ElementXml` into the `.activity()` context, including `activityConfigurationVersion: 'v2'`.
Without `--input-details`, `registry get` returns only V1 (`activityConfigurationVersion` defaults to `v1`); pass the node's values as JSON to `--input-details` (`'{}'` when none) and use `Data.V2.MissingRequired` for remaining required inputs.
Put `{param}` path values in `inputs: { pathParameters: { <param>: … } }`, query values in `inputs: { queryParameters: { … } }`; a bare `inputs: { <param> }` lands in the body.
See [the parameter rows](bpmn-runtime.md#connectors-and-bindings).

For a generic record verb (`Create Record`, `Delete Record`), the catalog row's `N/A` is not the answer: obtain `objectName` from `uip is resources list <key> --connection-id <id> --output json`; use the catalog Integration Service method, not the HTTP verb: `GETBYID` (single Retrieve), `GET` (list), `POST` to create, `PATCH` to update, `PUT` to replace, or `DELETE`; set context `operation` to the matching verb (`Retrieve`, `List`, `Create`, `Update`, `Replace`, `Delete`), not the activity name; obtain `path` from `uip is resources describe <key> <object> --operation <Verb> --connection-id <id> --output json`.

## 5. Data Fabric

Data Fabric records use `.dataService(id, { entity, connection, folder, op, … })` with `op` one of `create`, `update`, `get`, `query`, `delete`; every operation writes the connector's `_V3` operation as a V2 Studio Web task and needs no lock entry.
`connection` and `folder` are the ids of two `.binding(...)` declarations the process makes once (see `examples/ContractRegistry.bpmn.ts`), not names; a connection key in their place is refused.
Not built in `.dataService()`, each refused by `check`: the file operations (`downloadFile`, `uploadFile`, `deleteFile`), a folder-scoped entity (`entity: { name, folder }`), and the options `outputs`, `updates`, `updateRows`, `schema`, `skipCondition`, `loop`.
A file to or from a Data Fabric record is built through `.connector()` instead: the file input of a connector task (a job-attachment variable such as `=js:vars.<ID>_response`) and the file response of one, in the designer's shape; run `uip maestro registry search` for the Data Fabric file operation, then the `prepare` that `check` names, and read `registry describe` for the part names.
For a folder-scoped entity or one of the options, build the rest of the process and write the step as a bare `.task('<id>', { name: '<what it does>' })` named for the operation; tell the user it is not built in this preview and that Studio Web can add it.
Use `.dataService()` for the five operations; a hand-filled `.activity()` gets `objectName`, parameter targets, and folder binding wrong in ways `validate` does not report.

`.connector()` with `uipath-uipath-dataservice` and an operation key such as `query-entity-records` (its `entityName` input names a tenant entity) works as for any connector once `check` has you `prepare` the operation, and it is how an import's queries decompile.
`registry describe` prints the operation's page and the exact input names.
A two-entity join (`query-multiple-entity-records`) takes pickers; it is not verified in this preview, so write it only from the page's own example.

## 6. Connector events

`.eventTrigger(id, connector, event, opts)` starts a process; `.waitForEvent(id, connector, event, opts)` pauses it.
Both read the registry lock and the `connection`/`folder` ledger row, with a different lock key: fill the lock for a wait with `registry prepare uipath.connector.event.<CONNECTOR_KEY>.<EVENT>` and for a trigger with `registry prepare uipath.connector.trigger.<CONNECTOR_KEY>.<EVENT>`; `check` prints whichever is missing.

```ts
.waitForEvent('waitMail', 'uipath-google-gmail', 'email-received', {
  connection: 'Mail', folder: 'Shared', filter: { 'ParentFolders[*].ID': 'INBOX' }, outputVar: 'mail',
})
```

- The options that are built: `name`, `connection`, `folder`, `outputVar`, `version`, and, on a wait only, `filter`.
  A trigger also takes `parameters` (a generic or entity event's own parameters, such as `{ entityScope: 'tenant', tenantEntityName: '<ENTITY_NAME>' }`) and `entryPointId`.
- `filter` is subscription scope: the event's declared parameters, written as the page lists them.
  A required parameter the call omits is an error naming it (`'ParentFolders[*].ID' is required by …`).
  Id scope values use `lookup()`, resolved as in §3 with `prepare --action <EVENT>`.
- Not built: `filters` (payload conditions), `object` (the generic event's object), `folderPath`, `outputs`, `updates`, `updateRows`, `skipCondition`, `loop`, `tags`, `retry`, and `errorMapping` on a wait or a trigger, and `filter` on a trigger.
  `check` refuses each by name.
  For a payload condition, wait without it and decide in a `choose` after the wait on `=js:vars.<id>_result.<field>`.
- A Data Fabric entity trigger names the entity in `parameters` as plain fields for a tenant entity; a folder entity's picker is not verified in this preview.

```bash
uip is triggers objects <connector> <EVENT> --connection-id <id> --output json   # what a generic event can watch
uip is triggers describe <connector> <EVENT> '<object>' --connection-id <id> --output json
```

Payload/failure go to `outputVar` (default `<id>_result`) and `<id>_Error`; downstream payload fields use `=js:vars.<id>_result.subject`.
Test Manager (`uipath-uipath-testmanager`) has no usable event: `uip is triggers` uppercases names (`Created` becomes 404 `Event operation 'CREATED' was not found`).
Do not author `.eventTrigger()` or `.waitForEvent()` for it; tell the user and poll with an activity.

## 7. Draft with an unresolved connector

A source-only draft may lack a connection, operation, tenant access, or permitted real ids.
Write the step so that `check` passes and the CLI, not prose, says what is missing:

- If the operation is already in the lock (a draft run earlier, or a lock the user supplied), write the §2 `.connector()` with the connection and folder names the user gave, or placeholders where none were.
  `check` warns `LEDGER_ROW_MISSING` and prints its `fix:`; `compile` still writes, with the empty connection id and its two binding rows.
  Leave no `lookup()` unless it is resolved: `compile` leaves an unresolved one out silently; use runtime `=js:vars.<id>` or fixed-vocabulary literals such as `send_as: 'bot'`.
  `refresh` refuses `Connection binding "<name>" default must be a GUID.` and `validate` reports `MISSING_BINDING`; stop there; do not edit bindings or package files.
- Otherwise, with no tenant for `prepare` to reach (the operation is not in the lock), write a bare `.task(id, { name })` naming the action, exact connector key, and operation, such as `'Send Slack digest (uipath-salesforce-slack / send-message-to-channel, unresolved)'` or `.task('sendDigest', { name: 'Send digest via uipath-salesforce-slack' })`.
  The operation may be unresolved, but the name must contain the exact library key (`uipath-salesforce-slack`, not "Slack" or "Integration Service") and a verb.
  The whole loop passes; notes must say it is a placeholder.

Never use placeholder `.activity(id, 'Intsvc.ActivityExecution', …)`: `validate` rejects a file compiled past empty context.
§4's hand-filled activity requires reachable-tenant evidence.

Leave `README.md` beside the source naming each CLI-owned blocker exactly, what it is, and the step that resolves it:

| Blocker | What it is | Resolved by |
| --- | --- | --- |
| connection binding | Tenant connection and folder read by `=bindings.<name>`; the draft holds only the names. | `uip maestro registry prepare <key> --connection <name> --folder <name>` against a live tenant writes the ledger row `.flow-sdk/registry/resolved.json`. |
| operation definition | The lock's definition of the operation (`.flow-sdk/registry/connector/<key>/<action>/`). | `uip maestro registry prepare uipath.connector.<key>.<action>` against a live connection. |
| lookups and objects | Lookup ids, generic-operation objects, and parent-dependent field lists. | The same `prepare`, with `--resolve`, `--object`, or `-f`. |
| connector operation metadata (bare `.task()` only) | `objectName`, `method`, path, and generated outputs (`<id>_response`, `<id>_Error`). | `prepare`, then replace `.task()` with the `.connector()` call its page shows. |
| `bindings_v2.json` | Packaged binding resources. | `uip maestro bpmn refresh <project>` after `compile`, once the connection binding resolves. |
<!--skill-flavor:package-metadata-row:start-->
| package metadata | `entry-points.json`, `operate.json`, `package-descriptor.json` | the same `refresh`; `uip solution resources refresh --solution-folder <solution-dir>` for the solution |
<!--skill-flavor:package-metadata-row:end-->

Name blockers exactly as written, not "the connection" or "the schema"; name the artifact and resolution step.
Name no private value: no connection id, folder key, tenant URL, resource key, or schema copied from a tenant.
