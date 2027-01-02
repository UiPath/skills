# Deployment Guide

Pack → publish → release update → live HTTP endpoint. Covers package anatomy, the production cold-start model (the top source of deployed-only failures), publish credentials, invoke URL discovery, Studio Web push, and solution registration.

<!--skill-flavor:host-scope:start-->
<!--skill-flavor:host-scope:end-->
## Pack

```bash
uip function pack            # -> .uipath/<PACKAGE>.<VERSION>.nupkg
uip function pack --nolock   # exclude package-lock.json from the package
```

`<PACKAGE>`/`<VERSION>` come from `package.json` `name`/`version`. The package ships **raw sources — no bundling, no compilation**:

- Entire project tree copied verbatim into `content/`, excluding `node_modules`, `.git`, `.env`, `.deno`, `dist`, `.uipath`, `*.nupkg` (extra excludes via `uipath.json` `packOptions.directoriesExcluded`/`filesExcluded`).
- `package-lock.json` included by default; `--nolock` or `packOptions.includeLockFile: false` drops it.
- `.npmrc` ships **sanitized**: `@uipath:*` scope lines and credential lines (`_authToken`, `_auth`, `_password`) are stripped; the file is omitted entirely if only comments remain. Custom scope routes (e.g. `@acme:registry=...`) survive.
- Generated manifests: `entry-points.json`, `bindings_v2.json`, `operate.json`, `package-descriptor.json` — see [bindings-guide.md](bindings-guide.md).

Re-packing the same version **overwrites** the existing `.nupkg`; older version files stay in `.uipath/`, and `publish` picks the most recently modified `.nupkg` by mtime. Bump `version` in `package.json` before packing a release, or you may publish a stale file.

## Cold Start — How Production Runs the Package

The production worker does at cold start what pack deliberately did not do: it extracts `content/`, runs `npm install --omit=dev` from the shipped `package-lock.json`, then loads the `.ts` sources directly. **The install runs with no credentials** — pack stripped tokens from `.npmrc`, and no GitHub or private-registry token is available at install time. Everything below follows from that:

1. **Every runtime dependency must be public npm and listed in `dependencies`.** `--omit=dev` skips `devDependencies` entirely. The SDK (`@uipath/coded-functions-js-sdk`) stays in `devDependencies` — the platform provides the runtime.
2. **A runtime dep the lockfile resolves to a private registry breaks the install** — the function crashes or hangs with no logs. Routing `@uipath` to GitHub Packages in the project `.npmrc` is safe for pack-time tooling (that line is stripped from the shipped copy), but every `dependencies` entry in `package-lock.json` must show a `resolved` URL on `registry.npmjs.org`. Gate before packing — after adding a dependency, or whenever `.npmrc` carries custom registry routes: `grep '"resolved"' package-lock.json | grep -v registry.npmjs.org` must print nothing.
3. **Regenerate the lockfile after any `package.json` change** — run `npm install`, then pack. A stale lockfile fails the production install: `errorCode 4801` on every route.
4. **Extensionless intra-project imports hang cold start silently** — local dev resolves them, production does not ([SKILL.md](../../SKILL.md) JS Rule 4).
5. **Genuinely private code cannot be installed — vendor it as source.** Copy it into the project (`functions/_helpers.ts`, or any non-excluded directory such as `lib/`) and import it with explicit `.ts` extensions.

Failure mode when any of these is violated (known sharp edge — install failures have no error surface yet): all functions in the package hang for up to 15 minutes with no logs — exception: a stale lockfile (item 3) surfaces as `errorCode 4801` instead. A healthy deploy may also 500 once on the first call while cold start runs — retry before diagnosing.

## Community Maestro Nodes — Dependency Allow List

The cold start rules above describe the runtime, and the runtime installs any public npm package. A community Maestro node adds a second limit at submit time. A project with `uipath-extensions.json` at its root and a package name `uipath-extensions.<publisher>.<name>` is checked by the `dependency-policy` gate, which reads `dependencies`, `optionalDependencies` and `peerDependencies` and fails each name that is neither on the allow list nor covered by the `@uipath/` publisher rule below. A library that passes every cold start rule can still be blocked here. For example, a node that wraps `pdfkit` fails with `dependency "pdfkit" is not on the allow list`.

