# SDK Reference Protocol

The installed `@uipath/uipath-typescript` package is authoritative. This folder contains only knowledge the package cannot carry; read everything else from `node_modules`.

## Where to look things up

| Need | Source (inside `node_modules/@uipath/uipath-typescript/`) |
|---|---|
| Available subpaths | `ls dist/` — each directory is an import subpath: `@uipath/uipath-typescript/<dir>` |
| Subpath exporting a class | `grep -l "class <Name>" dist/*/index.d.ts` |
| Signatures, params, returns, examples | `dist/<subpath>/index.d.ts` and its full JSDoc; call only members not tagged `@internal` (rule 5) |
| Per-method OAuth scopes | `docs/oauth-scopes.md` (shipped with newer SDK versions; fallback: [../oauth-scopes.md](../oauth-scopes.md) § Per-method scope lookup) |
| Types, enums, option interfaces | The service class's `dist/<subpath>/index.d.ts`; use `import type` for type-only imports |
| Introduction version when absent locally | `release-metadata.json` (see *When a capability is missing from the installed types*) |

Rules:

1. Before calling a service not used in this session, Read its `dist/<subpath>/index.d.ts`.
2. If `node_modules` is absent, run the install step first (the app cannot build without it — see the scaffold workflow).
3. NEVER guess or recall method names, signatures, or scopes; SDK versions differ and the installed package is the contract.
4. Task-level scope **bundles** and widget scopes: [../oauth-scopes.md](../oauth-scopes.md). Cross-service traps and server-side behavior not expressible in types are in this folder's per-domain files.
5. **Call only methods that are NOT tagged `@internal`.** Ignore such methods when selecting an API. An `@internal` **type** already exposed by a public method's signature may be referenced; this rule restricts calling **methods**.
6. If an expected capability is absent from the installed `.d.ts`, do not call it impossible or invent it; resolve the SDK version via *When a capability is missing from the installed types*.

## When a capability is missing from the installed types

A needed subpath, service class, or method absent from the installed `.d.ts` may require a newer SDK. Resolve its upgrade version from **`release-metadata.json`**, which maps every public capability to its introduction version:

- Installed: `node_modules/@uipath/uipath-typescript/release-metadata.json` (matches the installed version).
- Latest: `https://unpkg.com/@uipath/uipath-typescript@latest/release-metadata.json` (for capabilities newer than installed).

Find the service by `name` in `services`, then its method by `name` in that service's `methods`. **Every public service and method is listed**, so absence from the file means it does not exist — there is no inheritance to apply. Then:

1. **Present in the installed `.d.ts`** → use it (this flow does not apply).
2. **Entry has `since: V` and no `deleted`, but is absent locally** → tell the user: *"`<capability>` requires `@uipath/uipath-typescript` ≥ `V`; installed is `<version>` — upgrade to use it."*
3. **`since: null`** → baseline, shipped before tracking and present in every tracked version; local absence means the install is older than tracking or corrupt—advise reinstall / upgrade to latest.
4. **Entry has `deleted: D`** → it was removed in `D`; tell the user it is gone as of `D` and use `replacedBy` if present. Do not call it. (No entry sets `deleted` today.)
5. **Absent from the latest file entirely** → it does not exist in the SDK; do not fabricate it. Route to the correct skill or tell the user it is unavailable.
6. **Latest file cannot be fetched (offline / no network)** → read the installed `release-metadata.json`; if it also lacks the capability, tell the user it is not in their installed SDK and may need a newer version—point them to the changelog or `npm view @uipath/uipath-typescript`.

Name the exact `since` when present; never silently build a lesser version or guess a number.

## Version history (frozen)

<!-- FROZEN: historical "requires SDK >= x.y.z" minimums, snapshot at the release-metadata.json cutover. Do NOT add NEW version gates here — from now on a capability's introduction version lives ONLY in the SDK's release-metadata.json (resolved via the fallback above). This table is a frozen convenience for pre-cutover minimums; release-metadata.json is authoritative. -->

Pre-cutover minimums (authoritative source: `release-metadata.json`):

| Capability | Min SDK |
|---|---|
| `agents`, `agent-memory`, `traces`, `governance` subpaths (Insights RTM) | 1.4.1 |
| Agents Insights aggregates — `getSummary`, `getTopErrorCount`, `getTopConsumption`, `getIncidentDistribution`, `getUnitConsumptionSummary` | 1.5.0 |
| AgentTraces governance — `getGovernanceDecisions`, `getGovernanceSummary` | 1.5.1 |
| `EntityFieldDataType.MULTILINE_MAX` | 1.5.2 |
| Maestro analytics on `MaestroProcesses` / `Cases` — `getTop*`, `getInstanceStatusTimeline`, `getElementStats`, `getInstanceStats`, `getIncidentsTimeline` | 1.3.9 to 1.5.1 by method — see `release-metadata.json` |
| `Notifications` service | 1.5.1 |

## Anti-patterns

### Never import service classes from the package root

Service classes are available only through subpath imports; root-level imports fail at build time. Import, for example, `Entities` from `@uipath/uipath-typescript/entities`, not `@uipath/uipath-typescript`.

### Never use the deprecated dot-chain access pattern

Do not use `sdk.entities.getAll()`. Instantiate the service with constructor dependency injection: `const entities = new Entities(sdk); const items = await entities.getAll();`.

### Never call methods tagged `@internal`

Published types may retain `@internal` methods, but they are unsupported, undocumented plumbing that may change or disappear without a version bump. Visibility in `dist/<subpath>/index.d.ts` does not make a method callable API; select a public method instead. Referencing an unavoidable `@internal` **type** in a public method signature is fine; this rule concerns calling `@internal` **methods**.
