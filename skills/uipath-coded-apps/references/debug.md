# Debug: UiPath Coded App Issues

Diagnose and fix UiPath coded apps and coded action apps: auth, OAuth callbacks, scopes, API calls, OData, CORS, deploy/routing, and related configuration.

**AUTONOMY PRINCIPLE**: Do everything possible with tools. Ask the user only for actions the agent physically cannot do: entering passwords or 2FA codes during login, or confirming a destructive portal action. Never ask the user to report completion if it can be detected.

**Specifically, External Application configuration changes (adding scopes, adding redirect URIs) are one `uip admin external-apps update` CLI call — see [oauth-client-setup.md](oauth-client-setup.md).** When a fix requires an app change, run the CLI. For an External Application not created for this app in this session, say what you would add and wait for a yes first, unless the user already asked for that exact change: it may be shared with other apps. Do not:
- Say *"I can't make that change from here"* (you can — the CLI updates the app directly)
- Run `open <portal URL>` to hand the browser to the user
- List manual click-through steps for the user to perform
- Present "Option A: open the portal for you to click / Option B: try something else" menus

The only time to fall back to the [manual portal steps](oauth-client-setup.md#manual-portal-fallback) is when the CLI can't run — not authenticated, or the identity lacks external-app admin permission (`403`; one attempt is the diagnosis — see [When the CLI can't be used](oauth-client-setup.md#when-the-cli-cant-be-used)).

**SDK-FIRST PRINCIPLE**: Before writing custom code, check methods already provided by `@uipath/uipath-typescript`.

**HARD RULE**: Do not edit any file, environment variable, or external config until **Step 0** produces a concrete observation: specific URL, console error, HTTP status, or on-page error text.

**No sign-in by design**: If `uipath.json` has blank `clientId` and `src/App.tsx` has no sign-in screen, the app calls no UiPath service; missing login is not a failure, so skip auth steps. To add sign-in, follow [create-web-app.md § Adding Sign-In Later](create-web-app.md#adding-sign-in-later).

## Step 0: Reproduce the Failure

Reproduce and observe first; do not ask for details obtainable by running the app.

### 0a — Start the dev server

Check whether it is running; otherwise run in the background:

```bash
lsof -i :5173 2>/dev/null || (npm run dev &)
```

Use `vite.config.ts`'s `server.port` when non-default.

### 0b — Check for Chrome and Playwright

Verify system Chrome and Playwright:

```bash
(ls "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" 2>/dev/null \
 || command -v google-chrome 2>/dev/null \
 || command -v google-chrome-stable 2>/dev/null \
 || ls "/c/Program Files/Google/Chrome/Application/chrome.exe" 2>/dev/null \
 || ls "/c/Program Files (x86)/Google/Chrome/Application/chrome.exe" 2>/dev/null) \
 && echo "chrome-found" || echo "chrome-missing"

npx playwright --version 2>/dev/null || echo "playwright-missing"
```

If Playwright is missing, install into a dedicated directory, not the app:

```bash
mkdir -p ~/.uipath-skills/playwright && cd ~/.uipath-skills/playwright \
  && (test -f package.json || npm init -y >/dev/null) \
  && (test -e node_modules/playwright || npm install playwright)
```

If Chrome is missing, skip to Step 0d and ask for the address-bar URL, on-screen error text, or devtools console/network output.

### 0c — Run the reproduction script

Write this to `~/.uipath-skills/playwright/reproduce.mjs`, or the project root when Playwright is installed there, substitute `APP_URL` for a non-5173 port, and run it from its directory:

```bash
cd ~/.uipath-skills/playwright && node ./reproduce.mjs
```

Do not write to `/tmp/`: ESM `import 'playwright'` needs a parent tree containing `node_modules/playwright`.

```js
import { chromium } from 'playwright';
import { homedir } from 'os';
import { join } from 'path';

const APP_URL = 'http://localhost:5173';
const USER_DATA_DIR = join(homedir(), '.uipath-playwright-profile');
const SCRIPT_NAME = 'reproduce';
const LOGIN_BUTTON_REGEX = /sign in|log in|login|continue|authenticate/i;
let __page = null;
let __context = null;
process.on('unhandledRejection', async (err) => {
  if (__page) {
    const stamp = new Date().toISOString().replace(/[:.]/g, '-');
    const shotPath = `./${SCRIPT_NAME}-FAIL-${stamp}.png`;
    try { await __page.screenshot({ path: shotPath, fullPage: true }); } catch {}
    let htmlPreview = '';
    try { htmlPreview = (await __page.content()).slice(0, 3000); } catch {}
    let title = '';
    try { title = await __page.title(); } catch {}
    console.error(JSON.stringify({
      status: 'error', message: err?.message || String(err), url: __page.url(), title,
      screenshot: shotPath, htmlPreview,
    }, null, 2));
  } else console.error(JSON.stringify({ status: 'error', message: err?.message || String(err) }));
  try { await __context?.close(); } catch {}
  process.exit(1);
});

async function checkDevServer() {
  try {
    const res = await fetch(APP_URL, { method: 'GET', signal: AbortSignal.timeout(3000) });
    if (!res.ok && res.status >= 500) throw new Error(`HTTP ${res.status}`);
  } catch (err) {
    console.error(JSON.stringify({ status: 'error', message: `Dev server not reachable at ${APP_URL} (${err?.message || err}). Start it with \`npm run dev\` (see Step 0a) and retry.` }));
    process.exit(1);
  }
}