- **The list lives in two places.** The index repo `UiPath/uipath-extensions` holds `policy/allowed-dependencies.yaml`, and the index CI uses it. The SDK ships its own copy, and both `uip extension validate` and `uip extension submit` check that copy locally, so the two can differ.
- **A name passes when it is on the list.** Any publisher may use a listed `@uipath/` package, such as the Functions SDK `@uipath/coded-functions-js-sdk`. An `@uipath/` package that is not on the list passes only when the publisher in the node's package name is listed in `policy/trusted-uipath-publishers.yaml`. Read the live file for every name.
- **A version problem is not a list problem.** An npm alias (`npm:...`) or a version that is not a registry range or dist-tag fails the gate whatever the list holds. Change the spec in `package.json`. A policy pull request cannot fix it.
- **Read the live list before you pick a library.** The default index is `UiPath/uipath-extensions`, and `submit --index <owner/repo>` selects another one. Call that repository `<INDEX>`, resolve it once, and use it for every read, check and pull request below. For example, `gh api repos/<INDEX>/contents/policy/allowed-dependencies.yaml -H "Accept: application/vnd.github.raw"`. For a scoped `@uipath/` package, also read the trusted publishers file. The repo is internal, so the call needs access. If it fails, the current list is unknown. Tell the user which policy you could verify (the SDK copy that `validate` uses), say that the SDK copy can be older than the index, and ask them to confirm the current policy before you call a dependency blocked.
- **Warn first, then ask once.** When the task needs a library that neither the allow list nor the `@uipath/` publisher rule accepts, tell the user before you write code that imports it. Then call `AskUserQuestion` once. The question names the package, the node and the license from npm. The options are to open a draft policy pull request (recommended), to write the logic without the library, or to stop. Do not open a pull request or edit a list file without a yes. Never move the package to `devDependencies` to pass the gate, because production skips it.
- **Without `gh`, as in Studio Web, do not offer the pull request.** Name the package and tell the user to follow the pull request and `submit` steps below on a developer machine.
- **A yes covers one action, a draft pull request against `<INDEX>`.** It adds the name to `policy/allowed-dependencies.yaml`, and the description says which node needs the package and why. A package whose license scan must be skipped also needs `policy/license-exempt-packages.yaml` and the test that pins it, `tests/committed-policy.test.ts`. Code owners review `policy/`, so the skill never merges, approves or pings them. Ask the user to check the diff and mark the pull request ready for review, then stop. When it has merged, run `submit --dry-run` for the node, show the result, and run `submit` after the user approves. A node pull request stacked on the policy branch, or one pull request with both, fails. If `gh api repos/<INDEX> --jq .permissions.push` prints `false`, or `submit` prints `you cannot push branches to <INDEX>`, send the user to `#feat-maestro-community-node` and open no pull request. The full procedure is in [Add a dependency](https://github.com/UiPath/uipath-extensions/blob/main/docs/CONTRIBUTING.md#add-a-dependency) in the index repository.
- **The SDK copy follows the default index file in a later release.** Until then, what a local miss does depends on the SDK build. An older build stops `submit` on it, so a package the index already allows can still be blocked. A newer build reports it as a review finding that names the package, and `submit` continues. `validate` fails on the miss in both. If `submit` stops on the default index, install an SDK release whose local policy includes the package, then run `validate` again before you retry `submit`.
- **Allowed does not mean accepted.** The index CI also runs the `dependency-tree` and `license-cve` checks, and either one can still reject the node.

## Publish

```bash
uip function publish --feed-id <FEED_ID>   # omit --feed-id for the interactive feed picker
```

Uploads the newest `.nupkg` (by mtime) from `.uipath/` to an Orchestrator process feed. Credentials via flags or env vars:

| Flag | Env var | Value |
|---|---|---|
| `--url` | `UIPATH_URL` | platform base URL |
| `--org` | `UIPATH_ORGANIZATION_NAME` | organization **name** |
| `--tenant` | `UIPATH_TENANT_NAME` | tenant **name** |
| `--token` | `UIPATH_ACCESS_TOKEN` | access token |

> Names, not GUIDs — distinct from the handler-local `UIPATH_ORG_ID`/`UIPATH_TENANT_ID` fallbacks ([local-dev-guide.md](local-dev-guide.md)).

Publish failures: `401`/`403` → re-check the credential env vars above; feed errors → rerun without `--feed-id` for the interactive picker.

### Manual step: update the Function Release

Publishing uploads the version, but the Function Release stays pinned to the previous one until you update it in Orchestrator → **Automations → Processes** (REST: `/odata/Releases` — the UI says "Processes", the API says "Releases"). Only then does Orchestrator re-read the manifests and sync triggers — full lifecycle table (rename = trigger delete+create) → [bindings-guide.md](bindings-guide.md).

## Invoke

```text
https://api.<HOST>/<ORG_ID>/<TENANT_ID>/orchestrator_/t/<FOLDER_KEY>/<TRIGGER_PATH>
```

| Segment | Value |
|---|---|
| `api.<HOST>` | the `api.*` subdomain (e.g. `api.uipath.com`) — browsers must call `api.*` ([http-semantics-guide.md](http-semantics-guide.md#cors)) |
| `<ORG_ID>` / `<TENANT_ID>` | org/tenant **GUIDs** for browser callers (slugs also work from curl) |
| `<FOLDER_KEY>` | the **folder's Key GUID** — same for every function in the folder, not per-trigger |
| `<TRIGGER_PATH>` | `<PROCESS_SLUG>/<SLUG>` when the process has a slug, `<SLUG>` alone when it has none. Read it from the trigger (below); do not build it from the package name |

- `<SLUG>` is the `defineFunction` `path` without the leading `/`.
- `<PROCESS_SLUG>` belongs to the process (release), not the package. For a package that asks for one (`operate.json` → `deploymentOptions.generateSlug: true`, which JS/TS `pack` writes), Orchestrator sets it once from the **process name**, with each run of non-alphanumeric characters turned into `-`: process `My Functions` → `My-Functions`. Renaming the process does not change it, and users can edit it, so always read it from `ExternalReference`.
- When the process has no slug, the URL has no segment between `<FOLDER_KEY>` and `<SLUG>`.

```bash
curl -s -X POST "https://api.<HOST>/<ORG_ID>/<TENANT_ID>/orchestrator_/t/<FOLDER_KEY>/<TRIGGER_PATH>" \
  -H "Authorization: Bearer <TOKEN>" -H "Content-Type: application/json" -d '{}'
```

Always send `Content-Type: application/json` and a JSON body — `'{}'` when the function takes no input ([SKILL.md](../../SKILL.md) JS Rule 7). GET functions take input as query-string parameters instead.

### Discovering `<FOLDER_KEY>` and `<TRIGGER_PATH>`

```bash
curl -s "https://api.<HOST>/<ORG_ID>/<TENANT_ID>/orchestrator_/odata/HttpTriggers" \
  -H "Authorization: Bearer <TOKEN>" -H "X-UIPATH-OrganizationUnitId: <FOLDER_ID>"
```

Each row carries `Method`, `Slug`, `Release.Name` (the process name), and `ExternalReference` of the form `<METHOD> <TRIGGER_PATH> <FOLDER_KEY>`. In the URL the last two parts are swapped: `<FOLDER_KEY>` first, then `<TRIGGER_PATH>`. Copy each value unchanged. Read the row again after you update the release, because the update syncs the triggers and their address can change. For a `path` with a pattern such as `/orders/:id`, replace the pattern segments with real values. This needs a process slug: without one, Orchestrator matches the path literally and `orders/42` returns `404 errorCode 1623`.

| Wrong move | Result |
|---|---|
| Trigger's own `Id` as `<FOLDER_KEY>` | `404 errorCode 1623` ("HTTP trigger not found") |
| Wrong folder key or unmatched slug | `404 errorCode 1623` |
| Package name in the URL when the process has another slug, or none | `404 errorCode 1623` |
| `odata/ApiTriggers` with `$filter=ProcessKey ...&$select=Key,Name,Url` | `400 errorCode 1000` — the DTO lacks those fields; use `HttpTriggers` |

Deployed status codes and the 25 s timeout / 303 behavior → [http-semantics-guide.md](http-semantics-guide.md); calling from a Coded App frontend → [coded-app-wiring-guide.md](coded-app-wiring-guide.md).

## Studio Web push

```bash
uip function push --project-id <PROJECT_ID>
```

Diff-by-hash source sync into a Studio Web project (same credential env vars as publish). Updates `.uipath/studio_metadata.json` (project version auto-increments; open editors prompt Reload); never touches `project.uiproj`, `.project`, or `.settings`.

## Solution registration

JS/TS projects have no `uip function init` (Python-only) and need none — the `uipath.json` marker already identifies the project:

```bash
uip solution projects add <FUNCTION_PROJECT_PATH>
uip solution pack   # packs the function project in-process; no separate uip function pack needed
```
