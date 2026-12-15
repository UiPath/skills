# Sequential Case Manager

The Case Manager decides a case's events (start, task completed, stage
entered) one at a time, in arrival order, instead of together. This is a
case-level mode. It is not task activation: `rule('runs-sequentially')` orders
tasks inside a stage ([Activation modes](case-runtime.md#activation-modes)).
Exact signatures: `engineVersion` and `caseManagerMode` in the SDK API index
([SKILL.md](../SKILL.md#api-index)). Never write the two keys through
`preserveCaseJson` instead; that skips the V2 check.
<!--skill-flavor:sequential-sdk:start-->
An SDK before `@uipath/maestro-builder-sdk` 6.137.0 lacks them and fails to
type-check either call: upgrade it as SKILL.md step 2 says
(`npm install -g "@uipath/maestro-builder-sdk@^6.101.0"`), then rerun `check`.
Report the SDK version under `Needs:` only when the upgrade cannot run.
<!--skill-flavor:sequential-sdk:end-->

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
  An older `uip` packs and debugs the case as parallel with no warning; the
  [queue](#queue) is where that shows.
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
- `Items` lists the events in queue order, each with its `State` and
  `OutcomeAt`. At most 100 events come back by default; `HasMore` true means
  more follow: read them with `--offset`.
- Report the mode as sequential only when `Mode` and `EffectiveMode` both
  read `sequential`. Any other result goes under `Unverified:` with the
  `uip --version` output: `EffectiveMode: parallel` (this `uip` packed the
  case as parallel), a `queue get` error (give its `ErrorCode`), or
  `unknown command 'queue'` (this `uip` has no queue command). Do not read or
  clear the queue another way.

Clear the queue only when the user asks. Clearing removes waiting and failed
events and cannot be undone. Use the same folder flag as `get`
(`--folder-key` or `--folder-path`).

1. Preview: `uip maestro case instances queue clear <INSTANCE_ID> --folder-key <FOLDER_KEY> --dry-run --output json`.
2. Show the user the preview's `Through` and `Counts`, and get their yes.
3. Clear with the preview's `Through`, `Counts.Waiting` and `Counts.Failed`:
   `uip maestro case instances queue clear <INSTANCE_ID> --folder-key <FOLDER_KEY> --through <THROUGH> --expected-waiting <WAITING_COUNT> --expected-failed <FAILED_COUNT> --reason "<REASON>" --output json`.
4. Resend only with the first attempt's key; a resend without it is a new
   clear.
   - Timeout or server error: the error's `Instructions` print a read command
     and then a resend command that carries the same key. Run the read
     command; if the queue is not cleared, run the resend command unchanged.
     An error that prints no resend command: do not resend.
   - Success with a `Warning` that the queue did not wake: rerun step 3's
     command unchanged, plus `--idempotency-key <IDEMPOTENCY_KEY>` from the
     warning or `Data.IdempotencyKey`.
<!--skill-flavor:sequential-queue:end-->
