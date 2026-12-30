# Symbolic connector bindings

<!--skill-flavor:bindings-location:start-->
`bindings.json` maps the short connection and folder names in authored
TypeScript to tenant resource keys. It lives in the SDK's work directory,
`.flow-sdk/`, beside the `<Name>.flow.ts` file.
<!--skill-flavor:bindings-location:end-->

## Project layout

```text
.flow-sdk/
<!--skill-flavor:source-file-name:start-->
  <Name>.flow.ts
<!--skill-flavor:source-file-name:end-->
  bindings.json
  connectors/
    <connector-key>.ts
  connectors-local/
    <connector-key>.ts
    descriptors/
      <connector-key>/
        index.json
        ...generated descriptor data...
```

`uip maestro registry prepare` writes `.flow-sdk/bindings.json` and prints the
import for `./connectors-local/<connector-key>.ts`, relative to the source.
The generated descriptor data lives below `connectors-local/descriptors/`; do
not import it directly. `bindings.json` is independent of that descriptor
overlay. Studio Web reads none of these files, and `uip solution pack`/`upload`
leave `.flow-sdk/` out.

## Schema

Use `schemaVersion: "1"` and a `bindings` array. Version `1` is the current
authored-file format marker. The current loader does not branch on this value,
but including it keeps the file explicit and compatible with shipped examples.

Each connector entry should carry the complete shape below. Resolution needs a
matching `name` or `id` and a `resourceKey` or `default`; the other fields keep
the resource kind and emitted binding purpose explicit.

| Field | Required for resolution | Meaning |
|---|:---:|---|
| `id` | one of `id` / `name` | Stable binding identifier; may be used as the symbolic source name. |
| `name` | one of `id` / `name` | Symbolic name normally passed to `connection` or `folder`. |
| `resource` | no | `"Connection"` for Integration Service connection and folder entries. |
| `resourceKey` | one of `resourceKey` / `default` | Tenant connection id or folder key. This value wins when both value fields exist. |
| `default` | one of `resourceKey` / `default` | Fallback when `resourceKey` is absent. Shipped examples repeat the resource key here. |
| `propertyAttribute` | no | `"ConnectionId"` for a connection or `"FolderKey"` for a folder. |

## Optional Slack delivery

Slack delivery is optional when the request makes posting conditional (for example, post only if a channel is given) or when the flow's main output is the returned result. A flow whose purpose is the Slack post is not optional, so follow [No connection yet](#no-connection-yet). When Slack delivery is optional, always return the upstream result. Send only for a nonblank channel with a verified connection. For a channel chosen at run time, describe the input as a Slack channel ID. Resolve a supplied channel name against the selected connection. Check for an enabled Slack connection before adding the step. If the refreshed list has no enabled Slack connection, **ask before creating one**. Pause the platform's empty-result recovery before its create step. Offer to connect now and finish Slack Send, or keep a draft that returns the result without posting. A lookup error, silence, closed sign-in, failed authorization or expired link leaves setup pending. Offer a retry. Never infer a refusal. With no user to ask (headless), keep `slackChannel`, return the upstream result, report Slack delivery as pending and do not add the mock.

