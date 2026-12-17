# The Generated Project

What the converter wrote, and how it turns VB and workflow activities into TypeScript. Read the
part you need before writing a fix, so the fix reads like the code around it.

## The generated project

| Path | What it is |
|---|---|
| `src/pages/<Page>.tsx` | the page's JSX: one element per control, `ctl` is the authored name |
| `src/pages/<Page>.bindings.ts` | that page's event handlers and source hooks — where a standalone app's rules live |
| `src/workflows.ts` | a Solution app's code-behind workflows, one exported handler per event (`<Page>_<Control>_<event>`); the report's `workflows.byWorkflow[].handler` names them |
| `src/pages/<Page>.module.css` | that page's authored styles, one class per control |
| `src/components/ui/` | the control components, plus `ui-base.tsx` (shared props, `Guarded`) |
| `src/lib/runtime.ts` | the accessors expressions call: `getAppVar`/`setAppVar`, control props, validation |
| `src/lib/rules.ts` | navigation, toasts, spinners, confirmations |
| `src/lib/data.ts` | every backend call: entities, choice sets, processes, queues, buckets, tasks |
| `src/lib/compat.ts` | the VB-vs-JavaScript behaviour differences. Read this before writing a formatting fix |
| `src/lib/resource-folders.ts` | which folder each backend resource lives in, and the keys to reach it |
| `src/store/` | app variables, control state and data sources (Redux Toolkit) |
| `src/styles/tokens.css` | every colour and font, plus the app-wide layout rules |
| `src/routes.tsx` | page name → route, `START_PATH`, and the `DEEP_LINKS` switch (off: a cold load on an inner page starts at the start page) |
| `src/components/ui/ui-validation-station.tsx`, `public/du-vs-wc/`, and the `stage-du-wc.mjs` script or a copy entry in `vite.config.ts` | the Validation Station and the web component files it loads (see [solution-controls-guide.md](solution-controls-guide.md)); only present when the app has one |
| `src/custom-html/` | Custom HTML controls' own code, verbatim: `<Page>/<Control>.{html,css,js}`, plus `bridge.ts` (the variables a script may reach) and `boot.js` (the `App` object, storage and loading order inside the frame). Only present when the app has such a control |

## VB → TypeScript, as the generated code does it

- `&` concatenates with `Nothing` as `""`; a Boolean in a concatenation is `True`/`False`
  (`boolText`), a date is the invariant `MM/dd/yyyy` (`formatDate`).
- Apps' VB engine runs under the invariant culture: dates and numbers render the same for
  every viewer. Never reach for `toLocaleString`.
- A grid CELL prints a boolean as `true`/`false`; a text field prints `True`/`False`.
- `.ToString(format)` on a date or number goes through `formatDate` / `formatNumber`, which
  implement the .NET format strings; `String.Format` goes through `formatString`.
- Decimals are exact: `dec`, `decAdd`, `decMul`, `decRound` from `src/lib/compat.ts`.
- `If(c, a, b)` is `c ? a : b`; `Nothing` is `null`; an unset list variable reads as `[]`.
- LINQ maps onto array methods: `Where`→`filter`, `Select`→`map`, `First`→`firstOrThrow`,
  `Any`→`some`, `Sum`→`reduce`. `ThisRow` inside a list template is the `row` parameter.

## What an activity does

The XAML says which activity ran and with which values; it does not say what the activity
does with them. That is documented in the `uipath-rpa` skill, one page per activity with its
property table (types, defaults, ranges, outputs): for example that `Top` on
`QueryEntityRecords` defaults to 100 and tops out at 1000, and that `Skip` past the end returns
nothing.

When that skill is available, load it ([/uipath:uipath-rpa](/uipath:uipath-rpa)) and read the
activity's page before implementing an unconverted activity, and when a converted handler
behaves differently from the workflow and the question is what the activity's default would
have been. Without it, work from the XAML, the issue's `message` and `remedy`, and the table
below, and say in the log which default you could not confirm.

Not every activity has a page. The Apps activities — `ShowAppsToast`, `OpenAppsPage`,
`ShowHideAppsSpinner`, `SaveDuValidationStation` and the rest of `UiPath.WorkflowEvents.Activities`
— are described in prose only; for those the table below and the generated handler are the
reference, and `src/lib/rules.ts` is what they call.

## Workflow → TypeScript, as the generated code does it

A Solution app's workflow becomes one `async` handler in `src/workflows.ts`. Its In arguments
and variables are locals, typed from the XAML (`T | null | undefined` for a reference type);
the VB inside it goes through the same rules as the section above. Activity by activity:

