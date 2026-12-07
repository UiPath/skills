# Activity Generation

Generate a connector activity from the **vendor's own API documentation**, when
the connector exists but neither an activity nor a resource covers the operation
you need — [agent-workflow.md — Step 4b](agent-workflow.md#step-4-discover-capabilities)
is where that is established.

Start from [vendor-docs-registry.json](vendor-docs-registry.json) for the docs URL:
it maps 28 vendors to their authoritative API reference, plus a `dynamic` flag and
per-vendor notes. Never guess a docs URL when the registry has one.

Produces four artifacts in a temporary directory: the action script, one script
per lookup field, the reviewable contract, and the activity metadata. Whether you
then execute the script or keep the activity depends on how you were asked — see
[Two ways this is invoked](#two-ways-this-is-invoked).

> **Do not start here on a hunch.** Confirm the operation is genuinely
> unreachable first: an activity list has far fewer entries than the resource
> list behind it, so most "missing" operations are reachable as a resource.

## Prerequisites

- `uip login`
- an **Enabled** connection for the connector — `uip is connections list <key> --all-folders`
- a reachable runtime for `uip is resources run script` (it runs the script with the connection's credential)

## Can this connector host a generated activity?

```bash
uip is connectors metadata <connector-key> --output json
```

Read `Data[0].Flags.V4Compatible`. Generate only when it is `true`.

**The key is PascalCase in CLI output.** `--output-filter "[0].Flags.v4Compatible"`
(lowercase `v`) returns `Data: []` and reads as "flag absent" — filter on `Flags`
or `Flags.V4Compatible`.

**Test the value, not the presence of `Flags`.** `Flags` is `{}` on most
connectors rather than absent, so `Flags && …` passes while
`Flags.V4Compatible` is `undefined`. Measured: `uipath-salesforce-slack`
returns `{"V4Compatible": true}`; `uipath-atlassian-jira`,
`uipath-microsoft-teams` and `uipath-google-drive` all return `{}`.

This is a **capability check, not an authorization decision** — it says the
connector can host a generated activity, not that the caller may call anything.
Auth remains the connector's own IS connection, enforced at runtime.

---

## References

Everything needed to generate an activity from nothing lives here — this skill
carries its own copies and depends on no other skill.

| Read when | File |
|---|---|
| **Before writing your first script** — the runtime contract: `context`, every `intsvc.http` parameter, the response shape, failure detection, pagination, budgets, what the sandbox lacks | [activity-generation/runtime.md](activity-generation/runtime.md) |
| Deriving the call from the vendor's API, and converging a write body | [activity-generation/vendor-api.md](activity-generation/vendor-api.md) |
| The vendor's authoritative docs URL, and whether its objects carry custom fields | [vendor-docs-registry.json](vendor-docs-registry.json) |
| Any input that is a vendor-internal ID | [activity-generation/lookup-fields.md](activity-generation/lookup-fields.md) |
| Authoring the min.json — the schema and every derivation rule | [activity-generation/minimal-metadata-design.md](activity-generation/minimal-metadata-design.md) |
| The metadata procedure, and its field-by-field contract | [activity-generation/standard-resource.md](activity-generation/standard-resource.md) · [contract](activity-generation/standard-resource-contract.md) |
| Mistakes that recur across connectors | [activity-generation/gotchas.md](activity-generation/gotchas.md) |
| A complete worked connector, end to end | [activity-generation/slack.md](activity-generation/slack.md) |
| Target shapes to copy | [example-action.js.txt](activity-generation/example-action.js.txt) · [example-list-action.js.txt](activity-generation/example-list-action.js.txt) |

## Two ways this is invoked

The steps are the same either way. What differs is **whether the caller already
supplied the values and asked for the operation to be performed**.

| | **Fulfilling a request** | **Authoring for later** |
|---|---|---|
| the caller gave you | the operation **and** its values, and wants it done | the operation only |
| a write | **just run it** — the request is the authorisation | **stop and ask** (step 4) |
| a missing required value | ask for that value, then run | ask for it as part of step 4 |
| artifacts | still produced, still discarded with `/tmp` | the deliverable |

**Fulfilling a request** is the case where someone asked for the operation
itself — "create a channel named `test`". Creating it *is* the goal, so there is
nothing to seek permission for and no dummy value to propose. Ask only for values
the request left out, then execute.

**Authoring for later** is the case where the activity is the product and no one
has asked for its side effect to happen yet. That is where step 4's write prompt
applies.

Either way you produce all four artifacts — a script verified by a real call is
worth nothing later if its contract was never written down.

## Workflow

### 1. Scratch workspace

```bash
WORK=$(mktemp -d /tmp/ipe-activity-<connector>.XXXXXX) && echo "$WORK"
```

Everything is generated here. **Nothing is installed or moved** unless the user
asks — the artifacts are the deliverable, not a change to any repository.

### 2. Derive the call from the VENDOR's public API

Path, method and request body come from the vendor's own docs or OpenAPI spec —
**never from IS metadata**. IS is the execution path, not an API catalogue, and
its resource shapes carry v3 artifacts that will mislead you.

**Ground the endpoint first**, the same way
[http-request.md](http-request.md#step-0-ground-against-the-vendors-api-docs-registry--connector-mode-only) does — a wrong-but-plausible
path often still "completes", because many vendors answer an unknown method with
HTTP 200 and an error body (Slack: `{"ok":false,"error":"unknown_method"}`).

1. Look the connector up in
   [vendor-docs-registry.json](vendor-docs-registry.json) — match by
   `connectorKey`.
2. **If listed:** read its `docsUrl` (authoritative reference) and `notes`
   (vendor-specific conventions — GitHub wants
   `Accept: application/vnd.github+json`, Slack is method-per-operation).
   **Honor the notes verbatim**, then let step 4's run confirm the exact path: the
   live call is the final authority; the registry only grounds the baseline.
   `dynamic: true` means the object carries tenant-specific custom fields (Jira's
   `customfield_*`), so the documented field set is incomplete by design and the
   live response is the only way to see the real shape.
3. **If NOT listed:** grounding does not apply — derive from the vendor's public
   docs as usual, and ask the user for the spec if nothing public exists.

**Pass vendor paths verbatim — do not "REST-ify" them.** A dotted method is one
path segment: `/chat.postMessage`, never `/chat/postMessage`.

This step also **reveals the lookup fields**: any input that is a vendor-internal
ID a human would not type (`C0A66HP9KKM`, `S07CZR2B8CX`).

### 3. Resolve lookup fields FIRST

For each ID-typed input, write a **list action** — a flat script that returns the
relevant records array and does **no matching** — then verify it (step 4) and run
it, filtering the output yourself for the target entity.

You need this before the main script for two reasons:

- the main call takes vendor-canonical IDs, and inventing one gets you
  `channel_not_found` rather than a working call;
- the contract (step 5) references each lookup by its script's base name.

A lookup is a **read**, needs no invented input, and is therefore the cheapest
thing to verify — it doubles as the first proof that the connection, credential
and routing all work.

### 4. Write the main script, then test it

Save it as `$WORK/<scriptRef>.js`: the file's base name **is** the `scriptRef`
the min.json declares in step 5, and a flow step reads each script by that name
alone ([Putting it in a flow](#putting-it-in-a-flow)). A lookup script from step 3
follows the same rule.

**Decide first whether the operation has side effects.** Reads may be run
immediately; writes may not be run at all until the user chooses to. Do not
execute anything before you have placed the operation on one side of that line.

#### Reads — converge automatically

`List`, `Retrieve` and `Download` change nothing, so iterate them without asking:

```bash
uip is resources run script \
  --connection-id <connectionId> \
  --inline-script $WORK/<scriptRef>.js \
  --body '{ "channel": "C0A66HP9KKM" }' \
  --output json
```

Read `Data.Body` — the vendor's own response, parsed — and loop:

| the vendor says | do |
|---|---|
| a field is missing or misplaced | patch the body, run again |
| a **value** is bad | ask the user for the real one — do not substitute another guess |
| success | done; keep the response, step 5 needs it |

**Converge to success, not to a rejection.** A `404`, a `403 missing_scope` or an
in-band `{ ok: false }` proves the script compiles, routes and carries its logic —
and proves nothing about whether the activity works. A value chosen *because* it
will be rejected is not a test.

#### Writes — run only if asked for

`Create`, `Update`, `Replace`, `Delete` and `Upload` change state in a real
tenant. `Unknown` counts as a write — if you cannot tell what the operation does,
you cannot tell that it is safe.

**If the caller asked for the operation to be performed and gave you its values,
run it.** The request is the authorisation; ask only for required values the
request left out, and do not offer to test something the caller already asked for.

**Otherwise — you are authoring the activity, not performing it — do not run a
write on your own initiative.** Stop, say what the call would do, and offer three
choices:

| option | what happens |
|---|---|
| **1. Test with example values** | You propose concrete dummy values and show them before running — e.g. a channel named `test-<timestamp>`, a record titled `probe-<timestamp>`. The user approves, then you converge as for a read. |
| **2. The user supplies the values** | The user names the real entities. Echo them back before running — the step-3 lookup output gives you the readable names for free. |
| **3. Skip the test** | The script is delivered **unverified**, on the strength of the generation alone. |

Propose option 1 with the values already filled in — an option the user has to
invent values for is not really an option. Name what the call will create or
change, not just the field values.

**Option 3 ships an unproven script**, and the report must say so: it is not
`✅ generated`, it is `⚠️ untested`. Never present an untested write as working,
and never quietly pick option 3 because a write looked risky — that is the
choice the user is being asked to make.

Only once the user has picked option 1 or 2 do you run it — the same command as
for a read, with the agreed values:

```bash
uip is resources run script \
  --connection-id <connectionId> \
  --inline-script $WORK/<scriptRef>.js \
  --body '{ "name": "test-1756900000" }' \
  --output json
```

From there it converges on the same rule as a read: a real vendor operation, not
a rejection.

#### Either way

Ask **once, for the whole batch** — list every input you need in a single
question rather than interrupting per attempt.

**Two failures are environmental and acceptable**: a scope the connection's token
lacks, and a vendor host the egress guard blocks. Record those as caveats.
Everything else blocks, including a rejection caused by a value you invented.

#### Failure cases, after a success

A success proves the activity works; it does not prove a failure reaches the caller as an answer
it can act on. Once the activity has succeeded, run its failure cases on the same connection, with
targets that change nothing:

| for each | run it with | expect |
|---|---|---|
| ID input (channel, user, record, file) | an ID that cannot exist (`C000NOPE00`) | the vendor's not-found, explained: `400` when the vendor fails inside a 2xx, the vendor's own status otherwise |
| required input | the input left out | `400` naming the input, no `providerMessage` |
| choice input (`send_as`) | a value outside the choices | `400` naming the values it accepts |
| input the script parses (buttons, fields, a page token) | a malformed value | `400`, or the documented fallback (a garbled page token reads as page one) |
| caller-supplied URL on a second host | a URL on another host | `400` before any call |
| vendor-wide failure the connection can show | a scope the token lacks, an action the user may not take on this target | the vendor's code, explained |

A case the script rejects before calling the vendor (a missing input, a bad choice) changes
nothing, so run it for any activity. A case that reaches the vendor runs freely for a read; for a
write, it needs the same go-ahead as the write itself. Never use a value that might be free (a
channel name, a handle): take one the vendor already uses. A rate limit, a vendor 5xx and an
expired token cannot be forced; say so in the report.

Each failure answer must meet the contract
([runtime.md](activity-generation/runtime.md#a-vendor-failures-message-says-what-failed-for-the-activity)):
`Data.Outcome` is `vendor` (a thrown script answers `422`), a JSON content type, a `message` that
names this activity's object and how to fix it with the vendor's code in brackets, and
`providerMessage` with the vendor's body (none for an input error). One that reads wrong is a
finding: fix the script.

#### Rerun after every change

A change that has not been rerun is not verified. Keep each activity's runs, success and failure,
as a cases file, and after **any** change to a script (a fix from a run, a review comment, a
wording change) rerun every case of that script before reporting:

```bash
# cases.tsv: <scriptRef> <TAB> <query JSON> <TAB> <body JSON> <TAB> <expected status>   ({} for none)
while IFS=$'\t' read -r script query body expected; do
  status=$(uip is resources run script --connection-id <connectionId> \
    --inline-script "$WORK/$script.js" --query "$query" --body "$body" --output json | jq -r '.Data.Status')
  [ "$status" = "$expected" ] && echo "pass $script $status" || echo "FAIL $script $status, expected $expected"
done < "$WORK/cases.tsv"
```

Then read each failure's `message` against the contract above; a status that matches is not
enough on its own.

**The script contract is in
[activity-generation/runtime.md](activity-generation/runtime.md)** — one top-level
`execute(context)`, no imports, no TypeScript, `intsvc.http` as the only egress,
`resp.body` not `resp`, a vendor 4xx is a normal return, one page per invocation
for a list. Read it before writing your first script rather than inferring the
signature from an example.

When a change set mixes unrelated script edits, build each version from the original script and diff it, so only the intended lines move.

### 5. Author the min.json

The **minimal-metadata file is the reviewable source of truth**; the activity
metadata is compiled from it. Write it only now, because its output half cannot
be written before the script has run.

| half | source |
|---|---|
| **inputs** | the FULL vendor surface — every parameter and field, required and optional, from the vendor spec |
| **outputs** | **minimal** — the record identifier(s) and the value the operation exists to return |
| `design.scriptRef` per lookup field | the lookup script base names from step 3 |

**Outputs stay minimal, and not merely to keep them short.** They would otherwise
be enumerated from a *single observed response* — a sample, not a contract.
Optional fields may be absent from it, nullable ones vary by entity, and a
different input may return a different shape. Declaring all of it asserts more
than the evidence supports.

So: mark each identifier `primaryKey: true` and list it in `metadata.primaryKey`,
add any value that is the *purpose* of the operation (the download URL a get-file
operation exists to return), and omit everything else the vendor happened to
return. The envelope's own error signalling (`ok`, `error`) stays out — the
script detects failure and returns a failure answer, so it never reaches a consumer as data.

For a **List**, the outputs are the fields of ONE ELEMENT of the returned array,
flat (`id` with `primaryKey: true`, `name`, …), trimmed the same way. No
records-array wrapper field — the action returns the bare array.

### 6. Compile the metadata

```bash
uip is activities metadata generate $WORK/<Name>.min.json
uip is activities script update $WORK/<scriptRef>.js --metadata $WORK/<Name>.json
```

`generate` validates before it writes — a rejected run leaves no artifact behind.
It enforces the contract rules that would otherwise fail at runtime: `scriptRef`
must be a bare base name, `primaryKey` only on a returned field, a true array
never carries a delimiter, required inputs are `primary` and optional ones
`secondary`, a reference never carries `objectName`, and a List declares exactly
one `[*]` output.

**Never hand-edit generated metadata** — fix the min.json and rebuild.

`types` stamps the `/* type … */` header onto the script, derived from the
metadata so the two cannot drift. Re-running replaces the header in place.

---

## What you produce

```
$WORK/<scriptRef>.js        the main action, verified, with its type header
$WORK/<lookupScriptRef>.js  one per lookup field, each verified
$WORK/<Name>.min.json       the reviewable contract
$WORK/<Name>.json           the compiled activity metadata
```

## Putting it in a flow

<!--skill-flavor:flow-sdk-generated-activity:start-->
A builder-SDK flow (the `uipath-maestro-flow` skill) runs a generated activity
with `inlineActivity()`. It needs `@uipath/maestro-builder-sdk`
6.126.0 or later. The node embeds the whole activity: compile builds the node's
definition from `<Name>.json` and carries every script in the node.

1. Copy `$WORK/<Name>.json` and every `$WORK/<scriptRef>.js` into the flow's
   work directory, for instance `.flow-sdk/activity/`, beside `<Name>.flow.ts`.
<!--skill-flavor:flow-sdk-generated-activity:end-->
<!--skill-flavor:flow-sdk-generated-activity-source:start-->
2. Add the step. `inputs` take the metadata's own parameter and field names;
   compile puts each one in the query, path or body slot the metadata names.
   A name the metadata declares in two slots is two inputs keyed
   `<slot>:<name>`: a PATCH with path parameter `id` and request field `id`
   takes `{ 'path:id': …, 'body:id': … }`, and a bare `id` is refused.

   ```ts
   import { readFileSync } from 'node:fs';
   import { inlineActivity, input } from '@uipath/maestro-builder-sdk';
   import metadata from './activity/ListUsergroupUsers.json' with { type: 'json' };

   const readScript = (ref: string) => readFileSync(new URL(`./activity/${ref}.js`, import.meta.url), 'utf8');

   // inside the flow chain:
   .step('listMembers', inlineActivity(
     { metadata, scripts: readScript },
     { usergroup: input('group') },
     { connection: 'slack', folder: 'shared' },
   ))
   ```

   A List activity's output is the bare array of records: read `out('listMembers')`.
<!--skill-flavor:flow-sdk-generated-activity-source:end-->
3. Bind `connection` and `folder` in `.flow-sdk/bindings.json` to the Enabled
   connection you ran the scripts with in
   [step 4](#4-write-the-main-script-then-test-it): its `Id` and `FolderKey` from
   `uip is connections list <connector-key> --all-folders`. The
   `uipath-maestro-flow` skill covers the binding entry shape. `registry prepare` does not help here: it resolves catalog operations, not a generated one.
4. `uip maestro flow check .flow-sdk/<Name>.flow.ts --source`, then `compile`,
   as for any step. `check` reports
   `INLINE_ACTIVITY_INVALID` for a missing script or metadata that is not a
   generated activity, and `CONNECTOR_INPUT` for an undeclared input or a
   required one left out. Fix the files, never the compiled `.flow`.

<!--skill-flavor:flow-sdk-generated-activity-host-sdk:start-->
<!--skill-flavor:flow-sdk-generated-activity-host-sdk:end-->

On an older SDK there is no SDK node for a generated activity: `rawNode`
refuses every `uipath.connector.*` type, and `connector()` only takes catalog
operations. `uip` still places it with its graph commands until they are
removed, which happens only after the SDK release above. Those commands edit
the compiled `.flow`, so every other edit must be in that `.flow` first. A
compile that rejects the `inlineActivity` import writes nothing, so the `.flow`
still holds the previous graph, without the rest of your source edits:

1. Remove the unsupported step from `<Name>.flow.ts`: the
   `.step('listMembers', inlineActivity(...))` call, the `inlineActivity`
   import, and the metadata and scripts that only it used (imports or
   literals). Keep every other edit, including the steps before and after the
   activity. For example, if the source adds a `getGroup` step and then
   `listMembers` after it, keep `getGroup`: the chain now runs from `getGroup`
   straight to the step after `listMembers`, or ends at `getGroup`.
2. Check and compile that source (an edit merges, as for any step), and
   confirm it succeeds. The `.flow` now holds every other edit, and the
   activity's predecessor is a node in it.

   A kept step or `.return` that reads the activity, such as
   `out('listMembers')`, still names the removed step. Leave the read as
   written; step 3 gives the node the same id:
   - **A new flow compiles.** `check` reports the read as an undeclared
     reference (`UNKNOWN_REF` or `EXPR_UNDECLARED_REF`, naming
     `listMembers`). Expect that finding and only that one; fix any other.
     Then run `compile`, not `build`: compile does not run `check`, so it
     writes the read as authored. Once step 3 creates the node with
     `--id listMembers`, the read resolves, and `validate` confirms it.
   - **An edit merges, and merge runs `check`:** it refuses that same finding
     on a step the edit added or changed. A later merge cannot add the step
     either, because the node the CLI places is not in the source. So when an
     edit has a step that reads the activity, this fallback cannot carry it.
     Use managed HTTP in connector mode for the activity instead (the
     `uipath-maestro-flow` skill covers it), or tell the user that the edit
     needs SDK 6.126.0 or later.
3. Place the activity on that `.flow` with the commands below, after the last
   compile: a later compile rewrites the `.flow` and drops the node. Create the
   node with its id, bind the connection and pass every required input in its
   slot, wire it between its neighbours, then validate. Let `edges list`
   decide the wiring. When the predecessor has an outgoing edge on the
   activity's path, replace it as below; by default compile ends a path with
   an End node, so a step that was last still has an edge into that End. When
   it has none (a path left open, as `.openTails()` writes), skip the delete
   and the second create, and create only the edge from the predecessor,
   naming the arm with `--source-port` when the predecessor is a decision,
   loop or other node with several output ports.

```bash
uip maestro flow nodes create <Name>.flow uipath.connector.custom.<connector-key>.<slug> \
  --id listMembers --metadata $WORK/<Name>.json --scripts $WORK --output json
uip maestro flow nodes configure <Name>.flow listMembers --output json \
  --detail '{"connectionId":"<Id>","folderKey":"<FolderKey>","queryParameters":{"usergroup":"<value or =expression>"}}'
uip maestro flow edges list <Name>.flow --output json          # the edge the node goes into: note its sourcePort and targetPort
uip maestro flow edges delete <Name>.flow <edge-id> --output json
uip maestro flow edges create <Name>.flow <previous-node-id> listMembers --source-port <its sourcePort> --output json
uip maestro flow edges create <Name>.flow listMembers <next-node-id> --target-port <its targetPort> --output json
uip maestro flow validate <Name>.flow --output json
```

The `<slug>` is the metadata's `name` in kebab case (`list-usergroup-users`);
`--scripts` is the directory that holds every `<scriptRef>.js`. The two new
edges keep the replaced edge's ports: a decision's `true` arm or a loop's body
has no default port, so leaving them out fails or rewires the wrong arm. Each required
input goes in the slot the metadata names: `queryParameters`, `pathParameters`
or `bodyParameters`. Never hand-edit the compiled `.flow`. When `uip` has no
`nodes create`, report the gap to the user and offer managed HTTP in connector
mode (the `uipath-maestro-flow` skill covers it).

## Keep the scripts readable

The type header plus a **one- or two-line** description of what the activity does
is the baseline. Beyond that, comment only what a reader cannot get from the
code: a vendor quirk that explains the shape of the call, or a behaviour
deliberately preserved.

Do **not** restate the runtime contract, the sandbox's constraints, or how
credentials are injected. It is identical in every script, and a script embedded
in a JSON field pays for every line twice.

## Report

Finish with one table covering every activity you generated, including any you
could not complete:

| Activity | Status | Verified by | Failures verified | Lookups | Notes |
|---|---|---|---|---|---|
| `ListChannels` | ✅ generated | 200, 12 records | 2: garbled page token, `types=nope` | — | read — converged automatically |
| `ArchiveChannel` | ✅ generated | 200, `ok:true` | 3: unknown channel, no channel, already archived | `ListChannels` | write — tested on `test-1756…` (option 1) |
| `DeleteMessage` | ⚠️ untested | not run | 1: no channel (no vendor call) | `ListChannels` | write — user chose not to test |
| `UploadFile` | ⚠️ caveat | 1st call 200; 2nd blocked | 1: no file | — | `files.slack.com` not in the egress allowlist |

- **Status** — `✅ generated` means a real vendor operation completed.
  `⚠️ untested` means the script was delivered on the strength of generation alone
  (a write the user chose not to test). `⚠️ caveat` means only a missing scope or a
  blocked egress host stopped it — say what would unblock it.
- **Failures verified** counts the failure cases run, and names them. Every case was rerun after
  the script's last change.
- **Verified by** is the evidence — "it ran" is not evidence; name the vendor's answer.
  For an untested write, write `not run`, not something that implies otherwise.
- For a write, say **which option** was used and against what entity, so a reader
  can tell a real test from a dummy one.
