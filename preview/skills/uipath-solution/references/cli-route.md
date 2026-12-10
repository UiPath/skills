# CLI route: author the solution with `uip solution`

**Short version:** on this route you create the solution and change its projects and resources by typing `uip solution` commands yourself: `init`, `projects add / import / remove`, `resources refresh / add / edit / remove`. [SKILL.md](../SKILL.md) sent you here because the solution has no `*.solution.ts` and holds no project of an SDK-route type (the list is in SKILL.md's route table); for example a solution of agents, RPA processes, coded apps or API workflows. This page is complete for the route: read it and [Develop a Solution](develop-solution.md), which holds every step, and not the SDK route's pages.

*Example.* The agents skill hands off `register the agent project Helper with the uipath-solution skill`, and the solution `Payroll/` holds only agent and RPA projects. Probe the CLI surface, then run the register row of the hand-off table below: `uip solution projects add "Helper" --output json` from `Payroll/`, and read the `.uipx` to confirm the project is listed.

If a project of an SDK-route type joins the solution later, or a `*.solution.ts` appears, the solution moves to the [SDK route](sdk-route.md) for good: stop typing `projects` and `resources` commands for it.

## CLI Surface Probe

<!--skill-flavor:cli-surface-probe:start-->
Before the first `uip solution …` command in a session, probe the `solution` surface to detect pre- vs post-rename CLI:

```bash
uip solution init --help --output json
```

- Result `Success` → post-rename CLI (default). Use the commands and flags as documented in the references.
- `unknown command` / non-zero exit → pre-rename CLI. Translate via the table below before each call. Re-probe on any later `unknown command` error.
<!--skill-flavor:cli-surface-probe:end-->
<!--skill-flavor:cli-unavailable:start-->
- `command not found` / `uip: not found` / `'uip' is not recognized` → CLI not installed. Ask the user to run the official installer themselves (`curl -fsSL https://download.uipath.com/uipath-cli/install.sh | bash` on macOS/Linux; `irm https://download.uipath.com/uipath-cli/install.ps1 | iex` in Windows PowerShell) and then `uip login`; do not run the installer yourself. Stop the work until both succeed.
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

All other `solution` subcommands (`pack`, `publish`, `deploy activate/status/uninstall`, `upload`, `resources …`, `projects add/remove/list`) are unchanged on both surfaces.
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

These are the rules of this route. Rules 3 and 8–14 apply on both routes and are in [SKILL.md](../SKILL.md#critical-rules); the numbers are the same everywhere.

<!--skill-flavor:probe-rule:start-->
1. **Probe the CLI surface before the first `uip solution` command in a session.** Run `uip solution init --help --output json`. `Success` = post-rename CLI (default); `unknown command` = pre-rename CLI — translate via the fallback table above. Re-probe on any later `unknown command` error.
<!--skill-flavor:probe-rule:end-->
2. **Always use `--output json`** for `uip solution` commands whose output you parse. JSON is compact and stable; the default for non-interactive runs.
4. **Never hand-edit `resources/solution_folder/`.** It's auto-generated by `uip solution projects add` / `import` and auto-cleaned by `projects remove`. Manual edits desync from `.uipx` and produce silent failure modes. See [scenarios/manual-edits.md](scenarios/manual-edits.md).
5. **`.uipx` and `resources/solution_folder/` must always agree on the project set.** Diffing them is the fastest way to detect corrupted state. If they disagree, fix via `uip solution projects add/remove` — never by editing either side directly.
6. **Run `uip solution resources refresh` before `pack` or `upload`.** Bundled artefact files and `userProfile/<userId>/debug_overwrites.json` must reflect current cloud state. Skipping refresh ships stale bindings.
<!--skill-flavor:appv2-registration-rule:start-->
7. **AppV2 coded apps register in `.uipx` when authored inside a solution.** `uip codedapp init` is the solution-side registration entry point — run it from **inside a `.uipx` solution**. It writes `project.uiproj` (`ProjectType: "AppV2"`) + `webAppManifest.json` (`bundlePath: "source/dist"`), and auto-registers as `Type: "AppV2"` — emitting `resources/solution_folder/app/{Coded,CodedAction}/`. It also writes the app's React + Vite starter under `source/`, with a `build` script and no `dist/` yet; build the app on it with [/uipath:uipath-coded-apps](/uipath:uipath-coded-apps). A static `source/dist/index.html` beside a `package.json` with no `build` script is a placeholder page, not the app: replace it with that skill's *In a solution* scaffold command. Init refuses a folder that is not empty, so run it before anything else is in the project folder; once the app's sources are in `source/`, never rerun it with `--force`, which can overwrite their `package.json` and `uipath.json`. `uip solution projects add` / `uip solution projects import` cover existing AppV2 folders too — both read `webAppManifest.config.isActionApp` to pick `Coded` / `CodedAction` subType (defaults `Coded` for legacy folders with no manifest). `uip solution pack` bundles them; `uip solution deploy run` provisions them. Standalone coded apps are a **different** lifecycle, owned by [/uipath:uipath-coded-apps](/uipath:uipath-coded-apps): they are not created with `uip codedapp init`, keep a flat `dist/` at the project root, and deploy via `uip codedapp pack` → `uip codedapp publish` → `uip codedapp deploy`.
<!--skill-flavor:appv2-registration-rule:end-->

## Workflow

The typical lifecycle for a UiPath Solution:

<!--skill-flavor:solution-lifecycle-steps:start-->
```
1. init / project add  → Create solution, register projects (.uipx + resources/solution_folder/)
2. resources refresh   → Sync bundled artefacts and debug overwrites with cloud state
3. (optional) restore  → Resolve NuGet deps in place (incl. authenticated Orchestrator feeds); login first
4. pack                → Produce deployable .zip package
5. login               → uip login (if not already authenticated)
6. publish             → Upload packed solution to UiPath
7. deploy run          → Promote to Orchestrator (auto-activates by default)
8. (optional) activate → Use --skip-activate on deploy, then activate explicitly
```

> **`restore` is an optimization, not a requirement.** `pack` restores dependencies internally, so a separate `restore` step is only useful when you want deps resolved up front — most often in CI (`login → restore → pack`) to fail fast on a missing feed before the heavier pack runs. `restore` takes a `<solution-path>` only (solution dir with a `.uipx`, or a `.uis` file), resolves deps in place, and does **not** produce a package. It needs an authenticated session to reach private Orchestrator feeds, so run `uip login` before it.

> **AppV2 coded apps in the solution flow through `uip solution`, not `uip codedapp` directly.** When a coded-app project has `Type: "AppV2"` in `.uipx`, `uip solution pack` bundles its `.nupkg` and `uip solution deploy run` provisions it in the deployment folder — no separate `uip codedapp pack` / `publish` / `deploy` step. Standalone coded apps (created outside any solution, flat `dist/` at the project root, no `project.uiproj` / `webAppManifest.json`) use the direct `codedapp` path instead. See `uipath-coded-apps` for the standalone lifecycle and for authoring an AppV2 project inside a solution: `uip codedapp init` writes the app's React starter in `source/`, and `uip solution pack` installs and builds it.
<!--skill-flavor:solution-lifecycle-steps:end-->

Two distinct distribution paths from the same source:
- **`pack` → `publish` → `deploy run`** — promotes a versioned package to Orchestrator.
- **`upload`** — pushes the solution to Studio Web for browser-based debugging only. Does not produce a published package and cannot be deployed via `deploy run`.

To debug or run the solution from the CLI, refresh, then run the lead project's own debug command ([Debug or Run the Solution](develop-solution.md#debug-or-run-the-solution)); `upload` alone runs nothing.

Authentication is a prerequisite. Check `uip login status --output json` before any work; if not logged in, ask the user to run `uip login` (interactive browser flow). See `uipath-platform` for full auth options (interactive OAuth, client credentials, tenant switching).

This skill is the terminal step of an SDD-driven build: after `uipath-planner` produces the SDD and derives the task list, and implementation specialists build the projects, the `.uipx` is packed and shipped here.

## Anti-patterns

The anti-patterns of both routes are in [SKILL.md](../SKILL.md#anti-patterns); these two are this route's.

2. **Editing `resources/solution_folder/` directly.** It is auto-generated and auto-cleaned. Manual edits desync from `.uipx`. Use `uip solution projects add/remove` instead.
3. **Skipping `uip solution resources refresh` before `pack` or `upload`.** Ships stale bindings and debug-overwrite state.
