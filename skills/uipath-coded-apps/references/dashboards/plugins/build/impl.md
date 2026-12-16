# Dashboard Build Plugin

Docs, state, pre-warm, and background `uip login status` have already been loaded or fired per CAPABILITY.md. Login is needed only during build (Phase 1), not planning; the user is waiting for the plan.

## Rules

1. **Make zero tool calls between the user request and plan.** Everything internal runs in the parallel blast; the first visible response is the plan.
2. **Make zero tool calls between plan and build confirmation.** This gate is pure text: never use the question/option tool because it suppresses plan rendering. End with confirm/change affordances; ask OAuth details only after approval (Phase 3).
3. **Build in a subagent when available, otherwise inline (Phase 4).** After confirmation print one `Building…` line. Automatically use the host sub-task mechanism (for example, Claude Code `Task`, or its Codex/Gemini equivalent) when available, hiding commands, events, tsc/npm output, and retries; relay its milestone block. Without one, run the identical build inline. Subagent use is optional.
4. Never read `build-dashboard.mjs`; it documents everything.
5. Never explore directories with `ls`, `find`, `dir`, `Get-ChildItem`, or `tree`.
6. **Always use the compiler.** Author pure-metadata `intent.json` plus one `metrics/<name>.ts` per metric, then run `build-dashboard.mjs intent.json`. Never hand-write `src/metrics/`, `src/dashboard/`, or a bespoke React app and run `npm run build` directly, including T3, governance (`AgentTraces.getGovernance*`), job routing/classification (`ProcessType` filters), and detail/row-link dashboards. Hand-edited `src/` is valid only in an already-**ejected** project (CAPABILITY.md § Regimes), never a fresh build.

## Phase 1 — Preflight (read the background login-status result now)

Read the already-fired `uip login status --output json` result and extract:

- `orgName` ← `Data.Organization`
- `tenantName` ← `Data.Tenant`
- `cloudUrl` ← `Data.BaseUrl`

Verify `Data.Status === "Logged in"`; otherwise stop and tell the user to run `uip login`. This is deferred until build time.

### Derive apiUrl from cloudUrl

| cloudUrl | apiUrl |
|---|---|
| `https://cloud.uipath.com` | `https://api.uipath.com` |
| `https://<PREFIX>.uipath.com` | `https://<PREFIX>.api.uipath.com` |

Insert `api.` before `uipath.com`, except `cloud.uipath.com` → `api.uipath.com`. Pre-warm is already running in relative `<ROUTING_NAME>`; do not re-fire it.

## Phase 2 — Plan (output this now, zero tool calls)

Classify every metric with `tier-resolution.md` and `capability-registry.json`. Before writing the plan, apply all three checks in `tier-resolution.md § SDK validation` to every requested metric. Each planned metric must resolve in memory to an SDK service-reference method. Refuse metrics without an SDK path inline (strikethrough plus an alternative). Do not write `intent.json` or `metrics/*.ts`; Phase 4 authors them.

### Plan format

Make a product recommendation, not a technical specification:

- Start with a name and widget count on one line.
- Give one bullet per widget: bold name, time range, what it shows and why it matters, then a plain-language rendering clause naming the visual form and key visible elements (single number, sortable table with named columns, area trend with headline, percentage line, donut split, etc.).
- For charts and drill-down KPIs, add `click → …` using the registry `detailRecipe` record grain. Omit it for `noDetail` charts, plain KPIs, and tables.
- End with 3–4 concrete natural-language change requests.
- Put hard refusals inline in strikethrough style with an alternative.
- Do not expose API names, tier labels, metric IDs, JSON, or code.

Use:

```text
Here's your **[Dashboard Name]** — [N] widgets ready to build.

📊 **[Widget Name]** ([time range]) — [what + why], shown as [visual form + key elements]
📈 **[Widget Name]** ([time range]) — [what + why], shown as [area-chart trend with running headline and vs-previous change]
🔢 **[Widget Name]** — [what + why], shown as [single headline number]
📋 **[Widget Name]** ([time range]) — [what + why], shown as [sortable table with columns A, B, C]

Confirm to build, or tell me what to change:
→ "make it 7 days"
→ "add a KPI for faulted jobs"
→ "remove the consumption widget"
```

