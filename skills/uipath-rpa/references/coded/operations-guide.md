# Operations Guide

<!--skill-flavor:host-scope:start-->
<!--skill-flavor:host-scope:end-->

Operations on coded workflow projects.

## Add a Workflow File to Existing Project

1. Read `project.json`: `name` (namespace, Rule 17), `outputType`, `entryPoints`.
2. Write the `.cs`: namespace = project name; class = file name, never the project name (a class named like the default namespace fails ST-NMG-017 at `analyze`/`build`/`pack`: in project `Invoicing`, name the workflow `InvoicingWorkflow`); inherit `CodedWorkflow`; one `[Workflow]`/`[TestCase]` per file (a second fails ST-DBP-010); entry method `Execute` (Rule 18); only the usings the file needs (§ Using Statements Rules).
3. Argument directions come from the entry method's signature. A single return value is an Out argument named `"Output"`; a tuple return gives one Out argument per element, named after it. An element named like an input parameter — or, for a single return, an input parameter literally named `Output` — collapses into one InOut argument:

   | Signature | Example | Directions |
   |---|---|---|
   | Single return | `public string Execute(int a, int b)` | `a`, `b` In; return Out `"Output"` |
   | Tuple return | `public (string Test, int A) Execute()` | `Test`, `A` Out |
   | Tuple + name collision | `public (string a, string b) Execute(string b, int c)` | `a` Out, `b` InOut, `c` In |
   | Single return + `Output` input | `public string Execute(string Output, int c)` | `Output` InOut, `c` In |
   | No return | `public void Execute(string input)` | `input` In |

   - Never `out` or `ref` on entry-method parameters: the generated `*+Activity.cs` wrapper cannot handle them (ST-USG-017, `CS1620`, or at run time `Using 'out' and 'ref' modifiers is not allowed for Coded Workflows executions.`), and Studio regenerates the wrapper on every save, reverting manual fixes. Return values or tuples instead.
   - An InOut argument's input and returned types are identical; a mismatch (input `string b`, tuple `int b`) fails ST-REL-001.
   - No default on an In parameter when an InOut parameter has none. The generated `workflows.<Name>()` accessor lists In arguments first and InOut after them, whatever the `Execute` order: `Execute(string id, string mode = "")` returning `(string id, string note)` is valid C#, yet `build` fails with `CS1737: Optional parameters must appear after all required parameters` in `.generated/WorkflowRunnerService.g.cs`. Per-file `validate` misses it; project-wide `validate` reports it in `.local/.codedworkflows/WorkflowRunnerService.cs` only once that file regenerated with the workflow (Rule 19a). Drop the default; callers pass `""`.
4. Process projects: add an `entryPoints` entry with `filePath`, a unique `uniqueId`, and `input`/`output` items (`name`, `type`, `required`). Tests and Library projects: none.
5. Validate the file until clean (SKILL.md Rule 3).

## Coding Guidelines

### Using Statements Rules

Include a `using` only for a namespace the file uses, from a package in `project.json`: a using for a missing package is a compile error. There are no implicit or global usings. Ignore editor hints such as `Using directive is unnecessary` (IDE0005): a UiPath project has no `.csproj`, so the editor analyzes the file without the project's references; only `uip rpa validate`/`build` decide.

