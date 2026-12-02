# Scripts Reference (community route)

A script is one JavaScript file that makes the vendor call for a method or a lookup.
It replaces hooks on the community route. You write it; the CLI only links it.

- File: `app/element/v4/scripts/<name>.js`. The name (letters, digits, `-`, `_`) is the `scriptRef`.
- One top-level function named `execute`. No imports, no TypeScript.

```javascript
async function execute(context) {
  return await intsvc.http({ method: 'GET', url: '/v1/contacts', query: context.request?.query });
}
```

## Write a script

1. Take method, path, inputs and response shape from the vendor's API docs.
2. One script per method; one list script per lookup. Write lookups first.
3. Start from the matching pattern below.
4. Read inputs under the names the activity declares: query parameters from `query`, fields from `body`.
5. A path value (`/contacts/{id}`) is declared as a query parameter. Read it from `query` and send it the way the vendor accepts it — here, in the path.
6. Check failure with the vendor's own signal, and return the failed result.
7. For a list, return the records array and page.
8. Make sure every return carries `ok` ([Rules](#rules)).

## Lookups

A lookup fills a dropdown for an input that is a vendor ID (`ownerId`, `channel`): the user picks a name, the activity stores the ID.

- A lookup is a list script that returns the records array. It does no matching.
- The field or parameter names it: `reference: { scriptRef, lookupValue, lookupNames }`.
  - `scriptRef` — the list script's name
  - `lookupValue` — the record key stored as the value (`id`)
  - `lookupNames` — the record keys shown to the user (`name`)
- One list script can serve many fields, and can also be a list method's script.
- A lookup whose choices come from the connection, not the vendor (which tokens it holds), makes no vendor call. It reads `intsvc.connectionConfig.get` and builds its answer: `{ ok: true, status: 200, headers: { 'content-type': 'application/json' }, body: records }`. Test whether each expected key is set: `get` gives a reference for a set secret and `undefined` for a key the connection does not have; an empty one reads `""` in the default policy, so `if (!cfg.get(k))` is the check. Where the operator withholds every key (`IPE_UIPATH_CONFIG_IN_SCRIPT_CONTEXT=false`; `base.url` then also reads as a reference), an empty token is a reference too, and the proxy sends the connection's default credential in its place. Before an identity-specific call, confirm the identity with the vendor using the selected token (Slack `auth.test`: a user token answers with a `user_id` and no `bot_id`), and return the missing-token 400 if it is not that identity. Never rely on the vendor rejecting the call. Never infer it from another setting, and never read a token's value.

## What is in scope

Use only what is listed here. Nothing else is available.

**`context` — the inbound call (read-only)**

| var | holds |
|---|---|
| `context.request.query` | parameters declared `type: query`. Values are strings |
| `context.request.body` | request fields, as the decoded JSON body |
| `context.request.headers` | inbound headers, lower-cased names. Credentials are removed. They are the caller's: never forward them to the vendor wholesale |
| `context.attachments` | uploaded files, by part name: `{ name, size, contentType }`. `{}` when none |

Connection settings are not on `context`: there is no `context.connectionConfiguration`. Read them with `intsvc.connectionConfig.get`.

**`intsvc` — what a script can call**

| call | use |
|---|---|
| `intsvc.http({ method, url, query?, headers?, body? })` | one vendor call, credential injected. Returns `{ ok, status, headers, body }` |
| `intsvc.connectionConfig.get(key)` | a connection setting. A non-secret key (`base.url`) gives its value; a secret key gives an opaque reference you can send in a call but not read; a key the connection does not have gives `undefined`. Throws only for a key Connection Service owns, or when the proxy could not load the connection's details (`unavailable`). Costs no call |
| `intsvc.decodePageToken(text)` | reads the `nextPage` token → `{ next, pageSize }`, or `null` |
| `intsvc.setPaginationHeaders(result, { current, next, pageSize, hasMore })` | writes the paging headers onto `result` |

## `intsvc.http`

| field | rule |
|---|---|
| `url` | relative → resolved under the connection's base URL. Use the vendor's own path |
| `query` | `{ k: v }`. Never hand-encode it into `url` |
| `body` | object → JSON, string → text, an attachment → that file |
| `headers` | only what the call needs: a token override `{ Authorization }`, a body's `content-type`, a vendor header. Never `context.request?.headers`; none on a multipart upload call |
| `ok` (response) | `true` for a 2xx status |
| `status` | the vendor's status. **A 4xx/5xx is returned, not thrown** |
| `headers` (response) | object, lower-cased names |
| `body` (response) | object for JSON, string for text, a download handle for a file |

Await every call. A run allows 4.

## Rules

1. **Check failure yourself, and return the failed result.**

   | vendor | failed when |
   |---|---|
   | REST status codes | `res.status >= 400` |
   | flag on HTTP 200 (Slack) | `res.body?.ok !== true` |
   | error object (Graph) | `res.body?.error` |

   On failure, `return res;` before any reshaping. The caller then gets the vendor's status and body.
   When the vendor's status is 200, set a status and `ok` first: `res.status = 400; res.ok = false; return res;`.
   Never `throw` for a vendor failure: it becomes a proxy 422 with the status lost and the message cut at 4 KiB.
   An invalid or missing input, and a connection without the token the activity needs, are returned too: `{ ok: false, status: 400, headers: { 'content-type': 'application/json' }, body: { message } }`, with `message` as `<problem>. <fix>.` naming the field and the values it accepts (no vendor code, no `providerMessage`), or `This connection has no <kind> token, so it cannot <action>. Create the connection again with <Kind> scopes, or <alternative>.` Never send `Bearer undefined`. Throw only for a real script bug.
   To answer the v3 shape instead, return `{ ok: false, status, headers: { 'content-type': 'application/json', ...(retry ? { 'retry-after': String(retry) } : {}) }, body: { message, providerMessage: JSON.stringify(res.body) } }`:
   - **Status.** A failure inside a 2xx body (Slack's `200 { ok: false }`) is answered as v3 did, `400`. Any non-2xx keeps the vendor's own status (`429`, `5xx`, `403`) and copies `Retry-After` when it is there, so a caller's retry logic still sees a 429 as a 429. If the body may be file bytes (a download), leave `providerMessage` out.
   - **`message` is specific and says how to fix it.** When the vendor's own message already says what went wrong and what to do (Microsoft Graph `error.message`, Salesforce `[{ message, errorCode }]`, Jira `errorMessages`), use it and keep the vendor's code in brackets, `(<code>)`. Write your own `<problem> (<vendor code>). <fix>.` only when the vendor sends a bare code (Slack's `error`) or text that is unclear or wrong for the activity, then append any human text it sends as ` <Vendor> said: …`. For example `Slack could not find a user with the email address 'x@y' (users_not_found). Check the email address.`
   - Name the object the activity works on (user, channel, user group, file, message), never another. A user lookup does not talk about a channel.
   - For a bare-code vendor, map the documented codes for the methods the script calls, plus the global ones: token invalid, revoked or expired means re-authenticate the connection; missing scope names the scope the vendor's body gives; rate limited says to wait for `retry-after`; vendor internal or unavailable says to try again. Unknown code: `<Vendor> returned an error (<code>).` No code: `<Vendor> did not answer as expected when asked to <action> (HTTP <status>).`
   - Never put a raw JSON body in `message`; it goes in `providerMessage`.
   - A script cannot `import`, so copy a small helper (a table of `[codes, problem, fix]` rows and one function) into each script. Keep the table to the codes its calls can return that need a fix sentence. For a bare-code vendor such as Slack:
     ```javascript
     const rows = [   // [codes, problem, fix]
       [['users_not_found'], 'Slack could not find a user with that email address', 'Check the email address'],
       [['token_revoked', 'token_expired'], 'The Slack token for this connection is no longer valid', 'Re-authenticate the connection'],
       [['ratelimited'], 'Slack is rate limiting this connection', 'Wait {retry} and try again'],
     ];
     const failure = (res, doing) => {
       const code = typeof res.body?.error === 'string' ? res.body.error : '';
       const retry = res.headers?.['retry-after'];
       const fill = (s) => s.replace('{retry}', retry ? `${retry} seconds` : 'a moment');
       const row = rows.find(([codes]) => codes.includes(code));
       const said = Array.isArray(res.body?.response_metadata?.messages) ? ` Slack said: ${res.body.response_metadata.messages.join(' ')}` : '';
       const message = !code ? `Slack did not answer as expected when asked to ${doing} (HTTP ${res.status}).`
         : row ? `${fill(row[1])} (${code}). ${fill(row[2])}.${said}` : `Slack returned an error (${code}).${said}`;
       return {
         ok: false,
         status: res.ok ? 400 : res.status || 502,   // 2xx { ok: false } → 400; a 429 or 5xx keeps its own
         headers: { 'content-type': 'application/json', ...(retry ? { 'retry-after': String(retry) } : {}) },
         body: { message, providerMessage: JSON.stringify(res.body ?? null) },
       };
     };
     // in execute: if (res.body?.ok !== true) return failure(res, 'look up the user');
     ```
2. **Send only the headers a call needs, and keep the request when you fix an answer.** A vendor call sends a token override (`{ Authorization: 'Bearer ' + token }` behind the missing-token 400 guard), a body's `content-type` or a vendor-specific header, never `context.request?.headers`: the proxy injects the connection's credential, and the inbound headers are the caller's. If a call really needs one inbound header (a locale), copy that one by name. A failure answer, `ok`, a content type or fresh answer headers change the answer only: keep the method, url, query, body and headers as they were. **One concern per change.** When a change set mixes unrelated edits, build each version from the **original** script, never from another edited copy, and diff it against the original to confirm only the intended lines moved.
3. **Return the `intsvc.http` result untouched, or build a fresh answer.** An untouched result keeps the vendor's status, headers and `ok`. To reshape, build `{ ok: true, status: 200, headers, body }` with fresh headers (rule 5); do not change `result.body` and return `result`, since its `content-length` and `content-encoding` describe the vendor's bytes.
4. **Every answer carries a boolean `ok`.**

   | the script returns | `ok` |
   |---|---|
   | the `intsvc.http` result, untouched | already set |
   | an object it builds | set it: `ok: true` |
   | a failure it reports on purpose | `ok: false` |

   This is the answer's `ok`, not a field of the vendor's body. It must follow the vendor's real outcome: an untouched result carries `ok: true` for any 2xx, so for a vendor that fails with a 2xx (Slack's `{ok:false}` on 200) set `res.ok = false` as in rule 1, never leave it true. A success with warnings stays `ok: true`.
5. **An answer you build needs a `content-type`, and only fresh headers.** Without one, an object or array body reaches the caller as a JSON string. Copy the vendor's, falling back to JSON, in a plain `headers` object keyed by the lower-cased name:
   ```javascript
   return { ok: true, status: 200, headers: { 'content-type': res.headers?.['content-type'] ?? 'application/json' }, body: records };
   ```
   Use `application/json` when you build JSON from a non-JSON response or make no vendor call. Add paging headers (`intsvc.setPaginationHeaders`) or `retry-after` as needed, nothing else: never copy `content-encoding` (the body is then sent as base64) or `content-length` (a stale length is a manual check: no rule sees it).
6. **A path value is a query input.** `id` arrives in `context.request.query`. Send it the way the vendor accepts it:

   | vendor takes | send |
   |---|---|
   | `/contacts/{id}` | in `url`: `` `/contacts/${encodeURIComponent(id)}` `` |
   | `/contacts.info?id=…` | in `query`: `{ id }` |
7. **Map names in the script.** Read our names, send the vendor's.

**What `validate` checks, and when.** The CACHE and ANS rules are not in the current CLI yet; they arrive in the first CLI release that includes the rule engine with these rules. There, CACHE-009 and CACHE-010 (`ok` on every answer) run on any `validate`. The ANS rules run only with `--checks rules`, which preview builds offer (the default is `legacy`), and check only this: ANS-001, a built answer whose object or array body has no `content-type`, or whose literal headers set `content-encoding`; ANS-002, a `throw` or `Promise.reject` that no `try … catch` encloses. Until then, and for what the rules do not cover, check by hand:
- every answer carries a boolean `ok` that follows the vendor's real outcome, a failure inside a 2xx body included;
- a failure has the right status: 400 for a failure inside a 2xx body or a bad input, the vendor's own (and `Retry-After`) for a non-2xx;
- no throw for a vendor failure or an invalid input;
- a built answer sets `content-type` and only fresh headers: no stale `content-length` or `content-encoding` from the vendor;
- `cache-control: s-maxage` only on reads (GET, HEAD, OPTIONS, a POST with `read: true`);
- a script whose answer is cached never reads `context.request.headers`.

## Patterns

**By id** — `id` arrives in the query; the vendor takes it in the path
```javascript
async function execute(context) {
  const { id, ...query } = context.request?.query ?? {};
  const res = await intsvc.http({ method: 'GET', url: `/v1/contacts/${encodeURIComponent(id)}`, query });
  return res;
}
```

**Create**
```javascript
async function execute(context) {
  const res = await intsvc.http({ method: 'POST', url: '/v1/contacts', body: context.request?.body });
  return res;
}
```

**List — one page per call, records array as the body**
```javascript
async function execute(context) {
  const { pageSize: asked, nextPage, ...filters } = context.request?.query ?? {};
  const page = intsvc.decodePageToken(nextPage) ?? {};
  const pageSize = Number(page.pageSize ?? asked ?? 100);

  const res = await intsvc.http({
    method: 'GET',
    url: '/v1/contacts',
    query: { ...filters, limit: pageSize, cursor: page.next },
  });
  if (res.status >= 400) return res;

  const next = res.body.next_cursor || '';
  const result = {
    ok: true,
    status: 200,
    headers: { 'content-type': res.headers?.['content-type'] ?? 'application/json' },
    body: res.body.items ?? [],
  };
  intsvc.setPaginationHeaders(result, { current: page.next, next, pageSize, hasMore: next !== '' });
  return result;
}
```
- The caller sends `pageSize` on the first call and `nextPage` after. Both arrive in the query.
- The two helpers only carry the position in and out; the script makes one vendor call per page. Never loop over pages.
- No paging on the vendor side: unwrap the array and return, without the two helpers.
- A lookup script is this same list script ([Lookups](#lookups)).

**Upload** — the parameter is `type: multipart`, `dataType: file`
```javascript
async function execute(context) {
  const file = context.attachments?.file;
  return await intsvc.http({ method: 'POST', url: '/v1/files', body: file });
}
```
- You get the file's details, never its bytes.
- Use each file once, in the order sent, and use all of them.
- Do not set `content-length` or `transfer-encoding`.

**Download**
```javascript
async function execute(context) {
  const { id } = context.request?.query ?? {};
  return await intsvc.http({ method: 'GET', url: `/v1/files/${encodeURIComponent(id)}/content` });
}
```
- Create the method with `--response-type file` ([v4-flow.md](v4-flow.md) Rule 8), or the output is not a file.
- A file response gives `body` as a handle: `{ size, contentType }`. Return the result unchanged.
- To send it on, pass `res.body` as the `body` of the next call. Once only.

## Limits per run

| limit | value |
|---|---|
| `intsvc.http` calls | 4 |
| wall clock | 120 s |
| memory | 64 MiB |
| one request you send | 1 MiB |
| script file | 512 KiB |
| upload | 100 MiB per file, 4 files |

## Not available

`fetch`, `setTimeout`, `require`, `import`, `console`, `Buffer`, `btoa`/`atob`, `TextEncoder`, `context.connectionConfiguration`.
Standard JavaScript is: `JSON`, `Map`, `Set`, `Promise`, `async`/`await`, `encodeURIComponent`.

## See also
- [v4-flow.md](v4-flow.md) — where scripts fit in the community route
