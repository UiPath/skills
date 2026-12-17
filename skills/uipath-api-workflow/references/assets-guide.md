# Assets (`$assets.<alias>`)

A workflow reads Orchestrator assets of the solution as `$assets.<alias>`. Use it for constants and configuration: a base URL, a retry count, a feature flag, a JSON settings object. Keep secrets out: Secret and Credential assets are never exposed through `$assets`.

## Contract

| Part | Where | Shape |
|---|---|---|
| Declaration | `document.metadata.assets` in `Workflow.json` | `[{ "alias": "<identifier>", "name": "<asset name>", "valueType": "text" \| "integer" \| "bool" \| "json" }]` |
| Binding | `bindings_v2.json` next to the workflow | One `asset` entry per declared `name` (below) |
| Solution asset | the solution's resources | An asset of that name and matching type, created by the solution or imported from a tenant folder |

- `alias` is a JavaScript identifier (`^[A-Za-z_$][\w$]*$`), unique in the workflow. `name` is the asset's name as Orchestrator shows it; two aliases may name the same asset. `valueType` is lowercase.
- The binding `uip` writes for a declared asset (Studio Web writes the same entry without `SubType`):

  ```json
  {
    "resource": "asset",
    "key": "<asset name>",
    "value": { "name": { "defaultValue": "<asset name>", "isExpression": false } },
    "metadata": { "BindingsVersion": "2.2", "SubType": "<valueType>" }
  }
  ```

  `SubType` tells `uip solution resources refresh` which asset type to create; without it the asset is created as Text. An asset imported from a tenant folder also carries `value.folderPath`.
