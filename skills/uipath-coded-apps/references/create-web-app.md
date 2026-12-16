# Create a UiPath Coded Web App

Scaffold a UiPath Coded Web Application with Vite + React + TypeScript and `@uipath/uipath-typescript`.

<!--skill-flavor:host-scope:start-->
<!--skill-flavor:host-scope:end-->

Scaffold and install the SDK before determining scopes. Read scopes from the installed package's version-exact per-method table.

## Pre-flight: Work Out the Setup Values

Do not ask setup questions: determine and state values, then build. Ask only the app type when the request fits both (Critical Rule 1 in [SKILL.md](../SKILL.md)), and the OAuth client in Step 4.2 for an app calling UiPath services.

### Step 1 — Work out the setup values

**UiPath services?** The app calls UiPath services if it reads or writes Data Fabric, storage buckets, Orchestrator assets, queues, processes, jobs or tasks, Maestro, or a conversational agent; uses a `@uipath/ui-widgets-*` component needing scopes ([oauth-scopes.md](oauth-scopes.md) § Widgets); gives a client ID; or asks for sign-in. Otherwise it is browser-only: say so, use no OAuth client or sign-in screen, and still complete every step. Step 3.3 installs `@uipath/coded-apps-dev` and the SDK; Step 5 writes `uipath.json` with blank `clientId` and `scope`. UiPath Apps finds the app by them and deploy reads `uipath.json`; this does not make it public. For visitors without a UiPath account, follow Critical Rule 25.

<!--skill-flavor:preflight-session:start-->
**Environment, org and tenant:** run `uip login status --output json`; never ask the user to type them.

