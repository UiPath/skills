# Connector events

Resolve a connector event trigger or `wait-for-connector` rule in this order.
If the request forbids tenant calls, skip the steps and keep a placeholder.
`search` reads the cached library, else the tenant through `uip`; `prepare`
calls the tenant.

1. Find the connector and event:

   ```bash
   uip maestro registry search "<QUERY>" --output json
   ```

   The key is `ConnectorKey`. The event is the last segment of `NodeType`
   (`uipath.connector.trigger.<CONNECTOR_KEY>.<EVENT>` or
   `uipath.connector.event.<CONNECTOR_KEY>.<EVENT>`).

2. Bind a connection. It writes the connection and folder entries into
   `bindings.json`. With several candidates, rerun with
   `--connection-id <CONNECTION_ID>`:

   ```bash
   uip maestro registry prepare <CONNECTOR_KEY> --action <EVENT> --output json
   ```

   A generic event (`record-created`, `record-updated`) is refused until you
   pass `--object <OBJECT>`; the refusal lists the connection's objects. A
   curated event takes no `object`.

3. Write one subscription with the `bindings.json` names from step 2. `where`
   holds the event's scope parameters: read them with `uip maestro registry
   describe <NODE_TYPE> --output json` (add `--object <OBJECT>` for a generic
   event); each `eventParameters.<name>` is a `where` key `<name>`, and each
   `filter.<name>` is a `filters` entry `field: '<name>'`. A Data Fabric entity
   scope or resource picker is in
   [Data Fabric pickers](case-runtime.md#triggers-and-live-payloads):

   ```ts
   const SUB = {
     connector: '<CONNECTOR_KEY>', event: '<EVENT>',
     object: '<OBJECT>', // generic event only
     where: { <PARAM>: '<PARAM_VALUE>' },
     filters: [{ field: '<FIELD>', equals: '<FILTER_VALUE>' }],
     connection: '<CONNECTION_NAME>', folder: '<FOLDER_NAME>',
   };
   const start = eventTrigger({ name: 'Record created', subscription: SUB });
   // ... .entryWhen(rule('wait-for-connector', { connector: SUB }))
   ```

   Expression values (`equals: { expression: '=vars.<PATH>' }`) are for a
   `wait-for-connector` rule or task only; `check` refuses one on a trigger.

4. Run the [Validation loop](../SKILL.md#validation-loop) with `--strict`. After compile, open the trigger, each wait-for-connector task and each wait-for-connector rule in the `.case` and read `inputs[name=body].body.filters.expression`. A trigger's is under `data.inputs` (`data.uipath` on the legacy trigger), a task's under `data`, and a rule's under its `uipath`, in a stage's `entryConditions`/`exitConditions`, a task's `entryConditions` or `metadata.caseExitRules` (`rules[][].uipath`). It must contain a clause for every `filters` entry and every event-scope `where` value (a query or path parameter goes to `parameters` instead); with neither, an empty body is correct. The runtime reads only this expression; a filter tree without it matches every event. `validate` may still pass (older CLI) or refuse with `TRIGGER_FILTER_NOT_COMPILED` (newer CLI); either way read the expression. If a clause is missing, fix the source and recompile. Never patch the JSON.

## Placeholder

Step 1 finds no match, a command fails for a reason steps 1-3 do not fix, no
connection exists, or the user declines to bind one: keep a placeholder. Never
fabricate a connector descriptor or node type.

- Trigger: `eventTrigger({ name: 'T02', object: '<OBJECT>', description: '<SYSTEM> <EVENT>' })`
  (SDK 6.32.6 or later). It never starts the case. `object` and `subscription`
  are mutually exclusive.
- Rule: `rule('wait-for-connector')` with no `connector`, and the system and
  event in the `displayName` of its `entryWhen` or `exitWhen` call. It fails
  `validate` (`CONNECTOR_ACTIVITY_MISSING`; `--strict` adds
  `STRICT_CONNECTOR_CONTEXT_INCOMPLETE`). A stage entry rule never fires, a task entry
  rule never starts the task, and an exit rule never exits the stage.

List each placeholder under `Needs:` with what the user must set in the
designer (connector, connection, object, event, filter). List a placeholder
rule also under `Unverified:`. A placeholder rule makes the [final
report](final-report-template.md) first line read `not runnable yet`; a
placeholder trigger does so only when every trigger is one. Only a live
subscription proves the payload shape.

## Known validator finding

A resolved event trigger can report `CASE_MGMT_TRIGGER_BRIDGE_SOURCE_DANGLING`
on its `=response` and `=Error` rows. The CLI validator wrongly reads them as
bridges. Never patch the emitted JSON, and do not retry the loop for it. List it
under `Unverified:`. The report's first line is `not runnable yet`, and you
skip the upload.

<!-- Remove this section when the CLI's findDanglingTriggerBridges skips the =response and =Error sources. -->
