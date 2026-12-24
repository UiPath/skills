# Adopt an existing solution

**Short version:** to bring a solution that already has a `.uipx` under a solution file, run `solution-sdk decompile`, then prove the round trip: `apply --dry-run --no-refresh` must print `Unchanged`. After that, every change is "edit the file, then `build`". If the dry run plans any change, stop: it is a `decompile` defect to report, not something to edit around.

Each step below is run from the solution folder (`Inv2/`, beside `Inv2.uipx`).

## B1. Decompile

```
$ solution-sdk decompile . --no-members
decompile: wrote /work/Inv2/Inv2.solution.ts
decompile: 2 member(s); 2 resource(s) declared, 0 as remote.*, 0 as rawResource, 4 left out (a member makes them)
```

```ts
// Inv2.solution.ts: written by solution-sdk decompile from Inv2.uipx and resources/solution_folder/.
// Left out, because a member makes them and refresh keeps them:
//   Package/Claims
//   Package/Intake
//   Process/Claims
//   Process/Intake
import { asset, project, queue, solution } from '@uipath/maestro-solution-sdk';

export default solution('Inv2', { id: '<SolutionId from Inv2.uipx>' })
  .projects(
    project('./Intake', { id: '<Intake Id>' }),
    project('./Claims', { id: '<Claims Id>' }),
  )
  .resources(
    queue('InvoiceQueue', { maxNumberOfRetries: 3 }),
    asset('ApiKey'),
  )
  .build();
```

What `decompile` writes, and why:

- **Every id.** The solution's `SolutionId` and each member's `Id`, so `check` has nothing to record.
- **Only Flow, Case and BPMN members.** A foreign project (RPA, agent, coded app, …) is left out of `.projects()` and named in the header, for example `//   Rp (RPA)`: its own tool manages it, and `apply` leaves it registered ([Foreign members](sdk-route.md#foreign-members)).
- **Only resources a member does not make.** A member's package and process, and any resource a member's binding names, are left out and listed in the header: refresh keeps them.
- **In a mixed solution, only resources a Flow, Case or BPMN member makes.** When a foreign project is registered, every other resource is left out too: local, imported, or a kind with no constructor. The foreign project may use it, and its own tool owns it; declared, its tool's next edit would trip `SOLUTION_CHANGED_OUTSIDE_SDK`. The header lists them, `apply` shows each as `?` and never removes it, even with `--prune`, and the CLI prints one line for each:
  ```
  decompile: 1 member(s); 0 resource(s) declared, 0 as remote.*, 0 as rawResource, 6 left out (a member makes them), 1 left out (a project the solution file does not manage may use them)
    left out: Queue/SdkPoc1207Local: Rp (RPA) may use it, and the solution file does not manage that project; apply leaves it alone (?), even with --prune. Declare it in .resources() only to manage it from the solution file
  ```
  To manage one from the file anyway, declare it by hand. `check` then warns (`SOLUTION_RESOURCE_FOREIGN_MAY_USE`) that an edit the foreign tool makes to it is an outside change.
- **Only fields that differ from the kind's defaults.** `queue('InvoiceQueue', { maxNumberOfRetries: 3 })`, not every queue field.
- **`remote.<kind>('<cloud name>', { folderPath })`** for a resource imported from the tenant that no member binds. A comment says when it is stored under another name (`<Name>_1`).
- **`connection('<name>', { connectorKey })`** for a connection deploy accepts, with only the fields that differ from `connection()`'s defaults. A stub (empty `authenticationType` or `connectorKey`), or a connection with no `pollingInterval`, stays a `rawResource`; `check` then reports the stub as `SOLUTION_CONNECTION_NOT_DEPLOYABLE`, and changing it to `connection()` lets `apply` fix it.
- **`rawResource({ … })`** for any other kind (app, entity, choice set, index, Amazon or Azure bucket) and for a queue, asset or bucket a constructor cannot state exactly.
- **Never a value.** A set asset value becomes `env('<NAME>')` with a comment. A secret field in a `rawResource` is left out with a comment.
- **Never over an existing file.** An existing `<Name>.solution.ts` with other content is never replaced. `-o <file>` writes elsewhere; `-o -` prints.

Without `--no-members`, `decompile` then runs each member's own decompile where the member has a compiled file and no SDK source, so the members become code too (`.flow-sdk/<Name>.flow.ts`, `.flow-sdk/<Name>.case.ts`, `.flow-sdk/<Name>.bpmn.ts`). Every source goes under the member's `.flow-sdk/`, because `uip solution pack` leaves that folder out of the package and packs a `.ts` at the member root. A member whose source is at the root (for example `Claims/Claims.case.ts`) still works and gets no second copy. Members with a source already are listed as `skipped` (`HAS_SOURCE`), and so are foreign members (RPA, agent, AppV2, …: `NOT_MANAGED`). Run B1 with `--no-members` first: the gate covers the solution's own files.

## B2. The round-trip gate

```
$ solution-sdk apply Inv2.solution.ts --dry-run --no-refresh
Unchanged
apply: Inv2: Unchanged; dry run, nothing ran
```

- It must print `Unchanged`. In a mixed solution the `= project` line of each foreign project and the `? resource … a project the solution file does not manage may use it` lines come before it, which is expected. Any `+`, `~`, `-` or refusal means `decompile` did not state the folder exactly. Stop and report it with the plan; do not edit the file or the folder to make it pass.
- Then a real `solution-sdk apply Inv2.solution.ts --no-refresh` must leave `.uipx`, `resources/` and the members byte-identical (`git status` shows only the new `Inv2.solution.ts`, `Inv2.solution.json` and `.solution-sdk/last-applied.json`).
- The gate is fully offline only without `remote.*` rows. With them, `apply` re-runs their imports (login needed), and they must answer `Unchanged`.
- With no last-applied record yet, nothing counts as "declared before", so the first `apply` after `decompile` removes nothing.

Commit the solution file, its spec and `.solution-sdk/`. B1 and B2 run once per solution.

## B3. Change it

Edit the file or a member's source, then the shared path: `check` → `prepare` (only if owed) → `build` → `validate` → `upload` or `pack`. See [SDK route § Workflow](sdk-route.md#workflow).

**Mixed management.** A change made later with `uip solution resources add` or in Studio Web shows in the next plan as `?` and is left alone. To bring it under the file, add it to the `.ts`, or decompile into a scratch file (`-o -`) and copy the new line across.

**A solution file that lists only part of the solution is safe.** A registered project the file leaves out, and that no earlier `apply` declared, is `?` and stays registered.

## Before B1: get the source

A solution that lives only in Studio Web, or is known only by its deployment, has no folder yet. Get one first with Start From an Existing Solution in [SKILL.md](../SKILL.md) (`uip solution download`, or `packages download` for a solution known only by its deployment), then run B1 inside `Data.ExtractedTo`.
