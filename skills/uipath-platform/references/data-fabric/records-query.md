# Records Query Reference

## Basic List (All Records)

```bash
uip df records list <entity-id> --limit 50 --output json
uip df records list <entity-id> --limit 50 --cursor '<cursor-value>' --output json
```

Response: `{ Result, Code: "RecordList" | "RecordQuery", Data: { Items, TotalCount, HasNextPage, NextCursor, CurrentPage, TotalPages, SupportsPageJump } }`. Records are in `Data.Items`, never `Data.Records`. `Data.NextCursor` is `{ "Value": "<base64-string>" }`; pass only `Data.NextCursor.Value` to `--cursor`, never the wrapper. Continue while `Data.HasNextPage` is true.

## MULTILINE_MAX Fields — Preview vs Full Content

`records list` and `records query` return `MULTILINE_MAX` fields only as tenant-dependent previews: content may be truncated to 10,000 characters with `...[Truncated]` (values at or under 10,000 may be whole), or represented as `HasValue=true Length=N`, sometimes with a retrieval hint. Encrypted fields always return `HasValue=true Encrypted=true` and no content. Treat all forms as previews. Run this command for the full value:

```bash
uip df records get <entity-id> <record-id> --output json
```

1. Never display, compare, persist, or otherwise treat a list/query preview as the value; run `records get` first.
2. Never write a preview back. Omit `MULTILINE_MAX` keys from update bodies unless intentionally replacing content. Echoing list/query output into `records update` can return `Result: Success` while silently destroying content; truncated previews retain only the first 10,000 characters.
3. Do not filter or sort on `MULTILINE_MAX`. `queryFilters` / `sortOptions` naming one returns 400: *"Field '<name>' is of type MULTILINE_MAX and cannot be used in filters."* / *"Sort field '<name>' is of type MULTILINE_MAX and cannot be used for sorting."* Surface verbatim (data-fabric.md Rule 18); do not retry with other operators. See [entity-schema.md → MULTILINE_MAX fields](entity-schema.md#multiline_max-fields).

## Pagination

`records list` and `records query` support `-l, --limit <number>` (default `50`, minimum `1`; keep constant during a sweep), `--cursor <NextCursor.Value>` (pass the previous response's inner `Data.NextCursor.Value` verbatim; never hand-craft it or pass the wrapper), and `-o, --offset <number>` (non-negative record index, rounded down to a page boundary: `jumpToPage = floor(offset / limit) + 1`). `--offset` and `--cursor` are mutually exclusive, producing *"--offset and --cursor are mutually exclusive"*. Stop when `HasNextPage: false`; `CurrentPage`, `TotalPages`, and `SupportsPageJump` are informational.

## Folder scope (`--folder-key`)

`records list`, `records get`, `records insert`, `records update`, `records delete`, `records query`, and `records import` accept `--folder-key <GUID>`. Pass it for folder-scoped parent entities; get it from `entities list --include-folders --output json` (`FolderId` per row). Omit it for tenant-scoped entities.

```bash
uip df records list  <entity-id> --folder-key <folder-guid> --output json
uip df records query <entity-id> --folder-key <folder-guid> \
  --body '{"filterGroup":{"logicalOperator":0,"queryFilters":[{"fieldName":"Status","operator":"=","value":"active"}]}}' \
  --output json
```

## Always Query the Server for Answers

Run a fresh `records query` or `records list`; never filter cached transcript data. Records mutate between turns, and the CLI call is the audit trail. See [filtered query](#filtered-query), [choice-set](#filtering-on-choice-set-fields), [relationship](#filtering-on-relationship-fields), and [aggregates](#aggregates-server-side).

## Filtered Query

```bash
uip df records query <entity-id> \
  --body '{"filterGroup":{"logicalOperator":0,"queryFilters":[{"fieldName":"Status","operator":"=","value":"active"}]}}' \
  --output json
```

Use the same `--limit` / `--cursor` / `--offset` flags as `records list`, never body keys. Filter shape, operators, response, and per-type support are in [`filter-platform-contract.md`](filter-platform-contract.md). The body supports `"selectedFields": ["F1","F2"]` projection (default: all fields; data-fabric.md Rule 17) and `"sortOptions": [{ "fieldName": "Score", "isDescending": true }]` server-side sorting.

### Verifying a filter applied

Check that every returned record satisfies the requested predicate. Equal filtered and unfiltered counts are valid when every record matches.

### Nested Filter Groups

Use nested `filterGroups` for grouped logic:

```json
{"filterGroup":{"logicalOperator":1,"filterGroups":[{"logicalOperator":0,"queryFilters":[{"fieldName":"Status","operator":"=","value":"active"},{"fieldName":"Score","operator":">","value":"50"}]},{"logicalOperator":0,"queryFilters":[{"fieldName":"Priority","operator":"=","value":"high"}]}]}}
```

### Filtering on Choice-Set Fields

Filter on integer `NumberId` values represented as strings in `value` / `valueList`, never labels. First resolve values with `choice-sets list-values <choice-set-id>`.

```bash
uip df records query <entity-id> --body \
  '{"filterGroup":{"logicalOperator":0,"queryFilters":[{"fieldName":"category","operator":"=","value":"1"}]}}' \
  --output json
```

For `CHOICE_SET_MULTIPLE`, see the [filter contract](filter-platform-contract.md#operator-support-by-field-type) Complex-field values line: `contains` tests membership and `=` with a bracketed array value (`"[1,3]"`) tests exact set equality. `=` with bare `"1"` and `contains` with `"[1]"` each return HTTP 400. For per-value reporting, run `contains` per `NumberId`; for exact-combination distribution, use `groupBy: ["tags"]` with `COUNT`.

```bash
uip df records query <entity-id> --body \
  '{"filterGroup":{"logicalOperator":0,"queryFilters":[{"fieldName":"tags","operator":"contains","value":"1"}]}}' \
  --output json

# Set equality — tags == exactly {1,3}
uip df records query <entity-id> --body \
  '{"filterGroup":{"logicalOperator":0,"queryFilters":[{"fieldName":"tags","operator":"=","value":"[1,3]"}]}}' \
  --output json
```

### Filtering on Relationship Fields

Filter on the target record UUID `Id`, regardless of `referenceFieldId` (which controls the join, not the stored value). If given another parent field, first resolve its UUID on the parent entity, then filter the child.

```bash
# Direct
uip df records query <child-entity-id> --body \
  '{"filterGroup":{"logicalOperator":0,"queryFilters":[{"fieldName":"customerId","operator":"=","value":"<parent-uuid>"}]}}' \
  --output json

# Resolve-first: email → Id on parent, then filter child
uip df records query <parent-entity-id> --body \
  '{"filterGroup":{"logicalOperator":0,"queryFilters":[{"fieldName":"Email","operator":"=","value":"alice@example.com"}]},"selectedFields":["Id"]}' \
  --output json
```

## Aggregates (server-side)

Add `aggregates` and optional `groupBy` to return aggregated rows instead of records. Each aggregate is keyed by its `alias`, or by a default key without one; field names are case-sensitive, so obtain exact names with `uip df entities get <entity-id>`.

```bash
uip df records query <entity-id> \
  --body '{"aggregates":[{"function":"COUNT","field":"Id","alias":"total"}]}' \
  --output json
```

`Data.Items` is a one-row array (for example, `[{ "Total": 250 }]`). This command prints every key in PascalCase, aliases included (`total` → `Total`, `row_count` → `RowCount`): read that key, and use it in `--output-filter`. Grouping returns one row per distinct group with group fields and PascalCased aggregate keys.

```bash
uip df records query <entity-id> \
  --body '{"selectedFields":["Status"],"groupBy":["Status"],"aggregates":[{"function":"COUNT","field":"Id","alias":"total"}]}' \
  --output json
```

### Functions

Supported uppercase functions:

| `function` | Applies to | Notes |
|---|---|---|
| `COUNT` | Any field | Counts non-null values; use `field: "Id"` for total row count |
| `SUM` | Numeric only | |
| `AVG` | Numeric only | |
| `MIN` | Numeric / date | |
| `MAX` | Numeric / date | |

### Aggregate Body Schema

```json
{
  "selectedFields": ["Status"],
  "groupBy": ["Status"],
  "aggregates": [
    { "function": "COUNT", "field": "Id",     "alias": "total" },
    { "function": "AVG",   "field": "amount", "alias": "avgAmount" }
  ]
}
```

`aggregates[].alias` is optional; without it the printed key is the function and field in PascalCase (for example `CountId`, `AvgAmount`). Printed keys must differ, `groupBy` fields and default keys included: `row_count` and `rowCount` both print `RowCount`, and one value is lost. With `aggregates`, every `selectedFields` entry must be in `groupBy` or the API rejects the request; using the same array for both is the shortcut. `groupBy` and `selectedFields` support root fields only, not expansions. `filterGroup`, `sortOptions`, and `--limit` / `--cursor` work with aggregates; filtering occurs before grouping (SQL `WHERE`). When grouping on a choice-set field, `groupBy` names that field; group keys and filter values use numeric `NumberId`, not labels.

## Insert Records

A JSON object or 1-element array routes to the single-record endpoint; a JSON array with 2+ elements routes to batch. One call accepts at most 1,000 records. Larger arrays fail whole (`"Number of items provided 1500 exceeds limit 1000"`) and insert nothing; chunk into batches of up to 1,000.

```bash
uip df records insert <entity-id> --body '{"Name":"Alice","Score":95}' --output json
uip df records insert <entity-id> \
  --body '[{"Name":"Alice","Score":95},{"Name":"Bob","Score":82}]' \
  --output json
uip df records insert <entity-id> --file records.json --output json
```

Single response: `{ Code: "RecordInserted", Data: { ...record with Id } }`. Batch response: `{ Code: "RecordsBatchInserted", Data: { SuccessCount, FailureCount, SuccessRecords, FailureRecords } }`.

Inserts never match existing rows; rerunning seeds duplicates unless `isUnique` rejects them into `FailureRecords`. Before seeding, run the [aggregate `COUNT`](#aggregates-server-side). If the count is non-zero, tell the user and ask before inserting. `TotalCount` briefly counts rejected inserts too.

### Writing Choice-Set and Relationship Values

| Field type | Value | Resolve via |
|---|---|---|
| `CHOICE_SET_SINGLE` | Integer `NumberId` | `choice-sets list-values <choice-set-id>` |
| `CHOICE_SET_MULTIPLE` | Integer `NumberId` array | `choice-sets list-values <choice-set-id>` |
| `RELATIONSHIP` | Target UUID `Id` always | `records query <target-entity-id>` on the unique field |
| `FILE` | **Not writable through `records insert` / `records update`** — see below | `files upload` |

`referenceFieldId` controls relationship joining, not the stored value. Resolve values before writing; display labels, choice-value UUIDs, and non-UUID relationship values are rejected. Reads echo the same shape.

```bash
uip df records insert <entity-id> \
  --body '{"amount":250,"category":1,"tags":[1,3],"customerId":"<target-uuid>"}' --output json
```

### FILE fields

Never include a FILE key in record insert/update/import payloads; the platform silently drops it. Insert the row without it, then run `files upload`. See data-fabric.md Rule 6 and [`file-attachments.md`](file-attachments.md).

## Update Records

Body routing is the same as insert; both single and batch updates require `Id`.

```bash
uip df records update <entity-id> --body '{"Id":"<record-id>","Score":100}' --output json
uip df records update <entity-id> \
  --body '[{"Id":"<id1>","Score":100},{"Id":"<id2>","Score":90}]' \
  --output json
```

Choice and relationship fields use [Writing Choice-Set and Relationship Values](#writing-choice-set-and-relationship-values). Single response: `{ Code: "RecordUpdated", Data: { ...updated record } }`. Batch response: `{ Code: "RecordsBatchUpdated", Data: { SuccessCount, FailureCount, SuccessRecords, FailureRecords } }`.

## Delete Records

Deletion is irreversible. `--yes` and `--reason` are required and server-gated, as with `entities delete` / `choice-sets delete`. Pass each ID as a separate positional argument; do not space-join IDs in one quoted string or the CLI parses it as one GUID and errors with *"Error converting value '… …' to type 'System.Guid'"*.

```bash
uip df records delete <entity-id> <id1> <id2> <id3> \
  [--folder-key <…>] \
  --yes --reason '<why>' \
  --output json
```

Response: `{ Code: "RecordsDeleted", Data: { SuccessCount, FailureCount, SuccessRecords, FailureRecords, Reason } }`; `Reason` echoes `--reason` for audit logging.
