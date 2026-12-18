# The registry loop: tenant facts, names, and `registry prepare`

Everything the tenant knows that a source needs lives in one folder of the project, `.flow-sdk/registry/`.
There is no `bindings.json`, no `connectors-local/`, no `connectors/`, and no `resources.json`.
The flags `--bindings`, `--library`, `--connectors-local`, and `--resources` are accepted and read by nothing; never pass them.

```text
.flow-sdk/
  <Name>.flow.ts                      the source
  compiled.json                       what the last compile wrote (the SDK keeps it; never edit it)
  registry/
    connector/<key>/<operation>/definition.json
    connector/<key>/index.ts          the generated typed module a source may import
    process/ agent/ entity/ ...       one folder per kind of tenant thing
    resolved.json                     the ledger: the ids that names were resolved to
```

- The **lock** (`definition.json` files and the typed modules) holds node and operation definitions exactly as the tenant serves them.
- The **ledger** (`resolved.json`) holds what a name resolved to: a connection id, a folder key, a Slack user id, an entity key, a process key.
- `check`, `compile`, `merge`, and `decompile` read both and never ask the tenant.
  Only `registry prepare` talks to a tenant, and it never picks among several matches, never prompts, and never creates a resource.
- The folder is not part of the deliverable: Studio Web reads none of it, and `uip solution pack` and `upload` leave `.flow-sdk/` out.
  `decompile` and `merge` work from the definitions the artifact carries, so a missing folder costs a `prepare`, not the flow.
- Never hand-edit anything under `.flow-sdk/registry/`, and never edit an emitted `.flow` or `bindings_v2.json`: the next `compile` or `merge` rewrites them.

## Names, not labels

A source names a connection by the tenant's real connection name and a folder by its real name or path:

```ts
connector('uipath-atlassian-jira', 'get-issue', { issueId: input('issueId') },
  { connection: '<CONNECTION_NAME>', folder: '<FOLDER_NAME>' })
```

- A label that matches no connection (`'slack'`, `'shared'`) no longer binds.
  It compiles to a placeholder: the empty GUID for the connection and for the folder, with two binding rows, and `check` warns `LEDGER_ROW_MISSING` with the exact `registry prepare` command that fills the row.
- `connection` or `folder` alone is allowed: the row is asked by that one name and `prepare` fills in the other from the tenant.
- A placeholder is never a finished flow: the run faults at dispatch.
  Run the printed command, then `check` again.
- Never type a connection id or a folder key into a source, and never copy one from another flow or session.
  A value read from the tenant by `prepare` is the only right one.

## The loop: author, check, run each printed `fix`, check, compile

