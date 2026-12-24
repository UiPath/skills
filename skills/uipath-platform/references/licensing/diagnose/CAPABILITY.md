# Diagnose — Investigate Licensing State Failures

Diagnose licensing symptoms via `uip platform`: entitlement gaps, ineffective allocations, and incorrect consumption reports.

> **Context and boundary.** Diagnose follows Operate when access, allocation, or reporting is wrong. It diagnoses licensing state—what layer holds (or fails to hold) an entitlement and why a command differs from expectations—not runtime faults that merely mention a license (a job stuck Pending, Studio failing to start, a robot not connecting). For those the licensing layer is one hypothesis among many — establish entitlement facts here, then hand the runtime causal chain to `uipath-troubleshoot`. Fixes—`tenants licenses set`, `users licenses set`, and `groups rules set`—are Operate mutations requiring explicit user consent after root-cause analysis.
>
> **Inherits universal rules from [SKILL.md](../../../SKILL.md).** Use `uip platform ... --output json` for all diagnostic reads.

## When to use this capability

Use for missing user/group bundles; unchanged units after `tenants licenses set`; absent product codes; totals that do not reconcile with the purchased pool; zero or unexpected consumables; allocations whose codes will not route to a tenant; or deciding whether licensing caused an access failure before escalation.

## Critical rules

1. **Diagnose reads; Operate mutates.** Never run a `set` while diagnosing, including the user's reproduction command or in an apparently disconnected or unauthenticated CLI. A `set` overlays and can destroy prior-state evidence; credentials may resolve and mutate production. Read first, present findings, and let the user authorize the fix. Explain a `set` with `get`, documented semantics, or `set --help`—never execute it.
2. **Identify the layer before running anything.** Licensing has four independent layers; use [troubleshooting-guide.md](references/troubleshooting-guide.md#step-1-identify-the-layer). A wrong-layer answer is unreliable.
3. **Read `get` before reasoning about `set`.** `quantity` is absolute, not a delta; absent codes retain their current value. Starting state distinguishes an ineffective set from an intentional no-op.
4. **Treat an absent row as a window question first.** `tenants licenses get` returns only products whose active interval contains the current time; absent ≠ never allocated.
5. **Account for lag.** `consumed` and consumables totals are minutes behind job completion. Never conclude "nothing ran" from a fresh zero.
6. **Do not infer undocumented seat-consumption semantics.** State when reconciliation lacks a written rule and fall back to the portal or REST APIs.
7. **Redact private data.** Do not expose tenant URLs, account GUIDs, user emails, or tokens in summaries.

## Workflow

| Journey | Read |
|---|---|
| Triage a licensing symptom (sequential ladder) | [references/troubleshooting-guide.md](references/troubleshooting-guide.md) |
| Recognize a known failure pattern (lookup) | [references/failure-modes.md](references/failure-modes.md) |

## Common tasks

| I need to... | Read |
|---|---|
| Work out which licensing layer owns the symptom | [troubleshooting guide → Step 1](references/troubleshooting-guide.md#step-1-identify-the-layer) |
| Investigate why a user lacks a bundle | [troubleshooting guide → Step 3](references/troubleshooting-guide.md#step-3-walk-the-user-bundle-layer) |
| Diagnose an allocation that did not take effect | [failure modes → Allocation reported success but units unchanged](references/failure-modes.md#allocation-reported-success-but-units-unchanged) |
| Explain a product code missing from `get` | [failure modes → Product code absent from get output](references/failure-modes.md#product-code-absent-from-get-output) |
| Diagnose a zero or unexpected consumables figure | [failure modes → Consumables report reads zero or wrong](references/failure-modes.md#consumables-report-reads-zero-or-wrong) |
| Explain why a code will not route to a tenant | [failure modes → Product code will not route](references/failure-modes.md#product-code-will-not-route-to-the-tenant) |
| Reconcile seats against the purchased pool | [failure modes → Unit totals do not reconcile](references/failure-modes.md#unit-totals-do-not-reconcile) |
| Decide whether licensing is the cause at all | [troubleshooting guide → Step 5](references/troubleshooting-guide.md#step-5-decide-whether-licensing-is-the-cause) |

## Anti-patterns

- **Never re-run or test with the user's failed `set`.** Quote it, do not execute it, and do not treat an offline or unauthenticated environment as safe. `users licenses set` replaces direct bundles; `groups rules set` replaces the whole rule and can silently revoke entitlements.
- **Never conclude "no license" from the user-bundle layer alone.** Unattended runtime comes from the tenant allocation, not a user bundle; these are separate license types.
- **Never interpret a fresh `consumed: 0` as proof no work ran.** Check the window and aggregation lag.
- **Never compare a scoped consumables figure with an account-wide one.** Under `--tenant`, `consumedFromOrgWithoutTenant` is suppressed to zero by design.
- **Never claim a group member holds a bundle without checking `orphan`.** Orphaned rows still consume a lease until the rule is re-applied.
- **Never guess a tenant key or bundle code.** Resolve each first; the resolver requires exactly one match.

## References

### Diagnose-scoped

- [troubleshooting-guide.md](references/troubleshooting-guide.md) — layer-first triage ladder
- [failure-modes.md](references/failure-modes.md) — recurring failure patterns

### Cross-capability

- [licensing.md](../licensing.md) — license hierarchy, product codes, response envelope
- [tenant-allocations.md](../tenant-allocations.md) — tenant layer commands, field reference, error table
- [user-licenses-allocations.md](../user-licenses-allocations.md) — user/group layer commands, code resolution, error table
- [consumables-report.md](../consumables-report.md) — consumption modes, flag reference, error table
- [../../orchestrator/setup-environment.md](../../orchestrator/setup-environment.md) — `uip or licenses`, the Orchestrator license-slot layer
