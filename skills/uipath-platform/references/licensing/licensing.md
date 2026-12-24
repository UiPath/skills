# Licensing (`uip platform`)

Manage UiPath organization licensing: tenant allocations, user/group bundles, consumables, user consumption and top-ups, and folder outcome billing. For options, run `--help` (for example, `uip platform tenants licenses get --help`).

## Common Flags

- `--organization <account-id>`: all commands; override the organization account GUID (default: current login organization).
- `--output json`: all commands; emit structured JSON and always use for programmatic parsing.
- `--input <path>`: `set` commands; read the command-specific JSON body.
- `--limit <n>`: `groups rules` list and `users usage list`; maximum results, default 50.
- `--offset <n>`: `groups rules` list and `users usage list`; results to skip, default 0.
- `--sort-by <field>`: `groups rules` list and `users usage list`; sort field, such as `name` or `email`.
- `--sort-order <Asc|Desc>`: `groups rules` list requires exact, case-sensitive `Asc` or `Desc`; `users usage list` accepts `asc`/`desc`, case-insensitive.

All commands emit `{Result, Code, Data, ...}`. `Code` identifies the payload (`TenantLicenses`, `UserLicensesSet`, `GroupRules`, `LicensesConsumablesSummary`, `UserUsageList`, `TopUpStarted`, `TenantFolderOutcomeBilling`, etc.). Paginated commands add `Pagination`; increment `--offset` by `--limit` until `Returned < Limit`.

Save responses by redirecting stdout only: `uip platform ... --output json > available.json`. Keep diagnostic logs separate from JSON; capture stderr separately when needed (`2> details.err`). `groups rules details` returns rule metadata, `Data.Bundles`, and `Data.Users` in the envelope, with no separate rule summary on stderr. Each artifact must be one raw, independently parseable envelope, never assembled from other command output.

## Workflow References

- **Tenant Allocations:** [tenant-allocations.md](tenant-allocations.md) — `tenants licenses get/set`; allocate license units to tenant pools.
- **User & Group Licenses:** [user-licenses-allocations.md](user-licenses-allocations.md) — `users licenses get/set/available`, `groups rules get/details/set`; direct or group-rule bundle assignment.
- **Consumables Report:** [consumables-report.md](consumables-report.md) — `licenses consumables get --mode {summary,daily,folders}`. `get` is mandatory; `summary`, `daily`, and `folders` are `--mode` values, not subcommands; there is no `licenses summary` verb.
- **User Usage & Top-ups:** [user-usage-topups.md](user-usage-topups.md) — `users usage list/get`; `users top-ups create/get` (admin grant with auto-resolved pool and async job); `users top-ups request` (self-service: notified, auto-granted, or refused with a 422 outcome).
- **Folder Outcome Billing:** [folder-outcome-billing.md](folder-outcome-billing.md) — `tenants folder-outcome-billing get/set`; per-folder Fully Loaded Transactions switch; `set` requires `Platform.FltEligible`.
- **Diagnose:** [diagnose/CAPABILITY.md](diagnose/CAPABILITY.md) — symptom-first triage for entitlement gaps, ineffective allocations, and incorrect reports; layer-first ladder and failure-mode lookup.

## Key Concepts

### License Hierarchy

```
Account (organization)
  +-- Total units in account (purchased pool)
        +-- Tenant allocations         Reserved per tenant from account pool
        |     +-- Tenant pool consumption    Jobs consume from tenant reservation
        |     +-- Org pool consumption       Jobs overflow to remaining account pool
        +-- User bundles               Per-seat licenses (RPA Developer, Attended, etc.)
              +-- Direct assignment    Allocated to a specific user
              +-- Group rule lease     Inherited from a group rule with optional quota
```

Tenant allocations and user bundles are separate license types. Unattended jobs use a tenant's runtime allocation (`UNATT`, `RU`, `PLTU`); Studio login uses a user bundle (`RPADEVPRONU`).

### Product Codes

Product codes are CLI SKUs; `friendlyName()` maps these to readable names:

| Code | Friendly Name | Type |
|------|---------------|------|
| `RU` | Robot Units | Runtime |
| `AIU` | AI Units | Consumable |
| `AGU` | Agent Units | Consumable |
| `PLTU` | Platform Units | Runtime/consumable |
| `TEU` | Test Execution Units | Runtime |
| `UNATT` | Unattended Robot | Runtime |
| `UNATT-HOSTING` | Unattended Hosting Robot | Runtime |
| `NONPR` | NonProduction Robot | Runtime |
| `TAUNATT` | Test Automation Unattended Robot | Runtime |
| `APPTESTR` | App Test Robot | Runtime |
| `HEAL` / `HEALTEST` | Heals / Test Heals | Consumable |
| `SPR` | ScreenPlay Runs | Consumable |
| `FCCU` | Financial Crimes Units | Consumable |
| `MRSU` | Medical Record Summarization Units | Consumable |
| `LU` | Lending Units | Consumable |
| `DSU` | Data Service Units | Consumable |
| `PERFTEST` / `PERFTEST-RUNTIME` | Performance Testing | Runtime |

User-bundle codes (for example, `RPADEVPRONU`, `ATTUNU`, `TSTNU`) are not in `friendlyName`; they pass through unchanged. Unknown codes are returned verbatim, not treated as errors.

### Behavior Details

- `users licenses get` tags each row with `source` for direct versus group-lease assignment. See [user-licenses-allocations.md](user-licenses-allocations.md).
- `groups rules set` accepts optional `quota` per entry. See [user-licenses-allocations.md](user-licenses-allocations.md).
- Each consumable has its own bundle window; `--start-date`/`--end-date` overrides it. See [consumables-report.md](consumables-report.md).
- `tenants licenses set` is an idempotent overlay, not a delta. See [tenant-allocations.md](tenant-allocations.md).
- Per-user consumption (`users usage list/get`) is percent-of-pool (`null` = N/A, `0` = unused). The CLI resolves the top-up source pool (`PLTU`, else `AGU`); callers never choose it. See [user-usage-topups.md](user-usage-topups.md).
- Self-service outcomes `NotificationSent` and `AutoGranted` succeed. `NotEligible`, `NoActiveDistribution`, `AlreadyGranted`, and `AllowanceAvailable` are refusals (422) that do not clear on retry. See [user-usage-topups.md](user-usage-topups.md).
- Outcome-billing `get` works without `Platform.FltEligible`; `set` is a per-folder write and requires it. See [folder-outcome-billing.md](folder-outcome-billing.md).

## REST API Fallback

When the CLI lacks an operation, call the License Resource Manager / License Accountant APIs through `uip api` (for example, `uip api "<SERVICE_PATH>" --output json`). Never extract the access token.

## Related

- **Orchestrator licenses:** `uip or licenses` covers Orchestrator-scoped license toggles (license slots assigned to user/robot pairs in folders). See [Setup Environment](../orchestrator/setup-environment.md).
- **Tenant settings:** `uip or settings` covers operational settings (timezone, alerts, trigger behavior), not licensing. See [Tenant Admin](../orchestrator/tenant-admin.md).
- **Full CLI command reference:** [uip-commands.md](../uip-commands.md)
