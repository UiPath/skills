# HTTP

*Exact signatures, fields, and defaults: `http()`.*

Always author `http({ managed: true, ... })`; non-2xx responses take the error
path. `managed: false` (`core.action.http`) no longer runs: the tenant answers 500
`No handler registered for extension type 'Intsvc.HttpExecution'`, even though
`check` only warns (`HTTP_V1_RETIRED`). A `managed: false` step you edit gets
the same switch, and every read of its `statusCode` becomes an `.onError()`
handler ([error-handling.md](error-handling.md)); leave an untouched one alone.
An older SDK's `HTTP_V1_RETIRED` text saying to "keep managed: false" for a URL without a connection is outdated; still use `managed: true`.

## At a glance

Managed HTTP routes non-2xx responses through its error port and exposes a JSON
response body as a parsed value. Its success `output` is `{ code, headers, body }`
with `code` a number; there is no `statusCode`. Reading `output.code` needs
`@uipath/maestro-builder-sdk` 6.90.1 or later; an older SDK's `check` rejects it
(`HTTP_READ_UNKNOWN_FIELD`), so on it read neither field and route a status with
`.onError()` + `err(step, 'status')`,
<!--skill-flavor:http-code-sdk-upgrade:start-->
or upgrade the SDK copy `uip` uses (workspace copy, else global).
<!--skill-flavor:http-code-sdk-upgrade:end-->
A status check is an `.onError()` handler reading `err(step, 'status')`, not a
`branches` condition on `statusCode`.

Signature: `http({ method?, url, managed, connection?, folder?, targetConnector?, headers?, query?, body?, contentType?, timeout?, retryCount?, returns?, branches? })`.

```ts
.step('getPolicy', http({ method: 'GET', url: policyUrl,
  managed: true, returns: { limit: 'number' } }))
.onError((h) => h.return({ status: err('getPolicy', 'status') }))
.step('limit', script({ code: 'return $vars.getPolicy.output.body.limit;' }))
```

Connector auth needs both `connection` and `folder` from `.flow-sdk/bindings.json`; omit both bindings for manual/implicit mode.
A `branch-<name>` side exit uses `.stepToList`.

## No connector

When `uip maestro registry search` returns `"total": 0` for an external service:

- A public API that needs no auth uses managed `http()` without a connection, as [Managed authentication](#managed-authentication) says. Do not offer a connector build.
- An API that needs credentials: if the `uipath-connector-builder` skill is available, first offer to build a connector for it as an extension (community route). If the user declines, or no one can answer (headless), use managed `http()` with a `uipath-uipath-http` connection, as [Managed authentication](#managed-authentication) says. In headless mode, also list the offer under Open questions. If no such connection exists, list it under `Needs:` and stop. Never put the token in `headers`.

## Choosing the node

Use managed for every request. A scenario that says “standalone” or
`core.action.http` still gets `managed: true`.

Live product evidence shows that the node exposes an `application/json` body as
a parsed value. Declare its top-level fields with `returns` and read them
directly; do not apply `JSON.parse` to a body declared by `returns`. A non-JSON
body remains opaque unless its live media type establishes a scalar contract. An
offline local run is not evidence for the product-CLI contract either way: follow
the task's named evidence mode and use live debug for product response shape.

The definitions default `timeout` to `PT15M` and `retryCount` to `0`. Override
them only when the scenario calls for different operational behavior.

## Managed authentication

Managed HTTP has two authentication modes. Omit `connection` and `folder` for
manual/implicit mode, which a URL that needs no connection uses. Implicit managed
HTTP goes out through Integration Service's shared egress, which public APIs may
rate-limit (429 `Daily API request limit exceeded`); that is infrastructure, not
a reason to switch to `managed: false`. CLI builds before cli#5384 also refuse
implicit managed HTTP in `uip maestro flow debug` (`Connection ImplicitConnection
not found in Resource Catalog`).

To reuse an Integration Service HTTP connection, provide both symbolic names
from `bindings.json`; the compiler resolves them into the
node detail and the emitted flow's resource bindings:

```ts
.step('profile', http({
  managed: true,
  method: 'GET',
  url: '/me',
  connection: 'spotifyHttp',
  folder: 'shared',
  returns: { display_name: 'string' },
}))
```

```json
{
  "bindings": [
    { "name": "spotifyHttp", "resourceKey": "<uipath-uipath-http connection id>" },
    { "name": "shared", "resourceKey": "<folder key>" }
  ]
}
```

Connection mode emits `authentication: "connector"`, targets
`uipath-uipath-http`, and treats `url` as a path relative to the connection's
configured base URL. Supplying only one of `connection` or `folder` is an error.

A secret the call needs, such as a header token or basic credentials, belongs in
that connection or in an Orchestrator asset that `headers` reads
(``js`'Bearer ' + ${asset('apiToken')}` `` after `.asset('apiToken', …)`; see
[assets.md](assets.md)). A token written straight into `headers` sits in the flow source as
plain text.

For an HTTP fallback authenticated by another connector, set its connector key
as `targetConnector`. The node remains the managed HTTP wrapper, while the
proxied request reuses that connector's authentication:

`url` is the vendor's own API path (`/emoji.list`, `/chat.postMessage`), not the
resource `Path` from `uip is resources list` (`/emoji_list` returns a vendor 404).
Use the plain method, not an `admin.*` variant, unless asked:

```ts
.step('emoji', http({
  managed: true,
  method: 'GET',
  url: '/emoji.list',
  connection: 'slack',
  folder: 'shared',
  targetConnector: 'uipath-salesforce-slack',
}))
```

`targetConnector` requires both bindings.

## A failure inside a 200

Slack answers a failed call with HTTP 200 and `{ "ok": false, "error": "<code>" }` in the body. The step succeeds, `.onError()` does not fire, and the run ends `Completed` although nothing happened. After such a call, declare `returns: { ok: 'boolean', error: 'string' }`, add a `.branch()` ([branch.md](branch.md)) on ``js`${out('post', 'body.ok')} === true` `` (`post` is the HTTP step), and return `out('post', 'body.error')` on the other path. Other APIs do the same with their own field.

## Dotted keys in the body

A response body key containing `.` is not readable ([script.md](script.md#dotted-keys-in-values)): `body.time['5.3.0']` is `undefined`, the run `Completed`. Do not read such keys from the body (an npm registry record's `time` map has them); pick a field without dots, or a source that has none.

## Failure fields

The envelope shape and how to read it: [error-handling.md](error-handling.md#reading-the-failure).
On managed HTTP `code` is a string and `status` a number. The server's body and
headers are not parsed; they appear only as text inside `detail`. An unhandled
non-2xx raises incident `102001` (observed for 404).

## Response branches

`branches: [{ name, condition }]` declares extra `branch-<name>` exits routed
with `.stepToList('branch-<name>', …)`. A managed branch fires only with SDK
6.90.1 or later; an older SDK writes the condition without `=js:` and no branch
fires, not even on a 200. A non-2xx fails the step and never reaches a branch:
route it with `.onError()` + `err(step, 'status')`. Names must be unique and
constant conditions are rejected by `check`.

## Evidence

An offline replay proves the graph and chosen response shape. A live request is
the evidence for endpoint reachability, response media type, authentication,
and the service's actual status/body behavior.

The node defaults to `timeout: 'PT15M'` and `retryCount: 0` when omitted.
It deserializes the response body, so read `out('fetch', 'body.items')`
and let `returns` declare the body's top-level fields.
