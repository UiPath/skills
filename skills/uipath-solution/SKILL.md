---
name: uipath-solution
description: "Always invoke for `.uipx` files. UiPath Solution as code: `<Name>.solution.ts` + `solution-sdk check/build/apply/decompile/validate` for create, add/remove projects, queues/assets/buckets, resources sync; `uip solution` for download/restore/pack/publish/deploy/activate/upgrade/upload, feeds list, `--feed`/`--personal-workspace`. Bundles RPA/Flow/Case/Agents/API Workflow/AppV2 in one `.uipx`. PDD→SDD design/task derivation→uipath-planner; non-solution Orchestrator/IS/resources/auth/traces→uipath-platform;`.xaml`/`.cs`→uipath-rpa;`.flow`→uipath-maestro-flow;`.bpmn`→uipath-maestro-bpmn;`agent.json`/`.py` agents→uipath-agents;standalone coded-app deploy→uipath-coded-apps."
when_to_use: "`.uipx`/`*.solution.ts`/`uip solution`/`solution-sdk`; 'pack/publish/deploy/activate the solution';multi-project;Solution scope/Folder;Studio Web download/export;existing solution;migrate org/tenant;create solution;add/remove project;add queue/asset/bucket;import cloud queue/asset;change queue/asset field;upgrade/change deployed version keeping configuration;folder feed/Personal Workspace publish/deploy;list feeds. Diagnose: pack/publish/deploy failures;`--acknowledge-permanent-deletion`;redeploy blocked (`deploy upgrade`);feed 'not an available publish location';package not in `packages list`;stale/old bindings;resource edit no effect;refresh imports 0 bindings;deploy '[1009] Invalid argument Value';publish name+version/processKey collision;'unknown command' after `new`→`init`;coded app not packed in `.uipx`. CLI/build faults here;faulted Orchestrator JOBS runtime→uipath-troubleshoot. Architect→deploy: uipath-planner→here."
---

# UiPath Solution: the solution file and `solution-sdk`

A solution's members and local resources are written as code in `<Name>/<Name>.solution.ts`, beside `<Name>.uipx`. `solution-sdk` makes the folder match that file: it runs the `uip solution` commands (`init`, `projects add/remove`, `resources add/edit/remove/refresh`) for you, one per difference, and checks the result. Packing, publishing, deploying and uploading stay `uip solution` commands.

```ts
// Billing/Billing.solution.ts
import { asset, project, queue, remote, solution } from '@uipath/maestro-solution-sdk';

export default solution('Billing', { id: '<SolutionId from Billing.uipx>' })
  .projects(
    project('./Intake', { id: '<its Id in Billing.uipx>' }),
    './Reporter',                                   // a plain path works too
  )
  .resources(
    queue('IncomingOrders', { maxNumberOfRetries: 3 }),
    asset('ApiBaseUrl', { type: 'Text' }),          // Text, Integer, Bool, Json, Credential, Secret
    remote.queue('Escalations', { folderPath: 'Shared/CRM' }),  // an existing cloud queue; needs a login
  )
  .build();
```

`solution-sdk` is installed globally (`solution-sdk --help`). If it is missing, stop and report it. Every verb takes the solution file and runs in the folder that holds it; `--json` prints one JSON line. Exit codes: 0 worked, 1 failed, 2 usage error.

## Critical Rules

1. **The solution file is the only way you change members and local resources.** Do not run `uip solution init`, `projects add/import/remove`, `resources add/edit/remove` or `resources refresh` yourself; `apply` and `build` run them and verify each one.
2. **Never hand-edit `.uipx` or `resources/solution_folder/`.**
3. **The folder is named after the solution, and the file sits in it**: `Billing/Billing.solution.ts`. No dots in the name.
4. **Never invent an id.** A new solution or member has none. After the first `apply`, `apply`, `build` and `check` print `next: … write: solution('Billing', { id: '…' })` and `write: project('./Intake', { id: '…' })` lines: copy them into the file, then `check` passes.
5. **A member must exist before it is listed.** `apply` refuses the whole plan (`SOLUTION_PROJECT_MISSING`, nothing runs) for a listed folder with no `project.uiproj` / `project.json`. Create each new member with its own type's `init`, run from inside the solution folder, then list it. A member must sit inside the solution folder; copy an outside project in first.
6. **Read the plan.** `+` adds, `~` changes, `-` removes, `?` is left alone. `-` happens only for something the last `apply` declared (recorded in `.solution-sdk/last-applied.json`; commit it). `--prune` also removes undeclared members and resources: use it only when the user asked for that removal.
7. **Refresh needs a login.** `build` and `apply` end with `uip solution resources refresh`. Not logged in (`uip login status --output json`), pass `--no-refresh`, and say the bindings sync is still owed.
8. **Pack, publish, deploy, activate, upload and download are `uip solution` commands**, unchanged: see the references below. Rules 9-14 of the deploy side are in [Pack and Deploy](references/pack-and-deploy.md) and [Activate and Manage](references/activate-and-manage.md); read them before any deploy, upgrade or uninstall.
9. **Report from the files.** To show the user the members or resources, run `uip solution projects list --output json` / `uip solution resources list --source local --output json`, or read the `apply` plan.

## New solution