- **Connect now.** Follow [No connection yet](#no-connection-yet). After sign-in, refresh the list and verify the selected connection is enabled in the intended tenant and folder. If several connections match, ask which one to use. Prepare the operation with its connection ID.
- **Only when the user explicitly declines**, keep a labelled `mock()` step such as `.step('sendSlack', mock(), { label: 'Slack Send (not enabled)' })`, and skip the connector loop for that mock. Keep the optional `slackChannel` input (default empty), the message preparation and the real upstream result. Never read the mock output, invent a binding or send a message, even if a channel was supplied. Preserve existing real connector steps and their mappings. If an existing unbound step blocks the run, explain the blocker and ask before replacing it.
- **Publishing.** After an explicit decline, you may publish the valid flow with that mock under the usual approval rules. Before publishing and in the final summary, say **Slack is not enabled** and explain what the flow returns without posting. Do not claim Slack was tested or delivered.
- **Connect later.** Re-read the latest flow and confirm the same step ID still identifies the placeholder. After verified setup, replace that mock with the prepared Slack action through the normal SDK edit and merge. Preserve edits, mappings and the step ID. Add or reuse a branch that skips the action for a missing, empty or whitespace-only channel. Return the upstream result on both paths.

## No connection yet

For [optional Slack delivery](#optional-slack-delivery), enter this setup only after the user chooses to connect.

When the tenant has no enabled connection for a connector (`prepare` says `no enabled <connector-key> connection found`, or `list --all-folders` shows none), do not leave these steps for the final report: a node with custom fields, dependent fields or lookups cannot be finished without a live connection. First build the nodes that do not need it, then follow these steps in the same turn: step 3 ends the turn with the links, and a link created earlier can expire before the user sees it. Finish this node after the user is done. In a headless run, author only the fields `registry describe` lists, run steps 1 and 2, start no wait, and end with the [final report](final-report-template.md): it reports the node as unfinished and lists each missing connection under `Needs:`. Until the user is done, leave that node's connection unbound: `CONNECTION_STUB` or `CONNECTION_ID_NOT_GUID` for that connector is expected, so report it and do not clear it. Never fill it with a made-up, example or copied GUID. Never report the flow done with a node unbound, and never report that Integration Service is off.

1. List the connectors the flow needs and the ones that have no connection. Tell the user which, in one message.
2. For each one, run `uip is connections create <connector-key> --no-wait --output json`, plus `--folder-path <folder>` or `--folder-key <key>` when the flow runs from a folder other than the user's Personal Workspace (the default). It prints `AuthUrl`: the link to set up that connection on the user's own host, organization and tenant. Give the user the whole link as it prints, query string included, and say when it expires (`ExpiresAt` is epoch time: give it as local time or minutes from now); after that, run the command again for a new link. Never build or guess a connections URL (for example `https://<host>/<org>/<tenant>/integrationservice_/connections`), and never send the user to Orchestrator or another host.
3. Ask the user to finish the setup in the browser, in the final message of your turn. Its last lines are the links, one line per connection from step 2: the connector's name, when the link expires, and the whole link at the end of the line. Nothing follows them. The user sees in full only the final message of a turn; text written before a command is cut short and loses the links. This message is not the [final report](final-report-template.md): the flow is not finished yet.
<!--skill-flavor:connection-wait:start-->
   So never run the `uip is connections wait` command that the `create` output names in the foreground: it blocks, and the turn cannot end with the links. When the host can run a command in the background, start `uip is connections wait --session-id <id> --timeout 780` there for each link first, then send the message. The default of 90 seconds is too short for a sign-in, and 780 is the most `wait` takes. Otherwise skip `wait`. Go on when `wait` returns `ConnectionConnected`, or when the user says it is done. When it returns `ConnectionAuthorizationPending` or `ConnectionSignInExpired`, the user has not finished and the link has run out, or is about to: run step 2 again for that connector and send the new link in the same way, once. After that, start no more waits, and go on when the user says it is done.
<!--skill-flavor:connection-wait:end-->
   Then run `uip is connections list <connector-key> --all-folders --refresh --output-filter "[?State=='Enabled'].{Name:Name,Folder:Folder}" --output json` to confirm it is `Enabled`. `--refresh` reads the tenant, not the cached list, which can still show an older connection. With several links, finish each connector that is `Enabled`, then end the turn again with the links still open.
4. Re-run `uip maestro registry prepare <connector-key> --action <action>`. It binds the connection into `bindings.json`. Do this for every node of that connector, so no node keeps a red mark.
<!--skill-flavor:no-connection-fallback:start-->
5. A tenant that returns an error for `connections create` is not proof that Integration Service is off. Quote the error to the user.
<!--skill-flavor:no-connection-fallback:end-->

## Where both values come from

**Usually you do not fill these in at all.**
`uip maestro registry prepare <connector-key> --action <action>` discovers the connection and writes both entries into `bindings.json` for you — see [connector-params.md](connector-params.md#resolving-connection-scoped-reference-values).
Reach for the manual route below only when you are authoring bindings without
running `prepare`.

If you are doing it by hand: `uip is connections list --all-folders` returns the
connection id **and its folder key** on the same record, so one call answers both.
Always pass `--all-folders`: the default listing is your own folder only, and a
connection shared from another folder (the usual case on a team tenant) is
invisible without it — an empty or unrelated default listing is not evidence
that the connection does not exist.

```bash
uip is connections list --all-folders --output json
```

```text
{
  "Name": "dustin.metzgar",
  "Id": "c03a1967-f702-47d2-9ede-917aed159805",
  "Folder": "dustin.metzgar@uipath.com's workspace",
  "FolderKey": "b53217ce-25b2-46cd-a6b0-b73c6ba5894c",
  "ConnectorKey": "uipath-salesforce-slack",
  "State": "Enabled"
}
```

`Id` is the connection binding's `resourceKey`; **`FolderKey` is the folder
binding's**. Never fill either with a made-up GUID or with the binding's own
name. `compile` refuses two shapes, and `check` reports both first: a binding
whose `resourceKey` is its own name (`BINDING_SELF_NAME`), and a `connection:` /
`folder:` label that a `bindings.json` with entries does not declare
(`BINDING_UNDECLARED` — for example the source says `mySlack` while the file
declares `slack` and `shared`). It warns `CONNECTION_STUB` on an all-zero GUID,
an `<angle-bracket>` placeholder or any other non-GUID value, and on a label when
no `bindings.json` is loaded or it declares no entries (the run would fault at
dispatch — `'Connection' has an invalid GUID value` or a `401 Invalid
Organization or User secret`). A plausible-looking but wrong GUID still compiles
and faults at run time. Only an id read from the tenant is right.

Several connections often share one name (a team tenant can hold three Slack
connections all named `is-sandboxes`, in different folders). A name then cannot
pick one: `prepare … --connection <name>` lists each candidate with its
`--connection-id <id>` and folder — pass the id of the one in the folder you mean,
and `prepare` still writes both entries into `bindings.json`.

`prepare` binds one connection from your own folder, `--connection-folder` or
the solution's record, and prints `connection: <Name> (<id>)` and why. When it
refuses with several candidates, ask a user who can answer. Headless, pass
`--connection-folder` for the folder the request names. With no folder named,
or when that refuses (no match or several), pass the first candidate line's
`--connection-id`: that connection is guessed. Do not debug on it, report the
flow unverified, and list the pick under Open questions as **[REQUIRED]**
([completion output](author.md#completion-output)).

`Folder` is the folder's own name, not its path. A requested
`Shared/uipath-maestro-flow` is the row whose `Folder` is `uipath-maestro-flow`,
not `Shared`. When the request names a folder, pass that last segment to
`prepare` as `--connection-folder uipath-maestro-flow`; by hand, pick that row.
If that name matches more than one of the connector's rows (`prepare` refuses
and lists them), get the requested folder's `Data.Key` with
`uip or folders get "Shared/uipath-maestro-flow" --output json`, then pass
`--connection-folder <Key>` or pick the row whose `FolderKey` equals it.

**Do not go looking in Orchestrator for the folder** beyond that one
`folders get`. A folder binding wants the folder the CONNECTION lives in, which
you already have. Measured on the eval corpus: an
agent that had already listed the connection went on to spend three to four
further calls on `uip or --help`, `uip or folders --help` and `folders list`,
searching for a folder matching the symbolic name in its prompt. The symbolic
name (`slack`, `shared`) is just the label you pass to `connector()`; it is never
something to search the tenant for.

Copy this two-connector, one-folder example and replace all three placeholders
with values from the connection listing above:

```json
{
  "schemaVersion": "1",
  "bindings": [
    {
      "id": "slack",
      "name": "slack",
      "resource": "Connection",
      "resourceKey": "<slack-connection-id>",
      "default": "<slack-connection-id>",
      "propertyAttribute": "ConnectionId"
    },
    {
      "id": "jira",
      "name": "jira",
      "resource": "Connection",
      "resourceKey": "<jira-connection-id>",
      "default": "<jira-connection-id>",
      "propertyAttribute": "ConnectionId"
    },
    {
      "id": "shared",
      "name": "shared",
      "resource": "Connection",
      "resourceKey": "<folder-key>",
      "default": "<folder-key>",
      "propertyAttribute": "FolderKey"
    }
  ]
}
```

Use unique `id` and `name` values. The resolver takes the first entry whose
`name` or `id` matches the authored symbol.

Give `connection:` and `folder:` different labels (`slack` / `shared`). With one
label for both, `prepare` writes one `FolderKey` entry, the connection resolves
to the folder key, and the run faults `401 Invalid Organization or User
secret`, although `check`, `compile` and `validate` pass. An emitted node whose
`connectionId` equals its `connectionFolderKey` is this collision: rename the
`folder:` label in the source and re-run `prepare`.

## Resolution and precedence

The compile commands load `--bindings <file>` when supplied. Otherwise they
load `.flow-sdk/bindings.json` under the current directory when it exists. A
workspace laid out before `.flow-sdk/` existed, with only a root-level
`./bindings.json`, keeps using that file; when both exist the `.flow-sdk/` one
wins and stderr names the ignored root file. `emitFlow()` uses the same
default unless `bindingsFile` or a `Bindings` instance is supplied.

```ts
.step('notify', connector(SendMessage, {
  channel: 'C123',
  text: 'Ready',
}, { connection: 'slack', folder: 'shared' }))
```

During emission, `connection: 'slack'` matches the entry whose `name` or `id`
is `slack`; `folder: 'shared'` is resolved the same way. For each match,
`resourceKey` wins over `default`. An unmatched symbol is emitted unchanged, so
do not treat a successful compile as proof that an invented id exists.

Only compile/emission reads the authored file. `uip maestro flow validate`,
solution resource refresh, and product debug read the emitted `.flow`, not
`.flow-sdk/bindings.json`. A compile regenerates the artifact from the authored
mapping. A later direct edit to the artifact remains in effect only until the
next compile.

## Emitted-artifact bindings

Keep bindings in source: SDK-authored Integration Service actions and managed
HTTP nodes use symbolic names in source plus `.flow-sdk/bindings.json`, so
recompilation deterministically restores the same node detail and product
bindings. A brownfield `.flow` with no source gets the same treatment: decompile
it, edit the source, and merge back ([brownfield.md](brownfield.md)). Never
edit the `bindings` array of an emitted `.flow` by hand; the next compile
overwrites it.