```csharp
// always safe in a workflow or test case
using System;                          // Exception, TimeSpan
using System.Collections.Generic;      // List<T>, IDictionary
using UiPath.CodedWorkflows;           // [Workflow], [TestCase], LogLevel, IBeforeAfterRun, CodedWorkflowBase

// system.* (UiPath.System.Activities)
using UiPath.Core;
using UiPath.Core.Activities.Storage;        // storage APIs
using UiPath.Orchestrator.Client.Models;     // Orchestrator models

// testing.* (UiPath.Testing.Activities)
using UiPath.Testing;
using UiPath.Testing.Enums;                  // testing enums
using UiPath.Testing.Activities.TestData;    // test data queues

// uiAutomation.* (UiPath.UIAutomation.Activities); `using var app = uiAutomation.Open(...)` needs only Models and Enums
using UiPath.UIAutomationNext.API.Contracts;  // IUiAutomationAppService
using UiPath.UIAutomationNext.API.Models;     // UiTargetApp, TargetAppOptions, TypeIntoOptions and other *Options, TargetAnchorableModel, TargetAppModel, RuntimeTarget
using UiPath.UIAutomationNext.Enums;          // NAppOpenMode, NAppCloseMode, NInteractionMode, NCheckStateMode, NEmptyFieldMode (trigger enums: UiPath.UIAutomationNext.Triggers)
using UiPath.CodedWorkflows.DescriptorIntegration;  // a field, property or parameter typed IElementDescriptor / IScreenDescriptor
using <ProjectNamespace>.ObjectRepository;    // Descriptors.*; from a UI Library package: its package namespace

// excel.* (UiPath.Excel.Activities)
using UiPath.Excel;
using UiPath.Excel.Activities;
using UiPath.Excel.Activities.API;
using UiPath.Excel.Activities.API.Models;

// word.* (UiPath.Word.Activities)
using UiPath.Word;
using UiPath.Word.Activities;
using UiPath.Word.Activities.API;
using UiPath.Word.Activities.API.Models;

// powerpoint.* (UiPath.Presentations.Activities)
using UiPath.Presentations;
using UiPath.Presentations.Activities;
using UiPath.Presentations.Activities.API;
using UiPath.Presentations.Activities.API.Models;

using UiPath.Mail.Activities.Api;               // mail.*
using UiPath.MicrosoftOffice365.Activities.Api; // office365.*
using UiPath.GSuite.Activities.Api;             // google.*

using System.Data;                     // DataTable
using System.Linq;
using System.IO;
using System.Text.RegularExpressions;
```

### Platform types — do not reinvent

Import UiPath's types instead of defining project-local equivalents, which diverge from Orchestrator behaviour. Domain DTOs with no platform equivalent (`InvoiceLineItem`, `CustomerRecord`) are Coded Source Files.

| Platform type | From | Use for |
|---|---|---|
| `UiPath.Core.BusinessRuleException` | `UiPath.Core` (`UiPath.System.Activities`) | business-rule failures that must not retry: REFramework's `SetTransactionStatus` and Orchestrator mark the item Failed without retry, while a project-local exception of that name is a plain `Exception` and takes the system-error retry path |
| `UiPath.Robot.Activities.BusinessException` | `UiPath.Robot.Activities` | the same role in robot-side custom activity packages |
| `IResource` / `ILocalResource` | `UiPath.Core.Activities.Storage` (`UiPath.System.Activities`) | file and folder handles (§ IResource / ILocalResource) |
| `QueueItemDto` and related | `UiPath.Orchestrator.Client.Models` (`UiPath.System.Activities`) | queue items from `GetTransactionItem` or for `AddQueueItem` |
| `Descriptors.<App>.<Screen>.<Element>` | `.local/.codedworkflows/ObjectRepository.cs` | UI targets (§ Configure UI Targets) |
| `CodedWorkflow` | generated partial over `UiPath.CodedWorkflows.CodedWorkflowBase` | base of `[Workflow]`/`[TestCase]` classes; wrapper generation depends on this exact type |

```csharp
using UiPath.Core;
if (!Regex.IsMatch(hash, @"^[0-9a-f]{40}$"))
    throw new BusinessRuleException($"Computed hash '{hash}' does not match expected SHA1 format.");
```

### Coded Workflow Analyzer Rules

Four built-in rules with scope `Coded Workflow` run as Roslyn analyzers over the project's `.cs` files, all Error severity and on by default: a violation fails `uip rpa analyze`, `build` and `pack`, and Studio flags it too. Author to satisfy them:

