# Connector tasks and the registry loop

A connector task or a connector wait names a connector, an operation and a connection of the tenant.
The package learns those from the project's registry, never from a file you write.

## Where tenant facts live

- `.flow-sdk/registry` beside the Case project (`project.uiproj` declares `CaseManagement`, so the Case registry is the one asked) holds two things: a lock of definitions (one per operation) and a ledger of resolved names (connections, folders, published resources, lookups).
- `check`, `compile`, `decompile` and `merge` read it with no network call. Only `registry prepare` reaches the tenant, through `uip`.
- `bindings.json`, `connectors-local` and `resources.json` are gone. `--bindings`, `--library`, `--connectors-local` and `--resources` are accepted and read by nothing: do not pass them.
- A connection is named by its real name in the tenant and its folder, as they are spelled there: `connection: 'Team Slack', folder: 'Shared'`. A label of your own (`slack`, `shared`) binds nothing.

## The loop

1. Fetch the operation's definition once: `uip maestro registry prepare uipath.connector.<CONNECTOR_KEY>.<OPERATION>`. It needs a logged-in `uip`. Without a tenant, `--definition <file>` takes the saved output of `uip maestro case registry get <ACTIVITY_TYPE_ID> -t typecache-activities --connection-id <CONNECTION_ID> --output json` (find the id with `uip maestro case registry search -t typecache-activities -f connectorKey=<CONNECTOR_KEY> --output json`). A definition saved from the Flow registry is refused in a Case project.
2. Read the operation's page: `uip maestro registry describe uipath.connector.<CONNECTOR_KEY>.<OPERATION>`. It lists the required and optional inputs by name (a dotted name is one input), the outputs, the lookups, and an example for Case that compiles. Copy the example and fill its values. It works from the lock, so it prints nothing until step 1 ran. It does not describe a connector trigger.
3. Write the call: `.connector('<CONNECTOR_KEY>', '<OPERATION>', { <INPUTS> }, { connection: '<CONNECTION_NAME>', folder: '<FOLDER_NAME>' })`. Required inputs missing, or a name the operation does not have, fail `check` with the list of the names it has.
4. `uip maestro case check <Name>.case.ts`. A connection or folder with no answer in the ledger is a warning, and compile writes a placeholder connection (the empty id) that nothing can run. The finding's `fix` line is the exact command to run, for example `registry prepare <CONNECTOR_KEY> --connection '<CONNECTION_NAME>' --folder <FOLDER_NAME>`; run it with `uip maestro` before it (`uip maestro registry prepare ...`), then `check` again until the warning is gone.
5. A name the tenant does not know ("no folder named ... was seen") means the name is wrong: take the real one from the tenant (`uip or folders list`), or ask the user. Never invent one.

`check` takes the source file alone: `--source` is accepted and is the default, so leave it out.

## Lookups

A connector input that takes an id the user only knows by name (a Slack channel by email, a Jira project by key) is written as a lookup, and the ledger holds the id found:

```ts
import { casePlan, rule } from '@uipath/maestro-builder-sdk/case';
import { lookup } from '@uipath/maestro-builder-sdk';

export default casePlan('notify-lookup')
  .name('NotifyLookup')
  .identifier('NL')
  .stage('Notify', (s) => s
    .required()
    .entryWhen(rule('case-entered'))
    .exitWhen(rule('required-tasks-completed'), { marksStageComplete: true })
    .task('Post to Slack', (t) => t
      .connector('uipath-salesforce-slack', 'send-message-to-user', {
        channel: lookup('uipath-salesforce-slack', 'send-message-to-user', 'channel').by('profile.email', '<USER_EMAIL>'),
        messageToSend: 'Your request was approved.',
        send_as: 'bot',
      }, { connection: 'Team Slack', folder: 'Shared' })
      .required()
      .entryWhen(rule('current-stage-entered'))))
  .completeWhen(rule('required-stages-completed'));
```

- `lookup` is imported from `@uipath/maestro-builder-sdk`, not from `/case`. The page from `registry describe` lists the fields that take a lookup, the names each is matched by, and the helpers (`.byEmail(v)`, `.byId(v)`).
- A lookup stands as the whole value of a connector input, or as an element of a list input. Anywhere else (a task input of another kind, an option, a key) is refused.
- An identity field (the lookup's own id) takes a plain input: write the id as text, with no `lookup`.
- Until the ledger has the value, `check` reports the token as unresolved with the command that fills it, and `compile` leaves the value out. Run the command the finding prints, from the project folder that holds the `.case.ts`: `--resolve` works for Case, though the command's own `--help` still lists it as not implemented.
  When the tenant cannot list a collection, `prepare` names the `--records <FIELD>=<FILE>` form: hand it the saved output of `uip is resources run list …`.
  When `prepare` reports no matching record, the value is absent on that connection: say so and leave the task blank with `.unresolved('connector')`; never replace the token with an id the user types.

## Connector waits and event triggers

- `waitForConnector({ connector, event, connection, folder })` and `rule('wait-for-connector', { connector: <the same object> })` work with those four members and a definition of the trigger in the lock.
- The placeholder forms need no definition: `eventTrigger({ name, description })`, and `rule('wait-for-connector')` with no `connector`. See [Connector events](connector-event-guide.md).

## Not built in this preview

Each of these is refused by name, and none has a workaround in source:

- An event trigger with a `subscription`, and `where`, `filters` and `object` on a wait or on a wait rule.
- `object` and `carriedFields` in a connector task's options.
- A file input of a connector operation (a multipart part such as `file`): `check` says a file part is not implemented. Keep the task blank (`.unresolved('connector')`) and tell the user to attach the file in the designer.
