# External agent and automation

An agent or automation hosted outside UiPath (CrewAI, Snowflake Cortex, Salesforce Agentforce, Power Automate) is a connector node: identify it by its node type, `uipath.connector.<connector-key>.<operation>`.
The registry's `Category` (`external-agent` / `external-workflow`) is only a hint; a tenant may list the node as `connector`.
It runs on a connection of that connector.

## Find it

```bash
uip maestro flow registry search '<agent or connector name>' --output json   # the uipath.connector.<key>.<operation> node type
uip maestro registry search '<agent or connector name>' --output json        # the same question asked by the SDK: the connector library when one is pulled, else the tenant's catalog
uip is connections list <connector-key> --all-folders --output json           # an enabled connection, its name and its folder
```

Search a short name (`'Cortex'`, not `'Snowflake Cortex'`): a full product name can match only a connector's HTTP-request tool.
The connector library is optional and speeds `search` up in a Flow project; nothing requires it, and an operation that is not in it is prepared from the tenant.

## Prepare it, then write the call

The loop (author, `check`, run each printed `fix`, `check`) is in [registry-loop.md](registry-loop.md).

```bash
uip maestro registry prepare <connector-key> --action <operation>
uip maestro registry describe uipath.connector.<connector-key>.<operation>
```

`prepare` reads the tenant's node and writes the operation's definition and its typed module into the project's lock, `.flow-sdk/registry/`; it writes no `bindings.json` and no `connectors-local/`.
`describe` prints the operation's page from the lock: its required and optional inputs (a dotted name such as `inputs.email_content` is a nested object in the source), its lookups, its outputs, and an example that compiles.
Write the call from that page with `connector(...)` like any connector ([connector-params.md](connector-params.md)); `rawNode` is not an option for a `uipath.connector.*` type.
For example, an agent operation with a message input and an agent picker (the connector key and operation come from the search):

```ts
.step('ask', connector('<CONNECTOR_KEY>', '<OPERATION>', {
  message: { text: input('question') },
  agent_id: lookup('<CONNECTOR_KEY>', '<OPERATION>', 'agent_id').by('DeveloperName', '<AGENT_NAME>'),
}, { connection: '<CONNECTION_NAME>', folder: '<FOLDER_NAME>' }))
```

- Required inputs are the page's `Required inputs`; `registry get` may not list them (CrewAI's `inputs.email_content`).
- A picker input such as `agent_id` is a lookup: write `lookup(...)` with the name you know, and let the ledger hold the id the connector sends rather than pasting an id ([connector-params.md](connector-params.md)). `check` prints the exact `registry prepare ... --resolve` command for each lookup it finds unresolved (`LOOKUP_UNRESOLVED`); run it, then `check` again. (This build's `registry prepare --help` lists `--resolve` as not implemented, while `check` prints it and the code handles it: if the command refuses, say so and report the lookup as unresolved.)
- `connection` and `folder` are the tenant's names for the connection and its folder. Until `registry prepare` has answered them, `check` prints the command (`LEDGER_ROW_MISSING`) and `compile` writes a placeholder connection.
- The node runs as the connector object says (`sync`, `async` or `hybrid`). This build writes `executionType: null` in the node and does not read the object's execution type, so an async or hybrid agent may not wait for its result: tell the user, and verify with a real run.
- To run it, `uip solution resources refresh` and `uip maestro flow debug <Name>` ([CLI-LOOP.md](CLI-LOOP.md)); ask first ([operate.md](operate.md#debug--a-real-end-to-end-run)).
