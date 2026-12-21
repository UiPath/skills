# Solution Assets — API Workflows

Set up the Orchestrator assets an API workflow reads as `$assets.<alias>`.

<!--skill-flavor:solution-asset-setup:start-->
## Add a solution asset

For a Text, Integer, Bool or JSON asset the workflow reads as `$assets.<alias>`, run from the solution root, in this order:

1. Create the asset with its type, or import an existing Orchestrator asset:

   ```bash
   uip solution resources add --source local --kind Asset --name <ASSET_NAME> --type <Json|Text|Integer|Bool> --output json
   uip solution resources add --source remote --kind Asset --name <ASSET_NAME> --folder-path <FOLDER_PATH> --output json
   ```

2. Set the value of a local asset. `<RESOURCE_KEY>` is `Data.Key` from step 1. A new local Text or JSON asset starts empty (Integer at `0`, Bool at `false`), and deploy refuses an empty value. For JSON the value is a JSON string:

   ```bash
   uip solution resources edit <RESOURCE_KEY> --patch '{"value":"<VALUE>"}' --output json
   uip solution resources edit <RESOURCE_KEY> --patch '{"value":"{\"retries\":3}"}' --output json
   ```

3. Declare the asset in `document.metadata.assets` ([workflow-file-format.md § Solution Assets](workflow-file-format.md#solution-assets)), then write its `asset` binding:

   ```bash
   uip api-workflow bindings sync --workflow <WORKFLOW_PATH> --output json
   ```

   If the output has no `AssetBindings`, this CLI does not write asset bindings: add the binding by hand ([workflow-file-format.md § Solution Assets](workflow-file-format.md#solution-assets)).

4. Sync the solution:

   ```bash
   uip solution resources refresh --solution-folder <SOLUTION_DIR> --output json
   ```

> Keep this order: with a binding that has no `metadata.SubType` (hand-written, or from Studio Web), a `refresh` before step 1 creates the asset as Text, and a JSON, Integer or Bool declaration then fails the run with a type mismatch ([§ Solution Assets](workflow-file-format.md#solution-assets)).

Run locally with the folder that holds the assets; there is no default folder, and `--no-auth` is refused:

```bash
uip api-workflow run <WORKFLOW_PATH> --folder-key <FOLDER_KEY> --output json
```
<!--skill-flavor:solution-asset-setup:end-->
