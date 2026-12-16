# Trace Feedback (`uip traces feedback`)

Annotate traces or spans with sentiment and comments for LLM observability, agent output review, and evaluation datasets.

## Commands

`create` adds feedback; `get <id>` fetches it; `list` lists filtered feedback; `list detailed` adds span context and extra filters (max 200 items); `update <id>` changes sentiment, comment, metadata, or categories; `delete <id>` removes feedback.

## create

Run:

```bash
uip traces feedback create \
  --trace-id <TRACE_ID> \
  --positive \
  --comment "Correct summary" \
  --category "Output" \
  --folder-key <folder-key> \
  --output json
```

`--trace-id` is required (32-char hex or GUID). Pass exactly one of `--positive` and `--negative`. `--folder-key` is required; `--span-id` is optional and defaults to the root span. `--comment` is optional (max 1048576 chars) and mutually exclusive with `--comment-file`, which accepts a path or `-` for stdin. `--category` is optional and repeatable; built-ins are `"Output"`, `"Agent Error"`, and `"Agent Plan Execution"`. `--agent-id` is an optional agent reference GUID; `--agent-version` is optional (max 100 chars). `--profile <name>` is an optional named login profile. For another tenant, run `uip login tenant set <tenant>` first (`--tenant` is deprecated).

## get

Positional `<id>` and `--folder-key` are required. Run:

```bash
uip traces feedback get <feedback-id> --folder-key <folder-key> --output json
```

## list

Run:

```bash
uip traces feedback list \
  --trace-id <trace-id> \
  --folder-key <folder-key> \
  --output json
```

`--trace-id` is optional: omit it to filter and paginate across all traces, including with `--agent-id`, `--agent-version`, or `--negative`, without `list detailed`. `--span-id`, `--agent-id`, and `--agent-version` filter results; `--positive` and `--negative` filter sentiment. `--limit` defaults to 20 and has a maximum of 100; `--offset` defaults to 0. `--folder-key` is optional.

## list detailed

Add `spanAttributes` per record (`agentId`, `agentName`, `userPrompt`, `output`) plus time-range, category, and sort filters that `list` lacks. Cross-trace filtering does not require this command; the maximum is 200 items. Additional flags are `--since <duration>`, `--after <ISO>`, `--before <ISO>`, `--category-id <guid>` (repeatable), `--sort-by <createdAt|updatedAt>` (default `createdAt`), and `--sort-order <asc|desc>` (default `desc`). Run:

```bash
# Last 24 hours
uip traces feedback list detailed \
  --since 24h \
  --folder-key <folder-key> \
  --output json

# Explicit date range
uip traces feedback list detailed \
  --after 2026-05-01T00:00:00Z \
  --before 2026-05-07T00:00:00Z \
  --positive \
  --folder-key <folder-key> \
  --output json
```

## update

Positional `<id>`, exactly one of `--positive` / `--negative`, and `--folder-key` are required. Run:

```bash
uip traces feedback update <feedback-id> \
  --negative \
  --comment "Wrong output" \
  --folder-key <folder-key> \
  --output json
```

`--comment` is optional (max 1048576 chars), mutually exclusive with `--comment-file`; `--comment-file` accepts a path or `-` for stdin. `--metadata` is optional valid JSON (max 1048576 chars), mutually exclusive with `--metadata-file`; `--metadata-file` accepts a path or `-` for stdin. `--category` is optional and repeatable and **replaces**, rather than adds to, categories. `--profile <name>` is optional.

### Omitted fields are preserved

The API replaces the whole record. The CLI reads before writing and carries over every omitted field; updating only `--metadata` preserves the existing comment and categories. This read-modify-write is not atomic: a concurrent edit between read and write is lost. The API offers no ETag or PATCH.

### Clearing fields

| Field | Clear with |
|---|---|
| Comment | `--comment ""` |
| Metadata | `--metadata ""` |
| Categories | Not possible; `--category ""` stores a tag literally named `""` |

### Metadata must be valid JSON

Any JSON value is accepted: object, array, string, or number. Non-JSON text is rejected server-side with `INVALID_FEEDBACK_METADATA`; the CLI does not pre-validate and passes the value verbatim. Length is checked before JSON validity. `create` has no `--metadata`; set metadata with `update` after creating.

```bash
uip traces feedback update <feedback-id> \
  --positive \
  --metadata '{"reviewer":"qa","round":2}' \
  --folder-key <folder-key> \
  --output json

# From a file (large or nested payloads)
uip traces feedback update <feedback-id> \
  --positive \
  --metadata-file review.json \
  --folder-key <folder-key> \
  --output json

jq -n '{reviewer:"qa"}' | uip traces feedback update <feedback-id> \
  --positive \
  --metadata-file - \
  --folder-key <folder-key> \
  --output json
```

## delete

`-y` is required; the CLI never prompts and rejects deletion without it. Run:

```bash
uip traces feedback delete <feedback-id> \
  --folder-key <folder-key> \
  -y \
  --output json
```

## Choosing a span

Omitting `--span-id` selects the trace root. In any orchestrating layer (RPA robot job, Maestro case, parent agent, etc.), that root is the **orchestrator's** span, so feedback lands on the wrong span and will not appear in the agent review grid. **Always pass `--span-id` when the agent runs inside any orchestrating layer. Always target the `agentRun` span.**

### Find the agentRun span ID

```bash
SPAN_ID=$(uip traces spans get --job-key <JOB_KEY> --output json \
  | jq -r '.Data[] | select(try (.Attributes | fromjson | .type == "agentRun") catch false) | .Id')
# No agentRun span (e.g. a coded agent whose trace also has a separate "Serverless execution" root span): use the root span whose Attributes carry agentId
[ -z "$SPAN_ID" ] && SPAN_ID=$(uip traces spans get --job-key <JOB_KEY> --output json \
  | jq -r '.Data[] | select(.ParentId == null and (try (.Attributes | fromjson | has("agentId")) catch false)) | .Id')
uip traces feedback create \
  --trace-id <TRACE_ID> \
  --span-id "$SPAN_ID" \
  --positive \
  --folder-key <FOLDER_KEY> \
  --output json
```

> **Omit `--span-id` only when the trace has a single root span and it is the agent execution.** A trace with more than one root span (for example a `Serverless execution` wrapper beside the agent's root) needs `--span-id`.

## Mutual exclusion rules

1. `--positive` / `--negative` — mutually exclusive on all commands.
2. `--comment` / `--comment-file` — mutually exclusive on `create` and `update`.
3. `--metadata` / `--metadata-file` — mutually exclusive on `update`.
4. `--comment-file -` / `--metadata-file -` — only one source may read stdin; both as `-` are rejected: `--comment-file and --metadata-file cannot both read stdin`.
5. `--trace-id` — required on `create`; optional filter on `list` / `list detailed`.
6. `--folder-key` — required on `create`, `update`, `delete`; optional on `get` / `list`.

The CLI reports a flag used with its own `-file` twin before the stdin clash, and reports both before opening any file.

## Related

- [Traces — Spans](traces.md) — `uip traces spans get` for span-level observability
- [Run Jobs](../orchestrator/run-jobs.md) — the job lifecycle these traces come from