- A declaration without its binding and solution asset deploys, then fails at run time. Add and remove all three together (see [Adding an asset](#adding-an-asset)); never hand-edit only one of them.

```json
{
  "document": {
    "dsl": "1.0.0",
    "name": "Workflow",
    "version": "0.0.1",
    "namespace": "default",
    "metadata": {
      "variables": { "schema": { "format": "json", "document": { "type": "object", "properties": {} } } },
      "assets": [
        { "alias": "baseUrl", "name": "Billing API URL", "valueType": "text" },
        { "alias": "settings", "name": "Billing Settings", "valueType": "json" }
      ]
    }
  }
}
```

## Reading values

| `valueType` | Orchestrator type | Value in `$assets.<alias>` |
|---|---|---|
| `text` | Text | string |
| `integer` | Integer | number |
| `bool` | Bool | boolean |
| `json` | JSON | the parsed value, with its shape kept (`$assets.settings.retries`); an empty JSON asset is `null` |

`$assets` is available in every expression, condition and script, like `$context`:

```json
{
  "url": "${$assets.baseUrl + '/invoices/' + $workflow.input.invoiceId}",
  "when": "${$assets.settings.retries > 0}"
}
```

The runtime reads every declared asset before the first task, and each workflow a `run.workflow` task invokes reads its own declarations. A missing or unreadable asset fails the run before any task runs, naming the asset. Do not write to `$assets` (Studio Web flags a write to an asset's value); keep values that change during a run in `$context.variables`.

Default to `$assets` for Text, Integer, Bool and JSON assets: no activity, no connection, typed values, and the asset ships with the solution. Use the Orchestrator connector's Get Asset activity (found with `uip api-workflow registry resolve`) when you need what an explicit step gives:

| Need | Why `$assets` does not fit |
|---|---|
| A specific Orchestrator connection (another tenant or identity) | `$assets` reads with the run's own token and folder. |
| An asset name or folder computed at run time | Declarations are static. |
| The current value later in the run | `$assets` is read once, before the first task. |
| A visible step in logs, traces and the designer, or its own error handling (Try/Catch, retry) | `$assets` is read before any task; a failed read fails the run. |
| A Secret or Credential asset | `$assets` never exposes them. |

## Adding an asset

<!--skill-flavor:assets-authoring:start-->
Use `uip api-workflow assets create`, which does what Studio Web's Data Manager "Add asset" does in one step: it adds the declaration, writes the binding, and adds the asset to the solution with the right type. If `uip api-workflow assets --help` fails, the installed `uip` predates these commands: update it.

```bash
# An asset the solution creates (default --source local): works offline
uip api-workflow assets create --workflow ./<project>/Workflow.json \
  --name "Max Retries" --type integer --value 3 --output json

# An asset that already exists in a tenant folder: needs uip login
uip api-workflow assets create --workflow ./<project>/Workflow.json \
  --name "Billing API URL" --source remote --folder-path Shared/Finance --output json

# Undo: removes the declaration and binding, and the solution's local asset once nothing binds it
uip api-workflow assets delete --workflow ./<project>/Workflow.json --alias Max_Retries --output json
```

- `--alias` is derived from `--name` when omitted (`"Max Retries"` → `Max_Retries`); read it from `Data.Alias`.
- `--type` defaults to `text`. `--value` must parse as that type: an integer, `true`/`false`, or JSON text. It is only for a local asset.
- `create` refuses before writing anything when the name is already declared, the alias is invalid or taken, the value doesn't parse, the solution already holds the name as an asset of another type, or `bindings_v2.json` is malformed.
- Read `Data.Solution`. `Added` or `Unchanged` means done. `Pending` means the declaration and binding are written but the solution step did not run (no session, or no Resource Catalog): run `uip solution resources refresh` after `uip login`. A refresh does not set `--value`; follow the `uip solution resources edit <key> --patch` that `Data.Warnings` names.
- `delete` keeps an asset that something may still need (`InUse`, `Imported` or `Pending`) and names the `uip solution resources remove <key>` to run if nothing else uses it.

The workflow then reads `$assets.<alias>`. Run `uip api-workflow validate` (rule 20): it checks each declaration's alias, name and type.

When the declarations already exist, written by hand or by an older tool, run `uip api-workflow bindings sync --workflow <Workflow.json>` to write the typed bindings, then `uip solution resources refresh` to create any missing asset with the right type.
<!--skill-flavor:assets-authoring:end-->

## Running

<!--skill-flavor:assets-run:start-->
Assets are read from Orchestrator, so a workflow that declares them needs a signed-in session and the folder to read them from:

```bash
uip api-workflow run ./<project>/Workflow.json --folder-key <folder-key> --output json
```

- `--no-auth` refuses the workflow before it starts ("This workflow declares assets …"); a `$assets` mention with no declaration still runs.
- `--folder-key` is required: there is no default folder, and without it Orchestrator refuses the read (error 1101, "A folder is required"). A local run reads every asset from that folder, even one declared with `--folder-path`; that path applies once the solution is deployed.
- A run that reads assets is an authenticated run, so it needs consent under rule 21.
<!--skill-flavor:assets-run:end-->

## Errors

| Message | Cause | Fix |
|---|---|---|
| `Asset '<name>' was not found in the folder the workflow reads it from` | No asset of that name in the folder. | Check the name and the folder; add the asset to the solution or the folder. |
| `Asset '<name>' could not be read from Orchestrator: <reason>` | No session, no access to the folder, or no folder (1101). | Sign in, and give the run a folder that holds the asset. |
| `Asset '<name>' is a <type> asset, but the workflow reads it as <declared>` | The declaration's `valueType` differs from the asset's type, often because a refresh created it as Text from a binding without `SubType`. | Make the declaration match the asset, or recreate the asset with the declared type. |
| `Asset '<name>' does not hold a valid <type> value` | The value doesn't parse as its type (bad JSON, a non-integer). | Fix the asset's value. |
| `Asset '<name>' is a <type> asset, which $assets cannot read` | A Secret or Credential asset. | Read it with the Orchestrator connector's Get Asset activity instead. |
| `… has the alias '<alias>', which is not a valid name` / `The alias '<alias>' is declared for more than one asset` / `… has no asset name` / `… has the type '<type>', which $assets cannot read` | A malformed declaration. `validate` reports these at `/document/metadata/assets/<i>`. | Fix the entry: identifier alias, unique, non-empty name, lowercase `text`, `integer`, `bool` or `json`. |
