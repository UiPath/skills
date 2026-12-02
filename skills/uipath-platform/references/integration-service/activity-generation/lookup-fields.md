# Lookup fields — the headless equivalent of a design-time lookup


**What lookup fields are.** In Integration Service, activities configured in
Studio resolve human-friendly values into vendor IDs at *design time*:
connector metadata declares that a field like `channel` is populated from
another resource on the same connector (the conversations list), the designer
picks a name from a dropdown through the live connection, and the workflow
stores the underlying ID. At runtime the activity receives the ID directly and
never resolves names. A code-generated action has no design-time step, so this
skill reproduces the same split explicitly: resolution runs as its own action,
BEFORE the main action.

**Spotting one:** the main call's body requires a vendor-internal ID
(`channel`, `user`, `sys_id` — field descriptions read "ID of ...") but the
user supplied a name/handle/email. The resolver resource comes from the
**vendor's API** — the resource whose list contains that entity type (channel →
conversations list, user → users list). You do not need connector metadata to
work this out, and you should not go looking for it: the vendor documents which
fields are IDs, and the ID's actual VALUE is fetched at run time by running the
lookup action through the CLI (item 3 below).

**Not everything multi-call is a lookup.** Apply the litmus test: would this
call still be needed if every input were already a vendor-canonical ID? A
members read before a replace-style write, or a metadata call whose response
feeds the next request (`files.info` → download URL), is needed regardless of
how the inputs were expressed — that's the OPERATION, and it belongs inside
the main action's `execute()` (step 4), never in a lookup action. Only pure
name/handle/email → ID translation is resolved outside.

A lookup is served by **a normal action, a separate activity in its own
right** — a plain list action over the resolver resource, named for the vendor
operation (`listConversations`, `listUserGroups`), returning the **relevant
records array** (the vendor's own envelope — `{ ok, users: [] }` off
`resp.body` — is unwrapped inside the action; the consumer gets the array,
e.g. `users`). The action does NO matching; **you run it and
filter its output**. The SR records which lookup serves the field, as that
field's `design.scriptRef` (step 5).