| In the workflow | In the handler |
|---|---|
| `Sequence` | the statements in order |
| `If`, `IfElseIfV2`, `Switch` | `if` / `else if` / `switch` on the same expression |
| `While`, `DoWhile` (and the Interruptible forms), `ForEach`, `ForEachRow`, `RepeatNumberOfTimesX`, `Break`, `Continue` | `while`, `do … while`, `for (const x of …)` typed from `TypeArguments`, `break`, `continue` |
| `TryCatch`, `Throw`, `Rethrow`, `RetryScope`, `TimeoutScope`, `CheckTrue`/`CheckFalse` | `try … catch … finally`, `throw`, a retry loop, a timed `Promise.race`, a throwing condition check |
| `Assign`, `MultipleAssign` | an assignment: a local, `setAppVar`, `setControlProp`, or a dictionary write as `setAppVar(name, { ...(getAppVar(name) ?? {}), [key]: value })` |
| `ResetAppsValues` | `resetAppVar` / `resetControl` |
| `Return`, `TerminateWorkflow`, `Delay`, `CommentOut` | `return`, a thrown termination, `await sleep(ms)`, nothing |
| `InvokeWorkflowFile` | a call to the other workflow's handler, with its arguments |
| `OpenAppsPage`, `OpenAppsUrl`, `CloseAppsPopOver`, `ShowAppsToast`, `ShowHideAppsSpinner`, `SubmitAction` | `openPage`, `openUrl`, `closePopover`, `showMessage`, `showSpinner`, `submitAction` from `src/lib/rules.ts` — a spinner with a blank `Show` hides, as Apps does |
| `LogMessage`, `WriteLine`, `AddLogFields`, `RemoveLogFields` | `logMessage`, `addLogFields`, `removeLogFields` |
| the collection activities (`BuildCollection`, `AddToCollection`, `FilterCollection`, `ReadListItem`, …) and the DataTable activities (`AddDataRow`, `FilterDataTable`, `JoinDataTables`, `OutputDataTable`, …) | array code: a DataTable is an array of row objects, a `ListSource` is `{ data, totalRecords }` read through `listData` |
| the text and date activities (`CombineText`, `SplitText`, `IsMatch`, `Matches`, `FormatDateAsText`, `AddOrSubtractFromDate`, …), `DeserializeJson`, `ChangeType`, `FormatValue` | string and date helpers from `src/lib/compat.ts`; JSON through `jsonParse` / `jsonGet` / `jsonText` / `jsonValues` / `jsonBool` / `jsonStringify` |
| `QueryEntityRecords` (and the builder form), `GetEntityRecordById`, `Create`/`Update`/`DeleteEntityRecord`, their `Multiple` forms, `Upload`/`Download`/`DeleteFileFromRecordField` | `fetchEntityRecords(entity, { filterGroup, sortOptions, expansionLevel, pageSize, skip, timeoutMs })`, `entityRecordById`, `entityRecordCreate`/`Update`/`Delete`, `entityRecordsCreate`/…, `entityFileUpload`/`Download`/`Delete` in `src/lib/data.ts`. `Top` is the page size and `Skip` the row offset; the entity is resolved by NAME in the tenant, never by the authored GUID; `ScopeValue` must be `Tenant` |
| `GetRobotAsset`, `SetAsset` | `orchestratorAsset`, `orchestratorAssetSet` — by name, in the install folder |
| `UploadStorageFile`, `DownloadStorageFile`, `DeleteStorageFile`, `ListStorageFiles`, `ReadStorageText`, `WriteStorageText` | `storageUpload`, `storageDownload`, `storageDelete`, `storageList`, `storageReadText`, `storageWriteText` — the bucket by its Orchestrator name |
| `StartJob`, `BeginProcess`, `RunJob`, `InvokeProcess`, `StopJob`, `GetJobs` | `jobStart`, `jobRun`, `jobStop`, `jobList` — a process by its RELEASE |
| `AddQueueItem`, `GetQueueItems`, `SetTransactionStatus` | `addToQueue(queue, content, { folderPath })`, `queueItems`, `queueCompleteTransaction`; `AddTransactionItem` is refused (a browser holds no transaction) |
| `OrchestratorHttpRequest`, `NetHttpRequest` | `orchestratorRequest` (the user's token, this tenant), `httpRequest` (no token, an absolute URL) |
| `SaveDuValidationStation`, `DuValidationStationSetFieldFocus` | `validationSave`, `validationFocusField`, addressed by the station's variable |
| `ContinueOnError="True"` on any Orchestrator activity | the call wrapped so a failure is logged and the handler goes on |
| an activity none of the above (`SendInterimResult`, a Flowchart, an activity of an unknown package) | a `throw new Error("<Activity> was not converted … (activity <location>)")` marker, and a `workflow-activity-unconverted` issue in the report |

Two things the handler does that the workflow did not have to: it answers the Custom HTML
control's request by writing the response variable (so a handler that throws first leaves the
control waiting), and it runs in the browser with the user's token, so every call above is
subject to the scopes in `uipath.json` and the folder in `uipath:folder-key`.
