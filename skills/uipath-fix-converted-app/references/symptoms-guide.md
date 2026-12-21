# Symptoms, Known Differences and Known Defects

For Paths B and C of [SKILL.md](../SKILL.md): where to look for what the developer sees, which
differences from the low-code app are not bugs, and the defects already fixed at least once.

<!--skill-flavor:host-scope:start-->
<!--skill-flavor:host-scope:end-->

## Symptom → where to look

| What the developer sees | Look at | Usually |
|---|---|---|
| A page is blank, or blank until a refresh | the console; `src/routes.tsx` | something threw while rendering OR while unmounting the previous page; each route is wrapped in a boundary, so read which one it names |
| A control renders but shows nothing / "No data" | the `use…Source` hook in `<Page>.bindings.ts`, then `src/lib/data.ts` | the query's filter or expansion fields, entity-id resolution, the folder id, or a list source handed on where an array was expected |
| A dropdown or grid editor has no options | the column's `options` in the page, `dropdownValues` in the grid component | a `{ data, totalRecords }` list source where an array was expected |
| A button does nothing, or only part of what it should | `<control>_<event>` in `<Page>.bindings.ts`, or the handler in `src/workflows.ts` for a Solution app | the handler is a TODO, its guard is false (an unset variable), one rule in the chain threw and stopped the rest, or the component never calls it |
| A Custom HTML control waits for a reply that never comes ("No response", a spinner that stays) | the console, then the handler in `src/workflows.ts` that answers that action | the handler threw before writing the response variable; the console names the statement |
| Typing behaves differently: a mask, decimals, a prefix, separators | the control in `src/components/ui/`, then the authored property in `<Page>.tsx` | an authored input property that reaches no component prop — the page shows what was authored, the component decides whether it is honoured |
| An image or document does not appear | `src/lib/app-media.ts` and `assetUrl` in `src/lib/runtime.ts`; the Network tab | a media asset resolved by title, an entity attachment that has to be downloaded before it can be shown, or an external URL the host refuses |
| A value set on one page is not there on another | `src/store/` and the `setAppVar` call in the first page's handler (`<Page>.bindings.ts` or `src/workflows.ts`) | an app variable written to the wrong name, a page that re-runs its load rules and overwrites it, or a reload on an inner page that skipped the start page |
| Data goes to the wrong entity or queue (DEV instead of PROD or the reverse), a runtime badge is missing | the start page's load handler | the app was cold-loaded on an inner page, so the variable that selects the environment was never set |
| A list stays on "Loading…" and the console says `pagination start … is not a multiple of page size` | `src/workflows.ts` (the query loop) and `fetchEntityRecords` in `src/lib/data.ts` | a `Skip`/`Top` paging loop whose last pass starts mid-page; the converter now carries `Skip` as `skip` and the runtime pages over it — an older output needs that runtime |
| Admin-only UI is missing, `Groups.Contains(…)` is always false | `userGroups` in `src/lib/sdk.ts`, the scope line of `uipath.json`, the external application | the Identity scopes are not granted, or the token predates them (clear site data, sign in again) |
| A Custom HTML control shows only its header and footer, the middle is empty | the root panel's class in `src/pages/<Page>.module.css` | a root with a blank authored height left every percentage height inside it with nothing to resolve against, and the iframe fell to the browser's 150px default; the root must be `height: 100%` |
| The Validation Station shows "could not load document" | the Network tab, `uipath:folder-key`, the bucket the `ContentValidationData` names | the document's bucket is in another folder, the bucket read URI is blocked by CORS locally (see [first-run-guide.md](first-run-guide.md)), or the record's `ContentValidationData` names a document that is not there |
| The value is right but reads wrong | `src/lib/compat.ts` | a VB-vs-JavaScript formatting difference — see the idioms below |
| Fonts, colour, weight or size differ | `src/pages/<Page>.module.css` | a control with a NAMED heading or label style takes its typography from Apps' preset, not from the authored properties; only `customized` uses what the designer set |
| The page does not scroll, or is cut off | `src/styles/tokens.css` | the page host scrolls and the page is as tall as its content |
| A backend call fails (400/403/404) | the Network tab, then `src/lib/data.ts` and `src/lib/resource-folders.ts` | a process needs its RELEASE key rather than the package id, a bucket its real Orchestrator name rather than the VB identifier, a choice set the tenant-wide flag — or `uipath.json` is missing a scope |
| Session values are empty (`CurrentUser.*`) | `src/lib/sdk.ts` | the claims the token actually carries |
| A validation message differs | `useControlValidation` in `src/lib/runtime.ts` | Apps checks by control KIND, only once a value is filled, and a pattern rule outranks a length rule on the same field |
| A popup, toast or spinner behaves differently | `src/lib/rules.ts`, `src/lib/overlays.tsx` | the rule's own options (modal, position, seconds) |
| A Custom HTML control is blank, or its button does nothing | the browser console (the frame logs there too), the control's error icon, `src/custom-html/<Page>/<Control>.*`, `src/custom-html/bridge.ts` | an external script that failed to load, an `App.*` call naming a variable the app does not declare (`invalid-variable-name`), a script relying on `alert` or popups (blocked), or — after a rewrite — a variable write the React version no longer makes |

