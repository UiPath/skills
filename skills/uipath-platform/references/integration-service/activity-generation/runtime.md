# The action runtime: what a script can do, and how it is run

A generated action is an **intsvc/2 script** — a flat `execute(context)` module.
It never talks to a vendor, or to Integration Service, directly. It is handed to
`uip is resources run script`, which runs it in a sandbox and brokers every
vendor call on its behalf.

There is no client/transport layer and no runner. A client layer (`interface/` +
`impl/` with plain-fetch, SDK and `uip` clients) and a `runner.ts` existed only
because the CLI route did not; execution is one command now.

## The path

```
<actionName>.js      async function execute(context) — no imports, no class, no TS
   ▲ shipped as source
uip is resources     reads the file, resolves the caller's identity from
  run script         `uip login`, and runs it (step 4)
   │
runtime              compiles the script in a QuickJS-WASM sandbox, calls
   │ brokers         execute(context), and brokers every intsvc.http call:
   ▼ each call       egress guard + credential injection + metering, per call
vendor
```

All of a script's `intsvc.http` calls happen within ONE run and share one budget.
**The credential never reaches the script** — it is injected at the transport
edge, outside the sandbox.

The runtime does not cache script results or vendor reads for custom connectors or inline scripts.

## The `context` a script receives

```js
context = {
  request: { body, query, headers },  // the INBOUND call — data to read
  connectionId, connectorKey,
}
```

Inputs arrive on `context.request.body`, already decoded. There is no typed input
parameter and `context.request` carries **no `method`/`url`** — the script names
its own vendor target. Connection settings are not on `context`: read a
connection setting with `intsvc.connectionConfig.get('key')`. A non-secret key
(`base.url`) returns its value; a secret key returns an opaque reference you can
place in a call but not read; a key the connection does not have returns
`undefined`. `get` throws only for a key Connection Service owns (`not available to
scripts`), and, where the proxy could not load this request's connection details,
for any other key it cannot answer (`connectionConfig is unavailable`).

## The `intsvc` surface

| capability | kind | what it does |
|---|---|---|
| `intsvc.http(request)` | brokered egress | one credential-injected, egress-guarded vendor call. Costs one of the 4 per-request calls |
| `intsvc.connectionConfig.get(key)` | read | a connection setting: a value for a non-secret key, an opaque reference for a secret one. Costs no call |
| `intsvc.decodePageToken(text)` | pure | reads the caller's page token (`context.request.query.nextPage`) back into `{ next, pageSize }`; `null` for a missing or garbled one. Costs no call |
| `intsvc.setPaginationHeaders(result, { current, next, pageSize, hasMore })` | pure | writes `elements-has-more` and, when there is a next page, `elements-next-page-token` onto the **answer's** headers. Set `result.body` to the page first. Costs no call |

The two pagination helpers only carry the caller's position in and out of one run. They never
fetch the next vendor page: the script makes one vendor call per page and returns that page.

### `intsvc.http` — request and response

```js
intsvc.http({ method, url, query?, headers?, body? })   // → { ok, status, headers, body }
```

| field | rule |
|---|---|
| `url` | a RELATIVE url resolves UNDER the connection's `base.url`, **its path included** — Slack's `base.url` `https://slack.com/api` means `"/users.list"` hits `…/api/users.list` |
| `query` | `{ k: v }` — serialized for you; prefer it over hand-encoding |
| `headers` | `{ name: value }` or `[{ name, value }]` (ordered, duplicates preserved) |
| `body` | an object is sent as JSON; a string is sent as its UTF-8 bytes |

