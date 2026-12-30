# Triggers

Triggers fire on external events. Discover objects and fields from trigger metadata. For syntax, run `uip is --help` and each subcommand's `--help`.

---

## Contents
- [Trigger Discovery Flow](#trigger-discovery-flow)
- [List Trigger Activities](#list-trigger-activities)
- [Trigger Objects](#trigger-objects)
  - [`parameters[]` — event-parameter input fields](#parameters--event-parameter-input-fields)
- [Object Name Resolution](#object-name-resolution)
- [Trigger Metadata (Describe)](#trigger-metadata-describe)
  - [Parent-field-driven fields and solution-resource pickers](#parent-field-driven-fields-and-solution-resource-pickers)
- [CRUD vs Non-CRUD Triggers](#crud-vs-non-crud-triggers)
- [Response Fields](#response-fields)
- [Building Filter Trees from filterFields](#building-filter-trees-from-filterfields)
- [Webhook URL Retrieval](#webhook-url-retrieval)
- [Trigger Lifecycle (Create, Enable, Fire, Disable, Delete)](#trigger-lifecycle-create-enable-fire-disable-delete)
- [Happy-Path Example](#happy-path-example)

---

## Trigger Discovery Flow

```
[ ] 1. List trigger activities and event operations → select one → note **Operation**
[ ] 2. For CREATED/UPDATED/DELETED, get objects → resolve object name (ask if unclear)
[ ] 3. Describe the resolved object and operation → field metadata
    (if Design.Actions[] has an api action reading a parameter, pass it with -f; see Parent-field-driven fields)
```

For CREATED, UPDATED, and DELETED, run the objects step; otherwise use the **ObjectName** of the activity or event operation. Run both metadata calls: `triggers objects → parameters[]` **∪** `triggers describe → EventParameters`. Configure every field marked `required` by either source. `describe → EventParameters` may add required fields absent from `parameters[]`; it also supplies `FilterFields` and `OutputFields`. Treat returned metadata as authoritative: do not invent fields or substitute another command's metadata.

## List Trigger Activities

Run:

```bash
uip is activities list "<connector-key>" --triggers --output json
```

Use activities where `isTrigger=true`; **Operation** is the event type. When it is `N/A`, or to see every operation the connector has, run:

```bash
uip is connectors event-operations "<connector-key>" --output json
```

Pass `Operation` verbatim. Many connectors have their own names, such as `TICKET_CLOSED` or `ISSUE_CREATED`, beside or instead of CREATED, UPDATED and DELETED; `ObjectName`, when present, is the object to describe.

## Trigger Objects

For CRUD operations, run:

```bash
uip is triggers objects "<connector-key>" "<OPERATION>" --output json
```

For custom objects, run:

```bash
uip is triggers objects "<connector-key>" "<OPERATION>" \
  --connection-id "<id>" --output json
```

`<OPERATION>` is one of the connector's [event operations](#list-trigger-activities). On an older CLI a mixed-case operation (Test Manager's `Created`) returns 404 in any spelling: tell the user, do not retry. Use `--connection-id` for custom/connection-specific objects and `--refresh` to bypass cache.

## Object Name Resolution

`triggers describe` requires an exact object name. From `triggers objects` response `Data[].Name`:

1. Match intent against `Name` / `DisplayName` case-insensitively.
2. If exactly one matches, use its `Name` verbatim.
3. If none or ambiguous, **ask the user**, showing candidates by `displayName`; never guess or fabricate a name.

For non-CRUD operations, use the `ObjectName` of the activity or event operation without an objects call. Generic CRUD triggers (for example Salesforce `record-created`) lack `objectName` in the flow-node manifest. Configure the node with the resolved `Name` (Maestro Flow: `uip maestro registry prepare <connector> --action <event> --object <Name>`; compilation writes it to `inputs.detail.objectName`).

## Trigger Metadata (Describe)

Run:

```bash
uip is triggers describe "<connector-key>" "<OPERATION>" "<object-name>" \
  --connection-id "<id>" --output json
```

The API always requests `allFields=true`. `<object-name>` comes from [Object Name Resolution](#object-name-resolution). Always pass `--connection-id`; otherwise custom/connection-specific fields are omitted. Treat returned fields as authoritative; do not guess names.

### Parent-field-driven fields and solution-resource pickers

In `triggers objects`, find an `api`-type `Design.Actions[]` action whose `Rules[].RefFieldName` names a parameter. If that parameter's `Design` has `SolutionResourceKind` (for example, `"entity"`), it is a solution-resource picker.

Pass the parent values with `-f` as on [`is resources describe`](resources.md#solution-resource-pickers) — for a picker, the resource **name**, plus `--solution-folder` for a local-solution resource.

```bash
uip is triggers describe uipath-uipath-dataservice "<OPERATION>" "<object-name>" \
  --connection-id "<id>" \
  -f entityScope=folder \
  -f folderEntityName="<entity-name>" \
  --solution-folder <solution-dir> \
  --output json
```

The CLI runs the action satisfied by `-f` and merges returned fields; pass `--action <name>` when several actions match. Without `-f`, only base fields (often `Id`) are described. Lookup order and failures (`invalid_argument` + `Data.Candidates`, `not_found`) match [resources describe](resources.md#solution-resource-pickers): do not drop the picker and retry. `-f` needs `--connection-id`; `--action` and `--solution-folder` need `-f`; the result is never cached.

Author identical values in `queryParameters` (picker `type` is `query`) and run inside the solution:

```bash
uip maestro case spec --type trigger --solution-folder <dir> --input-details '{"queryParameters":{...}}'
```

This resolves the picker and lists loaded fields in `outputs.responseFields`. For Flow, see `uipath-maestro-flow`.

## CRUD vs Non-CRUD Triggers

| Operation type | Objects step required? | How to get object name |
|---|---|---|
| **CREATED / UPDATED / DELETED** | Yes — run `triggers objects` first | Objects response |
| **Other** (custom events) | No | `ObjectName` of the activity or event operation |

## Response Fields

### Trigger Activities (from `activities list --triggers`)

| Field | Description |
|---|---|
| **`Name`** | Activity identifier |
| `DisplayName` | Human-readable name |
| **`ObjectName`** | Operated-on object; use directly for non-CRUD |
| **`Operation`** | CREATED, UPDATED, DELETED, or custom event |
| `IsCurated` | Whether curated |

### Trigger Objects (from `triggers objects`)

Each object has a `name` for describe and may include:

| Field | Description |
|---|---|
| `name` | Object name |
| `displayName` | Human-readable name |
| `byoaConnection` | `true` if BYOA is required |
| `isWebhookUrlVisible` | `true` if URL should be shown |
| `eventMode` | `"webhooks"` or `"polling"` |
| **`parameters[]`** | Object/query/path-scoped inputs; merge with `triggers describe → EventParameters` |

#### `parameters[]` — event-parameter input fields

`parameters[]` is incomplete: it carries object/query/path inputs; event-config inputs come from `EventParameters`. Use their union and require a field if either source marks `required`.

| Field | Description |
|---|---|
| `name` | Key in the `--detail` bucket selected by `type` |
| `displayName` | Prompt label |
| `dataType` | Type (`string`, `number`, `boolean`, …) |
| `required` | `true` must be supplied before configure; `false` optional |
| `description` | User-facing field hint |
| `reference` | Lookup ID; resolve with `uip is resources run list "<connector-key>" "<reference.objectName>" --connection-id "<id>"` before configuring; IDs are connection-scoped |
| `design.position` | `"primary"` is top-level card input; other values are layout hints — ignore for configure |
| `type` | Bucket in the node's `inputs.detail`: `"query"` → `queryParameters`; `"path"` → `pathParameters`; otherwise → `eventParameters` |

Each bucket is a JSON object keyed by `name`.

### Trigger Metadata (from `triggers describe`)

| Field | Description |
|---|---|
| `EventParameters` | First-class event-config inputs; merge with `parameters[]`, configure all required entries, and resolve `reference` fields via `uip is resources run list` before configure |
| `FilterFields` | Fields allowed in the optional `filter` tree |
| `OutputFields` | Payload fields for `$vars.{triggerId}.output.*` |
| `eventMode` | `"webhooks"` or `"polling"` |
| `byoaConnection` | `true` if BYOA is required |
| `isWebhookUrlVisible` | `true` if URL is exposed |

`EventParameters` is not output-only. `flow registry get`'s `eventParameters.fields` mirrors it as an offline fallback.

## Building Filter Trees from filterFields

Filters are structured trees, not JMESPath strings. The CLI compiles the tree into runtime `filterExpression` and writes both forms for Studio Web round-tripping. **Do not pass `filterExpression` directly**; validation rejects it.

### Steps

These steps assume `filterFields.fields` is loaded (the source varies by surface, e.g. maestro-flow uses `flow registry get`):

1. For each condition, choose a matching `name`; unknown names are rejected at configure time.
<!--skill-flavor:flow-sdk-trigger-operators:start-->
2. Choose an operator from the consuming skill's operator table according to intent and field type (for Flow, see the filter operators section of `uipath-maestro-flow`).
<!--skill-flavor:flow-sdk-trigger-operators:end-->
<!--skill-flavor:flow-sdk-trigger-filter-shape:start-->
   **Builder-SDK Flow (`.flow.ts`): stop after step 2.** Write `filters: [{ field: '<name>', <operator>: <value> }]` on `onEvent(...)` / `waitForEvent(...)`; `uipath-maestro-flow` covers operators and `check` validates fields/operators. Steps 3–6 are for the classic structured tree.

<!--skill-flavor:flow-sdk-trigger-filter-shape:end-->
3. Build one leaf per condition; put multiple conditions under one `groupOperator` (`0` AND, `1` OR).
4. Use nested `groups` (same shape as the root tree) for mixed AND/OR logic.
5. Wrap string values in a `value` object containing `value`, `rawString` (verbatim user text, including string quotes), and `isLiteral`; a bare string fails validation. A dynamic leaf may use `isLiteral: false`, compiling to `{var_…}` plus `filterVariables`, but `eventParameters` must be literals because evaluation precedes any flow run.
6. If `filterFields` is empty or absent, omit `filter`; never invent an empty expression.

### Mandatory filter parameters

Connector-required subscription filters (for example Gmail folder or Slack channel) are event parameters, not freeform `filter` leaves. Set them in `eventParameters`; the CLI runs them and AND-joins the result into runtime `filterExpression` at the top level of the node's `inputs.detail`.

### Array-shaped fields

For `filterFields[].name` containing `[*]` (for example `tags[*]`, `ParentFolders[*].ID`), use the full schema name in leaf `id`; the CLI generates projection JMESPath such as `(tags[?@=='urgent'])` or `(ParentFolders[?ID=='INBOX'])`.

## Webhook URL Retrieval

### When to retrieve the webhook URL

For `eventMode: "webhooks"`, retrieve and register the URL only when `isWebhookUrlVisible: true`; when false, skip retrieval because the connector registers automatically. This is independent of `byoaConnection`.

### How to retrieve the webhook URL

1. Get `ElementInstanceId`:

   ```bash
   uip is connections list "<connector-key>" --connection-id "<id>" --output json
   ```

   An empty `ElementInstanceId` means the connection type is wrong. If matching-event `byoaConnection` is `true`, switch to a BYOA connection.

2. Retrieve the URL:

   ```bash
   uip is webhooks config "<connector-key>" \
     --connection-id "<connection-guid>" \
     --element-instance-id <number> \
     --output json
   ```

3. Present `WebhookUrl` with registration instructions. Prefer `design.textBlocks` from `triggers objects` and substitute `{webhookUrl}`; otherwise tell the user to register it in the external service's app settings (for example Slack Event Subscriptions or Salesforce Outbound Messages). The trigger fires only after registration and verification.

## Trigger Lifecycle (Create, Enable, Fire, Disable, Delete)

`uip is triggers` only reads metadata (`objects`, `describe`); it cannot create, enable, disable, fire, or delete.

| Verb | How | CLI |
|---|---|---|
| **Create** | Publish and deploy the automation containing the trigger (Maestro Flow / Case trigger node, or RPA process with IS trigger). `uip solution deploy run` creates it **disabled**; enable it in deploy config first; see *Triggers Deploy Disabled* in [`uipath-solution`](/uipath:uipath-solution). | Owned by `uipath-maestro-flow`, `uipath-maestro-case`, or `uipath-rpa` |
| **Fire** | Cause the external event. For CREATED / UPDATED / DELETED, run matching `create`, `update`, or `delete` on the watched object through the same connection. Register webhook URLs first. | `uip is resources run create "<connector-key>" "<object-name>" --connection-id "<id>" --body '<json>' --output json` |
| **Confirm it fired** | A fire starts a job for the trigger's process. | `uip or jobs list --process-name "<process>" --folder-path "<folder>" --output json` |
| **Diagnose a miss** | Failed fire attempts (license, no machine, disabled) are logged per trigger; an empty log does not prove it ran. | `uip or triggers history <trigger-key> --folder-path "<folder>" --output json` |
| **Enable / Disable** | Orchestrator → folder → **Triggers** → **Event triggers** → toggle. | **None.** |
| **Delete** | Remove it in Orchestrator, or remove the node and redeploy. | **None** |

**Do NOT use `uip or triggers update` / `uip or triggers delete` on an IS event trigger, with any `--type` (`time`, `queue`, `api`, or default); they address other trigger types and return not found. Tell the user to toggle or delete it in Orchestrator.**

`uip or triggers list` does not list event triggers and no CLI command returns their key. Ask the user for it or have them copy it from Orchestrator → folder → **Triggers** → **Event triggers** before `triggers history`.

Fire through the trigger's own connection and object; another connection or object does not fire it. Records missing the trigger's folder or filter are silently skipped: no job and no history entry. If both are empty, check parameters (for example mail folder) and filter.

Polling triggers fire on the next poll, not immediately. An empty `jobs list` immediately after firing is not a miss: do not wait or poll; report the fire, tell the user to re-check `jobs list` after the trigger's polling interval (set on the trigger in Orchestrator), and stop.

```bash
# Fire a Salesforce Contact CREATED trigger, then confirm the job started
uip is resources run create "uipath-salesforce-sfdc" "Contact" \
  --connection-id "<id>" --body '{"LastName": "Doe"}' --output json
uip or jobs list --process-name "<process>" --folder-path "<folder>" --output json

# No job? Read the trigger's failed fire attempts
uip or triggers history <trigger-key> --folder-path "<folder>" --output json
```

## Happy-Path Example

```bash
# 1. List trigger activities for Salesforce
uip is activities list "uipath-salesforce-sfdc" --triggers --output json
# → Operations: CREATED, UPDATED, DELETED
# → User selects CREATED

# 2. Get objects for CREATED operation
uip is triggers objects "uipath-salesforce-sfdc" CREATED \
  --connection-id "228624" --output json
# → [AccountHistory, Contact, Lead, Opportunity, ...]
# → User picks "AccountHistory"

# 3. Get field metadata for AccountHistory
uip is triggers describe "uipath-salesforce-sfdc" CREATED "AccountHistory" \
  --connection-id "228624" --output json
```

### Non-CRUD Trigger Example

```bash
# 1. List trigger activities
uip is activities list "uipath-some-connector" --triggers --output json
# → Name: "custom_event_trigger", Operation: "WEBHOOK", ObjectName: "WebhookPayload"

# 2. Skip objects step — go directly to describe using ObjectName
uip is triggers describe "uipath-some-connector" "WEBHOOK" "WebhookPayload" \
  --connection-id "<id>" --output json
```
