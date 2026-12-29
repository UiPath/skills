# Extract document review

*App files: [assets/templates/extract-document-review/](../assets/templates/extract-document-review/). Needs Node.js 20 or later and npm. Signs in to nothing, calls no UiPath service.*

After annotating a local dataset folder ([extract-document-annotate.md](extract-document-annotate.md#a-local-dataset-folder)), a person checks the values you flagged in a local web app built on Validation Station. The app lists your flags as review notes, opens each document with only the flagged fields listed, and writes the reviewer's results beside the dataset folder. While the reviewer works, you can open a document or a value in their page; afterwards, read what they changed.

## The workspace

The app serves one folder, the workspace: the dataset folder and everything written beside it.

| Path | Written by | Holds |
|---|---|---|
| `dataset/` | The dataset | `manifest.json`, `schema.json`, `documents/`, `annotations/` |
| `digitization/<documentId>/dom.json` | You, when digitizing | Each word's box, for the document viewer |
| `digitization/<documentId>/text.txt` | You, when digitizing ([A local dataset folder](extract-document-annotate.md#a-local-dataset-folder)) | The text the layout's word offsets index |
| `review/<documentId>.json` | You ([Flag values for review](extract-document-annotate.md#flag-values-for-review)) | Your flags |
| `drafts/<documentId>.json` | The app | A review saved as a draft |
| `validated/<documentId>.json` | The app | A submitted review and what it changed |

## Start the app

<!--skill-flavor:review-app-start:start-->
1. Copy each template file to its path in a new `review-app/` folder beside the workspace, never inside `dataset/`:

   | Template | Path in `review-app/` | Holds |
   |---|---|---|
   | `package-template.json` | `package.json` | Dependencies, both Validation Station packages at exact versions. `npm run dev` first copies the web component into `public/du-vs-wc` |
   | `index-template.html` | `index.html` | The page |
   | `vite.config-template.ts` | `vite.config.ts` | Dev server and review API: reads the workspace, writes the reviewer's results, relays your commands |
   | `App-template.tsx` | `src/App.tsx` | Review notes, document list, the station |
   | `index-template.css` | `src/index.css` | Styles |

2. Run `npm install` in `review-app/`.
3. Start the dev server and leave it running while the reviewer works:

   ```bash
   REVIEW_WORKSPACE="<WORKSPACE>" npm run dev
   ```

4. Give the user the URL the server prints (`<APP_URL>`; `http://localhost:5173` unless that port is taken). The app runs only on this machine.
<!--skill-flavor:review-app-start:end-->

The page opens the first document that has flags. When you rewrite a document's annotation or flags, the page reloads it, unless the reviewer has unsaved edits; then it asks them to save or discard first.

## What the reviewer sees

- **Review notes**: one card per flag, with its `reason`, `readings` and page. Clicking a card selects the value in the station.
- **Flagged fields** (default) lists only the flagged fields, on every record of their group. **All fields** lists everything.
- A `"records": true` flag opens each record's first field unconfirmed, so the reviewer sees which records the group holds.
- **Save** writes a draft. **Submit** writes `validated/<documentId>.json` and opens the next document to review.

## While the reviewer works

The review API runs at `<APP_URL>/api`:

```bash
curl -s "<APP_URL>/api/documents"
curl -s -X POST "<APP_URL>/api/commands" -H "Content-Type: application/json" \
  -d '{"type": "focus", "documentId": "<DOCUMENT_ID>", "pointer": "/<GROUP>/<ROW>/<FIELD>"}'
```

- `GET /api/documents` lists each document with its status (`empty`, `annotating`, `ready`, `draft` or `reviewed`), its flag count and, once reviewed, how many values the reviewer changed.
- `POST /api/commands` sends a command to every open page of the app. `pointer` is a value's pointer in `output`, as in your flags.
  - `{"type": "open", "documentId": "<DOCUMENT_ID>"}` shows a document.
  - `{"type": "focus", …, "pointer": "<POINTER>"}` shows a document and selects a value. A pointer to an empty field selects its "Not extracted" box. In **Flagged fields**, a field the view hides cannot be selected: focus a flagged field, or ask the reviewer to switch to **All fields**.
  - `{"type": "set", …, "pointer": "<POINTER>", "value": "<VALUE>"}` changes a value and leaves it unconfirmed. Write a monetary value with its currency code: `"<AMOUNT> <CURRENCY_CODE>"`. A set on an empty field fails, because the station needs a box on the page for a new value: write that value in the annotation file instead, and the page reloads it.

## Read the corrections

`validated/<documentId>.json` holds the reviewer's `output` and `attribution`, `reviewedAt`, and `changes`: one entry per value the reviewer changed, with `pointer`, your value (`agent`), theirs (`reviewer`) and `flagged`, whether one of your flags covered it.

1. Report each document's changes, unflagged ones first: those are values you got wrong without knowing it.
2. Leave `dataset/annotations/` unchanged unless the user asks to keep the reviewed values. Then copy each validated `output` and `attribution` into its annotation file, keeping the file's other keys, and run [Check before upload](extract-document-annotate.md#check-before-upload) again.

## Change the app

The copy in `review-app/` is yours to change for the task: a column, a filter, another command. Keep these workarounds for Validation Station's limits; the code comments say why:

1. `withCellWords` in `vite.config.ts`: without it, table words cannot be hovered, clicked or boxed.
2. The flagged view's `SelectedFieldIds` filter, not "Hide confirmed": editing a value confirms it.
3. `valueIndex: -1` for an empty field or group.
4. The exact versions of `@uipath/ui-widgets-validation-station` and `@uipath/du-validation-station-wc`: their API has changed in a minor release.

## Unsupported Capabilities

Recognize the request, give the response, stop. Do not look for another command.

| Request | Response |
|---|---|
| Let other people review from their own machines | The app runs only on this machine and reads local files. Sharing it needs a deployed Coded Web App with sign-in and a storage bucket for the files; the `uipath-coded-apps` skill builds those |
| Review a Flow node's test documents in this app | Review them in the node's annotation editor. This app serves a local dataset folder only |
| Change a field, a group or the taxonomy during review | Not part of review. Use [extract-document-taxonomy.md](extract-document-taxonomy.md) |

## Evidence boundary

A submitted review proves only that the reviewer opened the document and submitted it. Every value they did not change is still your value, and a review in **Flagged fields** showed them only the flagged fields. Say which documents were reviewed, and that an unchanged value is not a confirmed one.
