# Tenant License Allocations

Allocate account-pool license units (`UNATT`, `RU`, `PLTU`, `NONPR`, etc.) to tenants and inspect reserved and consumed units. For options, run `uip platform tenants licenses get --help` or `... set --help`.

## When to Use

Use for new-tenant provisioning, cross-tenant rebalancing, auditing `allocated` versus `consumed`, or temporarily increasing CI/CD capacity.

## Prerequisites

1. Verify authentication with `uip login status`; if needed, ask the user to run `uip login` (interactive browser flow).
2. Require org-admin permission to allocate licenses.
3. Obtain the target tenant GUID with `uip or settings list --tenant <name>` or from the Automation Cloud portal.

## Commands

- `uip platform tenants licenses get <tenant-key>` — read allocation, availability, and consumption by product code.
- `uip platform tenants licenses set <tenant-key> --input <path>` — overlay product quantities on existing service licenses.

## Step 1: Inspect Current Allocation

Run:

```bash
uip platform tenants licenses get <TENANT_KEY> --output json
```

The result contains one row per product in an active interval (current time between `startDate` and `endDate`):

```json
{
  "Result": "Success",
  "Code": "TenantLicenses",
  "Data": [{
    "code": "PLTU",
    "name": "Platform Units",
    "allocated": 300,
    "availableForAllocation": 4700,
    "allocatedAcrossOtherTenants": 0,
    "totalUnitsInAccount": 5000,
    "consumed": 50,
    "startDate": "2023-11-14T22:13:20.000Z",
    "endDate": "2027-09-15T18:40:00.000Z"
  }]
}
```

`allocated` is reserved for this tenant; `availableForAllocation` is free in the account pool; `allocatedAcrossOtherTenants` is reserved for other tenants; `totalUnitsInAccount` is the purchase total and equals `allocated + availableForAllocation + allocatedAcrossOtherTenants`; `consumed` is used by running jobs and is a subset of `allocated`; `startDate` and `endDate` are the bundle window in ISO 8601.

## Step 2: Prepare the Input File

Create a JSON array of absolute target quantities:

```json
[
  {"code": "UNATT", "quantity": 10},
  {"code": "PLTU", "quantity": 500}
]
```

Validate that `code` is a non-empty string, `quantity` is a finite non-negative number (zero is allowed), and every `code` already exists on the tenant's current service licenses.

## Step 3: Apply the Allocation

**Diagnosing, not fixing? Stop here.** Do not run `set`, even to reproduce the user's command. It mutates state and destroys evidence; an apparently disconnected or unauthenticated CLI is not permission to try it. Read `get`, cite the semantics in [Gotchas](#gotchas) and `set --help`, and let the user authorize a fix.

Run:

```bash
uip platform tenants licenses set <TENANT_KEY> --input ./delta.json --output json
```

Overlay semantics (`mergeProducts`):
1. CLI reads the tenant's current per-service allocation
2. For each input entry, the listed `quantity` replaces the current value for that `code`
3. Codes already on the tenant but **not** in the input keep their current quantity
4. The CLI auto-routes each code to the service license that owns it (orchestrator, dataservice, etc.)
5. Re-running the same input is idempotent — safe to retry

The result contains one row per product per touched service license, including `serviceType`, `code`, `name`, and `quantity`:

```json
{
  "Result": "Success",
  "Code": "TenantLicensesSet",
  "Data": [
    {"serviceType": "orchestrator", "code": "UNATT", "name": "Unattended Robot", "quantity": 10},
    {"serviceType": "orchestrator", "code": "PLTU", "name": "Platform Units", "quantity": 500}
  ]
}
```

## Step 4: Verify

Run `get` again and confirm `allocated` matches the input:

```bash
uip platform tenants licenses get <TENANT_KEY> --output json
```

---

## Error Conditions

| Error | Cause | Resolution |
|---|---|---|
| `No service licenses found for tenant '<key>'` | Wrong tenant GUID or no provisioned services | Verify the key with `uip or` or the portal. |
| `Cannot route product code(s) for tenant '<key>': <code>` | Code is absent from the tenant's service licenses | Add the SKU in the UiPath portal, then re-run `set`; the CLI cannot introduce codes. |
| `Ambiguous routing for tenant '<key>': '<code>' (matches service types: ...)` | Code exists on multiple service licenses | Resolve the duplicate in the portal or via support, then retry. |
| `Invalid input JSON. "quantity" must be a finite, non-negative number.` | Invalid input file | Fix the JSON; `quantity` must be ≥ 0. |
| `Error connecting to the License Resource Manager.` | Expired authentication or network issue | Re-run `uip login`. |

---

## Gotchas

- **Never run `set` while diagnosing.** Reproducing the user's `set` still mutates and overwrites the state being explained. See [Step 3](#step-3-apply-the-allocation).
- **`quantity` is absolute, not delta.** `{"code":"UNATT","quantity":5}` sets the tenant to 5; run `get` first to determine the starting value.
- **Codes are overlay, not replace.** Omitted existing codes retain their quantities; include a code with `quantity: 0` to zero it.
- **Cannot add new product codes.** Provision a missing SKU, such as `AIU`, through the portal before running `set`.
- **`availableForAllocation: 0`** means the pool is exhausted; to allocate more to this tenant, first reduce another tenant's allocation or purchase additional units.
- **`consumed` lags real-time.** It reflects accountant-side aggregation and may take minutes after a job completes.
- **Bundle window matters.** `get` excludes products outside the active interval; an expired bundle does not appear even if historically `allocated > 0`.

---

## Related

- [Licensing hub](licensing.md) — concepts, product code table, REST fallback
- [User & Group Licenses](user-licenses-allocations.md) — per-user/group bundle assignment, separate from tenant allocation
- [Consumables Report](consumables-report.md) — consumption drawn from tenant pools
- [Setup Environment](../orchestrator/setup-environment.md) — `uip or licenses toggle` for Orchestrator-scoped slot assignment
