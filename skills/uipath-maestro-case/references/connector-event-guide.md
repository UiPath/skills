# Connector events

Resolve a connector event trigger or `wait-for-connector` rule in this order.
Needs a logged-in `uip`.

1. Find the connector and event:

   ```bash
   uip maestro registry search "<QUERY>" --output json
   ```

   The key is `ConnectorKey`. The event is the last segment of `NodeType`
   (`uipath.connector.trigger.<CONNECTOR_KEY>.<EVENT>`).

2. Bind a connection. It finds the connection and writes the connection and
   folder entries into `bindings.json`. With several candidates, rerun with
   `--connection-id <CONNECTION_ID>`:

   ```bash
   uip maestro registry prepare <CONNECTOR_KEY> --action <EVENT> --output json
   ```

3. A generic event (`record-created`, `record-updated`) watches one object. Step 2
   refuses it and lists the connection's objects. Rerun step 2 with
   `--object <OBJECT>`. A curated event has no `object`; `check` refuses one.

4. Write the subscription. Use the `bindings.json` names from step 2 as
   `connection` and `folder`. `where` scopes the event, `filters` narrow it.
   With literal filters, one shape serves the trigger and the rule:

   ```ts
   const SUB = {
     connector: '<CONNECTOR_KEY>', event: '<EVENT>', object: '<OBJECT>',
     filters: [{ field: '<FIELD>', equals: '<VALUE>' }],
     connection: '<CONNECTION_NAME>', folder: '<FOLDER_NAME>',
   };
   const start = eventTrigger({ name: 'Record created', subscription: SUB });
   // casePlan(...).trigger(start) ... .entryWhen(rule('wait-for-connector', { connector: SUB }))
   ```

   A filter that compares to a case expression (`expression: '=vars...'`) is
   valid on the rule only; an event trigger refuses it. A generated descriptor,
   `eventTrigger(<DESCRIPTOR>, { where, object, filters, connection, folder })`,
   is the same subscription, typed.

5. Run `uip maestro case check <FILE> --source`, compile, then `uip maestro
   case validate <FILE> --strict`.

An unresolved `wait-for-connector` rule fails `validate` with
`CONNECTOR_ACTIVITY_MISSING`; `--strict` adds `STRICT_CONNECTOR_CONTEXT_INCOMPLETE`.
A placeholder trigger passes `validate`.
