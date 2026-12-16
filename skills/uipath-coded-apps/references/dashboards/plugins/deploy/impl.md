# Dashboard Deploy Plugin

Publishes a built dashboard to Automation Cloud as a Coded Web App.

**Pipeline order:** Production build → Pack → Publish → Deploy.

> **What the user should see:** the deploy plan (Step 3), mode/folder choices (Step 4), progress ticks, and the final URL. Keep all other steps silent: run commands and read outputs in context; never echo raw JSON or bash output.

---

## Pre-flight

Run:

```bash
uip login status --output json
```

Check `Data.Status === "Logged in"`; otherwise stop and ask the user to run `uip login`. Read `.dashboard/state.json` and extract `app.name`, `app.routingName`, `app.semver`, `deployment.systemName`, `deployment.folderKey`, `deployment.folderName`, and `deployment.pinnedToGovernance`. If `routingName` is empty, tell the user to run the build first.

---

## Step 0 — Classify deploy type

- `deployment.systemName` is empty → **Fresh deploy**
- `deployment.systemName` is set → **Upgrade** — keep the mode and folder from the prior deploy (`deployment.pinnedToGovernance` + `deployment.folderName`/`folderKey`); the plan re-confirms but Step 4 asks nothing.

---

## Step 1 — Set the publish version

The version used for pack + publish (Steps 7–8) is `NEXT_SEMVER`, derived by deploy type:

- **Fresh deploy** (`deployment.systemName` empty): first publish — use `app.semver` as-is. `NEXT_SEMVER = <CURRENT_SEMVER>` (no bump; the version doesn't exist yet).
- **Upgrade** (`deployment.systemName` set): the current version is **already published**, so you **MUST** bump before pack/publish — re-publishing the same version fails with "version already exists". This bump is mandatory, not optional; never pack/publish an upgrade at `<CURRENT_SEMVER>`. Compute the next patch:

  ```bash
  node -e "
  const [a,b,c] = process.argv[1].split('.').map(Number)
  process.stdout.write([a, b, c + 1].join('.'))
  " <CURRENT_SEMVER>
  ```

  This gives `NEXT_SEMVER`. Pack (Step 7) and Publish (Step 8) MUST pass `--version "<NEXT_SEMVER>"`.

Step 8 (Publish) still auto-bumps and retries on a 409 / "already exists" as a backstop — but on an Upgrade you bump here first; do not skip the bump and rely on the retry alone.

---

## Step 2 — Compute recommended mode and folder (no side effects)

Two independent decisions drive the deploy: **mode** (governance treatment → tags) and **folder** (where it lands). Compute recommendations here; the user confirms/overrides in Steps 3–4.

**Mode** — three end states:

| Mode | `--tags` | Elevated role provisioning |
|---|---|---|
| Governance dashboard, pinned to Governance UI | `governance,dashboard` | yes, on the target **shared** folder |
| Governance dashboard, not pinned | `governance` | yes, on the target **shared** folder |
| Standalone coded app | `dashboard` | none |

Recommend a mode from `.dashboard/state.json` `widgets`:
- **Governance (pinned)** when any widget's metric starts with or equals `violations-`, `agents-by-violations`, `agent-governance-violations`, `recent-violations`, `rule-evaluations-`, `rule-compliance`, `agent-compliance-report`, `policy-denials`, `governance-verdicts`.
- **Standalone** otherwise — a dashboard that happens to show agent health / jobs / KPIs is a normal app, not a governance dashboard.

**Folder** — three options: **Personal workspace** · **Existing folder** (user names it) · **Create a new folder**. Recommend:
- **Governance modes → `AdminDashboards`** (the governance home; provisioned in Step 5).
- **Standalone → Personal workspace** (zero-config, private to the user).

**Upgrade short-circuit:** if `deployment.systemName` is set, keep the state-implied mode (`deployment.pinnedToGovernance` + the tags used before) and folder (`deployment.folderName`/`folderKey`). Step 4 asks nothing.

**Capture user wording:** if the request already names a mode ("as a governance dashboard, pinned") and/or a folder ("in a new folder called X" / "to my personal workspace"), treat those as settled — the matching Step-4 question is skipped.

---

## Step 3 — Show deploy plan

Use the recommended or wording-settled `<MODE_LABEL>` and `<FOLDER_LABEL>`:

```
Your **<APP_NAME>** is ready to be deployed.

📦  Version:    <SEMVER> → <NEXT_SEMVER>   (or "1.0.0 (first publish)" on a fresh deploy)
🔗  URL path:   <ROUTING_NAME>
🎯  Mode:       <MODE_LABEL>   (recommended — <why>, or "kept from last deploy" on upgrade)
📁  Folder:     <FOLDER_LABEL>   (recommended — <why>)
🔄  Type:       Fresh deploy  OR  Updating existing deployment
```

For a fresh governance deploy targeting a shared folder, also show:

```
⚠️  Governance deploy provisions the <FOLDER_LABEL> folder and grants Administrators
    Folder Administrator on it — an elevated permission the coding agent will ask you
    to approve once.
```

For governance + pinned, append:

```
    Pinning surfaces the dashboard in the Governance section, an Agentic Governance
    preview feature — effective only if your org is enrolled in the preview. Either
    way the dashboard deploys and is reachable at its URL.
```

Show no elevated-permissions warning for standalone or **any** Personal-workspace target. End with `Confirm to deploy, or tell me what to change.` This response is pure text with no tool calls; **HALT**.

---

## Step 4 — On confirm: settle mode, then folder

On the user's reply:
- **Change request / cancel** → handle it; re-present the plan if changed.
- **Upgrade** (`systemName` set) → skip both questions; go to Step 5 with the kept mode/folder.

Otherwise this is a **fresh deploy**: ask the two SHORT structured-choice questions below (SKILL.md Rule 18), recommended option first and suffixed "(Recommended)". **Never** put them in the same message as the plan — they fire on this later, short turn.

> **When an interactive user is present, ALWAYS present Question 1 (mode) on a fresh deploy.** The Step-2 inference only decides which option is pre-marked "(Recommended)" — with a human present it does **NOT** let you silently auto-pick a mode. Deploying as *standalone* without asking is a bug: an agent-health / jobs / KPI dashboard is merely *recommended* standalone, but the user may deliberately want it as a governance dashboard, so show all three and let them choose. A bare "deploy" / "confirm" / "yes" does **not** settle the mode — ask.
>
> **Skip Question 1 ONLY when:** (a) the user's wording already named the mode ("deploy as a governance dashboard, pinned" / "just deploy as a standalone app"); or (b) the user told you not to ask / to proceed without confirmation, or the run is non-interactive / automated (e.g. CI) — then use the **recommended** mode and proceed without asking (never block a headless deploy on a question). The **same two carve-outs** govern Question 2 (folder): ask when interactive, otherwise use the recommended folder.

**Question 1 — mode** (ask when a human is present; skip per carve-outs (a)/(b) above):

| Option | Meaning |
|---|---|
| **Governance dashboard, pinned to Governance UI** | governance access + Governance-section surface (`governance,dashboard`) |
| **Governance dashboard, not pinned** | governance access only (`governance`) |
| **Standalone coded app** | regular dashboard app (`dashboard`) |

When offering pinned mode, state: *"Pinning surfaces the dashboard in the Governance section — an Agentic Governance preview feature, so it only takes effect if your org is enrolled in the preview. Either way the dashboard deploys and is reachable at its URL."* If not enrolled, deployment still succeeds and the URL works; only the pin is ineffective until preview access is granted (contact your UiPath representative).

**Question 2 — folder:** present these three named, distinct actions, recommended first with `(Recommended)`, plus the separate 4th free-text slot required by Rule 18. **Create a new folder** must be selectable:

| Option | Mechanism |
|---|---|
| **An existing folder** | deploy to an existing folder and resolve its key by name; default `AdminDashboards` for governance or a shared team folder (e.g. `Shared`) for standalone; free text may name another |
| **Create a new folder** | user supplies a name; run `uip or folders create` (or provision a governance shared folder with `setup-admin-folder.mjs`) |
| **Personal workspace** | user's private workspace |

Recommended (first, suffixed "(Recommended)"): the existing-folder default — **`AdminDashboards`** for a governance mode; a shared team folder (e.g. `Shared`) for a standalone dashboard (a dashboard is usually team-facing; offer Personal workspace as the private alternative).

Free-text replies, including a bare folder name, remain valid and take precedence.

---

## Step 5 — Resolve and provision the chosen folder

Resolve the choice to `folderKey` and persist `deployment.folderKey`/`deployment.folderName` in `.dashboard/state.json`. If `deployment.folderKey` is already set (upgrade/prior run), skip this entire step.

For governance mode targeting a **shared** folder (anything except Personal workspace), run this silently until the ready message:

```bash
node "<SKILL_BASE_DIR>/assets/scripts/dashboards/setup-admin-folder.mjs" "<FOLDER_NAME>" "<PROJECT_DIR>"
```

`<FOLDER_NAME>` is the chosen governance folder (`AdminDashboards` by default). `<PROJECT_DIR>` is the dashboard project directory (e.g. `<cwd>/agent-health-x7k2`). The script reads `.dashboard/state.json`, exits immediately if already provisioned, else:

1. Looks up the Folder Administrator role key, the Administrators group key, and the folder in parallel.
2. Creates the folder if it does not exist.
3. Reads existing role assignments before assigning — `roles assign` replaces all roles, so the script builds the full union to avoid removing existing access.
4. Persists `folderKey` and `folderName` into `.dashboard/state.json`.

> ⚠️ The script's role assignment step grants elevated folder permissions. The coding agent will ask for explicit approval — this is expected.

If the script fails with "Administrators group not found": run `uip or users list --username "Administrators" --output json` and show the user the available groups.

Tell the user: "<FOLDER_NAME> folder is ready."

For **Personal workspace**, run:

```bash
uip or folders list --output json
```

Pick the `Data[]` row with `Type == "Personal"`, read `Key`, and persist `folderKey`/`folderName`. Do not create a folder or assign roles. If no `Personal` row exists, show the list and ask the user to choose another option.

For an **Existing folder by name** (standalone), resolve and persist its key rather than passing `--folder-path` (see [pack-publish-deploy.md](../../../pack-publish-deploy.md#resolving-folder-name--folder-key)):

```bash
uip or folders list --all --name "<FOLDER_NAME>" --output json
```

Pick the exact-`Name` row and its `Key`; do not fall back to `--folder-path`. If none matches exactly, show the list and ask; if several match, show their `Path` values and ask which one.

For **Create a new folder** (standalone), run:

```bash
uip or folders create "<FOLDER_NAME>" --output json
```

Capture `Data.Key`. If it fails with `already exists`, resolve as Existing folder by name. Persist the result.

---

## Step 6 — Production build

Run:

```bash
cd <PROJECT_DIR> && npm run build
```

If it fails, show the error. Do not perform an `.env` dance: SDK config is in `uipath.json`; `uipathCodedApps()` injects `<meta name="uipath:*">` tags into `dist/index.html`, and `new UiPath()` reads them at runtime. No tokens are baked into the bundle.

Verify the org-name meta tag:

```bash
cd <PROJECT_DIR> && node -e "
const fs=require('fs')
const html = fs.existsSync('dist/index.html') ? fs.readFileSync('dist/index.html','utf8') : ''
process.stdout.write(html.includes('uipath:org-name') ? 'CONFIG_OK' : 'CONFIG_MISSING')
"
```

If `CONFIG_MISSING`, `uipath.json` lacked `orgName` at build time: rerun the build (the build script writes `uipath.json`) and re-check. Never deploy a `CONFIG_MISSING` bundle; it loads blank. Skip this check for template builds (Step 7b), whose tenant-neutral bundle intentionally omits org name.

---

## Step 7 — Pack (silent)

`-n` is the friendly Title Case display name (`state.json` `app.name`), never the routing slug; use the same `-n` for pack, publish, and deploy. The CLI slugifies it for package matching but displays the friendly name in the catalog and Governance UI.

```bash
cd <PROJECT_DIR> && uip codedapp pack dist -n "<APP_NAME>" --version "<NEXT_SEMVER>" --output json
```

---

### Step 7b — Template packaging (only when shipping a reusable template)

Before pack, run:

```bash
cd <PROJECT_DIR> && node "${SKILL_BASE_DIR}/assets/scripts/dashboards/build-dashboard.mjs" --pack-template <PROJECT_DIR>
```

This stages tenant-neutral `dist/_source/` content: `intent.json`, `src/`, config files, scope-only `uipath.json`, and `template.json` containing `scaffoldVersion`, `sdkFloor`, `requiredScopes`, `routingName`, and `ejected: true`; it emits `TEMPLATE_PACKED` with the pack command. It never stages `.dashboard/`, `node_modules`, or `dist`. Run normal pack afterward.

`dist/_source/*` is web-served and publicly fetchable at the app URL. Ship it only for shareable, tenant-neutral templates, never a customer's private dashboard.

A template build (`intent.template: true`) has no org/tenant/base-url/client-id in `uipath.json` (only `scope`); the plugin injects only `uipath:scope`. At runtime the UiPath Apps host injects remaining `<meta name="uipath:*">` config and loads with `?host=embed`; `useAuth` calls `new UiPath()`, which reads host config and delegates the token. The bundle is portable across tenants. Skip Step 6's `CONFIG_OK` check for templates.

---

## Step 8 — Publish (silent)

```bash
cd <PROJECT_DIR> && uip codedapp publish -n "<APP_NAME>" --version "<NEXT_SEMVER>" --output json
```

Read the JSON output (silent — no output shown until success or error):
- **Success** (`Result === "Success"`)→ extract `DeploymentVersion`, continue
- **Contains "409" or "already exists"** → bump version once more, re-pack, retry publish (up to 4 attempts total)
- **Contains "5xx" or HTML** → this is a transient gateway error; wait 10 seconds and retry (up to 4 attempts)
- **Other error** → surface it to the user, stop

---

## Step 9 — Deploy

Set tags from the chosen **mode** (Step 2/4):
- **Standalone** → tags = `"dashboard"`
- **Governance, pinned** → tags = `"governance,dashboard"`
- **Governance, not pinned** → tags = `"governance"`

Two flags differ from pack/publish — getting these wrong is the most common deploy failure:

- **No `--version` on deploy.** The CLI resolves the latest published version itself. Passing `--version` triggers a false `"...has not been published yet"` error.
- **`--path-name` only on a FRESH deploy.** It sets the URL slug the first time. On an **upgrade** the routing name already exists — re-passing `--path-name` errors with `"routing name must be unique"`.

**Fresh deploy** (`deployment.systemName` was empty):

```bash
cd <PROJECT_DIR> && uip codedapp deploy \
  -n "<APP_NAME>" \
  --path-name "<ROUTING_NAME>" \
  --folder-key "<FOLDER_KEY>" \
  --tags "<TAGS>" \
  --output json
```

**Upgrade** (`deployment.systemName` is set; omit `--path-name`):

```bash
cd <PROJECT_DIR> && uip codedapp deploy \
  -n "<APP_NAME>" \
  --folder-key "<FOLDER_KEY>" \
  --tags "<TAGS>" \
  --output json
```

Read the JSON output:
- **Success** → extract `SystemName` and `AppUrl`, continue
- **Contains "indexing" or "not been published"** → platform propagation delay after publish. Show `↻ App is indexing — retrying in 10 seconds (attempt N/3)…`. Wait 10 seconds and retry (up to 3 times). If all 3 fail, surface the error and stop.
- **Contains "not found among folders accessible to your account"** → `uip` older than 1.204.0 only; the key is fine. Re-run the same command **once** with `UIPATH_FOLDER_KEY="<FOLDER_KEY>"` prefixed and `--folder-key` removed, and upgrade the CLI. No wait, no retry loop, no new folder, no re-publish. See [pack-publish-deploy.md](../../../pack-publish-deploy.md#deploy-rejects-a-valid-folder-key-as-not-found-among-folders-accessible).
- **(Fresh deploy only) Contains "conflict", "already exist", or "name must be unique"** → the routing slug is taken; generate a new suffix and retry the fresh deploy (keep `--path-name`):

```bash
node -e "
const base   = process.argv[1].replace(/-[a-z0-9]{4}$/, '')
const suffix = Math.random().toString(36).slice(2, 6)
process.stdout.write(base + '-' + suffix)
" <ROUTING_NAME>
```

Use the new routing name in a fresh deploy call. Retry up to 3 times.

- **Other error** → surface it to the user, stop

---

## Step 10 — Update state.json

```bash
node -e "
const fs = require('fs')
const fp = '.dashboard/state.json'
const s  = JSON.parse(fs.readFileSync(fp, 'utf8'))
s.app.semver                    = process.argv[1]
s.app.routingName               = process.argv[2]
s.deployment.systemName         = process.argv[3] || s.deployment.systemName
s.deployment.deployVersion      = process.argv[4] || s.deployment.deployVersion
s.deployment.appUrl             = process.argv[5] || s.deployment.appUrl
s.deployment.pinnedToGovernance = process.argv[6] === 'true'
s.deployment.lastDeployedAt     = new Date().toISOString()
fs.writeFileSync(fp + '.tmp', JSON.stringify(s, null, 2))
fs.renameSync(fp + '.tmp', fp)
" <NEXT_SEMVER> <ROUTING_NAME> <SYSTEM_NAME> <DEPLOY_VERSION> <APP_URL> <PIN_TO_GOVERNANCE>
```

---

## Step 11 — Report

```
🎉 **<APP_NAME>** is live.

<APP_URL>

Version <NEXT_SEMVER> · <FOLDER_NAME>
```

**(governance only)**
- If pinned: "Your dashboard is pinned to the Governance section. Note: the Governance section is an **Agentic Governance preview** feature — if your org isn't enrolled in the preview, the pin won't appear there yet (contact your UiPath representative for access). The dashboard is live and fully usable at the URL above regardless."
- If not: "To pin it later, say 'redeploy and pin to governance'."

Always: "To update after making changes, say 'deploy this dashboard' again."

---

## Error reference

| Situation | What to do |
|-----------|-----------|
| "Folder Administrator" role not found | Run `uip or roles list --output json` and show the user the available roles |
| Administrators group not found | List groups from the response, ask user which to use |
| Build fails | Show the error — dev credentials are always restored |
| Publish 409 | Auto-bump version and retry (up to 4 times) |
| Publish 5xx / HTML | Wait 10s and retry (up to 4 times) |
| Deploy "indexing" / "not been published" (with NO `--version` passed) | Propagation delay — show retry ticker, wait 10s, retry up to 3 times |
| Deploy "not been published" but you passed `--version` | Remove `--version` from the deploy call — deploy resolves the latest version itself |
| Deploy "not found among folders accessible to your account" | `uip` older than 1.204.0 only — a client-side pre-check current CLIs no longer run. Upgrade; until then re-run **once** as `UIPATH_FOLDER_KEY="<FOLDER_KEY>" uip codedapp deploy …` without `--folder-key` — no waiting, no retry loop, no new folder, no re-publish, no role grants. Zero rows from `uip or folders list` instead means the session lacks `OR.Default`. See [pack-publish-deploy.md](../../../pack-publish-deploy.md#deploy-rejects-a-valid-folder-key-as-not-found-among-folders-accessible) |
| Deploy "routing name must be unique" on an upgrade | You passed `--path-name` on an upgrade — omit it; routing already exists |
| Deploy path-name conflict (fresh deploy) | Generate new suffix, retry deploy only (pack/publish already done) |
| "Agentic Governance is a preview feature and is not enabled for your organization" (on a pinned/governance deploy) | Not a deploy failure — the app IS deployed and reachable at its URL. Governance pinning is preview-gated: the pin just won't surface in the Governance section until the org is enrolled. Report success with the URL, add the preview note (Step 11), and tell the user to contact their UiPath representative for preview access. Do NOT retry or bump the version. |
| state.json missing | Tell user to run the build first |

## Rules

- `-n` is the friendly Title Case display name (`state.json` `app.name`), unchanged for pack, publish, and deploy; never use the routing slug.
- `--version` goes on pack and publish only, never deploy.
- `--path-name` goes on fresh deploy only; the routing name is permanent after first successful deploy.
- Always include `--tags`: standalone → `dashboard`; governance not pinned → `governance`; governance pinned → `governance,dashboard`.
- Mode and folder are independent (Steps 2–4). Only governance targeting a shared folder provisions `setup-admin-folder.mjs` and elevated roles; Personal workspace never provisions roles and standalone never provisions roles.
- Recommend mode from `state.json` metrics and folder from mode (governance → `AdminDashboards`, standalone → Personal workspace); the user may override either through structured choice or free text.