**Set only the headers a call overrides, and leave the request alone when you fix an answer.** A
vendor call sets only the headers it overrides, and the proxy sends the rest, including the
connection's credential. Override with a token (`{ Authorization: 'Bearer ' + token }` from
`intsvc.connectionConfig.get`, with the missing-token 400 guard
[below](#an-invalid-input-or-a-missing-token-is-returned)) to act as the user, a
`content-type` for a body, or a vendor-specific header. Never pass `context.request?.headers`
wholesale: the inbound headers are the caller's (they can carry internal UiPath headers). If a
call really needs one inbound header (rare, a locale), copy that one header by name.
Fixing an answer (a failure answer, `ok`, the content type, fresh headers on
the answer) never changes the request: keep the method, url, query, body and headers as they
were.

**One concern per change.** When a change set mixes unrelated edits, build each version from the **original** script, never from another edited copy, and diff it against the original to confirm only the intended lines moved.

| response field | rule |
|---|---|
| `ok` | `true` for a 2xx status. The script's answer must carry a boolean `ok`; an untouched result already does, and an answer the script builds sets it ([below](#the-answer-carries-ok)) |
| `status` | the VENDOR's status, verbatim — **a 4xx/5xx is a NORMAL RETURN, not a throw** |
| `headers` | an object keyed by the lower-cased name; a repeated name is an array of values (`{ "content-type": "…", "set-cookie": ["a", "b"] }`) — read one with `r.headers['content-type']` |
| `body` | the VENDOR's own body, envelope and all — nothing is unwrapped for you |

**The vendor payload is `resp.body`, not `resp`.**

### One page per invocation

A list script returns **one page** — the page the vendor answers with for the
query it was given. Nothing concatenates pages. The caller's position arrives as
`context.request.query.nextPage`: decode it with `intsvc.decodePageToken`, send its
`next` as the vendor's own paging parameter (`cursor`, `offset`, `page`), and write the
next position onto the answer with `intsvc.setPaginationHeaders`. A script that walks the
cursor itself in a loop exhausts the 4-call budget on a large tenant, so do not.

## Reading the response

The command answers with the **vendor's own response**, decoded into `Data`:

```jsonc
{ "Result": "Success", "Code": "ScriptExecuted",
  "Data": { "Status": 400,         // the VENDOR's status, verbatim
            "Headers": { … },
            "Body": { "ok": false, … } } }   // the vendor's JSON, parsed
```

`Data.Body` is the vendor's payload, parsed — an array for a `list_*` script.
A **runtime refusal** (the request never reached the vendor) is relayed the same
way: `Data.Status` is then the runtime's own status and `Data.Body` its raw body
as a string, so a string body on a non-2xx status means the runtime, not the
vendor, is talking.

**The command exits 0 for any vendor answer, whatever the status.** A vendor 400
is a normal result, not a command failure. It exits 1 only when the request never
got an answer (network, login), and 3 on a bad argument — so `set -e` will not
stop you on a vendor rejection; branch on `Data.Status` and `Data.Body` yourself.

Returning an `intsvc.http` result **untouched** relays the vendor's original
bytes verbatim (status, ordered/duplicate headers, body). Anything else is
re-encoded from `{ status, headers, body }`, and how the caller receives `body`
depends on the `content-type` among those headers: a JSON content type arrives
parsed, no content type arrives as a UTF-8 string. So for a list whose envelope
is noise, **build a fresh answer** around the records, with fresh headers, as a plain
`headers` object keyed by the lower-cased name:

```js
return {
  ok: true,
  status: 200,
  headers: { 'content-type': listed.headers?.['content-type'] ?? 'application/json' },
  body: listed.body.users ?? [],
};
```

Do not swap `body` on the vendor's response and return it: the vendor's headers
(`content-length`, `content-encoding`) describe the vendor's bytes, not the new body.
Pass the vendor's headers through only on an untouched response. With no vendor call,
use `'content-type': 'application/json'`
([below](#a-built-answer-carries-the-vendors-content-type)).

### The answer carries `ok`

Every script's `execute()` answer carries a boolean `ok`, and it must say whether the
vendor really succeeded, not what the HTTP status was. A result's `ok` is the 2xx flag, so a
vendor that fails with a 200 (Slack's `{ "ok": false, "error": "…" }`) hands the script
`ok: true` for a failure. Returned as is, that answer is wrong as a contract, and any cache
that keys on it would store the failure.

| the script returns | `ok` |
|---|---|
| an `intsvc.http` result untouched (`return res`) | already set: true for a 2xx status. Right only when the vendor reports failure through the status; otherwise see the next rows |
| a result from a vendor that reports an error in the body of a 2xx | return the failure: `res.status = 400; res.ok = false; return res;` ([below](#a-vendor-that-fails-with-a-2xx)) |
| an answer it builds | set it from the outcome: `{ ok: true, status: 200, body }` after the failure check, and the vendor's content type ([below](#a-built-answer-carries-the-vendors-content-type)) |
| a failure it answers on purpose | `ok: false` with the failure's status; assigning `res.ok = false` on a result is honoured |

This is the answer's `ok`, not the vendor body's: Jira has no body `ok`, and its answers
still carry one. `ok` never reaches the caller's envelope.

#### A vendor that fails with a 2xx

Take the convention from the vendor's docs and derive the failure from it. Known cases:

| vendor | the failure in a 2xx body | failed when |
|---|---|---|
| Slack | `{ "ok": false, "error": "channel_not_found" }` | `body.ok === false` |
| GraphQL APIs | an `errors` array, with or without `data` (the spec answers 2xx even for partial success) | `body.errors?.length` (decide per call whether `data` plus `errors` is a failure) |
| Google Maps geocoding | `status: "OVER_QUERY_LIMIT"`, `"REQUEST_DENIED"`, `"INVALID_REQUEST"`, `"UNKNOWN_ERROR"`. `"ZERO_RESULTS"` is a success with no matches: answer an empty result | `body.status` is neither `'OK'` nor `'ZERO_RESULTS'` |
| a `success` flag (exchangerates) | `{ "success": false, "error": { "code", "info" } }` | `body.success === false` |
| SOAP/XML (Marketing Cloud) | an `OverallStatus` other than `OK` or `MoreDataAvailable`; a fault element when the server answers it with 200. `MoreDataAvailable` is a success with more rows: return the records and the `RequestID` as the next position, so the caller can ask for the next page | `OverallStatus` is neither `OK` nor `MoreDataAvailable`, or a fault |
| SAP BAPI-style (typical) | a `RETURN` message of type `E` or `A` | an `E`/`A` message |
| batch endpoints | per-item errors beside an overall 200 | an item failed, unless the call's contract says partial success counts |

**Return the failure; do not throw.** The caller then reads a vendor failure (status and
body, `ok: false`), as it did in v3. A throw reaches it as a script failure: a 422 with the
status lost. Throw only for a real script bug: a state the script's own code should never
reach. An invalid or missing input is returned as well
([below](#an-invalid-input-or-a-missing-token-is-returned)).

```js
// 1. Keep the vendor's answer. A non-2xx first: the vendor's status, Retry-After and body
//    travel untouched. Then a 2xx counts only with body.ok === true (a 200 `{}` is not).
if (!res.ok) return res;
if (res.body?.ok !== true) {
  res.status = 400;
  res.ok = false;
  return res;
}

// 2. Answer the shape the v3 hook gave its caller, when migrating a connector: body
//    { message, providerMessage }. slackCheck and slackFailure are defined below
//    ([A vendor failure's message](#a-vendor-failures-message-says-what-failed-for-the-activity)):
//    a non-2xx keeps the vendor's status and Retry-After, a 2xx without body.ok is a 400.
const failed = slackCheck(res);
if (failed) return failed;
```

- **Why 400.** Slack answers 200, so `status` alone says success. v3's global postRequest hook
  turned `ok: false` into a 400 whose body is `{ message, providerMessage }`; set the same
  status. A failure answer is never cached.
- **A non-2xx keeps the vendor's status.** Return a `429`, `5xx` or `403` as that status, with
  `Retry-After` copied when the vendor sent one, never thrown: a 429 must reach the caller as a
  429 so its retry logic works, and a throw becomes a proxy 422. If the body may be file bytes
  (a download), leave `providerMessage` out.
- **Pick one per vendor** and use it in every script of the connector. Option 1 keeps the
  vendor's own body; option 2 matches a migrated v3 connector's body, with a `message` written
  per activity (next section).
- **Keep warnings successful.** Slack's `ok: true` with a `warning` or
  `response_metadata.warnings` is a success: test the flag that says failure, not the presence
  of extra fields.
- A non-JSON or missing body is not proof of success: for Slack, test `res.body?.ok === true`
  to accept it and return the failure otherwise; for a vendor with no in-body flag, keep `ok`
  as the status gives it.

Once shipped ([What `validate` checks](#what-validate-checks-and-when)), CACHE-009
(`answer-ok-missing`, error) fails a script whose return provably lacks `ok` (an object literal
with no `ok` and no spread of an `intsvc.http` result, a bare `return;`, a primitive or an array,
or an `execute()` that can end without returning). CACHE-010 (`answer-ok-unknown`, warn) flags a
return the checker cannot classify; make sure it carries `ok`, or return the object inline.
Neither checks that `ok` follows the vendor's real outcome: that stays a manual check.

### A vendor failure's message says what failed for the activity

`body.message` of a returned failure is specific and says how to fix it, for the person
reading it; never the vendor's raw JSON body.

- **Prefer the vendor's own message when it already says what went wrong and what to do**
  (Microsoft Graph `error.message`, Salesforce `[{ message, errorCode }]`, Jira
  `errorMessages`): use it, and keep the vendor's code in brackets, `(<code>)`.
- **Write your own only when the vendor sends a bare code** (Slack's `error`) **or text that is
  unclear or wrong for the activity**, as below, then append any human text it sends.

- **Name the object this activity works on** (user, channel, user group, file, message), never
  another: a user lookup must not talk about a channel.
- **Form: `<problem> (<vendor code>). <fix>.`, then ` Details: …` when the vendor sends its own
  text** (Slack `response_metadata.messages`, joined with a space, verbatim). For example
  `Slack could not find a user with the email address 'x@y' (users_not_found). Check the email address.`
- **For a bare-code vendor, map the documented error codes for the methods this script calls.** Global codes
  read the same in every script: a token that is invalid, revoked or expired means
  re-authenticate the connection; a missing scope names the scope the vendor's body gives
  (Slack `needed`); a rate limit says to wait for `retry-after`; a vendor internal or
  unavailable error says to try again.
- **An unknown code:** `<Vendor> returned an error (<code>).` **No code:**
  `<Vendor> did not answer as expected when asked to <action> (HTTP <status>).`
- **Never put a raw JSON body in `message`**; it goes in `providerMessage`, with Slack's full
  body. When the vendor sends its own human text (Slack `response_metadata.messages`), append it as
  ` Details: …`, on every message: the no-code and `missing_scope` ones too.
- **Keep the table per script small.** A script cannot `import`, so the helper is copied into
  each one: list only the codes its own vendor calls can return that need a fix sentence, plus
  the global ones.
- Throw only for a real script bug. A non-JSON vendor body is a failure like any other: the
  helper answers it with `<Vendor> did not answer as expected …`.

```js
const slackRows = [   // [codes, problem, fix]
  [['users_not_found'], 'Slack could not find a user with that email address', 'Check the email address'],
  [['token_revoked', 'token_expired'], 'The Slack token for this connection is no longer valid', 'Re-authenticate the connection'],
  [['ratelimited'], 'Slack is rate limiting this connection', 'Wait {retry} and try again'],
];

const slackFailure = (res) => {
  const code = typeof res.body?.error === 'string' ? res.body.error : '';
  const retry = res.headers?.['retry-after'];
  const row = slackRows.find(([codes]) => codes.includes(code));
  const fill = (s) => s.replace('{retry}', retry ? `${retry} seconds` : 'a moment');
  let message = !code
    ? `Slack did not answer as expected when asked to look up the user (HTTP ${res.status}).`
    : row ? `${fill(row[1])} (${code}). ${fill(row[2])}.` : `Slack returned an error (${code}).`;
  const detail = Array.isArray(res.body?.response_metadata?.messages) ? ` Details: ${res.body.response_metadata.messages.join(' ')}` : '';
  message += detail;
  // A 2xx with { ok: false } is a 400, as v3 answered it; any other status keeps Slack's own
  // (429 with its Retry-After, 5xx), so a caller can tell throttling and outages from a bad request.
  return {
    ok: false,
    status: res.ok ? 400 : res.status || 502,
    headers: { 'content-type': 'application/json', ...(retry ? { 'retry-after': String(retry) } : {}) },
    body: { message, providerMessage: JSON.stringify(res.body ?? null) },
  };
};

// The answer to return for a failed call, undefined when Slack said ok.
const slackCheck = (res) => (res.body?.ok === true ? undefined : slackFailure(res));
```

The status and headers are the ones the shipped Slack connector returns. The full version,
with the `missing_scope` branch, is in `example-action.js.txt` and `example-list-action.js.txt`.

### An invalid input or a missing token is returned

An input the activity cannot use, and a connection without the token the activity needs, are
answered, not thrown, so the caller reads a 400 that says what to change:

```js
return { ok: false, status: 400, headers: { 'content-type': 'application/json' }, body: { message } };
```

- **An invalid or missing input** (a v3 `done()` refusal included): `message` is
  `<problem>. <fix>.`, naming the field and the values it accepts, with no vendor code and no
  `providerMessage`. For example `Send as must be "bot" or "user", not "admin". Choose bot or user.`
- **A missing token.** Read the key before you use it. A key the connection does not have reads
  `undefined`, and in the default policy an empty one reads `""`, so test it and answer
  `This connection has no <kind> token, so it cannot <action>. Create the connection again with
  <Kind> scopes, or <alternative>.` Never send `Bearer undefined`, and never throw.
  That is the default policy, so `if (!cfg.get(k))` is the whole check.
  Where the operator withholds **every** key (`IPE_UIPATH_CONFIG_IN_SCRIPT_CONTEXT=false`;
  a non-secret key such as `base.url` then also reads as an `ipe-ref-…` reference), an empty
  token is a reference too, so presence proves nothing, and for a blank token the proxy falls
  back to the connection's default credential. Before an identity-specific call (send as the
  user), confirm the identity with the vendor using the selected token: Slack `auth.test`
  answers a user token with a `user_id` and no `bot_id` (matching `slack.authed_user.id` when it
  is readable). If it is not that identity, return the missing-token 400. Never read or inspect
  the secret, and never rely on the vendor rejecting the call.

  ```js
  const token = intsvc.connectionConfig.get(sendAs === 'bot' ? 'oauth.bot.token' : 'oauth.user.token');
  if (!token) {
    return { ok: false, status: 400, headers: { 'content-type': 'application/json' },
             body: { message: `This connection has no ${sendAs} token, so it cannot send as the ${sendAs}. Create the connection again with ${sendAs === 'bot' ? 'Bot' : 'User'} scopes, or send as the ${sendAs === 'bot' ? 'user' : 'bot'}.` } };
  }
  ```
- **Throw only for a real script bug**: a state the script's own code should never reach.
  ANS-002 warns on a `throw` or `Promise.reject` that no `try … catch` encloses, once shipped
  ([What `validate` checks](#what-validate-checks-and-when)).

### A built answer carries the vendor's content type

An answer you build has none of the vendor's headers, and the caller parses `body` only when
the answer's `content-type` is `application/json` or `*+json` (parameters ignored). With no
content type an object or array body reaches the caller as a JSON string. So when the script
builds its own answer around a vendor body, copy the vendor's `content-type` onto it, keyed
by the lower-cased name in a plain `headers` object, falling back to `application/json`
(`intsvc.setPaginationHeaders` adds its paging headers to that same object):

```js
const result = {
  ok: true,
  status: 200,
  headers: { 'content-type': listed.headers?.['content-type'] ?? 'application/json' },
  body: listed.body.channels ?? [],
};
intsvc.setPaginationHeaders(result, { current: cursor, next, pageSize, hasMore: next !== '' });
return result;
```

- Copy it only when the body is the same kind (JSON from JSON). If you build JSON out of a
  non-JSON vendor response, set `content-type: application/json` yourself.
- A built answer gets **fresh headers**: the content type, plus paging headers
  (`intsvc.setPaginationHeaders`) or `retry-after` on a failure as needed. Never copy
  `content-encoding` (the proxy then sends the body as base64) or `content-length`; other
  vendor headers, such as `set-cookie`, stay out too.
- Pass the vendor's headers through only on an untouched response (`return res`).

Once shipped ([What `validate` checks](#what-validate-checks-and-when)), ANS-001 (warn,
`answer-no-content-type` and `answer-content-encoding`) flags a built answer literal whose body
is provably an object or array and whose headers carry no `content-type`, or whose literal
`headers` set `content-encoding`. A relayed result, unknown headers, a spread and a string body
are not flagged, and nothing checks `content-length`: a stale one is a manual check.

## Detecting vendor failure

A vendor error does not throw, so the script must check it — **using that
vendor's own success signal**, which differs by API:

| vendor convention | the check | who does this |
|---|---|---|
| status codes (the REST norm) | `if (resp.status >= 400)` | Jira, most REST APIs |
| in-band flag on HTTP 200 | `if (resp?.body?.ok !== true)` | Slack, Twitter-family |
| error object on the body | `if (resp?.body?.error)` | MS Graph (with a 4xx) |
| error list beside a 2xx | `if (resp?.body?.errors?.length)` | GraphQL APIs |

```js
// Slack-family — fails with HTTP 200 + { ok: false }, so a status check MISSES it. A non-2xx
// (429, 5xx) comes first and keeps its status; then a 2xx counts only with body.ok === true.
if (!listed.ok) return listed;
if (listed.body?.ok !== true) {
  listed.status = 400;
  listed.ok = false;
  return listed;
}

// REST-conventional — Jira has NO `ok` field, so an `ok` check fails SUCCESS
if (search.status >= 400) {
  return search;               // the vendor's status and body, ok:false already
}
```

> **Do not copy the guard from an example written for another vendor.** It is the
> single easiest way to break a generated action: `!body.ok` against Jira fails
> every successful call, and a bare status check against Slack treats
> `{ ok: false }` as success. Read the vendor's docs for how it reports failure,
> then write the matching check. When unsure, check **both** — a status guard
> plus an `ok`/`error` guard is always safe.
>
> The check that decides failure also decides the answer's `ok`: the guard returns the
> failed result with `ok: false` and a failure status ([above](#a-vendor-that-fails-with-a-2xx));
> past it, the answer is a success. Throw only for a real script bug. Say what failed in
> `body.message` ([a failure's message](#a-vendor-failures-message-says-what-failed-for-the-activity)).

## What `validate` checks, and when

The CACHE and ANS rules are not in the current CLI yet; they arrive in the first CLI release that includes the rule engine with these rules. There, CACHE-009 and CACHE-010 (`ok` on every answer) run on any `validate`. The ANS rules run only with `--checks rules`, which preview builds offer (the default is `legacy`), and check only this: ANS-001, a built answer whose object or array body has no `content-type`, or whose literal headers set `content-encoding`; ANS-002, a `throw` or `Promise.reject` that no `try … catch` encloses; ANS-003 (warn): a vendor call that sends `context.request?.headers`, directly, spread or through a helper. Until then, and for what the rules do not cover, check by hand:
- every answer carries a boolean `ok` that follows the vendor's real outcome, a failure inside a 2xx body included;
- a failure has the right status: 400 for a failure inside a 2xx body or a bad input, the vendor's own (and `Retry-After`) for a non-2xx;
- no throw for a vendor failure or an invalid input;
- a built answer sets `content-type` and only fresh headers: no stale `content-length` or `content-encoding` from the vendor.

## Failure map

A runtime refusal comes back with the runtime's status and a string `Data.Body`
naming the cause. What can go wrong, and whose fix it is:

| what went wrong | fix |
|---|---|
| not a valid module / no top-level `execute` / TypeScript | the script — it must be a plain `.js` module with `execute(context)` |
| `--script-ref` unresolved or unauthorized, or `--connector-key` mismatch | the reference — check the published name and the connector key |
| credential could not be resolved (connection not Enabled, token 401) | the connection — `uip is connections list <key> --all-folders` |
| your script threw | a script bug: read the thrown message. A vendor failure is not thrown: it comes back as the vendor's status and body |
| call/egress budget exceeded | the script — fewer `intsvc.http` calls, no paging loops |
| egress guard refused the target | the URL — it must be on the connection's origin or a host in `runtimeMetadata.allowedHosts` ([gotchas](gotchas.md)) |
| CPU / wall-clock deadline | the script |
| sandbox / engine failure | not yours to fix — retry, then report |

## What the sandbox does NOT have

The generated file IS what the sandbox runs, so it obeys the sandbox's rules. It
is not TypeScript and not a class:

- **One top-level function literally named `execute`.** Nothing else is looked
  up. A class, a nested declaration, or `export { run as execute }` is refused
  by the runtime — *"script does not define an execute(context) entrypoint"*.
- **No imports.** There is no module resolution in the sandbox.
- **No TypeScript.** QuickJS rejects it outright: *"script failed to compile:
  invalid export syntax"*. Types live in the Standard resource, not the script.

No module resolution (so no `import`), no TypeScript, and no Node globals —
`Buffer`, `btoa`/`atob`, `TextEncoder`/`TextDecoder` are all absent. `JSON` and
`Uint8Array` are present. Anything needing base64 cannot be written in a script.

## What this skill does NOT ship

There is no IS client and no runner. Connections come from
`uip is connections list <key> --all-folders`; execution is
`uip is resources run script`.
