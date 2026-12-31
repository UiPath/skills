# Scripts Reference (community route)

A script is one JavaScript file that makes the vendor call for a method or a lookup.
It replaces hooks on the community route. You write it; the CLI only links it.
The runtime does not cache script results or vendor reads for custom connectors or inline scripts.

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
- A lookup whose choices come from the connection, not the vendor, makes no vendor call. Read them with `intsvc.connectionConfig.get` and return `{ ok: true, status: 200, headers: { 'content-type': 'application/json' }, body: records }`. A key the connection does not have gives `undefined` and an empty one reads `""`, so the check is `if (!cfg.get(k))`. For example, Slack keeps its bot and user tokens in the connection (`oauth.bot.token`, `oauth.user.token`), so a token picker lists the ones that are set and calls nothing.

### Dependent lookup

A lookup can use other fields of the activity. Add `query` or `body` maps to the `reference` in `app/element/v4/objects/<obj>/metadata.json`. A `{field}` in a string value is replaced with that field's current value. Airtable's `tableId` lists the tables of the base chosen in `baseId`:

```json
"reference": {
  "scriptRef": "listTables",
  "query": { "baseId": "{baseId}" },
  "lookupValue": "value",
  "lookupNames": ["name"]
}
```

The script reads the filled values from `context.request.query` and `context.request.body`. Values are strings.

```javascript
const q = context.request?.query ?? {};
const base = q.baseId;
```

- Use `query` by default, for selectors such as a parent id; the script also gets its paging, search and cursor params there. Use `body` for a payload the script forwards to the vendor as the request body (a SOQL statement, a filter object), as V4 object actions already read `context.request.body`.
- There is no `headers` map. The script sets the vendor's headers and the connection supplies the auth. `validate` rejects `headers` on a V4 lookup reference.
- Both maps reach the script in the JSON envelope of `POST /v4/execute`. Neither goes into a URL, and the script picks the vendor method (it can POST).
- A `{token}` is filled only when it names an input field of the activity (the field id, sanitized like a path token). Any other brace group is sent as written: an Airtable formula `{Status} = 'Active'`, `{}`, JSON.
- Values are inserted exactly as typed.
- Every field a placeholder reads becomes a parent. The dropdown makes no request until each parent has a value, clears when one changes, and caches its results per value.
- Pair it with a show rule or `--depends-on <parent>`, so the field is hidden until the parent has a value.
- Only for a lookup with a `scriptRef`. A V1 lookup keeps `{token}` in `reference.path`.
- Set the maps with `field create` or `param create` and `--reference-query` or `--reference-body` (a JSON object of strings), or in `--reference` or the `--fields-file` entry. `validate` rejects a map whose values are not strings. The flags are refused on a legacy (non-V4) connector.

## What is in scope

Use only what is listed here. Nothing else is available.

**`context` — the inbound call (read-only)**

| var | holds |
|---|---|
| `context.request.query` | parameters declared `type: query`. Values are strings |
| `context.request.body` | request fields, as the decoded JSON body |
| `context.request.headers` | inbound headers, lower-cased names. Credentials are removed. They are the caller's: never forward them to the vendor wholesale |
| `context.attachments` | uploaded files, by parameter name: `{ name, size, contentType, filename }`. `{}` when none. `filename` is the file's own name and is often missing: fall back to an input or to `name` |

**`intsvc` — what a script can call**

| call | use |
|---|---|
| `intsvc.http({ method, url, query?, headers?, body?, form? })` | one vendor call, credential injected. Returns `{ ok, status, headers, body }` |
| `intsvc.connectionConfig.get(key)` | a connection setting. A non-secret key (`base.url`) gives its value; a secret key gives an opaque reference you can send in a call but not read; a key the connection does not have gives `undefined`. Throws only for a key Connection Service owns, or when the proxy could not load the connection's details (`unavailable`). Costs no call |
| `intsvc.url.path(...segments)` | the vendor path made of these segments, each encoded: `path('contacts', 'a/b')` is `/contacts/a%2Fb`. `undefined` when a segment is missing, `.`, `..`, or not text or a number. An empty segment is **kept**, so check for it first (rule 6). Costs no call |
| `intsvc.decodePageToken(text)` | reads the `nextPage` token → `{ next, pageSize }`, or `null` |
| `intsvc.setPaginationHeaders(result, { current, next, pageSize, hasMore })` | writes the paging headers onto `result` |

