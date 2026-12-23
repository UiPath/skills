# Create a UiPath Coded Web App

Scaffold a new UiPath Coded Web Application using Vite + React + TypeScript with the `@uipath/uipath-typescript` SDK.

<!--skill-flavor:host-scope:start-->
<!--skill-flavor:host-scope:end-->
Order matters: the project is scaffolded and the SDK **installed before scopes are determined**, so the scope decision reads the per-method scope table shipped inside the installed package (version-exact) instead of relying on memorized tables.

## Pre-flight: Work Out the Setup Values

Don't ask setup questions: work the values out, say what you chose, and start building. The only questions are the app type when the request fits both (Critical Rule 1 in [SKILL.md](../SKILL.md)), and the OAuth client in Step 4.2 for an app that calls UiPath services.

### Step 1 — Work out the setup values

**Does the app call UiPath services?** Decide from the request. It does if it reads or writes data the SDK references in this folder cover (Data Fabric, storage buckets, Orchestrator assets, queues, processes, jobs or tasks, Maestro, a conversational agent), uses a `@uipath/ui-widgets-*` component that needs scopes ([oauth-scopes.md](oauth-scopes.md) § Widgets), gives a client ID, or asks for sign-in. Otherwise it doesn't: it keeps its data in the browser, and you say so. Examples are a hello-world page, a landing page and a to-do list. Such an app gets no OAuth client and no sign-in screen, and needs no login. It still takes every step below: Step 3.3 installs `@uipath/coded-apps-dev` and the SDK, and Step 5 writes its `uipath.json` with `clientId` and `scope` blank. UiPath Apps finds the app by them, and deploy reads `uipath.json`. That doesn't make it public: for visitors without a UiPath account, follow Critical Rule 25.

<!--skill-flavor:preflight-session:start-->
**Environment, org and tenant** — take them from `uip login status --output json`; never ask the user to type them.