## Differences that are not bugs

Measured on real apps. Reporting one of these as fixed, or "fixing" it, makes the converted
app wrong:

- A control with a named heading or label style shows Apps' preset, not the authored font,
  size, weight or colour. Only `customized` uses what the designer set.
- Apps' own button ignores an authored `url`, and its image an authored `icon`.
- A label authored white on a white page is invisible in BOTH apps. That is the app's own
  styling, not a conversion fault.
- Apps' grid shows an unexpanded relationship cell as `[object Object`; the converted grid
  shows the related record's name. Ours is better; leave it.
- Apps does not always re-render a label after a load rule changes what it reads, so the
  low-code app can show a stale value where the converted app shows the current one.
- Apps' Preview can fail to render the lower part of a long page, and can fail to fetch
  documents. An empty area on the Apps side is not proof the converted side is wrong.
- Apps does not draw what is below the fold until the page is scrolled to it, and it shows
  "Loading your app" for several seconds first. A screenshot of the Apps side is only
  evidence once it has been scrolled to the bottom and back and the page has settled —
  otherwise a whole section reads as something the converter invented.
- Apps wraps every control in a panel named after it (`forms-host-table-panel` around
  `forms-host-table-control`); the converted app has no such wrapper. Extra elements in the
  Apps DOM are not missing elements in ours.
