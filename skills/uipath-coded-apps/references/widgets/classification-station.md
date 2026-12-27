# Classification Station Widget

React wrapper around the UiPath Document Understanding **Classification Station** web component — the human-in-the-loop *split and classify* step. Use when a reviewer must confirm or correct how a classifier split a file into documents, and which document type each one is.

Package: [`@uipath/ui-widgets-classification-station`](https://www.npmjs.com/package/@uipath/ui-widgets-classification-station). Full prop/API surface lives in the package README — this file covers only the integration steps that are easy to get wrong inside a Coded App.

## When to Use

- User asks to **review, split, or classify** a Document Understanding file — fix page ranges, merge or split documents, change a document's type.
- App works on `TaskType.DocumentClassification` tasks, whose `task.data` is a `CsContentValidationData` payload (bucket paths + document id).
- App reviews a Flow classification node's output, a `ProcessedDocument` (IXP) — see [Flow documents (IXP)](#flow-documents-ixp).
- **Not for extracted values.** Reviewing the fields extracted from an already-classified document → [validation-station.md](validation-station.md). Showing a DU document with no classification → [document-viewer.md](document-viewer.md).

**Two integration shapes.** The all-in-one `ClassificationStation` (most apps want this), or its two halves — `ClassificationForm` and `ClassificationDocumentViewer` — for a layout of your own. See [Compose-your-own layout: form and viewer](#compose-your-own-layout-form-and-viewer).

## Critical Rules

1. **Peer versions are hard requirements:** `react >= 19.2.0`, `react-dom >= 19.2.0`, `@uipath/uipath-typescript >= 1.5.1`. Verify in `package.json` before installing.
2. **Call `configureClassificationStationWc({ includeFonts: true })` once at startup**, before rendering anything from the package. Without it no custom element is registered and every component renders **nothing** — no error, no empty state. `includeFonts` pulls in Material Icons; leave it off only if the app already loads them.
3. **Stage the bundle at `<app base>/du-cs-wc`** — where the loader looks for it by default. See [Static Assets](#static-assets).
4. **Body needs `light` or `dark` class** for theming. Match it to the `theme` prop.
5. **Reuse the app's own `UiPath` instance** from `useAuth()`. Do not construct a second SDK for the widget.
6. **Required SDK scopes:** `OR.Buckets` (the widget reads the document and classification from a storage bucket, and writes the reviewed classification back). Add `OR.Tasks` when the app completes the task after submit. A Flow `ProcessedDocument` needs other scopes — see [Flow documents (IXP)](#flow-documents-ixp). See [../oauth-scopes.md](../oauth-scopes.md).
7. **Build it as a web app.** The action-schema types the CLI knows carry no classification payload (`ContentValidationData` is the extraction one), so list and open `TaskType.DocumentClassification` tasks from a web app. If the developer insists on an action app, ask how the classification paths reach it before writing anything.
8. **The widget does NOT surface failures.** `onSubmit` / `onSaveAsDraft` receive `(request, result?)` and render no toast; `result` is absent when the widget did not do the write-back itself.
9. **Report-as-exception makes no API call** for a bucket payload. `onReportException(request)` hands the host the reason; persist it with `OrchestratorDuModule.submitExceptionReport(taskId, request.documentId, reason, { folderId })` (needs `OR.Tasks`). That endpoint completes the task itself.
10. **Keep `data`, `artifacts` and `options` stable.** The element compares inputs by reference: a new `classificationResults` (a new `artifacts` or `data`) **replaces the loaded groups wholesale**, discarding unsaved edits, and an inline `options` literal is a change on every render. Hold them in state or `useMemo`.

## Install

From inside the scaffolded app directory:

```bash
npm install @uipath/ui-widgets-classification-station@1.0.2 --save-exact --@uipath:registry=https://registry.npmjs.org
```

If the install fails with `EALLOWREMOTE` (npm 12 behind a company npm mirror), follow [debug.md](../debug.md#npm-install-fails-with-eallowremote-for-an-uipath-package).

Pinned exactly, as the Validation Station widget is (`1.0.2` is the `latest` dist-tag). The widget pins its web component (`@uipath/du-classification-station-wc` `1.0.0`), so it installs with the widget; don't add it to `package.json`.

## Static Assets

The UI is a prebuilt Angular bundle in `@uipath/du-classification-station-wc`, which `configureClassificationStationWc()` loads **at runtime** from `<app base>/du-cs-wc`. Stage it with the staging script from [validation-station.md § Static Assets](validation-station.md#static-assets--staging-the-web-component), wired to `predev` / `prebuild` the same way, with this entry in `BUNDLES` (keep the Validation Station entry only if the app renders that widget too):

```javascript
const BUNDLES = [
  ['@uipath/du-classification-station-wc', 'du-cs-wc'],
];
```

Gitignore `public/du-cs-wc` and exclude it from eslint. The staged bundle is ~17 MB.

**Verify (a green build isn't enough):** `dist/du-cs-wc/` holds `main.js`, `polyfills.js`, `styles.css`, `fonts.css` and `du-assets/`; run the app and check that it renders with glyph icons. Without `du-assets/`, page rendering, thumbnails and translations 404 silently, and pdf.js (loaded from there at run time) shows a load error with a _Retry_ button.

## Key Props

Full table in the package README. Inside a coded app you usually only touch:

| Prop | Required | Notes |
|------|----------|-------|
| `sdk` | Yes* | `UiPath` instance. *Required for self-fetching and the built-in write-back. |
| `data` | Yes* | `CsContentValidationData` — the task's `task.data`. **It must name the folder** (`FolderId` or `FolderKey`); merge the task's `folderId` in when it doesn't. |
| `artifacts` | No | Pre-fetched `CsDocumentArtifacts` from `useCsDocumentArtifacts` / `fetchCsDocumentArtifacts`. Pass `sdk` + `data` as well to keep the built-in write-back. |
| `theme` | No | `'light' \| 'dark' \| 'light-hc' \| 'dark-hc' \| 'future-light' \| 'future-dark'`. Keep in sync with body class. |
| `language` | No | `ClassificationStationLanguage` enum (14 languages). |
| `isReadonly` | No | Renders without editing affordances. |
| `enableSaveAsDraft` | No | Defaults to `true` — offers **Save as draft**. |
| `options` | No | `IClassificationStationOptions` — `hideSubmitButton` / `hideDiscardButton` / `hideReportAsExceptionButton`, `classificationSectionPosition`, `documentViewerOptions`, not-classified group settings, `showCreateNewDocTypeOption`, `enableDocumentReferences`, `emitResultChanges` (feeds `onResultChanged`). Keep the object stable. |
| `save` / `discardChanges` | No | Commands for your own toolbar: `{ validate: true }` submits, `{ validate: false }` saves a draft; `{ value: true }` discards behind the confirmation dialog. Pass a **new object** for every command. |
| `onSubmit` / `onSaveAsDraft` | No | `(request, result?)` — `result` (`{ success, error? }`) only when the widget wrote to `ValidatedClassificationResultsPath` itself. Complete the task here. |
| `onSaveResult` | No | Answers every `save` command — `{ success: false, error }` when the element refused it (an invalid form). |
| `onReportException` | No | `(request, result?)` — reason on `request.exceptionReport.Reason`. No API call for a bucket payload; see Critical Rule 9. |
| `onDirtyChange` / `onSplitClassifications` | No | Unsaved-changes flag (gate a "leave without saving?" prompt on it), and the current split as `{ split: [{ documentTypeId, pageRange }] }`. |

**Where the result goes.** With `sdk` + `data` naming a folder, submits **and** drafts are written to `ValidatedClassificationResultsPath` (the same `.zip` the cloud Classification Station writes, so either reopens the other's work), and the callbacks get `result`. What makes a submit final is the host completing the task. With anything else (e.g. `artifacts` alone) nothing is written: take `request.classification` and persist it yourself — the package exports `submitClassification(sdk, data, request)` and `saveClassificationAsDraft(...)`, which do what the widget would have done.

## Integration: Web App

List `TaskType.DocumentClassification` tasks, **hydrate the selected one with `tasks.getById(...)`** (`getAll()` rows carry no `data`), and render the station.

```typescript
import { useEffect, useMemo, useState } from 'react';
import {
  ClassificationStation,
  ClassificationStationLanguage,
  type CsContentValidationData,
  type CsSaveClassificationRequest,
  type ICsSaveExceptionReportRequest,
  type SaveClassificationResult,
} from '@uipath/ui-widgets-classification-station';
import { OrchestratorDuModule } from '@uipath/uipath-typescript/orchestrator-du-module';
import { Tasks, TaskType } from '@uipath/uipath-typescript/tasks';
import type { TaskGetResponse } from '@uipath/uipath-typescript/tasks';
import { useAuth } from '../hooks/useAuth';

function ClassifyPage({ taskId, folderId }: { taskId: number; folderId: number }) {
  const { sdk } = useAuth();
  const tasks = useMemo(() => new Tasks(sdk), [sdk]);
  const [task, setTask] = useState<TaskGetResponse | null>(null);

  useEffect(() => {
    tasks.getById(taskId, { taskType: TaskType.DocumentClassification }, folderId).then(setTask);
  }, [tasks, taskId, folderId]);

  // Memoised: a new object would refetch, and re-feeding the data discards unsaved edits.
  // The payload must name the bucket's folder; the task's own folder is the one.
  const data = useMemo(() => {
    const raw = task?.data as CsContentValidationData | undefined;
    if (!task || !raw) return null;
    return raw.FolderId != null || raw.FolderKey != null ? raw : { ...raw, FolderId: task.folderId };
  }, [task]);

  const handleSubmit = async (_request: CsSaveClassificationRequest, result?: SaveClassificationResult) => {
    // No result means nothing was persisted — the widget renders no error UI, surface it yourself.
    if (!result?.success || !task) return;
    await task.complete({ type: TaskType.DocumentClassification, action: 'Completed' });
  };

  const handleReportException = async (request: ICsSaveExceptionReportRequest) => {
    if (!task) return;
    // Completes the task server-side — do not call task.complete() afterwards.
    await new OrchestratorDuModule(sdk).submitExceptionReport(
      task.id,
      request.documentId,
      request.exceptionReport.Reason || 'Reported from the Classification Station',
      { folderId: task.folderId },
    );
  };

  if (!data) return null;

  return (
    <ClassificationStation
      sdk={sdk}
      data={data}
      theme="light"
      language={ClassificationStationLanguage.English}
      onSubmit={handleSubmit}
      onReportException={handleReportException}
    />
  );
}

export default ClassifyPage;
```

Register the web component once, in `src/main.tsx`:

```typescript
import { configureClassificationStationWc } from '@uipath/ui-widgets-classification-station';

configureClassificationStationWc({ includeFonts: true }).catch((err: unknown) => {
  console.error('Failed to load the Classification Station web component.', err);
});
```

## Compose-your-own layout: form and viewer

When the station's side-by-side layout doesn't fit — the viewer in a tab, the form in a side panel — render its two halves:

| Export | Renders | Takes | Saves |
|--------|---------|-------|-------|
| `useCsDocumentArtifacts(sdk, data)` | — (a hook) | Fetches the artifacts **once**; returns `{ artifacts, error }`. Feed the same `artifacts` to both | — |
| `ClassificationForm` | The groups, their pages and the actions | `artifacts`, plus `sdk` + `data` for the write-back | Yes — the station's callbacks |
| `ClassificationDocumentViewer` | The document viewer | `artifacts` | Never |

**Link them with one `instanceId`.** With the same value they work as one station: selecting a group or page scrolls the viewer, words selected in the viewer can become a group's reference, and the viewer's page thumbnails show in the form.

```typescript
import {
  ClassificationDocumentViewer,
  ClassificationForm,
  useCsDocumentArtifacts,
  type CsContentValidationData,
} from '@uipath/ui-widgets-classification-station';
import type { UiPath } from '@uipath/uipath-typescript/core';

// `data` is memoised by the caller, as in the web-app example.
function ClassifyWorkspace({ sdk, data, onDone }: { sdk: UiPath; data: CsContentValidationData; onDone: () => void }) {
  const { artifacts, error } = useCsDocumentArtifacts(sdk, data);
  if (error) return <div>Failed to load document: {error}</div>;
  if (!artifacts) return <div>Loading document…</div>;

  const instanceId = `classify-${data.DocumentId}`;
  const fill = { display: 'block', height: '100%', minWidth: 0 } as const;
  return (
    <div style={{ display: 'grid', gridTemplateColumns: '3fr 2fr', gap: 8, height: '100%' }}>
      <ClassificationDocumentViewer
        artifacts={artifacts}
        documentId={data.DocumentId}
        instanceId={instanceId}
        style={fill}
      />
      <ClassificationForm
        sdk={sdk}
        data={data}
        artifacts={artifacts}
        instanceId={instanceId}
        style={fill}
        onSubmit={(_request, result) => result?.success && onDone()}
      />
    </div>
  );
}
```

Must-knows:

1. **Render both from the same parent, in the same render, with the same `artifacts`.** The viewer takes its page order from the form, so it must connect no later than the form: one mounted after its form has loaded never finishes loading. Don't put either behind its own state (a tab that renders it later, a second fetch).
2. **`instanceId` is read once**, when the element is created. To remount the pair on the same document, use a fresh id — a removed element still answers the old one for a moment.
3. **Only the form gets `sdk` + `data`.** The viewer never saves; given them, it only fetches the document a second time.
4. **Size them.** Both render `display: inline` custom elements — give each a block box with a height (the `fill` style above).
5. **The "full station only" options** (`classificationSectionPosition`, the area width ones, `enableUserPreferences`) do nothing on the two halves.

## Flow documents (IXP)

A Flow classification node emits a `ProcessedDocument` (`type: "Classification"`, an IXP taxonomy and result inline, `metadata` naming the run) instead of a `CsContentValidationData`. Name the representation and pass it as `processedDocument`:

```typescript
<ClassificationStation<'ixp'>
  sdk={sdk}
  processedDocument={processedDocument}
  onSubmit={(_request, result) => result?.processedDocument && completeTask(result.processedDocument)}
/>
```

1. **Scopes:** `Traces.Api` (the run's spans and the review record), `OR.Buckets.Read` (the document, via ECS) and `OR.Users.Read` (ECS checks the reviewer's folder permissions). No `OR.Buckets` write.
2. **Saves go to the producing span, not a bucket.** Submit, draft **and** report-as-exception are recorded as span feedback, and every callback gets `result`. The next load opens on the saved draft.
3. **Complete the task with `result.processedDocument`**, verbatim, even when `result.success` is `false` — a failed record write must not block the review.
4. **`ClassificationForm` and `ClassificationDocumentViewer`** take `processedDocument` too; pre-fetch for both with `useClassificationProcessedDocumentArtifacts(sdk, processedDocument)`.
5. **A payload it can't classify** (wrong `type`, no document types, missing `metadata`) renders `Cannot classify this ProcessedDocument: <reason>.` with no API call. If `data` and `processedDocument` are both passed, `data` wins.

Persisting yourself, and the record format: package README § IXP.

## What the host still owns

- **Size it.** `ClassificationStation` renders `<ui-du-classification-station-standalone-wc-element>`, which is `display: inline`; give it `display: block` and a height (match the `-persistent-element` variant too if you set `persistent`).
- **Its loading/error states are unstyled `<div>`s** (`Loading...`, `Failed to load document artifacts: …`). For your own states, fetch with `useCsDocumentArtifacts` and render the widget once `artifacts` is ready.
- **Keyboard shortcuts act only in the element they are pressed in** — a linked form and viewer each answer their own keys.

## Anti-patterns

- **Do not forget `configureClassificationStationWc()`** or skip staging `public/du-cs-wc` — every component renders nothing, and a green build hides it.
- **Do not build a classification review as an action app** without asking how its payload arrives — see Critical Rule 7.
- **Do not build `data`, `artifacts` or `options` inline in render.** Re-feeding the data discards the reviewer's edits, and the element sees an inline `options` literal as a change on every render.
- **Do not pass a `tasks.getAll()` row straight into the widget.** Rows omit `data`; hydrate with `tasks.getById(id, { taskType: TaskType.DocumentClassification }, folderId)`.
- **Do not complete the task on an absent `result`.** `if (!result?.success) return;` — no `result` means nothing was written.
- **Do not complete the task after `submitExceptionReport`** — the endpoint already completed it.
- **Do not show your own Submit / Discard / Report buttons next to the built-in ones.** Hide them with `options.hideSubmitButton` / `hideDiscardButton` / `hideReportAsExceptionButton`, drive the flows with `save` / `discardChanges`, and read `onSaveResult` for refused saves.
- **Do not mount `ClassificationDocumentViewer` after its `ClassificationForm`** (lazy tab, separate fetch) — the viewer never finishes loading.
- **Do not reuse an `instanceId` to remount a pair** on the same document — use a fresh one.
- **Do not pass a Flow `ProcessedDocument` as `data`**, or render it without `<'ixp'>` — pass it as `processedDocument`, see [Flow documents (IXP)](#flow-documents-ixp).
