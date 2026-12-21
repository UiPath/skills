# SDK route: author the solution with the solution file and `solution-sdk`

**Short version:** on this route a solution's members and local resources are written as code in `<Name>/<Name>.solution.ts`, beside `<Name>.uipx`. `solution-sdk` makes the folder match that file: it runs the `uip solution` commands for you (`init`, `projects add / remove`, `resources add / edit / remove / refresh`), one per difference, and checks each result. [SKILL.md](../SKILL.md) sent you here because the solution has a `*.solution.ts`, holds or is getting a project of an SDK-route type (the list is in SKILL.md's route table), or the user asked for the solution SDK. This page is complete for the route: read it and the pages it links, and not the CLI route's pages. Packing, publishing, deploying and uploading stay `uip solution` commands, typed by you ([SKILL.md § Workflow](../SKILL.md#workflow)).

```ts
// Billing/Billing.solution.ts
import { asset, project, queue, remote, solution } from '@uipath/maestro-solution-sdk';

export default solution('Billing', { id: '<SolutionId from Billing.uipx>' })
  .projects(
    project('./Intake', { type: 'Flow', id: '<its Id in Billing.uipx>' }),
    project('./Claims', { type: 'Case' }),            // new: apply creates it with `case init`
  )
  .resources(
    queue('IncomingOrders', { maxNumberOfRetries: 3 }),
    asset('ApiBaseUrl', { type: 'Text' }),
    remote.queue('Escalations', { folderPath: 'Shared/CRM' }),  // an existing cloud queue no member binds
  )
  .build();
```