## `intsvc.http`

| field | rule |
|---|---|
| `url` | relative → resolved under the connection's base URL. Use the vendor's own path |
| `query` | `{ k: v }`. Never hand-encode it into `url` |
| `body` | object → JSON, string → text, an attachment → that file |
| `form` | a `multipart/form-data` body, used instead of `body`: an array of parts. Each part has a `name` and exactly one of `text` (string), `json` (any JSON value) or `attachment` (a `context.attachments` value). One `attachment` per form. Never set `content-type` with it |
| `headers` | optional. Add a header the proxy does not already send, or override one (the connection's credential is injected): a token override `{ Authorization: 'Bearer ' + userToken }` to act as the user, a body's `content-type`, a vendor version header. Never `context.request?.headers`. On an upload, set a `content-type` only when the vendor needs one the file did not come with (`text/csv`), and never with `form` |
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
   When the vendor's status is 200, set a status and `ok` first: `res.status = 400; res.ok = false; return res;`. That relays the vendor's raw body; to answer with a `message` instead, use the full form below.
   Never `throw` for a vendor failure: it becomes a proxy 422 with the status lost and the message cut at 4 KiB.
   An invalid or missing input, and a connection without the token the activity needs, are returned too: `{ ok: false, status: 400, headers: { 'content-type': 'application/json' }, body: { message } }`, with `message` as `<problem>. <fix>.` naming the field and the values it accepts (no vendor code, no `providerMessage`), or `This connection has no <kind> token, so it cannot <action>. Create the connection again with <Kind> scopes, or send as <other kind>.` Never send `Bearer undefined`. Throw only for a real script bug.
   To answer a vendor failure with a message, return `{ ok: false, status, headers: { 'content-type': 'application/json', ...(retry ? { 'retry-after': String(retry) } : {}) }, body: { message, providerMessage: JSON.stringify(res.body) } }`:
   - **Status.** A failure inside a 2xx body (Slack's `200 { ok: false }`) is answered `400`. Any non-2xx keeps the vendor's own status (`429`, `5xx`, `403`) and copies `Retry-After` when it is there, so a caller's retry logic still sees a 429 as a 429. If the body may be file bytes (a download), leave `providerMessage` out.
   - **`message` is specific and says how to fix it.** When the vendor's own message already says what went wrong and what to do (Microsoft Graph `error.message`, Salesforce `[{ message, errorCode }]`, Jira `errorMessages`), use it and keep the vendor's code in brackets, `(<code>)`. Write your own `<problem> (<vendor code>). <fix>.` only when the vendor sends a bare code (Slack's `error`) or text that is unclear or wrong for the activity, then append any human text it sends as ` Details: …`, to every message. For example `Slack could not find a user with the email address 'x@y' (users_not_found). Check the email address.`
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
       const detail = Array.isArray(res.body?.response_metadata?.messages) ? ` Details: ${res.body.response_metadata.messages.join(' ')}` : '';
       const message = (!code ? `Slack did not answer as expected when asked to ${doing} (HTTP ${res.status}).`
         : row ? `${fill(row[1])} (${code}). ${fill(row[2])}.` : `Slack returned an error (${code}).`) + detail;
       return {
         ok: false,
         status: res.ok ? 400 : res.status || 502,   // 2xx { ok: false } → 400; a 429 or 5xx keeps its own
         headers: { 'content-type': 'application/json', ...(retry ? { 'retry-after': String(retry) } : {}) },
         body: { message, providerMessage: JSON.stringify(res.body ?? null) },
       };
     };
     // in execute: if (res.body?.ok !== true) return failure(res, 'look up the user');
     ```
2. **Set only the headers a call overrides, and keep the request when you fix an answer.** A vendor call sets only the headers it overrides; the proxy sends the rest, including the connection's credential. Override with a token (`{ Authorization: 'Bearer ' + token }` behind the missing-token 400 guard) to act as the user, a body's `content-type` or a vendor-specific header, never `context.request?.headers`: the inbound headers are the caller's. If a call really needs one inbound header (a locale), copy that one by name. A failure answer, `ok`, a content type or fresh answer headers change the answer only: keep the method, url, query, body and headers as they were.
3. **Return the `intsvc.http` result untouched, or build a fresh answer.** An untouched result keeps the vendor's status, headers and `ok`. To reshape, build `{ ok: true, status: 200, headers, body }` with fresh headers (rule 5); do not change `result.body` and return `result`, since its `content-length` and `content-encoding` describe the vendor's bytes.
4. **Every answer carries a boolean `ok`.**

   | the script returns | `ok` |
   |---|---|
   | the `intsvc.http` result, untouched | already set |
   | an object it builds | set it: `ok: true` |
   | a failure it reports on purpose | `ok: false` |

   This is the answer's `ok`, not a field of the vendor's body. It must follow the vendor's real outcome: an untouched result carries `ok: true` for any 2xx, so for a vendor that fails with a 2xx (Slack's `{ok:false}` on 200) set `res.ok = false` as in rule 1, never leave it true. `ok` never reaches the caller, and nothing in the runtime reads it yet. Keep it true to the vendor's outcome anyway: it is the one field of the answer that says whether the run succeeded, which the HTTP status alone can't when a vendor fails inside a 200. A success with warnings stays `ok: true`.
5. **An answer you build needs a `content-type`, and only fresh headers.** Without one, an object or array body reaches the caller as a JSON string. Copy the vendor's, falling back to JSON, in a plain `headers` object keyed by the lower-cased name:
   ```javascript
   return { ok: true, status: 200, headers: { 'content-type': res.headers?.['content-type'] ?? 'application/json' }, body: records };
   ```
   Use `application/json` when you build JSON from a non-JSON response or make no vendor call. Add paging headers (`intsvc.setPaginationHeaders`) or `retry-after` as needed, nothing else: never copy `content-encoding` (the body is then sent as base64) or `content-length` (a stale length is a manual check: no rule sees it).
6. **A path value is a query input, under the name the method declares.** There is no `context.request.path`: a path value reaches the script only in `query`. Never assume `query.id`. `activity create` makes every `{placeholder}` in the method's own path, plus the by-id item token, a query input under that placeholder's name:
   - The method's path is its `--method-vendor-path` when one is given, else `--vendor-path`. For GETBYID, a `--vendor-path` that does not end in a `{placeholder}` gets `/{<primary key>}` appended.
   - The primary key is `--primary-key`, else the field marked `primaryKey: true` in `--fields-file`, else the key an earlier `activity create` stored, else `id`.
   - A read that takes no id (a singleton such as `/key`) is a `GET` method, not `GETBYID`: `GETBYID` would add a required id input.
   - A by-id method also takes the item token (the trailing `{placeholder}` of `--vendor-path`, else the primary key), even when `--method-vendor-path` names no placeholder or a different one.

   | `activity create` flags | GETBYID inputs |
   |---|---|
   | `--vendor-path '/v1/voices/{voice_id}'` | `query.voice_id` |
   | `--vendor-path /v1/contacts --primary-key contactId` | `query.contactId` |
   | `--vendor-path /v1/contacts`, no `--primary-key`, a `--fields-file` field `contact_id` with `primaryKey: true` | `query.contact_id` |
   | `--vendor-path /v1/contacts`, no `--primary-key` and no `primaryKey` field | `query.id` |
   | `--vendor-path /v1/voices --primary-key id --method-vendor-path 'GETBYID=/v1/voices/{voice_id}'` | `query.voice_id` and `query.id` |
   | `--vendor-path /v1/things --primary-key tid --method-vendor-path 'GETBYID=/v1/things.info'` | `query.tid` |
   | `--vendor-path '/orgs/{orgId}/contacts' --primary-key cid` | `query.orgId` and `query.cid` |

   The table shows the rule; `activity param list` is the authority. Read the declared names before writing the script, and after any re-run of `activity create` that changes the path or the primary key:
   ```bash
   uip is connectors builder activity param list --resource '<NAME>' --method GETBYID --output json
   ```
   A name the method does not declare is `undefined` in the script, so the script cannot build the path. **Build every path that holds a value with `intsvc.url.path`**, never by hand with a template or `encodeURIComponent`. **The script must fail when a path value is empty**: answer a 400 (rule 1) that names the input, before the vendor call, when the value is missing, blank, `.` or `..`. Nothing else catches an empty one: `intsvc.url.path` keeps it, `validate` does not report it, and the vendor often accepts the shorter path:

   | the call, with an empty id | what the vendor can do |
   |---|---|
   | `GET /contacts/` | list every contact, with a 200 that looks like success |
   | `DELETE /contacts/` | delete more than one contact, or all of them |
   | `PATCH`, `PUT` or `POST /contacts/` | change many contacts, or create a new one |
   | `GET /orgs//contacts` | answer from another endpoint |

   - `intsvc.url.path` refuses a missing value, `.` and `..` (it gives `undefined`), but keeps an empty one. Check for a blank value yourself, before you call it.
   - Check every value in the path, wherever it comes from: the caller, a connection setting (`intsvc.connectionConfig.get` gives `""` for an empty one), or an id read from an earlier answer.
   - Do not put a secret setting in a path: the script gets a reference, so it cannot see that the real value is empty.
   - Do not skip the call and answer success, and do not fall back to the list.
   - When leaving the value out is a documented choice (no folder means the root), write that path out in its own branch. Blank text is still a 400.

   Then send it the way the vendor accepts it (`<ID_PARAM>` is the declared name):

   | vendor takes | send |
   |---|---|
   | `/contacts/{id}` | in `url`: `intsvc.url.path('contacts', query.<ID_PARAM>)`, with the checks of "By id" below |
   | `/contacts.info?id=…` | in `query`: `{ id: query.<ID_PARAM> }` |
7. **Map names in the script.** Read our names, send the vendor's.
8. **A URL the caller supplies on a second host needs that host declared, and checked.** The proxy confines a script to the connection's origin plus `runtimeMetadata.allowedHosts` in `element.json`, and every allowed host receives the connection's credential. When a script calls an absolute URL the caller supplies (v3 did this with `request_vendor_path: <absolute url>` in a pre-hook; Slack's `response_url` is on `hooks.slack.com`), declare that host in `allowedHosts` and check the URL is `https://<that host>/…` before calling it, answering a 400 otherwise: `/^https:\/\/hooks\.slack\.com\//.test(response_url)`. Do not use `includes` or `endsWith`: `https://evil.com/?hooks.slack.com` and `https://evil.com/hooks.slack.com` pass them.

   Declare the host with `state patch`. It replaces `allowedHosts` only (the block's other keys are kept): query first, then send every host.
   ```bash
   uip is connectors builder state query element.json/runtimeMetadata --output json
   uip is connectors builder state patch element.json/runtimeMetadata \
     --value '{"allowedHosts":{"mode":"declared","urls":["<HOST_ORIGIN>"]}}'
   ```
   Each entry is an `https` origin (`https://files.slack.com`): no path, query or wildcard. `mode` is always `declared`.

**What `validate` checks.** Run `validate --checks rules`: it checks that each script is one the engine can run, and the ANS script rules (all warnings): ANS-001, a built answer whose object or array body has no `content-type`, or whose literal headers set `content-encoding`; ANS-002, a `throw` or `Promise.reject` that no `try … catch` encloses; ANS-003, a vendor call that sends `context.request?.headers`, directly, spread or through a helper; ANS-004, a built failure that is not in the failure shape. For what the rules do not cover, check by hand:
- every answer carries a boolean `ok` that follows the vendor's real outcome, a failure inside a 2xx body included;
- a failure has the right status: 400 for a failure inside a 2xx body or a bad input, the vendor's own (and `Retry-After`) for a non-2xx;
- no throw for a vendor failure or an invalid input;
- a vendor URL path that holds a value is built with `intsvc.url.path`, and a missing or blank one, `.` or `..` is answered with a 400 before the vendor call, so no call can list, change or delete every record (rule 6);
- a built answer sets `content-type` and only fresh headers: no stale `content-length` or `content-encoding` from the vendor.

## Patterns

**By id** — the value arrives in the query under the declared name (rule 6); the vendor takes it in the path
```javascript
async function execute(context) {
  const ID_PARAM = 'contactId';   // the name `activity param list --method GETBYID` shows. Not always `id`
  const { [ID_PARAM]: value, ...query } = context.request?.query ?? {};
  const isBlank = typeof value === 'string' && value.trim() === '';
  const url = isBlank ? undefined : intsvc.url.path('v1', 'contacts', value);
  if (!url) {
    return {
      ok: false,
      status: 400,
      headers: { 'content-type': 'application/json' },
      body: { message: `${ID_PARAM} is missing or not valid. Pass the id of the contact to read.` },
    };
  }
  const res = await intsvc.http({ method: 'GET', url, query });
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

**Upload** — the parameter is `type: multipart`, `dataType: file` ([v4-flow.md](v4-flow.md) Rule 9)

The file is `context.attachments.<parameter name>`. The method's request fields arrive next to it in `context.request.body`. Send the file the way the vendor takes it:

| vendor takes | send |
|---|---|
| the file as the whole body (`PUT` of raw bytes, a CSV) | `body: file` |
| a form with the file and other fields | `form: [...]` |

```javascript
// The file is the whole body.
async function execute(context) {
  const file = context.attachments?.file;
  if (!file) {
    return { ok: false, status: 400, headers: { 'content-type': 'application/json' },
      body: { message: 'No file was sent. Send the file in the "file" input.' } };
  }
  return await intsvc.http({ method: 'POST', url: '/v1/files', body: file });
}
```
```javascript
// The file is one part of a form, next to the other inputs.
async function execute(context) {
  const file = context.attachments?.file;
  if (!file) { /* the same 400 as above */ }
  const input = context.request?.body ?? {};
  return await intsvc.http({
    method: 'POST',
    url: '/v1/files',
    form: [
      { name: 'metadata', json: { ...input, title: input.title || file.filename || file.name } },
      { name: 'content', attachment: file },
    ],
  });
}
```
- Name the form parts as the vendor's API names them.
- You get the file's details, never its bytes.
- Use each file once, in the order sent, and use all of them.
- Do not set `content-length` or `transfer-encoding`. With `form`, do not set `content-type` either.
- A vendor that needs a call before the file (create a job, then send the rows) makes both calls in the one script.

**Download**
```javascript
async function execute(context) {
  const { id } = context.request?.query ?? {};   // `id`: this method's declared name (rule 6)
  const isBlank = typeof id === 'string' && id.trim() === '';
  const url = isBlank ? undefined : intsvc.url.path('v1', 'files', id, 'content');
  if (!url) {
    return {
      ok: false,
      status: 400,
      headers: { 'content-type': 'application/json' },
      body: { message: 'id is missing or not valid. Pass the id of the file to download.' },
    };
  }
  return await intsvc.http({ method: 'GET', url });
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
| upload | 100 MiB per file, 4 files, one file per form |

## Not available

`fetch`, `setTimeout`, `require`, `import`, `console`, `Buffer`, `btoa`/`atob`, `TextEncoder`, `context.connectionConfiguration`.
Standard JavaScript is: `JSON`, `Map`, `Set`, `Promise`, `async`/`await`, `encodeURIComponent`.

## See also
- [v4-flow.md](v4-flow.md) — where scripts fit in the community route
- [auth-script.md](auth-script.md) — the auth script (`auth.js`), which has its own shape and `intsvc.auth`
