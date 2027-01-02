# CodedWorkflow Base Class Reference

Coded rules, the `CodedWorkflow` base class and package APIs.

## Critical Rules — Coded (Rules 13–19a)

Cited as "Rule N" across this skill; Common Rules 1–12b are in SKILL.md § Common Rules.

13. **[Coded] Workflow and test case classes inherit `CodedWorkflow`**, test cases also through a base class they share (§ Extending CodedWorkflow with Partial Classes); other Coded Source Files do not.
14. **[Coded] The entry method carries `[Workflow]` or `[TestCase]`.**
15. **[Coded] In Process projects, keep `project.json` `entryPoints` in step** with the workflow files you add or remove; Tests and Library projects have no `entryPoints`. Every test case, in every project type, also goes in `fileInfoCollection` (Common Rule 10).
16. **[Coded] One workflow or test case class per file**, named like the file.
17. **[Coded] Namespace = the sanitized `project.json` `name`, not the folder name**: remove spaces (`find all tabs` → `findalltabs`), replace hyphens with `_`, keep a valid C# identifier. A `.` survives as a namespace separator, and the digit-leading segment it creates takes an `_` prefix: `TokenOptim_Calc_V3.4_Coded` → `TokenOptim_Calc_V3._4_Coded`, not `TokenOptim_Calc_V3_4_Coded`. For dotted or digit-adjacent names, confirm instead of deriving: read the `namespace` line of the generated `.local/.codedworkflows/ObjectRepository.cs`. A wrong namespace leaves the file's own `Descriptors.*` unresolvable.
18. **[Coded] Name the entry method `Execute`** unless the user asks otherwise (any name compiles).
19. **[Coded] Reusable code goes in Coded Source Files**: plain `.cs`, no `CodedWorkflow` base, no entry point.
19a. **[Coded] The generated base partials are a first-load snapshot.** `CodedWorkflow.cs` (service accessors: `uiAutomation`, `excel`, …) and `WorkflowRunnerService.cs` (`workflows.X` cross-calls) are generated from the packages and workflow files present when the host first loads the project, and do not refresh in-session; only `ObjectRepository.cs` does, on per-file `validate`. Install every activity package and write each workflow stub before the first `uip rpa` command that loads the project. A package installed later leaves its accessor missing (`CS0103 'excel'`): delete `.local/.codedworkflows/`, run `uip rpa project close --project-dir "<PROJECT_DIR>"`, then `validate`. A workflow added later stays missing from `workflows` (`CS1061`) until `uip rpa project close`.

## Coded Quick Reference

Coded workflows are plain C#: create the file, write the code, validate, run. `activities find` and `get-default-xaml` serve XAML. For a service's API, list the `## ` headings of `{PROJECT_DIR}/.local/docs/packages/{PackageId}/coded/coded-api.md` and read the sections the task needs (these files run to tens of KB, one section per service area), then § Inspect NuGet Package Tool, then the bundled `../activity-docs/<PackageId>/<closest-version>/coded/`.

| `.cs` type | Base class | Attribute | Entry point | Purpose |
|---|---|---|---|---|
| Coded Workflow | `CodedWorkflow` | `[Workflow]` | Process only | automation logic |
| Coded Test Case | `CodedWorkflow` | `[TestCase]` | never (`fileInfoCollection`) | test with assertions |
| Coded Source File | none | none | no | models, helpers, utilities, hooks |

Each service on `CodedWorkflow` needs its package in `project.json`; without it, `CS0103`.

| Service | Package |
|---|---|
| `system` | `UiPath.System.Activities` |
| `testing` | `UiPath.Testing.Activities` |
| `uiAutomation` | `UiPath.UIAutomation.Activities` |
| `excel` | `UiPath.Excel.Activities` |
| `word` | `UiPath.Word.Activities` |
| `powerpoint` | `UiPath.Presentations.Activities` |
| `mail` | `UiPath.Mail.Activities` |
| `office365` | `UiPath.MicrosoftOffice365.Activities` |
| `google` | `UiPath.GSuite.Activities` |

