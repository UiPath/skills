# Connector events

Resolve a connector event trigger or `wait-for-connector` rule in this order.
Each command calls the tenant through `uip`.

1. Find the connector and event:

   ```bash
   uip maestro registry search "<QUERY>" --output json
   ```

   The key is `ConnectorKey`. The event is the last segment of `NodeType`
   (`uipath.connector.trigger.<CONNECTOR_KEY>.<EVENT>` or
   `uipath.connector.event.<CONNECTOR_KEY>.<EVENT>`).
   No match, or the command fails: report the error and use the placeholder
   ([Triggers](case-runtime.md#triggers-and-live-payloads)).

2. Bind a connection. It finds the connection and writes the connection and
   folder entries into `bindings.json`. With several candidates, rerun with
   `--connection-id <CONNECTION_ID>`. No connection, or the user declines to
   bind one: stop and use the placeholder:

   ```bash
   uip maestro registry prepare <CONNECTOR_KEY> --action <EVENT> --output json
   ```

3. A generic event (`record-created`, `record-updated`) watches one object. Step 2
   refuses it and lists the connection's objects. Rerun step 2 with
   `--object <OBJECT>`. A curated event takes no `object`: omit it and do not pass `--object`.

4. Write the subscription. Use the `bindings.json` names from step 2 as
   `connection` and `folder`. `where` scopes the event, `filters` narrow it.
   With `equals`, `contains` and similar filters, one shape serves the trigger and the rule:

   ```ts
   const SUB = {
     connector: '<CONNECTOR_KEY>', event: '<EVENT>', object: '<OBJECT>',
     filters: [{ field: '<FIELD>', equals: '<VALUE>' }],
     connection: '<CONNECTION_NAME>', folder: '<FOLDER_NAME>',
   };
   const start = eventTrigger({ name: 'Record created', subscription: SUB });
   // casePlan(...).trigger(start) ... .entryWhen(rule('wait-for-connector', { connector: SUB }))
   ```

   `isOneOf`, `isEmpty`, `isNotEmpty` and expression values
   (`equals: { expression: '=vars.<PATH>' }`) are valid only on a
   `wait-for-connector` rule or task. Never put them on an event trigger:
   `check` refuses an expression value (`EVENT_FILTER_EXPRESSION`), but
   `check` and `compile` accept the other three, and only the TypeScript type
   rejects them. A generated descriptor,
   `eventTrigger(<DESCRIPTOR>, { where, object, filters, connection, folder })`,
   is the same subscription, typed.

5. Run the [Validation loop](../SKILL.md#validation-loop) with
   `--strict` on `validate`.

An unresolved `wait-for-connector` rule fails `validate` with
`CONNECTOR_ACTIVITY_MISSING`; `--strict` adds `STRICT_CONNECTOR_CONTEXT_INCOMPLETE`.
A placeholder trigger passes `validate`.

Interim: a resolved event trigger can report `CASE_MGMT_TRIGGER_BRIDGE_SOURCE_DANGLING`
on its `=response` and `=Error` output rows. The CLI validator reads them as
bridges. Never patch the emitted JSON. List it under `Unverified:`. If it is the only `validate` error, write `not runnable yet` on the first line and one sentence that this known false finding is the only error.
Remove this note when the CLI exempts those rows.
