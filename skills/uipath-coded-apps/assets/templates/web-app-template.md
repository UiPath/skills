# Web App File Templates

Ready-to-use boilerplate for a new UiPath Coded Web App (Vite + React + TypeScript + Tailwind) using the `@uipath/uipath-typescript` SDK. Replace `{{PLACEHOLDER}}` values with the values settled in the workflow at [../../references/create-web-app.md](../../references/create-web-app.md).

**Both Q6 paths share the same Tailwind toolchain and SDK initialization pattern.** The SDK is instantiated with `new UiPath()` (no config) — `clientId`, `scope`, `orgName`, `tenantName`, `baseUrl`, and `redirectUri` are read at runtime from `<meta name="uipath:*">` tags. During local dev the `@uipath/coded-apps-dev` Vite plugin injects those tags from `uipath.json` (committed); the UiPath platform injects them in production.

Files are grouped below by path. When a file differs between the two paths, its variants appear as `Q6 = no (bare Tailwind)` / `Q6 = yes (apollo-wind)` subsections; a single block means the file is shared verbatim. The only real divergence is the component layer: Q6 = yes adds `@uipath/apollo-wind` components, Apollo design tokens, and a light/dark theme toggle; Q6 = no leaves bare Tailwind so you bring your own component library.

The substitution table in [Step 5.1](../../references/create-web-app.md#51--write-project-files-from-templates) says which subsection to use per path.

---

<!--skill-flavor:host-base-files:start-->
<!--skill-flavor:host-base-files:end-->
## `vite.config.ts`

Shared by both paths. `base: './'` is **always required** — the platform handles URL routing; the app must use relative asset paths. The `uipathCodedApps()` plugin reads `uipath.json` and injects `<meta name="uipath:*">` tags during local dev, so `new UiPath()` (no config) sees the same values in dev that the platform injects in production.

```typescript
import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import { uipathCodedApps } from '@uipath/coded-apps-dev/vite'

export default defineConfig({
  base: './',
  plugins: [
    react(),
    uipathCodedApps(),
  ],
  optimizeDeps: {
    include: ['@uipath/uipath-typescript'],
  },
})
```

Do not add `server.proxy` — it interferes with the OAuth callback and asset resolution.

---

## `uipath.json`

Shared by both paths. Project-root config consumed by the `uip codedapp` CLI for deployment and by the `uipathCodedApps()` Vite plugin for local-dev meta-tag injection. **Single source of truth for the SDK config** — no `.env`, and the plugin does not read `.uipath/`. For an app that calls no UiPath service, `clientId` and `scope` stay blank.

```json
{
  "clientId": "{{CLIENT_ID}}",
  "scope": "{{SCOPES}}",
  "orgName": "{{ORG_NAME}}",
  "tenantName": "{{TENANT_NAME}}",
  "baseUrl": "{{BASE_URL}}",
  "redirectUri": "http://localhost:5173"
}
```

The SDK reads `redirectUri` from the `uipath:redirect-uri` meta tag. Locally the plugin injects that tag from the `redirectUri` field above (the Vite dev URL). In production the platform injects every `<meta name="uipath:*">` tag itself, so these committed values only drive local dev. To change any value, edit this file. To set the redirect URI in code instead, pass it to the constructor — `new UiPath({ redirectUri: window.location.origin + window.location.pathname })` — which takes precedence over the meta tag; the templates omit it and rely on the tag.

---

## `src/hooks/useAuth.tsx`

Shared by both paths. `AuthProvider` + `useAuth` hook. Signs in automatically on load — a user already signed in to UiPath lands in the app with no click. On return from the redirect it completes the PKCE callback; if that fails it surfaces the error and never re-redirects (prevents a login loop). Exposes `login()` (for retry / sign back in after sign-out) and `logout()`, and tracks auth state. `sdk.logout()` signs out of the app only — the UiPath session stays active — so `logout()` also sets a per-tab flag that skips automatic sign-in until the user clicks Sign in; without it a reload signs the user straight back in. After the callback the SDK restores the address the user opened (query and hash included), so only the OAuth params are stripped, never the whole query. The SDK is instantiated with `new UiPath()` (no config) — it reads `clientId`, `scope`, `orgName`, `tenantName`, `baseUrl`, and `redirectUri` at runtime from the `<meta name="uipath:*">` tags injected by `@uipath/coded-apps-dev` (in dev) or by the platform (in production). No substitutions in this file.

Create the `src/hooks/` directory if it does not exist before writing.

```tsx
import React, { useState, useEffect, useRef, createContext, useContext } from 'react';
import type { ReactNode } from 'react';
import { UiPath } from '@uipath/uipath-typescript/core';

interface AuthContextType {
  isAuthenticated: boolean;
  isLoading: boolean;
  sdk: UiPath;
  login: () => Promise<void>;
  logout: () => void;
  error: string | null;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

// sdk.logout() ends the app's session only — UiPath stays signed in, so
// sign-in on the next load would complete without a prompt. This per-tab flag
// keeps the user signed out until they click Sign in.
const SIGNED_OUT_KEY = 'uipath:signed-out';

const isSignedOut = () => {
  try {
    return sessionStorage.getItem(SIGNED_OUT_KEY) === '1';
  } catch {
    return false;
  }
};

const setSignedOut = (signedOut: boolean) => {
  try {
    if (signedOut) sessionStorage.setItem(SIGNED_OUT_KEY, '1');
    else sessionStorage.removeItem(SIGNED_OUT_KEY);
  } catch {
    // Storage blocked — sign-out then lasts only until the next reload.
  }
};

// Remove only the OAuth params. completeOAuth() has already restored the
// address the user opened — replacing it with the bare pathname would drop
// the query and hash of a deep link.
const stripOAuthParams = () => {
  const url = new URL(window.location.href);
  for (const name of ['code', 'state', 'error', 'error_description', 'error_uri']) {
    url.searchParams.delete(name);
  }
  window.history.replaceState({}, document.title, url.toString());
};

export const AuthProvider: React.FC<{ children: ReactNode }> = ({ children }) => {
  const [isAuthenticated, setIsAuthenticated] = useState(false);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  // `new UiPath()` reads clientId/orgName/tenantName/baseUrl/scope/redirectUri
  // from <meta name="uipath:*"> tags. The uipathCodedApps() Vite plugin
  // injects them locally from uipath.json; the platform injects them in prod.
  const [sdk] = useState<UiPath>(() => new UiPath());
  const didInit = useRef(false);

  // Returns at once when a token is already stored; otherwise redirects to
  // UiPath, which comes straight back without a prompt when the user is
  // already signed in there. While the browser is leaving, stay on the
  // loading screen instead of flashing the signed-out screen.
  const signIn = async () => {
    await sdk.initialize();
    if (sdk.isAuthenticated()) {
      setIsAuthenticated(true);
      setIsLoading(false);
    }
  };

  useEffect(() => {
    // Guard against React Strict Mode's double-invocation in dev.
    // OAuth authorization codes are single-use — calling completeOAuth()
    // twice would fail the second time with "Authentication failed".
    if (didInit.current) return;
    didInit.current = true;

    const initializeAuth = async () => {
      try {
        // UiPath redirects back with ?error= (e.g. invalid_scope,
        // access_denied) instead of ?code= when it refuses the sign-in. The
        // SDK only looks for code, so auto sign-in would redirect again and
        // loop — surface it instead.
        const params = new URLSearchParams(window.location.search);
        const oauthError = params.get('error');
        if (oauthError) {
          stripOAuthParams();
          throw new Error(params.get('error_description') || oauthError);
        }
        if (sdk.isInOAuthCallback()) {
          let completed = false;
          try {
            completed = await sdk.completeOAuth();
          } finally {
            // Strip OAuth params even when the exchange fails — a leftover
            // single-use code makes every refresh or retry reuse it and fail.
            stripOAuthParams();
          }
          // A failed callback must surface, not re-redirect — redirecting
          // again on failure loops the browser between the app and UiPath.
          if (!completed || !sdk.isAuthenticated()) {
            throw new Error('Sign-in did not complete');
          }
        } else if (isSignedOut()) {
          // The user signed out in this tab — wait for a Sign in click.
          setIsLoading(false);
          return;
        }
        await signIn();
      } catch (err) {
        console.error('Authentication failed:', err);
        // Drop the half-finished sign-in (stale PKCE state survives a failed
        // exchange) so the retry button starts a fresh flow.
        sdk.logout();
        setError(err instanceof Error ? err.message : 'Authentication failed');
        setIsLoading(false);
      }
    };
    initializeAuth();
  }, [sdk]);

  const login = async () => {
    setSignedOut(false);
    setIsLoading(true);
    setError(null);
    try {
      await signIn();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Login failed');
      setIsLoading(false);
    }
  };

  const logout = () => {
    sdk.logout();
    setSignedOut(true);
    setIsAuthenticated(false);
    setError(null);
  };

  return (
    <AuthContext.Provider value={{ isAuthenticated, isLoading, sdk, login, logout, error }}>
      {children}
    </AuthContext.Provider>
  );
};

export const useAuth = () => {
  const context = useContext(AuthContext);
  if (context === undefined) {
    throw new Error('useAuth must be used within an AuthProvider');
  }
  return context;
};
```

**Key SDK methods** (used inside `useAuth.tsx` — do not call these directly in app code):

| Method | Purpose |
|--------|---------|
| `sdk.isInOAuthCallback()` | Returns true if URL has OAuth `code` param |
| `sdk.completeOAuth()` | Exchanges the code for tokens |
| `sdk.isInitialized()` | Returns true once SDK initialization has completed — use to gate `completeOAuth()` and service calls inside `useEffect` |
| `sdk.isAuthenticated()` | Returns true if a valid, unexpired access token exists. False for an expired token even when its refresh token can renew it — `sdk.initialize()` does the renewal |
| `sdk.initialize()` | Returns at once if a token is stored (renewing an expired one with its refresh token); otherwise starts the PKCE OAuth redirect (silent when the user already has a UiPath session). Called on load — never call it again after a failed callback |
| `sdk.getToken()` | Returns the current access token |
| `sdk.updateToken(tokenInfo)` | Inject or refresh the access token externally — used for silent-refresh flows |
| `sdk.logout()` | Signs out of the app only: clears this tab's tokens, UiPath session stays active, so the next `initialize()` signs in without a prompt. Template's `logout()` adds the per-tab signed-out flag for that reason |

---

## `postcss.config.js`

### Q6 = no (bare Tailwind)

```js
export default {
  plugins: {
    '@tailwindcss/postcss': {},
    autoprefixer: {},
  },
}
```

### Q6 = yes (apollo-wind)

Apollo-wind ships its own PostCSS config — re-export it directly so the app stays in lockstep with the design system.

```js
import apolloWindPostcss from '@uipath/apollo-wind/postcss'

export default apolloWindPostcss
```

> **Why no `tailwind.config.js`?** On both paths, all Tailwind configuration (theme tokens, `@source` paths, dark-mode trigger) lives directly in `src/index.css`.

---

## `src/index.css`

Overwrite the file Vite generated.

### Q6 = no (bare Tailwind)

A single `@import` pulls in Tailwind's base, components, and utilities. Customize theme tokens (colors, fonts, spacing) inline via `@theme { … }` per the Tailwind docs.

```css
@import "tailwindcss";
```

### Q6 = yes (apollo-wind)

Imports apollo-wind's Tailwind source (base + utilities + Apollo tokens + `.dark` overrides), then tells Tailwind where to scan for utility classes. Apollo-wind components live under `node_modules/@uipath/apollo-wind/dist` and Tailwind skips `node_modules` by default — the `@source` directive opts that path back in so the components' utility classes (e.g. the Dialog's `p-6 gap-4`) actually get generated.

```css
/* Tailwind base + utilities, Apollo design tokens, light/dark overrides. */
@import '@uipath/apollo-wind/tailwind.css';

/* Tailwind skips node_modules — opt apollo-wind back in so its components'
   utility classes are emitted. The second line scans this app's own files. */
@source '../node_modules/@uipath/apollo-wind/dist';
@source './';
```

---

## `src/App.tsx`

Wraps app content in `<AuthProvider>`. The app signs in automatically on load — a user already signed in to UiPath never sees a sign-in screen; the signed-out card appears only after `Sign out` or a failed sign-in. Overwrite the file Vite generated. No substitutions. For an app that calls no UiPath service, leave out `AuthProvider`, the `useAuth` import, the sign-in screen and the Sign out button, and render the content directly.

### Q6 = no (bare Tailwind)

Bare HTML + Tailwind utility classes — bring your own component library to replace the buttons/cards as needed.

```tsx
import { AuthProvider, useAuth } from './hooks/useAuth';

function AppContent() {
  const { isAuthenticated, isLoading, error, login, logout } = useAuth();

  if (isLoading) return <div className="p-8">Loading...</div>;

  // Reached only after sign-out or a failed sign-in — on load the app signs in
  // automatically. The button is a manual retry, never an automatic one.
  if (!isAuthenticated) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-gray-50">
        <div className="max-w-sm w-full bg-white rounded-lg shadow p-8 text-center">
          <h1 className="text-2xl font-semibold mb-2">
            {error ? 'Sign-in failed' : 'Signed out'}
          </h1>
          <p className={`mb-6 ${error ? 'text-red-600' : 'text-gray-600'}`}>
            {error ?? 'Sign in with your UiPath account to continue.'}
          </p>
          <button
            onClick={login}
            className="w-full py-2 px-4 bg-blue-600 text-white rounded hover:bg-blue-700"
          >
            Sign in with UiPath
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen">
      <header className="flex justify-end items-center p-4 border-b">
        <button
          onClick={logout}
          className="text-sm text-gray-600 hover:text-gray-900"
        >
          Sign out
        </button>
      </header>
      <main className="p-8">Your app content here</main>
    </div>
  );
}

function App() {
  return (
    <AuthProvider>
      <AppContent />
    </AuthProvider>
  );
}

export default App;
```

### Q6 = yes (apollo-wind)

Signs in automatically on load (spinner meanwhile). Renders an apollo-wind sign-in card only after sign-out or a failed sign-in, otherwise a minimal authenticated shell with a `<ThemeToggle>` + `Sign out` in the header.

```tsx
import { LayoutDashboard, LogOut, ShieldCheck } from 'lucide-react'
import { Alert, AlertDescription } from '@uipath/apollo-wind/components/ui/alert'
import { Button } from '@uipath/apollo-wind/components/ui/button'
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '@uipath/apollo-wind/components/ui/card'
import { Spinner } from '@uipath/apollo-wind/components/ui/spinner'
import { Toaster } from '@uipath/apollo-wind/components/ui/sonner'
import { AuthProvider, useAuth } from './hooks/useAuth'
import { ThemeToggle } from './components/Theme'

function AppContent() {
  const { isAuthenticated, isLoading, login, logout, error } = useAuth()

  if (isLoading) {
    return (
      <div className="flex h-screen items-center justify-center">
        <Spinner label="Signing in…" showLabel />
      </div>
    )
  }

  if (!isAuthenticated) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-background p-4">
        <Card className="w-full max-w-sm">
          <CardHeader className="items-center text-center">
            <div className="mb-2 flex h-12 w-12 items-center justify-center rounded-full bg-primary/10 text-primary">
              <ShieldCheck className="h-6 w-6" />
            </div>
            <CardTitle>{error ? 'Sign-in failed' : 'Signed out'}</CardTitle>
            <CardDescription>
              Sign in with your UiPath account to continue.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            {error && (
              <Alert variant="destructive">
                <AlertDescription>{error}</AlertDescription>
              </Alert>
            )}
            <Button onClick={login} className="w-full">
              Sign in with UiPath
            </Button>
          </CardContent>
        </Card>
      </div>
    )
  }

  return (
    <div className="flex h-screen flex-col overflow-hidden bg-background text-foreground">
      <header className="flex items-center justify-between gap-4 border-b px-4 py-3 sm:px-6">
        <div className="flex min-w-0 items-center gap-2">
          <LayoutDashboard className="h-5 w-5 shrink-0 text-primary" />
          <h1 className="truncate text-base font-semibold">My App</h1>
        </div>
        <div className="flex items-center gap-2">
          <ThemeToggle />
          <Button variant="ghost" size="sm" onClick={logout}>
            <LogOut className="h-4 w-4" />
            <span className="hidden sm:inline">Sign out</span>
          </Button>
        </div>
      </header>
      <main className="min-h-0 flex-1 p-6">Your app content here</main>
      <Toaster />
    </div>
  )
}

export default function App() {
  return (
    <AuthProvider>
      <AppContent />
    </AuthProvider>
  )
}
```

---

## `src/components/Theme.tsx` (Q6 = yes only)

Wraps the app in `next-themes` and exposes a tiny Sun/Moon `<ThemeToggle>` button. `attribute="class"` toggles the `.dark` class on `<html>` so apollo-wind's built-in dark tokens take over. `BodyThemeClass` mirrors the resolved theme onto `<body>` as `light` or `dark` — `@uipath/ui-widgets-*` stylesheets read the class there; with it on `<html>` only, widgets (and, with some widget versions, the whole app) lose Apollo colors. Never remove it, and keep `useLayoutEffect` — `useEffect` runs after paint and flashes unthemed widgets on load. Place this file at `src/components/Theme.tsx`; create the directory if it does not exist.

```tsx
import { Moon, Sun } from 'lucide-react'
import { ThemeProvider, useTheme } from 'next-themes'
import { useLayoutEffect, type ReactNode } from 'react'
import { Button } from '@uipath/apollo-wind/components/ui/button'

/** Mirrors the resolved theme onto <body> — @uipath/ui-widgets-* stylesheets read `light` / `dark` there, not on <html>. */
function BodyThemeClass() {
  const { resolvedTheme } = useTheme()
  // Layout effect: runs before first paint, so widgets never render a frame without the class.
  useLayoutEffect(() => {
    if (!resolvedTheme) return
    document.body.classList.remove('light', 'dark')
    document.body.classList.add(resolvedTheme)
  }, [resolvedTheme])
  return null
}

/** Wraps the app in next-themes with a `.dark` class on <html>. */
export function AppThemeProvider({ children }: { children: ReactNode }) {
  return (
    <ThemeProvider attribute="class" defaultTheme="system" enableSystem disableTransitionOnChange>
      <BodyThemeClass />
      {children}
    </ThemeProvider>
  )
}

/** Sun/Moon button — cycles light ↔ dark. */
export function ThemeToggle() {
  const { resolvedTheme, setTheme } = useTheme()
  const next = resolvedTheme === 'dark' ? 'light' : 'dark'
  return (
    <Button
      variant="ghost"
      size="icon"
      onClick={() => setTheme(next)}
      aria-label={`Switch to ${next} mode`}
      title={`Switch to ${next} mode`}
    >
      <Sun className="h-4 w-4 dark:hidden" />
      <Moon className="hidden h-4 w-4 dark:block" />
    </Button>
  )
}
```

---

## `src/main.tsx` (Q6 = yes only)

Wrap `<App>` in `<AppThemeProvider>` so the theme is available before any apollo-wind component mounts. Overwrite Vite's default `main.tsx`. (The Q6 = no path keeps the scaffold's `main.tsx`, which must import `./index.css`.)

```tsx
import { createRoot } from 'react-dom/client'
import './index.css'
import App from './App.tsx'
import { AppThemeProvider } from './components/Theme'

createRoot(document.getElementById('root')!).render(
  <AppThemeProvider>
    <App />
  </AppThemeProvider>,
)
```

> The yes path intentionally does not import `StrictMode`. The OAuth `code` is single-use; the `didInit` guard in `useAuth` already prevents the double-invoke, so adding `StrictMode` provides no extra safety here. If you need StrictMode for other reasons, leave the guard in place.

---

## Common apollo-wind imports (Q6 = yes only)

Reach for these primitives instead of styling raw HTML. Each import is a single subpath under `@uipath/apollo-wind/components/ui/<name>`:

| Need | Component | Import path |
|------|-----------|-------------|
| Action buttons | `Button` | `@uipath/apollo-wind/components/ui/button` |
| Containers | `Card`, `CardHeader`, `CardContent`, `CardTitle`, `CardDescription`, `CardFooter` | `@uipath/apollo-wind/components/ui/card` |
| Modals | `Dialog`, `DialogContent`, `DialogHeader`, `DialogTitle`, `DialogDescription`, `DialogFooter` | `@uipath/apollo-wind/components/ui/dialog` |
| Side panels | `Sheet`, `SheetContent`, `SheetHeader`, `SheetTitle` | `@uipath/apollo-wind/components/ui/sheet` |
| Inline status | `Alert`, `AlertDescription`, `AlertTitle` | `@uipath/apollo-wind/components/ui/alert` |
| Toasts | `Toaster` + `toast()` | `@uipath/apollo-wind/components/ui/sonner` |
| Tags / chips | `Badge` | `@uipath/apollo-wind/components/ui/badge` |
| Loading | `Spinner`, `Skeleton` | `@uipath/apollo-wind/components/ui/spinner`, `…/skeleton` |
| Tabs | `Tabs`, `TabsList`, `TabsTrigger`, `TabsContent` | `@uipath/apollo-wind/components/ui/tabs` |
| Forms | `Input`, `Textarea`, `Checkbox`, `Select`, `Label` | `@uipath/apollo-wind/components/ui/<name>` |
| Empty states | `EmptyState` | `@uipath/apollo-wind/components/ui/empty-state` |
| Pickers | `Popover` + `Command` primitives | `@uipath/apollo-wind/components/ui/popover`, `…/command` |

> **Combobox caveat.** Apollo-wind ships a `Combobox` wrapper, but its `CommandItem` is keyed by `value={item.value}` (the id). cmdk filters by `value`, so typing a label finds nothing. When you need name-based search, compose `Popover` + `Command` directly and set `value={item.label}` on each `CommandItem`.

### Semantic Apollo design tokens

Use the semantic CSS variables, not raw colors — they automatically flip in `.dark` mode. Common ones (Tailwind reads them via `bg-background`, `text-foreground`, etc.):

- `--color-background` / `--color-foreground` — page surface + text
- `--color-card` / `--color-card-foreground` — cards/panels
- `--color-primary` / `--color-primary-foreground` — primary actions
- `--color-muted` / `--color-muted-foreground` — secondary text/surfaces
- `--color-border` — dividers (use `var(--color-border)` directly when the token is needed inside non-Tailwind CSS, e.g. AG Grid theming)
- `--color-destructive` / `--color-destructive-foreground` — errors

Avoid `hsl(var(--border))`-style references — apollo-core defines `--border` as a CSS shorthand (`1px solid #...`), not a bare color, so wrapping it in `hsl()` produces invalid CSS. Use `var(--color-border)` instead.

---

## Optional: Router base path (both paths)

Only add this if the app uses a client-side router. Set the basename/base to `getAppBase()` — it reads the `uipath:app-base` meta tag injected by the platform at runtime and falls back to `'/'` locally, so it is safe to use unconditionally.

**React Router (v5 / `BrowserRouter`):**
```tsx
import { getAppBase } from '@uipath/uipath-typescript';
import { BrowserRouter } from 'react-router-dom';

function App() {
  return (
    <BrowserRouter basename={getAppBase()}>
      {/* your routes */}
    </BrowserRouter>
  );
}
```

**React Router v6 (`createBrowserRouter`):**
```tsx
import { getAppBase } from '@uipath/uipath-typescript';
import { createBrowserRouter, RouterProvider } from 'react-router-dom';

const router = createBrowserRouter(routes, { basename: getAppBase() });

function App() {
  return <RouterProvider router={router} />;
}
```

**Vue Router:**
```typescript
import { getAppBase } from '@uipath/uipath-typescript';
import { createRouter, createWebHistory } from 'vue-router';

const router = createRouter({
  history: createWebHistory(getAppBase()),
  routes,
});
```
