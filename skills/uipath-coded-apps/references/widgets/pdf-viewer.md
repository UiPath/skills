# PDF Viewer Widget

React PDF viewer for coded apps. Renders PDFs from **Orchestrator Storage Buckets**, **Data Fabric entity attachments**, or plain **URLs/Blobs** — toolbar (pagination, zoom, rotate, download), selectable text, password-protected PDFs, built-in loading/error states. Built on react-pdf (Mozilla pdf.js) with the worker **shipped inside the package** — no CDN, works behind the enterprise CSP on `*.uipath.host`.

Package: [`@uipath/ui-widgets-pdf-viewer`](https://www.npmjs.com/package/@uipath/ui-widgets-pdf-viewer). Full prop/API surface lives in the package README — this file covers only the integration steps that are easy to get wrong inside a Coded App.

> **Never fall back to `<iframe>`/`<embed>`/`<object>` PDF tags** — Action Center loads coded apps in a sandboxed iframe whose CSP blocks browser-native PDF rendering. If this widget cannot be used, the fallback is the hand-rolled react-pdf pattern in [create-action-app.md § PDF viewer](../create-action-app.md#pdf-viewer-when-displaying-pdf-documents), which works in web apps too.

## When to Use

- User asks to **display/preview a PDF** stored in a bucket, on a Data Fabric record, or behind a URL — e.g., the document pane beside an approval form in an action app.
- Replaces hand-rolled react-pdf/pdf.js wiring (worker setup, fetch plumbing, toolbar, password prompts).
- **Not for Document Understanding validation.** Review/correct DU extraction results → [validation-station.md](validation-station.md) (its viewer adds bounding boxes and field linkage). This widget is display-only.
- **Not for a DU document's words and references.** Highlighting extracted values, or letting the user select words as a value → [document-viewer.md](document-viewer.md).

## Critical Rules

1. **Peer versions are hard requirements.** `react >= 19.2.0`, `react-dom >= 19.2.0`, `@uipath/uipath-typescript >= 1.4.1`.
2. **Import the stylesheet once**: `import '@uipath/ui-widgets-pdf-viewer/PdfViewer.css'`. Body needs `light` or `dark` class. Who sets it: [../create-web-app.md](../create-web-app.md) § Widget theme class.
3. **One `source` prop, four shapes — the fields you pass select the adapter.** `bucketId` → storage bucket, `entityId` → Data Fabric entity attachment, `url` → direct URL, `data` → pre-fetched `Blob`/`ArrayBuffer`.
4. **Bucket sources scope the folder with EXACTLY ONE of** `folderId` (number), `folderKey` (GUID — what coded apps usually have), or `folderPath` (e.g. `"Shared/Finance"`).
5. **`sdk` is required for `bucket`/`entity` sources** — pass the app's initialized instance from `useAuth()`. Missing sdk doesn't throw; the widget renders its own error card.
6. **Required scopes:** bucket source → `OR.Buckets.Read` (or `OR.Buckets`); entity source → `DataFabric.Data.Read`. `url`/`data` sources need no scopes (for `url`, CORS/same-origin rules apply — the browser fetches it). See [../oauth-scopes.md](../oauth-scopes.md).
7. **Never point pdf.js at a CDN worker — and register the packaged worker once at app startup.** The worker ships in the package and is version-locked to it; a CDN copy drifts and can be blocked by a customer network or CSP. The widget's own worker lookup is not enough: with widget `1.0.2`, a Vite 8 production build with `base: './'` renders no PDF (`Setting up fake worker failed`), and Vite 7 dev requests the worker from `node_modules/.vite/deps/` and gets a 404. Add this file and import it from `src/main.tsx` — it is required in dev and in the built app, on Vite 7 and 8:

   ```typescript
   // src/pdfWorker.ts
   import { pdfjs } from 'react-pdf';
   import workerUrl from '@uipath/ui-widgets-pdf-viewer/pdf.worker.min.mjs?url';

   pdfjs.GlobalWorkerOptions.workerSrc = new URL(workerUrl, import.meta.url).toString();
   ```

   ```typescript
   // src/main.tsx
   import './pdfWorker';
   ```

   `react-pdf` here is the copy the widget installs — do not add a different `react-pdf` version to the app; a second copy would not share the setting. Do **not** add `optimizeDeps.exclude: ['@uipath/ui-widgets-pdf-viewer']` to `vite.config.ts` — it blank-pages the app at module load (`lodash/get.js … does not provide an export named 'default'`). No other `vite.config.ts` change is needed.

   Verify by rendering a PDF in dev AND in the built app — a green build does not prove the worker resolves.
8. **Inline `source` object literals are safe.** The widget keys sources internally, so a new object per render does NOT retrigger fetches (the classic react-pdf `file`-prop identity trap is solved inside).
9. **Non-Latin (CJK) PDFs may render blank glyphs** — v1 does not bundle pdf.js cMap assets. Warn the user if their documents are Chinese/Japanese/Korean.

## Install

From inside the scaffolded app directory (after the publish check above):

```bash
npm install @uipath/ui-widgets-pdf-viewer --@uipath:registry=https://registry.npmjs.org
```

Registry flag forces the public npm registry (skill default — users may have `@uipath` scoped to GitHub Packages). If the install fails with `EALLOWREMOTE` (npm 12 behind a company npm mirror), follow [debug.md](../debug.md#npm-install-fails-with-eallowremote-for-an-uipath-package).

## Key Props

| Prop | Required | Notes |
|------|----------|-------|
| `source` | Yes | `{ bucketId, folderId\|folderKey\|folderPath, path }` \| `{ entityId, recordId, fieldName }` \| `{ url }` \| `{ data }`. |
| `sdk` | No* | *Required for bucket/entity sources. |
| `toolbar` | No | Per-feature toggles `pagination`/`zoom`/`rotate`/`download` (all default `true`); disable all four to hide the toolbar. |
| `fileName` | No | Toolbar label + download filename. |
| `maxHeight` | No | Canvas max height (default `640`); the canvas scrolls internally — the widget fills its parent's width. |
| `onLoadSuccess` | No | `({ numPages }) => void`. |
| `onLoadError` | No | `(error) => void` — fetch or render failure (widget also shows its own error + Retry UI). |

## Integration: Action App (document beside the form)

Designed for a narrow split pane beside an approval form — fills its container, scrolls internally, failures stay inside the widget's box:

```typescript
import { PdfViewer } from '@uipath/ui-widgets-pdf-viewer';
import '@uipath/ui-widgets-pdf-viewer/PdfViewer.css';
import { sdk } from '../uipath'; // action app: the shared instance (web app: useAuth())

function DocumentPane({ folderKey, path }: { folderKey: string; path: string }) {
  return (
    <PdfViewer
      sdk={sdk}
      source={{ bucketId: 123, folderKey, path }}
      fileName={path.split('/').pop()}
      maxHeight="100%"
    />
  );
}
```

Action apps get `folderId` from `codedActionAppService.getTask()` — `source={{ bucketId, folderId, path }}` works equally; pass whichever folder identifier you already have (rule 4).

## Integration: Web App

```typescript
import { PdfViewer } from '@uipath/ui-widgets-pdf-viewer';
import '@uipath/ui-widgets-pdf-viewer/PdfViewer.css';
import { useAuth } from '../hooks/useAuth';

function InvoiceViewer({ entityId, recordId }: { entityId: string; recordId: string }) {
  const { sdk } = useAuth();

  return (
    <PdfViewer
      sdk={sdk}
      source={{ entityId, recordId, fieldName: 'InvoicePdf' }}
      onLoadError={(e) => console.error('PDF failed:', e)} // widget shows its own error card + Retry
    />
  );
}
```

## Anti-patterns

- **Do not configure a CDN `workerSrc`** — versions drift and a customer network or CSP can block it; register the packaged worker as in Critical Rule 7.
- **Do not fetch the PDF yourself for bucket/entity sources** — pass the source descriptor; the widget resolves the read-URI/attachment. If you already hold bytes from another flow, pass them as `{ data }`.
- **Do not use this widget for DU validation review** — that is [validation-station.md](validation-station.md); this one has no bounding boxes or field editing.
- **Do not pass two folder identifiers in a bucket source** — exactly one of `folderId`/`folderKey`/`folderPath`.
- **Do not wrap the viewer in your own loading/error/password UI** — loading, error-with-Retry, empty, and password-prompt states are built in; wire `onLoadError` for logging/telemetry, not for rendering a duplicate error screen.
