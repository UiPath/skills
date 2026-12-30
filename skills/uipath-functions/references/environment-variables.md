# Function Environment Variables

A deployed function, Python or JS/TS, reads its environment variables from its Orchestrator process. `.env` is for local runs only and is not packaged.

```python
model_id = os.getenv("MODEL_ID", "<DEFAULT>")
```

```typescript
const modelId = process.env["MODEL_ID"] ?? "<DEFAULT>";
```

## Where to set them

The value is text everywhere: one `KEY=VALUE` per line, not JSON.

| Scope | How |
|-------|-----|
| Default for deployments of a solution | `uip solution resources edit <RESOURCE_KEY> --patch '{"environmentVariables":"MODEL_ID=<VALUE>"}'` before `solution pack`. Sign in first (`uip login`): signed out, the command can answer Success and write nothing, so check that `Data.Spec.EnvironmentVariables` in the result has the value. `<RESOURCE_KEY>` is `resource.key` in `resources/solution_folder/process/function/<NAME>.json` |
| One deployment of a solution | `uip solution deploy config get <PACKAGE> -d config.json`, then `uip solution deploy config set config.json <PROCESS_NAME> environmentVariables 'MODEL_ID=<VALUE>'`, then `uip solution deploy run --name <DEPLOYMENT_NAME> --package-name <PACKAGE> --package-version <VERSION> --folder-name <NEW_FOLDER> --parent-folder-path '<PARENT_PATH>' --config-file config.json --output json` |
| One process | `uip or processes update <PROCESS_KEY> --environment-variables $'MODEL_ID=<VALUE>\nREGION=EU'` — replaces the whole set, so include the variables to keep |
| One job | `uip or jobs start <PROCESS_KEY> --folder-path '<FOLDER_PATH>' --environment-variables 'MODEL_ID=<VALUE>'` — replaces the process's whole set for that job, so repeat every variable the function needs |

The generated resource file has no `environmentVariables` field until one is set. That does not mean functions lack support.

## Values from an asset

Creating an asset does not put it in the environment. Set a variable's whole value to `%ASSETS/<ASSET_NAME>%`; the platform substitutes the asset from the job's folder before the function starts.

```text
API_HOST=%ASSETS/ApiHost%
```

If the asset is missing, the job still runs and the variable is unset. Fail in code when a required variable is empty.

Never write a secret as a literal value: it is stored in the solution package, the config file or the process settings. Never log or return a resolved value.
