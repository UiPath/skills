# Dashboard Capability

Build, edit, or deploy UiPath dashboards powered by Insights RTM and the TypeScript SDK.

---

## Step 0 — Detect intent BEFORE loading anything

Classify the request before loading files:

| User says | Intent | Next path |
|---|---|---|
| "build me a dashboard", "show me X metrics", "create a dashboard for…" | **BUILD** | Build |
| "add/remove/change a widget", "update the chart", "make it 7 days" | **EDIT** | Edit |
| "deploy this", "publish it", "make it live", "ship it to the team", "deploy the dashboard" | **DEPLOY** | Deploy |
| "preview it", "run the dashboard", "open the dashboard" | **PREVIEW** | Preview |

If unclear, ask exactly "What do you want to do with the dashboard?" as a **structured choice** (SKILL.md Critical Rule 18: use the native question tool with selectable options when available; otherwise use this numbered list):

1. **Build a new dashboard** — Describe metrics in plain language, get a live dashboard
2. **Edit the existing one** — Add/remove/change widgets or time ranges
3. **Deploy it** — Publish to Automation Cloud
4. **Preview it** — Open the dashboard you already have

## Path A — BUILD (new dashboard)

## Turn 2 output — Show the plan (zero tool calls, zero intermediate output)

After blocking reads and the state check complete (login status and pre-warm run in the background; do not wait), output the plan as the first and only text. Show no file-read, login, pre-warm, bash, question-popup, or other intermediate output; if anything must be shown, show only the plan.

### Turn 2 — Everything in ONE parallel message

Fire all listed operations simultaneously in one response; do not wait between them. Paths are relative to `SKILL_BASE_DIR`, the directory containing `SKILL.md`.

Read these files in parallel:

- `references/dashboards/plugins/build/impl.md` *(from skill root)* — build instructions, plan format, intent.json schema
- `references/dashboards/primitives/tier-resolution.md` *(from skill root)* — metric classification and SDK validation
- `references/dashboards/aesthetic/layout-patterns.md` *(from skill root)* — layout rules
- `references/dashboards/aesthetic/charting.md` *(from skill root)* — chart selection, colour tokens, delta polarity
- `assets/scripts/dashboards/capability-registry.json` *(from skill root)* — metric catalog and T1/T2 display hints
- `references/sdk/agents-and-memory.md` *(from skill root)* — validate agent/memory metrics
- `references/sdk/orchestrator.md` *(from skill root)* — validate jobs/queues/process metrics

If the request mentions any of these, also read in that same parallel message:

- tasks or action items → `references/sdk/action-center.md` *(from skill root)*
- cases, process instances, Maestro, SLA, top/slowest/failing processes or cases, or element stats → `references/sdk/maestro.md` *(from skill root)*
- traces, spans, or trace-level errors/latency/units → `references/sdk/traces.md` *(from skill root)*
- governance, policy, compliance, denials, blocked actions, allow/deny, or enforcement → `references/sdk/governance.md` *(from skill root)* — Insights-API governance (`policy-denials`, `governance-verdicts`)
- **EXPLICIT runtime compliance / a standard or pack / ISO clause / "rule(s) violated"** (agent runs checked against standards) → `references/sdk/governance-traces.md` *(from skill root)* — gated, org-admin (`AgentTraces` governance decisions). Generic "governance/policy" stays on the preceding `governance.md` item.

Run this 1 blocking command (it routes build vs edit, so the plan needs it):

```bash
node -e "
const fs = require('fs')
fs.existsSync('.dashboard/state.json') ? process.exit(0) : process.exit(1)
" && echo INCREMENTAL || echo FRESH
```

Run login status in the background (`run_in_background: true`; do not block the plan); read its result in Phase 1 for the project's cloudUrl/org/apiUrl and OAuth-client creation:

```bash
uip login status --output json
```

Run pre-warm in the background (`run_in_background: true`) in the same message. Derive the routing name from the request (for example, `"agent health dashboard"` → `"agent-health-x7k2"`); the project is `<cwd>/<ROUTING_NAME>`. Extract the starter kit there, then install dependencies. Use OS `tar` with stdin (`-f -`) as follows; do not hand-roll extraction:

```bash
mkdir -p "<ROUTING_NAME>" && tar --no-same-owner --no-same-permissions -xz -C "<ROUTING_NAME>" -f - < "<SKILL_BASE_DIR>/assets/fixtures/governance-dashboard-starter-kit.tar.gz" && node "<SKILL_BASE_DIR>/assets/scripts/dashboards/build-dashboard.mjs" --prewarm "<ROUTING_NAME>"
```

The extraction is fast; `--prewarm` runs `npm ci` and overlaps plan approval. `run_in_background: true` is a tool-call parameter, not a shell flag.

If pre-warm exits non-zero, repair `<ROUTING_NAME>` in place; never scaffold elsewhere. On any non-zero exit (e.g. partial extraction: `Cannot mkdir`, `Cannot open: File exists`, `Permission denied`), run the exact command once more. If it fails again, delete and retry once:

```bash
rm -rf "<ROUTING_NAME>" && mkdir -p "<ROUTING_NAME>" && tar --no-same-owner --no-same-permissions -xz -C "<ROUTING_NAME>" -f - < "<SKILL_BASE_DIR>/assets/fixtures/governance-dashboard-starter-kit.tar.gz" && node "<SKILL_BASE_DIR>/assets/scripts/dashboards/build-dashboard.mjs" --prewarm "<ROUTING_NAME>"
```

