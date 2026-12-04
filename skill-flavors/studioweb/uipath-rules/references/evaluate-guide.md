<!--skill-flavor:run-approval:start-->
4. **Run `uip rules eval runs start` only on the open solution, and only when the request asks to run the set.** Pass `--solution-id` and `--project-id`, the open solution's and project's ids: the run uses the rule as Studio Web holds it and uploads nothing, so there is nothing to approve. Never run it without both ids; it then packs a solution from a `.uipx`, which Studio Web keeps none of, and fails with `holds no .uipx`.
<!--skill-flavor:run-approval:end-->
<!--skill-flavor:run-target:start-->
```bash
uip rules eval runs start --set <SET_NAME> --solution-id <SOLUTION_ID> --project-id <PROJECT_ID> --wait --path <PROJECT_DIR> --output json
```

`<SOLUTION_ID>` and `<PROJECT_ID>` are the open solution's and project's ids. Always pass both: `--project-id` alone reads the solution id from a `.uipx`. `--wait` polls until the run ends (default 600 seconds; `--timeout <SECONDS>`, at most 3600) and prints one envelope with `Code: RulesEvalRunCompleted` and each data point's result in `Data.Results`. The misses are what `runs results <RUN_ID> --only-failed` lists (step 5): a data point that errored or that any evaluator scored below full marks.

Without a folder flag the rule is evaluated in the personal workspace; pass `--folder-path` or `--folder-key` (never both) for another folder.
<!--skill-flavor:run-target:end-->
<!--skill-flavor:personal-workspace-row:start-->
<!--skill-flavor:personal-workspace-row:end-->
<!--skill-flavor:unknown-eval-command:start-->
| `error: unknown command 'eval'` | The host bundles the CLI, and this one has no `uip rules eval`. Show the user the error and stop. |
| `runs start`: `unknown option '--solution-id'` | This host's CLI cannot run a set on the open solution yet. Tell the user the set is ready to run from the Evaluate tab, and stop. |
<!--skill-flavor:unknown-eval-command:end-->
<!--skill-flavor:run-record:start-->
No run record exists here, so pass `--project-id <PROJECT_ID>`, the open project's id, to every read command; `runs list --set <SET_NAME> --project-id <PROJECT_ID>` lists the runs.
<!--skill-flavor:run-record:end-->
