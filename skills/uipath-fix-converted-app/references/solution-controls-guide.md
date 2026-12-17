# Validation Station and Multi File Uploader

The two controls only a Solution app has. Both are converted; what follows is where their
behaviour lives, because it is spread over the component, the runtime and the workflow.

**Validation Station** — `UiValidationStation` in `src/components/ui/ui-validation-station.tsx`,
built on `@uipath/ui-widgets-validation-station`. The web component itself is copied out of
`node_modules` into `du-vs-wc`: by `npm run stage-du-wc` (the `stage-du-wc.mjs` script of the project), which runs
before every `npm run dev` and `npm run build`, or, in a project converted in Studio Web, by a
`vite-plugin-static-copy` entry in `vite.config.ts`. A station that never appears usually means
those files are missing — on a developer machine run the script, or `npm install` first.

- Its **data source** is the `ContentValidationData` of the current record — the document's
  id and bucket — bound in `<Page>.tsx` or set from a workflow (`Controls.<Page>.<Station>.DataSource`).
- Its **companion app variable** (`stationVar`, the variable Apps created for the control)
  holds `Taxonomy`, `ExtractionResult`, `SelectedDocumentType`, `SelectedField` and
  `BusinessRules`; the first four are mirrored onto the control, so `Controls.<Page>.<Station>.SelectedField`
  reads the same thing. Every expression about the station reads this variable.
- The **workflow commands** — Save Validation Control State, Set Validation Control Field
  Focus, Set Validation Control Field Value — are `validationSave`, `validationFocusField` and
  `setValidationField` in `src/lib/runtime.ts`, addressed to the station by its variable, each
  with the robot activities' own 30-second timeout. Save
  writes the document's `output.zip` in its bucket folder; the file's timestamp in the bucket
  is the server-side proof that a save happened, whatever the UI said.
- **Read-only** (`Disabled`) is the widget's `isReadonly`; a disabled station is dimmed
  (`data-disabled`) and takes no edits. Apps never enables save-as-draft, and neither does this.
- A document that cannot be loaded is reported in the console as
  `[uiapp-convert] the Validation Station could not load document …` and the station shows its
  error state; see [first-run-guide.md](first-run-guide.md) for the two usual causes.

**Multi File Uploader** — `UiMultiFileUpload` in `src/components/ui/`. The control itself only
collects files into a `list:File` value; what happens to them is the workflow's: in Apps the
recipe is a For Each over the files with an Upload Storage File whose destination path is
the full path including the file name, and that becomes a loop over `storageUpload` in the
handler. An upload that "does nothing" is therefore the handler, the bucket name or the
folder, not the control. The control has no upload progress of its own in Apps either.
