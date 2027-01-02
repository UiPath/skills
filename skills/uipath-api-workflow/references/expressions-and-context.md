# Expressions & Context

API workflows use **JavaScript** for all expressions (`evaluate.language: "javascript"`, `evaluate.mode: "strict"`).

## Available Scopes

| Scope | Source | Lifetime |
|-------|--------|----------|
<!--skill-flavor:workflow-input-source:start-->
| `$workflow.input` | The workflow's input arguments (from `--input-arguments` JSON or caller). Constant for the entire run. | Workflow run |
<!--skill-flavor:workflow-input-source:end-->
| `$workflow` | Workflow runtime info: `{ id, definition, input, startedAt }`. Use `$workflow.input` to read inputs. | Workflow run |
| `$input` | The **current task's input** = the previous task's `$output`. **NOT the workflow's input arguments.** Only equals workflow input on the very first task. `undefined` after a Log Message. | Per-task |
| `$context` | Mutable shared state: `$context.variables.<name>`, `$context.outputs.<Activity>` | Workflow run |
| `$output` | The current task's raw output. | This task only |
| `$helpers` | Engine host functions, available in `run.script` code: `$helpers.file.fileToBase64(ref)` and `$helpers.file.base64ToFile({ base64, fileName?, mimeType? })` — both `async`, so `await` them. See [File references](#file-references-jobattachment-and-helpersfile). | Inside scripts |
| `$assets` | Solution asset values, read-only: `$assets.<alias>` for each asset in `document.metadata.assets`. See [Solution Assets](#solution-assets-assets). | Workflow run |
| Loop bindings | Whatever name you set in `for.each` / `for.at`, prefixed with `$`. Examples: `for.each: "currentItem"` → `${$currentItem}`, `for.each: "customer"` → `${$customer}`, `for.at: "idx"` → `${$idx}`. The `$` is a literal character in the identifier — the unprefixed name is NOT bound. | Inside the loop body |
| Catch binding | `${$error}` — `catch.as: "error"` binds the global as `$error` (note the `$` prefix, same convention as loop iterators). Reference fields like `${$error.title}` / `${$error.detail}` / `${$error.originatingTaskName}`. | Inside `catch.do` |

> ⚠️ **Critical:** `$input` inside a JS_Invoke that runs *after* other tasks does NOT contain the workflow's input arguments — it contains the previous task's output. To read workflow inputs reliably from anywhere, use `$workflow.input.<name>`.

## Expression Syntax

| Form | Meaning |
|------|---------|
| `"plain string"` | Literal string. |
| `"${expr}"` | Single expression — result replaces the string. |
| `"prefix-${expr}-suffix"` | String interpolation. |
| `"${{ key: value }}"` | Object literal expression (note: double braces). It already supplies the object's braces; `"${{ { key: value } }}"` adds a second pair, which passes `validate` but fails at run time with `Unexpected token '{'`. |

Examples:
```json
"url":       "${\"https://api.example.com/users/\" + $workflow.input.userId}"
"body":      { "name": "${$workflow.input.name}" }
"arguments": "${{ \"$context\": $context, \"$workflow\": $workflow, \"$input\": $input }}"
```

## Expression Patterns

### Variable Access

```javascript
// Read a variable
${$context.variables.myVar}

// Read with null safety
${$context.variables?.myVar ?? "default"}
```

### Output Access

```javascript
// Read activity output
${$context.outputs.Javascript_1}

// Read nested property
${$context.outputs.Javascript_1.totalAmount}

// Read with null safety
${$context.outputs?.Javascript_1?.items ?? []}
```

### Connector Output Access (Http kind + IntSvc kind)

Connector activities (`call: "UiPath.Http"` / `call: "UiPath.IntSvc"`) wrap the response — the actual payload lives under **`.content`** (the wrapper also carries `statusCode`, `statusText`, `headers`, `ok`, `request`, `vendorProcessingTimeMs`; usually you only need `.content`). Reading at the root returns `undefined`. Use `Data.ExportBucketKey` from the stub — for connector activities the slot key (in the `do` array) and the export-bucket key (what `$context.outputs.<X>` reads as) can differ; the stub returns both.

**The fields available under `.content` come from the stub's `Data.ResponseFields` array — never guess.** If a property isn't listed there, it's not in the response shape. See [connector-activity-discovery.md — Vendor curated activity response shape](connector-activity-discovery.md#response-shape-and-field-rules).

```javascript
// ❌ Wrong — always undefined (root has no payload fields)
${$context.outputs.getNewestEmail_1.subject}
${$context.outputs.GetNewestEmail_1.content.subject}   // wrong casing too

// ✅ Correct — IntSvc kind (Outlook GetNewestEmail)
${$context.outputs.getNewestEmail_1.content.subject}
${$context.outputs.getNewestEmail_1.content.from.emailAddress.address}

// ✅ Correct — Http kind (any REST API)
${$context.outputs.http_request_1.statusCode}    // 200
${$context.outputs.http_request_1.content}       // parsed JSON body
${$context.outputs.http_request_1.content.fact}  // example: top-level field

// ✅ Slack Send Message / Send Reply
${$context.outputs.slack_send_message_1.content.ok}      // true
${$context.outputs.slack_send_message_1.content.ts}      // message timestamp
${$context.outputs.slack_send_message_1.content.channel}

// ✅ List-shaped vendor responses — .content is usually the array directly
// (IS proxy strips vendor list envelopes like M365 Graph's { value: [...] }).
// Read the stub's outputJsonSchema.type to confirm:
//   type: "array"  → .content IS the array        → .content[0].<field>
//   type: "object" → .content is a single object  → .content.<field>
${$context.outputs.listEmails_1.content}                       // verified: bare array (Outlook ListEmails)
${$context.outputs.listEmails_1.content?.[0]?.subject}
${$context.outputs.listEmails_1.content?.length}

// ✅ Null-safe chains for optional fields
${$context.outputs?.getNewestEmail_1?.content?.subject ?? "(no subject)"}
```

<!--skill-flavor:runtime-content-normalization:start-->
Inside a JsInvoke script, the local CLI runtime sometimes returns `content` as a JSON string while cloud returns it pre-parsed — handle both:
<!--skill-flavor:runtime-content-normalization:end-->

```javascript
const out = $context.outputs.getNewestEmail_1;
const raw = out && (out.content !== undefined ? out.content : out);
const body = (typeof raw === 'string') ? JSON.parse(raw) : raw;
const item = Array.isArray(body) ? body[0] : body;
const subject = item?.subject ?? '';
return { subject };
```

### Input Access

```javascript
// Read workflow input from anywhere — preferred
${$workflow.input.fieldName}

// Read task input — only equals workflow input on the very first task
${$input.fieldName}
```

### Common Idioms

```javascript
// String concatenation
${"Hello, " + $context.variables.name}

// Ternary
${$context.variables.count > 0 ? "has items" : "empty"}

// Array length
${$context.outputs.Javascript_1.items.length}

// JSON text, not for an HTTP Request body (pass the object)
${JSON.stringify($context.outputs.Javascript_1)}

// Type coercion
${Number($context.variables.countStr)}
${String($context.variables.count)}
```

## The `export.as` Pattern

Each task's raw output is in `$output`. To make it available to later tasks, you must `export` it back into `$context`. Two patterns by category:

| Category | Activities | Export Pattern |
|----------|-----------|----------------|
| **Variables** | Assign | `{ ...$context, variables: { ...$context.variables, ...$output } }` |
| **Outputs** | Everything else (JS_Invoke, If, ForEach, DoWhile, TryCatch, Response, Wait) | `{ ...$context, outputs: { ...$context?.outputs, "ActivityKey": $output } }` |
| **None** | Log Message | No `export` — it has no output |

### Output key

The output key in the export pattern matches the activity key as-is. Activity key `Javascript_1` → export key `"Javascript_1"`. Read it back the same way: `$context.outputs.Javascript_1`.

### Without `export`

If you omit `export`, the task's output disappears from context after the next task. Only `$output` (the most recent task's output) is reliably visible. Always `export` unless you specifically want the output discarded.

## Reading Prior Outputs

```js
// Javascript_1 returned { tier: "GOLD", credits: 1500 }
$context.outputs.Javascript_1.tier

// Inside a JS_Invoke script — $context is a global:
"code": "return { greeting: 'Hello ' + $context.outputs.Javascript_1.tier };"
```

## Reading Workflow Inputs

```js
<!--skill-flavor:workflow-input-example:start-->
// User ran: uip api-workflow run wf.json --input-arguments '{"name":"Alice","count":3}'
<!--skill-flavor:workflow-input-example:end-->

$workflow.input.name    // "Alice"
$workflow.input.count   // 3
```

`$workflow.input` is bound at workflow start and never changes. Use `$workflow.input.<name>` everywhere — including inside JS_Invoke, where it's also a global.

If the input is missing, `$workflow.input.<name>` is `undefined`. Provide defaults via `document.metadata.variables.schema.document.properties.<name>.default` — `WorkflowStart` hydrates these into `$context.variables` automatically.

## JS_Invoke Context Access

Scripts read `$context`, `$workflow`, `$input` directly as globals.

```js
// Inside a JsInvoke script:
const userName = $context.variables.userName;
const inputArg = $workflow.input.userId;
return { upper: userName.toUpperCase(), id: inputArg };
```

The task body's `run.script.arguments` field — the standard `"${{ \"$context\": $context, \"$workflow\": $workflow, \"$input\": $input }}"` block — is StudioWeb designer scaffolding. Keep it for designer roundtrip; the runtime ignores it.

## Strict Mode Gotchas

`evaluate.mode: "strict"` enforces strict JavaScript:

- Accessing a property on `undefined` throws — always use optional chaining (`?.`)
- Use `?? "default"` for null coalescing
- Array spread on `undefined` throws — guard with `?? []`
- `with` statements rejected
- Duplicate property names rejected in object literals
- Implicit globals rejected — use `const` / `let` inside scripts

```js
// Safe nested access:
${$context.outputs?.Javascript_1?.items ?? []}

// Inside ForEach over a possibly-missing array:
"in": "${$context.outputs?.Javascript_1?.items ?? []}"
```

## Key Patterns

### Globally Unique Keys

Every key in the workflow must be globally unique, including suffixes:
- Activity keys: `Assign_1`, `Javascript_1`, `Wait_1`, `Try_Catch_1`
- Wrapper suffixes: `If_1#Wrapper`, `If_1#Then`, `If_1#Else`
- Body suffixes: `For_Each_1#Body`, `Do_While_1#Body`

When adding activities, scan existing keys to avoid collisions. Increment the number suffix.

### Export Merging

Exports use spread to preserve existing context while adding new data:
```javascript
// Preserves all existing outputs and adds/overwrites the specific activity output
{ ...$context, outputs: { ...$context?.outputs, "ActivityKey": $output } }
```

The `?.` on `$context?.outputs` prevents errors when no outputs exist yet.

### Wrapper Pattern (If)

The If activity uses a wrapper because the designer needs a single container:
1. `If_N#Wrapper` — outer container with export and metadata
2. `If_N` — inner switch with condition logic
3. `If_N#Then` — true branch with `then: "exit"`
4. `If_N#Else` — false branch with `then: "exit"`

`then: "exit"` on branches prevents fall-through to the next branch.

### Body Pattern (Loops)

ForEach and DoWhile both wrap their inner activities in a `#Body`:
- `For_Each_N#Body` — index-aware accumulation pattern (resets `results` array on iteration 0)
- `Do_While_N#Body` — simple accumulation pattern (no reset, since iteration count is condition-driven)

See [task-types.md](task-types.md) for the exact body export expressions.

### Context Chaining

Activities execute sequentially. Each activity's export updates `$context`, making its output available to subsequent activities:

```
WorkflowStart       → sets $context.variables (from variable defaults)
Assign_1            → updates $context.variables (e.g. classifies the input)
For_Each_1          → adds $context.outputs.For_Each_1.results (per-iteration accumulation)
Javascript_1        → adds $context.outputs.Javascript_1 (final summary computation)
Response_1          → reads any $context data, ends workflow
```

## Solution Assets (`$assets`)

`$assets.<alias>` reads a Text, Integer, Bool or JSON asset declared in `document.metadata.assets`. Declaration and its `asset` binding: [workflow-file-format.md § Solution Assets](workflow-file-format.md#solution-assets).

| Asset type | `$assets.<alias>` value |
|---|---|
| Text | string |
| Integer | number |
| Bool | boolean |
| JSON | parsed object or array (`null` when the asset is empty) |

```json
"url":      "${$assets.baseUrl + \"/users\"}"
"response": "${{ retries: $assets.config?.retries }}"
```

- Works in expressions, If conditions and `run.script` code, where `$assets` is a global like `$context`: `return { url: $assets.baseUrl };`.
- Treat `$assets` as read-only; a change made in a script is seen by later tasks of this workflow.
- `$assets` is not defined when the workflow declares no assets: reading it throws `ReferenceError`. Guard with `typeof $assets !== 'undefined'`. Secret and Credential assets are never exposed.

## File References (`JobAttachment`) and `$helpers.file`

A file anywhere in a workflow — a file input, a binary HTTP response, the result of the base64 activities — is a **reference**, not bytes:

```json
{ "ID": "6f1c…", "FullName": "invoice.pdf", "MimeType": "application/pdf", "Metadata": { "Size": 48213, "Encoding": "byte-array" } }
```

- `$workflow.input.<file>` is that object. `$workflow.input.document.FullName` works; there is no `.content` / `.bytes`.
- `Metadata.Encoding` is `"byte-array"` (binary) or `"base64"` (the blob holds base64 text — what File to Base64 produces). It is a tag, nothing is converted on read.
- `await $helpers.file.fileToBase64(ref)` → a new `"base64"`-tagged reference (`<name>.base64`). Idempotent for an already-base64 reference.
- `await $helpers.file.base64ToFile({ base64: refOrString, fileName?, mimeType? })` → a new binary reference. `fileName` / `mimeType` only apply to a string input.
- `ref.serializeData()` — the one way to get a file's *content* into an HTTP request body or a Response field: `"${{ content: $context.outputs.FileToBase64_1.output.serializeData() }}"`. It returns a small deferred-read marker (`{ __uipathFileRead: { ref } }`) that the engine replaces with the content at send/egress time, so large data never enters `$context`. Use it only inline in a body / Response — not in an Assign, a variable, or script logic. Nested inside a JSON body field it is valid **only on a base64 reference** (File to Base64 output); a binary reference's marker or a bare reference nested in a body is a send-time error. A bare reference as the *whole* HTTP body is sent as the file's bytes.

Full guide (activity JSON, CLI run, pitfalls): [files-and-base64.md](files-and-base64.md).

## Anti-patterns

- **Do NOT** use `$input.<name>` to read workflow inputs from non-first tasks — `$input` is the previous task's `$output`. Use `$workflow.input.<name>`.
- **Do NOT** mutate `$context` directly inside a JS_Invoke script — return a new value and let `export.as` merge it.
- **Do NOT** rely on `$output` two tasks later — it is overwritten by the next task. Always `export` to `$context.outputs.<Activity>` if you need it.
- **Do NOT** use `var` inside JS_Invoke scripts — strict mode rejects implicit globals; use `const` / `let`.
- **Do NOT** wrap loop variable names (`each`, `at`) in `${...}` — those fields take plain identifiers.
- **Do NOT** mix `${...}` and string concatenation when a single expression form works: prefer `"${\"prefix-\" + $workflow.input.x}"` over splitting.
- **Do NOT** read a file input as text or bytes (`$workflow.input.document.content`) — inputs of file type are `JobAttachment` references. Convert with `$helpers.file.*` or inline with `.serializeData()`.
- **Do NOT** store `serializeData()` in a variable or pass it through a script — the marker is only resolved inside an HTTP body / Response.
