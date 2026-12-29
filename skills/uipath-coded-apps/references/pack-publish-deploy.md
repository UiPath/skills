# Pack / Publish / Deploy Guide

Complete guide for packaging, publishing, and deploying UiPath Coded Web Applications to production.

<!--skill-flavor:host-scope:start-->
<!--skill-flavor:host-scope:end-->
## Pipeline Overview

```
Build → Pack → Publish → Deploy
  │       │        │         │
  │       │        │         └── Deploy or upgrade the app in UiPath
  │       │        └── Upload .nupkg to Orchestrator + register the app
  │       └── Package build output into .nupkg with UiPath metadata
  └── Build the web application (npm run build)
```

Each step depends on the previous one:
- **Pack** needs the `dist/` directory (from build)
- **Publish** needs the `.nupkg` file (from pack)
- **Deploy** needs the app registration (from publish)

Before publishing or deploying, show the user the summary in Critical Rule 26 of [SKILL.md](../SKILL.md) and wait for a yes. One summary covers a publish and the deploy that follows it.

## Pack

Package the app build output into a `.nupkg` file with UiPath metadata.

### Basic Usage

```bash
# Pack with interactive prompts
uip codedapp pack dist

# Pack with all options specified
uip codedapp pack dist -n my-webapp --version 1.0.0 --author "My Team" --description "Production app"
```

### Options

| Option | Description | Default |
|--------|-------------|---------|
| `<dist>` | Path to build output directory | **Required** |
| `-n, --name <name>` | Package name | Prompted |
| `-v, --version <version>` | Package version | `1.0.0` |
| `--output-dir <dir>` | Output directory for `.nupkg` | `./.uipath` |
| `--author <author>` | Package author | `UiPath Developer` |
| `--description <desc>` | Package description | Prompted |
| `--main-file <file>` | Main entry file | `index.html` |
| `--content-type <type>` | `webapp`, `library`, or `process` | `webapp` |
| `--dry-run` | Preview without creating | `false` |

### Content Types

| Type | Use Case |
|------|----------|
| `webapp` | Standard web application with UI (default) |
| `library` | Reusable component library consumed by other apps |
| `process` | Process-driven application without standalone UI |

### Generated Metadata

The `.nupkg` includes auto-generated UiPath metadata files:

| File | Purpose |
|------|---------|
| `operate.json` | Runtime configuration and app settings |
| `bindings.json` | Resource bindings for connections, assets |
| `bindings_v2.json` | V2 resource bindings, derived from `uipath_resources.ts` declarations — never hand-written |
| `entry-points.json` | API entry point definitions |
| `package-descriptor.json` | Package file mapping and manifest |

### OAuth Client ID

`pack` **copies `uipath.json` verbatim** into the package — it does **not** create, mint, or modify the OAuth client ID. The `clientId` is set once at **scaffold time** (from the External Application) and carried through unchanged by every pack. `uipath.json` is the single source of truth — ensure its `clientId` is correct before packing.

