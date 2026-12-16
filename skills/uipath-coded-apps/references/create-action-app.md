# Create a UiPath Coded Action App

Scaffold a production-ready React form rendered in UiPath Action Center for a Maestro or Agent workflow.

<!--skill-flavor:host-scope:start-->
<!--skill-flavor:host-scope:end-->
## What Is a Coded Action App?

When an automation creates a human task (via `CreateAppTask` RPA activity/Maestro `User Task`/Agent `Escalation`/Flow `HITL node`), the assigned action app is rendered in Action Center for the reviewer. The app:
- Receives input data from the automation (inputs are read-only)
- Collects inout and output data from the reviewer (inouts are pre-populated and editable and outputs are filled in by the reviewer)
- Submits with an outcome button (e.g., Approve, Reject)

The data contract is defined in `action-schema.json`.

For Document Understanding review forms, use [widgets/validation-station.md](widgets/validation-station.md) instead of generated `src/components/Form.tsx`; ask what to do with its nonfunctional **Report as exception** button before writing it. For DU split & classify review, build a web app with the **Classification Station widget** — no action-schema type carries a classification payload; see [widgets/classification-station.md](widgets/classification-station.md). For display-only PDFs beside the form, use [widgets/pdf-viewer.md](widgets/pdf-viewer.md).

## Pre-flight: Collect Required Information

Ask questions one at a time, in order; write no files until all answers are collected. Q1 is derived, not asked; skip Q2 when already answered.

### Q1 — App name

Use the request's name; otherwise derive a short one (for example, `loan-review-app`). The name must match `^[a-z][a-z0-9]*(-[a-z0-9]+)*$` (lowercase kebab-case): convert one that does not. It is the folder and app URL name; if a folder of that name already exists where the app will go, and the user did not ask you to build the app in that folder, choose another. Before first publish it must also be free across the org ([pack-publish-deploy.md § New App or Update](pack-publish-deploy.md#new-app-or-update)). Store as `<app-name>`.

### Q2 — Use case

Ask:
> "What do you want this action app to do? Describe the use case — what the reviewer sees, what data it works with, and where that data comes from."

Store the answer. Do not deduce services until Q4, after confirming the schema; the contract, especially document/file modeling, determines services.

### Q3 — Action schema

Collect the data contract for this app. Ask field-by-field. Do not generate files until the schema is confirmed.

#### Field types reference

The **authoritative** list of supported types/formats and structural rules lives in one place — the validator script [scripts/validate-action-schema.js](../scripts/validate-action-schema.js), which mirrors the UiPath CLI's own schema validator. Run `node scripts/validate-action-schema.js --show-types` for the current type list. The table below is a quick authoring summary; the validator is the source of truth.

| Type | Notes |
|------|-------|
| `string` | Optional `format: "uuid"` or `format: "date"` (`format` is allowed on `string` only) |
| `number` | Floating-point |
| `integer` | Whole numbers only |
| `boolean` | `true` / `false` |
| `array` | Must specify `items` (element type). Nested arrays not supported |
| `object` | Must specify nested `properties` (record of further fields, each following the same rules) |
| `file` | A file reference from the automation. In task data the field's value is an **object whose root member is `ID`** (the attachment id), i.e. `formData.<field>.ID`. Fetch the file with the TypeScript SDK `AttachmentsService.getById(formData.<field>.ID)` |
| `ContentValidationData` | A Document Understanding validation payload. Use this type, **not** `object` with the members inlined. See [widgets/validation-station.md](widgets/validation-station.md) |

Every field also supports an optional `description` string.

**Root field names share one scope.** A root field name may appear only once across `inputs`, `outputs`, `inOuts`, and `outcomes` — all become members of one generated action class, and the Apps service rejects a first publish that reuses one (HTTP 400: `The action schema uses the same property name more than once: 'status' in inputs and outputs`). Nested names only need to be unique under their own parent (`turnover.entries` and `cost.entries` are fine). When collecting fields:
- Field the automation pre-fills and the reviewer edits → one `inOuts` field, never the same name in `inputs` and `outputs`.
- Field name equals an outcome button name (output `Approve` + outcome `Approve`) → rename the field (e.g. `approvalNote`).

