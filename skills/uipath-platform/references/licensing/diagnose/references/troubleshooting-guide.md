# Licensing Diagnostic Ladder

Work layer-first, in order, and stop when diagnosis is sufficient. Every command is read-only.

## Step 1: Identify the Layer

Determine the symptom's layer before choosing a command:

```
Account (organization)          totalUnitsInAccount — purchased pool
  └── Tenant allocation         units reserved per tenant   → uip platform tenants licenses
  └── User bundle               per-seat entitlement        → uip platform users licenses / groups rules
        └── Group rule lease     inherited, optional quota
  └── Orchestrator slot         user/robot license slot     → uip or licenses  (separate surface)
```

Tenant allocations and user bundles are separate: unattended jobs use tenant runtime allocation (`UNATT`, `RU`, `PLTU`); a developer opening Studio uses a user bundle (`RPADEVPRONU`). Neither substitutes for the other.

| Symptom | Layer / next step |
|---|---|
| "User can't use <product>", bundle missing for one person | User bundle → Step 3 |
| "Group members don't have their license" | User bundle → group rule → Step 3 |
| "No seats left", "can't assign any more" | Account pool → user bundle → Step 2, then Step 3 |
| "Set the allocation but nothing changed" | Tenant allocation → Step 4, then [failure-modes → Allocation reported success](failure-modes.md#allocation-reported-success-but-units-unchanged) |
| "Code missing from the output" | Tenant allocation → bundle window → [failure-modes → Product code absent](failure-modes.md#product-code-absent-from-get-output) |
| "Can't allocate that product to the tenant" | Tenant allocation → routing → [failure-modes → Code will not route](failure-modes.md#product-code-will-not-route-to-the-tenant) |
| "Report shows zero", "numbers look wrong" | Consumption reporting → [failure-modes → Consumables reads zero or wrong](failure-modes.md#consumables-report-reads-zero-or-wrong) |
| "Totals don't add up to what we bought" | Account pool → [failure-modes → Totals do not reconcile](failure-modes.md#unit-totals-do-not-reconcile) |
| "License slot not assigned in the folder" | Orchestrator slot → [setup-environment.md](../../../orchestrator/setup-environment.md); run `uip or licenses`, not `uip platform` |
| Job Pending/faulted, Studio won't start, robot won't connect | Not established → Step 5; establish entitlement facts, then hand off |

## Step 2: Establish the Account Pool Baseline

Read the purchased pool once from any tenant by running:

```bash
uip platform tenants licenses get "<TENANT_KEY>" --output json
```

| Field | Diagnostic use |
|---|---|
| `totalUnitsInAccount` | Purchased pool; must equal `allocated + availableForAllocation + allocatedAcrossOtherTenants`. Otherwise stop and see [failure-modes → Totals do not reconcile](failure-modes.md#unit-totals-do-not-reconcile) |
| `availableForAllocation` | Units free anywhere; `0` means exhaustion and no tenant can gain units without another losing them |
| `allocatedAcrossOtherTenants` | Units held by other tenants and potential source for this tenant |
| `allocated` | Reserved for this tenant |
| `consumed` | Used subset of `allocated`; lags real-time by minutes |

For seat-based questions, run:

```bash
uip platform users licenses available --output json
```

## Step 3: Walk the User-Bundle Layer

Resolve the person and read actual bundles by running:

```bash
uip platform users licenses get "<USER_EMAIL_OR_NAME_PREFIX>" --output json
```

The resolver uses a starts-with match and requires exactly one hit; pass a full email when a name is ambiguous. Read `source` on every row: `"direct"` means granted by `users licenses set`; `"group"` means leased through a group rule, whose record—not the user's—holds the grant.

| Finding | Meaning / next action |
|---|---|
| Expected code present | Entitlement exists here; continue to Step 5 |
| No rows | User has no bundles: never assigned or a `set` replaced them; check whether a group should grant it |
| Code absent, others present | A prior `users licenses set` replaced direct bundles (it replaces, not merges); confirm intent before re-adding |
| Code present via `group` but product unusable | Entitlement is valid here; continue to Step 5 |

When a group should be the source, run:

```bash
uip platform groups rules get --output json
uip platform groups rules details "<GROUP_NAME>" --output json
```

For `details`, check in this order:

1. The code is in `Data.Bundles[].Code`; if absent, `groups rules set` replaced the rule and dropped bundles absent from its input.
2. Whether the bundle's `Quota` is non-null and `CurrentUsage` has reached it; it caps members holding the bundle, and members beyond it do not get a lease.
3. Whether the user's row in `Data.Users` has `Orphan: true`; orphaned rows consume a lease until the rule is re-applied or the user is fully removed.
4. Whether `Data.UseExternalLicense` is set; it is informational and set outside these commands — do not treat it as a grant you can change here.

Rule metadata, bundles, and member leases are all in the JSON envelope on stdout. `Pagination` counts users; page through `Data.Users` while `Pagination.HasMore` is true. See [the group details example](../../user-licenses-allocations.md#drill-into-one-group).

## Step 4: Walk the Tenant-Allocation Layer

Run:

```bash
uip platform tenants licenses get "<TENANT_KEY>" --output json
```

Compare against what the user believes they set:

| Observation | Interpretation |
|---|---|
| `allocated` differs from the input file | `set` did not apply or targeted another tenant; see [failure-modes → Allocation reported success](failure-modes.md#allocation-reported-success-but-units-unchanged) |
| `allocated` matches, but the user expected it higher | `quantity` is absolute, not additive; it replaced the old value |
| Set code absent from output | Bundle window or unrouted code; see [failure-modes → Product code absent](failure-modes.md#product-code-absent-from-get-output) |
| Unincluded code retains its old value | Correct: `set` is an overlay; omitted codes keep their quantity |
| `consumed` > 0 but `allocated` is below it | Over-committed: jobs use more than the new reservation; flag explicitly |
| `availableForAllocation: 0` | Pool exhausted; the increase was impossible, not merely rejected |

## Step 5: Decide Whether Licensing Is the Cause

For Job Pending/faulted, Studio-unlicensed, or robot-connection symptoms, licensing is only a hypothesis. Establish and record, then stop:

1. Relevant layer: unattended job → tenant allocation; Studio/attended → user bundle; folder-scoped robot slot → `uip or licenses`.
2. Whether the entitlement exists there, with command output as evidence.
3. Whether `availableForAllocation` or a quota was exhausted at the time. A current snapshot cannot prove state during an incident older than 24 hours.

Then:

- **Entitlement genuinely absent:** licensing is the cause. Present the layer and evidence, recommend the exact `set` command, and do not run it.
- **Entitlement present:** exclude licensing, say so, hand the runtime causal chain to `uipath-troubleshoot`, and pass along gathered evidence so it is not re-fetched.
- **CLI cannot tell:** use the License Resource Manager / License Accountant REST APIs ([licensing.md → REST API Fallback](../../licensing.md#rest-api-fallback)) or the portal. State which was used and why the CLI was insufficient.
