# Failure Modes — Licensing

Match each symptom to its pattern, then follow the investigation steps. For a CLI error already in hand, use the owning workflow guide's `Error Conditions` table: [tenant-allocations.md](../../tenant-allocations.md#error-conditions), [user-licenses-allocations.md](../../user-licenses-allocations.md#error-conditions), [consumables-report.md](../../consumables-report.md#error-conditions).

Investigation commands are read-only. Never run a `set` while diagnosing.

---

## Allocation Reported Success But Units Unchanged

**Symptom:** `tenants licenses set` succeeded, but `get` shows old or unexpected numbers.

**Causes:**
1. `quantity` is absolute, not a delta, so `5` set the tenant to 5 rather than adding 5
2. Omitted codes retain prior quantities because `set` overlays rather than replaces
3. The wrong tenant was targeted
4. The value did apply, but a bundle window caused `get` to omit the row
5. Only some input codes routed; the rest were rejected per-code

**Investigation:**
1. Run `uip platform tenants licenses get "<TENANT_KEY>" --output json`.
2. Request the exact input file and diff its codes against `get`: an absent input code is expected unchanged; a present but unchanged code is the failure.
3. Confirm the `set` tenant key matches the inspected tenant.
4. For a missing rather than unchanged code, use [Product code absent from get output](#product-code-absent-from-get-output).

**Fix:** Cause 1 → re-issue with the intended absolute total. Cause 2 → explicitly include the code with `quantity: 0` to zero it out. Cause 3 → re-issue for the correct tenant. Cause 4 → use the window pattern below. Cause 5 → use the routing pattern below. Present the corrected `set` command; do not run it.

---

## Product Code Absent From `get` Output

**Symptom:** A purchased, allocated product is absent from `tenants licenses get`.

**Causes:**
1. The bundle window is inactive (`get` returns only products whose active interval contains the current time; expired bundles are hidden even with historical `allocated > 0`)
2. The code was never provisioned on this tenant's service licenses
3. The SKU is not on the account

**Investigation:**
1. Run `uip platform tenants licenses get "<TENANT_KEY>" --output json`; each returned row's `startDate` / `endDate` shows the account's current active interval.
2. Check the code on another tenant: present elsewhere means provisioned on the account, absent on this tenant.
3. Attempting allocation surfaces a routing error naming the cause; use the next pattern rather than guessing.

**Fix:** Cause 1 → ask about renewal or the window; the CLI cannot extend it. Causes 2 and 3 → provision the SKU through the portal first; `set` cannot introduce a code. In all three cases, state that this is a provisioning action outside the CLI.

---

## Product Code Will Not Route To The Tenant

**Symptom:** `tenants licenses set` fails because a code cannot route or routing is ambiguous.

**Causes:**
1. The code is absent from the tenant's service licenses (`set` adjusts existing codes only)
2. It exists on multiple tenant service licenses, making the target ambiguous

**Investigation:**
1. Run `uip platform tenants licenses get "<TENANT_KEY>" --output json`; an absent code cannot be routed by `set`.
2. Distinguish "cannot route" (absent) from "ambiguous routing" (duplicated across service types); the error names the involved service types.

**Fix:** Cause 1 → provision the SKU on the tenant through the portal, then re-run `set`. Cause 2 → resolve the duplicate in the portal or through support; the CLI cannot disambiguate. Neither is CLI-fixable—say so plainly instead of retrying.

---

## User Lacks A Bundle They Should Hold

**Symptom:** A person cannot use a product others can, or lost prior access.

**Causes:**
1. No direct grant or covering group rule
2. A later `users licenses set` replaced direct bundles and revoked omitted ones
3. A `groups rules set` replaced the group rule and dropped the bundle for all members
4. The group-rule `quota` is full
5. The member's group row is `orphan: true` (lease consumed but ineffective)
6. Account seats are exhausted

**Investigation:**
1. Run `uip platform users licenses get "<USER_EMAIL>" --output json`; inspect each row's `source` (`direct` or `group`) and `leasedAt`.
2. If the code is absent, run `uip platform groups rules details "<GROUP_NAME>" --output json`; inspect entitled codes and `Quota` / `CurrentUsage` in `Data.Bundles`, then the member's `Orphan` flag in `Data.Users`.
3. Run `uip platform users licenses available --output json` to check seats.
4. Compare `leasedAt` on surviving bundles; identical timestamps suggest a bulk `set` replaced prior grants.

**Fix:** Cause 1 → assign directly or add the user to the group. Cause 2 → re-issue `users licenses set` with the **full** intended bundle list. Cause 3 → re-issue `groups rules set` with the full rule. Cause 4 → raise quota or grant directly. Cause 5 → re-apply the rule or fully remove the departed user to release the lease. Cause 6 → free or purchase seats. Present the command; do not run it.

---

## Consumables Report Reads Zero Or Wrong

**Symptom:** A consumption report is zero or differs from the user's expectation.

**Causes:**
1. Aggregation lag leaves `consumed` and consumable totals minutes behind job completion
2. Without `--start-date`/`--end-date`, each consumable uses its own bundle window
3. Under `--tenant`, `consumedFromOrgWithoutTenant` is deliberately zero and only tenant-pool/org-pool figures populate
4. `folders` mode makes `consumedBySelf` exclude child folders
5. `consumedAmount` and `consumedBySelf` are totals over the requested range, not running totals
6. The code is not an active consumable in this organization, or is a runtime code
7. A scoped figure is compared with an account-wide expectation

**Investigation:**
1. Run with an explicit shared window:
   ```bash
   uip platform licenses consumables get --mode summary \
     --start-date "<YYYY-MM-DD>" --end-date "<YYYY-MM-DD>" --output json
   ```
2. Run once with `--tenant` and once without; attribute differences to suppression rather than missing consumption.
3. For daily data, run with all four flags: `--mode daily --tenant <T> --unit <CODE> --start-date <D> --end-date <D+1>`. `--end-date` is exclusive; equal dates are rejected.
4. Confirm the unit is consumable. Runtime codes (`UNATT`, `RU`, `TEU`) are allocated, not consumed; `PLTU` appears on both axes and commonly causes confusion.
5. In `folders` mode, sum child folders before comparing with a tenant total.

**Fix:** Cause 1 → re-query after the lag; do not report zero as fact. Causes 2, 3, 5, and 7 → explain that the number is correct and the comparison is not. Cause 4 → reconstruct and roll up the tree. Cause 6 → choose a code from the CLI's returned list.

---

## Unit Totals Do Not Reconcile

**Symptom:** Allocated plus available does not match the believed purchase total.

**Causes:**
1. Other tenants' reserved units were omitted
2. Bundle windows differ
3. Consumption was compared with allocation (`consumed` is a subset of `allocated`, not an addend)
4. Separate license pools were conflated (tenant runtime units and per-seat user bundles never sum)
5. `orphan: true` group rows hold ineffective leases

**Investigation:**
1. Run `uip platform tenants licenses get "<TENANT_KEY>" --output json` and verify per code: `totalUnitsInAccount = allocated + availableForAllocation + allocatedAcrossOtherTenants`. If it holds, arithmetic is correct and the expectation needs correction.
2. Enumerate every tenant to account for `allocatedAcrossOtherTenants`.
3. For seats, run `uip platform users licenses available --output json` and count group leases through `groups rules details`, including orphaned rows.

**Fix:** Causes 1–4 → explain the identity using the user's numbers; no change is needed. Cause 5 → re-apply the rule or remove departed users to release leases. If the identity genuinely fails, the CLI cannot explain it: escalate to the portal or the License Resource Manager REST API and say so.

---

## Reported As Licensing, Caused Elsewhere

**Symptom:** A runtime failure is attributed to licensing: a job stays Pending, Studio starts unlicensed, or a robot will not connect.

**Cause:** The checked licensing layer is not the runtime path's layer, or licensing is uninvolved.

**Investigation:**
1. Map the path: unattended job → tenant allocation (`UNATT`, `RU`, `PLTU`); Studio/attended → user bundle (`RPADEVPRONU`, `ATTUNU`); folder-scoped robot slot → `uip or licenses`, a different surface.
2. Confirm presence or absence only at that layer and capture the output as evidence.
3. A current snapshot cannot prove entitlement during an incident older than 24 hours.

**Fix:** If entitlement is absent, licensing is causal; present the layer, evidence, and recommended `set`. If present, exclude licensing and hand the causal chain plus gathered evidence to `uipath-troubleshoot` without re-fetching it. Stop investigating licensing once entitlement is confirmed present.
