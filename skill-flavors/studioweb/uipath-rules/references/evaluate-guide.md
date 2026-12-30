<!--skill-flavor:run-approval:start-->
4. **Run `uip rules eval runs start` only when the request asks to run the set and states the open solution's id.** Pass that id as `--solution-id <SOLUTION_ID>`. Never look it up, read it from a file, or pass a project or entry-point id in its place (the one exception is the Extraction Guide's own cases, below). The CLI finds the rules project in that solution by the local project's name, and the run uses the rule as Studio Web holds it and uploads nothing, so there is nothing to approve. Never run it without `--solution-id`: it then packs a solution from a `.uipx` and fails with `holds no .uipx`. When the request does not ask to run the set, gives no solution id, or a Failures row says to stop, tell the user the set is ready to run from the Evaluate tab, and stop. For the Extraction Guide's own cases (including the fuller tests it offers once the user accepts them, not other tests the user asked for), take the id from a `debug` run's log and, when none is available, run them with `debug`.
<!--skill-flavor:run-approval:end-->
<!--skill-flavor:run-command:start-->
```bash
uip rules eval runs start --set '<SET_NAME>' --solution-id <SOLUTION_ID> --wait --path <PROJECT_DIR> --output json
```

`<SOLUTION_ID>` is the id the request states (Critical Rule 4). On `runs start`, never pass `--project-id` without it: alone, it reads the solution id from a `.uipx`.
<!--skill-flavor:run-command:end-->
<!--skill-flavor:run-folder:start-->
Without a folder flag the rule is evaluated in the personal workspace; pass `--folder-path` or `--folder-key` (never both) for another folder.
<!--skill-flavor:run-folder:end-->
<!--skill-flavor:runs-start-upload-row:start-->
| `runs start`: `Studio Web has no solution <SOLUTION_ID>` | The id is not the open solution's. Never guess another id or drop `--solution-id`; stop (Critical Rule 4) |
| `runs start`: `has no business rules project named '<NAME>'` | The local project's name does not match the one in Studio Web; the message lists the solution's projects. Stop (Critical Rule 4) |
| `runs start`: a login or service error no other row covers | Show the user the error, and stop (Critical Rule 4) |
<!--skill-flavor:runs-start-upload-row:end-->
<!--skill-flavor:personal-workspace-row:start-->
| `runs start`: `permission_denied` on the personal workspace | Pass `--folder-path` or `--folder-key` for a folder the user can run in. Studio Web signs the CLI in, so logging in again does not help |
<!--skill-flavor:personal-workspace-row:end-->
<!--skill-flavor:unknown-eval-command:start-->
| `error: unknown command 'eval'` | The host bundles the CLI, and this one has no `uip rules eval`. Show the user the error and stop. |
| `runs start`: `unknown option '--solution-id'` | This host's CLI cannot run a set on the open solution yet. Stop (Critical Rule 4) |
<!--skill-flavor:unknown-eval-command:end-->
<!--skill-flavor:run-record:start-->
No run record exists here, so pass `--solution-id <SOLUTION_ID>`, the open solution's id, to every read command, or `--project-id <PROJECT_ID>` (`Data.ProjectId` from `runs start`); `runs list --set <SET_NAME> --solution-id <SOLUTION_ID>` lists the runs.
<!--skill-flavor:run-record:end-->
<!--skill-flavor:no-run-record-row:start-->
| `No local record of eval run` / `No local run records for evaluation set` (`not_found`) | Pass `--project-id <PROJECT_ID>` |
<!--skill-flavor:no-run-record-row:end-->
