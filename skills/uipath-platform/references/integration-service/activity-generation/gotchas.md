# Common gotchas (all connectors)
- **Use the vendor's own path from its docs** as `url` — never the v3 object name
  (`usergroups_users_list_GET`) or the `httpRequest` passthrough. Both are IS
  identifiers, not vendor routes, and the vendor rejects them (Slack answers
  `unknown_method`). The exact form is the vendor's own: Slack is dotted
  (`/usergroups.users.list`), Jira is REST-pathed (`/rest/api/3/search`).
- **Pass query values in `query`, never hand-built into `url`.** The runtime
  encodes them correctly; hand-encoding does not. Measured on Jira: a JQL string
  with spaces (`project = ENGCE AND sprint in openSprints()`) is rejected when the
  spaces arrive as `+` — what `URLSearchParams` produces — because Jira's parser
  treats `+` as reserved. `%20` is required, and `query` produces it.
- **A vendor call sets only the headers it overrides, never `context.request?.headers`.**
  The proxy sends the rest, including the connection's credential. Override with a token
  (`{ Authorization }` from `intsvc.connectionConfig.get`, with the missing-token 400
  guard) to act as the user, a body's `content-type`, or a vendor-specific header. Copy one
  inbound header by name only when the vendor really needs it (a locale). Fixing an answer
  never changes the request. Keep one concern per change: build each version from the
  original script and diff it against the original.