For each field collect: **name** (camelCase), **type**, **required** (yes/no), optional **description**, optional **format** (if type=`string`), the **items type** if type=`array`, and the nested **properties** if type=`object`.

#### Q3-doc — Document / file handling (whenever the use case involves a file, document, or storage bucket)

If the use case (Q2) involves **any** file, document, or attachment — displaying it, downloading it, or otherwise handling it — **ask explicitly how the file reaches the app — do not assume.**

> **Critical — "from a storage bucket" is NOT a decision.** A request like *"load a PDF from a storage bucket"* does **not** mean the user chose the bucket-reference path. **Both** options below use storage buckets internally — a direct **file input** uses an *internal* storage bucket that is hidden from the user (the SDK manages it via Attachments), while a **filePath input** points at an *existing* file in a bucket the user manages. Because the phrasing is ambiguous, you MUST clarify every time; never let the words "storage bucket" short-circuit the question.

Ask:
> "How does the file reach this app — both use storage buckets under the hood, so I need to know which:
> 1. **Direct file input** — the automation hands the file input to the task.
> 2. **File path (string) input** — you pass the path/name of a file that already lives in a Storage Bucket you manage, and the app reads it from there.
> 3. **Data Fabric attachment** — the file is an attachment on a Data Fabric entity record."

Record:

| Answer | Schema | Services | Fetch |
|---|---|---|---|
| Direct file input | One `type: "file"` field with task-data ID | Attachments | `AttachmentsService.getById()` (TypeScript SDK) |
| File path | `type: "string"` path, plus bucket-name `string` if not fixed | Buckets | `bucketService.getReadUri()`; see the PDF viewer step |
| Data Fabric attachment | `type: "file"`, or entity-defined string attachment ID | Entities (Data Fabric) + Attachments | Entity record, then attachment |

#### Q3a — Input fields

Ask:
> "How many INPUT fields does this form have? (Read-only data passed in from the automation — e.g., applicant name, loan amount.) Enter 0 if none."

For each input field ask:
> "Input field [N]:
> - Name (camelCase):
> - Type (`string` / `number` / `integer` / `boolean` / `array` / `object` / `file`):
> - Required? (`yes` / `no`):
> - Description (optional, press Enter to skip):
> - *(if type=`string`)* Format? (`uuid` / `date` / none):
> - *(if type=`array`)* Items type (cannot be `array`):
> - *(if type=`object`)* Define nested properties now? (describe them one by one):"

#### Q3b — Output fields

Ask:
> "How many OUTPUT fields does this form have? (Fields the reviewer fills in — e.g., review notes, risk rating.) Enter 0 if none."

Same sub-questions as Q3a.

#### Q3c — InOut fields

Ask:
> "How many INOUT fields does this form have? (Pre-populated but editable by the reviewer.) Enter 0 if none."

Same sub-questions as Q3a.

#### Q3d — Outcomes

Ask:
> "What are the outcome buttons for this task? Enter comma-separated names (e.g., `Approve, Reject, Escalate`)."

Each outcome is a `string` property in `outcomes`.

#### Q3e — Hidden fields

Ask:
> "Are there any fields that should NOT be shown as form inputs (e.g., internal IDs passed silently)? If yes, list names comma-separated. Press Enter to skip."

Include hidden fields in `action-schema.json` and `FormData`, but omit them entirely from JSX.

#### Validate the schema (required before proposing it)

Validate every `action-schema.json` written or edited—before proposing and again after writing—in interactive, non-interactive, direct-write, and existing-app modes. Run for at most 3 rounds, fixing every `path: message`:

```bash
node <skill-dir>/scripts/validate-action-schema.js <path-to-action-schema.json>
# or pipe it:  echo '<schema-json>' | node <skill-dir>/scripts/validate-action-schema.js -
```

