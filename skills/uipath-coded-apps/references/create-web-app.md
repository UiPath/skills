# Create a UiPath Coded Web App

Scaffold a new UiPath Coded Web Application using Vite + React + TypeScript with the `@uipath/uipath-typescript` SDK.

<!--skill-flavor:host-scope:start-->
<!--skill-flavor:host-scope:end-->
Order matters: the project is scaffolded and the SDK **installed before scopes are determined**, so the scope decision reads the per-method scope table shipped inside the installed package (version-exact) instead of relying on memorized tables.

## Pre-flight: Collect Required Information

Work the setup values out yourself, then confirm them with the user once. Ask only for what you could not work out, and never for something the request already says.

### Step 1 — Work out the setup values

<!--skill-flavor:preflight-session:start-->
**Environment, org and tenant** — these are the CLI session's. Never ask the user to type them. Run `uip login status --output json`:

- **`Data.Status` is `Logged in`:** `Data.BaseUrl` is the portal host (`<environment>`: the origin, no path), `Data.Organization` the org name and `Data.Tenant` the tenant name. Take only these three fields. A value that is missing, `N/A` or a GUID is not known: treat the session as not logged in.
- **Any other status:** ask the user to log in. They run `uip login` in their own terminal (`uip login --authority "<URL>"` for a host other than `cloud.uipath.com`) and tell you when it is done; then read the status again. Do not run the login from your own shell, and never log in with a client ID or secret here. If the status is still not `Logged in`, stop and say so. Never write a blank or guessed org, tenant or host.
- **The request names an org, tenant or host:** it must be the session's. If it is not, stop and tell the user both. They switch (`uip login tenant set "<TENANT>"` for another tenant of the same org, `uip login` as above for another org or host) and you read the status again. Do not run either command yourself. Do not mix a named value with another session's values, and do not go on until they match: Step 4.2 creates the OAuth client in the org the CLI is logged in to, and publish and deploy go to its tenant.
- **You cannot read the session at all** (no `uip`, or the user ruled it out): use what the request names and ask for any of the three it leaves out. With no one to ask, write a marked placeholder such as `<ORG_NAME>` for it and report it as an open issue: the app cannot sign in until it is filled in. Say that you could not check the values against a login, and do not run `uip admin external-apps` without a readable session.
<!--skill-flavor:preflight-session:end-->

**App name** — if the request names the app, use that name. Otherwise suggest one: a short name taken from the request (`todo-app` for "build me a todo app"). The user confirms it in Step 2. Whoever chose it:

- It must match `^[a-z][a-z0-9]*(-[a-z0-9]+)*$` (lowercase kebab-case), because it becomes a folder name and a command argument. Convert a name that does not, and tell the user the converted name.
- If a folder of that name already exists where the app will go, and the user did not ask you to build the app in that folder, ask for another name.

**Styling (Q6)** — do not ask. Use `default styling = yes`: UiPath's Apollo Vertex design system (`@uipath/apollo-wind` components, semantic tokens, and a light/dark theme toggle on top of Tailwind). Use `default styling = no` (Tailwind only) when the request names another component library, asks for plain Tailwind or no design system, or brings its own styles. A "simple" or "minimal" app is about scope, not look: it still gets `yes`.

**Client ID** — the app signs in through an OAuth External Application. If the request gives a client ID, or says to create one, take that. Otherwise the user chooses in Step 2.

### Step 2 — Confirm once

Ask the questions that are still open in **one** round, as structured choices (Critical Rule 18):

1. **App name** — your suggestion first, as the recommended option, and one or two other fitting names, none of them a folder that already exists there. The user can type any other name.
2. **OAuth client** — **Create a new one** (recommended): you create an External Application with the right scopes through the `uip admin external-apps` CLI in Step 4, which needs admin rights on the org. Or **Reuse an existing client ID**: the user gives it now or when Step 4.2 asks, and Step 4 tells them the exact scopes it needs and can add missing ones.
3. **API URL** — only when the host is not a `*.uipath.com` portal (Automation Suite, custom) and the request gives none. Step 3.1 needs it. Offer the portal host itself as the first option.

