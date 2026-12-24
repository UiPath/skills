# Preview a Coded Web App with Sample Data

A web app that calls UiPath services shows nothing locally until it can sign in and its data is in the tenant. Sample-data mode lets the user see every screen before that: the app skips sign-in and reads rows written into the project, during `npm run dev` only. A build never includes it, so the deployed app always signs in and reads the tenant.

## When to use it

Offer it, instead of telling the user to deploy first, when the user wants to see the app and one of these holds:

- `clientId` in `uipath.json` is blank: no External Application yet ([create-web-app.md § 4.2](create-web-app.md#42--choose-the-external-application)), or the user cannot create one.
- The resources the app reads are not in the tenant yet: a solution app whose entities, buckets or queues exist only in the solution until it is deployed.
- They exist but hold no records yet, so every screen would open empty.
- The user asks for sample data.

Web apps only. For a dashboard, follow the PREVIEW path in [dashboards/CAPABILITY.md](dashboards/CAPABILITY.md).

Say in one line what the preview shows and what real data still needs (a client ID, a deploy, the records). The user can turn sample-data mode off at any time.

## How it works

One flag turns it on: `VITE_UIPATH_SAMPLE_DATA=true` in `.env.development.local` at the app root (in a solution, the project's `source` folder). Vite reads that file only for the dev server (`vite`, `npm run dev`), never for `vite build`, and `create-vite`'s `.gitignore` already ignores `*.local`, so the flag is neither built nor committed.

```bash
printf '\nVITE_UIPATH_SAMPLE_DATA=true\n' >> .env.development.local
```

Vite reads it when the dev server starts. When the editor preview is already open, ask the user to close the `Preview: <app name>` tab, then open the preview again ([create-web-app.md § Run Locally](create-web-app.md#run-locally)). To turn it off, remove that line and restart the same way. Never overwrite or delete the file: it can hold the app's other local values, and git does not keep it.

## Project layout

Screens never call the SDK directly. They read and write through one data interface, and `App.tsx` gives them either the SDK version or the sample version:

| Path | Holds |
|---|---|
| `src/data/api.ts` | The record types and the `DataApi` interface: one method per read or write the screens make |
| `src/data/sdk-api.ts` | `createSdkApi(sdk)`: each method as SDK calls, written as the `sdk/` references and the installed types say (Critical Rule 19) |
| `src/data/sample-api.ts` | `createSampleApi()`: the same methods over an in-memory copy of the sample rows. Writes change the copy and are gone on reload |
| `src/data/sample/<resource>.ts` | The sample rows, one file per entity or resource |
| `src/data/DataContext.tsx` | `SAMPLE_DATA`, `DataProvider` and `useData()` |

A screen built on a `@uipath/ui-widgets-*` component that reads through `sdk`: keep the widget and its `useAuth()` call in a component of their own, and when `SAMPLE_DATA` is true, render a plain view of the same rows from `useData()` in its place. The widget needs `AuthProvider`, which sample mode leaves out, so rendering it there blanks the whole app.

```tsx
// src/data/DataContext.tsx
import { createContext, useContext } from 'react';
import type { ReactNode } from 'react';
import type { DataApi } from './api';

// DEV is false in every build, so the build drops the sample branch.
export const SAMPLE_DATA =
  import.meta.env.DEV && import.meta.env.VITE_UIPATH_SAMPLE_DATA === 'true';

const DataContext = createContext<DataApi | null>(null);

export const DataProvider = ({ api, children }: { api: DataApi; children: ReactNode }) => (
  <DataContext.Provider value={api}>{children}</DataContext.Provider>
);

export const useData = () => {
  const api = useContext(DataContext);
  if (!api) throw new Error('useData must be used within a DataProvider');
  return api;
};
```

```ts
// src/data/sample-api.ts
import type { DataApi } from './api';
import { sampleFindings } from './sample/findings';

export function createSampleApi(): DataApi {
  let findings = structuredClone(sampleFindings);
  return {
    async listFindings() {
      return findings;
    },
    async updateFinding(id, changes) {
      findings = findings.map((f) => (f.id === id ? { ...f, ...changes } : f));
    },
  };
}
```

In `src/App.tsx`, keep `AuthProvider` and `useAuth.tsx` as the template writes them (Critical Rule 27). Sample-data mode renders the signed-in view without them, and the signed-in branch wraps the same view in the SDK version:

```tsx
// Built once, so its in-memory writes survive re-renders.
const sampleApi = SAMPLE_DATA ? createSampleApi() : null;

function App() {
  if (sampleApi) {
    return (
      <DataProvider api={sampleApi}>
        <Shell sampleData />
      </DataProvider>
    );
  }
  return (
    <AuthProvider>
      <AppContent />
    </AuthProvider>
  );
}
```

`AppContent` keeps the template's loading and signed-out screens, and once signed in renders `<SignedIn />`. `SignedIn` builds `sdkApi` with `useMemo(() => createSdkApi(sdk), [sdk])` and renders `<DataProvider api={sdkApi}><Shell /></DataProvider>`. Never build `sdkApi` in `AppContent` itself: it renders before sign-in, and an SDK service created then throws when `clientId` is blank, so the app shows a blank page instead of the sign-in screen. `Shell` is the signed-in layout. It gets the sign-out handler as a prop from `SignedIn` and never calls `useAuth()`: sample mode renders it outside `AuthProvider`, where `useAuth()` throws. With `sampleData` set, its header shows a "Sample data" badge where the Sign out button would be, so nobody takes the rows for the tenant's.

### Existing app

Screens that call the SDK directly move onto this layout first, one screen at a time: move each SDK call into a `createSdkApi` method, have the screen call it through `useData()`, keep behavior unchanged, and run `tsc -b` before the next screen. Add the sample version once every screen reads through `useData()`, a widget screen split as above.

## Sample rows

- **Shape:** the entity's fields and types. If the entity already exists, read its schema first (Critical Rule 13). Otherwise, take the fields from the request or the design the app was built from.
- **Values:** use seed records someone wrote as test data (an entity's seed file). Otherwise write 10–25 plausible rows that reach every state the screens show (each status, an empty optional field, a long text for overflow, a list that pages). Never copy production or customer data, including seed records taken from a source system's rows (a migration's test data): the sample files are app source, committed and pushed with it.
- **Relations:** ids that point at each other across resources, so drill-downs and lookups resolve.

## Check it

Run `npm run build`: it must pass with the flag set, since the build ignores it. Then open the preview and check that the badge shows and every screen has rows. In the report, say that the preview shows sample data and what real data still needs.