- If `Data.Status` is `Logged in`, use only `Data.BaseUrl` (portal origin, no path, as `<environment>`), `Data.Organization`, and `Data.Tenant`. Missing, `N/A`, or GUID values count as not logged in.
- Otherwise, for a UiPath-service app, ask the user to run `uip login` in their terminal (`uip login --authority "<URL>"` for a host other than `cloud.uipath.com`) and tell you when done; reread status and stop if still not `Logged in`. Never run login yourself. Client-credentials login is only for automated CI supplying credentials, as [SKILL.md](../SKILL.md#cli-setup) § CLI Setup shows.
- Otherwise, for an app calling none, continue with org, tenant, and base URL blank in `uipath.json`, (keep request-named values); the blanks are filled before publishing (Critical Rule 26).
- If the session differs from a request or later user-named org, tenant, or host, stop and tell the user both. They switch with `uip login tenant set "<TENANT>"` for another tenant of the same org, or `uip login` for another org/host; reread status. Do not run these commands or mix a named value with the session.
- If the session cannot be read (no `uip`, or the user ruled it out), use request-named values. For an app calling none, leave the rest blank; for one calling UiPath services, stop and identify missing values. Say values could not be checked against login and run no `uip admin external-apps` command.

Never guess org, tenant, or host.
<!--skill-flavor:preflight-session:end-->

**App name:** do not ask. Use the request's name or derive a short one (`todo-app` for "build me a todo app"). It becomes a folder and command argument and must match `^[a-z][a-z0-9]*(-[a-z0-9]+)*$`; convert it if needed. If that folder exists where the app will go and the user did not request building there, choose another (`todo-app-2`). Before first publish it must also be free across the org ([pack-publish-deploy.md § New App or Update](pack-publish-deploy.md#new-app-or-update)).

**Styling (Q6):** default is `yes`: Apollo Vertex via `@uipath/apollo-wind`, semantic tokens, light/dark toggle, and Tailwind. Use `no` (Tailwind only) for another component library, plain Tailwind/no design system, or requested own styles. "Simple" and "minimal" do not change this.

**OAuth client:** only for a UiPath-service app. Use a requested client ID; otherwise Step 4.2 asks once scopes are known.

### Step 2 — Say what you settled and start building

In one or two lines state app type, name, org/tenant if read, styling, and whether it signs in; do not wait for confirmation.

---

## Step 3 — Scaffold the Project

Run steps in order after values are settled. After Step 3.2, run all steps from the new project directory (`source/` in a solution). Set `timeout: 300000` on every Bash call running `npm install`, `create-vite`, or `npm run build`.

### 3.1 — Resolve the base URL

Map `<environment>` using [SKILL.md](../SKILL.md): `cloud` or `https://cloud.uipath.com` → `https://api.uipath.com`; another `*.uipath.com` portal → its table-defined API host; any other host (Automation Suite/custom) → unchanged. Do not ask. With no `<environment>`, leave blank. Store `<base-url>`.

<!--skill-flavor:scaffold-commands:start-->
### 3.2 — Create the Vite project

A `.uipx` in the working folder or above means solution mode; otherwise use standalone mode. Never use both.

**Standalone:** run this one command:

```bash
npx --yes create-vite@latest <app-name> --no-interactive --template react-ts && node -e "require('fs').existsSync('<app-name>/src/main.tsx')||(console.error('SCAFFOLD_NOT_REACT'),process.exit(1))" && echo SCAFFOLD_OK
```

`SCAFFOLD_OK` is the only valid React signal (Critical Rule 20). On `SCAFFOLD_NOT_REACT` or non-zero exit, rerun the same line with `--overwrite` immediately after `--no-interactive`; a bare rerun exits `0` and changes nothing. Stop after two failed attempts and report output. Then `cd` into `<app-name>`.

**Solution:** from the solution folder, run:

```bash
uip codedapp init ./<app-name> --output json
```

Init writes `project.uiproj`, `webAppManifest.json` with `bundlePath: "source/dist"`, `.env.example`, the `.uipx` entry, the solution resource, starter files under `source/` (`index.html`, `vite.config.ts` with `base: './'` and `@uipath/coded-apps-dev`, tsconfigs, `src/main.tsx`, `src/App.tsx`, `src/uipath.ts`, `package.json` with `build`, and blank `uipath.json`); it writes no `dist/`.

Require `Data.SolutionRegistration.Status` = `Registered` and `Data.Files` to list `source/package.json` and `source/uipath.json`; otherwise stop and report. `Skipped` (for example, two `.uipx` files) means init wrote standalone layout at the root; ignore `Data.NextSteps` because they run the bare starter and `npm run dev` never exits.

- If `Data.Files` lists `source/src/main.tsx`, use init's React starter and run no scaffolder. Verify:

```bash
node -e "require('fs').existsSync('<app-name>/source/src/main.tsx')||(console.error('SCAFFOLD_NOT_REACT'),process.exit(1))" && echo SCAFFOLD_OK
```

- If it lists `source/dist/index.html`, never edit the placeholder into an app. Replace it by running this one command:

```bash
npx --yes create-vite@latest <app-name>/source --no-interactive --overwrite --template react-ts && node -e "require('fs').existsSync('<app-name>/source/src/main.tsx')||(console.error('SCAFFOLD_NOT_REACT'),process.exit(1))" && echo SCAFFOLD_OK
```

On `SCAFFOLD_NOT_REACT` or non-zero exit, rerun once; stop after two failures and report output. `--overwrite` is required because otherwise `create-vite` prints `Operation cancelled`, exits `0`, and changes nothing; with it, `create-vite` empties its target first, so the target is always `<app-name>/source`, never `<app-name>`, which holds the project files init just wrote.

Init requires a nonexistent/empty target; if `<app-name>` exists, choose another rather than `--force`. Then `cd` into `<app-name>/source` and run:

```bash
npm pkg set name=<npm-name>
```

`<npm-name>` is lowercase `<app-name>`. All later commands run there; Step 5.1 writes files and Step 5.3 builds to `source/dist`. Deploy a solution with `uip solution pack`, then `publish` and `deploy`, per [/uipath:uipath-solution](/uipath:uipath-solution), not with § Deploy, after Step 4.3 sets routing and External Application.

### 3.3 — Install dependencies

Run these as **separate commands** in order. The `--@uipath:registry` flag binds only to commands installing `@uipath/*` packages — do not apply it to the others, and do not run a bare `npm install` with the flag.

**Common (always run):** both Q6 paths use `new UiPath()` (no config) — the SDK reads `clientId`, `scope`, `orgName`, `tenantName`, `baseUrl`, and `redirectUri` from `<meta name="uipath:*">` tags injected by `@uipath/coded-apps-dev` (locally) or by the platform (in production). Tailwind is shared too.

**Solution app** (Critical Rule 28): the SDK line below installs resource handles (`1.8.5` or newer); declare resources and reach them by handle per [solution-resources-guide.md](solution-resources-guide.md).

```bash
# UiPath SDK (registry flag forces public npm to bypass GitHub Packages auth)
npm install @uipath/uipath-typescript --@uipath:registry=https://registry.npmjs.org

# coded-apps-dev Vite plugin — injects <meta name="uipath:*"> tags from
# uipath.json so `new UiPath()` (no config) works in local dev
npm install -D @uipath/coded-apps-dev --@uipath:registry=https://registry.npmjs.org

# Tailwind — shared across both Q6 paths
npm install -D tailwindcss@4 @tailwindcss/postcss postcss autoprefixer
```

> **Why the registry flag?** Users may have `@uipath` scoped to GitHub Packages in their `.npmrc`, which requires authentication and causes a 401. The flag forces `@uipath/*` packages to install from the public npm registry.

**Then branch on the Q6 styling choice for the component layer only:**

- **If `default styling = yes`** *(recommended)* — apollo-wind brings Apollo Vertex tokens, dark-mode toggle, and React components:

  ```bash
  # apollo-wind + apollo-core (UiPath design system, public on npm)
  npm install @uipath/apollo-wind @uipath/apollo-core --@uipath:registry=https://registry.npmjs.org

  # Theme toggle deps
  npm install next-themes lucide-react
  ```

- **If `default styling = no`** — keep the SDK + Tailwind baseline above and bring your own component library. No extra dependencies needed.

### 3.4 — Remove Vite defaults that will be overwritten

The scaffold ships default versions of files we replace in Step 5. Delete them first so the Write tool can create them fresh — otherwise each Write requires a Read-first round-trip and produces a benign-but-noisy "Error writing file" message. `uipath.json` and `src/uipath.ts` exist only in init's starter: Step 5.1 writes `uipath.json`, and the `useAuth` hook owns the app's SDK instance.

- **`default styling = yes`** — also overwrites `src/main.tsx` to wrap `<App>` in the theme provider:

  ```bash
  rm -f vite.config.ts src/App.tsx src/index.css src/main.tsx uipath.json src/uipath.ts
  ```

- **`default styling = no`**:

  ```bash
  rm -f vite.config.ts src/App.tsx src/index.css uipath.json src/uipath.ts
  ```

  This path keeps the scaffold's `src/main.tsx`, which must import `./index.css` or Tailwind never loads. When it lacks that import (init's starter), add `import './index.css'` above its `import App` line.
