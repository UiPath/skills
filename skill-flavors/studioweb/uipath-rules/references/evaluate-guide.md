<!--skill-flavor:run-approval:start-->
4. **Never run `uip rules eval runs start` here.** It packs the solution from a `.uipx` on disk, and Studio Web keeps none, so it fails with `holds no .uipx` before uploading anything. After writing the local files, tell the user the set is ready.
<!--skill-flavor:run-approval:end-->
<!--skill-flavor:run-target:start-->
Not available in Studio Web (Critical Rule 4).
<!--skill-flavor:run-target:end-->
<!--skill-flavor:personal-workspace-row:start-->
<!--skill-flavor:personal-workspace-row:end-->
<!--skill-flavor:unknown-eval-command:start-->
| `error: unknown command 'eval'` | The host bundles the CLI, and this one has no `uip rules eval`. Show the user the error and stop. |
<!--skill-flavor:unknown-eval-command:end-->
<!--skill-flavor:run-record:start-->
No run record exists here, so pass `--project-id <PROJECT_ID>`, the open project's id, to every read command; `runs list --set <SET_NAME> --project-id <PROJECT_ID>` lists the runs.
<!--skill-flavor:run-record:end-->
