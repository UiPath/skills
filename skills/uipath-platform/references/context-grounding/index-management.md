# Managing Context Grounding Indexes — `uip context-grounding` CLI

Operate context-grounding indexes from the terminal: list, create, ingest, poll status, search, and delete. Indexes provide semantic search/RAG over organizational documents for agents and flows.

## Folder Targeting

Every command needs a folder: pass `--folder-path "<PATH>"` (for example, `"Shared"`), `--folder-key "<UUID>"`, or set `UIPATH_FOLDER_PATH`. Missing folder returns `400 "A folder is required for this action."`; missing index permission returns `403 "User is missing required index permissions."`. Permissions live on the folder; switch folders when needed (personal workspace is the safe default for self-serve).

## JSON Output

Append `--output json` (or equivalent `--format json`) when parsing output. `-o <FILE>` writes output to a file instead of stdout.

## List Indexes

Run:

```bash
uip context-grounding list --folder-path "<FOLDER_PATH>" --output json
```

The result is an array of index objects (`id`, `name`, `last_ingestion_status`, `data_source`, …). Use it to confirm an index and resolve its name before `retrieve`, `search`, or `ingest`.

## Create an Index

Creation does **not** ingest; trigger ingestion separately (see [Trigger Ingestion](#trigger-ingestion)).

### Bucket-backed

```bash
uip context-grounding create \
  --index-name "<INDEX_NAME>" \
  --bucket-source "<BUCKET_NAME>" \
  --folder-path "<FOLDER_PATH>" \
  --output json
```

Optional flags: `--description "<TEXT>"`, `--file-type pdf` (filter ingested files), and `--extraction-strategy LLMV4|NativeV1` (default `LLMV4`).

### Connection-backed (Google Drive / OneDrive / Dropbox / Confluence)

1. Run `uip context-grounding source-schema --type google_drive` to inspect the required JSON shape. Omit `--type` for all schemas. Types are `google_drive`, `onedrive`, `dropbox`, and `confluence`.
2. Write the source config to a file, then run:

   ```bash
   uip context-grounding create \
     --index-name "<INDEX_NAME>" \
     --source-file "<CONFIG>.json" \
     --folder-path "<FOLDER_PATH>" \
     --output json
   ```

`--bucket-source` and `--source-file` are mutually exclusive.

## Trigger Ingestion

Run ingestion after source documents change; it runs asynchronously:

```bash
uip context-grounding ingest --index-name "<INDEX_NAME>" --folder-path "<FOLDER_PATH>" --output json
```

## Poll Status

`retrieve` returns the full index object, including ingestion status. Run it to check readiness:

```bash
uip context-grounding retrieve --index-name "<INDEX_NAME>" --folder-path "<FOLDER_PATH>" --output json
```

Read `last_ingestion_status`:

| `last_ingestion_status` | Meaning | Action |
|---|---|---|
| `Successful` | Ready | Proceed — search the index |
| `Failed` | Ingestion failed | Stop; read `last_ingestion_failure_reason` |
| anything else | In progress | Keep polling |

Re-run `retrieve` until terminal (`Successful` or `Failed`); cap retries (for example, 30 polls at a fixed interval) and abort with the failure reason if it never reaches `Successful`. Other useful fields: `last_ingested`, `index_health.overall_health_score`, `data_source`.

## Search an Index

Search a fully ingested index semantically:

```bash
uip context-grounding search \
  --index-name "<INDEX_NAME>" \
  --query "<NATURAL_LANGUAGE_QUERY>" \
  --folder-path "<FOLDER_PATH>" \
  --limit 5 \
  --output json
```

Optional: `--limit <N>` (default 10) and `--threshold <0.0-1.0>` (minimum similarity, default 0.0). Results contain ranked snippets with scores. For empty results, broaden the query, lower `--threshold`, or confirm ingestion succeeded.

## Delete an Index

Always run `--dry-run` first:

```bash
uip context-grounding delete --index-name "<INDEX_NAME>" --folder-path "<FOLDER_PATH>" --dry-run --output json
```

Then run deletion with `--confirm`:

```bash
uip context-grounding delete --index-name "<INDEX_NAME>" --folder-path "<FOLDER_PATH>" --confirm --output json
```

`--confirm` skips the interactive prompt and is required for non-interactive/agent runs.

## End-to-End: Stand Up a Searchable Index

1. Run `create --index-name X --bucket-source B --folder-path F` to create an empty index.
2. Run `ingest --index-name X --folder-path F` to start ingestion.
3. Run `retrieve --index-name X --folder-path F` and poll `last_ingestion_status` until `Successful`.
4. Run `search --index-name X --query "..." --folder-path F`.

## Anti-patterns

- **Searching before ingestion finishes:** `create` does not ingest and `ingest` is async; always poll `retrieve` for `last_ingestion_status: Successful` first.
- **Omitting the folder:** this returns `400 "A folder is required for this action."`; pass `--folder-path`/`--folder-key` or set `UIPATH_FOLDER_PATH`.
- **`delete` without `--confirm` in an agent run:** the prompt hangs; run `--dry-run` to preview, then `--confirm` to execute.