Introduce the round with what you worked out, in one or two lines, so the user can correct it in the same reply: the org and tenant and their host, that this is a Coded Web App, and the styling. For example: "I'll build a Coded Web App for `acme` / `DefaultTenant` on cloud.uipath.com, styled with UiPath's Apollo design system. Tell me if any of that should differ."

**Wait for the user's reply before writing any files.** A correction to the app type, the styling or the name wins over the options. A different org, tenant or host goes back through Step 1. If the reply leaves a question unanswered, ask that one again: a recommended option is not an answer.

With no question left open, skip the round: state the settled values, the app name included, and continue without waiting. The one exception is a client you are about to create: ask the user to confirm the org and host it will be created in before you continue.

---

## Step 3 — Scaffold the Project

Once the values are settled (app name, environment, org, tenant, styling), execute the steps below in order. All steps after Step 3.2 run from inside the new project directory (the project's `source/` folder in a solution).

> **Set `timeout: 300000`** (5 minutes) on every Bash call that runs `npm install`, `create-vite`, or `npm run build` — these can take several minutes and the default 2-minute timeout is not enough.

### 3.1 — Resolve the base URL

Map `<environment>` from Step 1 to a base URL using the table in [SKILL.md](../SKILL.md) (`cloud` or `https://cloud.uipath.com` → `https://api.uipath.com`; another UiPath-hosted portal → its API host per that table). If the user gave an API URL, in the request or in Step 2, use that verbatim. Store as `<base-url>`.

<!--skill-flavor:scaffold-commands:start-->
### 3.2 — Create the Vite project

The app is part of a solution when the working folder, or a folder above it, holds a `.uipx` file. Follow the matching block, never both.

**Standalone** (no `.uipx`):

```bash
npx --yes create-vite@latest <app-name> --no-interactive --template react-ts && node -e "require('fs').existsSync('<app-name>/src/main.tsx')||(console.error('SCAFFOLD_NOT_REACT'),process.exit(1))" && echo SCAFFOLD_OK
```

Run that as **one** command — `SCAFFOLD_OK` is the only signal that the scaffold is really React (Critical Rule 20). On `SCAFFOLD_NOT_REACT`, or any non-zero exit, re-run the same line with `--overwrite` added immediately after `--no-interactive`; a bare re-run exits `0` and changes nothing. Stop after two failed attempts and report the output to the user rather than continuing past this step.

Then `cd` into `<app-name>`. Every subsequent step runs from this directory.

**In a solution** (a `.uipx` in the working folder or above): the app is a solution project, and its React sources live in the project's `source/` folder. From the solution folder, register the project first:

```bash
uip codedapp init ./<app-name> --output json
```

Init writes the project files (`project.uiproj`, `webAppManifest.json` with `bundlePath: "source/dist"`, `.env.example`, the `.uipx` entry and the app's solution resource) and a placeholder `source/`: a static `dist/index.html`, a `uipath.json` with blank values and a `package.json` with no scripts.

Check the result before going on: `Data.SolutionRegistration.Status` must be `Registered`, and `Data.Files` must list the placeholder as `source/dist/index.html`, `source/uipath.json` and `source/package.json`. Anything else means the project is not cleanly registered: stop and report it to the user rather than scaffolding. `Skipped` (for example, when the folder holds two `.uipx` files) also means init wrote the standalone layout, which the solution would pack as the placeholder.

The placeholder is not the app, so never edit it into one. Replace it with the React scaffold:

```bash
npx --yes create-vite@latest <app-name>/source --no-interactive --overwrite --template react-ts && node -e "require('fs').existsSync('<app-name>/source/src/main.tsx')||(console.error('SCAFFOLD_NOT_REACT'),process.exit(1))" && echo SCAFFOLD_OK
```

- Run it as **one** command, as above. On `SCAFFOLD_NOT_REACT` or a non-zero exit, re-run it once; stop after two failed attempts and report the output.
- `--overwrite` is required: without it, `create-vite` finds the placeholder, prints `Operation cancelled`, exits `0` and changes nothing. With it, `create-vite` empties its target first, so the target is always `<app-name>/source`, never `<app-name>`, which holds the project files init just wrote.
- Init comes first: it refuses a folder that is not empty, so it cannot run after the scaffold. Never rerun it with the `--force` its error suggests, which overwrites the scaffold's `package.json` and `uipath.json`. If `<app-name>` already exists, ask the user for another name.

Then `cd` into `<app-name>/source` and name the package after the app (`create-vite` names it after its folder, `source`):

```bash
npm pkg set name=<app-name>
```

Every subsequent step runs from `<app-name>/source/`: Step 5.1 writes `uipath.json` and the sources there, and the Step 5.3 build lands in `source/dist`, where `bundlePath` points. Deploy the app with the solution (`uip solution pack`, then `publish` and `deploy`, per [/uipath:uipath-solution](/uipath:uipath-solution)), not with § Deploy below.

### 3.3 — Install dependencies

Run these as **separate commands** in order. The `--@uipath:registry` flag binds only to commands installing `@uipath/*` packages — do not apply it to the others, and do not run a bare `npm install` with the flag.

**Common (always run):** both Q6 paths use `new UiPath()` (no config) — the SDK reads `clientId`, `scope`, `orgName`, `tenantName`, `baseUrl`, and `redirectUri` from `<meta name="uipath:*">` tags injected by `@uipath/coded-apps-dev` (locally) or by the platform (in production). Tailwind is shared too.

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

`npx create-vite` ships default versions of files we replace in Step 5. Delete them first so the Write tool can create them fresh — otherwise each Write requires a Read-first round-trip and produces a benign-but-noisy "Error writing file" message.

- **`default styling = yes`** — also overwrites `src/main.tsx` to wrap `<App>` in the theme provider:

  ```bash
  rm -f vite.config.ts src/App.tsx src/index.css src/main.tsx
  ```

- **`default styling = no`**:

  ```bash
  rm -f vite.config.ts src/App.tsx src/index.css
  ```
<!--skill-flavor:scaffold-commands:end-->

---

## Step 4 — Determine Scopes & Configure the OAuth Client

The SDK is now installed, so the version-exact scope reference is on disk.

### 4.1 — Determine required scopes

1. From the user's **request**, identify which UiPath services the app will use (e.g., Entities, Tasks, Processes, Maestro, Conversational Agent, Buckets, etc.).
2. Start from the **Common Scope Bundles** table in [oauth-scopes.md](oauth-scopes.md) — bundles grant the service family, not just today's methods, so the app has headroom as it evolves.
3. For services or methods outside the bundles — and to verify write/action methods — read the per-method table shipped in the package: `node_modules/@uipath/uipath-typescript/docs/oauth-scopes.md`. If the installed SDK predates that file, use the fallback in [oauth-scopes.md](oauth-scopes.md).
4. If the app embeds a `@uipath/ui-widgets-*` component, add the widget scopes from [oauth-scopes.md](oauth-scopes.md) § Widgets.
5. Compose the full deduplicated space-separated scopes string. Store as `<scopes>` — Step 5 writes it into `uipath.json`.

### 4.2 — Create or verify the External Application

**If the user chose to create one:** create it with the `uip admin external-apps` CLI — read [oauth-client-setup.md](oauth-client-setup.md) for prerequisites and full flags. Confirm `uip` is authenticated, and still logged in to the org and portal host from Step 1 (`uip login status --output json`): the client is created in the org the CLI is logged in to, and one from another org cannot sign this app in. If either differs, stop: do not create the client, do not change the org or host to match the session, and do not switch the login yourself. Tell the user both and wait, then read the status again, take all three values from it and state them. Otherwise tell the user the scopes and the two redirect URIs you are registering, then:

```bash
uip admin external-apps create "<app name>" \
  --non-confidential \
  --user-scope "<scopes>" \
  --redirect-uri "http://localhost:5173,http://localhost:5173/" \
  --output json
```

Parse `id` from the response — that is the Client ID. If the CLI returns `403` (no admin permission) or can't authenticate, do not retry `create` — follow [When the CLI can't be used](oauth-client-setup.md#when-the-cli-cant-be-used).

**If the user chose to reuse a client ID:** ask for the ID if you do not have it yet, and make the same org and host check before any `get` or `update`. Show them `<scopes>` and ask whether the External Application already has all of them. If scopes are missing, offer to add them via the `add-scopes` operation in [oauth-client-setup.md](oauth-client-setup.md), or let the user update the app manually. A missing scope at the External Application means the token request is rejected entirely; a scope granted to the app but missing from `uipath.json` causes silent `401`/`403` on first call.

---

## Step 5 — Write Project Files

### 5.1 — Write project files from templates

All file content lives in [../assets/templates/web-app-template.md](../assets/templates/web-app-template.md). For each row below, copy the named section from that file verbatim into the path shown, applying the listed substitutions. Create `src/hooks/` first; the rest of the directories already exist from `create-vite`.

**Pick the template-section column based on the Q6 styling choice.** When the column says `—`, skip that row entirely (the file isn't needed on that path). `uipath.json` and `useAuth.tsx` are shared verbatim — the same SDK init (`new UiPath()` no config) runs on both paths.

| Path | Template section — `default styling = yes` | Template section — `default styling = no` | Substitutions |
|------|---|---|---|
| `vite.config.ts` | `## vite.config.ts` | `## vite.config.ts` | none |
| `uipath.json` | `## uipath.json` | `## uipath.json` | `{{CLIENT_ID}}`, `{{SCOPES}}`, `{{ORG_NAME}}`, `{{TENANT_NAME}}`, `{{BASE_URL}}` |
| `src/hooks/useAuth.tsx` | `## src/hooks/useAuth.tsx` | `## src/hooks/useAuth.tsx` | none |
| `src/components/Theme.tsx` | `## src/components/Theme.tsx (Q6 = yes only)` | — | none |
| `src/main.tsx` | `## src/main.tsx (Q6 = yes only)` | — | none |
| `src/App.tsx` | `## src/App.tsx` → `### Q6 = yes (apollo-wind)` | `## src/App.tsx` → `### Q6 = no (bare Tailwind)` | none |
| `postcss.config.js` | `## postcss.config.js` → `### Q6 = yes (apollo-wind)` | `## postcss.config.js` → `### Q6 = no (bare Tailwind)` | none |
| `src/index.css` | `## src/index.css` → `### Q6 = yes (apollo-wind)` | `## src/index.css` → `### Q6 = no (bare Tailwind)` | none |

> **No `tailwind.config.js` on either path** — Tailwind configuration lives directly in `src/index.css`. No `.env` file either — `uipath.json` (committed) is the single config source for the SDK.

### 5.2 — `.gitignore`

Neither path writes a `.env`, and `uipath.json` is committed (it holds the SDK config — a public OAuth client ID plus org/tenant/base-URL/redirect-URI, no secrets), so no `.gitignore` change is needed for OAuth config. The project `.uipath/` directory created by `codedapp` commands must stay gitignored. Verify with `grep -i uipath .gitignore` and add `.uipath/` if absent — `create-vite` does not add it.

<!--skill-flavor:scaffold-verify:start-->
### 5.3 — Verify the scaffold

First, confirm all expected files for your Q6 branch exist. If any are missing, re-run the corresponding row from Step 5.1.

- **`default styling = yes`:** `vite.config.ts`, `uipath.json`, `postcss.config.js`, `src/index.css`, `src/hooks/useAuth.tsx`, `src/components/Theme.tsx`, `src/main.tsx`, `src/App.tsx`
- **`default styling = no`:** `vite.config.ts`, `uipath.json`, `postcss.config.js`, `src/index.css`, `src/hooks/useAuth.tsx`, `src/App.tsx`

Then run `npm run build` to verify the scaffold compiles and SDK imports resolve:

```bash
npm run build
```

If the build fails, parse the error, fix the offending file (most likely the template row you just wrote), and re-run. Cap at 5 fix attempts before asking the user for guidance.
<!--skill-flavor:scaffold-verify:end-->

---

## SDK Setup

To call SDK services from the app, create `src/uipath.ts` to instantiate services. Get the `sdk` instance from the `useAuth` hook rather than creating a new one:

```typescript
import { useAuth } from './hooks/useAuth';
import { Assets } from '@uipath/uipath-typescript/assets';
// import other services as needed

// In a component or hook:
const { sdk } = useAuth();
export const assets = new Assets(sdk);
```

Subpaths and classes are discovered from the installed package — see the lookup protocol in [sdk/imports.md](sdk/imports.md). The `useAuth` hook implementation and the SDK methods it uses internally are documented in the `## src/hooks/useAuth.tsx` section of [../assets/templates/web-app-template.md](../assets/templates/web-app-template.md).

---

## Calling SDK Services

After authentication, use the exported service instances:

```typescript
import { assets, entities } from './uipath';

// In a React component or effect:
const items = await assets.getAll({ folderId: 123 }); // replace 123 with your Orchestrator folder ID
const records = await entities.getAllRecords('<entity-id>'); // entity ID is a UUID — look it up via entities.getAll() or the Data Fabric portal (not the friendly name)
```

Method signatures come from the installed types (`node_modules/@uipath/uipath-typescript/dist/<subpath>/index.d.ts`); per-method scopes from the shipped `node_modules/@uipath/uipath-typescript/docs/oauth-scopes.md` — see [oauth-scopes.md](oauth-scopes.md) for bundles and the lookup protocol.

If the user wants a **Document Understanding validation UI** (review/correct extraction results), embed the Validation Station widget — see [widgets/validation-station.md](widgets/validation-station.md). Required scope: `OR.Buckets` (plus `OR.Tasks` if the widget completes an Action Center task on save). Add to the `scope` field in `uipath.json` during Step 4.

More prebuilt `@uipath/ui-widgets-*` components — prefer these over hand-rolled UI, and add each widget's scopes to `uipath.json` during Step 4 ([oauth-scopes.md](oauth-scopes.md) § Widgets):

| Widget | Use for | Guide |
|--------|---------|-------|
| Conversational Agent chat | Chat UI over a conversational agent (streaming, attachments, history) | [widgets/conversational-agent-chat.md](widgets/conversational-agent-chat.md) |
| DataTable | CRUD grid over a Data Fabric entity | [widgets/datatable.md](widgets/datatable.md) |
| Multi-file upload | Upload files to a storage bucket | [widgets/multi-file-upload.md](widgets/multi-file-upload.md) |
| PDF viewer | Display PDFs from buckets, entity attachments, or URLs | [widgets/pdf-viewer.md](widgets/pdf-viewer.md) |
| External auth | Sign-in buttons for external IdPs (Google/SAML) — NOT UiPath login | [widgets/external-auth.md](widgets/external-auth.md) |

When implementing specific SDK services, read the corresponding reference:

| Service | Reference |
|---------|-----------|
| Assets, Queues, Buckets, Processes, Tasks | [sdk/orchestrator.md](sdk/orchestrator.md) |
| Data Fabric Entities / ChoiceSets | [sdk/data-fabric.md](sdk/data-fabric.md) |
| Maestro Processes / Cases | [sdk/maestro.md](sdk/maestro.md) |
| Action Center Tasks | [sdk/action-center.md](sdk/action-center.md) |
| Conversational Agent | [sdk/conversational-agent.md](sdk/conversational-agent.md) |
| Pagination patterns | [sdk/pagination.md](sdk/pagination.md) |
| UI patterns (polling, BPMN, HITL) | [patterns.md](patterns.md) |

---

## Router Base Path (optional)

If the app uses a client-side router (React Router, Vue Router), see the **Optional: Router base path** section of [../assets/templates/web-app-template.md](../assets/templates/web-app-template.md) for `getAppBase()` patterns covering React Router v5/v6 and Vue Router.

---

## Run Locally

```bash
npm run dev
```

Open `http://localhost:5173`. The app redirects to UiPath login on first load. After login, it returns to the app.

If login fails, see [debug.md](debug.md).

---

## Deploy

When ready, follow [pack-publish-deploy.md](pack-publish-deploy.md) for the full deployment pipeline. `uip codedapp deploy` registers the production redirect URIs on the External Application automatically — no manual step is required.
