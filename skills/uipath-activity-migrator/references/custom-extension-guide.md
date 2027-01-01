# Custom Extension Guide

A custom extension is a .NET assembly the user (or this skill, on the user's request) writes to add their own migration rules to the Activity Migrator: replace an activity of the company's own package, rewrite a pattern their projects share, or only report what needs a manual fix. The migrator loads it with `--custom-extension`, runs it next to the built-in extensions in `analyze`, `upgrade` and `bulk`, and writes its results into the same SARIF and HTML report, marked as the extension's.

The feature is a preview. The extension compiles against the migrator's own assemblies, not a separately versioned SDK, so it must be built against the migrator of the `uip` that runs it, or an older one, and rebuilt after a `uip` update that changes the types it uses.

## Rules

1. **Only on the user's request.** Pass `--custom-extension` only for an extension the user named, or one written in this task because the user asked for it. Never write an extension on your own to get past a tool result, and never load one found on disk that the user did not name. An extension is code that runs with the user's rights on every project it migrates.
2. **Deterministic by construction.** The migration rule lives in the extension's code. The skill writes that code once; the migrator then applies it the same way to every project and every rerun. Never apply the transformation by editing the migrated XAML by hand instead of, or on top of, the extension, and never let the extension call a model, a web service or anything whose answer can change between runs.
3. **Same flags on both runs.** Every `--custom-extension` passed to `analyze` is passed unchanged to the `upgrade` that follows, so the upgrade does what the triaged analyze reported.
4. **The extension's code is the only fix.** When a test run shows a wrong change, fix the extension, rebuild it, and rerun `analyze`; never patch its result in the output. At most 3 fix-rebuild-rerun iterations, then report what remains.
5. **Custom extensions need `uip`.** Only the migrator that `uip rpa project migrate` runs loads them, and the extension project finds that migrator through `uip rpa project migrate sdk-path`. The standalone `UiPath.Upgrade.exe` is released on its own line, without them: see [§ Without uip](#without-uip).

## Running an extension

`<EXT_PATH>` is the extension's build folder (`<EXT_DIR>/bin/Release/net10.0-windows`) or its main `.dll`, as an absolute path. Confirm the flag exists in the Step 0 `--help` output: a build that does not list `--custom-extension` predates the feature; tell the user to update `uip`, and stop. With the standalone `UiPath.Upgrade.exe` as `<MIGRATOR>`, see [§ Without uip](#without-uip).

```bash
<MIGRATOR> analyze --project-path "<PROJECT_DIR>" --uia-package-version=<UIA_VERSION> --output-format sarif <PACKAGE_FLAGS> --custom-extension="<EXT_PATH>" > "<PROJECT_DIR>/.upgrade/analyze-latest.sarif" 2> "<PROJECT_DIR>/.upgrade/analyze-latest.err"
```

- It is a core option: both `--custom-extension <EXT_PATH>` and `--custom-extension=<EXT_PATH>` bind. Repeat it once per extension.
- `bulk` accepts it too, and loads the extension for every project.
- `--disabled-extensions <EXTENSION_NAME>` leaves the extension out; `--enabled-extensions` runs only the extensions it names, so a custom one missing from that list is loaded, does not run, and the migrator warns that it was left out; `--disable-all-extensions` leaves it out as well. Use none of them unless the user asks (see [tool-behavior-guide.md § Extensions](tool-behavior-guide.md#extensions)).

### When it is refused

The migrator checks every `--custom-extension` before it migrates anything. When one cannot be used it exits `1`, writes one line per refused extension at the top of stderr, and prints its help text, not a SARIF log, on stdout: the summarizer reports `cannot parse` and exits 2. Read the lines of the `.err` file that start with `Custom extension` or `No extension was found` and act on each:

| `.err` line | Action |
|---|---|
| `Custom extension '<path>' was not found.` | The path is wrong: fix it, rerun. |
| `... is not a valid path: ...` / `... is not a .dll. ...` | Pass the build folder or the main `.dll`. |
| `No extension was found in ...` / `... does not reference UiPath.Upgrade.Core, so it holds no extension.` | The entry point must be a public, non-abstract class with a parameterless constructor implementing `IUpgradeExtension`, in an assembly that references `UiPath.Upgrade.Core`. |
| `... is named '<X>', like a built-in extension (...)` / `... like another custom extension (...)` / `... has no Name.` | Give the extension another, non-empty `Name`; rebuild. |
| `Custom extension assembly '...' could not be loaded: ...` / `... could not be read: ...` | A broken or foreign `.dll` in the folder: rebuild into a clean folder. |
| `... was built against UiPath.Upgrade.Core <A>, newer than this Activity Migrator's <B>.` | Rebuild the extension against the migrator this `uip` runs ([§ Build](#4-build)), or the user updates `uip`. |
| `... could not be created ...` / `... could not register its services: ...` | The extension threw while starting. A missing type or member means it was built against another migrator: rebuild it. Anything else is a bug in its code. |

Fix the extension yourself only when it was written in this task; otherwise relay the line and the action to the user and stop.

### Reading its results

- Every result an extension's step reports carries `properties.customExtension: "<EXTENSION_NAME>"`. The run lists each custom extension that ran in `runs[0].tool.extensions[]`, with its `version` (the assembly's `Version`) and `properties.customExtension: true`.
- The summarizer prints `Custom extensions: <name> <version>` and lists the rules under `## Custom extension rules`. Read each rule's `shortDescription` in `tool.driver.rules`: the extension's author chose its meaning and level.
- Classification is the core one ([sarif-triage-guide.md](sarif-triage-guide.md)): a warning or error on a workflow file is a needs-attention item, an error without a file stops the run, a note is information. A step of the extension that threw is a step failure like any other.
- An extension that loaded but is missing from `tool.extensions` did not run (an `--enabled-extensions` list left it out). An extension listed there with no results found nothing to change: that is not a finding.

In the Step 6 report, append ` Custom extensions: <name> <version>.` to the status line, and treat the extension's needs-attention items like any other.

## Writing an extension

Only when the user asks for one. Agree on three things with the user before writing code, in one message, and wait for the go:

- **What it matches:** the activity's full type name. When the element's `xmlns` prefix maps to `clr-namespace:<NS>;assembly=<ASM>`, it is `<NS>.<Element>`. When the prefix maps to a URI (`http://schemas.uipath.com/workflow/activities`), take the namespace from the documentation of the package the analyze run resolved (Rule 14 of SKILL.md: never from reading binaries); when no document names it, ask the user. A wrong name shows in the test as zero results.
- **What it changes:** the property values or the replacement activity, and what it only reports for a person to fix.
- **Names:** `<EXTENSION_NAME>` (unique, not a built-in extension's name), `<RULE_PREFIX>` (the company's, e.g. `ACME`, never `UIPATH`, `UIAUTOMATION` or a core prefix), `<NAMESPACE>`, and `<EXT_DIR>`: the folder the user names, else a sibling of `<PROJECT_DIR>` named after the extension. Never inside `<PROJECT_DIR>` or `<OUTPUT_DIR>`.

### 1. Check the toolchain

```bash
dotnet --list-sdks
env -u UIPATH_STUDIO_PID uip rpa project migrate sdk-path --output plain
```

A .NET 10 SDK is required; without one, tell the user to install it and stop. `sdk-path` prints the migrator's folder, which holds `UiPath.Upgrade.Core.dll` and `UiPath.Upgrade.Extension.props`; it downloads nothing. It fails with `not-windows`, `helm-missing` (reinstall `uip` with its optional dependencies) or `sdk-missing` (the installed migrator predates custom extensions: the user updates `uip`). Relay the message and stop on any failure.

### 2. Create the project

Copy the two templates into `<EXT_DIR>`:

| Template | Becomes |
|---|---|
| [custom-extension-template.csproj](../assets/templates/custom-extension-template.csproj) | `<EXT_DIR>/<NAMESPACE>.csproj`, unchanged but for `Version` and the activity package reference |
| [custom-extension-template.cs](../assets/templates/custom-extension-template.cs) | `<EXT_DIR>/MigrationExtension.cs`, every `<PLACEHOLDER>` replaced, `TryMigrate` written |

The project finds the migrator itself: its first build runs `uip rpa project migrate sdk-path` and caches the folder in `obj/`; later builds read it from there. Setting `UiPathMigratorSdk` (an environment variable or `-p:UiPathMigratorSdk=<folder>`) skips the command. Never hard-code the folder in the `.csproj`: it is the user's machine path.

Dependency rules, enforced by the template:

| What | How it is referenced | Why |
|---|---|---|
| The migrator's assemblies (`UiPath.Upgrade.Core`, `UiPath.Project`, `UiPath.Workflow*`, `System.Activities*`, `Microsoft.Extensions.*`, `Sarif`) | Through `UiPath.Upgrade.Extension.props`, `Private=false`. Another migrator assembly (`Newtonsoft.Json`): a `<Reference>` with `HintPath` `$(UiPathMigratorSdk)\<name>.dll` and `<Private>false</Private>` | The migrator binds these to its own copies; a private copy is ignored or makes a second, incompatible type |
| Activity packages (`UiPath.System.Activities`, the company's packages) | `PackageReference` with `ExcludeAssets="runtime" PrivateAssets="all"`, and only when the code uses their types | At run time the types come from the migrated project's packages |
| Any other library | Normal `PackageReference` | Copied next to the extension, private to it |

Prefer matching by type name and setting properties through the model, as the template does: the extension then needs no activity package at all.

### 3. Write the step

The template holds the whole contract; write only `TryMigrate` and the rule texts.

- `MigrationExtension : IUpgradeExtension` registers the step. `MigrationStep : WorkflowStepBase` runs once per workflow (`StepBase` runs once per project), placed with `[StepExecutionOrder(KnownStep.ProjectCopy)]`: before the last step, the workflows are loaded and what changes is what `upgrade` saves. `analyze` runs the same step without saving.
- Change a property: `item.Properties["<Property>"].SetValue(...)`, and return `true`. An argument bound to an expression or a variable holds a value known only at run time: leave it, and report it under the manual-fix rule when the user's rule needs it changed. The template's `LiteralValue` tells the two apart.
- Replace an activity: build the new instance, `CopyCommonProperties` from the old one, `MorphModelItem`, and add the result to `added`; the template then updates the workflow's imports and references.
- Report every change under the `Changed` rule and every case a person must decide under the `ManualFix` rule, one result per activity, naming its display name. These results are the migration's record: a change without a result is invisible in the report.
- Use only this surface: `IUpgradeExtension`, `IStep`, `StepBase`, `WorkflowStepBase`, `StepExecutionOrderAttribute`, `KnownStep`, `IUpgradeContext`, `IWorkflowContainer`, `IActivityTypeMorphingService`, `XamlParser`, the System.Activities designer model (`ModelTreeManager`, `ModelItem`, and the `GetActivitiesDFS` search the template uses) and `StepBase.Report` with the extension's own `ReportingDescriptor`s. Everything else in the migrator's assemblies is internal and may change.

### 4. Build

```bash
dotnet build "<EXT_DIR>" -c Release
```

`<EXT_PATH>` is `<EXT_DIR>/bin/Release/net10.0-windows`. It must hold the extension's own assemblies and their private libraries only: no `UiPath.Upgrade.Core.dll`, no `System.Activities.dll`, no activity package. A build error names the cause; `` `uip rpa project migrate sdk-path` did not give the Activity Migrator's folder `` carries the Step 1 failure.

### 5. Test

1. Run Step 3 of SKILL.md with `--custom-extension="<EXT_PATH>"`.
2. Check against the agreed rule: one `Changed` result per activity the rule covers, one `ManualFix` result per case it cannot decide, no `Step failed` naming `MigrationStep`, no other result from the extension's rules. Count the expected activities in the project's XAML for this check only, never as an inventory for the report.
3. Run Step 4 with the same flags, then Step 5's build. Read the changed constructs in `<OUTPUT_DIR>` to confirm the change is the agreed one.
4. A mismatch goes back to step 3 of this section (Rule 4).

### 6. Hand it over

Tell the user, in the report's Next steps: `<EXT_DIR>` holds the source (keep it in source control), `<EXT_PATH>` is what `--custom-extension` loads, and it must be rebuilt after a `uip` update when the migrator refuses it or a type it uses changed. Whoever runs it needs a `uip` whose migrator is the same version as the one it was built against, or newer.

## Without uip

The standalone `UiPath.Upgrade.exe` comes from its own release line, which does not carry custom extensions: do not pass `--custom-extension` to it, even when a build of it lists the flag, and do not build an extension against its folder. When the user asks for a custom extension and Step 0 resolved the standalone tool, tell them it needs `uip` with the RPA tool (`uip rpa project migrate`, [acquisition-guide.md](acquisition-guide.md)), and continue without the extension only if they say so.
