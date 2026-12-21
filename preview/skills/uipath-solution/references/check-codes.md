# Check codes

**Short version:** every code `solution-sdk` reports, what it means and how to fix it. `check` reports the first table offline; every code there is an error except `SOLUTION_RESOURCE_FOREIGN_MAY_USE`, a warning that never fails the check. `apply` refuses with the second, and then runs nothing. The member fan-out adds the rest. A member tool's own codes (`LOOKUP_UNRESOLVED`, `NO_STAGES`, `AGENT_NO_KEY`, …) pass through unchanged, prefixed with the member path: fix them in that member's source with its own skill.

Every message names what it is about: a member path, the `.uipx` file or a resource such as `Queue/InvoiceQueue`. Many end with the exact line to write.

## Codes `check` reports

| Code | Means | Fix |
|---|---|---|
| `SOLUTION_MEMBER_FOREIGN` | A member in `.projects()` is not a Flow, Case or BPMN project: an RPA process, an agent, a coded agent or function, an API workflow, an AppV2 coded app, or a type the SDK does not know. The type comes from the member's manifest, else the declared `type`, else the `.uipx` row. `check` runs no other check on that member | Delete its `project()` line. Its own tool registers and removes it (`uip rpa init`, `uip codedapp init`, `uip solution projects add / remove`); `apply` then shows it as `= project Rp (RPA; not managed by the solution file)` and leaves it registered ([Foreign members](sdk-route.md#foreign-members)) |
| `SOLUTION_PROJECT_MISSING` | A listed folder has no `project.uiproj` / `project.json`, and `apply` cannot create one: the `.uipx` already registers it (its project is gone), no `type` is declared, or the member states an `id` (a lost project). `apply` refuses with the same code and message | Registered: restore the folder, or drop the member from `.projects()` and `apply` to unregister it (`--prune` if no `apply` declared it). A stated `id`: restore the folder, or drop the `id` to create a new project. No `type`: fix the path, or declare `project('./X', { type: 'Flow' })` so `apply` creates it. `apply` scaffolds Flow, Case and BPMN only; a foreign type is `SOLUTION_MEMBER_FOREIGN` instead |
| `SOLUTION_SCAFFOLD_NOT_EMPTY` | A member `apply` would scaffold has files in its folder but no project, such as a source written before the first `apply`. `apply` refuses with the same code and message | Move the files aside, `apply`, move them back |
| `SOLUTION_SCAFFOLD_NAME` | A member `apply` would scaffold has a folder name its `init` refuses (letters, digits, `_` and `-`). `apply` refuses with the same code and message | Rename the folder and the path |
| `SOLUTION_PROJECT_DUPLICATE` | Two members share a project name, or one folder is listed twice | Remove the duplicate line, or rename one project |
| `SOLUTION_PROJECT_TYPE_MISMATCH` | A declared `type` differs from the type in the project's manifest (`Bpmn` and `ProcessOrchestration` count as one) | Declare the manifest's type, or drop `type` for an existing project |
| `SOLUTION_LIBRARY_MEMBER` | A library project is listed as a member | Take it out of `.projects()`. Publish it on its own and declare `remote.library('<name>')` |
| `SOLUTION_ID_MISMATCH` | The file's `id` is not the `.uipx` `SolutionId`, for example after a first `upload` rewrote it | The `.uipx` wins: copy the id the message prints into `solution(…, { id })` |
| `SOLUTION_ID_UNRECORDED` | A `.uipx` exists and the file states no `id`, as right after the first `apply` | Copy the `write:` line from the message |
| `SOLUTION_PROJECT_ID_MISMATCH` | A member's `id` is not its `.uipx` `Id`, or the `.uipx` does not register it | Copy the `.uipx` `Id`. Never fix it by removing and re-adding the project: that mints a new `Id` |
| `SOLUTION_PROJECT_ID_UNRECORDED` | A registered member's `id` is not in the file yet | Copy the `write:` line from the message |
| `SOLUTION_RESOURCE_DUPLICATE` | Two declared resources share kind and name. From `apply`: two files on disk for one declared resource | Remove one declaration. For two files, keep the one the bindings reference and remove the other with `uip solution resources remove <key>` |
| `SOLUTION_SECRET_LITERAL` | A literal where `env()` is required: an asset `value`, a secret field in a `rawResource`, a secret in `.environment()` `set`. The value is never printed | Write `env('NAME')` |
| `SOLUTION_REMOTE_NO_FOLDER` | A `remote.queue`, `asset`, `bucket` or `process` with no `folderPath` | Add `{ folderPath: '<folder>' }`. A library needs none |
| `SOLUTION_ENV_DUPLICATE` | Two `.environment()` calls with the same name | Merge them |
| `SOLUTION_ENV_UNDECLARED` | An environment's `set` or `link` names a resource `.resources()` does not declare | Declare the resource, or fix the name |
| `SOLUTION_ENV_AMBIGUOUS` | An environment names a resource by a bare name two declared kinds share | Write `Kind/Name`, for example `'Queue/Invoices'` |
| `SOLUTION_ENV_NO_NAME` | An `env()` whose name is empty or not a variable name (`env('')`, `env('prod-key')`) | Use a valid variable name: `env('PROD_KEY')` |
| `SOLUTION_CONNECTION_NOT_DEPLOYABLE` | A connection file (or a `rawResource` connection's `spec`) has an empty or missing `authenticationType` or `connectorKey`, as the `uip` 1.207.0 stub does. `pack --dry-run` passes it; deploy refuses it. `apply` refuses too, and `validate` reports it. A file a `connection()` declares is left to `apply`, which patches it | Declare it as `connection(name, { connectorKey })` and run `apply` |
| `SOLUTION_CHANGED_OUTSIDE_SDK` | The folder changed since the last `apply` (a Studio Web edit pulled back, or another tool), and the solution file still describes the old state, so `apply` would undo the edit. It compares the folder with what `.solution-sdk/last-applied.json` recorded: a Flow, Case or BPMN project unregistered outside while the file still lists it, a declared resource whose file is gone, a stated field whose value changed (`maxNumberOfRetries 3 -> 5`), or a `remote.*` import removed outside (a file of its kind under the name the import was stored as, for example `Dup_1`, still counts as the import when it has no `debug_overwrites.json` entry, since that file is per user). `check`, `apply` (dry run too) and `build` all refuse it. Never stale: a folder with no record, a record from before this check, anything about a foreign project, a field the file does not state, and a `rawResource` | Keep the outside edit: run `solution-sdk decompile . -o -` and merge what you keep into the file, or edit the file by hand; a file that matches the folder passes with no flag. Keep the file and undo the edit: only when the user asks, pass `--accept-outside-changes` ([SDK rule 9](sdk-route.md#sdk-critical-rules)) |
| `SOLUTION_RESOURCE_FOREIGN_MAY_USE` | **A warning; the check still passes.** A foreign project (RPA, agent, …) is registered, and the file declares a local resource or a `remote.*` import, present in the folder, that no Flow, Case or BPMN member makes. The foreign project may use it, so the next edit its own skill makes to it (or its removal) trips `SOLUTION_CHANGED_OUTSIDE_SDK`. A `rawResource` is not reported | Remove the declaration unless the solution file should manage the resource; `apply` then shows it as `?` and leaves it alone, even with `--prune` |
| `SOLUTION_SIBLING_NOT_MEMBER` | Cross-project: a member's compiled flow, case or BPMN process calls an in-solution project that is not a member: not in `.projects()`, and not a foreign project (RPA, agent, …) the `.uipx` registers | Add the called Flow, Case or BPMN project to `.projects()`, register a foreign one with its own tool, or change the call. The CLI lets this through: `flow validate` only warns, `pack` and `upload` pass, and `upload` adds an empty process stub that deploy would provision |

`SOLUTION_SIBLING_NOT_MEMBER` reads compiled output (`<Name>.flow`, `caseplan.case`, `<Name>.bpmn`), so it also covers members no SDK wrote. Membership is by project name. On a first greenfield pass there is no compiled output yet, so `check` lists members as `unchecked`; `build` runs the check again after it compiles them.

## Codes `apply` refuses with

A refusal means `apply` runs nothing and exits 1. It refuses on `SOLUTION_PROJECT_DUPLICATE`, `SOLUTION_LIBRARY_MEMBER`, `SOLUTION_RESOURCE_DUPLICATE`, `SOLUTION_SECRET_LITERAL`, `SOLUTION_ID_MISMATCH`, `SOLUTION_PROJECT_ID_MISMATCH`, `SOLUTION_PROJECT_MISSING`, `SOLUTION_SCAFFOLD_NOT_EMPTY`, `SOLUTION_SCAFFOLD_NAME`, `SOLUTION_MEMBER_FOREIGN` and `SOLUTION_CHANGED_OUTSIDE_SDK` from the table above, and on these:

| Code | Why `apply` stops | Way out |
|---|---|---|
| `SOLUTION_NEW_IDENTITY` | The file states ids and the folder has no `.uipx`. `solution init` and `projects add` would mint new ones, and Studio Web would see a different solution | Run `apply` where the `.uipx` is. `--new-identity` only when the user wants a new solution |
| `SOLUTION_PROJECT_MOVED` | A member left one folder for another: one removal plus one addition, so its `Id` and resource keys would be new | Move the folder back. `--new-identity` only when the user accepts a new project identity |
| `SOLUTION_PROJECT_NAME_TAKEN` | A member to register has the name of a project already registered. `projects add` refuses it, even after the old folder is gone | Drop the old member and `apply` (with `--prune` if no `apply` declared it), then add the new one |
| `SOLUTION_LAST_PROJECT` | The plan would unregister every registered project. The CLI cannot remove a solution's last project | Keep at least one member |
| `SOLUTION_FOLDER_NAME` | No `.uipx`, and the folder is not named after the solution | Name the folder after the solution |
| `SOLUTION_NAME_DOTTED` | No `.uipx`, and the name has a dot: `solution init A.B` writes `A/A.B` with no `.uipx` extension (UiPath/cli#6713) | Name the solution without a dot |
| `SOLUTION_INIT_OVERWRITES` | No `.uipx`, and `AGENTS.md` or `CLAUDE.md` is in the folder. `solution init` on CLI 1.207.0 overwrites them | Move them aside, `apply`, merge them back |
| `SOLUTION_RESOURCE_TYPE_CHANGED` | A declared asset or bucket subtype differs from its file's. `resources edit` cannot change a subtype, and `apply` never removes and re-adds | Declare the file's subtype. Or, if the user accepts a new key, `uip solution resources remove <key>` and `apply` again |
| `SOLUTION_RAW_RESOURCE_MISSING` | A `rawResource()` whose file is gone. No command creates a kind the SDK does not model. When the last `apply` saw its file, the message says it was removed outside solution-sdk | Create it with `uip solution resources add` or in Studio Web, then `apply` ([Resource kinds the file cannot create](sdk-develop-solution.md#resource-kinds-the-file-cannot-create)). To keep it removed, drop the `rawResource` from the file |

## Codes from the member fan-out

| Code | When | Fix |
|---|---|---|
| `SOLUTION_MEMBER_UNREGISTERED` | `compile` on a member the `.uipx` does not register yet | Run `solution-sdk apply <file> --no-refresh`, or use `build`, which orders it |
| `SOLUTION_PACK_FAILED` | `validate`'s `uip solution pack --dry-run` failed or called a project not valid | Read the pack output it prints; see [Pack build guide](pack-build-guide.md#read-dataprojects-on-a-failed-pack) |
| `MEMBER_COMMAND_FAILED` | A member command could not start, printed unreadable output, or failed with no diagnostic of its own | Run the printed member command by hand in the member folder. `ConfigError` from `uip maestro …` usually means the builder SDK is not installed globally ([SDK setup](sdk-setup-guide.md)) |
| `MEMBER_DIAGNOSTIC` | A member diagnostic that came with no code | Read the message; fix it in the member |
| `SOLUTION_MEMBER_SOURCE_SHADOWED` | Warning: a member has an SDK source in `.flow-sdk/` and at the member root, for example `Claims/.flow-sdk/Claims.case.ts` and `Claims/Claims.case.ts`. Only the `.flow-sdk/` one is read; the root one is still packed | Delete the one you do not edit |

## Member results

Each member ends `passed`, `failed`, `stale` or `skipped`. Skipped and stale are never counted as passed, and on their own they do not fail the run.

**Skipped**, with one reason:

| Reason | When | What to do |
|---|---|---|
| `NOT_MANAGED` | The member is not a Flow, Case or BPMN project (`check`, `compile`, `validate`: `SOLUTION_MEMBER_FOREIGN` says so too; `decompile`: a foreign project the `.uipx` registers) | Nothing here; its own tool and skill check it. In `.projects()`, delete its line |
| `NO_PROJECT` | The folder holds no project yet. "to scaffold" when `apply` can create it | Run `apply --no-refresh` |
| `NO_SDK_SOURCE` | No SDK source to check or compile. The message names the `decompile` command | Run that command in the member folder |
| `NO_COMMAND` | The type has no command for the verb | Nothing; check it with its own tool |
| `UNSUPPORTED_OS` | The type's tool cannot run on this operating system | Run it where the tool runs |
| `NOT_COMPILED` | `validate` or `decompile` found no compiled file | `build` first |
| `HAS_SOURCE` | `decompile`: the member already has an SDK source, and `decompile` never replaces one | Nothing |

**Stale:** `SOURCE_CHANGED` or `COMPILED_CHANGED`. The source or the compiled file changed since `compile` or `build` last recorded it in `.solution-sdk/compiled.json`. Run `build`. A member the SDK never compiled passes with the note `NOT_COMPILED_BY_SDK`; one `build` records it.

**Unchecked** (cross-project only): `NO_READER` (a type with no reader), `STALE`, `NOT_COMPILED`, `NOT_COMPILED_BY_SDK`, `UNREADABLE`. That member's sibling calls were not checked; it is never reported as passing.

## `prepare` reasons

`solution-sdk prepare` runs a member's owed command only when it is safe. Otherwise it prints the command, does not run it, and the run fails:

| Reason | Means |
|---|---|
| `PLACEHOLDER` | The command still needs a value from you (`<connection-id>`, `<value>`). Fill it in and run it yourself |
| `NOT_UIP_PREPARE` | Not a `uip maestro registry prepare` command (for example `npx flow-sdk registry prepare …`) |
| `UNPARSABLE` | The command text could not be split into arguments |
| `CWD_OUTSIDE_MEMBER` | The command's folder is absolute or climbs out of the member |
