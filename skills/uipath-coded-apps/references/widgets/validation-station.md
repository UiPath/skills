# Validation Station Widget

React wrapper around the UiPath Document Understanding **Validation Station** web component. Use when the app must let a human review and correct extraction results from a DU document.

Package: [`@uipath/ui-widgets-validation-station`](https://www.npmjs.com/package/@uipath/ui-widgets-validation-station). Full prop/API surface lives in the package README — this file covers only the integration steps that are easy to get wrong inside a Coded App.

## When to Use

- User asks to **validate, review, correct, or approve** Document Understanding extraction results.
- App receives a `ContentValidationData` payload (bucket paths + document ID) — either from an Action Center task created by a DU workflow, or fetched at runtime in a web app.
- Replaces a hand-rolled PDF viewer + field editor. Do **not** rebuild this UI from scratch — the widget already handles PDF rendering, bounding boxes, table editing, translations, and save/discard plumbing.
- **Not for the split/classify step.** Reviewing how a file was split into documents and which document type each one is → [classification-station.md](classification-station.md). Showing a DU document with no field editing (a preview, or next to a form of your own) → [document-viewer.md](document-viewer.md).

**Two integration shapes.** The all-in-one `ValidationStation` component (standard layout, fastest — most apps want this) covers the sections below. When you need a **custom layout** — rearrange, hide, or embed individual panels (viewer, fields form, table editor, doc-type field, business rules) — the package also exports those as composable **subcomponents**. See [Compose-your-own layout: subcomponents](#compose-your-own-layout-subcomponents).

If the user just wants a generic form (no DU document), use the standard Action App form pattern in [../create-action-app.md](../create-action-app.md) instead.

## Critical Rules

1. **Peer versions are hard requirements.** Widget requires `react >= 19.2.0`, `react-dom >= 19.2.0`, `@uipath/uipath-typescript >= 1.5.1` (the web component itself declares that SDK peer). The Vite scaffold pins React 19.2+, but verify in `package.json` before installing — an app on SDK 1.4.x must upgrade it first.
2. **Call `configureValidationStationWc({ includeFonts: true })` once at startup**, before rendering anything from the package. The widget is a separately loaded bundle, not an import: without this call no custom element is registered and every component renders **nothing** — no error, no empty state. `includeFonts` pulls in `fonts.css`, which carries **Material Icons only**; omit it and every icon renders as its ligature text (`warning`, `error`, `circle`). Leave it off only if the app already loads Material Icons, e.g. through `@uipath/apollo-fonts`' `font.css`.
3. **Stage that bundle at `<app base>/du-vs-wc`** — where the loader looks for it by default. See "Static Assets" below.
4. **Body needs `light` or `dark` class** for theming. Who sets it: [../create-web-app.md](../create-web-app.md) § Widget theme class. Match it to the `theme` prop. Action apps already manage this via `onInitTheme` from `CodedActionAppService.getTask()`. Apollo-styled web apps (`src/components/Theme.tsx` present) already manage it via `BodyThemeClass` — never add a second body-class effect there; derive the prop from `next-themes`: `const { resolvedTheme } = useTheme()`, then `theme={resolvedTheme === 'dark' ? 'dark' : 'light'}`.
5. **Reuse the app's own `UiPath` instance** — from `useAuth()` (web app) or `src/uipath.ts` (action app). Do not construct a second SDK for the widget; auth state will diverge.
6. **Required SDK scopes:** `OR.Buckets` (the widget fetches the document and extraction artifacts from a storage bucket). Add `OR.Tasks` as well when the widget is rendered inside an Action Center task (action app, or web app that completes a task on save). Add to the `scope` field in `uipath.json` before first run; mismatch fails silently with 401/403. See [../oauth-scopes.md](../oauth-scopes.md).
7. **Widget does NOT surface failures.** `onSubmit` / `onSaveAsDraft` receive `(request, result?)` and render no toast on failure — the host owns all UI feedback. `result` is **optional**, and its absence means nothing was persisted; see [Getting the validated result](#getting-the-validated-result).
8. **Report-as-exception makes no API call, and in an *action app* cannot work at all.** `onReportException(request)` hands the host the data and persists nothing. A **web app** finishes the flow by reading the reason off `request.exceptionReport` (typed `unknown`, carrying the `IReportAsExceptionDTO` shape) and calling `OrchestratorDuModule.submitExceptionReport(taskId, request.documentId, reason, { folderId })` (needs `OR.Tasks`). An **action app** cannot: that call takes a DU validation task id, and an action app has an app task. Ask the developer what the button should do before wiring it — see [Report as exception in an action app](#report-as-exception-in-an-action-app).

## Install

From inside the scaffolded app directory:

```bash
npm install @uipath/ui-widgets-validation-station@1.3.0-rc.2 --save-exact --@uipath:registry=https://registry.npmjs.org
npm install -D @uipath/du-validation-station-wc@1.0.0-rc.7 --save-exact --@uipath:registry=https://registry.npmjs.org
```

Registry flag forces the public npm registry (skill default — users may have `@uipath` scoped to GitHub Packages).

Pinned exactly on purpose: this package has changed its API in a minor before (1.0.1 → 1.1.0, and again in 1.3.0), so a `^` range is not safe. This file documents the 1.3 API. `1.3.0-rc.2` is a prerelease, published under the `beta` dist-tag (`latest` is still 1.2.0, which has the old subcomponent names). The web component is pinned to the version the widget's own `dependencies` name (1.3.0-rc.2 → `1.0.0-rc.7`): the staged copy is what runs, and nothing checks it against the widget's types, so keep the two in step on every upgrade.

**Upgrading an app from 1.2.** Bump both pins together, then:

- **Rename the subcomponents** — no alias is kept, so 1.2 imports no longer compile: `CompactFieldsForm` → `FieldsForm`, `CompactTableEditor` → `TableEditor`, `CompactBusinessRules` → `BusinessRulesPanel`, `CompactDocTypeField` → `DocumentTypeField` (and their `…Props` types). CSS that selects the element tags follows: `ui-du-fields-form-standalone-wc-element`, `ui-du-table-editor-…`, `ui-du-business-rules-panel-…`, `ui-du-document-type-field-…`.
- **`taxonomy-field-focus-request` carries `fieldIds`** (the path from the outermost field group or table down to the field) instead of `fieldId` — read the last one.
- **`onExtractionResultChanged` on `FieldsForm` / `TableEditor` is typed for either representation** (DU or IXP), so a handler typed for `ExtractionResult` alone no longer compiles there.

The text fonts (Poppins, Noto Sans) are not in the bundle, so the widget's text inherits the app's font stack. For UiPath typography, install `@uipath/apollo-fonts` and import its `font.css`.

## Static Assets — staging the web component

The widget is a thin React wrapper; the UI itself is a prebuilt Angular bundle shipped in
`@uipath/du-validation-station-wc`, which `configureValidationStationWc()` loads **at runtime** from
`<app base>/du-vs-wc`. Stage it into `public/`, not through an import: Vite passes `public/` through
untouched in dev and copies it to `dist/` on build, which is what a prebuilt bundle needs.

Add `scripts/stage-du-wc.mjs`. The same script stages the Classification Station and Document Viewer bundles too, when the app uses those widgets — add their entry to `BUNDLES`:

```javascript
#!/usr/bin/env node
import { access, cp, readFile, rm, writeFile } from 'node:fs/promises';
import { createRequire } from 'node:module';
import { dirname, relative, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const require = createRequire(import.meta.url);
const appRoot = resolve(dirname(fileURLToPath(import.meta.url)), '..');

// One entry per DU widget the app renders: [web component package, folder under public/].
// Each folder is the default its widget's loader reads from.
const BUNDLES = [
  ['@uipath/du-validation-station-wc', 'du-vs-wc'],
  // ['@uipath/du-classification-station-wc', 'du-cs-wc'],  // Classification Station
  // ['@uipath/du-document-viewer-wc', 'du-dv-wc'],         // Document Viewer
];

// npm packaging metadata and the bundle's own index shell. None of it is served.
const NOT_DEPLOYED = new Set([
  'package.json', 'README.md', 'CHANGELOG.md', 'LICENSE', 'types.d.ts', 'index.html',
]);

// Entry points and the assets they pull in. A partial copy is invisible until the app 404s.
const REQUIRED = ['main.js', 'polyfills.js', 'styles.css', 'fonts.css', 'du-assets'];

for (const [pkg, folder] of BUNDLES) {
  const manifest = require.resolve(`${pkg}/package.json`);
  const wcRoot = dirname(manifest);
  const destination = resolve(appRoot, 'public', folder);
  // Records the staged version so a repeat `npm run dev` doesn't re-copy tens of megabytes.
  const stamp = resolve(destination, '.version');
  const { version } = JSON.parse(await readFile(manifest, 'utf8'));

  if ((await readFile(stamp, 'utf8').catch(() => null)) === version) {
    console.log(`${folder} ${version} already staged in public/${folder}.`);
    continue;
  }

  // Full replace, not merge: a version bump renames the hashed chunks.
  await rm(destination, { recursive: true, force: true });
  await cp(wcRoot, destination, {
    recursive: true,
    filter: (src) => !NOT_DEPLOYED.has(relative(wcRoot, src)),
  });

  const missing = [];
  for (const entry of REQUIRED) {
    await access(resolve(destination, entry)).catch(() => missing.push(entry));
  }
  if (missing.length > 0) {
    throw new Error(`${folder} staged incompletely - missing ${missing.join(', ')}.`);
  }

  // Written last, so an interrupted copy leaves no stamp and the next run retries.
  await writeFile(stamp, version);
  console.log(`Staged ${folder} ${version} -> public/${folder}.`);
}
```

Wire it to run automatically, and gitignore the staged copy:

```jsonc
// package.json
"scripts": {
  "stage-du-wc": "node scripts/stage-du-wc.mjs",
  "predev": "npm run stage-du-wc",
  "dev": "vite",
  "prebuild": "npm run stage-du-wc",
  "build": "npm run typecheck && vite build"
}
```

```gitignore
public/du-vs-wc
# public/du-cs-wc and public/du-dv-wc too, for each bundle in BUNDLES
```

- **Declare each staged web component as a devDependency** (`@uipath/du-validation-station-wc` here).
  The script resolves it directly; relying on it being hoisted out of the widget package breaks the
  day it isn't.
- **Exclude the staged folders from eslint** (`globalIgnores`) — the bundles ship `.ts` sources under
  `du-assets/` that are not yours to lint.

`vite.config.ts` needs no widget-specific code:

```typescript
import react from '@vitejs/plugin-react';
import { uipathCodedApps } from '@uipath/coded-apps-dev/vite';
import { defineConfig } from 'vite';

export default defineConfig({
  plugins: [react(), uipathCodedApps()],
  base: './',
  optimizeDeps: { include: ['@uipath/uipath-typescript'] },
});
```

**Verify (a green build isn't enough):**
- **Build:** `dist/du-vs-wc/` contains `main.js`, `polyfills.js`, `styles.css`, `fonts.css`, `du-assets/`.
- **Dev:** run the app — the widget renders, and icons are glyphs rather than the words `warning` / `error` / `circle`.
- **pdf.js comes from `du-assets/`** at run time (it is not bundled into `main.js`), so a partial copy
  shows the viewer's load error with a _Retry_ button.

> **Size.** The staged bundle is ~35 MB. Do not trim `media/` — it holds the Material Icons font
> `fonts.css` points at, and an app in an iframe inherits no `@font-face` rules from the page around
> it, so the icons fall back to their ligature text.

## Key Props

Full table in the package README. Inside a coded app you usually only touch:

| Prop | Required | Notes |
|------|----------|-------|
| `sdk` | Yes* | `UiPath` instance — from `useAuth()` or `src/uipath.ts`. *Required only in self-fetching mode (`sdk` + `data`); omit when passing pre-fetched `artifacts`. |
| `data` | Yes* | `ContentValidationData` — for action apps, from the task payload. **It must name the folder** (`FolderId` or `FolderKey`): there is no `folderId` prop, so merge the task's folder in when the payload arrives without one. |
| `artifacts` | No | Pre-fetched artifacts from `useDuDocumentArtifacts`. When supplied, no fetch happens and `sdk`/`data` are not needed to render — pass them anyway if the widget should own the bucket write-back. The optional `predictedExtractionResult` (the unedited model output) feeds the prediction diff — see [Comparing against the prediction](#comparing-against-the-prediction). |
| `theme` | No | `'light' \| 'dark' \| 'light-hc' \| 'dark-hc'`, or the Apollo Modern `'future-light' \| 'future-dark'`. Keep in sync with body class. |
| `language` | No | `ValidationStationLanguage` enum exported from the package (e.g. `English`, `German`, `Japanese`, `ChineseSimplified`). |
| `isReadonly` | No | `true` to render in read-only mode (e.g., audit view). |
| `options` | No | `IValidationStationOptions` — fine-grained WC feature flags. Set `emitDtoStateChanges: true` to enable save-as-draft. Also hides built-in buttons (`hideSubmitButton`, `hideDiscardButton`, `hideReportAsExceptionButton`), trims the field-filter toolbar (`fieldFilterOptions`), sizes the fields panel (`defaultFieldsAreaPercentage` / `defaultFieldsAreaWidth`) and configures the embedded viewer (`documentViewerOptions`). |
| `save` | No | Controlled trigger from a button. `{ validate: true }` = **submit** (validate, then save). `{ validate: false }` = **save as draft** (requires `options.emitDtoStateChanges: true`, else no-op). |
| `discardChanges` | No | Controlled trigger: `{ value: true }` to discard pending edits. Pass a fresh object each time — the widget watches for the new reference, so repeated `{ value: true }` calls all fire. |
| `onSubmit` | No | Fires after **submit** (`save={{ validate: true }}`): ProcessExtractedData + bucket upload. `(request, result?)` — `result` only when the widget owned the write-back. Complete the task here. |
| `onSaveAsDraft` | No | Fires after **save as draft** (`save={{ validate: false }}`): uploads in-progress data, no ProcessExtractedData. Same `(request, result?)` shape. |
| `onReportException` | No | Fires when the user reports an exception. Receives `(request)` — the reason is on `request.exceptionReport`, the document id on `request.documentId`. Widget makes **no API call**; persist via `OrchestratorDuModule.submitExceptionReport(...)`. Web apps only; see [Report as exception in an action app](#report-as-exception-in-an-action-app). |
| `onWcMessage` | No | Messages from the element's bus, typed `IVsWcMessage` and discriminated on `type`. Today: `indicator-overlay-show` / `indicator-overlay-hide`, for replacing the confidence-indicator popover with your own, and `taxonomy-field-focus-request`, for opening a field in your own taxonomy editor — its `fieldIds` is the path down to the field, so open `fieldIds.at(-1)`. See the package README. |

The widget surfaces three flows. **Submit** and **save as draft** are owned end-to-end by the widget and hand the host `(request, result?)`; `result` is a `SaveValidatedDataResult` — `{ success: true }` or `{ success: false, error: string }` — and is present only when the widget did the write-back itself. **Report as exception** is forwarded as a request object with no API call, and in an action app cannot be persisted at all (see [Report as exception in an action app](#report-as-exception-in-an-action-app)). The widget renders no failure UI for any flow — handle it in the callback yourself (toast, retry, log).

## Getting the validated result

Where the reviewer's corrections end up depends on one condition inside the widget:

```javascript
const canPersist = !!sdk && !!data && !!(data.FolderKey || data.FolderId);
```

| | `sdk` + `data` **naming a folder** | anything else (e.g. pre-fetched `artifacts`) |
|---|---|---|
| Bucket write-back | Widget uploads to `data.ValidatedExtractionResultsPath` | **None** — the host owns it |
| `onSubmit` receives | `(request, result)` | `(request)` — no second argument |

**`request.validatedData` carries the corrected `ExtractionResult` either way**, alongside
`automaticExtractionResult` and `taxonomy`. `result` only reports whether the widget's own upload
succeeded (`{ success, error? }`); it never carries data. So:

- **Bucket-backed flow** — read `result.success`, then complete the task. Downstream automation
  picks the result up from `ValidatedExtractionResultsPath`, not from the task payload.
- **Host-owned flow** — take `request.validatedData` and persist it yourself. The package exports
  `submitValidatedData(sdk, data, request)` and `saveValidatedDataAsDraft(...)`, which do exactly
  what the widget would have done for a bucket-backed document.

Two traps in that condition:

- **Passing `ContentValidationData` is not enough — it must name a folder.** A payload without
  `FolderId`/`FolderKey` fails `canPersist` silently, so nothing uploads and `result` is `undefined`.
  That is why the samples merge the task's folder into the payload.
- **`canPersist` is weaker than what the upload needs.** It checks only the folder, so a payload
  missing `BucketId` or `ValidatedExtractionResultsPath` still takes the persist path and comes back
  as `result.success === false` with the reason in `result.error` — it does not throw.

To watch edits as they happen rather than at submit, set `options={{ emitDtoStateChanges: true }}`
and handle `onExtractionResultChanged`, which then fires on every change. **The element defaults
that flag to `false`, so without it the callback never fires** (it is the same flag save-as-draft
needs). Available on `ValidationStation`, `FieldsForm`, `TableEditor` and
`BusinessRulesPanel` — the components that share the extraction store; `DocumentViewer` and
`DocumentTypeField` do not expose it. On `FieldsForm` and `TableEditor` the payload is typed for
either representation (DU `ExtractionResult` or IXP), so narrow it before reading DU fields.

## Comparing against the prediction

`DuDocumentArtifacts.predictedExtractionResult` is the model's prediction — the extraction output
nobody edited — as opposed to `extractionResult`, the one the reviewer works on. Self-fetching fills
it from `data.AutomaticExtractionResultsPath` (one extra bucket read when a validated result exists;
a failed read leaves it `null` and the review still opens). In pre-fetched mode it is optional.

**On its own it changes nothing visible.** It drives the `EnablePredictionDiff` customization flag
(compact mode, on `ValidationStation`, `FieldsForm` and `TableEditor`): where the
prediction differs from the current value, the element shows the predicted value with a button that
takes it over. Turn the flag on by merging it into the artifacts' `customizationInfo` — never
replace the object, it carries the bucket's other customizations:

```typescript
import { useMemo } from 'react';
import {
  useDuDocumentArtifacts,
  type ICustomizationInfoDTO,
} from '@uipath/ui-widgets-validation-station';

// `data` memoised, as in the subcomponents section below.
const { artifacts } = useDuDocumentArtifacts(sdk, data);
const withDiff = useMemo(() => {
  if (!artifacts) return null;
  const fetched = artifacts.customizationInfo as ICustomizationInfoDTO | undefined;
  return {
    ...artifacts,
    customizationInfo: {
      ...fetched,
      FeatureCustomization: { ...fetched?.FeatureCustomization, EnablePredictionDiff: true },
    } satisfies ICustomizationInfoDTO,
  };
}, [artifacts]);

// Keep passing sdk + data alongside the artifacts: the save flows key on those, not on
// `artifacts`, so the widget still owns the bucket write-back.
// {withDiff && <ValidationStation sdk={sdk} data={data} artifacts={withDiff} ... />}
```

## Report as exception in an action app

`submitExceptionReport(taskId, ...)` takes a **DU validation task** id. An action app has an **app task**, so the call has nothing to act on and always fails — no scope or header fixes it. (Web apps are unaffected: their task really is a DU validation task.)

The button can be removed: `hideReportAsExceptionButton: true`, honoured by `ValidationStation` and `FieldsForm`.

**Ask the developer what it should do — don't pick for them.** Two shapes:

1. **Hide it** *(default)*. Set the flag, write no handler, drop the `OrchestratorDuModule` import.
2. **Keep it.** The callback still fires and is an ordinary handler — anything the app can do, it can do here; only a real DU exception report is off the table. E.g. `showMessage(...)` and leave the action open; message then `completeTask(...)` (add a second outcome to `action-schema.json` if the workflow must tell it from a submit); or write the reason to a queue item, entity or ticket, call their own API, route the document elsewhere. Build whatever they describe — this list is a prompt for the conversation, not the allowed answers.

## Integration: Action App (most common)

Validation Station as the form inside an Action Center DU validation task. Replaces `src/components/Form.tsx` from the standard action-app scaffold.

```typescript
// src/components/Form.tsx
import { useState, useEffect, useCallback, useMemo } from 'react';
import {
  ValidationStation,
  ValidationStationLanguage,
  type IVsSaveValidatedDataRequest,
  type SaveValidatedDataResult,
} from '@uipath/ui-widgets-validation-station';
import type { DuFramework } from '@uipath/uipath-typescript/document-understanding';
import { MessageSeverity, Theme } from '@uipath/coded-action-app';
import { sdk, codedActionAppService } from '../uipath';

const isDarkTheme = (t: Theme) =>
  t === Theme.Dark || t === Theme.DarkHighContrast;

interface FormProps {
  onInitTheme: (isDark: boolean) => void;
}

function Form({ onInitTheme }: FormProps) {
  // Keep the bag: contentValidationData has to go back to completeTask untouched.
  const [taskData, setTaskData] = useState<{
    contentValidationData?: DuFramework.ContentValidationData | null;
  } | null>(null);
  const [folderId, setFolderId] = useState<number | undefined>(undefined);
  const [theme, setTheme] = useState<'light' | 'dark'>('light');
  const [isReadonly, setIsReadonly] = useState(false);
  const [save, setSave] = useState<{ validate: boolean } | undefined>(undefined);

  useEffect(() => {
    codedActionAppService.getTask().then((task) => {
      // task.data is typed `unknown`; it is the inputs bag from action-schema.json.
      setTaskData(task.data as { contentValidationData?: DuFramework.ContentValidationData });
      setFolderId(task.folderId);
      setIsReadonly(task.isReadOnly);
      const dark = isDarkTheme(task.theme);
      setTheme(dark ? 'dark' : 'light');
      onInitTheme(dark);
    });
  }, [onInitTheme]);

  // The widget scopes its bucket calls to the folder named on the payload, so fill the task's
  // folder in when the payload arrived without one.
  const data = useMemo(() => {
    const payload = taskData?.contentValidationData;
    if (!payload) return null;
    if (payload.FolderId != null || payload.FolderKey != null) return payload;
    return folderId == null ? payload : { ...payload, FolderId: folderId };
  }, [taskData, folderId]);

  // The widget shows no error toast, so handle failure here. `result` is absent unless the widget
  // owned the write-back — treat that as a failure rather than completing over unsaved edits.
  const handleSubmit = useCallback(
    async (_request: IVsSaveValidatedDataRequest, result?: SaveValidatedDataResult) => {
      if (!result?.success) {
        codedActionAppService.showMessage(
          result?.error ?? 'Failed to submit the document.',
          MessageSeverity.Error,
        );
        return;
      }
      // completeTask REPLACES the task's data. contentValidationData must go back exactly as
      // getTask() gave it; any other field can carry what the reviewer changed.
      await codedActionAppService.completeTask('Submit', taskData);
    },
    [taskData],
  );

  // "Report as exception" is hidden below: submitExceptionReport takes a DU validation task
  // id and this is an app task. Ask the developer — they may want to keep the button and do
  // something else with it. This handler is one example (re-add the
  // IVsSaveExceptionReportRequest import if you uncomment it).
  //
  // const handleReportException = useCallback(
  //   async (request: IVsSaveExceptionReportRequest) => {
  //     // `exceptionReport` carries the IReportAsExceptionDTO shape. Nothing records the reason
  //     // for you — write it to a queue, entity or ticket first if the developer wants it kept.
  //     const { Reason } = (request.exceptionReport ?? {}) as { Reason?: string };
  //     codedActionAppService.showMessage(
  //       'Exception noted. This action does not support exception reports, so it will be closed.',
  //       MessageSeverity.Warning,
  //     );
  //     // Stop here to leave the action open, or close it:
  //     await codedActionAppService.completeTask('Submit', taskData);
  //   },
  //   [taskData],
  // );

  if (!data) return null; // wait for task payload

  return (
    <>
      <button type="button" onClick={() => setSave({ validate: true })} disabled={isReadonly}>
        Validate &amp; submit
      </button>
      <ValidationStation
        sdk={sdk}
        data={data}
        theme={theme}
        language={ValidationStationLanguage.English}
        isReadonly={isReadonly}
        save={save}
        options={{ hideReportAsExceptionButton: true }}
        onSubmit={handleSubmit}
      />
    </>
  );
}

export default Form;
```

Adjust `src/uipath.ts` to export the initialized `sdk` alongside `codedActionAppService`:

```typescript
import { UiPath } from '@uipath/uipath-typescript/core';
import { CodedActionAppService } from '@uipath/coded-action-app';

export const sdk = new UiPath();
export const codedActionAppService = new CodedActionAppService();
```

And register the web component once, at the app's entry point (`src/main.tsx`), before anything
renders:

```typescript
import { configureValidationStationWc } from '@uipath/ui-widgets-validation-station';

// Loads the bundle from `<app base>/du-vs-wc` and registers its custom elements. Fire-and-forget:
// the components wait on it themselves, and this promise is the only place a load failure surfaces.
configureValidationStationWc({ includeFonts: true }).catch((err: unknown) => {
  console.error('Failed to load the Validation Station web component.', err);
});
```

> **No `sdk.initialize()`** (Critical Rule 17). The SDK authenticates silently against the External
> Application's registered redirect URI, so that URI is **not** optional — see
> [../create-action-app.md](../create-action-app.md) for the form it takes.


**The widget's only schema requirement is one `ContentValidationData` input** — the dedicated type
the CLI maps to `UiPath.DocumentProcessing.Contracts.Actions.ContentValidationData`. That field is
the entire contract between the automation and the widget: it reads the document from the bucket
and writes the validated result back itself, so it needs nothing in `outputs`, `inOuts`, or
`outcomes`.

Everything else is up to the action. The widget can sit alongside the host's own controls, so add
whatever outputs, inOuts, and outcomes that action needs. For a widget-only app, default to a
single `Submit` outcome.

```json
{
  "inputs": {
    "type": "object",
    "properties": {
      "contentValidationData": { "type": "ContentValidationData", "required": true }
    }
  },
  "outputs": { "type": "object", "properties": {} },
  "inOuts":  { "type": "object", "properties": {} },
  "outcomes": {
    "type": "object",
    "properties": {
      "Submit": { "type": "string" }
    }
  }
}
```

> **Never model that input as `"type": "object"` with the members inlined** — the members are
> dropped and the field degrades to `System.Object`.

## What the host still owns

**Size it.** The widget renders the bare custom element
`<ui-du-validation-station-standalone-wc-element>`, which is `display: inline` — an auto-height
host collapses the viewer to nothing.

```css
.validation-host { position: relative; flex: 1; min-height: 0; display: flex; }
/* `persistent: true` swaps the tag for its `-persistent-element` sibling, so match both. */
.validation-host > ui-du-validation-station-standalone-wc-element,
.validation-host > ui-du-validation-station-standalone-wc-persistent-element {
  display: block; flex: 1; min-width: 0;
}
```

**Its loading/error states are unstyled `<div>`s** (`Loading...`, `Failed to load document
artifacts: …`) and there is no prop to override them.

**Its theme tokens are sealed in the shadow root** (`:host(.light)`), so `var(--color-background)`
does not resolve in host CSS. To match the widget's surface, use `#ffffff` light / `#182027` dark.

## Integration: Web App

Same widget, sdk comes from `useAuth()`. Typical flow: list `TaskType.DocumentValidation` tasks with `tasks.getAll(...)`, **then hydrate the selected row with `tasks.getById(...)` to load `task.data`** — `getAll()` returns task summaries without `data` populated, so passing a `getAll` row straight into the widget produces an empty viewer.

```typescript
import { useEffect, useMemo, useState } from 'react';
import {
  ValidationStation,
  ValidationStationLanguage,
  type IVsSaveValidatedDataRequest,
  type SaveValidatedDataResult,
} from '@uipath/ui-widgets-validation-station';
import type { DuFramework } from '@uipath/uipath-typescript/document-understanding';
import { Tasks, TaskType } from '@uipath/uipath-typescript/tasks';
import type { TaskGetResponse } from '@uipath/uipath-typescript/tasks';
import { useAuth } from '../hooks/useAuth';

function ValidatePage({ taskId, folderId }: { taskId: number; folderId: number }) {
  const { sdk } = useAuth();
  const tasks = useMemo(() => new Tasks(sdk), [sdk]);
  const [selectedTask, setSelectedTask] = useState<TaskGetResponse | null>(null);

  // getAll() rows don't carry `data` — fetch the full task by id.
  useEffect(() => {
    tasks.getById(taskId, { taskType: TaskType.DocumentValidation }, folderId).then(setSelectedTask);
  }, [tasks, taskId, folderId]);

  const handleSubmit = async (
    _request: IVsSaveValidatedDataRequest,
    result?: SaveValidatedDataResult,
  ) => {
    // No result means nothing was persisted — widget renders no error UI, surface it yourself.
    if (!result?.success || !selectedTask) return;
    await selectedTask.complete({
      action: 'Completed',
      type: TaskType.DocumentValidation,
    });
  };

  if (!selectedTask) return null;

  return (
    <ValidationStation
      sdk={sdk}
      // The payload must name the folder; for a task, its own folder is the one.
      data={{ ...(selectedTask.data as DuFramework.ContentValidationData), FolderId: selectedTask.folderId }}
      theme="light"
      language={ValidationStationLanguage.English}
      onSubmit={handleSubmit}
    />
  );
}

export default ValidatePage;
```

Two things to lock in:

- **Always call `tasks.getById(id, { taskType: TaskType.DocumentValidation }, folderId)` before rendering the widget.** Even if you already have a `TaskGetResponse` from `getAll()`, its `data` field is undefined. Re-fetch by id.
- **DU validation tasks are `TaskType.DocumentValidation`** — do not pass `TaskType.Form`, `App`, or `External`. The action string for a successful validation is `"Completed"`. Prefer the task-attached `selectedTask.complete(...)` over the service-level `tasks.complete(...)` — no `taskId`/`folderId` to thread through. See [../sdk/action-center.md](../sdk/action-center.md) for the broader Tasks API.

Body theme class — only when the app has no `src/components/Theme.tsx` (Critical Rule 4). Toggle on the document body (e.g., from `useAuth` user preferences or a theme switcher):

```typescript
useEffect(() => {
  document.body.classList.toggle('dark', isDark);
  document.body.classList.toggle('light', !isDark);
}, [isDark]);
```

## Compose-your-own layout: subcomponents

When the standard layout doesn't fit — you need to rearrange panels, hide some, or embed one piece inside your own screen — the package also exports the Validation Station as **five composable subcomponents** plus a data hook, instead of the all-in-one `ValidationStation`. Same document, same bucket artifacts, same save flows; you own the layout.

Exports (from the same `@uipath/ui-widgets-validation-station` package):

| Export | Kind | Role |
|--------|------|------|
| `useDuDocumentArtifacts(sdk, data)` | hook | Fetches the document + extraction artifacts **once**; returns `{ artifacts, error }`. Feed `artifacts` to every subcomponent. Scopes itself to the folder named on `data`. |
| `DocumentViewer` | component | PDF/text viewer with bounding boxes, linked to the other panels. Read-only. (A viewer on its own, with no extraction data, is [document-viewer.md](document-viewer.md).) |
| `FieldsForm` | component | Extraction fields, editable. The **only** subcomponent that persists — give it `sdk` + `data` and it runs Submit / Save-draft / Report-exception (same callbacks as the monolithic widget). |
| `TableEditor` | component | Inline editor for table (line-item) fields. Edit-only. |
| `DocumentTypeField` | component | Document-type selector dropdown. |
| `BusinessRulesPanel` | component | Read-only evaluated business rules. |

**How they link — one shared `instanceId`.** Give every subcomponent the same `instanceId` string and they share a single store: selecting a field in the form highlights it in the viewer, selecting a table field opens the table editor, clicking a rule focuses the offending field. No cross-wiring — the shared id *is* the wiring. Different ids → independent, unlinked panels.

Must-knows (all easy to get wrong):

0. **These names need `@uipath/ui-widgets-validation-station >= 1.3.0`.** 1.1 and 1.2 call them `CompactFieldsForm`, `CompactTableEditor`, `CompactBusinessRules` and `CompactDocTypeField` (same props); 1.0 has a different subcomponent API.
1. **Fetch artifacts once, share them — and memoise the `data` you pass in.** Call `useDuDocumentArtifacts` in the parent and pass the same `artifacts` object to all subcomponents; calling it per-subcomponent re-downloads the document once per panel. The hook keys its fetch on `data`'s **identity**, so building that object inline in render (e.g. `{ ...raw, FolderId: task.folderId }`) refetches forever. Wrap it in `useMemo`.
2. **Only `FieldsForm` gets `sdk`/`data`.** It owns persistence. The other four take the pre-fetched `artifacts` only.
3. **Set `persistent: false` for static layouts.** These panels sit in a fixed grid and are never re-parented. Leaving `persistent` on makes React StrictMode's throwaway unmount call `forceDestroy()`, tearing down the underlying element so it renders **blank**. Only set `persistent: true` if you actually move a subcomponent between DOM parents.
4. **Drop duplicated panels via `options`.** When you render `BusinessRulesPanel` / `DocumentTypeField` standalone, tell the fields form to hide its built-in copies: `options={{ hideBusinessRules: true, hideDocumentTypeField: true, emitDtoStateChanges: true }}`. (`emitDtoStateChanges` is still required for save-as-draft, same as the monolithic widget.)
5. **One display mode per linked screen.** `customizationInfo`'s `DisplayMode: 'modern'` renders the modern mode on `FieldsForm`, `TableEditor` and `DocumentTypeField`; panels linked by `instanceId` share one mode, so give them all the same `artifacts` (they already do when you follow #1).

The same staging and `configureValidationStationWc()` setup as the monolithic widget applies (see [Static Assets](#static-assets--staging-the-web-component)) — the subcomponents come from the same bundle. Peer versions and SDK scopes are identical too.

```typescript
import {
  DocumentViewer,
  DocumentTypeField,
  FieldsForm,
  TableEditor,
  BusinessRulesPanel,
  useDuDocumentArtifacts,
  ValidationStationLanguage,
  type IVsSaveValidatedDataRequest,
  type SaveValidatedDataResult,
} from '@uipath/ui-widgets-validation-station';
import type { DuFramework } from '@uipath/uipath-typescript/document-understanding';
import { TaskType } from '@uipath/uipath-typescript/tasks';
import type { TaskGetResponse } from '@uipath/uipath-typescript/tasks';
import { useMemo } from 'react';
import { useAuth } from '../hooks/useAuth';

// `task` is already hydrated via tasks.getById(...) — see "Integration: Web App".
function ReviewWorkspace({ task }: { task: TaskGetResponse }) {
  const { sdk } = useAuth();
  // Memoised: the fetch keys off this object's identity, so a fresh one each render refetches
  // the document forever. The payload is also what names the folder.
  const data = useMemo(() => {
    const raw = task.data as DuFramework.ContentValidationData;
    if (raw.FolderId != null || raw.FolderKey != null || task.folderId == null) return raw;
    return { ...raw, FolderId: task.folderId };
  }, [task]);
  const { artifacts, error } = useDuDocumentArtifacts(sdk, data);

  if (error) return <div>Failed to load document: {error}</div>;
  if (!artifacts) return <div>Loading document…</div>;

  // One shared store for the whole screen, scoped to this document.
  const instanceId = `review-${data.DocumentId ?? task.id}`;
  const shared = {
    artifacts,
    documentId: data.DocumentId,
    instanceId,
    theme: 'light' as const, // also set body class to match — see Critical Rule #4
    language: ValidationStationLanguage.English,
    persistent: false, // static grid — see must-know #3
  };

  const handleSubmit = async (
    _request: IVsSaveValidatedDataRequest,
    result?: SaveValidatedDataResult,
  ) => {
    if (!result?.success) return; // widget renders no error UI — surface it yourself
    await task.complete({ action: 'Completed', type: TaskType.DocumentValidation });
  };

  return (
    <div style={{ display: 'grid', gridTemplateColumns: '1.3fr 1fr', gap: 8, height: '100%' }}>
      <DocumentViewer {...shared} style={{ height: '100%' }} />
      <DocumentTypeField {...shared} />
      <FieldsForm
        {...shared}
        sdk={sdk}
        data={data}
        // Keeps the built-in Submit/Report buttons. Add hideSubmitButton (and omit
        // enableSaveAsDraft) for your own toolbar — see anti-patterns. Report works here
        // because this is a web app; an action app needs hideReportAsExceptionButton: true.
        options={{ hideBusinessRules: true, hideDocumentTypeField: true, emitDtoStateChanges: true }}
        onSubmit={handleSubmit}
      />
      <TableEditor {...shared} />
      <BusinessRulesPanel {...shared} />
    </div>
  );
}
```

Runnable end-to-end example (task list + selection + all five subcomponents wired to Submit / Save-draft / Report-exception): the [`document-validation-subcomponents-app` sample](https://github.com/UiPath/uipath-typescript/tree/main/samples/document-validation-subcomponents-app) in the SDK repo. It pins widget 1.1.0, so it still uses the `Compact*` names — rename them as listed under [Install](#install).

## Anti-patterns

- **Do not forget `configureValidationStationWc()`.** Without it no custom element is registered and every component renders nothing — no error boundary, no empty state. A green `npm run build` hides it; run the app.
- **Do not skip staging the bundle, or trim its fonts.** `public/du-vs-wc` must hold the whole package. Dropping `fonts.css` / `media/` to save ~40 MB leaves every icon blank, because an iframed app inherits no `@font-face` rules from the page around it.
- **Pick one source of action buttons — built-in or custom — never both.** The monolithic `ValidationStation` renders its own action bar (Submit, Save-draft, Discard, Report). Either rely on those built-ins (drop the controlled `save`/`discardChanges` props — the callbacks still fire), **or** drive the flows from your own toolbar via the controlled props. If you build a custom toolbar, hide the built-in buttons so they don't show twice (`hideSubmitButton`, `hideDiscardButton`, `hideReportAsExceptionButton`) — but the all-in-one widget always offers the built-in Save-draft, with **no** flag to hide it, so a fully custom bar needs the subcomponents (`FieldsForm` shows Save-draft only with `enableSaveAsDraft`).
- **Do not construct a second `UiPath` SDK** for the widget. Reuse the app's authenticated instance.
- **Do not call `setTaskData` and try to drive a custom form alongside the widget.** The widget owns the data contract end-to-end; mixing produces stale state and double saves.
- **Do not pass a `tasks.getAll()` row straight into the widget.** `getAll()` rows omit `data` — the viewer renders empty. Hydrate with `tasks.getById(id, { taskType: TaskType.DocumentValidation }, folderId)` first.
- **Do not call `completeTask` inside the `save` setter.** Always wait for `onSubmit` with `result?.success === true` — submit may fail validation, and completing early submits unvalidated data.
- **Do not assume the widget shows an error on failure — it does not.** `onSubmit`/`onSaveAsDraft` render no UI on failure; surface the error yourself (`showMessage`, toast, etc.).
- **Do not treat a missing `result` as success.** `onSubmit`/`onSaveAsDraft` pass `result` only when the widget owned the write-back. `if (!result?.success) return;` — completing on an absent result closes the task over unsaved edits.
- **Do not treat `onReportException` like the save callbacks.** It receives one `request`, not `(request, result?)`, and persists nothing — in a web app read the reason off `request.exceptionReport` and call `OrchestratorDuModule.submitExceptionReport(...)` yourself.
- **Do not call `submitExceptionReport` from an action app** — it takes a DU validation task id and an action app has an app task. Hide the button or handle it locally, and **ask the developer which**. See [Report as exception in an action app](#report-as-exception-in-an-action-app).
- **Do not complete the task after reporting an exception.** The `SubmitExceptionReport` endpoint completes the task server-side, so calling `completeTask` as well closes an already-closed task.
- **Always pass `contentValidationData` back to `completeTask` verbatim.** `completeTask(outcome, data)` **replaces** the task's data, so `{}` — or any payload missing that field — wipes it. Every other field is free to change: send whatever the action's own controls collected alongside it. (`Tasks.complete()` in a web app differs: `data` is optional for `TaskType.DocumentValidation`, and omitting it is not the same as passing `{}`.)

Subcomponents (compose-your-own layout) only:

- **Do not import the `Compact*` names on 1.3.** `CompactFieldsForm`, `CompactTableEditor`, `CompactBusinessRules` and `CompactDocTypeField` were renamed with no alias — use `FieldsForm`, `TableEditor`, `BusinessRulesPanel` and `DocumentTypeField`.
- **Do not call `useDuDocumentArtifacts` inside each subcomponent.** Fetch once in the parent and pass the same `artifacts` down, or you refetch the whole document per panel.
- **Do not build the `data` object inline in render.** The hook keys its fetch on identity; an unmemoised `{ ...raw, FolderId }` refetches the document on every render, without end.
- **Do not give more than one subcomponent `sdk`/`data`.** Only `FieldsForm` persists.
- **Do not leave `persistent` on for a static grid.** StrictMode's throwaway unmount calls `forceDestroy()` and the panel renders blank. Use `persistent: false` unless you actually re-parent the subcomponent.
- **Do not give subcomponents different `instanceId`s** and expect them to sync — the shared id is what links the store; mismatched ids leave the panels independent.
- **Do not render `BusinessRulesPanel`/`DocumentTypeField` standalone without hiding the form's built-in copies** (`options.hideBusinessRules` / `hideDocumentTypeField`) — you'll get each panel twice.
- **Do not add your own Submit / Save-draft / Report-exception controls without hiding the form's built-in buttons** (`options.hideSubmitButton` / `hideDiscardButton` / `hideReportAsExceptionButton`, and omit the `enableSaveAsDraft` prop) — `FieldsForm` ships its own action bar, so every action renders twice. The controlled `save` / `discardChanges` props still drive the flows once the built-ins are hidden. (`enableSaveAsDraft` only exposes the built-in draft button; the controlled `save={{ validate: false }}` trigger keeps working via `options.emitDtoStateChanges`.)