The CLI does not wrap these verbs yet (UiPath/builder-sdk#2357): type `solution-sdk <verb>`.

## Foreign Members

**Only Flow, Case and BPMN members go in the solution file.** A project of any other type is *foreign*: an RPA process, an agent, a coded agent, a coded function, an API workflow, an AppV2 coded app, or a type the SDK does not know. It is still a member of the solution, but its own tool registers it in the `.uipx` and its own skill authors it. The SDK leaves it alone (UiPath/builder-sdk#2442):

- **Never list it in `.projects()`.** `check` refuses it with `SOLUTION_MEMBER_FOREIGN`, and `apply` refuses it too, so it never registers or scaffolds one. The fix is to delete the line.
- **Its own tool registers it.** `uip rpa init`, `uip agent init` or `uip codedapp init` run inside the solution folder, or `uip solution projects add` / `import` ([Steps project skills hand off](#steps-project-skills-hand-off)).
- **`apply` shows a registered one and never removes it.** Not with `--prune`, and not when `last-applied.json` names it. The plan line is information, not a change:
  ```
  = project   Rp                   (RPA; not managed by the solution file)
  ```
- **While one is registered, `--prune` removes no undeclared resource that no Flow, Case or BPMN member makes.** `apply` does not read a foreign project's bindings, so it cannot tell which resources it uses. A `note:` line names the foreign projects ([Read an apply plan](apply-plan-guide.md#example-a-foreign-project-is-registered)).
- **It counts as a member for `SOLUTION_SIBLING_NOT_MEMBER`.** A Flow that calls the RPA process of the same solution passes.
- **`decompile` leaves it out of `.projects()`** and lists it in the file's header. Its member fan-out skips it as `NOT_MANAGED`. In such a mixed solution, `decompile` also leaves out every resource no Flow, Case or BPMN member makes, since the foreign project may use it ([Adopt an existing solution](brownfield-guide.md#b1-decompile)).
- **`check` warns about a declared resource it may use.** A local resource or `remote.*` import the file declares, that no Flow, Case or BPMN member makes, gets `SOLUTION_RESOURCE_FOREIGN_MAY_USE`, a warning: the foreign project's next edit to it would be refused as an outside change (SDK rule 9). Remove the declaration unless the file should manage it. A resource the user asked the file to manage stays: the warning is then expected, and you say so in your report.

## Tool Check

Before the first `solution-sdk` command in a session, check that the command exists: `command -v solution-sdk` in bash or zsh, `Get-Command solution-sdk -ErrorAction SilentlyContinue` in Windows PowerShell (where `command -v` is not a command, and its error would read as "not installed"). Each prints the command's path when it is installed and nothing when it is not. `solution-sdk` is a command of its own, not a subcommand of `uip`: typed after `uip`, it gets `unknown command 'solution-sdk'` whether or not it is installed, so that answer says nothing about the install. *Example:* `command -v solution-sdk` prints `/usr/bin/solution-sdk`, so it is installed: run `solution-sdk --help` for the verbs and do the step.

Only when that check prints nothing and the step runs `solution-sdk`, **stop**: read [SDK setup](sdk-setup-guide.md) and tell the user how to install it. Do not do that step with `uip solution init`, `projects add` or `resources add` instead: the solution would then need adopting, and a project skill waiting on the step would build on a solution with no solution file. A step that runs no `solution-sdk` command needs `uip` alone: packing, publishing, deploying, activating or uploading ([SKILL.md § Tool Check](../SKILL.md#tool-check)), and registering or removing a foreign project ([Foreign Members](#foreign-members)). *Example:* the agents skill asks to register the agent project `Helper`, and `solution-sdk` is not installed. Run `uip solution projects add ./Helper <Solution>.uipx --output json` from the solution folder; do not stop.

## Steps Project Skills Hand Off

<!--skill-flavor:handoff-steps:start-->
The Flow, Case, BPMN and agents skills do not type solution commands. They send one of these steps here; do it, then go back to that skill. Run each from the solution folder (the one holding the `.uipx` and `<Solution>.solution.ts`) unless the row says otherwise. Each row but the last edits the solution file, then runs `solution-sdk apply`: run the [Tool Check](#tool-check) first, read the plan ([Read an apply plan](apply-plan-guide.md)), and add `--no-refresh` when not logged in (SDK rule 5). Before such a row, a `.uipx` with no solution file is adopted first, once: `solution-sdk decompile . --no-members`, then the round-trip gate ([Adopt an existing solution](brownfield-guide.md)). The last row runs no `solution-sdk` command and needs neither; nor does removing a `connection()` or `rawResource()` in the remove-by-key row.

| Step asked for | Do this |
|---|---|
| Create the solution `<Solution>` | From the folder that will contain it: `test ! -e "<Solution>" && mkdir "<Solution>"`, write `<Solution>/<Solution>.solution.ts` as `solution('<Solution>')` with no `id` and no members, then from `<Solution>/` run `solution-sdk apply <Solution>.solution.ts --no-refresh` (`+ solution`: it runs `uip solution init` from the parent folder). Copy the `write: solution(…)` line it prints into the file (SDK rule 8). The guard matters: an existing folder of that name is another solution or someone's files, and `apply` would work on what it finds there instead of starting a new solution. When `<Solution>` is taken, stop and hand the choice of name back to the calling skill. |
| Register a Flow, Case or BPMN project folder inside the solution | Add `project('./<ProjectDir>')` to `.projects(…)` and run `solution-sdk apply <Solution>.solution.ts`. Do this even when the project's own `init` reported `Data.SolutionRegistration.Status` `Registered` or `AlreadyRegistered`: `apply` then runs nothing for it, but without the line the member stays `?` and a later `--prune` unregisters it. Copy the `write: project(…)` line it prints ([Step 2](sdk-develop-solution.md#step-2-add-existing-projects)). |
| Bring in a Flow, Case or BPMN project folder from outside the solution | Copy the folder into the solution folder, named as the project, then add `project('./<Name>')` and run `solution-sdk apply <Solution>.solution.ts`, which registers it with `projects add` ([Step 3](sdk-develop-solution.md#step-3-import-external-projects)). Delete the original when only one copy may exist. |
| Refresh the solution's resources (before debug, upload, pack or publish, and after a binding change) | `solution-sdk apply <Solution>.solution.ts` (or `solution-sdk build <Solution>.solution.ts`, which compiles the members first). Both end with `uip solution resources refresh` and need a login ([Step 7](sdk-develop-solution.md#step-7-refresh-resources)). Read the `refresh:` line and the `+ resource` lines under it. `apply` exits 1 when refresh fails or warns, or when a member's queue, asset or bucket binding left no resource file; a `(new, local)` line for a resource the cloud should already hold is a misspelled binding to fix in the member. |
| Declare a cloud resource that no binding brings in (for example a `MemorySpace` or an `IxpDeployment`) | A queue, asset, bucket, process or library: add `remote.<kind>('<Name>', { folderPath: '<Folder>' })` to `.resources(…)` (a library takes no `folderPath`) and run `solution-sdk apply <Solution>.solution.ts`; it needs a login even with `--no-refresh` ([`remote.*`](solution-file-guide.md#remote-cloud-resources-no-member-binds)). Any other kind, `MemorySpace` and `IxpDeployment` included, has no constructor: `uip solution resources add --source remote --kind <Kind> --name "<Name>" --folder-path "<Folder>" --output json` ([Step 9](sdk-develop-solution.md#step-9-add-a-resource-atomically)), then declare it as `rawResource({ … })`, copying its line from `solution-sdk decompile . -o -` ([Resource kinds the file cannot create](sdk-develop-solution.md#resource-kinds-the-file-cannot-create)). |
| Remove a resource by key (an orphan the calling skill found) | Find its kind and name in `uip solution resources list --output json`. Declared with `queue()`, `asset()`, `bucket()` or `remote.*`: delete that line and run `solution-sdk apply <Solution>.solution.ts` (`- resource`). An undeclared queue, asset, bucket, process or package shows as `?`: run `solution-sdk apply <Solution>.solution.ts --dry-run --prune`, and run it without `--dry-run` only when that resource is the only `-` line; otherwise declare the others in the file first, so `--prune` leaves them. While a foreign project is registered (an `= project` line), `--prune` removes no such resource: the plan shows it as `? … a project the solution file does not manage may use it`. Then, once the user confirms the foreign project does not use it, run the `uip solution resources remove <key>` the line prints. Any other kind (a `connection()`, a `rawResource()`, a connection left by a repoint) is one `apply` never removes: `uip solution resources remove <key> --solution-folder "<SolutionDir>" --output json`, then drop its line if the file has one ([Step 10](sdk-develop-solution.md#step-10-remove-a-resource)). A binding that still names it brings it back at the next refresh. |
| Remove a Flow, Case or BPMN project | Delete its `project()` line and run `solution-sdk apply <Solution>.solution.ts` (`- project`: it runs `uip solution projects remove`) ([Step 4](sdk-develop-solution.md#step-4-remove-a-project)). A member no `apply` declared is `?` and goes only with `--prune`; read `--dry-run --prune` first. Neither deletes the project folder. |
| Register or remove a project of another type (RPA, agent, coded agent, coded function, API workflow, AppV2 coded app) | Leave the solution file alone: the project is foreign, and `check` refuses it in `.projects()` (`SOLUTION_MEMBER_FOREIGN`). Its own `init` run inside the solution folder registers it (`uip rpa init`, `uip agent init`, `uip codedapp init`). An existing folder inside the solution: `uip solution projects add ./<ProjectDir> <Solution>.uipx --output json`; one outside: `uip solution projects import <path> --output json`. Remove it with `uip solution projects remove ./<ProjectDir> --output json`. The next `apply` shows it as `= project <ProjectDir> (<Type>; not managed by the solution file)` and never removes it. |

*Example.* The Flow skill asks for a new solution `Billing`, then for a refresh before `flow debug`. Run the first row with `Billing` for `<Solution>`: write `Billing/Billing.solution.ts`, run `solution-sdk apply Billing.solution.ts --no-refresh` in `Billing/`, and copy the `write:` id. The Flow skill then runs `flow init` inside `Billing/`, which registers the project. Run the register row anyway, so the file declares it:

```ts
// Billing/Billing.solution.ts, after the register row
import { project, solution } from '@uipath/maestro-solution-sdk';

export default solution('Billing', { id: '<SolutionId from the write: line>' })
  .projects(project('./Intake', { id: '<Intake Id from the write: line>' }))
  .build();
```

Before the debug, run the refresh row: `solution-sdk apply Billing.solution.ts` in `Billing/`.
<!--skill-flavor:handoff-steps:end-->

## SDK Critical Rules

These are the rules of this route, numbered "SDK rule N". The rules both routes share (Critical Rules 3 and 7–14) are in [SKILL.md](../SKILL.md#critical-rules).

1. **Change members and local resources through the solution file.** This applies when a `<Name>.solution.ts` exists, or when you create a solution or change its members or resources. Edit the file, then run `solution-sdk apply` or `build`. They run `uip solution init`, `projects add/remove` and `resources add/edit/remove/refresh`, and re-read the files after each one. Do not type those commands yourself. A connection is `connection()` in the file, so `apply` creates and patches it too. Three exceptions. A resource kind with no constructor (an index, an entity): add it with `uip solution resources add`, then declare it with `rawResource()` ([Resource kinds the file cannot create](sdk-develop-solution.md#resource-kinds-the-file-cannot-create)). A foreign project (RPA, agent, coded app, …): its own tool, or `uip solution projects add / import / remove`, registers and removes it, and the file never lists it ([Foreign Members](#foreign-members)). A resource `apply` never removes (a `connection()`, a `rawResource()`, or one `--prune` keeps because a foreign project may use it): `uip solution resources remove <key>` removes it, then drop its line if the file has one ([Steps project skills hand off](#steps-project-skills-hand-off), the remove-by-key row).
2. **The folder is named after the solution, and the file sits in it.** `Billing/Billing.solution.ts`. No dot in the name. Otherwise `apply` refuses (`SOLUTION_FOLDER_NAME`, `SOLUTION_NAME_DOTTED`).
3. **Never hand-edit `.uipx`, `resources/solution_folder/` or `.solution-sdk/`.** The CLI engine is the only writer of the first two; `apply` and `build` own the third. Manual edits desync and fail silently. Last-resort edits the CLI does not cover: [manual-edits](scenarios/manual-edits.md).
4. **Read the plan before you trust the run.** `+` adds, `~` changes, `-` removes, `?` is left alone, `=` is a foreign project that no flag removes. A `-` happens only for something the last `apply` declared. `--prune` also removes `?` members and resources, except a resource held because a member's or a foreign project's bindings cannot be read: pass it only when the user asked for that removal, and read `apply --dry-run --prune` first ([Read an apply plan](apply-plan-guide.md)).
5. **Refresh needs a login.** `build` and `apply` end with `uip solution resources refresh`. When `uip login status --output json` says you are not logged in, pass `--no-refresh` and tell the user the bindings sync is still owed.
<!--skill-flavor:appv2-registration-rule:start-->
6. **AppV2 coded apps: create them with `uip codedapp init` inside the solution folder, and keep them out of the solution file.** An AppV2 app is a foreign member, so `project('./Portal')` is refused (`SOLUTION_MEMBER_FOREIGN`), with or without `type: 'AppV2'`. Run `uip codedapp init <name>` from the solution folder: it registers the app in the `.uipx` as `Type: "AppV2"` and writes `project.uiproj` (`ProjectType: "AppV2"`), `webAppManifest.json` and the app's starter under `source/`; build the app with [/uipath:uipath-coded-apps](/uipath:uipath-coded-apps). An existing AppV2 folder is registered with `uip solution projects add` / `import`. Init refuses a folder that is not empty; never rerun it with `--force` once the app's sources are in `source/`. `apply` then shows `= project   Portal               (AppV2; not managed by the solution file)`, and while it is registered `--prune` removes no undeclared resource, because its bindings are not read. `uip solution pack` bundles it and `deploy run` provisions it. Standalone coded apps are a different lifecycle, owned by that skill (`uip codedapp pack` → `publish` → `deploy`).
<!--skill-flavor:appv2-registration-rule:end-->
7. **`apply` verifies what it runs; you verify what you type.** `apply` re-reads the folder after each command and exits 1 when a field did not land, so read its plan and its `ok` lines. For the commands you type yourself (`resources add/edit` for a `rawResource` kind, `resources remove` for a resource `apply` never removes, `deploy run`, `upgrade`, `uninstall`), read the resource file, the `--output json` result or `uip solution deploy status`. When the user asks to show or list projects, resources, packages, deployments or statuses, run the matching list command with `--output json` (`uip solution projects list`, `resources list`, `packages list`, `deploy list`, `deploy status`); files are a second check, not a replacement.
8. **Never invent an id.** A new solution or member has none. After the first `apply`, `apply` and `check` print `write: solution('Billing', { id: '…' })` and `write: project('./Intake', { … id: '…' })`. Copy those lines into the file. `check` fails until you do.
9. **Never undo an outside change unless the user asks.** `check`, `apply` and `build` refuse with `SOLUTION_CHANGED_OUTSIDE_SDK` when the folder changed since the last `apply` (a Studio Web edit pulled back, another tool) and the file still describes the old state. Keep the edit: `solution-sdk decompile . -o -`, merge what you keep into the file (or edit it by hand), and run again; a matching file passes. Pass `--accept-outside-changes` only when the user wants the file's state back, which undoes the edit ([Read an apply plan](apply-plan-guide.md#example-the-folder-changed-outside-the-sdk)).

## Workflow

Greenfield and brownfield reach one shared path. After its first `build`, a new solution is an existing one: every later change starts at "edit the file".

```
GREENFIELD (no .uipx yet)                     BROWNFIELD (a .uipx exists, no solution file)
G1 write <Name>/<Name>.solution.ts            B1 solution-sdk decompile <dir>
   project('./Intake', { type: 'Flow' })      B2 round-trip gate: apply --dry-run --no-refresh
G2 solution-sdk check                            must print Unchanged (any change: stop, report)
G3 solution-sdk apply --no-refresh            B3 edit the solution file or a member's source
   creates .uipx, runs each type's init,                     │
   registers members; copy the write: ids                    │
G4 write the member sources                                  │
            └───────────────────────┬────────────────────────┘
C1 solution-sdk check      offline: solution file + every member + cross-project; lists owed prepare commands
C2 solution-sdk prepare    online; only when C1 listed owed commands
C3 solution-sdk build      compile spec → apply --no-refresh → compile members → cross-project → apply
C4 solution-sdk validate   each member's validator + uip solution pack --dry-run
C5 debug: uip solution upload .     ship: uip solution pack → publish → deploy run
C6 commit *.solution.ts, *.solution.json, .uipx, resources/, .solution-sdk/, the members
```

Greenfield, as commands. Run each from the solution folder:

```bash
mkdir Billing    # G1: write Billing/Billing.solution.ts, members as project('./X', { type: 'Flow' })
cd Billing
solution-sdk check Billing.solution.ts                         # G2: members show "skipped [NO_PROJECT]: to scaffold"
solution-sdk apply Billing.solution.ts --no-refresh            # G3: solution init, flow/case/bpmn init, projects add
# copy the printed write: lines into Billing.solution.ts, then write Intake/.flow-sdk/Intake.flow.ts etc. (G4)
solution-sdk check Billing.solution.ts                         # C1
solution-sdk build Billing.solution.ts                         # C3 (--no-refresh when not logged in)
solution-sdk validate Billing.solution.ts                      # C4
```

Brownfield: [Adopt an existing solution](brownfield-guide.md) (`uip solution download` first when it lives only in Studio Web). Then:

- **Add a member:** add `project('./X', { type: 'Flow' })` (or list an existing folder by path), then `build`.
- **Remove a member:** delete its line, then `apply`. A `?` member (never declared by `apply`, as after `decompile`) goes only with `--prune`, and only when the user asked.
- **Add, change or remove a queue, asset or bucket:** edit `.resources(…)`, then `apply`. Only the fields you state are compared.
- **A cloud resource a member binds:** write nothing. Refresh imports it from the member's bindings.

To debug or run the solution from the CLI, `build`, then run the lead project's own debug command ([Debug or Run the Solution](sdk-develop-solution.md#debug-or-run-the-solution)); `upload` alone runs nothing.

## Start From an Existing Solution

A `.uipx` with no `*.solution.ts` (a brownfield folder, or a solution downloaded from Studio Web, which never carries a `.ts`) is adopted before any change: `solution-sdk decompile . --no-members`, then the round-trip gate, `solution-sdk apply <Name>.solution.ts --dry-run --no-refresh`, which must print `Unchanged` ([Adopt an existing solution](brownfield-guide.md)). A solution that lives only in Studio Web, or that you know only by its deployment, needs a folder first: Start From an Existing Solution in [SKILL.md](../SKILL.md) (`uip solution download`). Then decompile inside `Data.ExtractedTo`.

*Example.* `Payroll/` holds `Payroll.uipx`, a flow `Intake` and an agent `Helper`, and no solution file. The user asks for a new text asset `ReportRecipients`. Run `solution-sdk decompile . --no-members` in `Payroll/`: the file lists `project('./Intake', { id })` only, and its header names `Helper (Agent)`, which its own tool manages. Then `solution-sdk apply Payroll.solution.ts --dry-run --no-refresh` prints `= project   Helper               (Agent; not managed by the solution file)` and `Unchanged`. Add `asset('ReportRecipients', { type: 'Text' })` to `.resources(…)` and run `solution-sdk apply Payroll.solution.ts`. A later `check` warns `SOLUTION_RESOURCE_FOREIGN_MAY_USE` for `Asset/ReportRecipients`, since the agent may use it; the user asked the file to manage it, so keep the declaration.

## Files on Disk

The SDK route adds these to the solution folder ([Solution Overview](solution-overview.md#solution-file-structure) has the rest):

```
MySolution/
├── MySolution.uipx
├── MySolution.solution.ts                <- The solution file. You write it, or `solution-sdk decompile` does.
├── MySolution.solution.json              <- The spec compiled from it (no resource keys). Committed.
├── .solution-sdk/
│   ├── last-applied.json                 <- What the last `apply` declared, and what it left (`observed`, for SOLUTION_CHANGED_OUTSIDE_SDK).
│   └── compiled.json                     <- Hashes of each member's source and compiled file; decides `stale`.
└── <FlowProjectName>/                    <- A Flow member authored through the Flow SDK.
    ├── project.uiproj                    <- { "Name": "<FlowProjectName>", "ProjectType": "Flow" }
    ├── .flow-sdk/<FlowProjectName>.flow.ts   <- Its SDK source (Case: .flow-sdk/<Name>.case.ts; BPMN: .flow-sdk/<Name>.bpmn.ts)
    └── <FlowProjectName>.flow            <- Compiled; holds its bindings
```

- `uip solution pack` leaves `.solution-sdk/` out of the package. Keep each member's SDK source in its `.flow-sdk/`: pack packs a `.ts` at the member root into the project.
- `uip solution init` also writes `AGENTS.md` and `CLAUDE.md` for coding agents. They describe the `uip solution projects …` commands. With a solution file, this page's rules apply instead.
- `.uipx` and `resources/solution_folder/` must agree on the project set. `apply` compares them on every run and repairs a difference with `projects add` / `remove`.

## Command Map

| Want to | On this route |
|---|---|
| Create a solution, add or remove members and local resources, import a cloud resource no member binds | Edit `<Name>.solution.ts`, then `solution-sdk apply` / `build` ([Solution file and commands](solution-file-guide.md)) |
| Check, compile, validate every member at once | `solution-sdk check / build / validate` ([Check codes](check-codes.md)) |
| Read what `apply` will do | [Read an apply plan](apply-plan-guide.md) |
| Turn an existing solution into a solution file | `solution-sdk decompile` ([Adopt an existing solution](brownfield-guide.md)) |
| A connection the deploy creates | `connection(name, { connectorKey })` in the file, then `apply` ([Solution file and commands](solution-file-guide.md#connection-a-connection-the-deploy-creates)) |
| An index, entity or other kind with no constructor | `uip solution resources add`, then `rawResource()` ([Develop a Solution, SDK route](sdk-develop-solution.md#resource-kinds-the-file-cannot-create)) |
| Per-environment deploy settings | `.environment()` + `solution-sdk deploy-config` ([Solution file and commands](solution-file-guide.md#environment-per-environment-deploy-settings)) |
| List projects or resources, upload, delete, debug | [Develop a Solution, SDK route](sdk-develop-solution.md) |
| Install `solution-sdk`; what each verb needs | [SDK setup](sdk-setup-guide.md) |

## Troubleshooting Index

| Symptom | Read |
|---|---|
| A `SOLUTION_*` code, or a member `skipped` / `stale` / `unchecked` | [Check codes](check-codes.md) |
| A `?` line, a `remote` line or `(new, local)` in an apply plan | [Read an apply plan](apply-plan-guide.md) |
| A project calls a sibling that is not a member: `SOLUTION_SIBLING_NOT_MEMBER` | [Check codes](check-codes.md); the in-solution call recipe is the member skill's |
| A connection refused at deploy (`[CNS1055]`, `[CNS1059]`, `[CNS1039]`) | [Resource kinds the file cannot create](sdk-develop-solution.md#resource-kinds-the-file-cannot-create) |
| A virtual queue, asset or bucket, or an asset value per environment | `queue()` / `asset()` / `bucket()` and `.environment()` ([Solution file and commands](solution-file-guide.md#local-resources-queue-asset-bucket)); deploy-side: [virtual-resource](scenarios/virtual-resource.md) |
| A cloud resource with the same name in two folders | `remote.*` with its `folderPath` ([`remote.*`](solution-file-guide.md#remote-cloud-resources-no-member-binds)); deploy-side: [same-name-across-folders](scenarios/same-name-across-folders.md) |
| Deploy, pack or publish failures | [Scenarios Index](scenarios.md) (where a scenario says to type `resources add / edit / remove` or `projects add / remove`, change the solution file and run `apply` instead) |

## Pages for This Route

| File | Purpose |
|------|---------|
| [SDK setup](sdk-setup-guide.md) | Install `solution-sdk`; Node and `uip` versions; what each verb needs |
| [Solution file and commands](solution-file-guide.md) | Write the solution file: `solution`, `project`, `queue`, `asset`, `bucket`, `connection`, `remote.*`, `rawResource`, `env`, `.environment()`; every `solution-sdk` verb with examples |
| [Read an apply plan](apply-plan-guide.md) | What `apply` / `build` printed: `+ ~ - ?`, `remote`, refresh lines, `next: write:` |
| [Check codes](check-codes.md) | A `SOLUTION_*` code, a member `skipped` / `stale` / `unchecked` reason |
| [Adopt an existing solution](brownfield-guide.md) | Bring an existing or Studio Web solution under a solution file (`decompile`, round-trip gate) |
| [Develop a Solution, SDK route](sdk-develop-solution.md) | Connections, indexes, entities (`rawResource`); members `apply` cannot create; list projects and resources; refresh behaviour `build` inherits; upload, delete, debug; field-tested gotchas |

## SDK Anti-patterns

The anti-patterns of both routes are in [SKILL.md](../SKILL.md#anti-patterns).

1. **Editing `resources/solution_folder/` directly.** It is auto-generated and auto-cleaned. Manual edits desync from `.uipx`. Edit the solution file and run `solution-sdk apply` instead (SDK rule 3).
2. **Editing around a `decompile` that does not round-trip.** If `apply --dry-run --no-refresh` after `decompile` plans any change, it is a defect to report, not something to fix by hand.
3. **Typing `uip solution init`, `projects add / import / remove` or `resources add / edit / remove` for a solution on this route.** The file and the `.uipx` then disagree. The next `check`, `apply` or `build` refuses an edit or removal of something the file declares (`SOLUTION_CHANGED_OUTSIDE_SDK`, SDK rule 9), and shows an addition as `?`, which a later `--prune` removes. Edit the file and run `apply`. The three exceptions are adding a resource kind with no constructor, registering or removing a foreign project such as an RPA process or an agent, which the file never lists, and removing a resource `apply` never removes: a `connection()`, a `rawResource()`, or one `--prune` keeps because a foreign project may use it (SDK rule 1).