<!--skill-flavor:scaffold-commands:end-->

---

## Step 4 — Determine Scopes & Configure the OAuth Client

An app calling no UiPath service skips this step: it has no scopes/client and Step 5 leaves `clientId` and `scope` blank. The installed SDK supplies the version-exact scope reference.

### 4.1 — Determine required scopes

1. Identify requested UiPath services (Entities, Tasks, Processes, Maestro, Conversational Agent, Buckets, etc.).
2. Start with Common Scope Bundles in [oauth-scopes.md](oauth-scopes.md). Take only rows for what the app does, and the `.Read` variant whenever the app does not write. Never add scopes for features the app does not have yet: the browser token carries every scope, and any script on the page can use it. Add scopes when the feature ships (see oauth-scopes.md).
3. For outside-bundle services/methods and write/action verification, read `node_modules/@uipath/uipath-typescript/docs/oauth-scopes.md`; if absent, use [oauth-scopes.md](oauth-scopes.md).
4. Add scopes for embedded `@uipath/ui-widgets-*` from [oauth-scopes.md](oauth-scopes.md) § Widgets.
5. Deduplicate into a space-separated `<scopes>` string for `uipath.json`.

### 4.2 — Choose the External Application

- With a requested client ID, perform the check below and use **Existing application**.
- If asked to create one, state org and host and await yes; the request itself is yes when no user can be asked. Perform the check, then **Create a new one**.
- Otherwise ask one structured Critical Rule 18 choice, with no recommendation, and wait before Step 5: create in `<org>` on `<environment>` (admin rights required); paste a client ID/name; or pick from the org's External Applications. With no user to ask, do not create/pick: fill `scope`, leave `clientId` blank, and report sign-in cannot work until set.

