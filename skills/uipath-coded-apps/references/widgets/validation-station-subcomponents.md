# Validation Station Subcomponents

The Validation Station widget's **compose-your-own layout**: its panels as separate components, for a screen the all-in-one `ValidationStation` doesn't give you.

Read [validation-station.md](validation-station.md) first. Its install pins, staging, `configureValidationStationWc()` call, peer versions, SDK scopes, save callbacks and report-as-exception rules all apply here unchanged; this file covers only what differs.

## Compose-your-own layout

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

The same staging and `configureValidationStationWc()` setup as the monolithic widget applies (see [validation-station.md § Static Assets](validation-station.md#static-assets--staging-the-web-component)) — the subcomponents come from the same bundle. Peer versions and SDK scopes are identical too.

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

// `task` is already hydrated via tasks.getById(...) — see validation-station.md, "Integration: Web App".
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
    theme: 'light' as const, // also set body class to match — validation-station.md Critical Rule 4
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
        // enableSaveAsDraft) for your own toolbar — see the anti-patterns below. Report works here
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

Runnable end-to-end example (task list + selection + all five subcomponents wired to Submit / Save-draft / Report-exception): the [`document-validation-subcomponents-app` sample](https://github.com/UiPath/uipath-typescript/tree/main/samples/document-validation-subcomponents-app) in the SDK repo. It pins widget 1.1.0, so it still uses the `Compact*` names — rename them as listed under [validation-station.md § Install](validation-station.md#install).

## Anti-patterns

The [validation-station.md anti-patterns](validation-station.md#anti-patterns) apply too. On top of them:

- **Do not import the `Compact*` names on 1.3 or later.** `CompactFieldsForm`, `CompactTableEditor`, `CompactBusinessRules` and `CompactDocTypeField` were renamed with no alias — use `FieldsForm`, `TableEditor`, `BusinessRulesPanel` and `DocumentTypeField`.
- **Do not call `useDuDocumentArtifacts` inside each subcomponent.** Fetch once in the parent and pass the same `artifacts` down, or you refetch the whole document per panel.
- **Do not build the `data` object inline in render.** The hook keys its fetch on identity; an unmemoised `{ ...raw, FolderId }` refetches the document on every render, without end.
- **Do not give more than one subcomponent `sdk`/`data`.** Only `FieldsForm` persists.
- **Do not leave `persistent` on for a static grid.** StrictMode's throwaway unmount calls `forceDestroy()` and the panel renders blank. Use `persistent: false` unless you actually re-parent the subcomponent.
- **Do not give subcomponents different `instanceId`s** and expect them to sync — the shared id is what links the store; mismatched ids leave the panels independent.
- **Do not render `BusinessRulesPanel`/`DocumentTypeField` standalone without hiding the form's built-in copies** (`options.hideBusinessRules` / `hideDocumentTypeField`) — you'll get each panel twice.
- **Do not add your own Submit / Save-draft / Report-exception controls without hiding the form's built-in buttons** (`options.hideSubmitButton` / `hideDiscardButton` / `hideReportAsExceptionButton`, and omit the `enableSaveAsDraft` prop) — `FieldsForm` ships its own action bar, so every action renders twice. The controlled `save` / `discardChanges` props still drive the flows once the built-ins are hidden. (`enableSaveAsDraft` only exposes the built-in draft button; the controlled `save={{ validate: false }}` trigger keeps working via `options.emitDtoStateChanges`.)
