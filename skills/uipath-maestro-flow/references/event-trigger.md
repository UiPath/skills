# Connector Events

*Exact signatures, fields, and defaults: `onEvent()`, `waitForEvent()`.*

A subscription starts a Flow or pauses a running path:

- `.trigger(onEvent({ connector, event, where?, filters?, connection, folder, version? }))`
- `.step(name, waitForEvent({ connector, event, where?, filters?, connection, folder, version? }))`
- Both accept a generated trigger descriptor plus options.

`connection` and `folder` are required `bindings.json` labels. Without them, the node compiles to `connectionId: null`; `uip maestro flow validate` refuses it and `check` reports `BINDING_MISSING` first.

## At a glance

Use an Integration Service event subscription to start or pause a Flow. Every id-valued `where` parameter must be a `lookup()` token, except on Data Fabric entity events: their scope fields are plain values (`entityScope` is `'tenant'` or `'folder'`, `tenantEntityName` the entity's name), and a resource picker field (`folderEntityName`, or any field with a `<FIELD>_folderKey` input beside it; see [connector-params.md](connector-params.md#resource-picker-fields)) takes `{ name, folder }`, even though `registry prepare` and `registry describe` list them as lookup fields; see [data-fabric.md](data-fabric.md#one-product-two-surfaces). Run `registry prepare <key> --action <event>` to resolve the others, write bindings, and store the vocabulary validated by `check`. Wrong-case filter fields are errors because the platform silently drops them. Generic `record-created`/`record-updated` events require `object: '<Entity>'`, never `object` in `where`.

A debug run from an event trigger reads the newest event that already matches, so cause the event first, then start the debug ([Debugging an event-started flow](#debugging-an-event-started-flow)).

## Tenant discovery — `check` names it, `prepare` does it

Author the subscription with `lookup()` for every id-valued parameter except a resource picker field, which takes `{ name, folder }` ([Resource picker fields](connector-params.md#resource-picker-fields)), then run one `prepare`:

```ts
.trigger(onEvent({
  connector: 'uipath-microsoft-outlook365', event: 'email-received',
  where: {
    parentFolderId: lookup({ connector: 'uipath-microsoft-outlook365', event: 'email-received' },
      'parentFolderId').by('displayName', 'Inbox'),
  },
  filters: [{ field: 'subject', contains: 'Approval' }],
  connection: 'outlook', folder: 'shared',
}))
```

```bash
uip maestro registry prepare uipath-microsoft-outlook365 --action email-received \
  --resolve parentFolderId:displayName=Inbox
```

That one command replaces the manual sequence: it discovers the connection; writes both `bindings.json` entries (connection id and folder key, as connector-action prepare does); fetches the connection-scoped event definition; records a generic event's object decision (`--object <name>`, using the same matching ladder as actions); stores `where`/filter vocabulary in `.flow-sdk/connectors-local/` for offline `check`; and records each `--resolve` in `resolutions.json` for `compile`.

`check` validates every `where` key and `filters[].field` against the prepared vocabulary. An unknown filter leaf is an ERROR, `EVENT_FILTER_UNKNOWN_FIELD`, because the platform would silently drop it and the deployed trigger would fire on events the filter should exclude. Prepare refuses an event object requiring a BYOA (bring-your-own-app) connection and reports usable connections, instead of a runtime fault with an unrelated webhook error. For a `webhooks`-mode event, it prints the URL-registration step; it cannot be tested locally, so deploy to test it.

Do not run `uip is triggers objects` / `triggers describe` / `resources run list` manually or paste ids into `where`: prepare performs the same calls deterministically, and pasted ids become invalid after a connection move. Before finishing, inspect `inputs.detail.eventParameters` and confirm it contains the selected id and that connection/folder bindings use the discovery connection. Then run the compiled-filter check in the completion contract.

`contains` is case-sensitive substring matching; preserve scenario casing. If a known tenant event is absent after refreshing the registry/cache, report a cache-generation gap. Do not invent a node type, binding, or field, or patch a prebuilt sample/cache entry to make the event appear.

## Generic events: name the object

Most connectors expose their record events generically — `record-created`,
`record-updated` (Salesforce, ServiceNow, Jira, Dynamics, …). Data Fabric is
not one of them: its record events are curated, with the object built in.
One node type covers every object of the connection, so the subscription must
say which one with `object`. It is not an event parameter: these operations
take none, so `where` stays empty and `check` refuses a subscription that
omits `object` (`EVENT_GENERIC_NO_OBJECT`) or puts the object in `where`.

```ts
<!--skill-flavor:generic-event-import:start-->
import { RecordCreated, RecordUpdated } from './connectors/uipath-salesforce-sfdc.ts';
<!--skill-flavor:generic-event-import:end-->

// Start when an Opportunity is created with CloseDate before 2026-08-04.
.trigger(onEvent(RecordCreated, {
  object: 'Opportunity',
  filters: [{ field: 'CloseDate', lessThan: '2026-08-04' }],
  connection: 'salesforce', folder: 'shared',
}))

// Pause until an Account record is updated.
.step('updated', waitForEvent(RecordUpdated, {
  object: 'Account', connection: 'salesforce', folder: 'shared',
}))
```

The objects come from the bound connection, never from a guess. Prepare the
event for the object, as for any event (above); prepare matches the name
against the connection's objects. Without `--object` it refuses with
`EVENT_OBJECT_REQUIRED` and lists the objects the connection has:

```bash
uip maestro registry prepare uipath-salesforce-sfdc --action record-updated \
  --object Account
```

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

## Answering a Slack button click

A flow started by a Slack button click cannot open a modal. `views.open` needs the click's `trigger_id`, which Slack expires after 3 seconds. The flow starts later than that, so Slack returns `expired_trigger_id`. If the user asks for a modal, say so before you build, and offer one of these:

- A message only the clicker sees: `POST /chat.postEphemeral` with the clicker's user id, through the Slack connection ([http.md](http.md#managed-authentication), `targetConnector`).
- A reply in the message's thread: the connector's `send-message-to-channel` with `thread_ts` set to the message's timestamp.
- The payload's `response_url`, valid for 30 minutes and 5 uses. It is on `hooks.slack.com`, so call it with managed `http()` and no connection. The Slack connection reaches only `slack.com/api`.

A real modal needs an app that answers Slack within the 3 seconds. A failed `slack.com/api` call still returns HTTP 200: check `ok` ([http.md](http.md#a-failure-inside-a-200)).

## Filter operators

A filter is `{ field, <operator>: value }` with exactly one operator. The designer vocabulary compiles to the canvas's `filterExpression`:

| Operator | Value | Emitted expression |
|---|---|---|
| `contains`, `startsWith`, `endsWith` | text | `contains(subject,'Invoice')` |
| `equals`, `notEquals` | text, number or boolean | `status=='open'`, ``priority==`3` `` |
| `lessThan`, `lessThanOrEqual`, `greaterThan`, `greaterThanOrEqual` | number, or an ISO date string | ``priority>`3` ``, `to_number(dueDate)<to_number('2026-08-04')` |
| `is`, `isNot` | always `true` | ``hasAttachments==`true` ``, ``isRead!=`true` `` |

`is`/`isNot` are the canvas's "Is"/"Is not" tests and always compare with `true`; `isNot: true` also matches a missing field. For "is false," use `equals: false`. Any other `is`/`isNot` value is refused with `EVENT_FILTER_BAD_VALUE`.

Ordering a plain string is refused with `EVENT_FILTER_BAD_VALUE`: JMESPath compares numbers only, so the subscription would match nothing. Use a number, an ISO-8601 date, or a text operator. A backslash at the end of a filter or `where` value, or before another `\` or a `'`, is refused with `EVENT_FILTER_BACKSLASH`, because JMESPath engines interpret `\\` differently (the specification as one backslash, reference libraries as two), so the subscription could silently never match. A backslash before another character, such as `C:\tmp` or `Finance\Q3`, is retained and reads consistently.

## Debugging an event-started flow

A debug run that starts from an event trigger does not wait for a new event, and it does not take a payload you supply. It starts at once and replays the newest event that already matches the subscription and its filters, read through the bound connection: for `email-received`, the newest matching email in the watched folder. With no matching event, the run faults with `102003 DebugTriggerNoMatches`. Debug inputs set only the declared `.input(...)` values. They never change the trigger's event output, so a sample email or message you describe never reaches the run.

To debug the trigger path:

1. Cause one event that matches the subscription and the filters, with content that exercises the case under test: post the Slack message in the channel, send the email, create the record. It is a real action, so ask the user first. Name the event, its target (the channel, mailbox or entity), and that a deployed copy of this flow with an active subscription also runs on it. When you have no tool for it, ask the user to do it.
2. Start the debug right after the event exists. An event caused after the debug starts is too late; the run has already read an older one, or faulted.
3. Report which event the run read, from the trigger's output, not the one you meant to send. Another matching event that came in later is newer and wins.

A `waitForEvent` step is the other way round. The run pauses at the step, so start the debug first, then cause the event while the step is running.

<!--skill-flavor:event-debug-readback:start-->
To read the trigger's output, add `event:variables.elements[?elementId=='<TRIGGER_ID>'].outputs` to the standard debug filter, which keeps only declared outputs. `<TRIGGER_ID>` is the trigger node's id in the `.flow`: `start` unless the flow sets `.triggerId(...)`, or the `.entryPoint(...)` id for another root.

For a `waitForEvent` step, run `uip maestro flow debug <project-dir> --timeout 90 --output json`. It ends with `ErrorCode: timeout` while the run waits; take `Data.instanceId`. Cause the event once, after asking as in step 1. Then read `uip maestro flow debug-instance status <INSTANCE_ID> --output json` until the run ends, at most 10 reads. If it has not ended, report the run as paused at the wait, with its `instanceId`.
<!--skill-flavor:event-debug-readback:end-->

A `webhooks`-mode event cannot be debugged this way; deploy to test it. A debug proves downstream wiring and the filter against one stored event. It does not prove that the deployed subscription receives new events; only a real event after deploy proves that ([Testing a polling event live](#testing-a-polling-event-live)).

Do not move the flow to a manual trigger to test it. That tests a different flow.

A debug run applies the same filter as a deployed trigger, so a filter that never matches shows up in debug too. Never add an in-script filter check, or a comment saying debug ignores the filter, to cover for a filter that is not compiled. A missing `filterExpression` is a compile defect.

## Completion contract

Unless the request explicitly requires a live subscription witness, a connector-event start is done after the last edit when all of these hold:

- `uip maestro flow validate` returns `Valid` for the emitted Flow.
- The emitted `.flow` has the intended start-trigger type, scope/filter inputs, bindings, and downstream edges.
- In the compiled `.flow`, each event trigger and wait-for-event node's `inputs.detail.filterExpression` contains a clause for every `where` key that `uip maestro registry describe <event node type>` lists under `eventParameters`, and every `filters` entry. An empty expression is correct only when the node has neither; query and path `where` values go in `queryParameters`/`pathParameters`, not the expression. The runtime reads only this expression. A filter tree in `inputs.detail.configuration`, or `eventParameters` alone, subscribes to every event. `validate` may still return `Valid` (older CLI) or refuse with `TRIGGER_FILTER_NOT_COMPILED` (newer CLI); either way read the expression. If a clause is missing, fix the source and recompile. Never patch the JSON.

At most one debug run may be used for a downstream behavior question, per [Debugging an event-started flow](#debugging-an-event-started-flow); stop when answered. It is not proof of live delivery. Apart from the `waitForEvent` wait in that section, do not poll or sleep on debug instances. Do not create a scratch solution. Cause a trigger event only as that section says: one matching event, after the user agrees.

If the stated acceptance bar requires live delivery, cause one real platform event and record that witness once. If the environment cannot provide it, report that boundary instead of repeating debug launches.

## Editing an unauthored trigger or wait

Read the node's `inputs.detail.filterExpression` before editing. `decompile` lifts the filter into the source, so `merge` sees no change to the node. From SDK 6.134.9, `merge` rebuilds a missing expression from the filter tree and reports `event-filter-repaired`. On `event-filter-unsupported` (nested or OR groups, or a value the SDK will not compile), simplify the filter to what the SDK writes, or recompile it in the designer. On an older SDK, which reports nothing and leaves the expression empty, remove the `filters` (or `where`) entry and `merge`, then add it back and `merge` again. Then check the emitted `filterExpression` per the [completion contract](#completion-contract).

## Testing a polling event live

Apply this section only when the request needs a live event. A polling-mode event (any mode other than `webhooks`) checks for new events once per polling interval, often 5 minutes. Before you cause the event, offer to set the interval to 1 minute: `uip is connections update-polling-interval <connection-id> --polling-interval 1 --output json`. `uip is connections list` does not show the current value, so ask the user for it. When the test is done, set it back to that value, or to 5 if the user does not know it, and tell the user. If the connector rejects the value, keep the interval and tell the user how long one cycle takes.
