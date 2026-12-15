# Sequential Case Manager

The Case Manager decides a case's events (start, task completed, stage
entered) one at a time, in arrival order, instead of together. This is a
case-level mode. It is not task activation: `rule('runs-sequentially')` orders
tasks inside a stage ([Activation modes](case-runtime.md#activation-modes)).
Exact signatures: `engineVersion` and `caseManagerMode` in the SDK API index
([SKILL.md](../SKILL.md#api-index)). An SDK before
`@uipath/maestro-builder-sdk` 6.137.0 lacks them and fails to type-check either
call: report the SDK version under `Needs:`. Never write the two keys through `preserveCaseJson` instead; that
skips the V2 check.

## Build

<!-- RULE:case.manager.sequential -->
1. Set the mode only when the request asks for it: events or decisions one at
   a time, in arrival order, never two at once, or a sequential Case Manager.
   Nothing stated: leave the mode unset (parallel).
2. Write both calls. Sequential runs only on the V2 engine; without
   `.engineVersion('v2')` the case converts as parallel with no warning, and
   `case check` refuses it (`CASE_SEQUENTIAL_WITHOUT_V2`).
   ```ts
   casePlan('claims')
     .engineVersion('v2')
     .caseManagerMode('sequential')
   ```
3. Parallel is the default and writes no key. To turn a sequential case
   parallel, remove the `.caseManagerMode('sequential')` call.
4. Decompile writes the two calls for `v2` and `sequential`. It keeps any
   other value (`parallel`, `V2`) in the `preserveCaseJson` payload. Before
   adding a call to such a source, delete that key from the payload: compile
   refuses a key set in both places.
5. `CASE_MANAGER_MODE_UNKNOWN`: the mode is not exactly `sequential` or
   `parallel`. Fix the value; never guess another mode.

## Run

- Needs a `uip` whose case converter is `@uipath/case-schema` 1.7.0 or later.
  An older `uip` packs and debugs the case as parallel with no warning. When
  the run's queue (below) reports `EffectiveMode: parallel`, report the `uip`
  version under `Unverified:`.
- The tenant must allow it: the engine admits a sequential case only when the
  tenant's `CaseManagerSequentialMode` flag is on. A start refused for the mode
  goes under `Needs:` ([final report](final-report-template.md)), with the flag
  name. Never switch the case to parallel to get past it.
- Prove sequential behavior only with `uip maestro case debug` on the tenant.
  The local engine converts the case as parallel.

## Queue

<!--skill-flavor:sequential-queue:start-->
Read the queue of a running instance:

```bash
uip maestro case instances queue get <INSTANCE_ID> --folder-key <FOLDER_KEY> --output json
```

- `<FOLDER_KEY>` is the instance's `FolderKey` in `uip maestro case instances
  list --output json`, or pass `--folder-path <FOLDER_PATH>`. A debug run from
  Studio Web or `case debug` runs in the user's personal workspace, which
  `uip or folders list --all` leaves out.
- `Mode` and `EffectiveMode` read `sequential`. `Items` lists the events in
  queue order, each with its `State` and `OutcomeAt`.
- `uip` answers `unknown command 'queue'`: this `uip` has no queue command,
  so the mode cannot be read. Report the `uip --version` output under
  `Unverified:`, as for `EffectiveMode: parallel` above. Do not read or clear
  the queue another way.

Clear the queue only when the user asks. Clearing removes waiting and failed
events and cannot be undone:

1. Preview: `uip maestro case instances queue clear <INSTANCE_ID> --folder-key <FOLDER_KEY> --dry-run --output json`.
2. Show the user the preview's `Through` and `Counts`, and get their yes.
3. Clear with the preview's values:
   `uip maestro case instances queue clear <INSTANCE_ID> --folder-key <FOLDER_KEY> --through <N> --expected-waiting <N> --expected-failed <N> --reason "<REASON>" --output json`.
4. A clear that times out or reports the queue was not woken prints the exact
   command to resend, with the same flags and `--idempotency-key`. Run that
   command unchanged; a resend without the key is a new clear.
<!--skill-flavor:sequential-queue:end-->
