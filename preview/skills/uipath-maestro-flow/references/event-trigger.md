# Connector Events

*Exact signatures, fields, and defaults: `onEvent()`, `waitForEvent()`.*

A subscription starts a Flow or pauses a running path:

- `.trigger(onEvent({ connector, event, where?, filters?, connection, folder, version? }))`
- `.step(name, waitForEvent({ connector, event, where?, filters?, connection, folder, version? }))`
- Both accept a generated trigger descriptor plus options.

`connection` and `folder` are the tenant's names for the connection and its folder, as `uip is connections list` spells them ([registry-loop.md](registry-loop.md)).
A name the resolution ledger has not answered compiles to a placeholder connection (the empty GUID); `check` warns `LEDGER_ROW_MISSING` and prints the exact command, `registry prepare <connector-key> --connection '<CONNECTION_NAME>' --folder '<FOLDER_NAME>'`.
Run it, then `check` again.

## At a glance

Use an Integration Service event subscription to start or pause a Flow.
Put the event's definition in the lock first: `uip maestro registry prepare uipath.connector.trigger.<connector-key>.<event>` for a trigger, `uipath.connector.event.<connector-key>.<event>` for a wait (on a host that cannot ask the tenant, hand it the saved `uip maestro flow registry get <node type>` output with `--definition <file>`); `check` and `compile` refuse the step with the exact command when the lock has none.
A parameter that is a lookup in the definition is written with `lookup()`, and the ledger holds the value the connector sends; every other `where` value is a plain value.
Data Fabric entity events take plain scope fields (`entityScope` is `'tenant'` or `'folder'`, `tenantEntityName` the entity's name), and a resource picker field (`folderEntityName`, or any field with a `<FIELD>_folderKey` input beside it; see [connector-params.md](connector-params.md#resource-picker-fields)) takes `{ name, folder }`; see [data-fabric.md](data-fabric.md#one-product-two-surfaces).
Generic `record-created`/`record-updated` events require `object: '<Entity>'`, never `object` in `where`.
`registry describe` prints the page of a connector operation and refuses a trigger in this build ("the first build describes a connector operation"): read a trigger's parameters and payload fields from `registry get <node type>`.

A debug run from an event trigger reads the newest event that already matches, so cause the event first, then start the debug ([Debugging an event-started flow](#debugging-an-event-started-flow)).

## Tenant discovery: `check` names it, `registry prepare` does it

Write the subscription with `lookup()` for each parameter the definition declares as a lookup, and the tenant's names for the connection and folder:

```ts
.trigger(onEvent({
  connector: 'uipath-microsoft-outlook365', event: 'email-received',
  where: {
    parentFolderId: lookup('uipath-microsoft-outlook365', 'email-received', 'parentFolderId').by('displayName', 'Inbox'),
  },
  filters: [{ field: 'subject', contains: 'Approval' }],
  connection: '<CONNECTION_NAME>', folder: '<FOLDER_NAME>',
}))
```

`check` then prints what is left to answer, each as an exact command:

```text
error [LOOKUP_UNRESOLVED] start: The lookup for `where.parentFolderId` has not been resolved; run npx flow-sdk registry prepare uipath-microsoft-outlook365 --event email-received --resolve parentFolderId:displayName=Inbox --connection '<CONNECTION_NAME>' --folder <FOLDER_NAME>
warning [LEDGER_ROW_MISSING] start: the connection "<CONNECTION_NAME>" in the folder "<FOLDER_NAME>" … has no row in the resolution ledger … run npx flow-sdk registry prepare uipath-microsoft-outlook365 --connection '<CONNECTION_NAME>' --folder <FOLDER_NAME>
```

Run each printed command as `uip maestro registry prepare …`, then `check` again.
The answers go to the resolution ledger (`.flow-sdk/registry/resolved.json`); `compile` and `check` read them with no network.
(This build's `registry prepare --help` lists `--resolve` as not implemented, although `check` prints it and the package handles it; if `prepare` refuses it, report the lookup as unresolved rather than pasting an id.)
Do not paste ids into `where`: a pasted id becomes invalid after a connection move.

`check` does not validate `where` keys or `filters[].field` against the event's vocabulary in this build: a wrong-case or unknown filter field compiles into the `filterExpression` as written, and the platform silently drops a field it does not know, so the deployed trigger would fire on events the filter should exclude.
Copy field names from the event's definition (`registry get <node type>`), and read the compiled `inputs.detail.filterExpression` ([Completion contract](#completion-contract)).
For a `webhooks`-mode event, the URL-registration step cannot be tested locally; deploy to test it.

`contains` is case-sensitive substring matching; preserve scenario casing. If a known tenant event is absent after refreshing the registry, report it. Do not invent a node type, connection, or field, or patch a lock entry to make the event appear.

## Generic events: name the object

Most connectors expose their record events generically — `record-created`,
`record-updated` (Salesforce, ServiceNow, Jira, Dynamics, …). Data Fabric is
not one of them: its record events are curated, with the object built in.
One node type covers every object of the connection, so the subscription must
say which one with `object`. It is not an event parameter: these operations
take none, so `where` stays empty and `check` refuses a subscription that
omits `object` or puts the object in `where`.

```ts
// Start when an Opportunity is created with CloseDate before <CLOSE_DATE>.
.trigger(onEvent({
  connector: 'uipath-salesforce-sfdc', event: 'record-created',
  object: 'Opportunity',
  filters: [{ field: 'CloseDate', lessThan: '<CLOSE_DATE>' }],
  connection: '<CONNECTION_NAME>', folder: '<FOLDER_NAME>',
}))

// Pause until an Account record is updated.
.step('updated', waitForEvent({
  connector: 'uipath-salesforce-sfdc', event: 'record-updated',
  object: 'Account', connection: '<CONNECTION_NAME>', folder: '<FOLDER_NAME>',
}))
```

The objects come from the bound connection, never from a guess.
Prepare the event for the object (`uip maestro registry prepare <connector-key> --action <event> --object <name> --connection '<CONNECTION_NAME>' --folder '<FOLDER_NAME>'`); prepare matches the name against the connection's objects and the lock then holds the object's description.
`check` refuses a subscription that omits `object` for a generic event (`CONNECTOR_OBJECT_REQUIRED`) and one that gives `object` for an operation that is not generic (`CONNECTOR_OBJECT_NOT_GENERIC`); an object `prepare` has not described is `CONNECTOR_OBJECT_UNPREPARED`, with the command to run.

The emitted node carries the object in `inputs.detail.objectName` and `configuration`, its event in `eventType`, and the platform-declared `eventMode`. Curated events such as Outlook `email-received` and OneDrive `file-created` have built-in objects; passing `object` to them is an error.

## Started by an HTTP call

A caller that starts the flow over HTTP, such as another webhook or script, reaches it through the HTTP Webhook connector: `onEvent({ connector: 'uipath-http-webhook', event: 'http-webhook', connection, folder })`. Caller authentication is set on the connection when it is created in Integration Service; with header authentication, a missing or wrong header returns 401 and starts no run.

The event is webhook-mode. Read its URL with:

```bash
uip is webhooks config uipath-http-webhook --connection-id <CONNECTION_ID> --element-instance-id <ELEMENT_INSTANCE_ID> --output json
```

Both ids come from `uip is connections list --all-folders --output json` (`Id`, `ElementInstanceId`). The URL returns 404 until the flow is deployed with its trigger active.

Read the request from `out('start', …)`:

- JSON-body top-level fields directly;
- parsed `body` and `headers` (header names lower-case);
- `request_body` and `request_headers` as JSON text, which are the fields `filters` take;
- `eventType`.

Query-string parameters are not delivered. Headers include the authentication header: never log or return `headers` whole. The caller receives only acceptance (200 with a `webhookEventId`), not flow output; a caller that needs the run's result is not served by this trigger.

## Filter operators

A filter is `{ field, <operator>: value }` with exactly one operator. The designer vocabulary compiles to the canvas's `filterExpression`:

| Operator | Value | Emitted expression |
|---|---|---|
| `contains`, `startsWith`, `endsWith` | text | `contains(subject,'Invoice')` |
| `equals`, `notEquals` | text, number or boolean | `status=='open'`, ``priority==`3` `` |
| `lessThan`, `lessThanOrEqual`, `greaterThan`, `greaterThanOrEqual` | number, or an ISO date string | ``priority>`3` ``, `to_number(dueDate)<to_number('<DUE_DATE>')` |
| `is`, `isNot` | always `true` | ``hasAttachments==`true` ``, ``isRead!=`true` `` |

`is`/`isNot` are the canvas's "Is"/"Is not" tests and always compare with `true`; `isNot: true` also matches a missing field. For "is false," use `equals: false`. Any other `is`/`isNot` value is refused with `EVENT_FILTER_BAD_VALUE`.

Ordering a plain string is refused with `EVENT_FILTER_BAD_VALUE`: JMESPath compares numbers only, so the subscription would match nothing. Use a number, an ISO-8601 date, or a text operator. A backslash at the end of a filter or `where` value, or before another `\` or a `'`, is refused with `EVENT_FILTER_BACKSLASH`, because JMESPath engines interpret `\\` differently (the specification as one backslash, reference libraries as two), so the subscription could silently never match. A backslash before another character, such as `C:\tmp` or `Finance\Q3`, is retained and reads consistently.

## Debugging an event-started flow

A debug run that starts from an event trigger does not wait for a new event, and it does not take a payload you supply. It starts at once and replays the newest event that already matches the subscription and its filters, read through the bound connection: for `email-received`, the newest matching email in the watched folder. With no matching event, the run faults with `102003 DebugTriggerNoMatches`. Debug inputs set only the declared `.input(...)` values. They never change the trigger's event output, so a sample email or message you describe never reaches the run.

To debug the trigger path:

1. Cause one event that matches the subscription and the filters, with content that exercises the case under test: post the Slack message in the channel, send the email, create the record. It is a real action, so ask the user first. When you have no tool for it, ask the user to do it.
2. Start the debug right after the event exists. An event caused after the debug starts is too late; the run has already read an older one, or faulted.
3. Report which event the run read, from the trigger's output, not the one you meant to send. Another matching event that came in later is newer and wins.

A `waitForEvent` step is the other way round. The run pauses at the step, so start the debug first, then cause the event while the step is running.

A `webhooks`-mode event cannot be debugged this way; deploy to test it. A debug proves downstream wiring and the filter against one stored event. It does not prove that the deployed subscription receives new events; only a real event after deploy proves that ([Testing a polling event live](#testing-a-polling-event-live)).

Do not move the flow to a manual trigger to test it. That tests a different flow.

A debug run applies the same filter as a deployed trigger, so a filter that never matches shows up in debug too. Never add an in-script filter check, or a comment saying debug ignores the filter, to cover for a filter that is not compiled. A missing `filterExpression` is a compile defect.

## Completion contract

Unless the request explicitly requires a live subscription witness, a connector-event start is done after the last edit when all of these hold:

- `uip maestro flow validate` returns `Valid` for the emitted Flow.
- The emitted `.flow` has the intended start-trigger type, scope/filter inputs, bindings, and downstream edges.
- In the compiled `.flow`, each event trigger and wait-for-event node's `inputs.detail.filterExpression` contains a clause for every `where` key that the node's definition lists under `eventParameters` and every `filters` entry. An empty expression is correct only when the node has neither; query and path `where` values go in `queryParameters`/`pathParameters`, not the expression. The runtime reads only this expression. A filter tree in `inputs.detail.configuration`, or `eventParameters` alone, subscribes to every event. `validate` may still return `Valid`, or refuse with `TRIGGER_FILTER_NOT_COMPILED`; either way read the expression. If a clause is missing, fix the source and recompile. Never patch the JSON.

At most one debug run may be used for a downstream behavior question, per [Debugging an event-started flow](#debugging-an-event-started-flow); stop when answered. It is not proof of live delivery. Do not poll or sleep on debug instances or create a scratch solution. Cause a trigger event only as that section says: one matching event, after the user agrees.

If the stated acceptance bar requires live delivery, cause one real platform event and record that witness once. If the environment cannot provide it, report that boundary instead of repeating debug launches.

## Editing an unauthored trigger or wait

Read the node's `inputs.detail.filterExpression` before editing.
`decompile` lifts the filter into the source, so `merge` sees no change to the node.
After the merge, read the emitted `filterExpression` per the [completion contract](#completion-contract); where it is empty although the source has a `filters` or `where` entry, remove the entry and `merge`, then add it back and `merge` again.
A filter the SDK will not write (nested or OR groups): simplify it to what the SDK writes, or recompile it in the designer.

## Testing a polling event live

Apply this section only when the request needs a live event. A polling-mode event (any mode other than `webhooks`) checks for new events once per polling interval, often 5 minutes. Before you cause the event, offer to set the interval to 1 minute: `uip is connections update-polling-interval <connection-id> --polling-interval 1 --output json`. `uip is connections list` does not show the current value, so ask the user for it. When the test is done, set it back to that value, or to 5 if the user does not know it, and tell the user. If the connector rejects the value, keep the interval and tell the user how long one cycle takes.
