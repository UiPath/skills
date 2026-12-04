# Bulk Import Reference

> **Creating the entity FROM the CSV?** If no entity exists and the user wants one built around the CSV's columns, use `entities create`; field types must be **confirmed, not silently inferred**. See [`data-fabric.md` Rule 14 → CSV / sample-data inference](data-fabric.md#critical-rules). Flag each inferred type with sample value(s), surface ambiguous columns (date-shaped strings, `0`/`1` flags, UUID-shaped strings, decimal precision) as `AskUserQuestion` dropdowns, wait for explicit approval, then invoke `entities create` and run `records import`.

> **⚠ `records import` does not support complex field types — surface this before invoking (data-fabric.md Rule 20).** `CHOICE_SET_SINGLE`, `CHOICE_SET_MULTIPLE`, `RELATIONSHIP`, `FILE`, and `AUTO_NUMBER` headers are accepted but values are ignored: no error or `ErrorFileLink`; every row gets `null`, or fails when the field is `isRequired` without a `defaultValue`. Do not work around this. Run `uip df entities get <entity-id>` first; if any field is in that set, run `records insert --file <json>` instead (all types except `FILE`) and use `files upload` for `FILE`, per Rule 6. See [Complex Field Types Not Supported](#complex-field-types-not-supported).

## Import Records from CSV

Run:

```bash
uip df records import <entity-id> --file data.csv [--folder-key <folder-guid>] --output json
```

Response: `{ Code: "RecordsImported", Data: { InsertedRecords, TotalRecords, ErrorFileLink? } }`

- `InsertedRecords`: successfully imported rows; `TotalRecords`: all CSV rows, including failures.
- `ErrorFileLink`: failed-row CSV URL, present only when failures occur.
- `--folder-key`: required for folder-scoped parent entities.

**Pre-flight check (required by Rule 20):**

```bash
# Inspect schema before importing — tell the user which columns will be ignored
uip df entities get <entity-id> --output json
# Flag every field whose Fields[].fieldDataType.Name ∈ {CHOICE_SET_SINGLE, CHOICE_SET_MULTIPLE, RELATIONSHIP, FILE, AUTO_NUMBER}
```

## CSV Format Requirements

- **Header row is required** and must exactly match each field's `DisplayName` (case-sensitive), not its internal `Name`. For example, a field returned as `{ "Name": "SKU", "DisplayName": "Stock-Keeping Unit" }` requires the CSV header `Stock-Keeping Unit`; `SKU` is rejected as an invalid header. Discover exact values by running `uip df entities get <entity-id> --output json`.
- Exclude system fields: `Id`, `CreatedBy`, `CreateTime`, `UpdatedBy`, `UpdateTime`, `RecordOwner`.
- System fields (`Id`, `CreatedBy`, `CreateTime`, `UpdatedBy`, `UpdateTime`, `RecordOwner`) must NOT appear in the CSV
- Do not include line breaks or `""` inside quoted cells: `records import` refuses the file and uploads nothing. Run `records insert --file <json>` to preserve such text exactly ([`records-query.md` → Insert Records](records-query.md#insert-records)); stripping it changes the user's data.

### Example CSV

```csv
Name,Score,Active,CreatedDate
Alice,95,true,2024-01-15
Bob,82,true,2024-02-20
Charlie,74,false,2024-03-05
```

For an entity with fields: `Name` (STRING), `Score` (DECIMAL, `decimalPrecision: 0`), `Active` (BOOLEAN), `CreatedDate` (DATE).

### Complex Field Types Not Supported

Data Fabric complex types are `CHOICE_SET_SINGLE`, `CHOICE_SET_MULTIPLE`, `RELATIONSHIP`, `FILE`, and `AUTO_NUMBER`; all others are Basic types. `records import` processes only Basic types (see [`entity-schema.md`](entity-schema.md#supported-field-types)). Complex headers are accepted, but values are ignored: no error, no `ErrorFileLink`, and `null` on every imported row, or row failure when `isRequired` lacks a `defaultValue`.

If an entity has any complex field, run `records insert --file <json>` instead; it handles every type except `FILE`, which is written exclusively through `files upload` (data-fabric.md Rule 6). See [`records-query.md`](records-query.md#writing-choice-set-and-relationship-values) for the value form.

## Error Handling

| Error | Cause | Fix |
|-------|-------|-----|
| `Import errors in CSV` / `Invalid column header` | Headers do not exactly match field display names | Run `entities get` and use exact, case-sensitive `Fields[].DisplayName`, not internal `Name` values |
| `Entity not found` | Wrong entity ID | Run `entities list` to get the correct ID |
| Row-level errors | Invalid values, such as text in a number field | Check values against field types |

## Notes

- Partial success is possible; compare `InsertedRecords` with `TotalRecords` and download `ErrorFileLink` for failed rows.
- Check `InsertedRecords` vs `TotalRecords` to detect failures; download `ErrorFileLink` for the failed-row CSV
- Large imports are server-side; no row limit is documented, but keep files reasonable in size.