For selection, show non-confidential applications 20 per page, sorted by name. For page *n*, `<FROM>` = `20 × (n − 1)` and `<TO>` = `<FROM> + 20`; run:

```bash
uip admin external-apps list --output json --output-filter "{Total: length([?!IsConfidential]), Apps: sort_by([?!IsConfidential], &Name)[<FROM>:<TO>].{Id:Id,Name:Name}}"
```

Number across pages, so page 2 starts at 21, and head the page with its range, `Total` and its first and last names, such as "21–40 of 149 (Billing … Invoices)". Show each name and first eight `Id` characters; omit the header when `Total` ≤ 20. Accept any shown-page number, client ID/name, or next/previous request (Critical Rule 18), fetching with the same command. Admin tool prerequisites are in [oauth-client-setup.md](oauth-client-setup.md) § Prerequisites. A `403` means the user cannot create one: request a client ID or org-admin help.

Before creating or using a client, verify `uip login status --output json` still has Step 1's org and host. If not, stop; do not create, do not change the org or host to match the session, and do not switch login. Tell the user both, wait, reread status, use its org/tenant/host, and state them.

**Create:** after that check, state `<scopes>` and both redirect URIs, then read [oauth-client-setup.md](oauth-client-setup.md) for prerequisites/flags and run:

```bash
uip admin external-apps create "<app name>" \
  --non-confidential \
  --user-scope "<scopes>" \
  --redirect-uri "http://localhost:5173,http://localhost:5173/" \
  --output json
```

