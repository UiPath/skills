# Consumables Report

Report organization-wide consumption of consumable license units (`AIU`, `AGU`, `RU`, `PLTU`, `HEAL`, `SPR`, `LU`, etc.) as account summary, daily service, or folder breakdown.

> For full option details, run `uip platform licenses consumables get --help`.

## Command Shape

Run `get` for every report:

```bash
uip platform licenses consumables get [--mode <summary|daily|folders>] [flags] --output json
```

1. Run the mandatory `get` verb; `uip platform licenses consumables` alone prints group help.
2. Use `summary`, `daily`, or `folders` only as `--mode` values, never as subcommands or positionals.
3. Omit `--mode` for default `summary`, or pass `--mode summary`.

## When to Use

- Monthly chargeback/cost allocation per tenant
- Capacity planning before bundle renewal
- `folders` to identify folders driving a unit's consumption
- `daily` to analyze a tenant × unit's daily trend
- Compare tenant-pool consumption with organization-pool overflow

## Prerequisites

1. Run `uip login status`; if unauthenticated, ask the user to run `uip login` (interactive browser flow).
2. Require organization-admin permission to read account product allocations.
3. For `daily` and `folders`, know the target tenant name and consumable unit code.

## Modes

| Mode | Scope and required flags | Output |
|---|---|---|
| `summary` (default) | All active consumables × all tenants, or one tenant with `--tenant`; no required flags | One row per consumable × tenant; allocation and pool-consumption columns |
| `daily` | One tenant × one unit; requires `--tenant`, `--unit`, `--start-date`, `--end-date` | One row per (date, service) |
| `folders` | One tenant × one unit; requires `--tenant`, `--unit`, `--start-date`, `--end-date` | One row per folder |

## Mode 1: Summary

Run:

```bash
uip platform licenses consumables get --output json
uip platform licenses consumables get --tenant "<TENANT_NAME>" --output json
uip platform licenses consumables get \
  --start-date 2026-04-01 --end-date 2026-05-01 --output json
```

`--end-date` is exclusive; the third command reports all of April. The response is `{"Result":"Success","Code":"LicensesConsumablesSummary","Data":[...]}` with:

| Field | Meaning |
|---|---|
| `code` / `name` | Product code and friendly name |
| `totalUnitsInAccount` | Account purchase total |
| `allocated` | Account-level allocation |
| `consumedFromOrgWithoutTenant` | Unattributable to a tenant; zero with `--tenant` |
| `startDate` / `endDate` | Effective window: bundle window by default, or override range |
| `tenantId` / `tenantName` | Tenant breakdown |
| `consumedFromTenantPool` | Drawn from the tenant's reserved allocation |
| `consumedFromOrgPool` | Drawn from the remaining account pool (overflow) |

Row-shape rules: without `--tenant`, the CLI returns one row per (consumable, tenant); if there is no tenant consumption, the CLI returns a single row per consumable with `tenantId: null`, `tenantName: ""`, and pool columns zeroed; `consumedFromOrgWithoutTenant` may be non-zero. With `--tenant`: one row per consumable for that tenant; consumables with zero tenant activity still appear with zeroed pool columns.

## Mode 2: Daily Breakdown

Run:

```bash
uip platform licenses consumables get \
  --mode daily \
  --tenant "<TENANT_NAME>" \
  --unit AIU \
  --start-date 2026-04-01 \
  --end-date 2026-05-01 \
  --output json
```

The response is `{"Result":"Success","Code":"LicensesConsumablesDaily","Data":[...]}` with `code`, `name`, `tenantId`, `tenantName`, `date`, `service`, and `consumedAmount`. The CLI returns one row per (date, service) inside the range; `date` is `YYYY-MM-DD` and `service` is the emitting service (for example, `orchestrator`, `aicenter`, or `dataservice`). For one day, pass `--start-date <DAY> --end-date <NEXT_DAY>`; equal dates are rejected.

## Mode 3: Folder Breakdown

Run:

```bash
uip platform licenses consumables get \
  --mode folders \
  --tenant "<TENANT_NAME>" \
  --unit AIU \
  --start-date 2026-04-01 \
  --end-date 2026-05-01 \
  --output json
```

