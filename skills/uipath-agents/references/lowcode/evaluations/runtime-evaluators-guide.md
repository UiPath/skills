# Runtime Evaluators: Create or Import

<!--skill-flavor:runtime-evaluators-body:start-->
How to give a **published** agent (a deployed process) the evaluators its runtime evals score with. Two paths:

- **Import an existing evaluator.** The agent project already has evaluators in `evals/evaluators/*.json` (built in Studio Web or with `uip agent eval evaluator add`). Reuse them with `uip eval evaluator import`. This is the default when the files exist. It needs a CLI whose eval tool has the verb: if `uip eval evaluator import --help` is an unknown command, update `uip` or use the create path.
- **Create an evaluator.** No file to reuse, or you need a type or setting the project's files don't have. Use `uip eval evaluator create` with a type ID and config from the table below.

Both write to the runtime store for one process key. Design-time files in the project stay as they are; editing them later does not change the runtime evaluator until you import again.

Command reference for every `uip eval` verb: [runtime-eval-run.md](runtime-eval-run.md).

## Step 1 — Find the process key, folder key and workload ID

```bash
# Process key and folder key (GUIDs) of the published agent
uip or processes list --folder-path "<folder path>" --process-type Agent --output json
```

Use `Data[].Key` as `--process-key` and `Data[].FolderKey` as `--folder-key`. `--workload-id` is the agent ID, `Data.ProjectKey` of:

```bash
uip or processes get <process-key> --all-fields --output json
```

