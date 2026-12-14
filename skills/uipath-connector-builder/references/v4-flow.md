# Community Route (Flow only)

Activities run a script instead of `element.json` rows and hooks.
Configuration and the icon work as on the legacy route.
Auth is `basic`, `apiKey` or `oauth2` only (`apiKey` covers any static key or token, a personal access token included), through an auth script ([auth-script.md](auth-script.md)). Any other type is refused: `auth type <AUTH_TYPE> is not supported for community connectors.`

## What changes

| | Legacy | Community |
|---|---|---|
| Activity metadata | `standard-resources/<name>.json` | `v4/objects/<name>/metadata.json` |
| Activity list | `curated` block in the SR | `v4/activities.json` |
| Vendor call | `element.json` row + hooks | `v4/scripts/<name>.js` |
| Pagination, renames, reshaping | options and hooks | the script |
| Triggers | `trigger create` | not supported |
| Publish to the tenant | `import`, then `publish` | `publish` only; `import` is refused |

All paths are under `app/element/`.

## Workflow

Scripts first, then link. `activity create` fails if a method has no script or the file is missing.

```bash
# 1. Scaffold. --v4 marks the connector: flags.v4Compatible in element-metadata.json,
#    v4compatibility and v4Auth in element.json. The key is design-{org}-{slug},
#    the same as on the legacy route.
uip is connectors builder init --name '<CONNECTOR_NAME>' --v4 \
  --base-url <BASE_URL> --auth <AUTH_TYPE>

# 2. Step 1 created app/element/v4/scripts/auth.js as a skeleton. Fill it in now: auth-script.md.

# 3. Write every script: one per method, one per lookup. Contract: scripts.md.
#    app/element/v4/scripts/listContacts.js
#    app/element/v4/scripts/getContact.js
#    app/element/v4/scripts/createContact.js
#    app/element/v4/scripts/listUsers.js        (lookup)

# 4. Link each method to its script, with the field schema.
uip is connectors builder activity create --name contacts --vendor-path /v1/contacts \
  --methods GET,GETBYID,POST --primary-key id --fields-file ./contacts-fields.json \
  --method-script-ref GET=listContacts \
  --method-script-ref GETBYID=getContact \
  --method-script-ref POST=createContact

# 5. Check what was written, then validate with the rule set.
uip is connectors builder inspect --output json
uip is connectors builder validate --checks rules

# 6. Run the scripts against a vendor mock you write (§Dry run).
uip is connectors builder dry-run --mock-file ./mock.json --output json
```

When a change set mixes unrelated script edits, build each version from the original script and diff it, so only the intended lines move.

Then publish, with no import. Check the CLI, then what the tenant has, and pass the next version:

```bash
# 0. The CLI must have the community-route publish. If this fails with
#    "unknown command": stop, tell the user to update the CLI, and run neither
#    `publish` nor `import`.
uip is connectors versions --help

# 1. Read the published versions. Use the published key: the folder's key with
#    design- replaced by custom- (design-acme-widgets -> custom-acme-widgets).
uip is connectors versions custom-<ORG>-<SLUG> --output json

# 2. Ask the user, then publish.
uip is connectors publish --wait                           # Data is []: first publish
uip is connectors publish --wait --version <NEXT_VERSION>  # otherwise
```

