# Environment Setup

<!--skill-flavor:host-scope:start-->
<!--skill-flavor:host-scope:end-->

## Step 0.3: Creating a New Project

`init` always scaffolds XAML: `BlankTemplate` → `Main.xaml`, `TestAutomationProjectTemplate` → `TestCase.xaml`, `LibraryProcessTemplate` → XAML library workflows; no flag makes it coded. For coded mode run the same `init`, then add `.cs` workflows and their `entryPoints` per [coded/operations-guide.md § Add a Workflow File](coded/operations-guide.md#add-a-workflow-file-to-existing-project); keep the scaffolded `Main.xaml`/`TestCase.xaml` unless the user asks for coded-only. `--expression-language` sets the syntax inside XAML only; `.cs` workflows work in `VisualBasic` and `CSharp` projects alike. Choose the template first (§ Template selection).

```bash
uip rpa init --name "<NAME>" --location "<PARENT_DIR>" --template-id "BlankTemplate" \
  --expression-language <VisualBasic|CSharp> --target-framework <Windows|Portable> \
  --description "<DESCRIPTION>" --output json
```

| Flag | Values | Default |
|---|---|---|
| `--name` | project folder name | required |
| `--location` | parent directory | current directory |
| `--template-id` | `BlankTemplate`, `LibraryProcessTemplate`, `TestAutomationProjectTemplate` | `BlankTemplate` |
| `--template-package-id` | a template's NuGet ID; overrides `--template-id` | — |
| `--template-package-version` | template version | latest |
| `--expression-language` | `VisualBasic`, `CSharp`; immutable | none: pass it (Rule 2a) |
| `--target-framework` | `Windows`, `Portable` (Cross-platform), `Legacy` (Windows - Legacy); immutable | none: pass it; omitted → Windows |
| `--description` | text for `project.json` | none |
| `--skip-solution-registration` | inside a solution folder, keeps the project out of the enclosing `.uipx` (scratch or probe projects) | off |

Beyond Rule 2a: cross-platform runtimes include Linux, containers and serverless; a request needing both a cross-platform runtime and a Windows-only capability is contradictory, so say so. Windows - Legacy is a last resort (explicit ask or hard .NET 4.6.1 need, never inferred from VB.NET or classic non-"X" activities) and is created in Legacy mode, not through this `init`. Studio Web opens a Portable project only when every workflow is XAML with VB expressions; otherwise it reports `20042 Project has coded workflows` or `20021 ... unsupported programming language: CSharp`, and the project opens only in Studio Desktop.

Headless Studio needs no `--studio-dir`; pass it only when Studio Desktop is forced (`UIPATH_RPA_TOOL_USE_STUDIO=1`, or `diff`/`focus-activity`) and registry detection fails. `init` may return `success: false` while creating files: check for the project directory and `project.json` before retrying.

### Template selection

| User says | Action |
|---|---|
| a template name ("REFramework", "SAP template", "based on X template") or a domain pattern (SAP, ERP, banking, mainframe) | `uip rpa templates search --query "<term>" --output json`, then the rules below |
| "library", "library project" | `--template-id LibraryProcessTemplate` |
| "test project", "test automation" | search `"Test Automation Framework"` and create from the Official template ([testing-guide.md § Test Automation Framework](testing-guide.md#test-automation-framework)); `--template-id TestAutomationProjectTemplate` only when the user asks for a blank test project |
| nothing template-related | `--template-id BlankTemplate` |

`templates search` needs no open project; `--query` filters (omit it to list all), `--limit` defaults to 20, `--include-prerelease` is off. Each `Data` item has `packageId`, `version`, `title`, `description`, `authors`, `source`, `tags`. Evaluate top-down:

- The user named a non-Official variant ("Enhanced REFramework", "Lite ReFrameWork", a package name) and a `Marketplace` item's `title` or `packageId` contains that qualifier: ask, offering the Official item and that Marketplace item.
- Exactly one `source == "Official"` item and no non-Official template named: take it without asking.
- Several Official items: present `packageId`, `version`, `title`, `description` and ask.
- No Official item, one or more Marketplace items: present them and ask; never pick a Marketplace template silently.
- No results: tell the user and use `BlankTemplate`.

Create from the chosen package with `--template-package-id` (and `--template-package-version`, or omit it for the latest), still passing `--target-framework` and `--expression-language`.

### After Creation

1. Run `uip rpa project open --project-dir "<PROJECT_DIR>"`.
2. In a template project (REFramework and others), read the scaffolded workflows before writing: they are the template's, not placeholders (XAML Rule 18).
3. A process that uses UI automation or leaves an application window open needs `runtimeOptions.requiresUserInteraction: true` in `project.json`: `init` writes `false`, which makes it a background process.

## Edge case: requiring Studio Desktop

`uip rpa` uses headless Studio (Helm, the `UiPath.Studio.Helm.{Platform}` NuGet package), launched on first use. Only these commands need a running Studio Desktop:

| Command | Behaviour |
|---|---|
| `uip rpa files diff` | opens an interactive diff window; returns when the user closes it |
| `uip rpa focus-activity` | highlights an activity in the active designer; against headless it succeeds doing nothing, so `success: true` proves no focus |

`uip rpa instances list --output json` (hidden) confirms a running Desktop instance; `uip rpa studio start --project-dir "<PROJECT_DIR>" --output json` starts one. If registry resolution fails, pass `--studio-dir` with the Studio installation root. `UIPATH_RPA_TOOL_USE_STUDIO=1` forces Desktop for every command and loses the headless benefits. If `studio start` fails with `does not support rpa-tool` or `Requires Studio <MIN_VERSION>+`, this Studio has no rpa-tool interop: do not retry or ask for an upgrade; continue headless per [cli-reference.md § Headless Studio (Helm) vs Studio Desktop](cli-reference.md#headless-studio-helm-vs-studio-desktop).

## Project Structure Reference

| Path | Meaning |
|---|---|
| `project.uiproj` | name, description, type and main workflow; `pack` takes the name and description from here (§ Name, description, and main workflow) |
| `*.cs.json` | Studio-generated; never create |
| `~*.xaml`, `~*.cs` | Studio Desktop backups of unsaved changes (§ Rules, Rule 5) |
| `.codedworkflows/`, `.local/.codedworkflows/` | generated coded support (`ConnectionsFactory.cs`, `ISConnections.cs`; `ObjectRepository.cs`, `CodedWorkflow.cs`, `WorkflowRunnerService.cs`) |
| `.entities/EntitiesStore.json` | Data Fabric entity manifest: committed, the source of truth for bound entities, managed by `uip rpa data-fabric-entities install`; the compiled assemblies in `.local/.entities/` regenerate on demand |
| `.local/` | restored packages, `docs/packages/` activity docs, generated files |
| `.objects/` | Object Repository metadata |
| `.project/JitCustomTypesSchema.json` | JIT custom type definitions |
| `.storage/.design/<bucket>/`, `.storage/.runtime/<bucket>/` | activity resources: design-time only (not packed), or packed into the package |
| `.variations/` | data-driven test parameters (Tests projects) |

`project.json`: `name` and `description` are copies of the values in `project.uiproj` (§ Name, description, and main workflow); `main` the default workflow, run when none is given; `dependencies` NuGet ranges (`[1.0.0]` exact, `[1.0.0, )` minimum, `[1.0.0, 2.0.0)` below 2.0.0); `expressionLanguage` `VisualBasic` (default) or `CSharp`; `targetFramework` `Windows` (Windows-only .NET), `Portable` (cross-platform .NET) or `Legacy` (.NET Framework 4.6.1), both fixed at `init`; `designOptions.outputType` `Process`, `Library` or `Tests`; `entryPoints` only in Process projects (Tests and Library: `[]`); `runtimeOptions.requiresUserInteraction` `false` makes a Process a background process (Studio: *Starts in Background*; the Background Process template ships `false`, REFramework `true`).

### Name, description, and main workflow

`project.json` and `project.uiproj` both hold these three values. To change the description or the main workflow, edit both files so that they agree: `validate`, `build`, and `pack` do not report a difference.

| Value | `project.json` | `project.uiproj` | `pack` takes it from |
|---|---|---|---|
| Name (package ID) | `name` | `Name` | `project.uiproj` |
| Description | `description` | `Description` | `project.uiproj` |
| Main workflow | `main` | `MainFile` | `project.json` |

- `pack` writes the winning value to both files inside the `.nupkg` and leaves the project folder unchanged. A description edited only in `project.json` never reaches the package.
- A project without `project.uiproj` packs with the `project.json` values. Do not create the file by hand.
- Changing the name also changes the package ID, so the next publish creates a new package and not a new version of the old one, and it changes the namespace that coded workflows must use. Confirm with the user first.

### Rules

1. **Dependencies through the CLI:** add or update them with `uip rpa packages install`, never by editing `dependencies`.
2. **Do not edit `.local/` or `.objects/`:** the build manages them.
3. **`main` entry point:** runs when no file is given; `entryPoints` is populated only in Process projects.
4. **`--project-dir`:** pass it to every `uip rpa` command (SKILL.md § Project and Mode).
5. **`~<name>` files are Studio Desktop backups, not workflows.** While a file is open in Studio Desktop with unsaved changes, Studio writes the designer's copy beside it as `~<name>` (`~Main.xaml`, `~Process.cs`) every few seconds and marks it hidden; `find` and `ls` still list it. Studio deletes it on save or clean close, and after a crash offers to recover it on the next open. `build` and `pack` exclude every `~*` file, as do Studio's Git integration and project tree.
   - Exclude `~*` when listing or counting workflows: `find "<PROJECT_DIR>" -name "*.xaml" -not -name "~*"`. Never read one as source, edit, validate, invoke or register it in `project.json`.
   - Never delete, rename or move one: Studio owns it, and it is the user's only copy of unsaved designer work.
   - Never stage or commit one; the `.gitignore` pattern is `~*`.
   - Whichever copy is saved last overwrites the other. If `~<name>` exists before your first edit of `<name>` this session, the unsaved changes are the user's: ask them to save or discard `<name>` in Studio before you edit it. If it appeared only after your own edits or runs, continue, and tell the user in the final report that Studio Desktop holds unsaved changes to `<name>` and that saving them there overwrites your edits.

## Designing Project Structure

Split by the task: one simple task is one root workflow (`Main.xaml` or `Main.cs`); a multi-step process is a root that invokes one workflow per step. Mode: [coded-vs-xaml-guide.md](coded-vs-xaml-guide.md), whose § Hybrid Project Patterns shows mixed layouts.

- Shared data structures are Coded Source Files (`InvoiceData.cs`), in XAML projects too: XAML cannot define types, and typed DTOs end DataTable column-name guessing.
- Repeated logic is a reusable XAML workflow or a helper Coded Source File; complex business rules live in typed Coded Source Files or their own workflows, for reuse and tests.
- Tests: one test case per scenario; shared setup through `partial class CodedWorkflow : CodedWorkflowBase, IBeforeAfterRun` in `CodedWorkflowHooks.cs` (coded) or Test Activities (XAML).

### Designing for Reuse

One workflow file performs one meaningful action and is named for it (`ProcessInvoice.xaml`, `LoginToApplication.xaml`); split at roughly 20–30 activities, and keep inline what Rule 4b keeps. UI workflows act on applications and hold no business rules; business workflows decide and never touch UI; reads and writes stay apart (`GetCustomerInfo.xaml`, `ChangeCustomerInfo.xaml`), so UI and rule changes stay independent. Compose with Invoke Workflow File (coded: `workflows.StepName()`), arguments named per Rule 4c. UI workflows on one application share its window ([uia-starter-guide.md § Targets](uia-starter-guide.md#targets)). Choose Sequence, Flowchart or State Machine by the flow's shape ([xaml/canvas-layout-guide.md](xaml/canvas-layout-guide.md)); high-volume transactions use dispatcher/performer queues ([reframework-guide.md § Execution Mode: Queue-Driven](reframework-guide.md)). Promote only as reuse appears: inline → separate workflow → shared library ([library-authoring-guide.md](library-authoring-guide.md)) → UI Library for shared selectors ([uia-policies-catalog.md § Object Repository as a Published UI Library](uia-policies-catalog.md#object-repository-as-a-published-ui-library)).

```
Project/
├── Main.xaml          # orchestration only
├── Framework/         # init, cleanup, error handling, app open/close
├── BusinessLogic/     # process rules and transactions
├── Utilities/         # process-agnostic helpers (formatters, screenshots)
└── Data/              # config files, templates
```

## Project Conversion (expressionLanguage / targetFramework)

Rule 23 forbids changing either field: `expressionLanguage` invalidates every expression, `targetFramework` package references and activity compatibility. Never convert in place. When the user asks: (1) confirm; (2) copy the project to a temporary folder; (3) create a new project with `uip rpa init --expression-language <VisualBasic|CSharp> --target-framework <Windows|Portable>` (Windows - Legacy in Legacy mode instead); (4) recreate every workflow; (5) delete the copy only after a successful rebuild and the user's agreement.

## Project Context Discovery

Settle this before the session's first `.xaml`/`.cs` `Write`/`Edit`, judging the project as you found it: the discovery agent applies the same skip gate to the files it reads, so an untouched `Main.xaml` you already edited would count as authored. If the session edited a workflow before the check ran, judge the files as they were before that change.

Decide from the task text and the files alone, in this order:

1. The task's own material names the files to change and states their contracts (a specification of the change, an edit request on named files): no discovery and no context files; read the named files and `project.json` instead.
2. `.claude/rules/project-context.md` present: its first line is `<!-- discovery-metadata: cs=N xaml=N deps=N -->`. Count `**/*.cs` (excluding `.local/` and `.codedworkflows/`), `**/*.xaml` and the `project.json` dependency keys, never `~*` backups (§ Rules, Rule 5). When any count differs from its stored value by 60–70% or more (`abs(current - stored) / max(stored, 1) * 100`), run the discovery flow; otherwise proceed.
3. File absent: apply the skip gate, then the discovery flow unless it trips.

### Skip gate: nothing to discover yet

Spawn no discovery agent when any condition holds:

| Condition | Check |
|---|---|
| Greenfield | no `project.json` before this session |
| Empty | `**/*.xaml` + `**/*.cs`, excluding dot-directories, `obj/`, `bin/` and `~*` backups, counts 0 |
| Fresh scaffold | one file, untouched: `Main.xaml` (process/template), `NewActivity*.xaml` (library), `TestCase.xaml` (test) or `Main.cs` (coded), with an empty root `Sequence`, only `Comment` activities, or an empty `Execute` body |

When the gate trips, write no context files now; after the build, write both files yourself with the discovery-flow paths and `AGENTS.md` markers.

### Discovery flow

1. Spawn the project discovery agent and wait for it: the registered `uipath-project-discovery-agent` when available, otherwise a subagent with [`../agents/uipath-project-discovery-agent.md`](../agents/uipath-project-discovery-agent.md) as its instructions and write access (read-only works through step 3).
2. It writes the context files and returns a `context-files:` status line plus the document. Use that document this session; do not re-read or rewrite what it wrote.
3. Only on `context-files: not-written` (read-only host or write error), write the returned content to `.claude/rules/project-context.md` (create `.claude/rules/`) and to the root `AGENTS.md`: between existing `<!-- PROJECT-CONTEXT:START -->` / `<!-- PROJECT-CONTEXT:END -->` markers, or appended as a fenced block.
4. On `SKIP: <reason>`, treat it as a tripped gate.
