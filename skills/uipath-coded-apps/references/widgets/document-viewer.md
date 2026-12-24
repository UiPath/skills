# Document Viewer Widget

React wrapper around the UiPath Document Understanding **document viewer** — the viewer of the Validation and Classification Stations, as a component of its own. It renders a digitised document's pages and text, lets the user search, zoom, rotate and select words or areas, highlights content references, and reports the user's selection as one. It holds no extraction or classification data and edits nothing.

Package: [`@uipath/ui-widgets-document-viewer`](https://www.npmjs.com/package/@uipath/ui-widgets-document-viewer). Full prop/API surface lives in the package README — this file covers only the integration steps that are easy to get wrong inside a Coded App.

## When to Use

- User wants to **show a DU document** — a preview of a validation or classification task's document, or the document beside a form of the app's own, with the selected field highlighted.
- User wants the reviewer to **pick a value from the document** (select words or an area) and receive it as text plus a content reference.
- **Not for reviewing extraction results** — the fields form, table editor and save flows are [validation-station.md](validation-station.md). Its own `DocumentViewer` subcomponent is the one to use when the viewer must share a store with those panels through `instanceId`; this widget is linked by hand through references.
- **Not for the split/classify step** → [classification-station.md](classification-station.md).
- **A plain PDF with no DU data** (an invoice attachment, a bucket file) → [pdf-viewer.md](pdf-viewer.md) is lighter: no web component to stage. This widget can show a bare PDF too, but its point is words and references.

## Critical Rules

1. **Peer versions are hard requirements:** `react >= 19.2.0`, `react-dom >= 19.2.0`, `@uipath/uipath-typescript >= 1.5.1`.
2. **Call `configureDocumentViewerWc({ includeFonts: true })` once at startup**, before rendering the viewer. Without it no custom element is registered and the viewer stays on `Loading...` — the failure surfaces only on the promise this call returns.
3. **Stage the bundle at `<app base>/du-dv-wc`** — where the loader looks for it by default. See [Static Assets](#static-assets).
4. **Body needs `light` or `dark` class** for theming. Match it to the `theme` prop.
5. **Required SDK scopes:** `OR.Buckets.Read` (or `OR.Buckets`) for self-fetching from a task's bucket paths. Pre-fetched `artifacts` and URL / `Blob` originals need no scope. The viewer never writes. See [../oauth-scopes.md](../oauth-scopes.md).
6. **Keep `data` and the reference props stable.** Every new `data` object triggers a new fetch, and a new `passiveReferences` array redraws every highlight — hold them in state or `useMemo`.
7. **`goToPage` acts on a new object.** Pass a fresh `{ target }` for every navigation; the same reference does not navigate again.

## Install

From inside the scaffolded app directory:

```bash
npm install @uipath/ui-widgets-document-viewer@1.0.1 --save-exact --@uipath:registry=https://registry.npmjs.org
```

If the install fails with `EALLOWREMOTE` (npm 12 behind a company npm mirror), follow [debug.md](../debug.md#npm-install-fails-with-eallowremote-for-an-uipath-package).

Pinned exactly (`1.0.1` is the `latest` dist-tag). The widget pins its web component (`@uipath/du-document-viewer-wc` `1.0.0`), so it installs with the widget; don't add it to `package.json`.

## Static Assets

`configureDocumentViewerWc()` loads the prebuilt bundle in `@uipath/du-document-viewer-wc` **at runtime** from `<app base>/du-dv-wc`. Stage it with the staging script from [validation-station.md § Static Assets](validation-station.md#static-assets--staging-the-web-component), wired to `predev` / `prebuild` the same way, with this entry in `BUNDLES`:

```javascript
const BUNDLES = [
  ['@uipath/du-document-viewer-wc', 'du-dv-wc'],
];
```

Gitignore `public/du-dv-wc` and exclude it from eslint. The staged bundle is ~10 MB.

**Verify:** `dist/du-dv-wc/` holds `main.js`, `polyfills.js`, `styles.css`, `fonts.css` and `du-assets/`. pdf.js is loaded from `du-assets/` at run time, so a partial copy shows the viewer's load error with a _Retry_ button.

## Data

| Mode | Pass | Notes |
|------|------|-------|
| **Self-fetching** | `sdk` + `data` | `data` is a validation task's `ContentValidationData` or a classification task's `CsContentValidationData`, as is. Reads `DocumentObjectModelPath` (required), plus `EncodedDocumentPath` (page view) and `TextPath` (text view) when set. **It must name the folder** (`FolderId` or `FolderKey`). |
| **Pre-fetched** | `artifacts` | `{ dom?, original?, text? }`. The Validation Station's `DuDocumentArtifacts` and the Classification Station's `CsDocumentArtifacts` fit as they are. |

`original` takes the file in whichever form the app has it: a base64 data URL (what the bucket fetch returns), an http(s) or `blob:` URL, `{ url, authToken }` for a URL that needs a bearer token, a PDF's bytes (`ArrayBuffer` / `Uint8Array`), or a `Blob` / `File` (a PDF, or an image whose `type` starts with `image/`). An http(s) URL must allow the app's origin (CORS).

**A PDF needs no `dom`.** `artifacts={{ original: file }}` renders the pages, but with no words: no text view, no search, `'Tokens'` selection selects nothing, and references draw as areas. Any other file still needs `dom`, and self-fetching always reads it.

The page view renders PDF, JPEG, PNG and WebP. TIFF, BMP, GIF and others do not render — leave `original` out to open such a document in the text view.

## Linking it to a form

The viewer talks in **content references** — `DuFramework.ResultsContentReference`, the shape of an extracted value's `Reference`:

- `highlightReference` — highlights and scrolls to one reference (e.g. the field the user clicked). `null` clears it.
- `passiveReferences` — a faint highlight on many (e.g. every extracted value). Memoise the array.
- `outlineReference` — outlines one (e.g. the field being hovered).
- `onReferenceSelect({ text, reference })` — the user's selection; an empty `reference.Tokens` means it was cleared.

```typescript
import { useMemo, useState } from 'react';
import { DocumentViewer } from '@uipath/ui-widgets-document-viewer';
import type { UiPath } from '@uipath/uipath-typescript/core';
import type { DuFramework } from '@uipath/uipath-typescript/document-understanding';

function DocumentPane({
  sdk,
  data, // memoised by the caller, and naming the bucket's folder
  fields,
  onPick,
}: {
  sdk: UiPath;
  data: DuFramework.ContentValidationData;
  fields: DuFramework.ResultsDataPoint[];
  onPick: (text: string, reference: DuFramework.ResultsContentReference) => void;
}) {
  const [selected, setSelected] = useState<DuFramework.ResultsContentReference | null>(null);
  // Memoised: a new array redraws every passive highlight.
  const references = useMemo(
    () => fields.flatMap((f) => (f.Values ?? []).flatMap((v) => v.Reference ?? [])),
    [fields],
  );

  return (
    <div style={{ display: 'grid', gridTemplateColumns: '2fr 1fr', gap: 8, height: '100%' }}>
      <DocumentViewer
        sdk={sdk}
        data={data}
        highlightReference={selected}
        passiveReferences={references}
        onReferenceSelect={({ text, reference }) => {
          if (reference.Tokens?.length) onPick(text, reference);
        }}
        onLoadError={({ message }) => console.error('Document failed to load:', message)}
        style={{ display: 'block', height: '100%', minWidth: 0 }}
      />
      <ul>
        {fields.map((f) => (
          <li key={f.FieldId} onClick={() => setSelected(f.Values?.[0]?.Reference ?? null)}>
            {f.FieldName}: {f.Values?.[0]?.Value}
          </li>
        ))}
      </ul>
    </div>
  );
}
```

Register the web component once, in `src/main.tsx`:

```typescript
import { configureDocumentViewerWc } from '@uipath/ui-widgets-document-viewer';

configureDocumentViewerWc({ includeFonts: true }).catch((err: unknown) => {
  console.error('Failed to load the document viewer web component.', err);
});
```

## Other props and events

- **`options`** (`DocumentViewerOptions`, the same object the stations take as `options.documentViewerOptions`): `floatingButtonsOptions` hides controls — `hideTextView`, `hideSearch`, `hideZoom`, `hideRotate`, `hidePageNavigation`, `hideInteractionTypeButton`, `hideKeyboardShortcutsButton`, `hideSwitchPanelSidesButton`, `hideExtractedTokensToggle` — sets `defaultInteractionType`, and `showDownloadButton` adds a "Download document" entry; plus `disableSelection` and `autoRotationThreshold`. Keep the object stable.
- **`goToPage`** — `{ target: 3 }` or `'next' | 'previous' | 'first' | 'last'`; `onGoToPageResult` reports the page reached (`-1` on failure).
- **`theme`** — `'light' | 'dark' | 'light-hc' | 'dark-hc' | 'future-light' | 'future-dark'`. **`language`** — `DocumentViewerLanguage` enum.
- **Events:** `onReady`, `onPageCountChange`, `onCurrentPageChange` (1-based), `onTextModeChange`, `onSwitchPanelSides` (the element does not move itself — the host decides), `onLoadError` (`{ message }`, for logs; the element shows its own error and Retry), `onSaveDocumentFailed` (the download could not save; the element shows nothing, so tell the user).

## What the host still owns

- **Size it.** The widget renders `<ui-du-document-viewer-wc-element>`, which is `display: inline` — give it `display: block` and a height, or it collapses.
- **Its loading/error states are unstyled `<div>`s** (`Loading...`, `Failed to load document artifacts: …`). For your own, fetch with `useDvDocumentArtifacts(sdk, data)` and render the viewer with `artifacts` once ready.
- **What a selection means.** The viewer only reports `{ text, reference }`; writing it into a field, and saving that field, is the app's job.

## Anti-patterns

- **Do not forget `configureDocumentViewerWc()`** or skip staging `public/du-dv-wc` — the viewer stays on `Loading...`, and a green build hides it.
- **Do not build `data` or `passiveReferences` inline in render** — the first refetches the document every render, the second redraws every highlight.
- **Do not reuse a `goToPage` object** to navigate again — pass a new one.
- **Do not expect `instanceId` linking** with the Validation or Classification Station panels — use their own viewer subcomponents for that ([validation-station.md](validation-station.md), [classification-station.md](classification-station.md)).
- **Do not pass a non-PDF `original` without `dom`** — only a PDF renders without one.
- **Do not reach for this widget for a plain PDF attachment** with no DU data — [pdf-viewer.md](pdf-viewer.md) needs no staged bundle.
