<!--skill-flavor:assets-authoring:start-->
In Studio Web the solution's resources belong to the host, and the designer shows `$assets` only while the `FE.ApiWfAssets` feature flag is on.

- **The user adds it in the designer.** Data Manager > Assets > Add asset picks a solution asset, an Orchestrator asset (added to the solution on pick) or a new one, and writes the declaration and binding itself. This is the complete path; prefer it when the user is at the designer.
- **You add it to the file.** Run the embedded `uip api-workflow assets create --workflow Workflow.json --name <name> [--type text|integer|bool|json] --output json` from the project root. It writes the declaration and the binding; the solution step does not run in this host, so `Data.Solution` is `Pending` with the warning "The solution step does not run in this host." Then add the asset to the solution through the host resource capability the session exposes (inspect its live schema first). When none is exposed, tell the user the asset row in Data Manager > Assets is flagged as missing and ask them to add or reconnect it there. If `uip api-workflow assets --help` fails, report it as a host gap.
- **Undo** with the embedded `uip api-workflow assets delete --workflow Workflow.json --alias <alias> --output json`; it removes the declaration and binding and leaves the solution's asset to the host.

The workflow then reads `$assets.<alias>`. Run `uip api-workflow validate Workflow.json --output json` (rule 20): it checks each declaration's alias, name and type.
<!--skill-flavor:assets-authoring:end-->

<!--skill-flavor:assets-run:start-->
Run through the consent-gated `RunProject` host operation (rule 21). The debug run reads each declared asset from the folder it deploys into, so the asset must be in the solution first; an asset missing from the solution fails the run before its first task, naming the asset.
<!--skill-flavor:assets-run:end-->