- **A URL the caller supplies on a second host needs that host declared, and checked.** The proxy
  confines a script to the connection's origin plus the `runtimeMetadata.allowedHosts` in the
  connector's `element.json`, and every allowed host receives the connection's credential. So when a
  script calls an absolute URL the caller supplies (v3 did this with `request_vendor_path: <absolute
  url>` in a pre-hook; Slack's `response_url` is on `hooks.slack.com`), declare that host in
  `allowedHosts` and check the URL is `https://<that host>/…` before calling it, answering a 400
  otherwise: `/^https:\/\/hooks\.slack\.com\//.test(response_url)`. Do not use `includes` or
  `endsWith`: `https://evil.com/?hooks.slack.com` and `https://evil.com/hooks.slack.com` pass them.
- **A relative `url` resolves UNDER the connection's `base.url`, its path
  included.** With Slack's `https://slack.com/api`, `/users.list` hits
  `https://slack.com/api/users.list` — never repeat the base's own path in `url`.
- **Vendor errors do NOT throw — check them, with the RIGHT check, and RETURN the failure.**
  `intsvc.http` returns the vendor's status verbatim, so a 404 is
  `resp.status === 404` and nothing is raised; an unguarded script treats failure
  as success. But the guard is **vendor-specific**, and the wrong one fails in
  both directions:
  - `resp.status >= 400` — REST-conventional (Jira, most APIs). Misses a
    Slack-family `{ ok: false }` returned with HTTP 200.
  - `resp?.body?.ok !== true` — Slack-family. Fails **every successful call** against
    any API that has no `ok` field, which is most of them.
  - `resp?.body?.error` — Graph-style error objects.

  Take the convention from the vendor's docs, not from an example written for a
  different vendor. Checking both status and payload is always safe. When the check
  fires, return the failed result with `ok: false`, as the caller saw it in v3: `status = 400`
  for a vendor that failed inside a 2xx body, the vendor's own status for any non-2xx (`429`,
  `5xx`, `403`), with `Retry-After` copied when present so a 429 still reads as a 429.
  Do not `throw` for a vendor failure: it becomes `script_runtime` (422) with the
  status lost. An invalid or missing input, and a connection without the token the activity
  needs, are returned the same way, as a 400 whose `message` names the field and its accepted
  values, or the missing token ([runtime.md](runtime.md#an-invalid-input-or-a-missing-token-is-returned)).
  Throw only for a real script bug.
- **A vendor failure's `message` says what failed for THIS activity and how to fix it.** Name
  the object the activity works on (a user lookup never talks about a channel). Use the
  vendor's own message when it already says that (Graph `error.message`, Salesforce
  `message`, Jira `errorMessages`), with its code in brackets `(<code>)`. Write your own
  `<problem> (<vendor code>). <fix>.` only for a bare code (Slack) or unclear text, mapped from
  the vendor's documented codes for the methods the script calls plus the global ones (auth,
  missing scope, rate limit, vendor down).
  An unknown code reads `<Vendor> returned an error (<code>).`; no code, `<Vendor> did not
  answer as expected when asked to <action> (HTTP <status>).`. The raw body goes in
  `providerMessage`, never in `message`. A script cannot import, so keep the table small and
  per script, with only the codes that need a fix sentence ([runtime.md](runtime.md#a-vendor-failures-message-says-what-failed-for-the-activity)).
- **Replace vs append**: confirm in step 2. If the write replaces,
  read-merge-write — both halves inside the one action (step 4), never a
  separate "read" action stitched together afterwards.
- **List envelopes**: `resp.body` is the vendor's own envelope, verbatim —
  `{ ok, users: [] }`, or a bare array. **There is no `{ items }` wrapping** —
  that was the old aliased-route behaviour and this path does not have it, so
  `resp.items` is always `undefined`. A list action unwraps the vendor's
  envelope INSIDE `execute()` and returns the **relevant records array** — you
  filter that array yourself. Pagination is NOT concatenated
  into that array: one invocation is one page. `intsvc.decodePageToken` and
  `intsvc.setPaginationHeaders` carry the caller's position in and out, but never
  fetch the next page (step 3). Inside a main action,
  operation-internal reads (e.g. the read half of read-merge-write) unwrap
  `resp.body` the same way, and the main action returns the final `intsvc.http`
  result untouched.
- **Why IS metadata is NOT the authoring source** (the concrete reason behind the
  step-2 hard rule): `resources describe` lists request fields with dotted names
  (e.g. `message.toRecipients`) that are just *display* keys. Vendors like MS
  Graph / Outlook `send-mail` reject those flat keys and require the nested object
  (`{ message: { toRecipients, body: { content, contentType } } }`) — which is
  exactly what the vendor's public API/OpenAPI spec shows. Build from the vendor
  spec; if a write 400s with "missing parameter: X", the vendor-nested shape is
  the fix, and the step-2 probe confirms it. (Lookup *detection* — step 3 — is
  the one sanctioned authoring-time metadata use: which fields are IDs, and
  which resource resolves them.)
- **Match the verb to the operation**: a "send"/"create" object is a POST, not
  an update. The script's `method` is carried through verbatim, so the
  verb you write is the verb the vendor gets — a POST-only op like `send-mail`
  fails under the wrong one.
- **Budgets apply per run**: **4** brokered `intsvc.http`
  calls, 10 MiB total egress, 1 MiB request body, 1 s CPU, 64 MiB memory, 30 s
  wall clock. Exceeding calls/egress is `script_quota` (429); the deadline is
  `script_deadline` (504). A list action costs ONE of those calls because it
  returns one page (step 3); a script that walks the cursor itself is what makes
  the budget a problem.
- **No Node globals in the sandbox**: `Buffer`, `btoa`/`atob`,
  `TextEncoder`/`TextDecoder` are absent (`JSON` and `Uint8Array` are present).
  Anything needing base64 cannot be written in a script.
- **Every answer carries a boolean `ok`, and it follows the vendor's outcome, not the HTTP
  status.** An untouched `intsvc.http` result has `ok: true` for any 2xx, including Slack's
  `200 { ok: false }`. A vendor that reports an error in a 2xx body (Slack `ok`, GraphQL
  `errors`, a `success` flag) must return the failure. `res.status = 400; res.ok = false; return res;` relays the vendor's
  raw body; the `{ message, providerMessage }` form is in
  [runtime.md](runtime.md#a-vendor-that-fails-with-a-2xx).
  An answer you build sets `ok` from the same check.
  A `warning` alongside `ok: true` stays a success
  ([runtime.md](runtime.md#the-answer-carries-ok)).
- **An answer you build has no content type unless you set one.** Its object or array
  body then reaches the caller as a JSON string. Copy the vendor's `content-type` onto it,
  never `content-encoding` or `content-length` ([runtime.md](runtime.md#a-built-answer-carries-the-vendors-content-type)).
- **Do not count on `validate` yet.** The CACHE and ANS rules are not in the current CLI; they arrive in the first CLI release that includes the rule engine with these rules, and the ANS rules then need `--checks rules` (preview builds). ANS-001 covers only a missing `content-type` or a literal `content-encoding` on a built answer, ANS-002 only a `throw` or `Promise.reject` that no `try … catch` encloses, ANS-003 (warn): a vendor call that sends `context.request?.headers`, directly, spread or through a helper. Check the rest by hand ([runtime.md](runtime.md#what-validate-checks-and-when)): `ok` on every answer, body-level failures included; failure statuses; no throws for vendor or input failures; `content-type` and fresh headers on a built answer; `s-maxage` only on reads; no request-header reads in a result-cached script.
