# Create a UiPath Coded Web App

Scaffold a new UiPath Coded Web Application using Vite + React + TypeScript with the `@uipath/uipath-typescript` SDK.

<!--skill-flavor:host-scope:start-->
<!--skill-flavor:host-scope:end-->
Order matters: the project is scaffolded and the SDK **installed before scopes are determined**, so the scope decision reads the per-method scope table shipped inside the installed package (version-exact) instead of relying on memorized tables.

## Pre-flight: Work Out the Setup Values

Do not ask setup questions. Work the values out, say what you chose, and start building. The one question is the OAuth client, and only for an app that calls UiPath services: Step 4.2 asks it once the app's scopes are known. (Critical Rule 1 in [SKILL.md](../SKILL.md) covers the only other one: the app type, when the request does not settle it.)

### Step 1 — Work out the setup values

**Does the app call UiPath services?** Decide from the request; do not ask. It does when it reads or writes anything the SDK references in this folder cover: Data Fabric entities or choice sets, storage buckets, Orchestrator assets, queues, processes or jobs, tasks, Maestro processes or cases, a conversational agent, or a `@uipath/ui-widgets-*` component that needs UiPath scopes ([oauth-scopes.md](oauth-scopes.md) § Widgets). It also does when the request gives a client ID or asks for sign-in. A hello-world page, a landing page or a to-do list kept in the browser does not. When the request names no UiPath data or service, the app calls none: keep its data in the browser and say so. An app that calls no UiPath service gets no OAuth client and no sign-in screen, and does not need the CLI to be logged in. Having no sign-in screen does not make it a public app: for visitors without a UiPath account, follow Critical Rule 25 instead.

<!--skill-flavor:preflight-session:start-->
**Environment, org and tenant** — these are the CLI session's. Never ask the user to type them. Run `uip login status --output json`:

- **`Data.Status` is `Logged in`:** `Data.BaseUrl` is the portal host (`<environment>`: the origin, no path), `Data.Organization` the org name and `Data.Tenant` the tenant name. Take only these three fields. A value that is missing, `N/A` or a GUID is not known: treat the session as not logged in.
- **Any other status, and the app calls UiPath services:** ask the user to log in. They run `uip login` in their own terminal (`uip login --authority "<URL>"` for a host other than `cloud.uipath.com`) and tell you when it is done; then read the status again. Do not run the login from your own shell, and never log in with a client ID or secret here. If the status is still not `Logged in`, stop and say so.
- **Any other status, and the app calls no UiPath service:** go on without it. Leave the org, tenant and base URL blank in `uipath.json`, apart from what the request names; they are filled in before the app is published (Critical Rule 26).
- **The request, or the user later, names an org, tenant or host, and the CLI is logged in:** it must be the session's. If it is not, stop and tell the user both. They switch (`uip login tenant set "<TENANT>"` for another tenant of the same org, `uip login` as above for another org or host) and you read the status again. Do not run either command yourself, and do not mix a named value with another session's values.
- **You cannot read the session at all** (no `uip`, or the user ruled it out): use what the request names. For an app that calls no UiPath service, leave the rest blank; for one that does, stop and say which value is missing. Say that you could not check the values against a login, and do not run `uip admin external-apps` without a readable session.

Never write a guessed org, tenant or host.
<!--skill-flavor:preflight-session:end-->

**App name** — do not ask. Use the name the request gives; otherwise derive a short one from the request (`todo-app` for "build me a todo app").

- It must match `^[a-z][a-z0-9]*(-[a-z0-9]+)*$` (lowercase kebab-case), because it becomes a folder name and a command argument. Convert a name that does not.
- If a folder of that name already exists where the app will go, and the user did not ask you to build the app in that folder, use another name (`todo-app-2`).

**Styling (Q6)** — do not ask. Use `default styling = yes`: UiPath's Apollo Vertex design system (`@uipath/apollo-wind` components, semantic tokens, and a light/dark theme toggle on top of Tailwind). Use `default styling = no` (Tailwind only) when the request names another component library, asks for plain Tailwind or no design system, or brings its own styles. A "simple" or "minimal" app is about scope, not look: it still gets `yes`.

**OAuth client** — only an app that calls UiPath services needs one. Take a client ID the request gives; otherwise Step 4.2 asks for one once the app's scopes are known. Do not ask about it now.

**Then say what you settled and start building.** In one or two lines, tell the user the app type, the name, the org and tenant when you read them, the styling, and whether the app signs in. For example: "I'll build `todo-app` as a Coded Web App styled with UiPath's Apollo design system. It calls no UiPath service, so the app itself has no sign-in screen." Do not wait for a reply.

---

## Step 3 — Scaffold the Project