The response is `{"Result":"Success","Code":"LicensesConsumablesFolders","Data":[...]}` with `code`, `name`, `tenantId`, `tenantName`, `folderKey`, `folderName`, `parentFolderKey`, `consumedBySelf`, and `processCountSelf`:

- `folderKey` / `folderName`: folder GUID and display name.
- `parentFolderKey`: parent GUID for nested folders; `null` at root.
- `consumedBySelf`: consumption attributed only to this folder, excluding descendants.
- `processCountSelf`: distinct contributing processes in this folder.

The API returns per-folder rows only; aggregate descendants client-side when needed.

## Flag Reference

| Flag | Required in | Default | Notes |
|---|---|---|---|
| `--mode <summary\|daily\|folders>` | All modes | `summary` | Selects output shape |
| `--tenant <name>` | `daily`, `folders` | All tenants | Exact tenant-name match |
| `--unit <code>` | `daily`, `folders` | All consumables | Case-insensitive product code (`AIU`, `aiu`, and `Aiu` match) |
| `--start-date <iso>` | `daily`, `folders` | Bundle window | ISO 8601, such as `2026-04-01` or `2026-04-01T00:00:00Z` |
| `--end-date <iso>` | `daily`, `folders` | Bundle window | ISO 8601, exclusive; stops at 00:00 UTC on this date and must be after `--start-date` |

Date rules:

- Pass `--start-date` and `--end-date` together or omit both; passing only one is rejected.
- Both must be valid ISO 8601. Dates are UTC; a date without a time means 00:00 UTC.
- `--end-date` is exclusive: pass the day after the last wanted day; for one day, pass the next day.
- `--start-date` equal to or after `--end-date` is rejected, including equal dates.
- In `summary`, the range overrides each consumable's bundle window. In `daily` and `folders`, the range is required.

## Error Conditions

| Error | Cause | Resolution |
|---|---|---|
| `Invalid --mode '<value>'.` | Mode is not summary/daily/folders | Use one allowed value |
| `--mode daily requires: --tenant, --unit, --start-date, --end-date.` | Required daily flag(s) missing | Pass all four |
| `--start-date and --end-date must be provided together.` | Only one date flag supplied | Pass both or omit both |
| `Invalid --start-date: '<value>'.` | Date is not valid ISO 8601 | Use `YYYY-MM-DD` or `YYYY-MM-DDTHH:MM:SSZ` |
| `--start-date must be strictly before --end-date.` | Empty or inverted range; equal dates are empty because end is exclusive | Pass the day after the last wanted day; one day uses `--start-date <DAY> --end-date <NEXT_DAY>` |
| `Tenant '<name>' not found in the current organization.` | No exact tenant-name match | Check spelling with `uip login tenant list`; the error lists available tenants |
| `Unit '<code>' is not an active consumable in this organization.` | Code is not consumable or its bundle window is inactive | Choose an available code listed in the error |

## Gotchas

- `summary` reports every active consumable and can be heavy on large accounts; scope with `--tenant` or `--unit` when iterating.
- `--end-date <D>` excludes day `<D>`: April ends at the first day of May, not 30 April; passing 30 April silently lowers the total.
- Without dates, each summary consumable uses its own bundle window, so rows can have different ranges; an override applies one range to all rows.
- With `--tenant`, `consumedFromOrgWithoutTenant` is zero; cross-tenant pool numbers are suppressed, while `consumedFromTenantPool` and `consumedFromOrgPool` are populated.
- `consumedAmount` and `consumedBySelf` are point-in-time totals over the requested range, not running totals; after the window closes, repeating the query returns the same value.
- `--unit` is case-insensitive, but other code references (`tenant licenses set`) are exact-case.
- There is no pagination: `daily` and `folders` return all rows in one response. Consider narrower ranges for large windows or folder counts.
- `folders` is non-recursive: `consumedBySelf` excludes child folders; reconstruct the tree for rolled-up totals.
- `PLTU` appears in both runtime allocation (`tenants licenses get`) and consumables reporting; the code is the same but the reporting axes differ.

## Related

- [Licensing hub](licensing.md) — concepts, product code table, REST fallback
- [Tenant Allocations](tenant-allocations.md) — set the allocations these reports consume from
- [User & Group Licenses](user-licenses-allocations.md) — user-bundle allocation (separate license type)
- [Full CLI command reference](../uip-commands.md)