| Rule | Trigger | Fix |
|---|---|---|
| **ST-NMG-017** | a class in the project's default namespace named like that namespace (class `Invoicing` in project `Invoicing`), Coded Source Files included | rename the class and its file (`InvoicingWorkflow`) |
| **ST-DBP-010** | more than one `[Workflow]`/`[TestCase]` attribute in one file (the two kinds count together) | one entry point per file |
| **ST-REL-001** | an input parameter collapsing into InOut (named like a tuple element, or `Output` with a single non-void return) with a different type than the returned one | make the types identical |
| **ST-USG-017** | `out` or `ref` on a `[Workflow]`/`[TestCase]` method parameter | return values or tuples |

### IResource / ILocalResource

O365, GSuite, Mail and file activities take `IResource`/`ILocalResource`, never a string path, which fails at run time; the `LocalResource(string)` constructor is internal.

```csharp
IResource file = system.GetResourceForLocalPath(@"C:\Reports\report.pdf", PathType.File);   // no existence check
if (system.PathExists(@"C:\Reports\report.pdf", PathType.File, out ILocalResource localFile)) { /* exists */ }
```

`PathType` is `File` or `Folder`.

### Code Quality and Runs

- Accept file and folder paths as arguments and resolve them against the run-time working directory (`Directory.GetCurrentDirectory()`, `Path.Combine`); a machine-specific absolute path in code or a default breaks on every other machine.
- `--input-arguments` names match the `Execute` parameters exactly (case-sensitive); escape backslashes in path values (`C:\\path\\file.txt`).
- Compile errors: fix Syntax → Type → Logic through the validation loop (SKILL.md Rule 3). Run failures: one root cause per retry, never bundled with a speculative change, at most 2 failed retries, then present the options ([../cli-reference.md § Smoke Test](../cli-reference.md#smoke-test)).
- Shell: `> /dev/null 2>&1`, never `nul` (it creates a file on Windows); `rm`/`ls`/`cp` in bash; `uip rpa` flags are kebab-case.

## Conditional Sections

Each section below is read on its own trigger, listed in codedworkflow-reference.md § Task Navigation — Coded.

## Initialize a New Coded Project

Only when the user asked for a coded project ("coded", ".cs", "C# workflow"); otherwise the project is XAML, with the coded steps [../coded-vs-xaml-guide.md](../coded-vs-xaml-guide.md) puts in it. There is no coded-project command: create the project with `init` per [../environment-setup.md § Step 0.3](../environment-setup.md#step-03-creating-a-new-project), which scaffolds XAML either way.

1. Read the scaffolded `project.json` and build on its defaults (schema version, runtime options, dependencies); never replace it. Leave the scaffolded `Main.xaml`/`TestCase.xaml` in place: `.xaml` and `.cs` coexist.
2. Plan the files: one per logical step, Coded Source Files for shared models and helpers, test cases with Given/When/Then and optional hooks ([../environment-setup.md § Designing Project Structure](../environment-setup.md#designing-project-structure)).
3. Install the packages the services need (§ Add a Dependency; service map in [codedworkflow-reference.md § Coded Quick Reference](codedworkflow-reference.md#coded-quick-reference)) before the first command that loads the project (Rule 19a).
4. Add the files per the sections below, then validate each until clean.

## Add a Test Case File

Test cases (Given-When-Then: Arrange, Act, Assert) live in any project type, Process included. Write them as in § Add a Workflow File, with `[TestCase]`, and:

- Register a `designOptions.fileInfoCollection` entry: `editingStatus: "InProgress"`, `testCaseType: "TestCase"`, `publishAsTestCase: true` ([../../assets/json-template.md](../../assets/json-template.md)); never an `entryPoints` entry, in any project type.
- Data-driven: parameter defaults (`public void Execute(string browser = "chrome.exe")`) and optionally a `.variations/` file; CLI data sources: [../testing-guide.md § Data-Driven Testing](../testing-guide.md#data-driven-testing).
- Change `editingStatus` to `"Publishable"` only when the user asks.
- Shared setup for every test: [codedworkflow-reference.md § Extending CodedWorkflow with Partial Classes](codedworkflow-reference.md#extending-codedworkflow-with-partial-classes).
- UI tests take descriptors from `ObjectRepository.cs` (§ Configure UI Targets).

```csharp
using System;
using UiPath.CodedWorkflows;

namespace MyTestProject
{
    public class TestInvoiceCreation : CodedWorkflow
    {
        [TestCase]
        public void Execute()
        {
            // GIVEN
            string invoiceId = "INV-001";
            // WHEN
            var result = workflows.CreateInvoice(invoiceId: invoiceId, amount: 1500.00m);
            // THEN
            testing.VerifyExpression(result.success, "Invoice creation should succeed");
            testing.VerifyAreEqual("POSTED", result.status, "Invoice should be in POSTED status");
        }
    }
}
```

`testing` assertions: `VerifyExpression(bool condition, string outputMessage = null)`, `VerifyAreEqual<T>(T expected, T actual, …)`, `VerifyAreNotEqual<T>(T notExpected, T actual, …)`, `VerifyContains(string full, string part, …)`, `VerifyRange(double value, double min, double max, …)`; test data queues: `SetTestDataQueueItems(...)`, `GetTestDataQueueItem(...)`.

## Add a Coded Source File

Plain `.cs` for data models and DTOs, helper and utility classes, enums, constants, extension methods and business logic to test on its own: no `CodedWorkflow` base, no attribute, no `project.json` entry, several related classes per file allowed. Namespace = project name; name each class after its content, never like the project (ST-NMG-017 covers every class in the default namespace); only the usings it needs.

```csharp
using System;

namespace MyProject
{
    public class InvoiceData
    {
        public string InvoiceNumber { get; set; }
        public decimal Amount { get; set; }
        public DateTime DueDate { get; set; }
        public bool IsOverdue => DueDate < DateTime.Now;
    }
}
```

## Edit or Remove a Workflow File

**Edit:** keep its namespace, base class, attribute and method name. Changed parameters in a Process project update its `entryPoints` `input`/`output`. Validate until clean.

**Remove:** delete the `.cs`. Process projects: remove its `entryPoints` entry, and repoint `main` if it was the main file. A test case: remove its `fileInfoCollection` entry.

## API Discovery

Before writing C# in a project that already holds `.cs` files, learn its conventions: Glob `**/*.cs`, leaving `.local/.codedworkflows/` and `.codedworkflows/` out of the count (they stay readable for APIs), and read 5 diverse files, or all when fewer; with none, follow the templates. Read `.local/.codedworkflows/ObjectRepository.cs` (UI descriptors) and `CodedWorkflow.cs` (available services) when present. Match the usings, namespace, class shape, service calls, argument and return patterns, logging, error handling and descriptor use you find; verify service method names there or with `uip rpa packages inspect`, never by guess.

## Configure UI Targets (Object Repository)

For any `uiAutomation.*` code. Read the UIA package guide (`{PROJECT_DIR}/.local/docs/packages/UiPath.UIAutomation.Activities/ui-automation-guide.md`) in full first (Rule 7); target configuration, indication fallback and multi-step flows are in the target-capture orchestration reference it mandates. Configure every missing target first, through `uia-configure-target`, then write the code with real descriptor paths; never call the internal `uip rpa uia` CLIs outside that flow, which skips selector improvement and OR registration. Runtime selector recovery: [uia-policies-catalog.md § Runtime Selector Failure Recovery](../uia-policies-catalog.md#runtime-selector-failure-recovery).

Finding descriptors, in order:

1. Read `ObjectRepository.cs`. A missing file, or an empty `public static class Descriptors { }`, means Studio has not generated it, not that nothing is registered: regenerate it (below) before concluding anything. Member names are not OR names verbatim and the app segment is not always the app name (package guide § Descriptor Naming): re-read the file before deciding a descriptor is missing.
2. Inspect UI Library or descriptor packages in `project.json` (`*.Descriptors`, `*.UILibrary`) with `uip rpa packages inspect` (it checks the local cache); not found → read the `.metadata` files under `~/.nuget/packages/<package-name>/<version>/contentFiles/any/any/.objects/`. An `.objects/` subfolder without `.metadata` is no valid app.
3. Still missing: capture with `uia-configure-target`; for elements that appear only after interaction (a form opened by a click), the indication commands (UIA docs), run from the project directory.
4. UITask (ScreenPlay) only for genuinely brittle selectors, never first.
5. Selector-only targets (`TargetAppModel` + `Target.FromSelector`, selectors captured by the UIA CLI) only where the package's coded authoring guide § Selector-Only Targets allows (no Object Repository by design, or runtime-computed selectors); never a hand-typed selector or a raw URL/BrowserType `TargetAppModel`.

- Every Object Repository target is `Descriptors.<App>.<Screen>.<Element>`, with `using <ProjectNamespace>.ObjectRepository;` (descriptors from a UI Library package: `using <PackageNamespace>.ObjectRepository;`); without it, `CS0103: The name 'Descriptors' does not exist`. Never the `string target` overloads (`app.TypeInto("First Name Input", …)`) or a constants class of OR names because `ObjectRepository.cs` is missing: regenerate it. String overloads are for names computed at run time.
- After capture, re-read `ObjectRepository.cs` and find the reference IDs `uia-configure-target` returned to get the exact paths. Per-file `validate` regenerates it once a `[Workflow]`/`[TestCase]` `.cs` exists on disk: `uip rpa validate --file-path "<FILE>.cs" --project-dir "<PROJECT_DIR>" --output json`, then read it. Service accessors and `workflows.*` do not refresh this way (Rule 19a). `uip rpa get-object-repository --project-dir "<PROJECT_DIR>" --output json` lists OR names, not C# members.
- Each `UiTargetApp` from `Open`/`Attach` is bound to its screen: an element of another screen fails with `"Target name 'X' is not part of the current screen."`.
- Re-read `.objects/` metadata after an Object Repository reset; never reuse an earlier AppVersion reference.

## Add a Dependency

```bash
uip rpa packages install --project-dir "<PROJECT_DIR>" --packages 'id=<PACKAGE_ID>,version=<VERSION>' --output json
```

Choose each version with SKILL.md § Resolving Packages & Activity Docs, Step 1, and install only what the project needs. The CLI writes `project.json` and restores; re-read `project.json` if later steps need it. There is no `uip rpa add-dependency` (`error: unknown command 'add-dependency'`), and `dependencies` is never hand-edited ([../cli-reference.md § packages install](../cli-reference.md#packages-install)). Third-party packages use the same command: [codedworkflow-reference.md § Third-Party NuGet Packages](codedworkflow-reference.md#third-party-nuget-packages).

## Common Issues and Fixes

| Issue | Cause | Fix |
|---|---|---|
| `system.SetTransactionStatus(…, analytics, output, …)` fails at run time with `A variable, RuntimeArgument or a DelegateArgument already exists with the name '<key>'` | an `analytics` or `output` key named like an activity argument, or set in both | [../xaml/common-pitfalls.md § Queue Activity Gotchas](../xaml/common-pitfalls.md#queue-activity-gotchas), item 4 |
| `system.GetQueueItems(…)` with `from`, `to` or `duration` fails with `OrchestratorHttpException: The property 'CreationTime' cannot be used in the $filter query option` | the tenant's Strict API setting refuses date and duration filters | [../xaml/common-pitfalls.md § Queue Activity Gotchas](../xaml/common-pitfalls.md#queue-activity-gotchas), items 1–2 |
| "Studio X.X.X does not have interop support" | only against Studio Desktop older than 26.2 | `--studio-dir "<STUDIO_DIR>"` at a 26.2+ build, or drop the Desktop override and run headless |
| No Studio instances found | only `diff`/`focus-activity` need Studio Desktop | `uip rpa studio start --project-dir "<PROJECT_DIR>"` if you need Desktop; otherwise re-run, headless relaunches |
| Stale pipe / ENOENT | a Studio instance crashed or closed | the tool retries; if it persists, re-run or restart Studio Desktop |
| Workflow cannot be found | the file is missing from `entryPoints` (Process projects) | add the entry |
| Service property not available | missing package | § Add a Dependency |
| Timeout | the first headless call on a cold NuGet cache takes 30–90 s | `--timeout 600` |
| "Cannot select item. It was not found among existing items" | the `Item` matches no option (text or casing) | read the control's `items` through the interact CLI (SelectItem usage guide, routed from the UIA package guide § Documentation) and pass one verbatim; `TypeInto` only for type-ahead combos or controls the guide's probe finds not select-drivable |
| `packages inspect` cannot find a UI Library package | private or local feed | `--nupkg-path`, or the `.metadata` files (§ Configure UI Targets, step 2) |
| `CS0103` on an `Execute` default value | defaults are copied verbatim into the generated `*+Activity.cs` wrapper, where class consts and fields are out of scope | self-contained literals (`"output"`, `2`, `null`), never a const, static or member |
| `CS1737: Optional parameters must appear after all required parameters` in `WorkflowRunnerService` | an In default with an InOut parameter without one | § Add a Workflow File, step 3 |
| An argument default ignored: `""` arrives | `--input-arguments key=` passes an empty string, which overrides the default | omit the flag |
| Runs invoke stale code after a signature change, or `run` fails in `.local/install/<Class>+<Class>Activity.cs` with `There is no argument given that corresponds to the required parameter` | the generated wrapper did not regenerate | re-run `uip rpa build`; never hand-patch generated files under `.local/` |
| `validate`, `run` or `debug start` fail with `CS0246 'CodedWorkflow' could not be found` and `CS0103` on `uiAutomation`/`Log` while `build` is green | `.local/.codedworkflows/CodedWorkflow.cs` is missing: the host generates it only when loading a project that already has a `[Workflow]`/`[TestCase]` `.cs`, so a host that loaded without one never emits it | prevent per Rule 19a; already stale: `uip rpa project close --project-dir "<PROJECT_DIR>"`, then `validate` |
| `build` fails with `CS0103 'Log'`, `CS0103 'serviceContainer'` in `.generated/CodedWorkflow.g.cs` and `CS1503 cannot convert … to 'UiPath.CodedWorkflows.CodedWorkflowBase'` while `validate` is clean | a `partial class CodedWorkflow` part without `CodedWorkflowBase` | add `: CodedWorkflowBase` ([codedworkflow-reference.md § Extending CodedWorkflow with Partial Classes](codedworkflow-reference.md#extending-codedworkflow-with-partial-classes)) |
| `CS0103 'uiAutomation'` (or `CS1061` on `workflows.<Workflow>`) with `CodedWorkflow.cs` present and `build` green | a package or cross-called workflow added after the first load | reload per Rule 19a |
| `ObjectRepository.cs` missing, empty or stale after capture | it regenerates on per-file `validate` once a `[Workflow]`/`[TestCase]` `.cs` exists | write the stub before the first command (Rule 19a), validate once, re-read; never switch to string target names |
| Errors only in `.local/` generated files (`WorkflowRunnerService.cs` missing or stale, `CS*` in `.local/install/<Class>+<Method>Activity.cs`; project `validate` or `run` flipping with unchanged sources) | CLI codegen regenerates the wrappers unreliably, and a cached headless Studio holds stale state | judge health by `build` and per-file `validate` on authored sources: these are cache errors, not source defects. Recover in order: (1) delete only the stale wrappers under `.local/install/` (and a corrupt `WorkflowRunnerService.cs`); (2) `uip rpa project close --project-dir "<PROJECT_DIR>"`; (3) per-file `validate` on one coded file (rewrites `.local/.codedworkflows/`), then `uip rpa build` once (rewrites `.local/install/`; `build` alone does not restore `.codedworkflows/`); (4) run each workflow or test with `uip rpa run --skip-build`. Never `rm -rf .local/`: a cold restore destabilizes codegen further and re-pays the 30–90 s restore. Never add `[TestCase]` files to `entryPoints` (Rule 15). If tests keep tripping the proxy, keep pure logic in a Coded Source File (Rule 19) and assert on it directly, at the cost of integration coverage of the workflow proxy. |
