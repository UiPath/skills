<!--skill-flavor:run-approval:start-->
4. **Run `uip rules eval runs start` only with the user's approval.** It uploads `/solution` and starts a run on the tenant. Approval in the request counts, even when it also says not to ask. Otherwise ask, and run only after the user approves. When there is no approval and no one can answer, stop after the local files and tell the user the set is ready to run.
<!--skill-flavor:run-approval:end-->
<!--skill-flavor:run-target:start-->
Studio Web supplies the sign-in. Without a folder flag the rule is evaluated in the personal workspace; pass `--folder-path` or `--folder-key` (never both) for another folder. `--path` is the rule's project under `/solution/`. `runs start` uploads `/solution`, the open Studio Web project, over itself, so no Studio Web edit is lost.
<!--skill-flavor:run-target:end-->
<!--skill-flavor:personal-workspace-row:start-->
<!--skill-flavor:personal-workspace-row:end-->
<!--skill-flavor:unknown-eval-command:start-->
| `error: unknown command 'eval'` | The host bundles the CLI, and this one has no `uip rules eval`. Show the user the error and stop. |
<!--skill-flavor:unknown-eval-command:end-->
<!--skill-flavor:run-record:start-->
A run record from an earlier session may be gone here, so pass `--project-id <PROJECT_ID>` to every read command: `Data.ProjectId` from `runs start`, which is the open project's id.
<!--skill-flavor:run-record:end-->