| `versions` returns | Publish with |
|---|---|
| `Data: []` | no `--version` (the folder's `latestVersion`, `1.0.0` from `init`) |
| versions | `--version` one patch above the entry with `IsLatest: true` (`1.0.2` → `1.0.3`) |

Before every `publish`, ask the user (`AskUserQuestion`). Use these option labels as written. `<KEY>` is `custom-<ORG>-<SLUG>`. The tenant name (`Data.Tenant` in the login status output, SKILL.md step 0, with `--output json`) goes in the option's description:
- **Publish `<KEY>` `<VERSION>` to your private tenant**
- **Publish `<KEY>` `<VERSION>` to your private tenant, and Test** — publish, then follow [Publish and test](#publish-and-test)

When the connector is built for use in a flow, list the first option first and add ` (Recommended)` to its label: an unpublished connector cannot be used in the flow. Offer no other option, and no decline option. Never publish without a yes; a yes covers that one publish. Any answer other than one of the two options is a no.

`--wait` is required on this route. With it, publishing a version the tenant already has fails with `versionNotNewer`. Without it, that publish ends as `SUCCESS` and publishes nothing.

`--version` goes into the uploaded zip only; the folder is not changed. `publish` zips the folder and publishes it as `custom-{org}-{slug}`. `--connector-id` does nothing here.
After `publish --wait` succeeds (and after the test, when the user picked the **and Test** option), ask the user: **Do you want to share the extension to Community?** — **Yes** or **No** (SKILL.md, "Share with the community catalog"). On a yes, follow [community-submit-guide.md](community-submit-guide.md).

## Dry run

Runs the auth script's stages and every activity's script on this machine, with no tenant, connection or vendor. Each `intsvc.http` call is answered by a route in a mock file you write. Run it after `validate --checks rules` and before every publish. It tests the scripts, not the vendor: a pass means they work against your mock.

```bash
# 0. The command is in preview CLI builds only. If this fails with "unknown command",
#    tell the user the dry run needs a preview build, and skip it.
uip is connectors builder dry-run --help

# 1. Write the mock (below), then run every activity, or some by activity or object name.
uip is connectors builder dry-run --mock-file ./mock.json --output json
uip is connectors builder dry-run --mock-file ./mock.json --activities <ACTIVITY_NAME> --output json
```

Keep the mock outside `app/`:

```json
{
  "connection": { "api.key": "<ANY_VALUE>" },
  "inputs": { "<ACTIVITY_NAME>": { "query": { "id": "7" } } },
  "routes": [
    { "method": "GET", "path": "/contacts/{id}", "status": 200, "body": { "id": "7", "name": "Ada" } },
    { "method": "GET", "path": "/contacts", "status": 200, "body": [] }
  ]
}
```

- **Routes are tried in order; the first match answers.** A route matches when its `activity` (if set; `auth` for the auth script) is the one running, its `method` is the call's, its `path` matches under `base.url` (`{name}` is one segment, a trailing `*` the rest, a full `https://` URL for a host in `allowedHosts`), and every `query` value it lists is equal. No match: `200 {}`, reported as a warning.
- **`inputs`** is keyed by the activity's `name` in `v4/activities.json`. Without it, required inputs get sample values.
- **`connection`** sets settings. A secret setting stays `$secret(<KEY>)` in the scripts and the report, whatever value it gets.
- **Test each vendor error an activity's script handles** (401, 404, 429 with `retry-after`): a second mock whose route answers that error, scoped with `activity` and placed before the general route for the same path.
- **An auth stage that does not answer a 2xx fails the run**, since no connection is made. A route for `auth` that answers 401 still shows, in `Data.Auth.Stages[]`, how `connect` or `test` handled the rejected key.
- **A route or `inputs` entry with an unknown key is refused** (`mockInvalid` names it), so a typo like `stauts` cannot leave a silent 200 route.

Reading the output:
- Exit 0, `Code: ConnectorDryRun`: no error finding. Exit 1, `Code: ConnectorDryRunFailed`: `Message` names the first errors and `Data` holds the whole report.
- `Data.Auth.Stages[]` and `Data.Activities[]` each have `Calls` (URL, query, headers, and `Route`: the index that answered, or `null`), `Answer` and `Findings` (`error`, `warning`, `info`). Fix every `error` and `warning`, in the script or, for a call no route answered, in the mock; then run it again.
- A refused input stops before any script runs (`mockInvalid` names each problem; `activityNotFound`, `notV4`): fix what `Message` names.

## Publish and test

Only when the user picked the **and Test** option. Start after `publish --wait` ends in `SUCCESS`; if the publish fails, stop and report it.

```bash
# 1. Create a connection on the published connector.
#    <CONNECTOR_KEY> is the published key, custom-<ORG>-<SLUG>.
uip is connections create <CONNECTOR_KEY> --output json

# 2. After the user has authorized it, find the connection and check it.
uip is connections list <CONNECTOR_KEY> --output json
uip is connections ping <CONNECTION_ID>

# 3. Run one script per call. Inputs: --query for query inputs, --body for request fields.
uip is resources run script --connection-id <CONNECTION_ID> \
  --connector-key <CONNECTOR_KEY> --script-ref <SCRIPT_NAME> \
  --query '<KEY>=<VALUE>' --body '<JSON>' --output json
```

1. **Create the connection.** Run from your shell, `create` returns `AuthorizationPending` with `Data.AuthUrl`. Give the user that link at once (it expires within minutes) and wait until they say the connection is created. Never ask for a credential in the chat.
2. **Find it.** Take the newest connection of the connector from `list`, and go on only when `ping` succeeds.
3. **Ask what to test** (`AskUserQuestion`), with these three options as written:

   | Option | Scripts to run |
   |---|---|
   | **Read** | every `GET` and `GETBYID` method, every lookup |
   | **Read and safe write** | those, then every safe write |
   | **All operations** | those, then every other write |

   A write is **safe** when its whole effect is a record the test itself creates and can delete afterward: a create, then an update and a delete of that same record. A write is **not safe** when it reaches other people (send an email, post a message), cannot be undone (a payment, a create the connector cannot delete), or changes a record the test did not create. When unsure, treat it as not safe.

4. **Run the scripts.** `<SCRIPT_NAME>` is the script file's name without `.js`. Run lists and lookups first and take the ids for `GETBYID`, updates and deletes from their output; never invent an id.
5. **Writes change the user's real account.** Use clearly named test data (`CB test …`) and delete what the test created at the end. On **All operations**, before each write that is not safe, tell the user what it will do and get the target from them (the recipient, the channel, the record to change); never pick one yourself. Tell the user what is left behind.
6. **A script passes when** the status is 2xx and the body has the declared response fields. Skip `auth` (`ping` covers it).
7. **Never run a file upload method** (one with a `multipart` parameter, Rule 9). `run script` has no option to pass a file, so `context.attachments` is empty and the run proves nothing. Report it as `not tested: file upload`, and tell the user to test it from a flow. A file sent as a request field (Base64 text, a URL) is not a `multipart` parameter: run it with `--body`.
8. **On a failure**, fix the script in the folder and re-run it with `--inline-script app/element/v4/scripts/<SCRIPT_NAME>.js` in place of `--connector-key` and `--script-ref`. A fixed script reaches the tenant only with a new publish: ask again first.
9. **Report** one row per script: script, method, status, pass or fail, and what was fixed or skipped.

## Rules

1. **Every method needs `--method-script-ref METHOD=<SCRIPT_NAME>`**, and the script file must exist.
2. **A lookup is a `scriptRef`** ([scripts.md §Lookups](scripts.md#lookups)). In `--fields-file`:
   ```json
   { "name": "ownerId", "type": "string",
     "reference": { "scriptRef": "listUsers", "lookupValue": "id", "lookupNames": ["name"] } }
   ```
   Or on an existing field or parameter:
   ```bash
   uip is connectors builder activity field create --resource contacts --name ownerId \
     --reference '{"scriptRef":"listUsers"}' --lookup-value id --lookup-names name
   ```
   `--reference-object` and `--reference-path` are legacy only.
   A lookup that depends on another field uses `reference.query` or `body` ([scripts.md §Dependent lookup](scripts.md#dependent-lookup)). It replaces the V1 `{parent}`-in-path pattern.
3. **Parameters are `query` or `multipart`.** A path value (`{id}`) is a `query` input, named as the method declares it, not always `id` ([scripts.md](scripts.md) rule 6); the script sends it the way the vendor accepts it (for `/contacts/{id}`, in the URL). Headers, body shaping and constants go in the script. A `multipart` parameter is a file input (Rule 9).
4. **`--has-ceql` adds a `where` query input.** The script must apply it.
5. **No hooks and no system resources.** `auth system create` is refused; there is no hook on an activity and no `--global` hook. Put the logic in the script.
6. **Validate with `validate --checks rules` only.** The plain `validate` is for the legacy route. Expected on this route, not to fix:
   - a missing `standard-resources/` or `hooks/` folder: this route has neither;
   - CB-039 on `auth.js`, "No method or lookup uses script 'auth'": the platform runs it, no method does;
   - CB-021, no `provisionAuthValidation` resource: the auth script's `test` stage does that work.

   Fix every other error and warning. The rule set checks the `v4/` files (each activity names an object and a method that exist, each `scriptRef` names a script file, each script is one the engine can run) and the ANS script rules (all warnings): ANS-001, a built answer whose object or array body has no `content-type`, or whose literal headers set `content-encoding`; ANS-002, a `throw` or `Promise.reject` that no `try … catch` encloses; ANS-003, a vendor call that sends `context.request?.headers`, directly, spread or through a helper; ANS-004, a built failure that is not in the failure shape. For what the rules do not cover, check by hand:
   - every answer carries a boolean `ok` that follows the vendor's real outcome, a failure inside a 2xx body included;
   - a failure has the right status: 400 for a failure inside a 2xx body or a bad input, the vendor's own (and `Retry-After`) for a non-2xx;
   - no throw for a vendor failure or an invalid input;
   - a built answer sets `content-type` and only fresh headers: no stale `content-length` or `content-encoding` from the vendor.

   Use `inspect` (the `V4` block) and `activity script get <SCRIPT_NAME>` to confirm every script is linked.
7. **The CLI writes each method `path`; leave it as written.** It keeps a placeholder's name as a plain segment, with no braces:

   | Vendor path | Stored `path` |
   |---|---|
   | `/contacts` (`GET`) | `/contacts` |
   | `/contacts/{id}` (`GETBYID`) | `/contacts/id` |
   | `/orgs/{orgId}/contacts` | `/orgs/orgId/contacts` |

   The plain segment is correct, not a leftover: it keeps `GET` and `GETBYID` apart, and two methods of one object with the same verb and path fail to publish (`Duplicate key GET`). The value still arrives as a `query` input, under that segment's name.
   When a method's vendor path differs from the object's, pass it whole, placeholder included: `--method-vendor-path 'GETBYID=/v1/voices/{voice_id}'`, never `GETBYID=/v1/voices`.
   A collection path that ends in a placeholder (`/{parentId}/{listId}`) reads to the CLI like a by-id path, so also pass the by-id path: `--method-vendor-path 'GETBYID=/{parentId}/{listId}/{itemId}'`. Otherwise `GETBYID` can be stored on the `GET` path.
   An object written by an older CLI can hold one path for `GET` and `GETBYID` (`/v1/sessions` twice). A re-run of `activity create` without `--vendor-path` keeps the stored paths, so re-run it with `--vendor-path` (and `--method-vendor-path` as above). When `activity create` answers `Code: pathConflict`, do what its `Instructions` say. `validate --checks rules` fails this as `CB-045`, but an older CLI's rules miss it, so before publishing also read `metadata.method` in each `v4/objects/<NAME>/metadata.json`: no two methods may share a verb (`GETBYID` counts as `GET`) and a `path`. If two do, re-run `activity create` as above; never edit `path` by hand.
8. **A method that returns a file needs `--response-type file`**, on `activity create` or `activity method set`. It adds the response field `Response` (`type: octet-stream`, display name `File`) that makes the output a file; the script returns the vendor result unchanged ([scripts.md](scripts.md), "Download"). On `activity create` it needs `--methods` and applies to every method named there.
9. **A method that takes a file needs a `multipart` parameter.** Create the method first, then add the file input:
   ```bash
   uip is connectors builder activity param create --resource <NAME> --method POST \
     --name file --type multipart --data-type file --required
   ```
   It writes `dataType: file`, a display name from the parameter name (`file` gives `File`, `csv_file` gives `Csv File`) and `design.position: primary`; pass `--display-name` or `--design-position` to change them. The other inputs stay request fields. The script reads the file as `context.attachments.file` ([scripts.md](scripts.md), "Upload").
   The command is refused for:
   - a `--data-type` other than `file` or `string`;
   - any `multipart` parameter on `GET`, `GETBYID` or `DELETE`;
   - a fifth file on one method.

10. **Only `basic`, `apiKey` and `oauth2` are supported, and they authenticate through `v4/scripts/auth.js`.** `auth set` and `init --auth` refuse every other type. For a static key or a personal access token use `apiKey`, not `customApiKey` or `personalAccessToken`. A vendor that needs another type (`oauth2ClientCredentials`, `none`, `custom`) goes on the legacy route, where `apiKey` is refused. `auth set` creates the skeleton; fill it in before publishing ([auth-script.md](auth-script.md)). For all three, `--validation-vendor-path`, the `--api-key-*` flags and `auth system create` are refused. The script runs only when `element.json` has both `v4compatibility: true` and `v4Auth: true`. `--v4` sets them; on an existing or imported connector, check they are there.
11. **The base URL has no `{placeholder}`.** Scripts get `base.url` as written; nothing fills a placeholder in. When the host differs per account (`https://acme.atlassian.net`), the user enters the whole base URL. Query `element.json/configuration/base.url`, set these fields in the entry it returns, and patch the whole entry back (a patch replaces the entry, and one with no `type` is refused):
   ```json
   { "defaultValue": "", "required": true, "hide": false, "hideFromConsole": false,
     "configScreenType": "pre", "hintText": "For example <EXAMPLE_BASE_URL>" }
   ```
   Do not add a separate config for the varying part, and do not build the host in a script: that call is blocked, since the host is not `base.url`.

## Options that do nothing here

`activity create` warns and ignores: `--pagination-type`, `--root-key`, `--next-page-key`,
`--page-size-param`, `--offset-param`, `--filter-param`, `--resource-path`, `--next-resource`,
`--no-body`, `--resource-type`, `--skip-sr`, `--no-curate`, `--has-events`, `--has-bulk`.

## Commands

| Task | Command |
|---|---|
| List / read an activity | `activity list`, `activity get <NAME>` or `activity get <METHOD>:<NAME>` |
| Fields, parameters, method | `activity field …`, `activity param …`, `activity method get\|set` — same as legacy |
| Rename the Studio activity | `activity method curate --resource <NAME> --method <METHOD> --display-name '<TEXT>'` |
| List scripts / see what uses one | `activity script list`, `activity script get <SCRIPT_NAME>` |
| Delete an unused script | `activity script delete <SCRIPT_NAME>` — fails while a `scriptRef` names it |
| Remove one method | `state patch v4/objects/<NAME>/metadata/method/<METHOD> --op remove` — also deletes its script if nothing else names it |
| Remove an activity | `activity delete <NAME>` — also deletes its scripts that nothing else names |
| Read or write a slice | `state query\|patch v4/objects/<NAME>/…`, `v4/scripts/<FILE>` |
| Run the scripts against a vendor mock | `dry-run --mock-file <FILE>` — preview CLI builds ([§Dry run](#dry-run)) |

By-id methods are keyed `GETBYID` here, not `GET`.

Scripts are hand-written. Copy a script before removing its method or activity if it will be re-created: `activity create` fails on a missing script file.

## Anti-patterns

1. Running `activity create` before the scripts exist.
2. Writing a hook for an activity. Put the logic in its script.
3. Expecting `--root-key` or `--pagination-type` to shape a list. The script returns the array and pages.
4. Passing `--reference-object`/`--reference-path` for a lookup.
5. Reporting done on `validate --checks rules` alone, without the hand checks of Rules 6 and 7.
6. Editing a method `path` in `v4/objects/<NAME>/metadata.json` by hand, or removing its plain segment (`/contacts/id` → `/contacts`). Rule 7.
7. Passing a by-id vendor path without its `{placeholder}`.
8. Publishing on a CLI where `uip is connectors versions --help` is an unknown command. Update the CLI; do not fall back to `import`.
9. Publishing without `--wait`. A version the tenant already has is skipped and reported as `SUCCESS`.
10. A download method created without `--response-type file`. Rule 8.
11. An upload method with no `multipart` parameter, or one declared `--data-type string`: the activity has no file input. Rule 9.
12. Sending a JSON body through a second `multipart` parameter (legacy's `payload_json`). Request fields arrive in `context.request.body`.
13. Publishing without asking the user first. A request to build the connector is not a yes to publish it.
14. Publishing with `auth.js` still a skeleton. Rule 10.
15. A templated base URL (`https://{site}.atlassian.net`) with a `site` config. Rule 11.
16. Publishing an object whose `GET` and `GETBYID` have the same `path`. Periodic refuses it with `Duplicate key GET`. Rule 7.
17. Running a write the user's choice does not cover: any write on **Read**, a write that is not safe on **Read and safe write**. Or, on **All operations**, running a write that is not safe on a target the user did not give.
18. Re-publishing a fixed script after a test without asking again.
19. Running a file upload method with `run script`, or reporting it as passed or failed.
20. Reporting a dry run as a test of the vendor. It runs the scripts against your mock; only **Publish and test** reaches the vendor.
21. Placing an activity's error route after the general route for the same path. The general route matches first, so the error path never runs.