Once the values are settled (app name, environment, org, tenant, styling), execute the steps below in order. All steps after Step 3.2 run from inside the new project directory (the project's `source/` folder in a solution).

> **Set `timeout: 300000`** (5 minutes) on every Bash call that runs `npm install`, `create-vite`, or `npm run build` — these can take several minutes and the default 2-minute timeout is not enough.

### 3.1 — Resolve the base URL

Map `<environment>` from Step 1 to a base URL using the table in [SKILL.md](../SKILL.md): `cloud` or `https://cloud.uipath.com` → `https://api.uipath.com`; another `*.uipath.com` portal → its API host per that table; any other host (Automation Suite, custom) → the same host, unchanged. Do not ask for it. With no `<environment>`, leave it blank. Store as `<base-url>`.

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
- Init comes first: it refuses a folder that is not empty, so it cannot run after the scaffold. Never rerun it with the `--force` its error suggests, which overwrites the scaffold's `package.json` and `uipath.json`. If `<app-name>` already exists, use another name, as Step 1 says.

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

**An app that calls no UiPath service skips this step:** it has no scopes and no client, and Step 5 writes its `uipath.json` with `clientId` and `scope` blank.

The SDK is now installed, so the version-exact scope reference is on disk.

### 4.1 — Determine required scopes

1. From the user's **request**, identify which UiPath services the app will use (e.g., Entities, Tasks, Processes, Maestro, Conversational Agent, Buckets, etc.).
2. Start from the **Common Scope Bundles** table in [oauth-scopes.md](oauth-scopes.md) — bundles grant the service family, not just today's methods, so the app has headroom as it evolves.
3. For services or methods outside the bundles — and to verify write/action methods — read the per-method table shipped in the package: `node_modules/@uipath/uipath-typescript/docs/oauth-scopes.md`. If the installed SDK predates that file, use the fallback in [oauth-scopes.md](oauth-scopes.md).
4. If the app embeds a `@uipath/ui-widgets-*` component, add the widget scopes from [oauth-scopes.md](oauth-scopes.md) § Widgets.
5. Compose the full deduplicated space-separated scopes string. Store as `<scopes>` — Step 5 writes it into `uipath.json`.

### 4.2 — Choose the External Application

If the request gave a client ID, go to *existing application* below. If it said to create a new client, say which org and host it will be created in, wait for a yes, and go to *create a new one*. Otherwise:

1. **Ask one structured choice** (Critical Rule 18), with neither option marked recommended:
   - **Use an existing application**
   - **Create a new one in `<org>` on `<environment>`** — it takes admin rights on the org.

   The user can also type a client ID. Wait for the reply before Step 5. With no user to ask, do not create or pick a client: build the app with `scope` filled and `clientId` blank, and report that it cannot sign in until one is set.
2. **If the user chose an existing application, list the ones that already have every scope in `<scopes>`.** This reads each non-confidential External Application's scopes and redirect URIs (about 20 seconds for 150 applications):

   ```bash
   node -e '
   const { execFile } = require("node:child_process");
   const need = process.argv[1].split(/\s+/).filter(Boolean);
   const uris = ["http://localhost:5173", "http://localhost:5173/"];
   const call = (args) => new Promise((done) => execFile("uip", [...args, "--output", "json"],
     { shell: process.platform === "win32", maxBuffer: 1 << 26 },
     (err, out) => { let r; try { r = JSON.parse(out); } catch { r = {}; } done(err ? { error: r.Message || String(err.message) } : r.Data); }));
   const uip = async (args) => {
     for (let tries = 0; ; tries++) {
       const r = await call(args), wait = /429/.test(r?.error || "") && /in (\d+) seconds?/.exec(r.error);
       if (!wait || tries === 3) return r;
       await new Promise((ok) => setTimeout(ok, (Math.min(+wait[1], 60) + 1) * 1000));
     }
   };
   (async () => {
     const all = await uip(["admin", "external-apps", "list"]);
     if (!Array.isArray(all)) return console.log(JSON.stringify({ listFailed: all.error }));
     const ids = all.filter((c) => !c.IsConfidential).map((c) => c.Id), rows = [];
     for (let i = 0; i < ids.length; i += 4)
       for (const d of await Promise.all(ids.slice(i, i + 4).map((id) => uip(["admin", "external-apps", "get", id])))) {
         if (!d || d.error) continue;
         const have = new Set((d.Resources || []).flatMap((r) => (r.Scopes || []).map((s) => s.Name)));
         const redirects = (d.RedirectUri || "").split(",").map((u) => u.trim());
         if (need.every((s) => have.has(s)))
           rows.push({ id: d.Id, name: d.Name, extraScopes: have.size - need.length, missingRedirects: uris.filter((u) => !redirects.includes(u)) });
       }
     rows.sort((a, b) => a.missingRedirects.length - b.missingRedirects.length || a.extraScopes - b.extraScopes);
     console.log(JSON.stringify({ checked: ids.length, withAllScopes: rows.length, best: rows.slice(0, 10) }));
   })();
   ' "<scopes>"
   ```

   It prints one JSON line: `checked`, `withAllScopes`, and up to ten `best` matches, those that already have both localhost redirect URIs first, then those with the fewest extra scopes. Show `best` as a numbered list, each with its name, the first eight characters of its `id`, and "ready" or "needs the localhost redirect URIs added", and let the user pick a number or type a client ID. With no matches, say that no application in the org has these scopes, and ask for a client ID or offer to create a new one. The command needs the admin tool ([oauth-client-setup.md](oauth-client-setup.md) § Prerequisites) and full Node.js; if it is refused or cannot run, ask for a client ID.

**If the user chose to create a new one:** create it with the `uip admin external-apps` CLI — read [oauth-client-setup.md](oauth-client-setup.md) for prerequisites and full flags. Confirm `uip` is authenticated, and still logged in to the org and portal host from Step 1 (`uip login status --output json`): the client is created in the org the CLI is logged in to, and one from another org cannot sign this app in. If either differs, stop: do not create the client, do not change the org or host to match the session, and do not switch the login yourself. Tell the user both and wait, then read the status again, take all three values from it and state them. Otherwise tell the user the scopes and the two redirect URIs you are registering, then:

```bash
uip admin external-apps create "<app name>" \
  --non-confidential \
  --user-scope "<scopes>" \
  --redirect-uri "http://localhost:5173,http://localhost:5173/" \
  --output json
```

Parse `id` from the response — that is the Client ID. If the CLI returns `403` (no admin permission) or can't authenticate, do not retry `create` — follow [When the CLI can't be used](oauth-client-setup.md#when-the-cli-cant-be-used).

**If the user chose an existing application or gave a client ID:** make the same org and host check. An application picked from `best` already has the scopes; one the user typed may not. Read it with `uip admin external-apps get <CLIENT_ID> --output json`. It has to exist in this org with `Data.IsConfidential` false: if not, say so and ask again as in step 1 above. If `get` is refused, keep the ID, say that you could not check it, and tell the user what it must have: both localhost redirect URIs and `<scopes>`. Otherwise compare `Data.RedirectUri` (comma-separated: compare entry by entry) and the scopes under `Data.Resources` with what this app needs: `http://localhost:5173`, `http://localhost:5173/` and `<scopes>`. If something is missing, tell the user exactly what you would add and wait for a yes before the `update` in [oauth-client-setup.md](oauth-client-setup.md): the application may be shared with other apps. `update` replaces each list, so pass every existing redirect URI and scope from `get` plus the additions, then `get` again and check that nothing was dropped. On a no, ask again as in step 1 above. A missing scope at the External Application means the token request is rejected entirely; a scope granted to the app but missing from `uipath.json` causes silent `401`/`403` on first call.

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

**An app that calls no UiPath service:** write `uipath.json` with `{{CLIENT_ID}}` and `{{SCOPES}}` blank, and in `src/App.tsx` leave out the `AuthProvider` wrapper, the `useAuth` import, the sign-in screen and the Sign out button: render the app's content directly, and drop the imports only they used (`tsc -b` fails on unused imports). The dev plugin's `Missing keys for local development` warning is expected for such an app. Still write `src/hooks/useAuth.tsx`; nothing imports it until sign-in is added ([Adding Sign-In Later](#adding-sign-in-later)).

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

An app built without sign-in (its `src/App.tsx` has no `AuthProvider`) needs [Adding Sign-In Later](#adding-sign-in-later) first.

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

## Adding Sign-In Later

An app built without sign-in gets it when a later request needs a UiPath service:

1. Settle the environment, org and tenant as Step 1 says. If `uipath.json` already names another org, tenant or host, stop and tell the user both; go on only when they match, because the user switched the login or told you to use the session's values.
2. Determine the scopes and choose the client, as Step 4 says.
3. Set `clientId` and `scope` in `uipath.json`, and set `orgName`, `tenantName` and `baseUrl` from step 1.
4. In `src/App.tsx`, wrap the app in `AuthProvider` and add the sign-in screen from [the template](../assets/templates/web-app-template.md), keeping the existing content as the signed-in view.
5. Check the build as Step 5.3 says.

---

## Router Base Path (optional)

If the app uses a client-side router (React Router, Vue Router), see the **Optional: Router base path** section of [../assets/templates/web-app-template.md](../assets/templates/web-app-template.md) for `getAppBase()` patterns covering React Router v5/v6 and Vue Router.

---

## Run Locally

```bash
npm run dev
```

Open `http://localhost:5173`. An app with sign-in shows its sign-in screen first and returns to the app after login; an app built without sign-in opens on its content.

If login fails, see [debug.md](debug.md).

---

## Deploy

When ready, follow [pack-publish-deploy.md](pack-publish-deploy.md) for the full deployment pipeline. `uip codedapp deploy` registers the production redirect URIs on the External Application automatically — no manual step is required.