Use response `id` as client ID. On `403` or authentication failure, do not retry; follow [When the CLI can't be used](oauth-client-setup.md#when-the-cli-cant-be-used).

**Existing:** for a name, run the list command case-insensitively: one match requires user confirmation; several require selection; none restarts the 4.2 question. Read with:

```bash
uip admin external-apps get <CLIENT_ID> --output json
```

Require existence in this org and `Data.IsConfidential` false; if not, say so and ask the 4.2 question again. Compare comma-separated `Data.RedirectUri` and scopes under `Data.Resources` with `http://localhost:5173`, `http://localhost:5173/`, and `<scopes>`. If missing, report what and offer to add; on yes follow [oauth-client-setup.md](oauth-client-setup.md), sending every existing and new redirect URI/scope because `update` replaces lists, then `get` again. On no, restart 4.2. A `403` on get/update requires telling the user both localhost URIs and `<scopes>`, suggesting an admin or another client; retain this ID if requested. Missing application scope breaks token acquisition; missing `uipath.json` scope causes the first call to fail silently with `401`/`403`.

### 4.3 — Solution app: routing name and External Application

Skip standalone apps; deploy sets both. A solution deploys at `https://<org>.uipath.host/<ROUTING_NAME>` (`<org>` lowercase), or on `<env>.uipath.com` at `https://<org>.<env>.uipath.host/<ROUTING_NAME>`; report it after deploy. Deploy registers production redirect URIs, so register only localhost URIs yourself.

<!--skill-flavor:solution-app-resource:start-->
Init leaves solution resource `routingName: "default-app"` and no `externalClientId`. Deploy refuses missing `externalClientId` or a routing name held by another coded app; Studio Web debug reads this resource, not deploy config. Set both before first pack/upload:

1. Choose `<ROUTING_NAME>`: 4–32 lowercase letters, digits, or hyphens. Check with `uip codedapp validate --path-name <ROUTING_NAME> --output json`; if `Data.Available: false`, choose another.
2. Read the key of the entry whose `Name` is `<app-name>`:

   ```bash
   uip solution resources list --kind App --source local --solution-folder <SOLUTION_DIR> --output json
   ```

3. Run:

   ```bash
   uip solution resources edit <APP_RESOURCE_KEY> --patch '{"routingName":"<ROUTING_NAME>","externalClientId":"<CLIENT_ID>"}' --solution-folder <SOLUTION_DIR> --output json
   ```

   Require `Data.Spec` to show both. `uip solution deploy config get` then defaults to them, so the deploy config needs no `config set` for either.
<!--skill-flavor:solution-app-resource:end-->

---

## Step 5 — Write Project Files

### 5.1 — Write project files from templates

Read [../assets/templates/web-app-template.md](../assets/templates/web-app-template.md). Copy each selected section verbatim to its path, applying substitutions; create `src/hooks/` first. Select the Q6 column; `—` means skip. `uipath.json` and `useAuth.tsx` are shared and use `new UiPath()` with no config.

| Path | Q6 yes | Q6 no | Substitutions |
|---|---|---|---|
| `vite.config.ts` | `## vite.config.ts` | `## vite.config.ts` | none |
| `uipath.json` | `## uipath.json` | `## uipath.json` | `{{CLIENT_ID}}`, `{{SCOPES}}`, `{{ORG_NAME}}`, `{{TENANT_NAME}}`, `{{BASE_URL}}` |
| `src/hooks/useAuth.tsx` | `## src/hooks/useAuth.tsx` | `## src/hooks/useAuth.tsx` | none |
| `src/components/Theme.tsx` | `## src/components/Theme.tsx (Q6 = yes only)` | — | none |
| `src/main.tsx` | `## src/main.tsx (Q6 = yes only)` | — | none |
| `src/App.tsx` | `## src/App.tsx` → `### Q6 = yes (apollo-wind)` | `## src/App.tsx` → `### Q6 = no (bare Tailwind)` | none |
| `postcss.config.js` | `## postcss.config.js` → `### Q6 = yes (apollo-wind)` | `## postcss.config.js` → `### Q6 = no (bare Tailwind)` | none |
| `src/index.css` | `## src/index.css` → `### Q6 = yes (apollo-wind)` | `## src/index.css` → `### Q6 = no (bare Tailwind)` | none |

For a no-service app, leave `{{CLIENT_ID}}`/`{{SCOPES}}` blank; in `src/App.tsx` omit `AuthProvider`, `useAuth`, sign-in screen, Sign out button, and imports used only by them; render content directly. Still write `src/hooks/useAuth.tsx`. The expected `Missing keys for local development` warning is harmless. Do not create `tailwind.config.js` or `.env`; Tailwind is in `src/index.css`, and committed `uipath.json` is the sole SDK config.

### 5.2 — `.gitignore`

Neither path writes a `.env`, and `uipath.json` is committed (it holds the SDK config — a public OAuth client ID plus org/tenant/base-URL/redirect-URI, no secrets), so no `.gitignore` change is needed for OAuth config. The project `.uipath/` directory created by `codedapp` commands must stay gitignored. Verify with `grep -i uipath .gitignore` and add `.uipath/` if absent — `create-vite` does not add it.

<!--skill-flavor:scaffold-verify:start-->
### 5.3 — Verify the scaffold

Confirm these files, rewriting missing rows from Step 5.1:

- Q6 yes: `vite.config.ts`, `uipath.json`, `postcss.config.js`, `src/index.css`, `src/hooks/useAuth.tsx`, `src/components/Theme.tsx`, `src/main.tsx`, `src/App.tsx`
- Q6 no: `vite.config.ts`, `uipath.json`, `postcss.config.js`, `src/index.css`, `src/hooks/useAuth.tsx`, `src/App.tsx`

Run:

```bash
npm run build
```

Parse failures, fix the offending file (usually its template row), and rerun; cap fixes at 5 attempts, then ask the user for guidance.
<!--skill-flavor:scaffold-verify:end-->

---

<!--skill-flavor:open-preview-step:start-->
## Step 6 — Open the Preview

As the final build step, before the report, open the preview using Run Locally and tell the user what its table says. If directed to the dev server, do not start one unasked; give the two commands instead.
<!--skill-flavor:open-preview-step:end-->

## Run Locally

<!--skill-flavor:editor-preview:start-->
When asked to preview/run, and after building, try editor preview first. Public no-sign-in apps instead follow [public-coded-app.md § Run locally](public-coded-app.md#run-locally). Pass the absolute folder containing `package.json` (solution: project's `source`):

```bash
node "<skill-dir>/scripts/uipath-apps-preview.mjs" "<absolute app folder>"
```

| Output | Action |
|---|---|
| `OPENING` or `SHOWN` | Tell the user it opens in UiPath Apps editor tab `Preview: <app name>`; sign-in may be requested; toolbar **Point & edit** can describe changes. Do not run `npm run dev` or open a browser. The editor owns/reloads the server; never stop/restart it. If restart is required (for example after `uipath.json` changes), ask the user to close the preview tab, then rerun the script. |
| `REFUSED not_signed_in` | Ask the user to sign in to UiPath Apps in VS Code or Studio in Studio Desktop, then rerun. |
| `REFUSED busy` | Rerun in a few seconds; if still busy, tell the user. |
| `REFUSED port_in_use` | Stop the server if you started it; otherwise ask the user to stop theirs; rerun. |
| `NO_REPLY` | Do not run `npm run dev`. Tell the user to look for `Preview: <app name>`; if absent, they can run `npm run dev` in the app folder. |
| `REFUSED no_app`, `NOT_AVAILABLE`, any other output, or error | Run the dev server below. If the shell cannot keep it running, give the user `cd "<absolute app folder>"` and `npm run dev` to run in their terminal. |
<!--skill-flavor:editor-preview:end-->

```bash
npm run dev
```

Open `http://localhost:5173`. Sign-in apps redirect to UiPath on load and return automatically when a browser session exists; no sign-in screen appears on load, only after `Sign out` or failed sign-in. No-sign-in apps open content. For login failures see [debug.md](debug.md).

Values read with `env` (for example, `env.UIPATH_APPS_REGION ?? 'EU'`) come from `.env.local` locally and are injected by `@uipath/coded-apps-dev`; list used names in committed `.env.example`. See [environment-variables.md](environment-variables.md).

---

## SDK Setup

A no-sign-in app (its `src/App.tsx` has no `AuthProvider`) needs [Adding Sign-In Later](#adding-sign-in-later) before SDK calls. Create `src/uipath.ts`, obtain `sdk` from `useAuth`, and instantiate services:

```typescript
import { useAuth } from './hooks/useAuth';
import { Assets } from '@uipath/uipath-typescript/assets';
// import other services as needed

// In a component or hook:
const { sdk } = useAuth();
export const assets = new Assets(sdk);
```

Discover subpaths/classes from the installed package using [sdk/imports.md](sdk/imports.md). Hook implementation and internal SDK methods are in `## src/hooks/useAuth.tsx` of [../assets/templates/web-app-template.md](../assets/templates/web-app-template.md).

## Calling SDK Services

After authentication, use exported instances:

```typescript
import { assets, entities } from './uipath';

// In a React component or effect:
const items = await assets.getAll({ folderId: 123 }); // replace 123 with your Orchestrator folder ID
const records = await entities.getAllRecords('<entity-id>'); // entity ID is a UUID — look it up via entities.getAll() or the Data Fabric portal (not the friendly name)
```

Standalone apps use literal folder/entity IDs; solution apps declare resources and call `getByName(ProjectResources.<FIELD>)` ([solution-resources-guide.md](solution-resources-guide.md)). Use installed signatures at `node_modules/@uipath/uipath-typescript/dist/<subpath>/index.d.ts` and shipped scopes at `node_modules/@uipath/uipath-typescript/docs/oauth-scopes.md`; see [oauth-scopes.md](oauth-scopes.md).

For Document Understanding validation/correction, embed the Validation Station widget per [widgets/validation-station.md](widgets/validation-station.md): scope `OR.Buckets`, plus `OR.Tasks` when saving completes an Action Center task; add them in Step 4. Prefer `@uipath/ui-widgets-*` and add their scopes in Step 4 ([oauth-scopes.md](oauth-scopes.md) § Widgets):

| Widget | Use | Guide |
|---|---|---|
| Conversational Agent chat | Chat UI over an agent (streaming, attachments, history) | [widgets/conversational-agent-chat.md](widgets/conversational-agent-chat.md) |
| DataTable | CRUD grid over a Data Fabric entity | [widgets/datatable.md](widgets/datatable.md) |
| Multi-file upload | Upload to a storage bucket | [widgets/multi-file-upload.md](widgets/multi-file-upload.md) |
| Classification Station | Review how a DU file was split into documents and their types (`TaskType.DocumentClassification` tasks) | [widgets/classification-station.md](widgets/classification-station.md) |
| DU document viewer | Show a DU document's pages and text, highlight references, let user select values | [widgets/document-viewer.md](widgets/document-viewer.md) |
| PDF viewer | PDFs from buckets, entity attachments, or URLs | [widgets/pdf-viewer.md](widgets/pdf-viewer.md) |
| External auth | External IdP buttons (Google/SAML), not UiPath login | [widgets/external-auth.md](widgets/external-auth.md) |

Every widget stylesheet reads `light`/`dark` on `<body>`, not `<html>`. Q6 yes: `BodyThemeClass` in `src/components/Theme.tsx` sets it; never add another body-class effect. Q6 no: set it once before the first widget, using `document.body.classList.add('light')` in `src/main.tsx` or an effect swapping `light`/`dark` with the app's theme switch.

When implementing specific SDK services, read the corresponding reference:

| Service | Reference |
|---|---|
| Assets, Queues, Buckets, Processes, Tasks | [sdk/orchestrator.md](sdk/orchestrator.md) |
| Data Fabric Entities / ChoiceSets | [sdk/data-fabric.md](sdk/data-fabric.md) |
| Maestro Processes / Cases | [sdk/maestro.md](sdk/maestro.md) |
| Action Center Tasks | [sdk/action-center.md](sdk/action-center.md) |
| Conversational Agent | [sdk/conversational-agent.md](sdk/conversational-agent.md) |
| Pagination patterns | [sdk/pagination.md](sdk/pagination.md) |
| UI patterns (polling, BPMN, HITL) | [patterns.md](patterns.md) |

## Adding Sign-In Later

1. Settle environment/org/tenant as Step 1. If `uipath.json` names different values, stop and tell the user both; continue only after login is switched or session values are chosen.
2. Determine scopes and client as Step 4.
3. Set `clientId`, `scope`, `orgName`, `tenantName`, and `baseUrl` in `uipath.json`.
4. In `src/App.tsx`, wrap existing content in `AuthProvider` and add the sign-in screen from [the template](../assets/templates/web-app-template.md), retaining content as the signed-in view.
5. Build as Step 5.3.

## Router Base Path (optional)

If the app uses a client-side router (React Router, Vue Router), use **Optional: Router base path** in [../assets/templates/web-app-template.md](../assets/templates/web-app-template.md), including `getAppBase()` patterns for React Router v5/v6 and Vue Router.

## Deploy

Follow [pack-publish-deploy.md](pack-publish-deploy.md) for the full pipeline. `uip codedapp deploy` and solution deploy automatically register production redirect URIs on the External Application; no manual step is required.