Infrastructure and cloud packages (azure, gcp, aws, azureAD, citrix, hyperv, …) inject their own service properties the same way. Templates: [codedworkflow-template.md](../../assets/codedworkflow-template.md) (workflow, test case, helper class, hooks) and [json-template.md](../../assets/json-template.md) (`entryPoints`, `fileInfoCollection`).

### Task Navigation — Coded

| When the task… | Read |
|---|---|
| writes or edits any `.cs` | [operations-guide.md](operations-guide.md) up to its `## Conditional Sections` marker (Grep it with line numbers, Read with `limit` to that line) |
| creates a coded project | [operations-guide.md § Initialize a New Coded Project](operations-guide.md#initialize-a-new-coded-project) |
| adds a test case | [operations-guide.md § Add a Test Case File](operations-guide.md#add-a-test-case-file) |
| adds models, helpers or utilities | [operations-guide.md § Add a Coded Source File](operations-guide.md#add-a-coded-source-file) |
| edits or removes a workflow | [operations-guide.md § Edit or Remove a Workflow File](operations-guide.md#edit-or-remove-a-workflow-file) |
| writes the first `.cs` in a project that already holds `.cs` files | [operations-guide.md § API Discovery](operations-guide.md#api-discovery) |
| writes `uiAutomation.*` code | [operations-guide.md § Configure UI Targets](operations-guide.md#configure-ui-targets-object-repository) |
| installs a package | [operations-guide.md § Add a Dependency](operations-guide.md#add-a-dependency); a non-UiPath package also § Third-Party NuGet Packages here |
| hits a `CS*`, analyzer, Studio or run error | [operations-guide.md § Common Issues and Fixes](operations-guide.md#common-issues-and-fixes) |
| uses `office365.*` or `google.*` with an Integration Service connection | § Integration Service Connections here |
| calls another Integration Service connector | [integration-service-guide.md](integration-service-guide.md) |
| needs a signature `coded-api.md` lacks | § Inspect NuGet Package Tool here |
| needs setup/teardown shared by several test cases, or hooks or helpers for every workflow | § Extending CodedWorkflow with Partial Classes here |

## Built-in Methods

Available on `this` in any workflow or test case:

| Method | Use |
|---|---|
| `Log(string message, LogLevel level = LogLevel.Info, IDictionary<string, object> additionalLogFields = null)` | log; `LogLevel` is `Trace`, `Verbose`, `Info`, `Warn`, `Error`, `Fatal` (no `Warning`) |
| `Delay(TimeSpan)` / `Delay(int ms)`, `DelayAsync(...)` | pause |
| `BuildClient(string scope = "Orchestrator", bool force = true)` | authenticated `HttpClient` for Orchestrator or a custom scope |
| `GetRunningJobInformation()` | `IRunningJobInformation` (`UiPath.Robot.Activities.Api`): `JobId` (`Guid`), `ProcessName`, `ProcessVersion`, `OrganizationId`, `TenantId`, `TenantName`, `FolderId` (`long?`), `FolderName`, `FolderKey` (`Guid`), `RobotName`, `UserEmail`, `InitiatedBy` (`"Orchestrator"`, `"Studio"`, `"Assistant"`, …) |
| `RunWorkflow(string workflowFilePath, IDictionary<string, object> inputArguments = null, TimeSpan? timeout = null, bool isolated = false, InvokeTargetSession targetSession = InvokeTargetSession.Current)`, `RunWorkflowAsync(...)` | invoke by path: § Invoking Other Workflows |

`services.Container` resolves custom services from the dependency-injection container.

## Invoking Other Workflows

Call any project workflow, `.cs` or `.xaml`, through the typed `workflows` property: names and parameters are compile-checked, and parameters with defaults may be omitted. A `.cs` workflow's accessor returns its declared return type. A `.xaml` workflow's accessor takes its In and InOut arguments by their exact names (`in_PortalUrl`), plus `isolated`, and returns its one Out argument as a value (`bool PortalDownloadPdf(string in_PortalUrl, …)`); with several Out and InOut arguments it returns a tuple named after them, Out arguments first (`(bool out_X, string out_Y, int io_C) TwoOuts(string in_A, int io_C, …)`).

```csharp
var result = workflows.ProcessInvoice(invoiceId: "INV-001", amount: 1500.00m);
workflows.ProcessData(source: "invoices.csv");               // maxRows, verbose take their defaults
Log($"Processing completed: {result.success}");
```

Use `RunWorkflow` only when the path is known only at run time, or when the typed accessors are stale after a signature change (rebuild first). It returns `IDictionary<string, object>`: a single return value under `"Output"` (`result["Output"]`), tuple members under their own names; argument directions follow [operations-guide.md § Add a Workflow File to Existing Project](operations-guide.md#add-a-workflow-file-to-existing-project), step 3.

## Conditional Sections

Each section below is read on its own trigger, listed in § Task Navigation — Coded.

## Integration Service Connections

`office365.*` and `google.*` services take a connection from the `connections` property. With those packages installed and connections configured in Automation Cloud → Integration Service, Studio generates `.codedworkflows/ConnectionsManager.cs` (one factory per category) and `ConnectionsFactory.cs` (one property per connection, named after its display name with spaces and special characters as `_`, the connection GUID embedded). Other connectors (Jira, Salesforce, custom) use `CodedConnectorConfiguration` and an agent-generated `ISConnections.cs`: [integration-service-guide.md](integration-service-guide.md).

```csharp
var mailConnection = connections.O365Mail.My_Workspace_user_company_com;
var mailService = office365.Mail(mailConnection);
mailService.SendEmail("recipient@example.com", "Subject", "Body");
```

| Package | Connection class | Factory | Used by |
|---|---|---|---|
| `UiPath.MicrosoftOffice365.Activities` | `MailConnection` | `O365Mail` | `office365.Mail()`, `office365.Calendar()` |
| | `ExcelConnection` | `Excel` | `office365.Excel()` |
| | `OneDriveConnection` | `OneDrive` | `office365.OneDrive()`, `office365.Sharepoint()` |
| `UiPath.GSuite.Activities` | `GmailConnection` | `Gmail` | `google.Gmail()`, `google.Calendar()` |
| | `DriveConnection` | `GoogleDrive` | `google.Drive()` |
| | `SheetsConnection` | `GoogleSheets` | `google.Sheets()` |
| | `DocsConnection` | `GoogleDocs` | `google.Docs()` |

`connections` always exists; its factories exist only with the package installed and connections configured. An unauthorized or expired connection fails at run time with `ConnectionHttpException: Connection [...] failed to authorize`: re-authorize it in Automation Cloud → Integration Service.

## Extending CodedWorkflow with Partial Classes

The generated `CodedWorkflow` is a `partial class`; a Coded Source File can extend it for every workflow and test case. Every part you write names `CodedWorkflowBase` as its base: `build` compiles the class from a generated part plus the project's parts, and a part without the base leaves the class with none, so `build` fails (`CS0103: The name 'Log' does not exist`, `CS0103` on `serviceContainer` in `.generated/CodedWorkflow.g.cs`, `CS1503: cannot convert from '<Workflow>' to 'UiPath.CodedWorkflows.CodedWorkflowBase'`) in process and library projects alike while `validate` passes.

| Need | Pattern |
|---|---|
| setup/teardown for one workflow or test case | implement `IBeforeAfterRun` on that class |
| setup/teardown several test cases share, where no execution template holds it | `public class TestCaseBase : CodedWorkflow, IBeforeAfterRun` in a Coded Source File; the cases inherit it (`public class TestLogin : TestCaseBase`) |
| setup/teardown for every file | `public partial class CodedWorkflow : CodedWorkflowBase, IBeforeAfterRun` (e.g. `CodedWorkflowHooks.cs`) |
| shared helpers, properties, constants | `public partial class CodedWorkflow : CodedWorkflowBase` |

`Before(BeforeRunContext)` runs before the entry method and `After(AfterRunContext)` after it, even on failure; both contexts carry `RelativeFilePath` and `WorkflowFilePath`. A shared base class's pair runs once per case, and a protected field its `Before` sets, such as the opened application, is there in the case and in `After`. The every-file pair runs again around each coded workflow the file invokes, so it holds only what may repeat, such as a log line: a sign-in there repeats, and closing the application there closes it mid-run. Steps several test cases share: SKILL.md Rule 11.

```csharp
using UiPath.CodedWorkflows;

namespace MyProject
{
    public partial class CodedWorkflow : CodedWorkflowBase, IBeforeAfterRun
    {
        public void Before(BeforeRunContext context) { Log("Starting " + context.RelativeFilePath); }
        public void After(AfterRunContext context) { Log("Finished " + context.RelativeFilePath); }
    }
}
```

More templates: [codedworkflow-template.md § Before/After Hooks Templates](../../assets/codedworkflow-template.md#beforeafter-hooks-templates).

## Inspect NuGet Package Tool (On-Demand API Discovery)

Use it when `coded-api.md` lacks an API, the project uses another package version than the docs, or you need exact signatures, parameter types or enum values; it also evaluates third-party packages. Without `.local` coded docs, first read the bundled `references/activity-docs/<PackageId>/<closest-version>/coded/` (`<service>.md`, `api.md` or `windows-api.md` + `portable-api.md`, `examples.md`).

```bash
uip rpa packages inspect --package-name '<PackageName>' --package-version <Version> [--feed-url '<NuGetV3FeedUrl>']
uip rpa packages inspect --nupkg-path <path/to/package.nupkg>
```

It lists the public types, methods, properties, enums, delegates and events of the package DLLs, picking the framework-matching DLL and resolving dependencies to depth 2. Without `--feed-url` it tries the UiPath Official feed, then nuget.org, then the local cache `~/.nuget/packages/`; `--nupkg-path` reads a local package (a private feed's) without downloading. A metapackage with no DLLs (`Humanizer`) reports "No DLLs found": inspect its `.Core` package (`Humanizer.Core`).

## Third-Party NuGet Packages

When no UiPath activity or plain .NET covers a need (PDF generation, barcodes, a file format), use a well-known, maintained NuGet package with .NET 6+ support:

1. Inspect it with `uip rpa packages inspect` for the exact API.
2. Install it with `uip rpa packages install --project-dir "<PROJECT_DIR>" --packages 'id=<PACKAGE_ID>,version=<VERSION>' --output json`, the version chosen per SKILL.md § Resolving Packages & Activity Docs, Step 1; there is no `add-dependency` command and `dependencies` is never hand-edited.
3. Call its API directly (`using` + classes): third-party packages get no service property on `CodedWorkflow`. Write against the installed version's API as the inspection shows it; a major version can change it (CsvHelper 34 drops the `new CsvReader(reader, CultureInfo.InvariantCulture)` constructor of 33 and the `CsvHelper.Configuration` namespace).

**`Newtonsoft.Json` runs as the Robot's own build**, whatever newer build the project resolves, pinned or brought in by another package: every 13.x build shares assembly version 13.0.0.0, so the Robot keeps the one it ships. A member only the newer build has passes validate, build and pack, then fails at run time with `MissingMethodException` (`JToken.ToString(Formatting)`, added in 13.0.4, is one). Call only members the Robot's build has (`JsonConvert.SerializeObject(<TOKEN>, <FORMATTING>)` in place of that overload; the `UiPath.Executor*.deps.json` files in the Robot's installation folder list its build), and prove the JSON code by running it.
