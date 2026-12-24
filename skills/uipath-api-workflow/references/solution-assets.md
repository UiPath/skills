# Solution Assets — API Workflows

Set up the Orchestrator assets an API workflow reads as `$assets.<alias>`.

<!--skill-flavor:solution-asset-setup:start-->
## Add a solution asset

For a Text, Integer, Bool or JSON asset the workflow reads as `$assets.<alias>`, run one command. It declares the asset in `document.metadata.assets`, writes its `asset` binding, and adds the asset to the solution ([`uip api-workflow assets create`](#uip-api-workflow-assets-create)):

```bash
# An asset the solution creates, with its value (offline)
uip api-workflow assets create <ASSET_NAME> --workflow <WORKFLOW_PATH> --type <text|integer|bool|json> --value <VALUE> --output json
# An asset that already exists in a tenant folder (needs uip login)
uip api-workflow assets create <ASSET_NAME> --workflow <WORKFLOW_PATH> --type <text|integer|bool|json> --source remote --folder-path <FOLDER_PATH> --output json
```

Read it as `$assets.<Data.Alias>`. If `Data.Solution` is `Pending`, run the command its `Data.Warnings` name. To remove the asset, run `uip api-workflow assets delete <ALIAS> --workflow <WORKFLOW_PATH> --output json` ([`uip api-workflow assets delete`](#uip-api-workflow-assets-delete)); never delete only the declaration by hand.

Run locally with the folder that holds the assets; there is no default folder, and `--no-auth` is refused:

```bash
uip api-workflow run <WORKFLOW_PATH> --folder-key <FOLDER_KEY> --output json
```

Older CLI versions have no `uip api-workflow assets` command (`uip api-workflow --help` does not list it). Use the manual steps there.

### Manual steps

Run from the solution root, in this order:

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

## `uip api-workflow assets create`

Declare an asset the workflow reads as `$assets.<alias>`, write its binding, and add it to the solution: Studio Web's Data Manager "Add asset" in one step. Needs a CLI release that has it ([Older CLI versions](#add-a-solution-asset)).

```bash
uip api-workflow assets create <name> \
  --workflow <path> \
  [--alias <alias>] \
  [--type text|integer|bool|json] \
  [--value <value>] \
  [--source local|remote] \
  [--folder-path <path>] \
  [--output json]
```

| Argument / Flag | Required | Description |
|--|--|--|
| `<name>` | yes | Asset name, as Orchestrator shows it. One declaration per name. |
| `--workflow <path>` | yes | Path to the api-workflow JSON file. The binding goes to `bindings_v2.json` next to it. |
| `--alias <alias>` | no | JavaScript identifier read as `$assets.<alias>`. Derived from `<name>` when omitted (`"Max Retries"` → `Max_Retries`). |
| `--type <type>` | no | `text` (default), `integer`, `bool` or `json`. Must match the asset's type. |
| `--value <value>` | no | Initial value of a local asset: an integer, `true`/`false`, or JSON text for those types. Not valid with `--source remote`. |
| `--source <source>` | no | `local` (default): the solution creates the asset, offline. `remote`: the asset already exists in the tenant; it is looked up there, so run `uip login` first. |
| `--folder-path <path>` | no | Tenant folder of a remote asset, used once the solution is deployed. Not valid with `--source local`. A local `run` still reads every asset from `--folder-key`. |

Success output:
```json
{
  "Result": "Success",
  "Code": "AssetCreated",
  "Data": {
    "Alias": "MaxRetries",
    "Name": "MaxRetries",
    "ValueType": "integer",
    "Source": "local",
    "Workflow": "/abs/path/Workflow.json",
    "BindingsPath": "/abs/path/bindings_v2.json",
    "Solution": "Added",
    "ResourceKey": "f0cf3ed8-6b24-45ef-bd38-d158fc6b762f",
    "ValueSet": true
  }
}
```

`Data.Solution` says what happened to the solution:
- `Added` — the solution now holds the asset; `ResourceKey` is its key.
- `Unchanged` — the solution already held it. A `--value` was not applied; `Data.Warnings` names the `uip solution resources edit <key> --patch` that sets it.
- `Pending` — the asset is not in the solution yet (for `--source remote`, typically no session or no Resource Catalog). The declaration and binding are written. Run `uip login`, then `uip solution resources refresh`; a pack also adds it. If you passed `--value`, it was not stored: after the refresh, set it with `uip solution resources edit <RESOURCE_KEY> --patch '{"value":"<VALUE>"}' --output json`, where `<RESOURCE_KEY>` is the `Key` that `uip solution resources list --kind Asset --source local --output json` shows for `<NAME>`.
- `NotInSolution` — the project is in no solution, so `--value` was not stored.

A `Data.Warnings` entry `The solution's asset "<NAME>" holds <TYPE> values, not <type>: the declaration does not match it. …` (exit `0`) means another change added an asset of another type while the command ran. The declaration and binding are written, `--value` is not stored, and a run would fail with a type mismatch: run `uip api-workflow assets delete <ALIAS>`, then create again with the asset's type, or pick another `<name>`.

Failure output: `Result: "Failure"`, `ErrorCode`, `Message`, `Instructions`, exit `1`. Every refusal comes before anything is written:
- `Asset "<NAME>" is already declared in this workflow` — names compare ignoring case. Read it through its alias, or delete it first.
- `Alias '<ALIAS>' is already declared in this workflow` / `Alias '<ALIAS>' is not a JavaScript identifier` / `--alias must not be empty` — pick another alias, or omit `--alias`.
- `--value is not a valid <type> value` — pass a value of `--type` (the message does not repeat the value).
- `--folder-path names a tenant folder, which only a remote asset has` / `--value sets the value of an asset the solution creates; a remote asset keeps its tenant value` — drop the flag, or change `--source`.
- `The solution's asset "<NAME>" holds <TYPE> values, not <type>` — the solution already holds that name with another type: pass that type with `--type`, or pick another `<name>`. `…, which $assets cannot read` (a Secret or Credential asset): pick another `<name>`.
- `An activity already binds asset "<NAME>" from a tenant folder in <path>` — `--source local` only: pass `--source remote --folder-path <FOLDER>` from `Instructions`, or pick another `<name>`.
- `An activity already binds asset "<NAME>" as <type> in <path>` — `--source local` only: pass that type with `--type`, or pick another `<name>`.
- `The solution already has its own asset "<NAME>", which a binding with no folder would read instead of the tenant's` / `The solution already has an asset "<NAME>", and without the Resource Catalog it cannot be told to be the tenant's import` — `--source remote` without `--folder-path`: pass `--folder-path` (from `Instructions` when it names one), or `uip login` and run again, or pick another `<name>`.
- `No asset "<NAME>" found in tenant folder "<FOLDER>"` (`not_found`), `Asset "<NAME>" … is of type <TYPE>, not <type>`, `<N> assets named "<NAME>" of type <type> exist in the tenant` — `--source remote` only; follow `Instructions` (another `--folder-path`, `--type`, or `--source local`).
- `<path> is not a bindings file: …; nothing was changed` / `document.metadata in <path> is not an object` — fix that file first.
- `The solution's resources could not be read: …` — fix the solution's resource files and run again; a missing session or Resource Catalog only makes the solution step `Pending`.
- `<file> changed while the command ran; nothing was written` (also from `delete`, `Retry: RetryLater`) — another editor saved the file: run the command again.

## `uip api-workflow assets delete`

Undo `assets create`: delete the declaration, its binding once no declaration reads the name, and the solution's local asset once no project of the solution binds it.

```bash
uip api-workflow assets delete <alias> --workflow <path> [--output json]
```

| Argument / Flag | Required | Description |
|--|--|--|
| `<alias>` | yes | Alias of the declaration (the `<alias>` of `$assets.<alias>`), case-sensitive. |
| `--workflow <path>` | yes | Path to the api-workflow JSON file. |

Success output:
```json
{
  "Result": "Success",
  "Code": "AssetDeleted",
  "Data": {
    "Alias": "MaxRetries",
    "Name": "MaxRetries",
    "Workflow": "/abs/path/Workflow.json",
    "BindingRemoved": true,
    "Solution": "Deleted",
    "ResourceKey": "f0cf3ed8-6b24-45ef-bd38-d158fc6b762f"
  }
}
```

`Data.Solution`: `Deleted` (the solution's own asset is gone; next to an imported asset of the same name, that is the `<name>_<N>` a local `create` made, and the import stays), `Imported` (kept: the solution only links the tenant asset; always the answer for a declaration made with `--folder-path`, which deletes no solution asset), `InUse` (kept: another declaration or project still binds the name; `BindingRemoved` is `false` when it is this workflow), `NotFound` (the solution holds no asset of that name), `NotInSolution`, or `Pending` (kept because something could not be checked, such as no session; `Data.Warnings` names `uip login` or the `uip solution resources remove <key>` to run once nothing uses it).

Failure modes:
- `No asset with alias '<ALIAS>' is declared in <path>` (`not_found`) — `Instructions` lists the declared aliases.
- `<path> is not a bindings file: …; nothing was changed` — fix `bindings_v2.json` first.

<!--skill-flavor:solution-asset-setup:end-->
