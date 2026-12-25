<!--skill-flavor:critical-rules-extra:start-->
14. A new process goes into a project's main file in `/solution`: the `.bpmn` its `entry-points.json` names, `Process.bpmn` in a project Studio Web created (`uip maestro bpmn init` included). Studio Web packages any other `.bpmn` only as a non-default entry point and shows nothing outside `/solution`. Before writing a `.bpmn`:
    1. Pick the project: the one the request names (`B`, or `A/B`, names `/solution/B`), else the open one; create a missing one by step 3.
    2. When its main file already holds a process (not empty, and after `decompile`, `check --graph` lists a node besides one start and one end event, all an `init` template has), never build over it unasked. If the request named this project, ask the user whether to replace its process or use a new project; on *new project*, step 3 settles the name and its question joins this one; on *replace*, build into its main file through the [Validation loop](references/workflow-guide.md#validation-loop). When the request says nobody will answer questions, or the project is only the open one, go to step 3 without asking whether to replace.
    3. `<NewProject>` is the name the user gave in step 2's answer, else the project the request named in step 1 when step 2 did not send you here, else the request's `.bpmn` name without `.bpmn`. Use it as given, never your own, unless `/solution` already has it: then ask for another (when nobody will answer, add a suffix and list it on `Assumed:`). A process description ("an invoice approval process") is not a name. With no name, ask for the project's name before `init`, offering a short process name as default, inside step 2's question when asked; only when nobody will answer, use that short name. Then run `uip maestro bpmn init <NewProject>` from `/solution` or the `CreateProjects` tool (same name); call neither before `<NewProject>` is settled. Never pass `--force`.

    A `.bpmn` file name, working directory or "local" project in the request changes none of this, however firmly it says "main file": never add a `.bpmn` of that name or repoint `entry-points.json` at one. Nor does a nested path (`A/B`, `A/B/B.bpmn`): `/solution` projects are flat, so `uip maestro bpmn init A/B` fails. Never `mkdir`/`cp` the nested layout by hand: a `.bpmn` in a folder under `/solution/B` is not its main file, so the template `Process.bpmn` stays the entry point and fails `validate` (`MISSING_DI_SHAPE`). `init B` answering `already exists` means that project exists: apply step 2 to it, never copy it. Name the project and file used on the final report's `Assumed:` line. An existing `.bpmn` outside `/solution` is edited through a copy ([Studio Web](#studio-web)).
<!--skill-flavor:critical-rules-extra:end-->

<!--skill-flavor:variable-owner-extra:start-->
    Studio Web ships its own SDK: when `validate` refuses a node's `updates` with `BPMN.Variables cannot be attached to bpmn:<type>`, write the variable the way the older-SDK note in [Variable owners](references/bpmn-runtime.md#variables-and-the-process-contract) says.
<!--skill-flavor:variable-owner-extra:end-->

<!--skill-flavor:host-setup:start-->
## Studio Web

**The builder SDK is built in.** `uip maestro bpmn check`, `compile`, `decompile` and `merge` run `@uipath/maestro-builder-sdk` inside the page. Install nothing: no `npm`, Node process or Python.

**The open solution is the workspace.** `/solution` is the user's open Studio Web solution; never create another. Each project is a folder `/solution/<Project>/` with its `.bpmn`, `project.uiproj` and package files. Create a BPMN project only when the user asks for one or [Critical Rule 14](#critical-rules) needs one: `uip maestro bpmn init <Project>` from `/solution`. `Data.AutoCreatedSolution` in the response means `init` ran outside the open solution: rerun it from `/solution` and report the stray directory.

**Edit the open process.** Each turn's context gives:

- `CurrentFile.AbsolutePath` — the open file (`/solution/Approval/Process.bpmn`).
- `CurrentFile.IsCurrentFileEmpty` — `true` when the open `.bpmn` holds no process yet.
- `CurrentProject.AbsolutePath` — the open project (`/solution/Approval`).
- `CurrentWorkingDirectory` — the shell's directory; it can differ from the project, so `cd` to the project first.

The target is the `.bpmn` the user names, else the one at `CurrentFile.AbsolutePath`. Check a named `.bpmn` with `ls <path>`: no such file means a new process, built where [Critical Rule 14](#critical-rules) says; a file outside `/solution` stays the target: follow [an existing `.bpmn` outside a `/solution` project](#studio-web). Below, `<Project>` is the target's folder, `<Name>` its file name without `.bpmn`, and `<Draft>` is `/tmp/bpmn-draft/<Project>/<Name>`.

**The target `.bpmn` is the single source of truth.** The user can change it on the canvas between turns, so never reuse a `.bpmn.ts` from an earlier turn: decompile a fresh one every turn.

**Where drafts live.** `/solution/<Project>/.flow-sdk/` keeps `<Name>.bpmn.ts`, the undo copy `original/<Name>.bpmn` and the `registry prepare` output. `<Draft>/baseline/`, `<Draft>/edited/` and, for a business rule added in an edit, `<Draft>/scratch/` hold throw-away copies, rebuilt each turn; a page reload clears `/tmp`.

**An existing `.bpmn` outside a `/solution` project** (mounted, for example under `/sandbox`, or loose in `/tmp`) has no `project.uiproj`. Outside `/solution` and `/tmp`, file tools, `cp` and `validate` reach it; `decompile`, `compile`, `merge` and `node` answer `ENOENT`, `the builder SDK works only on files under /solution and /tmp` or `path is outside /solution and /tmp`. Ignore the hint to pass a copy under `/solution`: copying it into a project fails (`binary writes are not supported`). Edit a copy:

1. Run `cd /tmp && mkdir -p /tmp/bpmn-work/<Name>` and copy the target there as `<Name>.bpmn`. That folder replaces `/solution/<Project>` in the [Workflow](references/workflow-guide.md#workflow) and [Validation loop](references/workflow-guide.md#validation-loop); `<Draft>` is `/tmp/bpmn-draft/<Name>`.
2. Run the loop there without `refresh`, whatever the rules say: with no `project.uiproj` it fails. Keep a seeded `.metadata({ entryPointId: false })`: only `refresh` needs the id, and deleting it stamps a new one on the start event. Skip the loop's **A process with connectors** bullet: it reads `bindings_v2.json`, which only `refresh` writes.
3. `cp` the result back over the target (`node` cannot reach it), then `validate` the target and `grep` it for what the edit added (for example `bpmn:subProcess`), since `validate` also passes on an unchanged file. To undo, `cp` the work folder's `.flow-sdk/original/<Name>.bpmn` back over the target.

Never hand-edit the target's XML with `node`, `sed` or a regex instead: a command that answers an error did not run, so the edit is missing and the report must not claim it.

Never run `init` to give an existing file outside `/solution` a project. The user did not ask for one, and its template is a second process that fails `validate`.

**Never delete or rename a file under `/solution`;** the file system refuses both, so overwrite it. `ls -l` shows every file there as 0 bytes: use `wc -c` for a size.

**A read-only page refuses every write.** When the page shows "Locked by you" and an Edit button, writes fail, sometimes as `[object Object]`: tell the user to click Edit, then retry.

**The builder SDK can be off for this user.** An SDK verb answering `ConfigError` "this host has no way to run …" means it is not enabled: say so, and stop.

Every `uip` call prints `[WARN] [Telemetry] applicationinsights package not available`: harmless.

### Commands in Studio Web

Some reference commands do not work in Studio Web:

| Command | In Studio Web |
| --- | --- |
| `uip maestro bpmn check`, `compile`, `decompile`, `merge` | Work in the page; `merge` takes only `--original`, `--baseline` and `-o`. Check a compiled `.bpmn` with `validate`. |
| `uip maestro bpmn format`, `refresh`, `validate` | Work. `format` adds only missing shapes; `format --relayout` lays out the whole diagram again ([Validation loop](references/workflow-guide.md#validation-loop)). |
| `uip maestro bpmn registry search`, `get`, `list`, `pull` | Work: the extension-type catalog. |
| `uip maestro registry search`, `describe`, `prepare` | Work: the connector library. Run `prepare` from the project folder. |
| `uip maestro registry pull` | No effect: the session's library is always loaded. |
| `uip solution resources add`, `list` | Work. |
| `uip solution resources refresh` | Fails: no local `.uipx`. Add connections with `resources add` (the [Validation loop](references/workflow-guide.md#validation-loop)). |
| `uip solution publish`, `uip solution deploy run` | Work. Studio Web packages and signs in for `publish`. |
| `uip maestro bpmn debug "<Project>" --inputs '{}'` | Works: a real run of the process open in the designer ([`references/operate.md`](references/operate.md)). |
| `uip maestro bpmn debug-instances variables`, `variables-all`, `incidents` | Work, with the `Trace ID` that `debug` prints. |
| `uip maestro bpmn pack`, `uip solution pack`, `upload` | Not available. Studio Web owns the solution. |
| `uip maestro bpmn eval` | Not available ([Evaluating a process](#evaluating-a-process)). |
| `uip login` | Not available: you are already signed in to the user's tenant. |
| `node -e` | Works for a small `fs` script; no `crypto` or `uuidgen`. |
| `npm`, `npx`, the `flow-sdk` bin, `python3` | Not available. |

For an unavailable command a reference gives, use this guide's Studio Web route; with none, tell the user.

<!--skill-flavor:host-setup:end-->

<!--skill-flavor:operating:start-->
Debug, publish, deploy, run a deployed process, inspect a job, and drive an
instance's lifecycle; you are already signed in to the user's tenant.
Before every publish or debug, run `uip maestro bpmn refresh .` and make sure
each connection is in the solution ([Validation loop](references/workflow-guide.md#validation-loop)).
Run the process with `uip maestro bpmn debug "<Project>" --inputs '{}'`; its
`Trace ID` is the debug instance id: report a value read with
`uip maestro bpmn debug-instances variables <Trace ID> --output json`, never
one from the process logic.
Publish the open solution with `uip solution publish` (destination is the
user's choice). `bpmn debug` is a REAL run, not validation. Every
mutation needs the user's decision for that action. Read
**[`references/operate.md`](references/operate.md)**.
<!--skill-flavor:operating:end-->

<!--skill-flavor:evaluating:start-->
Evaluations are not available in Studio Web: `uip maestro bpmn eval` (evaluators, eval sets, simulations, eval runs) is not a command here, so do not follow [`references/evaluate.md`](references/evaluate.md).
When asked to evaluate a process, tell the user evaluations run from the `uip` CLI on their own machine.
<!--skill-flavor:evaluating:end-->

<!--skill-flavor:draft-upload-summary:start-->
Outside plan mode, a mermaid diagram or outline in chat is not the deliverable; the validated target `.bpmn` on the canvas is.
The skeleton goes into the open target and makes no `registry` calls.
The canvas shows it, so there is no upload: the gate reply names the target path, and *Build it* ends with the [final report](references/final-report-template.md).
<!--skill-flavor:draft-upload-summary:end-->

<!--skill-flavor:model-extra:start-->
<!--skill-flavor:model-extra:end-->

<!--skill-flavor:draft-route-extra:start-->
<!--skill-flavor:draft-route-extra:end-->

<!--skill-flavor:route-new:start-->
| New process | [Building by hand](references/workflow-guide.md) |
| Only its shape (draft, outline, sketch) | [Draft first](#draft-first) |
<!--skill-flavor:route-new:end-->