If `rm -rf` is denied, stop and report the sandbox fault; do not choose another `<ROUTING_NAME>`. An abandoned scaffold can be mistaken for the real project.

After all reads, output the plan as pure text and stop with zero tool calls. The user replies with feedback or confirmation. Ask setup questions (OAuth client ID, via structured-choice tool) only after approval and only for details not already provided; see `plugins/build/impl.md` Phases 2–3.

Route `INCREMENTAL` to `primitives/incremental-editor.md`, then follow it. Route `FRESH` to `plugins/build/impl.md`.

## Path B — EDIT (change existing dashboard)

Check `regime` in `.dashboard/state.json` first. If it is `"ejected"` (or the project is a template with full source and no compiler state), edit `src/` directly and then run `npm run build`; do not use the edit script. The structured operations below apply only to `compiler-managed` (or absent/legacy) dashboards. See `primitives/customization.md` (Regimes).

For a compiler-managed dashboard, read `primitives/incremental-editor.md` in the same message as `uip login status --output json`, then follow it.

Also read `primitives/customization.md` first for look-and-feel requests (theme, layout, styling, "make it look…") or detected hand edits. It defines what the build script overwrites, when to **eject** (one-way switch to full-source editing), and when to edit directly instead of running the script.

## Path C — DEPLOY

### Step 1 — Read the deploy plugin FIRST (before any CLI commands)

Read `references/dashboards/plugins/deploy/impl.md` *(from skill root)* in parallel with:

```bash
uip login status --output json
```

Do not run another command until the deploy plugin is read and the plan is presented.

### Step 2 — Present the deploy plan (pure text, zero CLI calls)

Read `.dashboard/state.json` in memory for app name, version, and routing name. First determine the target—**governance/admin dashboard** or **standard dashboard app**—per `plugins/deploy/impl.md` Step 0. Folder and pin question depend on it. Present:

```
Your **[Dashboard Name]** is ready to be deployed.

📦  Version:    [current] → [bumped]
🔗  URL path:   [routing-name]
📁  Folder:     [AdminDashboards (governance) | user-chosen folder (standard)]
🔄  Type:       Fresh deploy  OR  Updating existing deployment

📌  (governance only) Do you want to pin this dashboard to the Governance UI?
   → "deploy and pin" — visible in the Governance section
   → "deploy" — deploy without pinning
```

A standard dashboard uses a user-chosen folder and has no pin question; see impl.md Step 4. For governance pinning, say that it surfaces the dashboard in the Governance section, is an **Agentic Governance preview** feature effective only for enrolled orgs, and that either choice still deploys a dashboard reachable at its URL. See `plugins/deploy/impl.md` Step 4 / Step 10.

**HALT. Do not run any CLI command until the user confirms.**

### Step 3 — Follow plugins/deploy/impl.md

After confirmation, follow every step in `plugins/deploy/impl.md` exactly. Do not invent steps, run `uip tools list`, or run `npm run build` before confirmation.

## Path D — PREVIEW (open an existing dashboard)

There is no plan; the plan rules here and in the build plugin do not apply. Read `references/dashboards/plugins/build/impl.md` *(from skill root)* and open the dashboard as Phase 4 says after Step 2. Use `<ROUTING_NAME>` = `.` when `.dashboard/state.json` is in the current folder; otherwise use the dashboard folder, asking the user if unknown.

## Scope

This skill handles only dashboard building, editing, previewing, and deploying. For anything else, respond:

> "This skill is for UiPath dashboard generation only. For [what they asked], please use the appropriate skill."

## Hard stops

- **Never** show raw tool-call outputs; surface only meaningful information.
- **Never** echo raw event names (`WIDGET_READY`, `TSC_PASS`, `BUILD_RESULT`, etc.); translate them to clean progress lines.
- **Never** show intermediate bash output between request and plan; the plan is the first visible output.
- **Never** call any tool, including the question/option tool, in the plan response. The plan is pure text; structured setup questions (OAuth, deploy pin) occur only after approval and only for missing details.
- **Never** run ANY CLI command before presenting the plan and getting confirmation. PREVIEW is the exception because it has no plan.
- **Never** improvise deploy steps; read `plugins/deploy/impl.md` first.
- **Never** run `uip tools list`, `npm run build`, or any command not in the relevant impl.md.
- **Never** use `"agent-health-dashboard"` (routing slug) as the `-n` flag; use the human-readable display name from state.json.
- **Never** run `uip codedapp publish` without `-n` and `--version` flags.
- **Never** fetch the live SDK docs URL; it takes 60–90s.
- **Never** read `build-dashboard.mjs`; it is documented in impl.md.
- **Never** explore directories via any shell (`ls`, `find`, `dir`, `Get-ChildItem`, `tree`, glob loops). Memory or prior-session hints do not justify exploration; the state.json check is the only existing-work probe.
- **Never** read files one at a time.
- **Never** commit generated dashboard files.
- **Never** auto-deploy without an explicit deploy request. BUILD and EDIT end at the local dashboard—the build subagent's return block is the finish line—even in non-interactive/automated runs. "Non-interactive" only removes mode/folder questions inside Path C after a deploy request; it never turns a build into a deploy.