End the plan there: no OAuth discussion or tool calls. Never put a question/option call in the plan response; structured-choice questions are allowed only on later short turns: post-approval OAuth, intent disambiguation, and deploy pin choice.

**Widget types — icon + how to describe the rendering** (always state the visual form so the user can adjust it):

- 🔢 **KPI card:** say "as a single headline number." Add a vs-previous-period badge only when the module returns `{ value, previous }`, where `previous` uses the equal-length prior window via `priorWindow(start, end)`. Plain `{ value }` KPIs have no badge. Cataloged KPIs with feasible record queries default to drill-down (active-agents, success-rate, agent-units, governance-violations): name the records and implement the registry `detailRecipe`. For T3, use `detail: true` plus exported `fetchDetail` for clickability; use `detail: false` to suppress the default.
- 📈 **Line/area chart:** say "as an area/line trend over time, with a headline [total/latest/average] and a vs-previous change"; add `click → …` unless `noDetail`.
- 📈 **Rate chart:** say "as a percentage line over time with an overall headline" (numerator ÷ denominator per period).
- 📊 **Bar/donut:** say "as a bar chart" or "as a donut split by category"; add record-grain `click → …` unless `noDetail`.
- 📋 **Table/ranked list:** say "as a sortable table with columns [A, B, C]" or "ranked worst/highest-first." For clickable rows set `rowLink: { key: "<rowField>" }` and export `fetchDetailByKey(sdk, key, getToken)`; this creates `/<widget>/:key`.
- 🔷 **Multi-line chart:** say "as multiple lines over time (e.g. P50/P95)" and add `click → …` unless `noDetail`.

> **Governance is gated.** Propose runtime-compliance widgets (violations by standard/rule/hook, agents-by-violations, recent-violations, per-agent compliance report, rule-evaluation views) only when the prompt signals governance/policy violations, compliance, a standard/pack reference (`ISO 42001`, `A.8.4`, "standard", "pack"), or runtime-governance terms. Then read `sdk/governance-traces.md` and use `AgentTraces.getGovernanceDecisions` / `getGovernanceSummary`. Never add them to a plain health/ops dashboard. They require an **org-admin** caller; a 403 means the user's account lacks governance access (say so; the rest still builds). Honor the dashboard time range.

Promise only scaffold-supported affordances. The widget bullets above are the complete set of buildable affordances. Before writing a feature into the plan, confirm it maps to one of them: KPI delta requires `{value, previous}`; row drill-down requires `rowLink` plus `fetchDetailByKey`. If a prompt needs something not listed (a bespoke interaction, a custom layout), say so in the plan ("this needs a template extension") rather than promising it and silently dropping it during the build.

**Example plan:**

```
Here's your **Agent Operations Dashboard** — 4 widgets ready to build.

🔢 **Active Agents** — agents that ran at least once in the last 30 days, so you can see fleet utilisation at a glance, shown as a single headline number
📋 **Agent Health** (30 days) — where to focus your attention, shown as a sortable table ranked worst-first, with columns for agent, health score, and last incident
📈 **Memory Calls** (7 days) — agent memory access volume so you can spot unusual activity early, shown as an area-chart trend over time with a running total and a vs-previous-week change
📊 **Governance Verdicts** (7 days) — how policy enforcement is splitting across your agents, shown as a donut split by allow / deny / no-op; click → each individual policy evaluation (agent, result, hook, time)

Confirm to build, or tell me what to change:
→ "make all charts 7 days"
→ "add agent consumption"
→ "remove the governance donut"
→ "show memory calls as a table instead"
```

> If the user asks for agent error/latency **trends**: those have no SDK endpoint — refuse inline per `tier-resolution.md § T0` and offer `agent-health` or a Jobs-based trend instead.

### intent.json schema (write to disk in Phase 4 after confirmation)

`intent.json` is pure metadata: no `fnBody` or `detailFnBody`; fetch code belongs in sibling `metrics/<name>.ts` modules.

