# CLI route: author the solution with `uip solution`

**Short version:** on this route you create the solution and change its projects and resources by typing `uip solution` commands yourself: `init`, `projects add / import / remove`, `resources refresh / add / edit / remove`. [SKILL.md](../SKILL.md) sent you here because the solution has no `*.solution.ts` and holds no project of an SDK-route type (the list is in SKILL.md's route table); for example a solution of agents, RPA processes, coded apps or API workflows. This page is complete for the route: read it and [Develop a Solution](develop-solution.md), which holds every step, and not the SDK route's pages.

*Example.* The agents skill hands off `register the agent project Helper with the uipath-solution skill`, and the solution `Payroll/` holds only agent and RPA projects. Probe the CLI surface, then run the register row of the hand-off table below: `uip solution projects add "Helper" --output json` from `Payroll/`, and read the `.uipx` to confirm the project is listed.

If a project of an SDK-route type joins the solution later, or a `*.solution.ts` appears, the solution moves to the [SDK route](sdk-route.md) for good: stop typing `projects` and `resources` commands for it.

## CLI Surface Probe

<!--skill-flavor:cli-surface-probe:start-->
Before the first `uip solution …` command in a session, run:

```bash
uip solution init --help --output json
```

- `Success` means post-rename CLI (default); use documented commands and flags.
- `unknown command` / non-zero exit means pre-rename CLI; translate with the table below before each call and re-probe after later `unknown command` errors.
<!--skill-flavor:cli-surface-probe:end-->
<!--skill-flavor:cli-unavailable:start-->
- If `command not found`, `uip: not found`, or `'uip' is not recognized`, the CLI is unavailable. Ask the user to run the official installer (`curl -fsSL https://download.uipath.com/uipath-cli/install.sh | bash` on macOS/Linux; `irm https://download.uipath.com/uipath-cli/install.ps1 | iex` in Windows PowerShell), then `uip login`; do not run the installer. Stop until both succeed.
<!--skill-flavor:cli-unavailable:end-->

<!--skill-flavor:rename-table:start-->
| Post-rename (default) | Pre-rename equivalent |
|---|---|
| `uip solution init <NAME>` | `uip solution new <NAME>` |
| `uip solution deploy run --parent-folder-path <PATH>` | `uip solution deploy run --folder-path <PATH>` |
| `uip solution deploy run --parent-folder-key <KEY>` | `uip solution deploy run --folder-key <KEY>` |
| `uip solution projects <VERB>` | `uip solution project <VERB>` (singular still works post-rename, but is hidden and deprecated) |
| `uip solution resources <VERB>` | `uip solution resource <VERB>` |
| `uip solution projects import <PATH>` | `uip solution project import --source <PATH>` |

All other `solution` subcommands (`pack`, `publish`, `deploy activate/status/uninstall`, `upload`, `resources …`, `projects add/remove/list`) are unchanged.
<!--skill-flavor:rename-table:end-->

## Steps Project Skills Hand Off

<!--skill-flavor:handoff-steps:start-->
Project skills do not type solution commands. They send one of these steps here; do it, then go back to that skill. A step reaches this route only when SKILL.md's route table picked it: the hand-off names no SDK-route type (for example `create the solution "Payroll" for an agent project`, `register the agent project Helper`), and the solution has no `*.solution.ts`. A step for a Flow, Case or BPMN project goes to the [SDK route](sdk-route.md#steps-project-skills-hand-off) instead. Run each from the solution folder (the one holding the `.uipx`) unless the row says otherwise, and probe the CLI surface first (Critical Rule 1).

| Step asked for | Do this |
|---|---|
| Create the solution `<Solution>` | From the folder that will contain it: `test ! -e "<Solution>" && uip solution init "<Solution>" --output json`. The guard matters: `init` over an existing solution reports success but writes a new `SolutionId` and empties `Projects`. When `<Solution>` is taken, stop and hand the choice of name back to the calling skill. |
| Register a project folder inside the solution | Skip it when the project's own `init` reported `Data.SolutionRegistration.Status` `Registered` or `AlreadyRegistered`. Otherwise `uip solution projects add "<ProjectDir>" --output json` ([Step 2](develop-solution.md#step-2-add-existing-projects)). |
| Bring in a project folder from outside the solution | `uip solution projects import "<path>" --output json` ([Step 3](develop-solution.md#step-3-import-external-projects)). It copies; delete the original when only one copy may exist. |
| Refresh the solution's resources (before debug, upload, pack or publish, and after a binding change) | `uip solution resources refresh --solution-folder "<SolutionDir>" --output json` ([Step 7](develop-solution.md#step-7-refresh-resources)). Then check that `Data.Created + Data.Imported + Data.Skipped` covers every resource in the members' `bindings_v2.json` and that `Data.Warnings` names none of them. |
| Declare a cloud resource that no binding brings in (for example a `MemorySpace` or an `IxpDeployment`) | `uip solution resources add --source remote --kind <Kind> --name "<Name>" --folder-path "<Folder>" --output json` ([Step 9](develop-solution.md#step-9-add-a-resource-atomically)). |
| Remove a resource by key (an orphan the calling skill found) | `uip solution resources remove <key> --solution-folder "<SolutionDir>" --output json` ([Step 10](develop-solution.md#step-10-remove-a-resource)). |
| Remove a project | `uip solution projects remove "<ProjectDir>" --output json` ([Step 4](develop-solution.md#step-4-remove-a-project)). |

*Example.* The agents skill asks to `create the solution "Payroll" for an agent project`, then for a refresh before a debug run. Run the first row's command with `Payroll` for `<Solution>`. The agents skill then creates its project inside `Payroll/`, and its own `init` registers it, so the register row is skipped. Before the debug, run the refresh row with `Payroll` for `<SolutionDir>`. Had the hand-off named a Flow project, or had a Flow project been registered later, the solution would move to the SDK route and be adopted with `decompile`.
<!--skill-flavor:handoff-steps:end-->

## Critical Rules

These are the rules of this route. Rules 3 and 8–15 apply on both routes and are in [SKILL.md](../SKILL.md#critical-rules); the numbers are the same everywhere.

<!--skill-flavor:probe-rule:start-->
1. **Probe the CLI surface before the first `uip solution` command in a session.** Run `uip solution init --help --output json`; `Success` selects post-rename, `unknown command` selects pre-rename and its fallback table. Re-probe after any later `unknown command`.
<!--skill-flavor:probe-rule:end-->
2. **Always use `--output json`** for parsed `uip solution` output; it is the compact, stable default for non-interactive runs.
4. **Never hand-edit `resources/solution_folder/`.** `projects add` / `import` generate it and `projects remove` cleans it; edits desync `.uipx` and cause silent failures. See [scenarios/manual-edits.md](scenarios/manual-edits.md).
5. **`.uipx` and `resources/solution_folder/` must always agree on the project set.** Repair differences with `uip solution projects add/remove`, never by editing either side.
6. **Run `uip solution resources refresh` before `pack` or `upload`.** It updates bundled artefacts and `userProfile/<userId>/debug_overwrites.json`; otherwise bindings may be stale.
<!--skill-flavor:appv2-registration-rule:start-->
7. **AppV2 coded apps register in `.uipx` when authored inside a solution.** `uip codedapp init` is the solution-side registration entry point; run it from inside a `.uipx` solution. It writes `project.uiproj` (`ProjectType: "AppV2"`), `webAppManifest.json` (`bundlePath: "source/dist"`), and `Type: "AppV2"` resources under `resources/solution_folder/app/{Coded,CodedAction}/`; it also writes the React + Vite starter under `source/`, with a `build` script and no `dist/`. Build it with [/uipath:uipath-coded-apps](/uipath:uipath-coded-apps). A static `source/dist/index.html` beside a `package.json` without `build` is only a placeholder; replace it with that skill's *In a solution* scaffold command. Init requires an empty project folder, so run it first; after sources exist in `source/`, never rerun with `--force` because it can overwrite `package.json` and `uipath.json`.

   `uip solution projects add` / `import` also accept existing AppV2 folders and read `webAppManifest.config.isActionApp` to choose `Coded` / `CodedAction` (legacy folders without a manifest default to `Coded`). `uip solution pack` bundles them and `uip solution deploy run` provisions them. Standalone coded apps are owned by [/uipath:uipath-coded-apps](/uipath:uipath-coded-apps): they are not created with `uip codedapp init`, use a root `dist/`, and follow `uip codedapp pack` → `uip codedapp publish` → `uip codedapp deploy`.
<!--skill-flavor:appv2-registration-rule:end-->

## Workflow

The typical lifecycle for a UiPath Solution:

<!--skill-flavor:solution-lifecycle-steps:start-->
```
1. init / project add  → Create solution, register projects (.uipx + resources/solution_folder/)
2. resources refresh   → Sync bundled artefacts and debug overwrites with cloud state
3. (optional) restore  → Resolve NuGet deps in place (including authenticated Orchestrator feeds); login first
4. pack                → Produce deployable .zip package
5. login               → uip login (if not already authenticated)
6. publish             → Upload packed solution to UiPath
7. deploy run          → Promote to Orchestrator (auto-activates by default)
8. (optional) activate → Use --skip-activate on deploy, then activate explicitly
```

> **`restore` is optional.** `pack` restores internally; use `restore` mainly in CI (`login → restore → pack`) to fail fast on missing feeds. It accepts only `<solution-path>` (a solution directory containing `.uipx`, or a `.uis`), resolves in place, produces no package, and needs `uip login` for private Orchestrator feeds.

> **AppV2 coded apps use `uip solution`.** With `Type: "AppV2"` in `.uipx`, `uip solution pack` bundles its `.nupkg` and `uip solution deploy run` provisions it; do not separately run `uip codedapp pack` / `publish` / `deploy`. Standalone coded apps (outside a solution, root `dist/`, no `project.uiproj` / `webAppManifest.json`) use the direct path. See `uipath-coded-apps` for that lifecycle and solution authoring: `uip codedapp init` writes the React starter under `source/`, while `uip solution pack` installs and builds it.
<!--skill-flavor:solution-lifecycle-steps:end-->

Distribution paths:
- **`pack` → `publish` → `deploy run`** promotes a versioned package to Orchestrator.
- **`upload`** sends the solution to Studio Web for browser debugging only; it produces no published package and cannot be deployed with `deploy run`.

For CLI debugging/running, refresh and run the lead project's debug command ([Debug or Run the Solution](develop-solution.md#debug-or-run-the-solution)); `upload` alone runs nothing.

Check `uip login status --output json` before work. If unauthenticated, ask the user to run interactive `uip login`. See `uipath-platform` for OAuth, client credentials, and tenant switching.

This is the terminal step of an SDD build: `uipath-planner` produces the SDD/task list, implementation specialists build projects, and this skill packs and ships the `.uipx`.

## Anti-patterns

The anti-patterns of both routes are in [SKILL.md](../SKILL.md#anti-patterns); these two are this route's.

2. **Editing `resources/solution_folder/` directly.** Use `uip solution projects add/remove`.
3. **Skipping `uip solution resources refresh` before `pack` or `upload`.** Ships stale bindings and debug-overwrite state.
