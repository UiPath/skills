<!--skill-flavor:run-approval:start-->
4. **Run `uip rules eval runs start` only when the request asks to run the set, and only on the open solution.** Pass `--solution-id <SOLUTION_ID>`, the open solution's id as the request or Studio Web gives it; Studio Web keeps no `.uipx`, so the id is not on disk. The CLI finds the rules project in that solution by the local project's name, and the run uses the rule as Studio Web holds it and uploads nothing, so there is nothing to approve. Never run it without `--solution-id`: it then packs a solution from a `.uipx` and fails with `holds no .uipx`. When the request does not ask to run the set, gives no solution id, or a Failures row says to stop, tell the user the set is ready to run from the Evaluate tab, and stop.
<!--skill-flavor:run-approval:end-->
<!--skill-flavor:run-target:start-->
```bash
uip rules eval runs start --set <SET_NAME> --solution-id <SOLUTION_ID> --wait --path <PROJECT_DIR> --output json
```

`<SOLUTION_ID>` is the open solution's id (Critical Rule 4). On `runs start`, never pass `--project-id` without it: alone, it reads the solution id from a `.uipx`. `--wait` polls until the run ends (default 600 seconds; `--timeout <SECONDS>`, at most 3600) and prints one envelope with `Code: RulesEvalRunCompleted` and each data point's result in `Data.Results`. The misses are what `runs results <RUN_ID> --only-failed` lists (step 5): a data point that errored or that any evaluator scored below full marks.

Without a folder flag the rule is evaluated in the personal workspace; pass `--folder-path` or `--folder-key` (never both) for another folder.
<!--skill-flavor:run-target:end-->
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