Exit `0` is valid. Exit `1` reports unsupported types, non-`string` `format`, missing array `items`, nested arrays, missing/malformed sections, or shared root names. If errors remain after 3 rounds, show them and ask how to proceed. Never propose, write, or report completion for an `action-schema.json` that has not passed the validator in this session.

For an existing published app whose shipped schema has shared root names, do not rename them. Run with `--upgrade`: shared names become warnings (exit `0`), matching service behavior when publishing a new version or upgrading its solution. Never use `--upgrade` for a new app, first publish, Web app republished as Action app, or fresh solution install; those still fail with HTTP 400.

#### Confirm the schema
Once it validates, show the complete `action-schema.json` and explain the structure:
- All four sections (`inputs`, `outputs`, `inOuts`, `outcomes`) always present — use `"properties": {}` for empty sections.
- Each section has `"type": "object"` and a `properties` map.
- `array` fields include an `items` object with its own `type`.
- `object` fields include a `properties` map of nested fields.
- `format` and `description` appear only when provided.

Ask:
> "Does this look correct? Reply ok to continue, or tell me what to change."

### Q4 — UiPath services & authentication

Now deduce whether the app needs UiPath platform services, using **both** the use case (Q2) **and** the confirmed action schema (Q3) — especially the document-handling choice. Do **not** ask the user to pick from a list — infer.

Treat the app as needing UiPath services if it references anything covered by the SDK reference files in this folder — e.g. Data Fabric / Entities / ChoiceSets, Storage Buckets, Orchestrator (Assets, Queues, Processes, Tasks), Maestro Processes / Instances / Incidents, Cases, or Conversational Agent. Reading or writing files, querying entity records, starting processes, fetching assets/queue items, or AI chat all imply SDK services. In addition, from Q3-doc:
- a `file`-typed field implies the **Attachments** service
- a storage-bucket file path implies **Buckets**
- a Data Fabric attachment implies **Entities + Attachments**

If the deduction surfaces **Storage Buckets** and Q3-doc was not already asked for that file, go back and ask the file-input-vs-bucket-reference question now — never assume a bucket reference without confirming.

**If you deduce one or more services:**
1. Read [oauth-scopes.md](oauth-scopes.md) to map the deduced services to their required scopes.
2. Confirm the services with the user before proceeding:
   > "Based on your use case and schema, this app needs these UiPath services: `<services>`, which require OAuth scopes: `<scopes>`. Reply ok to use these, or tell me what to change."
3. After confirmation, proceed to Q4a.

**If you cannot deduce any UiPath service**, confirm and skip to Q5:
> "I don't see any UiPath platform services needed here, so no External Application client ID is required. The app will use only `@uipath/coded-action-app`. Reply ok, or tell me if it does need to call a UiPath service."

#### Q4a — Environment (only if SDK needed)

Ask:
> "Which UiPath environment are you targeting? `cloud` (`cloud.uipath.com`), or paste your portal URL if you use a different host."

Map `cloud` to `https://cloud.uipath.com`; map Custom to the supplied portal URL verbatim, origin only and without a path. Store as `<cloud-host>`. Do not default it: it selects the External-App org/environment and is passed as Q4b's required redirect URI. It is not the deployed authentication URI, which is the `.../actions_` URI below.

#### Q4b — Client ID (only if SDK needed)

Ask:
> "Do you have an existing OAuth External Application client ID?
> It needs these scopes: `<deduced-scopes>`
>
> - If yes, paste it
> - If no, say **\"create one\"** and I'll create it via the `uip admin` CLI"

For **create one**, read [oauth-client-setup.md](oauth-client-setup.md), confirm `uip` authentication, and run:

```bash
uip admin external-apps create "<app name>" \
  --non-confidential \
  --user-scope "<deduced-scopes>" \
  --redirect-uri "<cloud-host>" \
  --output json
```