```json
{
  "schemaVersion": 2,
  "dashboardName": "Operations Health",
  "dashboardDescription": "Job throughput, agent health, and governance posture at a glance.",
  "timeRange": "30d",
  "projectDir": ".",
  "routingName": "operations-health-x7k2",
  "orgName": "...", "tenantName": "...", "cloudUrl": "...", "apiUrl": "...",
  "clientId": "",
  "metrics": [
    { "name": "job-failures", "tier": "T1" },
    { "name": "queue-failure-threshold", "tier": "T2", "params": { "threshold": 20, "direction": "gt" } },
    {
      "name": "custom", "tier": "T3", "title": "...", "displayAs": "ranked-table",
      "valueField": "count", "valueLabel": "items"
    }
  ]
}
```

Set routing name once at planning: `<kebab-name>-<4-char-random>`; never change it. `projectDir` is always `"."`, never absolute. `intent.json` is inside pre-warmed relative `<ROUTING_NAME>` and the build runs there. Never reconstruct a `/tmp/…` or other absolute path; an incorrect `_`/`-` creates an invisible sibling. See `primitives/incremental-editor.md` § Path safety.

Optional `"template": true` builds directly into the **ejected** regime (full-source, agent-edited, no compiler regeneration). Use only for a distributable template from scratch; normal dashboards omit it and remain `compiler-managed`. Pair it with deploy plugin `--pack-template` step (Step 6b). See [primitives/customization.md](../../primitives/customization.md#regimes-compiler-managed-vs-ejected).

### Presentation fields — make widgets read like a real dashboard

Charts and tables render shallow without these. Set them on each metric in `intent.json` (registry fills defaults for cataloged metrics; you set them for T3). All optional except where noted.

**Chart metrics** (`line-chart`, `area-chart`, `bar-chart`, `donut-chart`):
- `headlineMode` — how the big number is computed from the series: `sum` (totals — default), `avg` (rates/latency), `latest`, `max`, `min`, `count`. **Never leave a count-trend on the implicit last-point value.**
- `deltaPolarity` — whether an increase is good or bad, drives the badge colour: `up-good` (e.g. completions), `up-bad` (e.g. errors), `neutral`. The build computes the actual % change.
- `subtitle` — one line of context (e.g. `"Agent runs — last 24h"`). Omit to auto-fill the time window.
- `yKey` / `xKey` — the value and axis fields returned by the module's `fetchData`.

**Rate / percentage metric** (`displayAs: "rate-chart"`): for ratios like error rate = faulted ÷ total.
- `fetchData` returns rows carrying **both** a numerator and denominator per bucket, e.g. `[{ date, faulted, total }]`.
- `rateNum` / `rateDen` (**required**) — those field names (`"faulted"`, `"total"`). The build plots num/den % per bucket, headline = overall %, delta in `pp`.

**Detail views** — the drill-down must show records, not the chart's buckets:
- **Every chart module MUST `export const fetchDetail: MetricFn`** — the record-grain query (individual rows behind the chart). The build infers the drill-down from this export (no `detail` flag on charts) and **hard-fails with `CHART_DETAIL_MISSING`** if it's missing. For cataloged charts, the registry entry's `detailRecipe` is the exact SDK call — copy it. The only exception is a registry `"noDetail": true` chart (endpoint has no record data): no `fetchDetail`, no drill-down, non-clickable card.
- **KPI drill-down:** set `"detail": true` on the kpi-card metric + export `fetchDetail` → clickable card + record view. Use for event-counting KPIs (errors/failures/violations/denials); a scalar KPI (rate %, total) needs none.
- `detailColumns` — array of `{ key, label, align?, format?, color? }`. `format`: `number` | `percent` | `duration` | `timeAgo` | `text`. `color`: `goodHigh` | `goodLow` (threshold colouring). Cataloged metrics ship these in the registry; set them yourself for T3. The build compiles them into formatted/coloured cells.
- `detailSortKey` — raw field to sort on (e.g. an ISO `startTime`), so chronological order is correct even when a column renders a friendly label.

Full detail-view contract (record grain, toRows, anti-patterns): `references/dashboards/primitives/detail-views.md`.

**Rich drill-downs (`detailView`)** — a metric with `rowLink.key` or `detail: true` can declare `detailView: { widgets: [...] }` to render multiple sub-widgets (charts + tables) on the detail page. Each widget specifies `displayAs`, `title`, `source` (key into the named-source map), and chart `xKey`/`yKey` or table `columns`. When `detailView` is present, the module's `fetchDetailByKey` / `fetchDetail` must return a named-source map (`{ rows, byHook, byRule, … }`) instead of a bare array.

> **Rich drill-downs are opt-in.** Add a `detailView` only when the user asks to click an entity and *see charts/insights* about it (e.g. 'let me click an agent and see its violation breakdown'). Default detail views stay a single records table. When you add one, the module's detail fetch must return a named-source map whose keys match each sub-widget's `source`.

Example T3 chart with full presentation — intent entry:

```json
{
  "name": "faulted-jobs-trend", "tier": "T3", "title": "Faulted Jobs",
  "displayAs": "area-chart", "xKey": "date", "yKey": "count",
  "headlineMode": "sum", "deltaPolarity": "up-bad", "subtitle": "Faulted jobs — last 7 days",
  "detail": true,
  "detailColumns": [
    { "key": "processName", "label": "Process" },
    { "key": "state", "label": "State" },
    { "key": "createdTime", "label": "Started", "format": "timeAgo" }
  ],
  "detailSortKey": "createdTime"
}
```

Module at `metrics/faulted-jobs-trend.ts`:

```ts
import type { MetricFn } from '@/lib/metric-contract'

export const fetchData: MetricFn = async (sdk) => {
  const { Jobs } = await import('@uipath/uipath-typescript/jobs')
  const rows = (await new Jobs(sdk).getAll({ filter: "State eq 'Faulted'" }))?.items ?? []
  const byDate: Record<string, number> = {}
  for (const j of rows) { const d = String(j.createdTime).slice(0, 10); byDate[d] = (byDate[d] ?? 0) + 1 }
  return Object.entries(byDate).sort().map(([date, count]) => ({ date, count }))
}

export const fetchDetail: MetricFn = async (sdk) => {
  const { Jobs } = await import('@uipath/uipath-typescript/jobs')
  return ((await new Jobs(sdk).getAll({ filter: "State eq 'Faulted'", orderby: 'CreationTime desc' }))?.items ?? []).map(x => ({ ...x }))
}
```

## Phase 3 — Approval gate, then setup details

**HALT** after the pure-text plan. Handle replies as follows:

**Stage 1 — free-text plan approval:** change request/feedback → revise and re-present the plan, then HALT; cancellation → discard; confirmation → Stage 2.

**Stage 2 — ask only what confirmation did not answer:**

- Confirmation includes a client ID → carry it as `clientId`, run **Existing client** (below), continue to Phase 4.
- It says to create one ("build it, create the app") → create the OAuth app below, then Phase 4.
- A client ID is already known (earlier or existing `intent.json`) → run **Existing client** (below), continue to Phase 4; ask only if it finds scopes to change.
- Otherwise ask one short structured-choice question (SKILL.md Rule 18): "How should I set up the OAuth app this dashboard signs in with?"
  - **Create one for me (Recommended):** run the external-app create command, then build.
  - **I'll paste an existing client ID:** wait for it, run **Existing client** (below), write it into `intent.json`, then build.

Free-text replies, including pasted IDs and late changes, remain valid and take precedence. Never re-ask known information. For deploy, use the same pattern: text deploy plan → free-text confirm → pin question only if unsettled (see `plugins/deploy/impl.md`).

**Creating the OAuth app:** Run this single command. Register only the local dev server as redirect URI (`http://localhost:25173`). Deploy registers the deployed app's URL on the client.

Dashboards only read: use the `.Read` variant of every scope that has one.

```bash
uip admin external-apps create "UiPath Dashboard - <DASHBOARD_NAME>" \
  --non-confidential \
  --redirect-uri "http://localhost:25173" \
  --user-scope "OR.Assets.Read,OR.Jobs.Read,OR.Folders.Read,OR.Buckets.Read,OR.Execution.Read,OR.Tasks.Read,OR.Queues.Read,Insights,Insights.RealTimeData,Traces.Api,PIMS" \
  --output json
```

Runtime governance needs only Insights scopes; retain `Traces.Api` for span drill-downs (`Traces.getById` in fetchDetail recipes). Read `ClientId`, carry it as `clientId`, and tell the user: "OAuth app created — building now."

If it fails due to invalid scopes, retry exactly with:

```bash
uip admin external-apps create "UiPath Dashboard - <DASHBOARD_NAME>" \
  --non-confidential \
  --redirect-uri "http://localhost:25173" \
  --user-scope "OR.Assets.Read,OR.Jobs.Read,OR.Folders.Read,OR.Buckets.Read,OR.Execution.Read,OR.Tasks.Read,OR.Queues.Read,PIMS" \
  --output json
```

The fallback drops `Insights,Insights.RealTimeData`; all agent and Maestro Insights/SLA metrics (`agent-*`, `trace-*`, `case-sla-*`, `top-*`, `*-status-timeline`, `element-latency-stats`) return 403 under it. `PIMS` remains for plain Maestro `getAll` metrics such as `cases-running-above`. Use it only when the environment rejects Insights scopes. If both commands fail, direct the user to `<CLOUD_URL>/<ORG>/portal_/adminui/#/externalApps` to create a non-confidential app manually, with the user scopes from the first command above and redirect URI `http://localhost:25173`, and paste its client ID. Do not proceed without `clientId`.

**Existing client:** Identity grants only scope names registered on the client, by exact name: a client registered with `OR.Jobs` rejects a request for `OR.Jobs.Read` with `invalid_scope`. Read the client:

```bash
uip admin external-apps get <CLIENT_ID> --output json
```

Compare its user scopes with the `--user-scope` list of the first create command above. If they match, continue. Otherwise tell the user which scopes would be added and removed, and ask before changing the client. With a yes, replace its scopes with that list (`--user-scope` replaces the whole list):

```bash
uip admin external-apps update <CLIENT_ID> \
  --user-scope "OR.Assets.Read,OR.Jobs.Read,OR.Folders.Read,OR.Buckets.Read,OR.Execution.Read,OR.Tasks.Read,OR.Queues.Read,Insights,Insights.RealTimeData,Traces.Api,PIMS" \
  --output json
```

Replacing removes the client's other scopes, breaking any other app that signs in with it. If the user says the client is shared, offer to create a dedicated dashboard client instead. If the user declines both or the update fails (it needs org admin rights), stop and report: the dashboard cannot sign in with this client.

## Phase 3.5 — Cross-check each metric module against the documented response

The Phase 4 build subagent performs this read-only, deterministic check — no live calls — while authoring each module; the main thread does not. `tsc` checks shape, not meaning. Against the relevant `references/sdk/*.md` Example response and semantics notes, verify:

1. Every filtered/read field appears in the example with the expected value; SDK names work in `$filter`/`orderby` because the SDK rewrites them (see `orchestrator.md § OData filter field names`). `folderId` is header-scoped, never a `$filter` field; there is no server-side name filter, so match `processName` client-side.
2. No semantics note warns against the choice.
3. Return shape matches the example: `.items` vs `.data` vs top-level array, with exact mapped `xKey`/`yKey`/column fields.
4. Every `data-table`/`ranked-table` `columns`/`columnDefs` key exists in each returned row. Tables use `columns`/`columnDefs`, not `detailColumns`; a T3 table without columns is rejected.

### The canonical trap — agent jobs vs trigger source

An agent job is identified by **`packageType === 'Agent'`** (the SDK renames the raw API field `ProcessType → packageType`). The trap is `sourceType`: it's the *trigger origin* (Manual/Schedule/Queue/Agent/…), not the agent discriminator — and it has a value `'Agent'` that looks right but isn't. The example response in `references/sdk/orchestrator.md § Job classification` shows the fields side by side.

```ts
// ✗ Wrong — sourceType is the trigger origin, not the agent discriminator
return ((await new Jobs(sdk).getAll({ filter: "SourceType eq 'Agent'" }))?.items ?? []).map(x => ({ ...x }))

// ✓ Correct — OData filter uses the raw field name ProcessType
return ((await new Jobs(sdk).getAll({ filter: "ProcessType eq 'Agent'" }))?.items ?? []).map(x => ({ ...x }))
// (client-side, the mapped field is packageType: j.packageType === 'Agent')
```

If a metric's correctness depends on data you genuinely can't determine from the references, prefer a simpler, well-documented query over a guess — and tell the user what you simplified.

**After cross-checking:** the build subagent writes the verified `metrics/<name>.ts` modules and `intent.json` itself (Phase 4). No metric files or `intent.json` are written in the main thread — so none of those file edits surface to the user.

## Offer-on-detect upgrade

If a build/edit against an existing project emits `UPGRADE_AVAILABLE:{from,to}`, tell the user a newer scaffold exists and offer, never automatically, to upgrade under the same plan→confirm ethos. On confirmation, run one `UPGRADE` edit-intent (`{ projectDir, op: "UPGRADE" }`), preserving `intent.json` and `src/metrics` while regenerating against the current scaffold. See `primitives/incremental-editor.md`.

## The starter-kit archive

The sole artifact is `assets/fixtures/governance-dashboard-starter-kit.tar.gz`; it contains the React scaffold at root, `_gen/widgets/` templates, and `_gen/starter-kit.json`. The build reads templates from `_gen/widgets` and does not ship them into the final app. Source of truth is `apps-dev-tools/uipath-dashboard-starter-kit/`; maintainers run `node publish.mjs` to repack and copy the archive. Version is inside `_gen/starter-kit.json`.

Before building, extract with OS `tar` into relative `<ROUTING_NAME>` using stdin, never an archive path:

```bash
mkdir -p "<ROUTING_NAME>" && tar --no-same-owner --no-same-permissions -xz -C "<ROUTING_NAME>" -f - < "<ARCHIVE>"
```

`<ARCHIVE>` is `<SKILL_BASE_DIR>/assets/fixtures/governance-dashboard-starter-kit.tar.gz`. `build-dashboard.mjs` verifies extraction and fails loudly with the exact command if missing. Stdin avoids GNU tar interpreting Windows drive-colon paths as `host:path`; `--force-local` is not portable to bsdtar. Keep both `--no-same-owner` and `--no-same-permissions`: foreign archive ownership/modes can cause partial extraction and permission failures in rootless/user-namespaced CI. They work on GNU tar and bsdtar.

## Phase 4 — Build (subagent if available, else inline)

To keep the experience seamless, Phase 4 **prefers** to execute inside a **build subagent** — a sub-task spawned via the host agent's mechanism (the `Task` tool in Claude Code; the equivalent sub-agent feature in Codex, Gemini, and others). When that mechanism is available, use it automatically: the subagent **authors `intent.json` and the metric modules**, runs the build script, handles the type-error retry loop, and returns one short milestone block. Every file write, the bash command, the raw event stream, tsc/npm output, and retries stay inside the subagent — none surface in the main thread. **The user then sees only your one-line "Building…" and the final milestone — never the `intent.json` or `metrics/*.ts` writes.**

**Inline fallback (no sub-task mechanism):** if the host has no subagent/sub-task feature, perform the exact same steps yourself in the main thread — author the inputs and run the build per §§ "Build subagent — execution"/"returns". The build is identical; the only difference is that the file writes and build output are visible. This is the worst-case path, not a failure — do NOT abort or ask the user to enable subagents.

`SKILL_BASE_DIR` is the directory shown in "Base directory for this skill:" from your activation message — it contains `SKILL.md` and ends in `/skills/uipath-coded-apps`. The project directory is the pre-warmed `<ROUTING_NAME>` folder **relative to the session working directory** — `intent.json` + `metrics/` are authored INSIDE it and the build runs from INSIDE it with `"projectDir": "."`.

> **Never pass or retype an absolute working-directory path** (e.g. a `/tmp/…` sandbox path) in the subagent
> prompt, in `intent.json`, or in any command. A reconstructed absolute path that is off by one character
> (`_` vs `-`) makes the subagent `mkdir` + build a sibling project that neither the user nor any grader can
> see, while everything reports success. The relative `<ROUTING_NAME>` is the only project reference.

**Step 1 — Show one line, then build.** Print only:

```
Building **[Dashboard Name]**…
```

**If a sub-task mechanism is available (preferred):** do NOT write `intent.json` or any `metrics/*.ts` in the main thread — the subagent writes them, so those edits stay hidden. Spawn the build subagent with the prompt below (use your host agent's sub-task mechanism — e.g. the `Task` tool in Claude Code), pasting the APPROVED PLAN (it is the subagent's authoring spec — give it everything needed to write the files).

**If no sub-task mechanism is available (inline fallback):** skip the spawn and do the subagent's job yourself — follow §§ "Build subagent — execution" and "returns" directly in the main thread (author `intent.json` + `metrics/*.ts`, extract the kit, run the build script, handle the retry loop), then continue with the step after Step 2. The file writes and build output will be visible; that is acceptable.

The build subagent prompt:

> You are the dashboard build executor. You NEVER surface raw output or file edits — your final message is the only thing shown.
> 0. **Build ONLY via the compiler.** Author `intent.json` + `metrics/*.ts`, then run `build-dashboard.mjs intent.json`. NEVER hand-write `src/metrics/`/`src/dashboard/` or run your own bundler — even for custom (T3) metrics, governance, `ProcessType` routing, or detail-view/row-link features. A hand-rolled build authors no `intent.json` and fails validation.
> 1. Read `<SKILL_BASE_DIR>/references/dashboards/plugins/build/impl.md` §§ "Phase 3.5" and "Build subagent — execution" and follow them exactly.
> 2. All work happens inside the pre-warmed project folder `<ROUTING>`, which already exists in the current working directory. Reference it ONLY by this relative name — NEVER type an absolute `/tmp/…` path (a mistyped character silently builds a sibling project). Author `<ROUTING>/intent.json` (pure metadata — `schemaVersion: 2`, no `fnBody`, `"projectDir": "."`) and one `<ROUTING>/metrics/<name>.ts` per metric (`export const fetchData: MetricFn`), writing each module from the SDK references and applying the Phase 3.5 cross-check. Implement exactly this approved plan:
>    - Project: dashboardName=`<NAME>`, routingName=`<ROUTING>`, projectDir=`"."`, orgName=`<ORG>`, tenantName=`<TENANT>`, cloudUrl=`<CLOUD_URL>`, apiUrl=`<API_URL>`, timeRange=`<RANGE>`, clientId=`<CLIENT_ID or empty>`
>    - Widgets (one metric each): [per widget — name, tier, title, displayAs, presentation hints, and the SDK service/method it resolves to]
> 3. Refresh the kit and build FROM INSIDE the project folder: `cd "<ROUTING>" && tar --no-same-owner --no-same-permissions -xz -f - < "<ARCHIVE>" && node "<SKILL_BASE_DIR>/assets/scripts/dashboards/build-dashboard.mjs" intent.json` — the `cd` fails loudly if the pre-warmed folder is missing (do NOT `mkdir` a replacement; report the failure instead), stdin-tar per § "The starter-kit archive", and the script resolves `"."` + `intent.json` against the folder you are in.
> 4. On `METRICS_RETRY`, fix the named `src/metrics/*.ts` files using the SDK references + the reported errors, then re-run — at most 2 attempts, then drop the metric.
> 5. Return ONLY the milestone block defined in § "Build subagent — returns".

**Step 2 — Relay the subagent's returned block verbatim.** Add nothing else except the lines the steps below call for — no commentary about the subagent, no raw output, no mention of the files it wrote.

<!--skill-flavor:editor-preview:start-->
**Then, unless the build failed or returned `AUTH_MISSING`, open the preview for `<ROUTING_NAME>` as [create-web-app.md § Run Locally](../../../create-web-app.md#run-locally) says.** On `OPENING`, `SHOWN` or `NO_REPLY`, skip Steps 3 and 4. If it falls back and your shell cannot keep a process running, skip them too: give the user Run Locally's two lines, with `npm run dev -- --port 25173`, and the Step 4 URL.
<!--skill-flavor:editor-preview:end-->
**Step 3 — Start the dev server as a background job in the MAIN thread** (the build script deliberately does not start it — a server spawned inside the script outlives the session and leaks). Run with the background option on the shell tool call (same mechanism as pre-warm):

```bash
cd "<ROUTING_NAME>" && npm run dev -- --port 25173
```

- If a dev-server background job from THIS session is already running for this project (e.g. after an incremental edit): do NOT start another — Vite hot-reloads; just open the URL.
- If the start fails with a port-in-use error: a stale server from an earlier session is still holding 25173 — tell the user and ask before killing anything (Windows: `netstat -ano | findstr :25173` then `taskkill /PID <pid> /F`; macOS/Linux: `lsof -ti:25173 | xargs kill`).

**Step 4 — Open `http://localhost:25173` in the browser.**

If the subagent reports `AUTH_MISSING` or a failure it couldn't recover, surface its message and stop (no server start).

## Build subagent — execution

> Everything in this section and the next is what the **build subagent** does. The main thread never runs these steps; it only spawns the subagent and relays its result.

**Step A — Author the inputs** (these writes stay inside you — they never reach the main thread). All paths are relative to the session working directory — the project folder is `<ROUTING_NAME>`, never an absolute path:
- Write `<ROUTING_NAME>/intent.json` — pure metadata: `schemaVersion: 2`, `dashboardName`, `routingName`, `"projectDir": "."`, `orgName`, `tenantName`, `cloudUrl`, `apiUrl`, `timeRange`, `clientId`, and a `metrics` array of metadata entries (NO `fnBody`).
- Write one `<ROUTING_NAME>/metrics/<name>.ts` per metric — `export const fetchData: MetricFn = async (sdk) => { … }` written from the SDK references; import time windows from `@/lib/time` and `fetchAll` from `@/lib/paginate`; read-only methods only. Cross-check each against its documented example response (§ "Phase 3.5"). For a chart record-grain drill-down, also export `fetchDetail` and set `"detail": true`. For a **table row-click** drill-down, set `rowLink: { key: "<rowField>" }` on the metric and export `fetchDetailByKey(sdk, key, getToken)` (the clicked row's `<rowField>` arrives as `key`). For a KPI with a change badge, return `[{ value, previous }]` (two windows).

**Step B — Refresh the kit, then run the build script once, from INSIDE the project folder.** `cd "<ROUTING_NAME>"` (fails loudly if the pre-warmed folder is missing — never `mkdir` a replacement), refresh the kit with the OS `tar` on stdin (`tar --no-same-owner --no-same-permissions -xz -f - < "<ARCHIVE>"`; § "The starter-kit archive"), then run `node "<SKILL_BASE_DIR>/assets/scripts/dashboards/build-dashboard.mjs" intent.json`. Most events are silent — translate the rest to milestones for the return block.

**Silent (never report):** `PREWARM_START`, `PREWARM_DONE`, `SCAFFOLD_READY`, `ENV_WRITTEN`, `PARTIAL_BUILD_DETECTED`.

**Collect into milestones:**
- `WIDGET_READY:{"name":"X",...}` → a `✓ X` line
- `METRICS_PASS` → silent; build continues (no milestone needed)
- `TSC_PASS` → `✓ All code validated`
- `BUILD_RESULT.previewUrl` → silent (the main thread opens the preview after you return)

**Act on:**
- `METRICS_RETRY:{"files":[...],"errors":[...]}` → fix the named `src/metrics/<name>.ts` file(s) using the SDK references + reported errors, re-run. Max 2 attempts; if still failing, remove the metric from `intent.json` and its module file, re-run, and note it as dropped.
- `AUTH_MISSING` → stop; return the auth-missing result so the main thread can complete Phase 3.
- `PREWARM_FAILED:{"stderr":"..."}` → return a failure result noting dependency install failed.
- `BUILD_RESULT:{"success":true,...}` → success; assemble the return block.

Never put raw JSON, event names, bash/tsc/npm output in the return block.

## Build subagent — returns

On success return exactly this block and nothing else:

```text
  ✓ [Widget 1]
  ✓ [Widget 2]
  ✓ [Widget 3]
  ✓ All code validated

Your **[Dashboard Name]** is ready 🎉

The dashboard has [N] widgets: [comma-separated names].
Tell me what to change — I can add widgets, adjust time ranges, swap chart types, or deploy it to your team.
```

If widgets were dropped after retries, insert before the success line:
`  ⚠ Couldn't compile [names] — built the rest; re-add once we refine the query.`

On unrecoverable failure return one line only, such as `Dependency install failed — run npm ci in [projectDir]`. The main thread relays the block verbatim, then opens the dashboard as Phase 4 says.