```bash
mkdir -p Billing && cat > Billing/Billing.solution.ts <<'EOF'
import { solution } from '@uipath/maestro-solution-sdk';
export default solution('Billing').build();
EOF
( cd Billing && solution-sdk apply Billing.solution.ts --no-refresh )   # creates Billing.uipx
( cd Billing && uip maestro flow init Intake --sdk-source )            # each new member: its type's init, from inside Billing/
# list it in .projects('./Intake'), add .resources(…), write the member's source, then:
( cd Billing && solution-sdk build Billing.solution.ts )               # --no-refresh when not logged in
# copy the printed `write:` id lines into Billing.solution.ts
( cd Billing && solution-sdk check Billing.solution.ts )
```

Member `init` commands: `uip maestro flow|case|bpmn init <Name>`, `uip agent init <Name>`, `uip codedagent new` + `init`, `uip rpa init`, `uip codedapp init`. Run inside the solution folder, they register the member in the `.uipx` on their own. Run anywhere else, they create a second `<Name>Solution/`.

## Existing solution

```bash
( cd Billing && solution-sdk decompile . --no-members )                          # only if there is no Billing.solution.ts yet
( cd Billing && solution-sdk apply Billing.solution.ts --dry-run --no-refresh )  # must print Unchanged
# edit the file: add or remove members and resources, then
( cd Billing && solution-sdk build Billing.solution.ts )
```

If the dry run after `decompile` shows any change, stop and report it: it is a `decompile` defect, not something to edit around. A solution in Studio Web only: `uip solution download <solution-id> --destination <dir> --extract --output json` first ([Develop a Solution](references/develop-solution.md#start-from-studio-web)).

- **Add a member:** create it (rule 5), list it, `build`.
- **Remove a member:** delete its line, `apply`. When `apply` prints it as `?` (no `apply` ever declared it, as after `decompile`), the user's request to remove it is the go-ahead for `apply --prune`; read the plan first with `--dry-run --prune` and confirm only that member is `-`. The CLI cannot remove a solution's last project (`SOLUTION_LAST_PROJECT`).
- **Change a resource field:** edit it in the file, `apply`. Only stated fields are compared.
- A kind with no constructor (an index, an entity, a trigger): `rawResource({ kind, name, … })`, its file's content less `key`.

## Verbs

| Command | Does |
| --- | --- |
| `solution-sdk check <file> [--no-members]` | Offline. Compares the file with the `.uipx` and the member manifests, runs each member's own check, lists the `registry prepare` commands still owed |
| `solution-sdk build <file> [--no-refresh]` | Compile spec → `apply --no-refresh` → compile members (`flow|case|bpmn compile`) → cross-project check → `apply`. Stops at the first stage that fails |
| `solution-sdk apply <file> [--no-refresh] [--dry-run] [--prune]` | Makes the folder match the file. Prints the plan, then the commands it ran |
| `solution-sdk validate <file>` | Each member's product validator, then `uip solution pack <folder> --dry-run` |
| `solution-sdk decompile <dir> [--no-members]` | Writes `<Name>.solution.ts` from an existing folder, with every id |

## Check codes

| Code | Fix |
| --- | --- |
| `SOLUTION_ID_UNRECORDED`, `SOLUTION_PROJECT_ID_UNRECORDED` | Copy the printed `write:` line into the file |
| `SOLUTION_PROJECT_MISSING` | The folder has no project: run its type's `init` there, or fix the path |
| `SOLUTION_SIBLING_NOT_MEMBER` | A member calls an in-solution project the file does not list: add it to `.projects()` |
| `SOLUTION_PROJECT_TYPE_MISMATCH`, `SOLUTION_PROJECT_DUPLICATE`, `SOLUTION_RESOURCE_DUPLICATE` | Fix the file |
| `SOLUTION_SECRET_LITERAL` | An asset `value` must be `env('NAME')`; it is a deploy-time value |
| `SOLUTION_NEW_IDENTITY`, `SOLUTION_PROJECT_MOVED` | The file states ids the folder does not have. Do not pass `--new-identity` unless the user wants a new solution |
| `SOLUTION_RESOURCE_TYPE_CHANGED` | An asset or bucket type cannot change; tell the user |
| `SOLUTION_INIT_OVERWRITES`, `SOLUTION_FOLDER_NAME`, `SOLUTION_NAME_DOTTED` | Rule 3: an empty folder named after the solution |

`apply` exits 1 when any command it runs fails or warns, and when refresh reports success but a binding did not become a resource file. It does not retry: fix the cause and run it again.

## Ship it

```
solution-sdk validate → uip solution pack → uip solution publish → uip solution deploy run
```

`upload` pushes to Studio Web for debugging only. To debug, run the lead project's own debug command after a `build` ([Develop a Solution](references/develop-solution.md#debug-or-run-the-solution)). Authentication: `uip login status --output json`; if not logged in, ask the user to run `uip login`.

## References

| File | Purpose |
|------|---------|
| [Solution Overview](references/solution-overview.md) | What a Solution is, `.uipx` manifest, file structure, lifecycle, command tree |
| [Develop a Solution](references/develop-solution.md) | Listing, Studio Web download / upload / delete, debug or run |
| [Pack and Deploy](references/pack-and-deploy.md) | `restore / pack / publish / deploy run / feeds list`, `--feed` / `--personal-workspace`, deploy configs, CI/CD |
| [Pack Build Guide](references/pack-build-guide.md) | Inside `pack`: failures, dependency feeds, signing, analyzer, coded-app builds |
| [Folder Runtime Check](references/deploy-folder-runtimes.md) | Deploy warnings for a folder with no runtime |
| [Activate and Manage](references/activate-and-manage.md) | `deploy activate / status / upgrade / uninstall / delete`, in-place upgrades |
| [Scenarios Index](references/scenarios.md) | Failure modes and edge cases |