(async () => {
  await checkDevServer();
  const context = await chromium.launchPersistentContext(USER_DATA_DIR, { headless: false, channel: 'chrome' });
  __context = context;
  const page = context.pages()[0] || await context.newPage();
  __page = page;
  const consoleAll = [];
  const consoleErrors = [];
  page.on('console', (msg) => {
    const entry = `[${msg.type()}] ${msg.text()}`;
    consoleAll.push(entry);
    if (consoleAll.length > 50) consoleAll.shift();
    if (msg.type() === 'error') consoleErrors.push(msg.text());
  });
  const failedRequests = [];
  page.on('response', async (res) => {
    if (res.status() >= 400) {
      let body = '';
      try { body = (await res.text()).slice(0, 500); } catch {}
      failedRequests.push({ url: res.url(), status: res.status(), body });
    }
  });
  await page.goto(APP_URL);
  try {
    const btn = page.getByRole('button', { name: LOGIN_BUTTON_REGEX });
    if (await btn.isVisible({ timeout: 2000 })) await btn.click();
  } catch {}
  const isLocalhost = () => { const h = new URL(page.url()).hostname; return h === 'localhost' || h === '127.0.0.1'; };
  const hasOAuthError = () => /[?&](error|errorCode)=/i.test(page.url());
  const phase1Deadline = Date.now() + 30 * 1000;
  while (Date.now() < phase1Deadline && isLocalhost()) await page.waitForTimeout(1000);
  if (!isLocalhost()) {
    const phase2Deadline = Date.now() + 3 * 60 * 1000;
    while (Date.now() < phase2Deadline) {
      if (isLocalhost() || hasOAuthError()) break;
      await page.waitForTimeout(2000);
    }
  }
  await page.waitForTimeout(5000);
  const finalUrl = page.url();
  const errorText = await page.evaluate(() => document.body.innerText.slice(0, 1000));
  await context.close();
  console.log(JSON.stringify({ finalUrl, consoleAll, consoleErrors, failedRequests, errorText }, null, 2));
})();
```

Parse the JSON output — it contains everything needed to classify the failure:
- `finalUrl` — where the browser ended up (check for `?error=`, `?code=`, or an unexpected domain)
- `consoleAll` — last 50 console messages of any level (SDK init traces, warnings, etc.)
- `consoleErrors` — JS errors only
- `failedRequests` — any 4xx/5xx responses with status, URL, and truncated body
- `errorText` — first 1000 chars of visible page text (catches on-screen error banners)

**On unhandled failure** (script crashes mid-run — e.g. the login selector throws, the page navigates to an unreachable host, or Playwright hits a protocol error) the handler emits a different payload on **stderr**:

```json
{ "status": "error", "message": "...", "url": "...", "title": "...", "screenshot": "./reproduce-FAIL-<stamp>.png", "htmlPreview": "..." }
```

Read the `screenshot` path with the `Read` tool — it often diagnoses the failure by itself (e.g. a stuck login screen, an OAuth error page, a blank canvas). Fall back to `htmlPreview` if the screenshot is inconclusive. The cleanup step below removes these PNGs once you're done.

**When to customize the script:**
- **Login trigger text is different.** Adjust `LOGIN_BUTTON_REGEX` if the app's button doesn't match `sign in | log in | login | continue | authenticate`.
- **Auto-redirect apps (current scaffold).** If the app calls `sdk.initialize()` in a top-level `useEffect` and there's no login button, leave the click block in place — `isVisible` times out in 2s and the script continues.
- **Interaction-driven failure.** If the bug only reproduces after a specific UI action (*"fails when I click Approve on a task"*), add `await page.click(...)` / `await page.fill(...)` steps **after** Phase 2 and **before** the final 5s settle.

**Clean up (mandatory)** after Step 0d classification:

```bash
rm ~/.uipath-skills/playwright/reproduce.mjs ~/.uipath-skills/playwright/reproduce-FAIL-*.png 2>/dev/null
```

Do not leave the `.mjs` file in the user's workspace.

### 0d — Classify the failure

Jump directly to the matching section; do not work through Steps 1–3 first unless no row matches.

| Observation | Failing layer | Go to |
|---|---|---|
| URL never leaves `localhost` | SDK init / config | Step 1 + Step 2 |
| UiPath page shows `redirect_uri_mismatch` | Redirect URI | *redirect_uri_mismatch / Login Loop* |
| `?error=invalid_scope` | OAuth scopes | *`invalid_scope` Error in Auth URL* |
| `?code=...` plus PKCE/callback console error | Callback processing | *`sdk.isAuthenticated()` Returns `false` After Callback* |
| App stuck on "Loading..." | Callback never completes | *App Shows "Loading..." / Init Hangs* |
| First API call returns **401** | Token / scope | *API Calls Fail with 401 After Login* |
| API returns **403** | Folder key or missing admin privileges | Check `UIPATH_FOLDER_KEY`; re-check scopes |
| API returns **400** with OData error | Query shape | Verify OData fields/filter syntax against the relevant `references/sdk/` reference |
| API returns **404** | Endpoint, folder, or resource id | Verify base URL, folder, resource id |
| Network/CORS console error | Wrong base URL | *API Calls Fail with CORS Error* |
| Deployed URL returns `404` | Vite base path / routing | *`404` After Deploy / App Not Found* |

If no row matches or evidence is inconclusive, continue to Step 1.

## Step 1: Gather Project Context

1. **SDK config:** `new UiPath()` reads runtime `<meta name="uipath:*">` tags. Local tags come from committed root `uipath.json`, the single source for `clientId`, `scope`, `orgName`, `tenantName`, `baseUrl`, and `redirectUri`. Edit that file; register matching URI/scope changes with `uip admin external-apps update`.
2. **SDK services:** grep `**/*.ts` and `**/*.tsx` for `new Assets(`, `new Entities(`, `new Buckets(`, `new Processes(`, `new Tasks(`, `new Queues(`, `new MaestroProcesses(`, `new Cases(`, `new ConversationalAgent(`.
3. **App URL:** inspect `vite.config.ts` and `package.json` scripts for custom port; default is `http://localhost:5173`.

## Step 2: Proactive Validation

### 2a — Scope mismatch

Map discovered services to required scopes using [oauth-scopes.md](oauth-scopes.md), compare with `uipath.json`'s `scope`, and fix missing scopes immediately:

1. Add missing scopes to `scope`.
2. Read current scopes because `update` replaces them:
   ```bash
   uip admin external-apps get <clientId> --output json
   ```
3. Pass the full existing-plus-new union to `--user-scope` via `uip admin external-apps update`; see [Add scopes to an existing app](oauth-client-setup.md#add-scopes-to-an-existing-app). Use [manual steps](oauth-client-setup.md#add-scopes-to-an-existing-app-1) only when CLI execution fails (not authenticated / `403`). Never ask for portal clicks.

### 2b — Base URL

`baseUrl` must use the API subdomain, not the portal:

| Environment | Correct | Wrong |
|---|---|---|
| cloud | `https://api.uipath.com` | `https://cloud.uipath.com` |
| Other UiPath-hosted portal | `https://<PREFIX>.api.uipath.com` | `https://<PREFIX>.uipath.com` |

Set `baseUrl` in `uipath.json`, then restart the dev server so the plugin re-injects `uipath:base-url`.

### 2c — Redirect URI

The SDK reads the redirect URI from the `uipath:redirect-uri` meta tag — locally the `redirectUri` field in `uipath.json`. That value **must** match both the URL the app actually runs at and a redirect URI registered on the External Application:
- Vite default: `http://localhost:5173` (and `http://localhost:5173/` — register both)
- CRA default: `http://localhost:3000` (and `http://localhost:3000/`)
- Custom port: check `vite.config.ts` for `server.port`, and set `redirectUri` in `uipath.json` to match

For `redirect_uri_mismatch`, identify the actual browser URL and use [Add redirect URIs to an existing app](oauth-client-setup.md#add-redirect-uris-to-an-existing-app). Since `update` replaces the list, first run:

```bash
uip admin external-apps get <clientId> --output json
```

Then pass existing URIs, the failing URL, and its trailing-slash variant to `--redirect-uri`; never ask for portal clicks.

## Step 3: Clear Browser State

If Step 0 shows suspicious callback state (e.g. `?code=` remains or `completeOAuth` errors), clear before retesting.

**Option A — run this clear-state script:**

```js
import { chromium } from 'playwright';
import { homedir } from 'os';
import { join } from 'path';
const APP_URL = 'http://localhost:5173';
const USER_DATA_DIR = join(homedir(), '.uipath-playwright-profile');
(async () => {
  const context = await chromium.launchPersistentContext(USER_DATA_DIR, { headless: true, channel: 'chrome' });
  const page = await context.newPage();
  await page.goto(APP_URL);
  await page.evaluate(() => {
    localStorage.clear();
    sessionStorage.clear();
    document.cookie.split(';').forEach((c) => { document.cookie = c.replace(/^ +/, '').replace(/=.*/, '=;expires=' + new Date().toUTCString() + ';path=/'); });
  });
  await context.close();
  console.log('cleared');
})();
```

Write it to `~/.uipath-skills/playwright/clear-state.mjs` beside the reproduction script and run:

```bash
cd ~/.uipath-skills/playwright && node ./clear-state.mjs
```

Then immediately run:

```bash
rm ~/.uipath-skills/playwright/clear-state.mjs 2>/dev/null
```

**Option B — tell the user:** Open DevTools (F12) → Application → Storage → Clear site data, or use an Incognito/Private window.

## Common Issues and Fixes

### `redirect_uri_mismatch` / Login Loop

**Cause:** SDK URI (`uipath:redirect-uri`, locally `redirectUri`) is not registered or differs from the served URL. Fix with CLI, never `open <portal URL>` or portal instructions:

1. Identify the login-trigger URL; Step 0c's `finalUrl` usually shows it.
2. Read current URIs because `update` replaces them:
   ```bash
   uip admin external-apps get <clientId> --output json
   ```
3. Update with existing + the failing URL + its trailing-slash variant:
   ```bash
   uip admin external-apps update <clientId> \
     --redirect-uri "<existing_uris>,http://localhost:5173,http://localhost:5173/" \
     --output json
   ```
4. Verify with `uip admin external-apps get <clientId> --output json`, clear state (Step 3), rerun Step 0c, and confirm `uipath.json`'s `redirectUri` matches the registered and served URL.

Use [manual steps](oauth-client-setup.md#add-redirect-uris-to-an-existing-app-1) only when CLI execution fails (not authenticated / `403`). Production URIs are automatically registered by `uip codedapp deploy` or solution deploy; if missing, use the same CLI update.

### `invalid_scope` Error in Auth URL

**Cause:** The External Application doesn't have the requested scopes enabled.

> **You fix this yourself with the CLI.** Do not tell the user *"the External App needs the scope added in UiPath Cloud"* and stop there. Do not run `open <portal URL>`. Do not present a bullet list of admin-portal clicks. `uip admin external-apps update --user-scope` registers the scopes directly.

**Fix (autonomous) — execute these steps yourself without deferring to the user:**
1. Read [oauth-scopes.md](oauth-scopes.md) and determine every scope the SDK services in use require.
2. Update the `scope` field in `uipath.json` to list all required scopes (space-separated).
3. Read the current scopes (`update` replaces, not merges):
   ```bash
   uip admin external-apps get <clientId> --output json
   ```
4. Update with the full union (existing + new), comma-separated:
   ```bash
   uip admin external-apps update <clientId> \
     --user-scope "<existing_scopes>,OR.Tasks.Read" \
     --output json
   ```
   > Scope names are flat and comma-separated — no portal resource grouping. Pick names from [oauth-scopes.md](oauth-scopes.md); `uip admin scopes list --output json` lists valid names.
5. Verify with `uip admin external-apps get <clientId> --output json`. Clear browser state (Step 3) and re-test.

Fall back to the [manual steps](oauth-client-setup.md#add-scopes-to-an-existing-app-1) only if the CLI can't run (not authenticated / `403`).

### API Calls Fail with 401 After Login

Cause 1 is wrong API scopes: add the missing scope to `uipath.json` using [oauth-scopes.md](oauth-scopes.md), [add it to the External App](oauth-client-setup.md#add-scopes-to-an-existing-app) with `uip admin external-apps update`, clear browser storage (Step 3), and re-authenticate. Cause 2 is an expired token: clear browser storage and re-authenticate.

### API Calls Fail with CORS Error

The app is calling `cloud.uipath.com`, whose portal domain disallows browser CORS. Set `baseUrl` to `https://api.uipath.com` in `uipath.json`, restart the dev server, and let the plugin re-inject `uipath:base-url`.

### `sdk.isAuthenticated()` Returns `false` After Callback

The app must call `sdk.completeOAuth()` before checking authentication; do not custom-parse and reinitialize:

```typescript
const params = new URLSearchParams(window.location.search);
if (params.has('code')) {
  // Don't do this — use SDK methods instead
  await sdk.initialize();
}
```

Use:

```typescript
if (sdk.isInOAuthCallback()) {
  const completed = await sdk.completeOAuth();
  if (!completed || !sdk.isAuthenticated()) {
    throw new Error('Sign-in did not complete');
  }
}
await sdk.initialize();
// Now safe to use SDK services
```

This matches [web-app-template.md](../assets/templates/web-app-template.md#srchooksuseauthtsx); `initialize()` is a no-op when authenticated and otherwise redirects.

### Sign-in Screen on Every Visit / Redirect Loop

If a sign-in screen appears every visit, call `sdk.initialize()` on load when unauthenticated; tokens are in tab `sessionStorage`, and a new tab starts unauthenticated. If the browser loops between app and UiPath, do not call `initialize()` after failed `completeOAuth()`. On any failed callback, including a return with `?error=` such as `invalid_scope` or `access_denied` (the SDK ignores it): show the error and permit retry only by user click; first strip `?code=` and call `sdk.logout()` to remove stale PKCE state, then fix the underlying error, usually [redirect_uri_mismatch](#redirect_uri_mismatch--login-loop).

### App Shows "Loading..." / Init Hangs

**Cause:** `sdk.initialize()` redirects the browser — if the redirect doesn't return to the app, the OAuth flow never completes.

**Check:**
1. Does the `redirectUri` in `uipath.json` (injected as the `uipath:redirect-uri` meta tag, e.g. `http://localhost:5173`) match the URL the app runs at **and** a redirect URI registered on the External Application? If not, fix `uipath.json` and/or [add the redirect URI to the External App](oauth-client-setup.md#add-redirect-uris-to-an-existing-app) via `uip admin external-apps update` (include both with and without trailing slash).
2. Is the dev server running on the expected port (default: 5173)?
3. Clear browser storage and retry.

### `npm install` fails with 401 Unauthorized from `npm.pkg.github.com`

If `.npmrc` maps `@uipath` to GitHub Packages, install public packages with an explicit registry override:

```bash
npm install @uipath/uipath-typescript --@uipath:registry=https://registry.npmjs.org
npm install @uipath/coded-action-app --@uipath:registry=https://registry.npmjs.org
npm install
```

The flag overrides the scoped registry only for that install and does not modify `.npmrc`.

### Action App: Form Data Not Loading

`codedActionAppService.getTask()` failed silently. Add handling/logging:

```typescript
codedActionAppService.getTask()
  .then((task) => {
    console.log('Task loaded:', task);
    if (task.data) setFormData(task.data as FormData);
  })
  .catch((err) => console.error('getTask failed:', err));
```

Check the browser console. Common causes are missing `@uipath/coded-action-app` or opening outside Action Center, which the service requires.

### `404` After Deploy / App Not Found

**Cause:** Vite `base` is set to a routing name or sub-path instead of `'./'`, or the client-side router basename is hardcoded instead of using `getAppBase()`.

**Fix:** Check both:

1. `vite.config.ts` must have `base: './'` (not `'/<routing-name>/'` — the platform handles URL routing via its Cloudflare Worker).
2. If the app uses a client-side router (React Router, Vue Router), the basename must use `getAppBase()` from `@uipath/uipath-typescript` — not a hardcoded path. `getAppBase()` reads the `uipath:app-base` meta tag injected by the platform at runtime and falls back to `'/'` locally.

After fixing, rebuild (`npm run build`) and re-deploy (`uip codedapp deploy`). If 404 persists, check that `deploy` returned a valid `appUrl` in `.uipath/app.config.json`.

### `publish` / `deploy` Fails Under a Client-Credentials Login

These are CLI session scopes, distinct from runtime `uipath.json` scopes (see [`invalid_scope` Error in Auth URL](#invalid_scope-error-in-auth-url)). Re-login with both `OR.Default` and `Apps.Read Apps.Write`:

```bash
uip login --client-id env.UIPATH_CLIENT_ID --client-secret env.UIPATH_CLIENT_SECRET \
  --organization <org> --tenant <tenant> \
  --scope "OR.Default Apps.Read Apps.Write"
```

| Symptom | Cause |
|---|---|
| Package upload succeeds, then `publish`'s "Registering coded app" step fails with `401` | Session scope is missing `Apps.Read Apps.Write` — registration hits the Apps service, not Orchestrator |
| `uip or folders list` returns zero rows with `Result: Success`, and `--folder-path` says a correct path is not found | Missing `OR.Default`; run `uip or users current --output json` to see which case it is. A `404 User not found`, or `403` without `OR.Users`, means the token runs as the tenant shared service account and lists its folders (on `uip` 1.207.x and older without `OR.Default`; any version for an `OR.Default` app that is not an Orchestrator user); a folder role does not help, and from `uip` 1.208.0 a token without `OR.Default` lists every folder its scopes reach. If it returns the app's own user: it has no folder role, so an `OR.Default` app's list is genuinely empty; assign a folder role. `--folder-path` still needs `OR.Default` for a Personal Workspace. Granular scopes (`OR.Folders`/`OR.Execution`/`OR.Administration`) authenticate and publish, but cannot resolve a Personal Workspace without `OR.Default`; the error names the scope. A shared-folder path needs only `Folders.View` (`OR.Folders`/`OR.Folders.Read`), and `--folder-key` needs neither |
| `uip login` fails with `invalid_scope` | Names must exactly match External Application grants, not hierarchically: `OR.Folders` is rejected against `OR.Folders.Read`. `OR.Default` is auto-granted; the app needs only `Apps.Read` + `Apps.Write` |

## External Application Setup

For creating or updating an External Application, including redirect URIs or scopes, use `uip admin external-apps` CLI; see [oauth-client-setup.md](oauth-client-setup.md):

- [Create an External Application](oauth-client-setup.md#create-an-external-application)
- [Add redirect URIs to an existing app](oauth-client-setup.md#add-redirect-uris-to-an-existing-app)
- [Add scopes to an existing app](oauth-client-setup.md#add-scopes-to-an-existing-app)
- Manual portal fallback for each operation when CLI cannot run

Constants: dev URIs are `http://localhost:5173` and `http://localhost:5173/` (register both); action-app URI is `https://cloud.uipath.com/<orgName>/<tenantName>/actions_`; production web-app URIs are registered automatically by `uip codedapp deploy`, so do not add them manually.
