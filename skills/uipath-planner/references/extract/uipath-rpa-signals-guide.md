# UiPath RPA Signals Guide

What the files of an RPA project mean for the genome. Read the sections whose artifact type the inventory holds.

## Signals — XAML

- **`AnnotationText`** (the author's annotation) states intent; **a `BusinessRuleException`** thrown is a Business Rule, its message the reason wording; any other throw or catch is Error Handling.
- **`Variable` elements** are data flow hints, never in the genome body. A default other than empty or zero is a value the run starts from.
- **`isPausable`, `requiresUserInteraction`, `isAttended`** and the other `runtimeOptions` of the manifest decide how the process runs; **`exceptionHandlerWorkflow`** names the project's global exception handler → Error Handling § Global; **`excludedLoggedData`** lists the keywords in an activity's name that keep its values out of Verbose logs → Deployment.
- **`NApplicationCard`, `OpenBrowser`, `OpenApplication`**: one application session: browser type, whether the step opens a window or works in the one already open (`OpenMode`), and whether it leaves the window open or closes it (`CloseMode`). State all three at each session a library workflow holds, since its callers rely on them. `TargetApp Url=` or a `url=` in the window selector gives the target system's base address → a Configuration Question. An activity's target (`TargetAnchorable`, its selectors) names the control and its window; the genome names both in words, never the selector.
- **`DelayBefore`, `DelayAfter`, `WaitForReady`, `Timeout`, `EmptyFieldMode`** on a UI activity → behaviour in its step ("waits for the dialog to settle", "replaces the pre-filled value"), never the attribute name.
- **`SearchSteps=SemanticSelector`** with its description: the control is found by a natural-language description, usually for want of a stable selector → a Source Map note.
- **`NCheckState`** waits up to its timeout for the control to appear or, with `Mode=WaitDisappear`, to go (`WindowNotActive`: for its window to stop being the active one). `IfExists` holds what runs when that happened, `IfNotExists` what runs when it did not. Its `Exists` output says whether the control is there (`WindowNotActive`: whether its window is still the active one), which a later condition may read. With no branch and no output read it only waits.
- **`ConnectorActivity`** and any `ConnectionId`: an Integration Service call; its decoded `Configuration` names connector, object, operation and call ([uipath-source-guide.md § Reading the Project](uipath-source-guide.md#reading-the-project)).

### REFramework projects

A project built on the Robotic Enterprise Framework template has a `Main.xaml` state machine (Init, Get Transaction Data, Process Transaction, End Process) beside a `Framework/` folder. The framework **is** the Transactional Shape ([transactional-shape-guide.md](../shared/transactional-shape-guide.md)), unless `Framework/GetTransactionData.xaml` is the template's linear-process shape: one item it builds itself when `in_TransactionNumber` is 1, `Nothing` after — a framework run once, no unit of work (that guide's rule 10). The business logic is the Workflow. Read every framework file whole and state what this project's own files do, never what the template is known to do: a project changes them.

**What the framework files do is source behaviour like any other.** The outcomes, the retry and the consecutive limit go in the Transactional Shape; the start, a failed start, the closing or killing of the applications and the job's final state in Error Handling § Global. State each with the project's own configuration values filled in: a limit of 0 or an empty setting decides what the behaviour comes to. Which file feeds which row:

| Source | Feeds |
|---|---|
| The queue and folder *Get Transaction Item* reads, set on the activity or from the settings | The As-is item store; Platform Dependencies. A blank name, or the template's sample `ProcessABCQueue` beside a customised item fetch, is no queue: mode `direct`, the data source from that fetch |
| Settings and Constants rows | Sorted per [extracted-genome-guide.md § Open values](../shared/extracted-genome-guide.md): an environment row (URL, path, mailbox, folder) is a Configuration Question with the file's value as default; `MaxRetryNumber` and `MaxConsecutiveSystemExceptions` go in the Outcomes line; `logF_BusinessProcessName` and the `RetryNumber…` counts are framework plumbing, no question; every other row goes in the step or rule that uses it |
| Assets the configuration lists, the asset and credential activities | Platform Dependencies |
| `Framework/InitAllApplications.xaml` (`GetAppCredentials.xaml` in older templates) | Once-per-run steps: open and sign-in per application |
| `Framework/Process.xaml` (root `Process.xaml` in older templates) and every workflow it invokes | The per-item steps, where the call graph starts |
| `Framework/GetTransactionData.xaml` when customised — a table row, a file, a screen list | Mode `direct` and its source; the once-per-run read |
| `Framework/SetTransactionStatus.xaml` when customised — write-back to a column, a file, a reporting queue | The Outcomes line of the Transactional Shape |
| `Framework/CloseAllApplications.xaml`, `Framework/KillAllProcesses.xaml` | At-the-end steps; Error Handling § Global |
| `Main.xaml`, `InitAllSettings.xaml`, `RetryCurrentTransaction.xaml`, `TakeScreenshot.xaml`, the template's `Tests/`, `Exceptions_Screenshots/`, `Documentation/` | **Not steps**: a Source Map row `Framework files`. A test the project added to `Tests/` is test-coverage evidence. What the project added to `Main.xaml` (a count kept, a list for a report, a call at the end) is a step where it runs |

The template's own sample values and test cases survive customisation: they are evidence of nothing.

**A dispatcher** is recognised the other way round: a plain project whose loop reads a source and adds one queue item per row with a reference. The queue name — a literal or a configuration value — joins it to the performer that consumes it. A REFramework project whose initialisation adds the items its own item fetch then takes from the same queue is both at once: its producer steps are the initialisation's reads and adds, its consumer the rest. The As-is is one process holding both roles over a queue — the shape Split option C keeps ([transactional-shape-guide.md](../shared/transactional-shape-guide.md) rule 3). A guard in that initialisation (a unique reference, a check that the day's items already exist) is the Coordination row's once-guard.

## Signals — Coded C#

| Signal | Tells you |
|---|---|
| `[Workflow]` on a method; its signature and `.cs.json` `arguments[]` | Entry point of a coded workflow; Interface |
| `[TestCase]` on a method | Test: evidence for acceptance criteria, not a component step |
| `system.`, `excel.`, `mail.`, `office365.`, `uiAutomation.`, `testing.` | Which UiPath service, hence which application |
| `connections.<Connector>.<Connection>` | Integration Service connection; the connector's name in the property chain |
| `workflows.<Name>(…)` | Call-graph edge |
| `try` / `catch (<Type>)` / `finally`, retry loops; `if`, `switch`, `foreach`, `while`, LINQ `Where` | Error handling; Business Rules and iteration |
| `BuildClient("Orchestrator")`, `HttpClient` | Orchestrator API or external REST |
| `Descriptors.<Screen>.<Element>` | UI targets from the Object Repository |

## Signals — Project settings

The `.settings/` files hold the project's value per activity package, group and property. An activity that sets the property itself overrides it; every activity that leaves it unset takes it. Read the `Release` profile, a published or unattended run's; `Debug` applies when debugging from Studio, and `Design` holds what Studio writes into an activity when it is added.

| Setting group | Genome |
|---|---|
| Input method per technology; click before typing, field emptying, typing through the clipboard, post-action verification | The steps they shape, or one cross-cutting rule when most steps rely on it |
| Timeout, delays, wait-for-ready, delay between keys, check-state timeout, hover and highlight time | Where they act: the waits of the steps that set none ([extracted-genome-guide.md § Open values](../shared/extracted-genome-guide.md)) |
| Application scope open, close, attach and resize modes, runtime browser, user data folder | The scope steps |
| Browser dialog handling (dismiss alerts, confirms, prompts; default answers) | Error Handling, or the step that opens the page: what happens to a dialog no step answers |
| Model per semantic or agent activity, iteration limit | A Configuration Question, since the tenant decides which models exist |
| Service endpoints and keys (OCR, AI services) | Target Applications; the key is a secret, never copied: a Credential asset per [genome-format-guide.md § Platform Dependencies](../shared/genome-format-guide.md) |

A default that changes nothing a reader would notice (the shipped delays, the shipped retry interval) is stated once, or left out.

## Signals — Test projects

`designOptions.outputType: Tests` in `project.json` (`ProjectType: Tests` in `project.uiproj`), or test cases registered in a process project.

| Signal | Where | Tells you |
|---|---|---|
| `designOptions.fileInfoCollection[]` entries with `testCaseType: TestCase` — `fileName`, `testCaseId`, `executionTemplatePath`, `executionTemplateInvokeIsolated`, `dataVariationFilePath` | `project.json` | The test cases a test run starts, one entry point each, identified by `testCaseId`; a file carrying `[TestCase]` with no entry is never started: dead code |
| Execution template: a workflow holding a placeholder activity, named by the entries' `executionTemplatePath` | `.templates/*.xaml` | Steps each case whose entry names it runs around its own — preparation, finalization, a timeout, a skip — written once in the shared component, never per case. An entry naming no template runs its case bare |
| A skip or filter deciding by the case's name, folder, machine or Orchestrator folder | the template or a helper it calls | Where each case runs: replay the rule over every registered case and state the outcome per group of cases. The folder then carries behaviour, and a rebuild that moves a case changes where it runs |
| Verification activities (Verify Expression, Verify Control Attribute, …), `testing.Verify…` calls, xUnit `Assert` in coded cases, a throw under a condition | case bodies, helpers | Checkpoints: what is asserted, the operator and the expected literal |
| Attach Document, `testing.AttachDocument`, screenshot activities | case bodies, template | Evidence policy ([extract-guide.md](extract-guide.md) Step 4) |

### Test Data

| Where | What | Data catalog derived at execution |
|---|---|---|
| `.variations/*.json`, registered in `project.json` → `designOptions.fileInfoCollection[].dataVariationFilePath` | data rows per test case, keyed by argument name | one recordset per file, rows as-is; process inventory maps test case → file |
| Test Data Queues (`test-data add-queue` argument named after the queue), Data Service entities | external data sources | Platform Dependencies rows (queue, entity), not rows in artifact |
| `GetRobotCredential` / `GetRobotAsset` asset names, `GetCredential` | credentials and configuration already in Orchestrator | keep asset names ([genome-format-guide.md § Platform Dependencies](../shared/genome-format-guide.md)); no secret present in source, none written |
| Default values on test-case arguments (`this:<Class>.<Arg>` root attributes) | single-row data | recordset's only row |

Variation row holding a password-looking field (`*password*`, `*pwd*`, `*secret*`, `*token*`) is redacted and reported; field is expected to become a credential asset name.