- **Logged in** (`Data.Status` is `Logged in`): use `Data.BaseUrl` (the portal origin, no path, as `<environment>`), `Data.Organization` and `Data.Tenant`, and nothing else from the output. A value that is missing, `N/A` or a GUID counts as not logged in.
- **Any other status, and the app calls UiPath services:** ask the user to run `uip login` in their own terminal (`uip login --authority "<URL>"` for a host other than `cloud.uipath.com`) and to tell you when it is done. Then read the status again; if it is still not `Logged in`, stop and say so. Never run the login yourself. A client-credentials login is only for an automated (CI) run that supplies the credentials, as [SKILL.md](../SKILL.md#cli-setup) § CLI Setup shows.
- **Any other status, and the app calls none:** go on. Leave the org, tenant and base URL blank in `uipath.json`, apart from any the request names; they are filled in before publishing (Critical Rule 26).
- **The CLI is logged in, and the request (or the user later) names a different org, tenant or host:** stop and tell the user both. They switch (`uip login tenant set "<TENANT>"` for another tenant of the same org; `uip login` as above for another org or host), and you read the status again. Don't run these yourself, and never mix a named value with the session's.
- **You cannot read the session at all** (no `uip`, or the user ruled it out): use what the request names. For an app that calls none, leave the rest blank; for one that calls UiPath services, stop and say which value is missing. Say that you could not check the values against a login, and run no `uip admin external-apps` command.

Never write a guessed org, tenant or host.
<!--skill-flavor:preflight-session:end-->

**App name** — don't ask. Use the name in the request, or derive a short one from it (`todo-app` for "build me a todo app"). It becomes a folder name and a command argument, so it must match `^[a-z][a-z0-9]*(-[a-z0-9]+)*$`: convert it if it doesn't. If a folder of that name already exists where the app will go, and the user didn't ask you to build in it, use another name (`todo-app-2`). Before its first publish, the name must also be free across the org ([pack-publish-deploy.md § New App or Update](pack-publish-deploy.md#new-app-or-update)).

**Styling (Q6)** — don't ask. Use `default styling = yes`: UiPath's Apollo Vertex design system (`@uipath/apollo-wind` components, semantic tokens and a light/dark theme toggle, on top of Tailwind). Use `default styling = no` (Tailwind only) when the request names another component library, asks for plain Tailwind or no design system, or brings its own styles. "Simple" or "minimal" is about scope, not look: it still gets `yes`.

**OAuth client** — only for an app that calls UiPath services. Use a client ID the request gives; otherwise Step 4.2 asks for one once the scopes are known.

### Step 2 — Say what you settled and start building

Tell the user in one or two lines: the app type, the name, the org and tenant if you read them, the styling, and whether the app signs in. For example: "I'll build `todo-app` as a Coded Web App with UiPath's Apollo design system. It calls no UiPath service, so the app itself has no sign-in screen." Don't wait for a reply.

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

**In a solution** (a `.uipx` in the working folder or above): the app is a solution project, and its React sources live in the project's `source/` folder. From the solution folder, register the project, which also writes the app's starter:

```bash
uip codedapp init ./<app-name> --output json
```

Init writes the project files (`project.uiproj`, `webAppManifest.json` with `bundlePath: "source/dist"`, `.env.example`, the `.uipx` entry and the app's solution resource) and, under `source/`, a bare React + Vite + TypeScript starter: `index.html`, `vite.config.ts` (`base: './'`, the `@uipath/coded-apps-dev` plugin), the tsconfigs, `src/main.tsx`, `src/App.tsx`, `src/uipath.ts`, a `package.json` with a `build` script and a `uipath.json` with blank values. No `dist/`: the build writes it.

Check the result before going on: `Data.SolutionRegistration.Status` must be `Registered`, and `Data.Files` must list `source/package.json` and `source/uipath.json`. Anything else means the project is not cleanly registered: stop and report it to the user rather than scaffolding. `Skipped` (for example, when the folder holds two `.uipx` files) also means init wrote the standalone layout, at the project root instead of `source/`. Ignore `Data.NextSteps`: those commands run the bare starter by hand, and their `npm run dev` starts a server that never exits. The steps below install, write and build the app.

Then confirm the scaffold, following the line that matches `Data.Files`:

- **It lists `source/src/main.tsx`**: init's React starter is the scaffold. Run no scaffolder over it. Check it:

  ```bash
  node -e "require('fs').existsSync('<app-name>/source/src/main.tsx')||(console.error('SCAFFOLD_NOT_REACT'),process.exit(1))" && echo SCAFFOLD_OK
  ```

- **It lists `source/dist/index.html` instead**: init wrote a static placeholder page (its `package.json` has no scripts), not an app. Never edit it into one. Replace it with the React scaffold:

  ```bash
  npx --yes create-vite@latest <app-name>/source --no-interactive --overwrite --template react-ts && node -e "require('fs').existsSync('<app-name>/source/src/main.tsx')||(console.error('SCAFFOLD_NOT_REACT'),process.exit(1))" && echo SCAFFOLD_OK
  ```

  - Run it as **one** command, as above. On `SCAFFOLD_NOT_REACT` or a non-zero exit, re-run it once; stop after two failed attempts and report the output.
  - `--overwrite` is required: without it, `create-vite` finds the placeholder, prints `Operation cancelled`, exits `0` and changes nothing. With it, `create-vite` empties its target first, so the target is always `<app-name>/source`, never `<app-name>`, which holds the project files init just wrote.

Init comes first, into a folder that does not exist yet: it refuses one that is not empty. If `<app-name>` already exists, use another name, as Step 1 says, rather than passing `--force` to write into it.

Then `cd` into `<app-name>/source` and name the package after the app (`create-vite` names it after its folder, `source`; init's starter already carries the app's name, so there this changes nothing). `<npm-name>` is `<app-name>` in lowercase: npm package names hold no capitals, and `npm pkg set` does not check.

```bash
npm pkg set name=<npm-name>
```

Every subsequent step runs from `<app-name>/source/`: Step 5.1 writes `uipath.json` and the sources there, and the Step 5.3 build lands in `source/dist`, where `bundlePath` points. Deploy the app with the solution (`uip solution pack`, then `publish` and `deploy`, per [/uipath:uipath-solution](/uipath:uipath-solution)), not with § Deploy below, once Step 4.3 has set its routing name and External Application.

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

**An app that calls no UiPath service skips this step:** it has no scopes and no client, and Step 5 writes its `uipath.json` with `clientId` and `scope` blank.

The SDK is now installed, so the version-exact scope reference is on disk.

### 4.1 — Determine required scopes

1. From the user's **request**, identify which UiPath services the app will use (e.g., Entities, Tasks, Processes, Maestro, Conversational Agent, Buckets, etc.).
2. Start from the **Common Scope Bundles** table in [oauth-scopes.md](oauth-scopes.md). Take only the rows for what the app does, and the `.Read` variant whenever the app does not write. Never add scopes for features the app does not have yet: the browser token carries every scope, and any script on the page can use it. Add scopes when the feature ships (see oauth-scopes.md).
3. For services or methods outside the bundles — and to verify write/action methods — read the per-method table shipped in the package: `node_modules/@uipath/uipath-typescript/docs/oauth-scopes.md`. If the installed SDK predates that file, use the fallback in [oauth-scopes.md](oauth-scopes.md).
4. If the app embeds a `@uipath/ui-widgets-*` component, add the widget scopes from [oauth-scopes.md](oauth-scopes.md) § Widgets.
5. Compose the full deduplicated space-separated scopes string. Store as `<scopes>` — Step 5 writes it into `uipath.json`.

### 4.2 — Choose the External Application

- **The request gave a client ID:** make the check below, then go to *Existing application*.
- **The request said to create one:** say which org and host it will be created in and wait for a yes (with no user to ask, the request is the yes: say them and go on), make the check below, then go to *Create a new one*.
- **Otherwise,** ask one structured choice (Critical Rule 18), with no option marked recommended, and wait for the reply before Step 5:
  - **Create a new one in `<org>` on `<environment>`** — this needs admin rights on the org.
  - **Paste a client ID or name**
  - **Pick from the org's External Applications**

  With no user to ask, do not create or pick a client: fill `scope`, leave `clientId` blank, and report that the app cannot sign in until one is set. Until then, it can be previewed with sample data ([sample-data-preview-guide.md](sample-data-preview-guide.md)).

**If the user picks from the list,** show the org's non-confidential External Applications 20 at a time, sorted by name. An org can have hundreds. Fetch each page with one call: for page *n* (counting from 1), `<FROM>` is `20 × (n − 1)` and `<TO>` is `<FROM> + 20`.

```bash
uip admin external-apps list --output json --output-filter "{Total: length([?!IsConfidential]), Apps: sort_by([?!IsConfidential], &Name)[<FROM>:<TO>].{Id:Id,Name:Name}}"
```

Show the page's `Apps` as a numbered list, each with its name and the first eight characters of its `Id`. Number across pages, so page 2 starts at 21, and head the page with its range, `Total` and its first and last names, such as "21–40 of 149 (Billing … Invoices)". When `Total` is 20 or less, show the one page without a header. Let the user pick a number from any page shown, type a client ID or name, or ask for the next or previous page in any wording (Critical Rule 18); fetch that page with the same command. The command needs the admin tool ([oauth-client-setup.md](oauth-client-setup.md) § Prerequisites). A `403` means the user cannot create a client either: ask for a client ID, or say an org admin has to create one.

**Before you create or use a client,** check that `uip login status --output json` still shows the org and host from Step 1: a client works only in the org it was created in. If it doesn't, stop. Don't create anything, don't change the org or host to match the session, and don't switch the login yourself. Tell the user both, wait, then read the status again, take the org, tenant and host from it, and state them.

**Create a new one:** after the check above, tell the user the scopes and the two redirect URIs you are registering, then create it (read [oauth-client-setup.md](oauth-client-setup.md) for the prerequisites and flags):

```bash
uip admin external-apps create "<app name>" \
  --non-confidential \
  --user-scope "<scopes>" \
  --redirect-uri "http://localhost:5173,http://localhost:5173/" \
  --output json
```

`id` in the response is the client ID. On a `403` or an authentication failure, do not retry: follow [When the CLI can't be used](oauth-client-setup.md#when-the-cli-cant-be-used).

**Existing application** (picked, pasted, or given in the request): after the check above, verify it.

- **A name:** run the list command above and look for that name (any case). One match: confirm it with the user. Several: show those and let the user pick. None: say so and ask the 4.2 question again.
- **Read it:** `uip admin external-apps get <CLIENT_ID> --output json`. It must exist in this org and not be confidential (`Data.IsConfidential` false); if not, say so and ask the 4.2 question again.
- **Compare** its redirect URIs (`Data.RedirectUri`, comma-separated) and scope names (under `Data.Resources`) with what the app needs: `http://localhost:5173`, `http://localhost:5173/` and `<scopes>`.
- **Something missing:** tell the user what, and offer to add it; the application may be shared with other apps. On a yes, update the application ([oauth-client-setup.md](oauth-client-setup.md)). `update` replaces each list, so send every existing redirect URI and scope plus the new ones, then `get` again to check that nothing was dropped. On a no, ask the 4.2 question again.
- **Not an admin** (`get` or `update` returns `403`): tell the user what the app needs (both localhost redirect URIs and `<scopes>`), and suggest they ask an org admin to add it or choose a different client. If they want to keep this one, keep its ID.

A scope missing on the application makes the token request fail outright; a scope missing from `uipath.json` makes the first call fail silently with `401`/`403`.

### 4.3 — Solution app: routing name and External Application

Skip for a standalone app, whose deploy sets both. A solution web app deploys at `https://<org>.uipath.host/<ROUTING_NAME>` (`<org>`: organization name in lowercase; on `<env>.uipath.com`, such as alpha or staging: `https://<org>.<env>.uipath.host/<ROUTING_NAME>`). Report that URL after the deploy. The deploy registers it as a redirect URI on the External Application, so register only the localhost ones yourself.

<!--skill-flavor:solution-app-resource:start-->
`uip codedapp init` leaves the app's solution resource with `routingName: "default-app"` and no `externalClientId`. Deploy refuses a missing `externalClientId` and a routing name another coded app in the organization holds; Studio Web debug reads the External Application from this resource, not from the deploy config. Newer CLIs fill both on `uip solution pack`, `upload` and `resources refresh`, so nothing needs setting before the first pack:

- `routingName` becomes the project name, sanitized like `uip codedapp deploy` names an app (lowercase, spaces and underscores to hyphens, other characters dropped, at most 64), only while the resource has none or `default-app`. A routing name set by hand or in Studio Web is kept. The pack that replaces `default-app` warns with the new URL: if the solution was already deployed with `default-app`, add that URL to the External Application's redirect URIs before the next deploy. A project name that gives no valid routing name (fewer than 4 characters, reserved, contains `uipath`, no ASCII letter or digit) keeps `default-app`, with a warning.
- `externalClientId` comes from `clientId` in the project's `uipath.json` (Step 5.1): a real value is written on every pack, a placeholder only fills an empty key. If it is still empty, pack warns; deploy would refuse it.

After the first pack or upload, read the resource's `spec` (`uip solution resources get <APP_RESOURCE_KEY> --solution-folder <SOLUTION_DIR> --output json`; the key comes from step 2 below). Set the values by hand when `routingName` is still `default-app` or another name is wanted, or `externalClientId` is empty (no `clientId` in `uipath.json`, or an older CLI):

1. Pick `<ROUTING_NAME>`: 4–64 lowercase letters, digits or hyphens, not a reserved name and not containing `uipath`. Check it is free with `uip codedapp validate --path-name <ROUTING_NAME> --output json`; on `Data.Available: false`, pick another.
2. Read the key of the entry whose `Name` is `<app-name>`: `uip solution resources list --kind App --source local --solution-folder <SOLUTION_DIR> --output json`.
3. Set what is missing:

   ```bash
   uip solution resources edit <APP_RESOURCE_KEY> --patch '{"routingName":"<ROUTING_NAME>","externalClientId":"<CLIENT_ID>"}' --solution-folder <SOLUTION_DIR> --output json
   ```

   `Data.Spec` must show both values. A later pack keeps the routing name, but writes a real `clientId` from `uipath.json` over `externalClientId`: keep the two equal. `uip solution deploy config get` then defaults to them, so the deploy config needs no `config set` for either.
<!--skill-flavor:solution-app-resource:end-->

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

<!--skill-flavor:open-preview-step:start-->
## Step 6 — Open the Preview

As the last step, once the app the user asked for is in place and before your final report, open its preview with the script in **Run Locally** below, and tell the user what its table says. If the table sends you to the dev server, don't start one the user didn't ask for: give them the two lines that run it instead.

<!--skill-flavor:open-preview-step:end-->
## Run Locally

<!--skill-flavor:editor-preview:start-->
When the user asks to preview or run the app, and when you finish building it, try the editor's preview first. A public (no sign-in) app is the exception: run it as [public-coded-app.md § Run locally](public-coded-app.md#run-locally) says. Pass the absolute path of the folder with the app's `package.json` (in a solution, the project's `source` folder):

```bash
node "<skill-dir>/scripts/uipath-apps-preview.mjs" "<absolute app folder>"
```

It prints one line:

| Output | Do this |
|---|---|
| `OPENING` or `SHOWN` | Tell the user the preview is opening in UiPath Apps, in an editor tab named `Preview: <app name>`. It may ask them to sign in, and **Point & edit** in its toolbar lets them point at anything in the app and describe a change. Don't run `npm run dev` or open a browser. The editor runs the dev server and reloads the preview as files change, so later edits need no new request; never stop or restart it yourself. If it has to restart (after a `uipath.json` change, say), ask the user to close the preview tab, then run the script again. |
| `REFUSED not_signed_in` | Ask the user to sign in (to UiPath Apps in VS Code, to Studio in Studio Desktop), then run the script again. |
| `REFUSED busy` | The editor is busy with another preview or a deploy. Run the script again in a few seconds; if it is still busy, tell the user. |
| `REFUSED port_in_use` | Something already serves the app's port, usually a dev server started earlier. Stop it if you started it, else ask the user to stop theirs; then run the script again. |
| `NO_REPLY` | UiPath Apps got the request but didn't answer in time, and may still be opening the preview. Don't run `npm run dev`: a second dev server would take another port, where sign-in fails. Tell the user to look for an editor tab named `Preview: <app name>`; if none opens, they can run `npm run dev` in the app folder themselves. |
| `REFUSED no_app`, `NOT_AVAILABLE`, any other output, or an error | Run the dev server below. If your shell can't keep a process running (no background commands, as in UiPath Autopilot), give the user two lines to run in their own terminal instead: `cd "<absolute app folder>"` and `npm run dev`. |

<!--skill-flavor:editor-preview:end-->
```bash
npm run dev
```

Open `http://localhost:5173`. An app with sign-in signs in automatically: it redirects to UiPath on load and returns to the app — with no prompt when the browser already has a UiPath session. It never shows a sign-in screen on load; one appears only after `Sign out` or a failed sign-in. An app built without sign-in opens on its content.

An app that calls UiPath services shows no data here when `clientId` is blank or its data is not in the tenant yet (a solution app before its deploy, an entity with no records). Don't send the user to deploy first: offer the [sample-data preview](sample-data-preview-guide.md).

If login fails, see [debug.md](debug.md).

Per-deployment values the app reads with `env` (`env.UIPATH_APPS_REGION ?? 'EU'`) come from `.env.local` during local dev, injected by `@uipath/coded-apps-dev`; list the names the app uses in a committed `.env.example`. See [environment-variables.md](environment-variables.md).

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

Literal folder ids and entity ids above are for standalone apps. Solution app: declare each resource and call `getByName(ProjectResources.<FIELD>)` ([solution-resources-guide.md](solution-resources-guide.md)).

Method signatures come from the installed types (`node_modules/@uipath/uipath-typescript/dist/<subpath>/index.d.ts`); per-method scopes from the shipped `node_modules/@uipath/uipath-typescript/docs/oauth-scopes.md` — see [oauth-scopes.md](oauth-scopes.md) for bundles and the lookup protocol.

If the user wants a **Document Understanding validation UI** (review/correct extraction results), embed the Validation Station widget — see [widgets/validation-station.md](widgets/validation-station.md). Required scope: `OR.Buckets` (plus `OR.Tasks` if the widget completes an Action Center task on save). Add to the `scope` field in `uipath.json` during Step 4.

More prebuilt `@uipath/ui-widgets-*` components — prefer these over hand-rolled UI, and add each widget's scopes to `uipath.json` during Step 4 ([oauth-scopes.md](oauth-scopes.md) § Widgets):

| Widget | Use for | Guide |
|--------|---------|-------|
| Conversational Agent chat | Chat UI over a conversational agent (streaming, attachments, history) | [widgets/conversational-agent-chat.md](widgets/conversational-agent-chat.md) |
| DataTable | CRUD grid over a Data Fabric entity | [widgets/datatable.md](widgets/datatable.md) |
| Multi-file upload | Upload files to a storage bucket | [widgets/multi-file-upload.md](widgets/multi-file-upload.md) |
| Classification Station | Review how a DU file was split into documents and their types (`TaskType.DocumentClassification` tasks) | [widgets/classification-station.md](widgets/classification-station.md) |
| DU document viewer | Show a DU document's pages and text, highlight references, let the user select values | [widgets/document-viewer.md](widgets/document-viewer.md) |
| PDF viewer | Display PDFs from buckets, entity attachments, or URLs | [widgets/pdf-viewer.md](widgets/pdf-viewer.md) |
| External auth | Sign-in buttons for external IdPs (Google/SAML) — NOT UiPath login | [widgets/external-auth.md](widgets/external-auth.md) |

**Widget theme class.** Every `@uipath/ui-widgets-*` stylesheet reads `light` or `dark` on `<body>`, not `<html>`. Q6 = yes: `BodyThemeClass` in `src/components/Theme.tsx` sets it — never add a second body-class effect. Q6 = no: set it yourself, once, before the first widget renders — `document.body.classList.add('light')` in `src/main.tsx`, or an effect that swaps `light` / `dark` when the app has its own theme switch.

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

## Deploy

When ready, follow [pack-publish-deploy.md](pack-publish-deploy.md) for the full deployment pipeline. `uip codedapp deploy` (and a solution deploy) registers the production redirect URIs on the External Application automatically — no manual step is required.