`--redirect-uri` is required by the CLI, so pass `<cloud-host>` to satisfy it — but it is not the URI the deployed app authenticates with. That one is `https://<host>/<orgId>/<tenantId>/actions_`, where `<orgId>`/`<tenantId>` are **GUIDs, not the org and tenant names in the address bar**; it must be registered on the External Application, and while it is usually added on first deploy, confirm it — a missing or name-based entry fails with `invalid_request` / `Invalid redirect_uri`. The External App is otherwise needed for its client ID and scopes (written to `uipath.json`). Parse `id` from the response as the client ID. On `403` / no auth, use the [Manual portal fallback](oauth-client-setup.md#manual-portal-fallback).

Store the resulting client ID as `<client-id>`.

### Q5 — Form layout

Ask:
> "Describe any layout or style preferences — visual arrangement, colour/brand, copy. Press Enter to use the polished default layout (gradient header, sectioned cards, sticky action footer, light/dark theme)."

Layer the answer over the default; Enter uses it adapted to the schema.

## Project Scaffolding

After collecting all answers, scaffold the project. **[assets/templates/action-app-template.md](../assets/templates/action-app-template.md) is the default inspiring layout** — build from it. It provides the complete baseline: the `src/index.css` design system (light/dark tokens, fonts, blue gradient accent), `src/App.tsx` + `src/App.css` (`app-shell`), `src/main.tsx`, `vite.config.ts`, `src/uipath.ts`, and a `Form.tsx` / `Form.css` with an animated gradient header, sectioned cards, and a sticky outcome footer.

> **Default layout rules:**
> 1. **Default `Form` is form-only — no document/PDF tab.** Only add the optional `DocumentTab` (PDF viewer step) when the use case requires showing a document.
> 2. **Adapt the schema-specific parts** — `FormData`, defaults, labels, sections, formatting, outcome buttons — to the confirmed `action-schema.json`.
> 3. **Customer instructions (Q5) always win.** Layer the user's requested colours, layout, copy, and structure on top of this baseline; fall back to the baseline only where they gave no direction.
> 4. **CSS ships as files — copy, don't retype.** The four stylesheets live as real files under [assets/templates/action-app/](../assets/templates/action-app/). Copy them byte-for-byte into the project; never regenerate them from memory. Byte-exact copying is what makes the default UI identical across every scaffold.
> 5. **Customization is token-first.** Satisfy colour/brand/font/radius requests by editing the design tokens in `src/index.css` (`:root` / `body.dark`) **only** — leave the component stylesheets untouched. Edit `Form.css` / `DocumentTab.css` only for **structural** changes the tokens can't express.

The sections below describe the schema-driven adaptations; copy the CSS files verbatim (per rules 4–5) and copy the small TS scaffolding (`main.tsx`, `vite.config.ts`, `App.tsx`) from the template for the parts they don't override.

<!--skill-flavor:scaffold-commands:start-->
The app is in a solution when the working folder or an ancestor contains `.uipx`; follow exactly one block.

**Standalone** (no `.uipx`): run this as one command:

```bash
npx --yes create-vite@latest <app-name> --no-interactive --template react-ts && node -e "require('fs').existsSync('<app-name>/src/main.tsx')||(console.error('SCAFFOLD_NOT_REACT'),process.exit(1))" && echo SCAFFOLD_OK
```

Do not install until `SCAFFOLD_OK` prints (Critical Rule 20); on failure follow [create-web-app.md](create-web-app.md) Step 3.2. The install below `cd`s into `<app-name>`; every step after it runs from inside that directory.

```bash
cd <app-name> && npm install @uipath/coded-action-app --@uipath:registry=https://registry.npmjs.org
```

If SDK services are needed (solution app: also declare resources and reach them by handle per [solution-resources-guide.md](solution-resources-guide.md)):

```bash
npm install @uipath/uipath-typescript --@uipath:registry=https://registry.npmjs.org
```

In a solution, from the solution folder run:

```bash
uip codedapp init ./<app-name> --type Action --output json
```

Check `Data.Files` as in create-web-app.md Step 3.2. If it has `source/src/main.tsx`, run only its `SCAFFOLD_OK` check. If it has `source/dist/index.html`, replace the placeholder with:

```bash
npx --yes create-vite@latest <app-name>/source --no-interactive --overwrite --template react-ts && node -e "require('fs').existsSync('<app-name>/source/src/main.tsx')||(console.error('SCAFFOLD_NOT_REACT'),process.exit(1))" && echo SCAFFOLD_OK
```

Do not install before the check prints `SCAFFOLD_OK`; on failure follow the *In a solution* recovery in [create-web-app.md](create-web-app.md) Step 3.2. From `<app-name>/source`, run:

```bash
cd <app-name>/source && npm pkg set name=<app-name> && npm install @uipath/coded-action-app --@uipath:registry=https://registry.npmjs.org
```

If SDK services are needed, also run the `@uipath/uipath-typescript` install above.

On init's starter, first remove the starter files § Generated Files replaces, so each is written fresh rather than read first (as create-web-app.md Step 3.4 does): `rm -f vite.config.ts src/main.tsx src/App.tsx src/uipath.ts`, plus `uipath.json` when SDK services are needed.

For a solution, the § Generated Files root is `<app-name>/source/` except `action-schema.json`, which belongs at `<app-name>/` beside `project.uiproj`; write and validate the confirmed schema there over init's starter. `uip solution pack` ships that copy. If running `uip codedapp push` from `source/`, also copy it to `<app-name>/source/action-schema.json` and edit both together. Deploy with the solution (`uip solution pack`, then `publish` and `deploy`, per [/uipath:uipath-solution](/uipath:uipath-solution)), not § Deploy Action App; init `--type Action` already makes it a Coded Action app.
<!--skill-flavor:scaffold-commands:end-->

## Generated Files

### `action-schema.json`

Write the confirmed schema (the one that passed [scripts/validate-action-schema.js](../scripts/validate-action-schema.js) in Q3) to the project root. Re-run the validator on the written file as a final check. Example:

```json
{
  "inputs": {
    "type": "object",
    "properties": {
      "applicantName": { "type": "string",  "required": true,  "description": "Full name" },
      "loanAmount":    { "type": "number",  "required": false },
      "applicationId": { "type": "string",  "required": true,  "format": "uuid" },
      "submittedAt":   { "type": "string",  "required": false, "format": "date" },
      "documentIds":   { "type": "array",   "required": false, "items": { "type": "string" } },
      "contract":      { "type": "file",    "required": false, "description": "Loan contract document" },
      "metadata":      {
        "type": "object", "required": false,
        "properties": {
          "source": { "type": "string", "required": false }
        }
      }
    }
  },
  "outputs": {
    "type": "object",
    "properties": {
      "reviewerNotes": { "type": "string",  "required": false },
      "riskScore":     { "type": "integer", "required": true }
    }
  },
  "inOuts": {
    "type": "object",
    "properties": {}
  },
  "outcomes": {
    "type": "object",
    "properties": {
      "Approve": { "type": "string" },
      "Reject":  { "type": "string" }
    }
  }
}
```

### `src/uipath.ts`

Copy the without-/with-SDK setup verbatim from the `src/uipath.ts` section of [../assets/templates/action-app-template.md](../assets/templates/action-app-template.md), uncommenting only used service exports such as `Entities` or `Attachments`. **NEVER call `sdk.initialize()` in an action app** (Critical Rule 17): construct `new UiPath()` with no args and no `.env`, use it directly, and let Action Center inject authentication; `sdk.initialize()` starts interactive PKCE and cannot complete in the iframe.

### `uipath.json` (only if SDK services are needed)

Write it only at the project root when Q4 deduces services, keeping it synchronized:

```json
{
  "scope": "<scopes>",
  "clientId": "<client-id>"
}
```

Without services, do not write it; use only `@uipath/coded-action-app`.

### `src/index.css`, `src/App.css`, `src/main.tsx`

- `src/index.css` — copy [assets/templates/action-app/index-template.css](../assets/templates/action-app/index-template.css) byte-for-byte. Carries the design system (light/dark tokens, fonts, accent palette). For brand/colour/font requests, edit the `:root` / `body.dark` token values **here** (token-first rule) — do not touch component CSS.
- `src/App.css` — copy [assets/templates/action-app/app-template.css](../assets/templates/action-app/app-template.css) byte-for-byte (`app-shell` wrapper; no changes).
- `src/main.tsx` — copy verbatim from the template's `src/main.tsx` section (Vite entry that imports `index.css`).

### `src/App.tsx`

Copy verbatim from the template's [`src/App.tsx` section](../assets/templates/action-app-template.md). It owns theme state and `app-shell`: task theme calls `onInitTheme`, the header calls `onToggleTheme`, and one effect syncs `<body>`.

### `src/components/Form.tsx`

Start from the template Form and adapt it to the schema using these rules. `FormData` has one property per input/output/inout. Defaults: `string`→`string`/`''`; `number` and `integer`→`number`/`0`; `boolean`→`boolean`/`false`; `array`→`<itemsType>[]`/`[]`; `object`→named nested interface or `Record<string, unknown>`/`{}`; `file`→`{ ID: string }`/`{ ID: '' }`. File IDs are `formData.<field>.ID`, passed to `AttachmentsService.getById()`; never treat file values as strings or URLs. Use `const defaultFormData: FormData = { ... }`.

Without SDK import `codedActionAppService` from `../uipath`; with SDK add named used service instances; always import `Theme` from `@uipath/coded-action-app` (`MessageSeverity` is also exported). Call `codedActionAppService.getTask()`, `.completeTask()`, `.setTaskData()`, and `.showMessage()` directly; call SDK services through named imports. Always include:

```typescript
const isDarkTheme = (theme: Theme): boolean =>
  theme === Theme.Dark || theme === Theme.DarkHighContrast;
```

`Form` receives `darkTheme: boolean` and `onToggleTheme: () => void`; render the template's `.theme-toggle` in the header's `.review-header__actions`, beside the read-only badge, calling `onToggleTheme` and swapping sun/moon icons. Initialize with `onInitTheme(isDarkTheme(task.theme))`.

Always initialize by merging task data over defaults because first `getTask().data` contains inputs and inOuts, never outputs:

```typescript
const [isReadOnly, setIsReadOnly] = useState(false);

useEffect(() => {
  codedActionAppService.getTask().then((task) => {
    const merged = task.data
      ? { ...defaultFormData, ...(task.data as Partial<FormData>) }
      : defaultFormData;
    setFormData(merged);
    setIsReadOnly(task.isReadOnly);
    onInitTheme(isDarkTheme(task.theme));
  });
}, [onInitTheme]);
```

Merge over explicit `defaultFormData`, not `prev`. Capture `folderId` only for folder-scoped Orchestrator services (Buckets, Assets, Queues, Processes, Jobs) or optionally Data Fabric/Entities: add `const [folderId, setFolderId] = useState<number | null>(null);` and `setFolderId(task.folderId)` in `.then()`. Attachments are not folder-scoped; omit it for Attachments-only/no SDK. In solutions, use declared resource handles per [solution-resources-guide.md](solution-resources-guide.md).

**Change handlers** — see the template's `Form.tsx` for the implementation. Two non-obvious rules:
1. **Every edit must call `codedActionAppService.setTaskData(updated)`** after `setFormData` so Action Center persists in-progress data — not a generic React pattern.
2. **Parse `number`/`integer` fields to a number** (`Number(value)`, guarding `''`/`NaN`); never bind them to a string-only handler, or the value stays a string and breaks `Number.isFinite`/numeric validation and any arithmetic.

**Outcome handlers** — one `async` function per outcome:

```typescript
const handle<OutcomeName> = async () => {
  await codedActionAppService.completeTask('<OutcomeName>', formData);
};
```

The second argument replaces all task data: always pass full `formData`, never `{}` or a partial object; preserve unedited fields. Render read-only inputs as `<input readOnly value={formData.<name>} />`; editable string inouts/outputs as `<input value={formData.<name>} onChange={handleTextChange} readOnly={isReadOnly} />`; editable numeric inouts/outputs as `<input type="number" value={formData.<name>} onChange={handleNumberChange} readOnly={isReadOnly} />`; outcomes as `<button onClick={handle<Name>} disabled={!isFormValid}>`. Omit hidden fields from JSX while retaining them in interface, defaults, and submissions. `isFormValid` must be `false` when `isReadOnly` or any required visible output/inout is empty.

### `src/components/Form.css`

Copy [assets/templates/action-app/form-template.css](../assets/templates/action-app/form-template.css) byte-for-byte. It supplies `.review-header`, `.form-section`, `.form-title`, `.form-grid`, inputs, `.form-buttons`, `.outcome-btn`, and animations. Edit only for structural Q5 changes; put color/brand/font changes in `index.css` tokens.

### PDF viewer (when displaying PDF documents)

Use this section whenever displaying a PDF from a Storage Bucket, blob, direct URL, or file reference, in new or existing code. The source must already be settled by Q3-doc: direct file→Attachments, path→Buckets, Data Fabric→Entities + Attachments. If not, return to Q3-doc; "storage bucket" does not choose a path. Fetch bytes from the selected service, create `URL.createObjectURL(blob)`, and pass `fileUrl`.

Prefer [widgets/pdf-viewer.md](widgets/pdf-viewer.md), which supplies packaged pdf.js, no CDN fetch, bucket/Data Fabric/URL/blob sources, toolbar, and password prompts. Use the hand-rolled pattern only if the dependency cannot be used.

#### Anti-pattern warning — ALWAYS enforce

> **If the user's code or plan uses `<embed>`, `<object>`, `<iframe src="...">`, or any browser-native PDF embedding tag to display PDFs, stop and warn them:**
>
> "`<embed>`, `<object>`, and `<iframe>` PDF rendering will not work inside UiPath Action Center. Action Center loads coded apps inside a sandboxed iframe with strict CSP/sandbox attributes that block browser-native PDF plugins entirely. You must use an open-source JavaScript PDF renderer instead. Please review the implementation below."
>
> Then present the pattern from this section and ask the user to confirm before generating.

#### Required package

Add `react-pdf` to `dependencies` in `package.json` and install it:

```bash
npm install react-pdf
```

`react-pdf` installs `pdfjs-dist`; the template sets the worker URL at module level from the app's own bundle (`pdfjs-dist/build/pdf.worker.min.mjs?url`) — no CDN and no extra Vite config. Do not replace it with a CDN URL.

#### Component & styles — copy from the template

Copy `src/components/DocumentTab.tsx` verbatim from the template's [DocumentTab section](../assets/templates/action-app-template.md), and copy [assets/templates/action-app/document-tab-template.css](../assets/templates/action-app/document-tab-template.css) byte-for-byte to `src/components/DocumentTab.css`. The generic component owns paging, zoom, download, and worker setup and accepts a ready `blob:` or direct `fileUrl`; the parent fetches bytes and creates the URL.

### `vite.config.ts`

`base: './'` is always required. Copy verbatim from the template's `vite.config.ts` section.

## Deploy Action App

When SDK services are used, verify project-root `uipath.json` has populated `scope` and `clientId` before packing; `uip codedapp` reads it during pack. Follow [pack-publish-deploy.md](pack-publish-deploy.md) for pack/publish/deploy, folder-key resolution, options, and troubleshooting.

> **Critical — always publish action apps with `--type Action`.** `uip codedapp publish` defaults to `--type Web`; without `--type Action` the app is a Web app and will not bind to Action Center tasks. Pass `--type Action` on every first publish and update; never rely on the default.