1. **Choose the node** from a search ([below](#the-registry-verbs)), and read its page.
2. **Author** the source from the task's words: the intended fields, `lookup()` tokens for ids ([connector-params.md](connector-params.md#resolving-connection-scoped-reference-values)), `{ object: '<name-as-the-task-said-it>' }` for a generic operation.
   Authoring never waits on `prepare`.
3. Run `uip maestro flow check .flow-sdk/<Name>.flow.ts`.
   Every actionable finding carries a `fix` line, in the text and in `--json` (`diagnostics[].fix`): the exact command to run next.
4. Run each printed `fix`, in this order when several are owed: the lock entry, then the connection row, then lookups, objects, and parent fields.
5. Run `check` again until it is clean, then `compile`.

What `check` asks for, and the command it prints:

| Finding | The command it prints fills |
|---|---|
| `CONNECTOR_NOT_IN_LIBRARY` (also printed for any node type with no lock entry), `NODE_TYPE_NO_DEFINITION` | the lock entry: `uip maestro registry prepare <node type>` |
| `LEDGER_ROW_MISSING` | a connection row: `uip maestro registry prepare <connector key> --connection <name> --folder <name>` |
| `LOOKUP_UNRESOLVED` | a lookup row: `uip maestro registry prepare <connector key> --action <operation> --resolve <field>:<by>=<value> --connection <name> --folder <name>` |
| `CONNECTOR_OBJECT_UNPREPARED` | a generic operation's object: `... --action <operation> --object <object> --connection <name> --folder <name>` |
| `FIELDS_UNPREPARED` (warning) | a parent-field list: `... --action <operation> -f <parent>=<value> ... --connection <name> --folder <name>` |

- The printed command spells the program as it was run: `uip maestro registry prepare ...` under `uip`, `npx flow-sdk registry prepare ...` when the package is run directly.
  Use the `uip` spelling.
- `CONNECTOR_OBJECT_REQUIRED` and `CONNECTOR_OBJECT_NOT_GENERIC` are source fixes, not prepares: add `{ object: '<name>' }`, or remove it from a single operation.
- `compile` does not run `check` and still writes what it can: an unresolved lookup is left out of the node, a missing connection row compiles to the placeholder.
  So run `check` last, and never report a flow done while one of these findings stands.
- When `prepare` cannot ask the tenant (no session, a sandbox), it says so with a `fix` that names the offline form: [offline inputs](#offline-inputs).

## Finding the real names

```bash
uip is connections list <connector-key> --all-folders --output json
```

Each record has the connection `Name`, its `Folder` (the folder's own name, not its path), `FolderKey`, and `State`.
Always pass `--all-folders`: the default listing is the user's own folder, and a connection shared from another folder is invisible without it.
Write the `Name` and the folder's name in the source.
`prepare` finds the ids itself.

- Several connections can share one name in different folders.
  `prepare` then refuses with `LEDGER_CONNECTION_AMBIGUOUS` and lists every candidate; give the `folder` that disambiguates, or ask the user.
  Headless, take the candidate in the folder the request names; with none named, stop and list it under Open questions as **[REQUIRED]**.
- `LEDGER_CONNECTION_ABSENT` lists the names the folder does hold; `LEDGER_FOLDER_WRONG` means no folder, or several, matched the name.
  Do not search Orchestrator for a folder beyond one `uip or folders get "<path>"` when the request names a path.
- A requested `Shared/<name>` is written as the folder `<name>` or the path the tenant lists; copy what the listing shows.
- Give `connection:` and `folder:` different values.
  One value for both finds a connection named like a folder, or nothing.

### No connection yet

When the tenant has no enabled connection for a connector (`prepare` reports `LEDGER_CONNECTION_ABSENT`, or the listing shows none), start these steps then, not at the end.
A node with custom fields, dependent fields, or lookups cannot be finished without a live connection.
Keep building the nodes that do not need it, and finish this node after the user is done.
Headless: author only the fields the operation page lists, and report the node as unfinished.
Until then the node stays on the placeholder row, and `LEDGER_ROW_MISSING` for that connector is expected: report it, never clear it with a made-up id, and never report the flow done.

1. List the connectors the flow needs and the ones that have no connection.
   Tell the user which, in one message.
2. For each one, run `uip is connections create <connector-key> --no-wait --output json`, plus `--folder-path <folder>` or `--folder-key <key>` when the flow runs from a folder other than the user's Personal Workspace.
   It prints `AuthUrl`: give the user the whole link as it prints, query string included, and say when it expires (`ExpiresAt` is epoch time: give local time or minutes from now).
   After it expires, run the command again.
   Never build or guess a connections URL, and never send the user to Orchestrator or another host.
3. Ask the user to finish the setup in the browser and tell you when done.
   Then confirm with `uip is connections list <connector-key> --all-folders --output-filter "[?State=='Enabled'].{Name:Name,Folder:Folder}" --output json`.
4. Run the `registry prepare ... --connection <name> --folder <name>` that `check` prints, for every node of that connector.
5. A tenant error from `connections create` is not proof that Integration Service is off.
   Quote the error to the user.

## The registry verbs

All five are `uip maestro registry <verb>`.
They run from the project folder.

| Verb | What it does | Notes |
|---|---|---|
| `search [words...]` | finds nodes in the family's own registry | `--connector <key>` narrows to one connector, `--limit <n>`; `--family flow\|bpmn\|case` states the family where no project decides it |
| `describe <node type>` | prints the operation page from the lock: inputs, outputs, lookups, parent fields, an example that compiles | the entry must be in the lock: `prepare` first; `--object <name>` for a generic operation's object |
| `prepare <target>` | fills the lock and the ledger | the only verb that asks a tenant: [the forms](#the-forms-of-prepare) |
| `pull` | downloads the optional connector library | Flow only; never required |
| `path` | prints where the lock (`--root`: the library cache) is | `uip maestro registry path` |

- **Each family asks its own registry.**
  A Flow project searches the Flow catalog, a BPMN project the BPMN one, a Case project the Case one, and there is no fallback across families or to Integration Service.
  `project.uiproj` decides the family.
- **The page is the guide to an operation.**
  After `prepare <node type>`, `describe <node type>` prints the tenant-true page, and its example is code that compiles.
  When a search row has a `markdownPath`, the page there describes the operation before it is prepared; its first lines say to prepare.
  Copy output names from the page's `## Outputs`: they are case-sensitive and `check` does not verify them unless the definition declares the field (`OUTPUT_FIELD_UNDECLARED`).
- **The connector library is an optional speed-up for `search`, Flow only.**
  `registry pull` caches one shared archive of connector operations and `search` then answers from it without asking the tenant.
  Nothing requires it: `search` falls back to the tenant's registry, and `check`, `compile`, `prepare`, and `describe` never read it.
  It does nothing for BPMN, Case, or an agent running in a sandbox.
  A hit in the library is a hint to `prepare` the operation, not a definition.
- A search that answers `"total": 0` for a connector the user names is not proof that it does not exist: a tenant's own `custom-...` connector is never in the library ([A tenant's own connector](connector-params.md#a-tenants-own-connector)).
- Other nodes (agents, processes, API workflows, IxP models) come from the family's own catalog, `uip maestro flow registry search`, and enter the lock through `prepare <node type>` the same way.

## The forms of `prepare`

Run these exactly as `check` or the page prints them; the table says what each fills.

| Command | Fills |
|---|---|
| `registry prepare <node type>` | the lock entry of one node or operation; `--refresh` asks the tenant again |
| `registry prepare <connector key> --connection <name> --folder <name>` | the ledger row of a connection (either flag alone is allowed) |
| `registry prepare <connector key> --action <operation> --resolve <field>:<by>=<value> --connection <name> --folder <name>` | the id a `lookup()` token resolves to; `--event <event>` in place of `--action` for a trigger |
| `registry prepare <connector key> --action <operation> --object <object> --connection <name> --folder <name>` | the description of one object of a generic operation |
| `registry prepare <connector key> --action <operation> -f <parent>=<value> ... --connection <name> --folder <name>` | the field list that depends on parent values |
| `registry prepare --entity <name> --folder-path <path>` | the ledger row of a Data Fabric entity |
| `registry prepare --kind <Process\|Asset\|Queue\|Bucket\|Index\|App\|Trigger\|ChoiceSet\|Connection\|Entity> --name <name> --folder-path <path>` | the row of a published tenant resource, exactly as the tenant spells its name |

- A bare connection row takes no `--action` and no `--definition`.
  A `--resolve`, `--object`, or `-f` run takes `--action` and needs `--connection` and `--folder`, both.
- Each form is a run of its own: `-f` is never combined with `--object`, `--resolve`, or `--definition`, and `--definition` is never combined with `--connection`.
  Several `--resolve` flags (and `--object` beside them) compose in one invocation, and so do several `-f` flags.
- `--folder-key <key>` takes the place of `--folder-path` on the resource forms; never both.
- A lookup that `--resolve` cannot list (its collection path holds a `{...}` placeholder, or it is a child collection) is handed as a file: the page prints the one `uip is resources run list ...` command that makes it, then `--records <field>=<file>`.
- `registry prepare --help` still lists `--resolve` (and `--connection-id`) as not implemented: `--resolve` works, in all three families, so run the command `check` prints; `--connection-id` is the one that is not built.
- A failed `prepare` writes nothing.
  Never work around a refusal with `rawNode`, an edit of the emitted `.flow`, or a hand-written lock file.

### Offline inputs

When the host cannot ask the tenant, the same entries come from files:

| Flag | Takes |
|---|---|
| `--definition <file>` | the saved output of `uip maestro flow registry get <node type> --output json` |
| `--description <file>` and `--objects <file>` | the saved outputs of `uip is resources describe` and `uip is resources list` for a generic operation's object |
| `--records <field>=<file>` | the saved output of `uip is resources run list` for a lookup's collection |
| `--connections <file>` | the saved output of `uip is connections list --all-folders --output json` |

## Not built in this preview

- `--connection-id` on `registry prepare` is accepted and refused (`NOT IMPLEMENTED`): pick a connection by name and folder.
- A connector operation's file upload inside a dynamic field set is refused by name.
- Every flag of the older package that named `bindings.json` or `connectors-local` has no meaning here: there is nothing to pass.
