# Worked example: Slack — add users to a user group

A complete end-to-end trace of the workflow for the Slack connector
(`uipath-salesforce-slack`). The shape transfers to any connector.

## 1. Connection
```
uip is connections list
```
Slack connections have `ConnectorKey: uipath-salesforce-slack`. Note the `Id`.
Base URL is `https://slack.com/api`, so a vendor path `/usergroups.users.list`
resolves to `https://slack.com/api/usergroups.users.list`.

## 2. The objects involved
For "add users to a group without dropping members" the relevant objects are:

| Purpose                | Object name                    | Vendor path (verbatim)      |
|------------------------|--------------------------------|-----------------------------|
| Resolve group by handle| `usergroups_list_GET`          | `/usergroups.list`          |
| Read current members   | `usergroups_users_list_GET`    | `/usergroups.users.list`    |
| Write members          | `usergroups_users_update_POST` | `/usergroups.users.update`  |

The listing shows underscored object names, but the action (and the exec
endpoint) use the **dotted `Path`** verbatim — that's the routing key. You never
need the underscored name in code.

## 3. The write object's shape
From Slack's own API docs (step 2 of activity-generation.md — the vendor is the source):
- Path param is `usergroups_users_updateId` (the group ID).
- Required request field `users` — the vendor wire format is ONE comma-separated
  string of user IDs (`"U060R4BJ4,U060RNRCZ"`), not a true array — so the
  action's input is typed `string`.
- The op is **"Add or Replace Users of User Group"** — it REPLACES the whole
  member list. So to add without dropping, you must read current members and
  write back the union.

## 4. What the reads actually return
Through `intsvc.http` you get whatever the vendor sent, verbatim, as `resp.body`
— for Slack that is its own envelope (`{ ok, usergroups: [] }` /
`{ ok, users: [] }`), so the action names the records key itself.
`usergroups.list` records have `id`, `handle`, `name`; `usergroups.users.list`
records are bare user-ID strings.

Don't confirm this through Integration Service: the CLI's list route returns a
bare array, having stripped the envelope, so you would code against the wrong
shape. Run the action (step 4 of activity-generation.md) instead.

Resolving a user email → Slack ID is a `GETBYID` (single-record) object, `UsersByEmail_GET`
(`/users.lookupByEmail`), taking `usersByEmailId=<email>`.