If the process already has evaluators or eval sets, reuse the `WorkloadId` that `uip eval evaluator list` prints instead: a set and its evaluators must share one workload ID. Details: [runtime-eval-run.md § Workload ID](runtime-eval-run.md#workload-id).

## Step 2a — Import existing evaluators

```bash
uip eval evaluator import \
  --process-key <process-key> \
  --workload-id <agent-id> \
  --folder-key <folder-key> \
  --input <agent-project>/evals/evaluators \
  --output json
```

`--input` takes one or more evaluator files or directories. For a directory, every `*.json` file directly inside it is imported (subfolders are not).

Output code: `EvaluatorsImported`. One row per file:

| Field | Use |
|-------|-----|
| `ExternalId` | `lowcode-evaluator-<file id>`. Pass this to `uip eval eval-set create/update --evaluator-refs`. |
| `EvaluatorId` | Runtime ID for `uip eval evaluator get/update/delete`. |
| `EvaluatorTypeId` | The runtime type the file mapped to (see below). |
| `Source` | The file it came from. |

What the import does:

- **Checks every file before writing any.** A bad file (invalid JSON, missing `id`/`name`, an unsupported `type`, a missing `model` or `prompt`, a file already in the new format) fails the whole command with `ValidationError` (exit 3) and `Nothing was imported`. Fix the files it names and run it again.
- **Updates in place on re-import.** The evaluator is keyed on the file's `id`. Importing the same file again updates that evaluator and keeps its `EvaluatorId`; it never makes a duplicate. If an import fails part-way, the error lists what was already imported, and running the same command again is safe.
- **Resolves `"model": "same-as-agent"`** to the model of the deployed agent package. Files from `uip agent eval evaluator add` use `same-as-agent`, so they import as they are.

Only **low-code** evaluator files import. Their `type` maps to a runtime type:

| File `type` | Studio Web label | Runtime `EvaluatorTypeId` | Needs |
|-------------|------------------|---------------------------|-------|
| 1 | Exact match | `uipath-exact-match` | — (imports case-sensitive: `caseSensitive: true`, unlike the Step 2b example) |
| 4 | Factuality (older files; not offered in Studio Web today) | `uipath-llm-judge-output-semantic-similarity` | `model` |
| 5 | LLM-as-a-judge: Semantic Similarity | `uipath-llm-judge-output-semantic-similarity` | `model`, `prompt` |
| 6 | JSON similarity | `uipath-json-similarity` | — |
| 7 | Trajectory | `uipath-llm-judge-trajectory-similarity` | `model` |

The mapping lives in the backend, so trust the `EvaluatorTypeId` the import returns over this table.

These files are refused before anything is sent, with one line per file:

| File | Message | What to do |
|------|---------|------------|
| `type` 2 (Contains), 3 (Regex), 8 (ContextPrecision), 9 (Faithfulness) or 10 (CSVColumnExactMatch) | `<Label> (<type>) isn't supported for import yet` | No runtime type exists for it yet. Tell the user it was left out, or create a close equivalent with Step 2b. |
| `type` 4, 5 or 7 with no `model` key | `... has no "model", so it was saved by an older version. Open the agent project in Studio Web to upgrade it, then retry the import, or add "model": "same-as-agent"` | Ask the user to open the project in Studio Web, which upgrades the file, then import again. If the file was written by hand and only lacks the key, add `"model": "same-as-agent"`. |
| Already in the new format (`evaluatorTypeId` and `version`, as coded-agent evaluators are) | `the file is already in the new evaluator format ...` | Use Step 2b once with the file's `evaluatorTypeId`, `evaluatorConfig` and `version`. The evaluator gets a new `ExternalId`; add it to the eval set's `--evaluator-refs` together with the refs already there (`Data.EvaluatorRefs` of `uip eval eval-set get`), because that flag replaces the list. |

## Step 2b — Create an evaluator

```bash
uip eval evaluator create \
  --process-key <process-key> \
  --workload-id <agent-id> \
  --folder-key <folder-key> \
  --name "<name>" \
  --description "<what it scores>" \
  --evaluator-type-id <type-id> \
  --evaluator-config '<config JSON>' \
  --output json
```

Output code: `EvaluatorCreated`. Pass `Data.ExternalId` to `--evaluator-refs`.

Pick the type from what the data points will hold:

| Score on | `--evaluator-type-id` | Data point needs |
|----------|-----------------------|------------------|
| Output equals the expected output | `uipath-exact-match` | `--expected-output` |
| Output has the same JSON structure and close values | `uipath-json-similarity` | `--expected-output` |
| Output means the same as the expected output (LLM judge) | `uipath-llm-judge-output-semantic-similarity` | `--expected-output` |
| The run followed the expected behavior (LLM judge) | `uipath-llm-judge-trajectory-similarity` | `--expected-behavior` |

Configs that work on a live tenant. Copy one and change `name`, `targetOutputKey`, `model` or `prompt`. Replace `<MODEL_ID>` with a model the tenant has; the model in the agent's `agent.json` is a safe default:

```jsonc
// uipath-exact-match: compare one output field, ignoring case (caseSensitive defaults to false; true makes it case-sensitive)
{"name":"Category match","targetOutputKey":"category","caseSensitive":false}

// uipath-json-similarity: the whole output
{"name":"Output JSON similarity","targetOutputKey":"*"}

// uipath-llm-judge-output-semantic-similarity
{"name":"Semantic similarity","targetOutputKey":"*","model":"<MODEL_ID>",
 "prompt":"As an expert evaluator, analyze the semantic similarity of these JSON contents to determine a score from 0-100.\n----\nExpectedOutput:\n{{ExpectedOutput}}\n----\nActualOutput:\n{{ActualOutput}}\n"}

// uipath-llm-judge-trajectory-similarity (no targetOutputKey: it reads the run, not one output)
{"name":"Trajectory","model":"<MODEL_ID>",
 "prompt":"Evaluate the agent execution trajectory against the expected behavior.\n\nExpected Agent Behavior: {{ExpectedAgentBehavior}}\nAgent Run History: {{AgentRunHistory}}\n\nScore from 0-100 how well the agent followed the expected behavior."}
```

Rules for the config:

- **Put `name` inside the config JSON** as well as in `--name`. Older eval workers fail without it.
- **Use an explicit model ID.** Only `evaluator import` resolves `same-as-agent`; `create` stores the config as given, and a runtime eval has no `agent.json` to read the model from.
- `targetOutputKey` is `*` for the whole output, or one top-level output field name. With a field name, each data point's `--expected-output` must contain that field; otherwise the run reports the evaluator as "Not applicable" and records no score.
- Keep the placeholders the prompt needs: `{{ExpectedOutput}}` and `{{ActualOutput}}` for output judges, `{{ExpectedAgentBehavior}}` and `{{AgentRunHistory}}` for trajectory.

## Step 3 — Use the evaluators

```bash
uip eval evaluator list --process-key <process-key> --output json        # confirm they are there
uip eval eval-set create --process-key <process-key> --workload-id <agent-id> \
  --folder-key <folder-key> --name "<set name>" \
  --evaluator-refs <ExternalId> <ExternalId> --output json
```

Then add data points and run: [runtime-eval-run.md](runtime-eval-run.md) § Typical Workflow.

## Anti-patterns

- **Don't re-create by hand an evaluator the project already has.** Import the file: you keep its prompt and model, and a later re-import updates it.
- **Don't hand the eval set `EvaluatorId`.** `--evaluator-refs` takes `ExternalId`.
- **Don't import into a process key from another tenant or folder** than the one you resolved in Step 1; evaluators are scoped to one process.
- **Don't delete and re-import to update an evaluator.** Re-import updates in place; a delete breaks every eval set that refers to it until it is imported again.
- **Don't fix a file the import rejected by dropping it from `--input` silently.** Tell the user which evaluator was left out and why.

## Troubleshooting

| Error | Cause | Fix |
|-------|-------|-----|
| `Nothing was imported. <file>: "model" is required for type 5` | `"model"` is present but empty | Set `"model"` to a model ID or `"same-as-agent"` |
| `<file>: ... has no "model", so it was saved by an older version` | A file from an older storage version, or a hand-written file without the key | See the no-model row in the refused-files table above: upgrade in Studio Web, or add `"model": "same-as-agent"` to a hand-written file |
| `<file>: Regex (3) isn't supported for import yet` (or Contains, ContextPrecision, Faithfulness, CSVColumnExactMatch) | No runtime type for that legacy evaluator | Leave it out and tell the user, or use Step 2b |
| `<file>: the file is already in the new evaluator format` | A coded / new-format evaluator file | See the new-format row in the refused-files table above: run Step 2b once with its `evaluatorTypeId`, `evaluatorConfig` and `version`, then add the new `ExternalId` to `--evaluator-refs` alongside the existing refs |
| `Nothing was imported. <file>: "type" undefined is not a low-code evaluator type` | Neither a low-code nor a new-format file | Check the file is an evaluator |
| `Nothing was imported. <file>: "id" ... is also used by <file>` | Two files share an `id` | Give one a new UUID |
| `The agent does not have a model configured; cannot resolve 'same-as-agent'` | The deployed agent has no model setting | Put an explicit model ID in the file |
| `Import of <file> failed: ...` after some rows succeeded | The service refused one file | Fix it and run the same command again; the rest update in place |
| `typing.Any must be a subclass of BaseEvaluatorConfig` at run time | A created config without `name` | `uip eval evaluator update <id> --evaluator-config '<config with name>'` |
<!--skill-flavor:runtime-evaluators-body:end-->
