# Connector events

A connector wait is a `waitForConnector` task or a `wait-for-connector` rule.
The connector loop (definition, connection, `check`, the `fix` line) is in [Connector registry guide](connector-registry-guide.md).
If the request forbids tenant calls, skip the steps and keep a placeholder.

## What is built

- A wait that names `{ connector, event, connection, folder }`, as a task or as a rule.
- A placeholder: a wait rule with no `connector`, and an event trigger with no `subscription`.

An event trigger with a `subscription`, and `where`, `filters` or `object` on a wait or a wait rule, are not built in this preview: `check` refuses them by name.
The workable form is a wait with the four members and no filter.
List the event's scope and filters under `Needs:` for the user to set in the designer, and do not invent a filter.

## Steps

1. Find the connector and event: `uip maestro case registry search -t typecache-triggers -f connectorKey=<CONNECTOR_KEY> --output json`. The event is the last segment of the node type (`uipath.connector.trigger.<CONNECTOR_KEY>.<EVENT>`).
2. Fetch its definition once: `uip maestro registry prepare uipath.connector.trigger.<CONNECTOR_KEY>.<EVENT>`. `registry describe` does not describe a trigger in this build.
3. Write the wait with the connection and folder as the tenant spells them:

   ```ts
   const HOOK = { connector: '<CONNECTOR_KEY>', event: '<EVENT>', connection: '<CONNECTION_NAME>', folder: '<FOLDER_NAME>' };
   // a task:  .task('Wait for callback', t => t.waitForConnector(HOOK).required().entryWhen(rule('current-stage-entered')))
   // a rule:  .entryWhen(rule('wait-for-connector', { connector: HOOK }))
   ```

4. `uip maestro case check <Name>.case.ts`. A connection with no answer in the ledger is a warning with a `fix` line; run the command it prints (spelled `uip maestro registry prepare ...`), then check again.
5. Run the [validation loop](../SKILL.md#validation-loop) with `--strict`.

## Placeholder

Step 1 finds no match, a command fails for a reason steps 1 to 4 do not fix, no connection exists, or the user declines to bind one: keep a placeholder.
Never fabricate a connector descriptor or node type.

- Trigger: `eventTrigger({ name: 'T02', description: '<SYSTEM> <EVENT>' })`. It never starts the case.
- Rule: `rule('wait-for-connector')` with no `connector`, and the system and event in the `displayName` of its `entryWhen` or `exitWhen` call. It fails `validate` (`CONNECTOR_ACTIVITY_MISSING`; `--strict` adds `STRICT_CONNECTOR_CONTEXT_INCOMPLETE`). A stage entry rule never fires, a task entry rule never starts the task, and an exit rule never exits the stage.

List each placeholder under `Needs:` with what the user must set in the designer (connector, connection, event, filter).
List a placeholder rule also under `Unverified:`.
A placeholder rule makes the [final report](final-report-template.md) first line read `not runnable yet`; a placeholder trigger does so only when every trigger is one.
Only a live subscription proves the payload shape.