## 5. The actions (no descriptor)
Two actions. The group handle is a **lookup field** (the main call needs the
group's Slack ID), so resolution goes through a normal LIST action — a
separate activity in a flat file, run first and filtered externally: the
headless design-time lookup (activity-generation.md step 3). The SR records the mapping as the
field's `design.scriptRef`:
```js
// listUserGroups.js — a normal list action script; it returns the RELEVANT
// RECORDS ARRAY (vendor envelope unwrapped), does NO matching (you filter the
// output for the handle), and returns ONE page per invocation.
async function execute(context) {
  const { include_disabled, team_id } = context.request.body ?? {};
  const listed = await intsvc.http({
    method: 'GET',
    url: '/usergroups.list',
    query: { include_disabled, team_id },
  });
  if (listed.body?.ok !== true) return slackFailure(listed, { doing: 'list user groups' });   // Slack fails with HTTP 200; return it, do not throw
  // A fresh answer with fresh headers, so the caller receives parsed JSON, not a string.
  return {
    ok: true,
    status: 200,
    headers: { 'content-type': listed.headers?.['content-type'] ?? 'application/json' },
    body: listed.body.usergroups ?? [],
  };
}
```
This returns Slack's first page only and sets no paging headers. `usergroups.list`
returns the whole set for most workspaces, so that is enough for a lookup.
The main action takes vendor-canonical IDs only. Its `usergroups.users.list`
read is part of the OPERATION (read-merge-write), not a lookup, so it stays
inside — and the final vendor call's response is returned verbatim:
```js
async function execute(context) {
  const { usergroup, users, include_count, team_id } = context.request.body;
  const toAdd = users ?? [];

  const listed = await intsvc.http({                   // operation read (internal)
    method: 'GET',
    url: '/usergroups.users.list',
    query: { usergroup, team_id },                     // serialized for you
  });
  if (listed.body?.ok !== true) return slackFailure(listed, { doing: 'read the members of a user group' });   // Slack fails with HTTP 200

  const current = listed.body.users ?? [];
  const merged = Array.from(new Set([...current, ...toAdd]));

  const updated = await intsvc.http({
    method: 'POST',
    url: '/usergroups.users.update',
    body: { usergroup, users: merged, include_count, team_id },
  });
  if (updated.body?.ok !== true) return slackFailure(updated, { doing: 'add users to a user group' });
  return updated;                                      // UNTOUCHED ⇒ relayed verbatim, `ok` included
}
```
`slackFailure` builds the failure's `message` and is defined at the top of each script. The
full action scripts, with it, are `example-list-action.js.txt` and `example-action.js.txt`.

## 6. Run
Lookup first (a read — safe to run automatically): run the list action, filter
its output for the handle, then run the main action with the resolved ID:
```bash
# activity-generation.md step 4 has the full recipe
export CONN=<connectionId>

run() {   # run <script.js> <json-body>
  uip is resources run script --connection-id "$CONN" \
    --inline-script "$1" --body "$2" --output json | jq -r '.Data.Body'
}

run ./listUserGroups.js '{}'
# → [ ..., { "id": "S07CZR2B8CX", "handle": "is-shield-dev", ... }, ... ]
# filter for handle === "is-shield-dev" → S07CZR2B8CX

run ./addUsersToUserGroup.js '{"usergroup":"S07CZR2B8CX","users":["U03V8PM2ZDE"]}'
```
The write is idempotent — when every requested user is already a member, it
replaces the member list with itself — and Slack's response
(`{ ok: true, usergroup: {...} }`) is relayed verbatim, because the script
returns the `intsvc.http` result untouched.

## Slack gotchas
- The `httpRequest` / "Slack HTTP Request" passthrough object returns
  `unknown_method` for the usergroups methods — use the specific objects above.
- **Slack signals failures with `{ ok: false, error: "..." }` on HTTP 200, and
  the script DOES see it — so every action needs a guard.** (This used to say the
  opposite: the old IS exec endpoint absorbed the in-band failure into its own
  400 with the body in `providerMessage`, so the action never saw it. Execution
  relays the vendor verbatim now — the 200 arrives
  as a 200 and an unguarded script treats failure as success.)
  The guard is also what keeps the answer's `ok` honest: an untouched Slack result
  carries `ok: true` for the 200, so a script that returns it without checking
  `body.ok` answers `ok: true` for a failure. Return the failure: the examples use the full
  `{ message, providerMessage }` form (`slackFailure`), and the minimal
  `res.status = 400; res.ok = false; return res;` relays Slack's raw body instead (v3's global
  hook made it a 400, and the caller read a vendor failure; a throw would reach it as a script
  failure). A non-2xx from
  Slack (`429` with `Retry-After`, `5xx`) keeps its own status and `Retry-After`, so a caller
  can tell throttling from a bad request. Throw only for a real script bug. A `warning` on `ok: true` is a success and must stay one.
- **A connection may hold only one of the two tokens.** An activity that picks the bot or user
  token (`send_as`) reads `oauth.bot.token` or `oauth.user.token` with
  `intsvc.connectionConfig.get` and, when it is unset, returns a 400
  `This connection has no user token, so it cannot send a message to a channel. Create the connection
  again with User scopes, or send as bot.` Never send `Bearer undefined`, never throw. A `send_as`
  that is neither value is a 400 naming the two it accepts
  ([runtime.md](runtime.md#an-invalid-input-or-a-missing-token-is-returned)).
- **Say what failed for the activity.** Slack's `error` is a bare code (`no_such_subteam`), so,
  unlike a vendor whose own message already says what to fix, the returned failure's `message` turns it into `<problem> (<code>). <fix>.` about the user
  group, not about a channel or a user: `Slack could not find that user group (no_such_subteam).
  Check the user group ID.` Map the codes of the methods the script calls
  (`usergroups.users.list` / `.update`: `no_such_subteam`, `invalid_users`,
  `subteam_max_users_exceeded`, `paid_teams_only`) plus the global ones: `token_revoked` /
  `token_expired` (re-authenticate the connection), `missing_scope` (name `needed` from the
  body), `ratelimited` (wait `retry-after`), `internal_error` / `service_unavailable` (try
  again). Append Slack's own text, `response_metadata.messages`, as ` Details: …`, to every message. The
  helper is in both example scripts
  ([runtime.md](runtime.md#a-vendor-failures-message-says-what-failed-for-the-activity)).
- `usergroups.users.update` REPLACES members — the action reads current members
  and writes the union `[...existing, ...new]`.