- In a Solution app, fields a robot fills later (an audit's "processed by", "processed on")
  stay empty after the app approves an item; the app never wrote them in Apps either.
- The report's by-design notes that an asset or queue "is not declared by the Solution"
  mean the app reaches it by name in the install folder; that is how it ran in Apps too.
- The low-code app runs its workflows on a serverless robot over a live connection, and that
  connection can drop ("No heartbeat response from Apps", a page frozen on a spinner until a
  reload). The converted app runs them in the browser and cannot freeze that way; a step that
  is faster, or that works where the low-code app hung, is not a difference to fix.
- An `x:Members` In argument (`Req`, `ReqAction`) the report lists as by-design is read by the
  handler from the request it parsed; nothing is missing.

## Defects already found and fixed at least once

Every row happened on a real app. If what the developer describes matches one, check that
first — and if this project still has it, fix it here and put it under
`## For the converter team`, because it means the version that converted this app predates
the fix.

| Area | What it looked like | Where it was | What it needed |
|---|---|---|---|
| Data | Starting a process fails, 400 "Undefined process" | `src/lib/data.ts` | the SDK's `processKey` is the RELEASE key, not the package id — list the folder's releases, match the package id, start with the match's `key` |
| Data | A bucket upload or download says the bucket does not exist | `src/lib/data.ts`, `resource-folders.ts` | send the bucket's real Orchestrator name, not the VB identifier the expressions use |
| Data | A choice set is "not found" once deployed | `src/lib/data.ts` | list with the tenant-wide flag, not scoped to the app's install folder |
| Data | An entity query is refused for "not supplying expansion fields" | `src/lib/data.ts` | every fetch has to pass expansion fields |
| Data | A dropdown or grid shows only the first page of rows | `src/lib/data.ts` | follow the cursor to the end; Apps asks for everything |
| Data | `FetchOne` pulls the whole table | the page's binding | ask for one record, and express the authored start as a page |
| Data | A failed read leaves a silent "No data" | `src/store/controls.ts` | Apps shows an error toast; say what failed |
| Session | `CurrentUser.*` is empty | `src/lib/sdk.ts` | read the signed-in user from the access token's claims |
| Session | Signing in loses the page the user opened | `src/lib/sdk.ts` | stash the path before initialising, restore it after the callback |
| Session | Data calls fail right after sign-in, then recover | `src/lib/sdk.ts` | hold the first render until the SDK is authenticated |
| Expressions | A date renders as `Sun Mar 01 2026 00:00:00 GMT…` | `src/lib/compat.ts` | .NET's default, which is the invariant `MM/dd/yyyy` |
| Expressions | A date or number looks different on another machine | `src/lib/compat.ts` | Apps is invariant-culture; never `toLocaleString` |
| Expressions | A page is blank and the console says "unsupported .NET format specifier" | `formatDate` / `formatNumber` | implement the standard specifiers (`C`, `D3`, `E`, `G`, `N2`, `P1`, `X`, `s`, `u`, `o`…) |
| Expressions | `42 + 19.99` shows `61.989999999999995` | `src/lib/compat.ts` | decimal arithmetic through the `dec*` helpers |
| Expressions | `"…" & True` shows `true` | the concatenation | VB renders a Boolean as `True`/`False` |
| Expressions | A grid cell shows `True` where Apps shows `true` | the grid's cell text | a grid cell is not a text field |
| Expressions | `.join` or a spread throws on an unset list variable | the store default | an unset list variable is an empty list |
| Components | A mask, prefix, decimals or separators are ignored while typing | `src/components/ui/` | the authored property reached no component prop |
| Components | A grid's dropdown editor has no options | the grid component | unwrap the `{ data }` list source |
| Components | A bold button renders regular | `src/styles/tokens.css` | a zero-specificity reset, so the authored weight wins |
| Components | A heading is invisible, or the wrong font or size | the page's CSS module | a named heading or label style overrides the authored typography |
| Components | Leaving a page with a document viewer blanks the app | the viewer component, `src/routes.tsx` | guard the unmount cleanup, and keep every route in its own boundary |
| Components | An entity attachment shows no image | the image component | download the attachment and show it through an object URL |
| Layout | A long page cannot scroll | `src/styles/tokens.css` | the page host scrolls; the page is as tall as its content |
| Components | An icon draws at 24px whatever size the author set | `src/styles/tokens.css` | Material Icons pins `font-size` on its own class; the glyph must inherit from the control, and everything under a mis-sized icon sits too high |
| Components | An open dropdown has no blue ring | `src/styles/tokens.css` | Apps draws 2px `#0067DF` on the trigger while its panel is open, and 1px on the grid's search box |
| Components | A grid's row icons grey out while another row is being edited | the edit grid component | Apps keeps them lit; only a disabled grid dims them |
| Components | A grid's rows stop short of the right edge | the edit grid component | a column with no authored width takes `flex: 1` and shares the free space, as Apps' grid does |
| Components | A dropdown, multi-select or uploader is invisible to an end-to-end selector | the component registry | Apps tags both the dropdown and the multi-select `forms-host-combo-box-control`, and its uploader `upload-file-input` on the file input — there is no `forms-host-file-picker-control` in its vocabulary |
| Project | The whole app is blank and the console shows an unresolved import | the emitted imports | an import naming a file the project does not contain |
| Project | The app runs but `npm run build` fails | the pages and components | a prop passed to a component that never declared it, or a name used without importing it |
| Workflows | A paging loop over an entity throws "not a multiple of page size" on its last pass | `src/workflows.ts`, `fetchEntityRecords` in `src/lib/data.ts` | carry `Skip` as a row offset and read the page it falls in, dropping the rows before it |
| Session | `CurrentUser.Groups` is always empty | `src/lib/sdk.ts`, `uipath.json` | read the group ids from the Identity user record and their names by bulk load, with `PM.User.Read PM.Group.Read` granted |
| Layout | A page's percentage-high panels collapse; a Custom HTML iframe is 150px tall | the root panel's class in the page's CSS module | a root with a blank authored height is `height: 100%`, as Apps stretches it |
| Project | A reload on an inner page runs it with empty app variables | `src/App.tsx`, `src/routes.tsx` | a cold load on an inner page goes to the start page first (`DEEP_LINKS` off) |
| Validation Station | The station lets the user save a draft Apps never offered | `src/components/ui/ui-validation-station.tsx` | save-as-draft stays off on the web component after every render |
| Validation Station | A document that failed to load shows a blank station | the same component | the failure is reported in the console and the station shows its error state |