An app that calls no UiPath service has a blank `clientId`. It packs and publishes as it is. Where the org allows a blank client, `deploy` prints `No OAuth client could be resolved for this app`, which is expected for it. Many orgs refuse it with `clientId not found` instead: choose a client as [create-web-app.md](create-web-app.md) Step 4.2 says, run the same deploy command again with `--client-id <id>` added (it overrides the package's client, so no rebuild or new version is needed), and set it in `uipath.json` so the next pack carries it. Creating a client needs at least one scope: for an app that calls no UiPath service, tell the user and ask which scope to grant.

### Dry Run

Preview what would be packaged without creating the file:

```bash
uip codedapp pack dist --dry-run
```

### Output

```
Package Details:
  Name: my-webapp
  Version: 1.0.0
  Type: webapp
  Location: ./.uipath/my-webapp.1.0.0.nupkg
```

---

## Publish

Upload the `.nupkg` to UiPath Orchestrator and register the coded app with the Apps service in a single step.

### Basic Usage

```bash
# Auto-select if only one .nupkg exists
uip codedapp publish

# Select specific package
uip codedapp publish -n my-webapp --version 1.0.0
```

### Options

| Option | Description | Default |
|--------|-------------|---------|
| `-n, --name <name>` | Package name (skip interactive selection) | Auto or prompted |
| `-v, --version <version>` | Package version (requires `--name`). Selects the **first** matching `.nupkg` in unsorted `readdir` order — NOT the highest version. Always pass when multiple versions of the same name sit in `.uipath/`, else publish may pick an old already-published version → `already exists`. | First name match |
| `-t, --type <type>` | App type: `Web` or `Action` | `Web` |
| `--uipath-dir <dir>` | Directory containing `.nupkg` files | `./.uipath` |
| `--personal-workspace` | Publish into your Personal Workspace feed. For an app deployed into your Personal Workspace. | Tenant feed |
| `--folder-path <path>` | Publish into the feed the named folder reads from (path or unique display name). For an app deployed into that folder. | Tenant feed |
| `--folder-key <key>` | Same, with the folder named by key. | Tenant feed |
| `--tenant-feed` | Publish into the tenant feed. The same as passing no feed option from an agent or CI. | Tenant feed |

Pass at most one of the four feed options. See [Publish Feed](#publish-feed).

### Publish Feed

Every folder reads packages from one feed: the tenant feed, the folder's own feed (a folder created with its own package feed, inherited by its subfolders), or a Personal Workspace feed. `deploy` refuses a folder that reads from a different feed than the one the package was published into. So **decide the deploy folder before publishing, and publish into that folder's feed**:

| Deploy target | Publish with |
|---|---|
| Your Personal Workspace | `uip codedapp publish --personal-workspace` |
| A folder with its own package feed, or a subfolder of one | `uip codedapp publish --folder-path "<FOLDER_PATH>"` or `--folder-key <key>`, naming that folder |
| A shared folder on the tenant feed | `uip codedapp publish` |
| A folder whose feed you do not know | `uip codedapp publish --folder-path "<FOLDER_PATH>"` or `--folder-key <key>`. The CLI asks Orchestrator which feed the folder reads from; a folder on the tenant feed publishes into the tenant feed. |

```bash
# Deploy target: Personal Workspace
uip codedapp publish -n my-webapp --version 1.0.0 --personal-workspace
uip codedapp deploy -n my-webapp --folder-key "<PERSONAL_WORKSPACE_FOLDER_KEY>"

# Deploy target: a folder with its own package feed
uip codedapp publish -n my-webapp --version 1.0.0 --folder-path "Finance/Invoicing"
uip codedapp deploy -n my-webapp --folder-path "Finance/Invoicing"
```

Rules:

- **A plain `uip codedapp publish` goes to the tenant feed** when run from an agent or CI. It never picks the Personal Workspace or a folder feed for you.
- **The feed is fixed by the publish, not by the deploy.** `.uipath/app.config.json` records it as `feedKind` (`tenant`, `personal` or `folder`). Read it before deploying when you did not run the publish yourself.
- **Re-publishing an app that is already deployed keeps the feed of its first publish.** The same package published into a second feed registers a second app, and the tenant-feed copy stays registered. Read `feedKind` and pass the matching option: `personal` → `--personal-workspace`, `folder` → `--folder-key <key>` of the deployed folder, `tenant` or absent → no feed option.
- **Published into the wrong feed?** Publish again with the option for the deploy folder, then deploy. Tell the user the first copy stays in the feed it went into.

### App Types

| Type | Description |
|------|-------------|
| `Web` | Standard web app accessible via browser URL (default) |
| `Action` | Action app triggered by UiPath automation workflows |

> **Action apps — always pass `--type Action`.** `publish` defaults to `--type Web`. An action app published without `--type Action` registers as a Web app and will **not** bind to Action Center tasks. Pass `--type Action` on **every** publish of an action app — first deploy and every version update. Never omit it, never rely on the default.

### What Happens Internally

1. Selects the `.nupkg` file (auto-select, by name, or interactive)
2. Uploads the package to Orchestrator via the OData API — needs `OR.Default`
3. Registers the coded app with the UiPath Apps service — needs `Apps.Read Apps.Write`
4. Creates `.uipath/app.config.json` with registration metadata

> **Steps 2 and 3 hit different services with different scope requirements.** The `uip login` session `--scope` must cover **both services** — Orchestrator for step 2, the Apps service for step 3. Interactive `uip login` grants a broad default that includes both; client-credentials logins must request `OR.Default Apps.Read Apps.Write` explicitly, and granular Orchestrator scopes are not a substitute for `OR.Default`. These are the *CLI session* scopes — separate from the runtime OAuth scopes in `uipath.json`. For the failure signatures when either scope set is missing, see [debug.md](debug.md#publish--deploy-fails-under-a-client-credentials-login).

> **`pack`/`publish`/`deploy` read org, tenant, base URL, and token from your `uip login` session** — you don't pass `--org-id`, `--tenant-id`, `--base-url`, or set a `.env` for them. Any `uip login` populates the session (interactive or client-credential). This is the *CLI session* config — distinct from `orgName`/`tenantName`/`baseUrl` in `uipath.json`, which configure the deployed app's **runtime SDK** calls, not the CLI.

### App Config File

After publish, `.uipath/app.config.json` stores the registration:

```json
{
  "appName": "my-webapp",
  "appVersion": "1.0.0",
  "systemName": "my-webapp_abc123",
  "appUrl": null,
  "registeredAt": "2025-02-26T10:00:00.000Z",
  "appType": "Web",
  "personalWorkspace": false,
  "feedKind": "tenant",
  "deploymentId": null,
  "deployedAt": null
}
```

This file is consumed by `deploy` to resolve the app name automatically, and to check that the deploy folder reads from the feed in `feedKind` ([Publish Feed](#publish-feed)). **Do not delete `.uipath/` between publish and deploy.**

### New App or Update

An app is **the same app** (its re-publish bumps the version, and its deploy upgrades it) when the request asks to update or redeploy an existing app, or when `.uipath/app.config.json` in its folder names it. Anything else is **a new app**. Before a new app's first publish, check that its name is free across the org:

```bash
uip codedapp validate --path-name <name> --output json
```

- `Data.Available` is `true`: publish under that name.
- `false`: another app holds it, and `Data.OccupiedBy` gives its `Title`, `DateDeployed` and `DeploymentFolder`. A matching name says nothing about whose app it is, so ask the user whether to update that app (it is then the same app) or to publish this one as `<name>-2`. With no user to ask, use `<name>-2`. Pack, publish and deploy under the chosen name.

Never bump a new app's version to get past `already exists`: that adds a version to another app's package, and its deploy would upgrade that app.

### Multiple Packages

If multiple `.nupkg` files exist in `.uipath/`, the command will prompt for selection unless `--name` is provided:

```bash
# Select by name (skips prompt)
uip codedapp publish -n my-webapp

# Select specific version
uip codedapp publish -n my-webapp --version 2.0.0
```

---

## Deploy

Deploy or upgrade a coded app in UiPath. The command auto-detects whether to perform a fresh deployment or upgrade an existing one.

### Basic Usage

```bash
# Deploy (uses app.config.json)
uip codedapp deploy

# Deploy with explicit name
uip codedapp deploy -n my-webapp
```

### Options

| Option | Description | Default |
|--------|-------------|---------|
| `-n, --name <name>` | App name | From `app.config.json` or prompted |
| `-v, --version <version>` | Target a **specific published version** (different semantic from `pack`/`publish`'s `-v`). **Prefer omitting it** — let it default to Latest. Passing a version that the catalog hasn't finished indexing yields a misleading `"...has not been published yet"` error. | Latest |
| `--path-name <slug>` | URL slug (routing name). **First deploy sets it**; on **upgrade** it's optional — omit to keep the current URL. See "Routing Name on Upgrade" below. | Sanitized app name |
| `--folder-path <path>` | Folder path (`Shared`, `Finance/Invoicing`) or a folder's display name when unique. Resolved to the folder key by the CLI. **Preferred** when the user names a folder. Mutually exclusive with `--folder-key`. | none |
| `--folder-key <key>` | UiPath folder **key** (GUID, not the name). **Always pass explicitly** — see below. | From `UIPATH_FOLDER_KEY` env var, else interactive (avoid) |
| `--org-name <name>` | Organization name (for app URL) | From `uip login` session |

### Fresh Deploy vs. Upgrade

| Scenario | Behavior |
|----------|----------|
| **First deploy** | Deploys version 1 of the app |
| **Already deployed** | Upgrades to the latest published version |

The command resolves the app name from:
1. `--name` flag (highest priority)
2. `.uipath/app.config.json` (created by `publish`)
3. Interactive prompt (fallback)

Deploy picks fresh-vs-upgrade purely on whether the app is **already deployed** (matched by display title) — **not** on the version. `-v` only selects which published version an upgrade targets.

### Routing Name (`--path-name`) on Upgrade

`--path-name` sets the app's **URL slug** (routing name). How it's treated depends on the fresh-vs-upgrade path above:

- **First deploy:** creates the slug. Omitted → defaults to the sanitized app name. If the slug is already taken → `routing name must be unique`.
- **Upgrade, `--path-name` omitted:** routing name unchanged; app keeps its current URL. **Default and safest — use this for a normal upgrade.**
- **Upgrade, current slug re-passed:** no-op, accepted.
- **Upgrade, new unused slug:** routing name is **rewritten** — the app's URL **changes**.
- **Upgrade, slug taken by another app (or one this app previously used and moved off):** ❌ `routing name must be unique`. Vacated slugs were **not** reusable in testing — treat prior routing names as reserved.

> **On upgrade, omit `--path-name` unless you deliberately want to change the URL.** Re-passing a slug the app no longer owns fails with `routing name must be unique`.

### Environment Variables (`--env-vars-file`, `--env`)

A deploy can publish per-deployment configuration the app reads with `env` from `@uipath/uipath-typescript`: `--env-vars-file <path>` takes the `UIPATH_APPS_*` variables from a `.env` file (other names are skipped), and `--env UIPATH_APPS_<NAME>=<value>` adds or overrides one value on top, repeatable. Omit both to keep the deployed values. The values are public, so never pass a secret. Changing them later needs no redeploy: **Edit app details** in Orchestrator, or `deploy` again with the flags, rewrites only the app's `env.js`. Rules, local development and the in-solution path: [environment-variables.md](environment-variables.md).

### Folder

`deploy` targets one Orchestrator folder, named either by path or by key. `delete` takes the same two flags.

The folder must read packages from the feed the app was published into: a Personal Workspace needs `publish --personal-workspace`, and a folder with its own package feed needs `publish --folder-path` / `--folder-key` naming it. A fresh deploy into any other folder is refused. See [Publish Feed](#publish-feed).

Resolution order:
1. `--folder-path <path>` flag — a fully qualified path (`Shared`, `Finance/Invoicing`) or a folder's display name when that name is unique. The CLI resolves it to the key
2. `--folder-key <key>` flag — pass this when you already hold the GUID
3. `UIPATH_FOLDER_KEY=<key>` env-var prefix — the same deploy as `--folder-key`
4. Interactive folder selection (**must avoid** — see warning below)

`--folder-path` and `--folder-key` are mutually exclusive; passing both fails with `--folder-path and --folder-key both name the folder to deploy into. Pass only one of them.`

```bash
uip codedapp deploy -n my-webapp --folder-path "Finance/Invoicing" --output json
```

What `--folder-path` accepts:

- A fully qualified path, matched case-insensitively. A leading or trailing `/` and a Windows-style separator are accepted, so `/finance\invoicing/` resolves the same folder as `Finance/Invoicing`. Spaces around a separator are **not** stripped, so do not pad them.
- A folder's display name, when exactly one folder carries it. A name two folders share fails as ambiguous and the error lists their full paths; pass one of those paths instead.
- A **Personal Workspace** folder, or one inside it.

Two feeds answer this, and they need different scopes. The tenant's folder collection is always queried first — it needs `Folders.View` (`OR.Folders` or `OR.Folders.Read`) whatever you pass. The account's own folders are read after it, and need `OR.Default`:

| What you pass | Is the account's own listing read? |
|---|---|
| A path the tenant collection carries | No — the tenant query settles it |
| A bare display name | Yes, so a workspace folder of that name is not missed |
| A path or name under a Personal Workspace | Yes — the tenant collection never carries a workspace |

That second read happens only when a Personal Workspace could be the target: a package published to a shared folder can never deploy into one, so the read is skipped entirely. Each error names the scope it needed. `--folder-key` reads neither feed. See [debug.md](debug.md#publish--deploy-fails-under-a-client-credentials-login).

> **Name the folder explicitly with `--folder-path` or `--folder-key`.** Running `uip codedapp deploy` with neither drops the command into an interactive folder picker that fails in non-TTY contexts (CI, agent shells, IDE terminals piped to a runner). When invoked from an agent, you MUST pass one of them.

#### Resolving folder name → folder key

`--folder-path` makes this unnecessary for a deploy: pass the name or path straight to the command. Resolve a key yourself only when you need the GUID for something else, such as persisting it in project state or reusing it across many calls.

Resolve it with the **server-side `--name` filter** — do **not** fetch the full list and match client-side. The plain list is **paginated at 50 per page**, so a folder beyond the first page is silently missed. `--name` (contains match), `--path` (prefix), and `--type` all **require `--all`**.

> **Prerequisite:** `uip or ...` commands need the Orchestrator tool. If it is missing, `uip` installs it on first use. If that fails with `automatic tool installation is disabled`, the user turned automatic installs off (`UIPATH_CLI_DISABLE_AUTOINSTALL`): show them the message and ask before running `uip tools install @uipath/orchestrator-tool` (if the `Message` also mentions a pin, ask before running the `uip update` its `Instructions` name instead; see Critical Rule 24).

```bash
# 1. Filter by name server-side (--name is a CONTAINS match, and requires --all)
uip or folders list --all --name "Shared" --output json > /tmp/folders.json

# 2. Pick the EXACT-name match — --name may return several; never blindly take .Data[0]
FOLDER_KEY=$(python3 -c "
import json
with open('/tmp/folders.json') as f:
    d = json.load(f)
match = next((x for x in d['Data'] if x['Name'] == 'Shared'), None)
print(match['Key'] if match else '')
")

# 3. Deploy with the resolved key
uip codedapp deploy -n my-webapp --folder-key "$FOLDER_KEY"
```

If the exact name is ambiguous (multiple exact matches) or not found, surface an error — do NOT fall through to interactive selection.

- `--all` covers **Standard + Solution** folders. A **personal workspace** is *not* in `--all` — resolve it from the default `uip or folders list --output json` where `Type == "Personal"` (or `uip or folders list --all --type personal`).
- For a nested folder, use `--path "<prefix>"` (also requires `--all`).

Each folder JSON object includes: `Key` (GUID — pass this to `--folder-key`), `Name`, `Path`, `Type` (`Personal` / `Solution` / `Standard`), `ParentKey`.

#### Deploy rejects a valid folder key as "not found among folders accessible"

```
"Instructions": "Folder key '<GUID>' was not found among folders accessible to
your account. Re-check the key with 'uip or folders list --output json'."
```

**Only on `uip` older than 1.204.0.** That release dropped the client-side pre-check behind this error: `--folder-key` is no longer rejected for a folder the CLI cannot list, so a current CLI never reports it. To upgrade: that CLI predates the freeze and ignores `versions`, so if the nearest `.uipath/config.json` (the folder you run `uip` in or a parent, else `~/.uipath/config.json`) has `versions.cli` (`<CLI_PIN>`), run `npm i -g @uipath/cli@<CLI_PIN>`, then `uip update`, but only if `<CLI_PIN>` is an exact `major.minor.patch[-prerelease]` version; otherwise show the value to the user and stop: a committed `npm:` alias, git URL or path would install another package. With no `versions.cli`, run `uip update`. Do not work around the error by moving the key into `UIPATH_FOLDER_KEY`: if the CLI cannot be upgraded, show the user the error and stop.

**Zero rows from `uip or folders list` (with `Result: Success`)** is a different problem, with two causes. Tell them apart with `uip or users current --output json`:

- **It fails** (`404 User not found`, or `403` when the token has no `OR.Users` scope): Orchestrator runs the token as the tenant's shared service account and lists that account's folders, not the app's. That happens on `uip` 1.207.x and older whenever the token lacks `OR.Default`, and on any version for an `OR.Default` app that is not an Orchestrator user. A folder role does not change this. From `uip` 1.208.0 a token without `OR.Default` lists every folder its scopes reach; on older versions check a folder with `uip or folders get <path> --output json`.
- **It returns the app's own user:** the token carries `OR.Default` and the app runs as that user, which has no folder role. The list really is empty: give the app a role in the target folder.

See [debug.md](debug.md#publish--deploy-fails-under-a-client-credentials-login).

#### CLI and SDK folder identifiers

Folder identifier names differ across CLI and SDK. The CLI uses `--folder-path` (path or display name), `--folder-key` / `UIPATH_FOLDER_KEY` (GUID), and both apply only to the coded-app `deploy` and `delete` commands. SDK methods use different parameters: Maestro services (`MaestroProcesses`, `ProcessInstances`, `Cases`) take `folderKey` (string GUID), Orchestrator services (`Assets`, `Queues`, `Buckets`, `Processes`) take `folderId` (number). Do not pass the CLI env var into SDK calls. To bridge from a Maestro `folderKey` to an Orchestrator `folderId`, see [sdk/maestro.md](sdk/maestro.md) — and **never** `parseInt(folderKey)`, the GUID is not numeric.

#### Storing the resolved key

```bash
# Persist for re-use across deploys
echo "UIPATH_FOLDER_KEY=$FOLDER_KEY" >> .env
```

### Output

**Fresh deploy:**
```
  App Name: my-webapp
  Version: 1.0.0
  App URL: https://cloud.uipath.com/myorg/apps_/my-webapp
```

**Upgrade:**
```
  App Name: my-webapp
  Version: 2.0.0
  App URL: https://cloud.uipath.com/myorg/apps_/my-webapp
```

---

## Full Pipeline Examples

### First-Time Deployment

```bash
# 1. Authenticate
uip login

# 2. Build the app
npm run build

# 3. Pack
uip codedapp pack dist -n my-webapp

# 4. Publish
uip codedapp publish

# 5. Deploy
uip codedapp deploy
```

### Version Update

```bash
# 1. Make changes and rebuild
npm run build

# 2. Pack with bumped version
uip codedapp pack dist -n my-webapp --version 2.0.0

# 3. Publish new version
uip codedapp publish

# 4. Deploy (auto-detects upgrade)
uip codedapp deploy
```

### CI/CD Pipeline

```bash
# Non-interactive flow with explicit options — every flag passed, no prompts.
# --scope MUST name OR.Default (Orchestrator) AND Apps.Read Apps.Write
# (Apps-service registration in publish) — neither set covers the other.
uip login --client-id $CLIENT_ID --client-secret $CLIENT_SECRET \
  --scope "OR.Default Apps.Read Apps.Write"
npm run build
uip codedapp pack dist -n my-webapp --version $VERSION
# Publish into the feed the deploy folder reads from (tenant feed, the
# folder's own feed, or a Personal Workspace feed): the CLI resolves it.
uip codedapp publish -n my-webapp --version $VERSION --folder-key $FOLDER_KEY
uip codedapp deploy -n my-webapp --folder-key $FOLDER_KEY
```

### Agent flow (user provides folder name only)

```bash
# 1. Resolve folder name → key
FOLDER_KEY=$(uip or folders list --output json \
  | python3 -c "import json,sys;d=json.load(sys.stdin);m=next((x for x in d['Data'] if x['Name']=='$USER_FOLDER_NAME'),None);print(m['Key'] if m else '')")

[ -z "$FOLDER_KEY" ] && { echo "Folder '$USER_FOLDER_NAME' not found"; exit 1; }

# 2. Deploy non-interactively with the resolved key
uip codedapp deploy -n my-webapp --folder-key "$FOLDER_KEY"
```

---

## Deleting an App

| Delete | Command |
|--------|---------|
| Deployed app (one folder) | `uip codedapp delete --display-name "<DISPLAY_NAME>" --folder-path "<FOLDER_PATH>" --yes --output json` |
| Published package | `uip or packages delete "<PACKAGE_ID>:<VERSION>" --yes --output json` |

`<PACKAGE_ID>` is the id in the `.nupkg` file name (`.uipath/<PACKAGE_ID>.<VERSION>.nupkg`). List versions with `uip or packages versions <PACKAGE_ID> --output json`. For a package published with `--personal-workspace`, add `--folder-key <PERSONAL_WORKSPACE_KEY>` to both `uip or packages` commands. `uip or` commands require the Orchestrator tool (see the prerequisite under [Folder](#folder)).

Deleting the package also removes the matching published app version, except in PCI US and PCI Japan. Existing deployments are not removed, so delete them first.

---

<!--skill-flavor:frozen-cli-config:start-->
## Frozen CLI Config

A team can pin the CLI and its tools in the `versions` block of `.uipath/config.json`; `<CLI_PIN>` is its `versions.cli`. While the installed CLI or a tool is off its pin, `uip` refuses the command, with a `Message` such as `which this frozen config does not list` or `freezes the CLI at`. Critical Rule 24 says what to do; this section holds the detail.

- **`Message` says `automatic tool installation is disabled`:** the user turned automatic installs off: show them the `Message` and `Instructions` and ask before running `uip update`.
- **Otherwise, `Instructions` start with `Run 'uip update'`:** run `uip update --output json` once, then retry.
- **`Instructions` name exactly `npm i -g @uipath/cli@<CLI_PIN>`:** run it, but only if `<CLI_PIN>` is an exact `major.minor.patch[-prerelease]` version. Otherwise show the value to the user and stop: a committed `npm:` alias, git URL or path would install another package.
- **Anything else, or a second failure:** show the user the `Message` and `Instructions` and stop.

Never run these to get past a refusal, even when the `Instructions` name them: a command with `--force`, `uip config freeze`, `uip config unfreeze`, `uip config import`, `npm i -g @uipath/cli` without the exact pin, or an edit of the `versions` block. Each one rewrites the team's pins or moves the CLI off them.
<!--skill-flavor:frozen-cli-config:end-->

## Troubleshooting

| Problem | Cause | Solution |
|---------|-------|----------|
| `No packages found` | Missing `.nupkg` | Run `uip codedapp pack` first |
| `Published app with package name '<name>' and version '<version>' already exists` (HTTP 400 on publish) | That name+version is already published — the upload step succeeds (`Package already exists … proceeding`), then **registration** rejects the duplicate | The same app: bump `--version` and re-publish. A new app: the name is another app's; see [New App or Update](#new-app-or-update), never bump |
| `App not found` on deploy | App genuinely not published | Run `uip codedapp publish` first |
| `has not been published yet` / `still being indexed` right after a successful publish | Catalog **indexing lag** — not a missing package | CLI auto-retries ~15s (1/2/4/8s backoff). If it still fails, **wait a few seconds and rerun `deploy`**. If you passed `-v <version>`, drop it — deploy defaults to Latest. |
| `Folder '<NAME>' (<PATH>) is a Personal Workspace folder, but this app was published into the tenant feed.` on deploy | A plain `publish` went to the tenant feed, and a Personal Workspace reads only its own feed | `uip codedapp publish --personal-workspace`, then deploy again. See [Publish Feed](#publish-feed). |
| `Folder <GUID> has its own package feed (<FEED>), but this app was published into the tenant feed.` on deploy | The deploy folder reads from its own feed, where the package is not | `uip codedapp publish --folder-key <GUID>` (the error names the command), then deploy again. |
| `... is a shared tenant folder, but this app was published into your Personal Workspace.` / `Folder <GUID> reads packages from ..., but this app was published into ...` on deploy | The package is in a Personal Workspace or folder feed the deploy folder does not read from | Deploy into a folder on that feed, or `uip codedapp publish --folder-key <GUID>` for the folder you want, then deploy again. |
| `Folder key required` / deploy hangs on prompt | No folder named on the deploy call | Re-run with `--folder-path "<FOLDER_PATH>"`, or `--folder-key <key>` when you hold the GUID (or the `UIPATH_FOLDER_KEY=<key>` env-var prefix). |
| `No folder named '<PATH>' in this tenant.` | No folder the account can reach carries that path or name | Run `uip or folders list --output json` (the error says so) and pass a path it lists, or `--folder-key`. |
| `Folder name '<NAME>' matches N folders: <paths>.` | A display name several folders share | Pass one of the fully qualified paths the error lists, or `--folder-key <key>`. |
| `--folder-path and --folder-key both name the folder to deploy into. Pass only one of them.` | Both folder flags on one call | Keep one. |
| `Not allowed to look up the folder named '<NAME>'.` | Session cannot read the tenant's folders | Grant `Folders.View` (`OR.Folders` or `OR.Folders.Read`), or pass `--folder-key`, which needs no lookup. |
| `'<NAME>' is not in the tenant's folders, and reading your account's own folders was refused` | The name is not shared, and the Personal Workspace check was refused | Grant `OR.Default`, or pass `--folder-key`. |
| `--folder-path has to look the folder up in Orchestrator, which needs a session.` | `--folder-path` with no login and no credential flags | Log in first (see [SKILL.md § CLI Setup](../SKILL.md#cli-setup)), or pass the credential flags the error names. `--folder-key` needs no lookup. |
| `Folder key '<GUID>' was not found among folders accessible to your account` | `uip` older than 1.204.0 only — a client-side pre-check that current CLIs no longer run | Upgrade the CLI ([details](#deploy-rejects-a-valid-folder-key-as-not-found-among-folders-accessible)). |
| `Missing tenant name` on publish | `UIPATH_TENANT_NAME` not set | Set in `.env` or pass `--tenant-name` |
| `The clientId '<GUID>' provided in the package is not valid` on deploy | `uipath.json` shipped a placeholder or unknown `clientId` — the server validates it against External Applications you can access | Put a real client ID in `uipath.json` (an existing non-confidential app with the needed scopes — see [oauth-client-setup.md](oauth-client-setup.md#when-the-cli-cant-be-used)), rebuild, re-`pack`, re-`publish` with a bumped `--version`, then deploy. Retrying deploy alone cannot fix it. |
| `dist/ not found` | App not built | Run `npm run build` |
| Pack shows wrong clientId | Stale `uipath.json` | `pack` copies `uipath.json` verbatim — fix `clientId` there. |