The procedure, per lookup field:
1. **Reuse before create.** Search the working dir for an existing action
   covering this resolver — match by the vendor path it calls (grep the action
   files for the list path), not by filename. If one exists, use it.

   **Some lookups make no vendor call.** A field whose choices come from the
   *connection* rather than the vendor needs a lookup script that makes **zero**
   `intsvc.http` calls and computes the array from
   `intsvc.connectionConfig.get`. Slack's token picker is the example: it
   returns `[{name:'Bot',value:'bot'}, …]` by reading which tokens the connection
   holds. Recognise these by the question they answer — "which of the things this
   connection is configured with?" rather than "which of the things the vendor
   has?" — and note the redaction rule: a secret key returns an opaque
   reference, not its value. Check each expected key with
   `intsvc.connectionConfig.get(key)` and test only whether it is set: a non-empty
   secret reads as a reference (truthy), a key the connection does not have as
   `undefined`, and in the default policy an empty one as `""`. Where the operator
   withholds every key (`IPE_UIPATH_CONFIG_IN_SCRIPT_CONTEXT=false`; `base.url` then
   also reads as a reference), presence proves only that the key exists: an empty
   token is a reference too, and the proxy sends the connection's default
   credential in its place. Confirm an identity before relying on it
   ([runtime.md](runtime.md#an-invalid-input-or-a-missing-token-is-returned)). Never infer the token kind from another setting (a
   bot-only Slack connection has the same base URL as one with both tokens), and
   never read the token's value. Where the proxy could not load the connection's
   details, `get` throws `connectionConfig is unavailable`: let it fail the lookup
   rather than treating the key as missing. There is no `intsvc.http` result to
   return, so build the answer and set `ok: true` and `headers: { 'content-type': 'application/json' }`.
2. **Else generate it** as `List<Entities>.js` (see [example-list-action.js.txt](example-list-action.js.txt)) —
   same naming style as a main action, since its base name is its `scriptRef`:
   a normal list action whose inputs pass through the resource's query params,
   and whose output is the **relevant records array**.

   **Pagination: ONE page per invocation — the script never walks the list.**
   The script returns the page the vendor answers with. To offer the next one,
   read the caller's token with `intsvc.decodePageToken(context.request.query.nextPage)`
   and write the next position onto the answer with `intsvc.setPaginationHeaders`
   (both in [runtime.md](runtime.md#the-intsvc-surface)); they never fetch a page
   themselves. The simplest lookup takes the vendor's own paging parameter
   (`cursor`, `offset`, `page`) as an input and passes it through in `query`, as
   below.

   ```js
   async function execute(context) {
     const { limit, cursor } = context.request.body ?? {};
     const query = { limit: String(limit ?? 200) };
     if (cursor) query.cursor = cursor;   // the vendor's own paging param, passed through

     const listed = await intsvc.http({ method: 'GET', url: '/users.list', query, headers: context.request?.headers });
     // Slack's failure signal. Use YOUR vendor's — see the gotchas. A non-2xx keeps its
     // status (429, 5xx); a 2xx counts only with body.ok === true.
     if (!listed.ok) return listed;
     if (listed.body?.ok !== true) {
       listed.status = 400;
       listed.ok = false;
       return listed;
     }

     // A LIST action returns the RELEVANT RECORDS ARRAY — the vendor envelope
     // unwrapped, and nothing else. Drop records a designer would never pick
     // from a dropdown (deactivated members, bots): they only crowd the one page.
     const members = (listed.body.members ?? []).filter(m => !m.deleted && !m.is_bot);

     // A fresh answer with fresh headers: the content type keeps the array parsed
     // JSON for the caller; the vendor's other headers describe its own bytes.
     return {
       ok: true,
       status: 200,
       headers: { 'content-type': listed.headers?.['content-type'] ?? 'application/json' },
       body: members,
     };
   }
   ```

   **Filter out records nobody would pick.** A user lookup drops deactivated
   members and bots (`deleted`, `is_bot` on Slack) before returning: they have no
   usable display name and crowd the single page a dropdown shows. Apply the
   same idea to other vendors' archived, disabled or system records.

   **Build the answer with a JSON `content-type`.** `/execute` decides how to hand
   back `body` from the response headers: a JSON `content-type` yields parsed JSON,
   no `content-type` yields a UTF-8 string, so `{ status: 200, headers: [], body }`
   gives the caller the array as a string. Do not swap the body on the vendor
   response either: its `content-length` and `content-encoding` describe the
   vendor's bytes — see
   [runtime.md — Reading the response](runtime.md#reading-the-response).

   **Do NOT loop inside the script.** An internal `do…while` over the cursor
   concatenates pages the caller did not ask for and dies mid-walk with
   `script_quota` (429) on a large tenant — there are only 4 brokered calls per
   request.

3. **Run it (step 4) and filter the array yourself** for the target entity:
   ```
   uip is resources run script --connection-id "$CONN" \
     --inline-script ./listConversations.js --output json | jq -r '.Data.Body'
   # → [ { "id": "C0A66...", "name": "...", ... }, ... ]
   # filter for name === "sanjeet-test" → its id
   ```
   One call returns one page. If the target is not in it, run again with the
   vendor's paging parameter passed as an input (e.g. `--body '{"cursor":"…"}'`
   for a script that forwards `cursor`), until the vendor stops returning one.
4. **Pass the ID as the main action's input.** Main-action ID inputs are
   always vendor-canonical IDs.

Lookups are READS — safe to run automatically. When the user already supplied
the raw ID, skip the lookup and pass it through (the design-time analogy:
pasting an ID instead of picking from the dropdown). For a destructive write,
prefer running the lookup anyway as a verification read — the filtered entity
IS the echo step 4 requires before a write, and it catches wrong-entity mistakes (e.g. a
*user* named `user_test` shadowing a *channel* named `user-test`).

