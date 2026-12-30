# Runtime Eval Commands

Manage and run runtime evaluations for published agents. All commands are scoped by `--process-key` (process key GUID) and hit the agents runtime API.

## Command Structure

```
uip eval
├── execute-and-evaluate             Submit a runtime eval run (eval-set or inline mode)
├── run list                         List eval set runs for a process
├── run get <eval-set-run-id>           Get details of a specific run
├── run results <eval-set-run-id>       View per-item results
├── evaluator list/get/create/update/delete Manage evaluators
<!--skill-flavor:runtime-evaluator-import-tree:start-->
├── evaluator import                 Import low-code evaluator files into the process
<!--skill-flavor:runtime-evaluator-import-tree:end-->
├── eval-set list/get/create/update/delete  Manage eval sets (dataset containers)
├── evaluation list/get/create/update/delete Manage data points within eval sets
├── simulatable-components list      List tools/components available for simulation
└── schedule create/list/get/update/pause/resume/delete
                                     Manage scheduled recurring eval runs
```

---

## Workload ID

Evaluators and eval sets are stored under a workload ID as well as a process key.

| Deployed process | Workload ID | Pass `--workload-id` |
|------------------|-------------|----------------------|
| Agent | Agent ID: `Data.ProjectKey` of the command below | Yes |
| Flow or BPMN process | Process key | No, it is the default |

```bash
uip or processes get <process-key> --all-fields --output json
```

1. **Keep an eval set and its evaluators on one workload ID.** Scheduled runs load only evaluators stored under the set's workload ID. The Evaluations tab stores an agent's under the agent ID, so a set stored under the process key cannot use them on a schedule.
2. **Process already has evaluators or eval sets:** reuse the `WorkloadId` in the output of [evaluator list](#evaluator-list) or [eval-set list](#eval-set-list), even when it is the process key. If both IDs appear, use the one of the eval set you are extending.
3. If the command's `--help` does not say `--workload-id` defaults to the process key, the `uip` is older and requires it. Pass the process key for a Flow or BPMN process. It also does not print `WorkloadId` for evaluators and eval sets: update `uip` before adding to an agent that already has evals.
4. **`ProjectKey` empty or all zeros, and the agent has no evals yet:** stop and ask the user for the agent ID. Do not omit `--workload-id`: the command succeeds and stores the evals under the process key.
5. The workload ID cannot be changed later. To use another one, follow [Move evals to another workload ID](#move-evals-to-another-workload-id).

### Move evals to another workload ID

Nothing is copied: create everything again, in this order. Do not run or schedule the new set before step 4 is done.

1. **Collect what the CLI does not print.** Get these from the agent project files, Studio Web, or the user. Never guess them, scores change:
   - Evaluator config (prompt, model, target key).
   - Per-evaluator criteria of each data point.
   - Simulations stored on the eval set itself. Ask the user to check the old set in Studio Web.
2. Create the evaluators. `evaluator create` gives each a new `ExternalId`.
3. Create the eval set with the new `ExternalId`s in `--evaluator-refs`.
4. Create every data point in the new set. Key `--evaluation-criterias` by the new `ExternalId`s. In `--simulations`, pass the data point's own entries plus the old set's entries; for the same `componentId`, keep the data point's. Without the set's entries, those components run for real.
5. Move the schedule. `schedule update --eval-set-id` cannot point it at a set under another workload ID.
   1. Run `schedule get` on the old one. Note cron, status, and, when printed, name and end time. Pause it, so both do not run.
   2. Create the new one with the same cron, plus `--name` and `--end-date` if `schedule create --help` shows them. Without an end date it stops after one month: tell the user.
   3. Pause the new one if the old one was paused; a new schedule starts active.
   4. Delete the old one after the user confirms.

---

## execute-and-evaluate

Submit a runtime eval run for a published agent. Two modes:

### Eval-set mode (recommended)

Pass `--eval-set-id` alone — the CLI fetches evaluations (including simulations) and evaluators from the eval set automatically.

```bash
uip eval execute-and-evaluate \
  --process-key <guid> \
  --eval-set-id <guid> \
  [--batch-size <n>] \
  [--folder-key <folder-guid>] \
  [--tenant '<tenant-name>'] \
  --output json
```

| Flag | Required | Description |
|------|----------|-------------|
| `--process-key` | Yes | Process key (GUID). Use `uip or processes list` to find keys. |
| `--eval-set-id` | Yes | Eval set ID. Fetches evaluations and evaluators automatically. |
| `--batch-size` | No | Override eval set's batch size (default: eval set's value, or `5`) |
| `--folder-key` | No | Override eval set's folder key |
| `--tenant` | No | UiPath tenant name |

### Inline mode

Pass `--items` and `--evaluators` directly for full control. For an agent, pass `--workload-id`.

```bash
uip eval execute-and-evaluate \
  --process-key <guid> \
  --workload-id <guid> \
  --items <json> \
  --evaluators <json> \
  [--eval-set-id <guid>] \
  [--batch-size <n>] \
  [--folder-key <folder-guid>] \
  [--tenant '<tenant-name>'] \
  --output json
```

| Flag | Required | Description |
|------|----------|-------------|
| `--process-key` | Yes | Process key (GUID). |
| `--workload-id` | Agents | Workload ID (GUID). Agent: its agent ID. Flow or BPMN process: omit. See [Workload ID](#workload-id). |
| `--items` | Yes (inline) | JSON array of eval items. See [Evaluations](#evaluation-data-points). |
| `--evaluators` | Yes (inline) | JSON array of evaluator configs. See [Evaluators](#evaluators). |
| `--eval-set-id` | No | Eval set ID; defaults to zero GUID in inline mode |
| `--batch-size` | No | Max concurrent evaluation pipelines (default: `5`) |
| `--folder-key` | No | Folder key GUID; defaults to personal workspace |
| `--tenant` | No | UiPath tenant name |

### Example (eval-set mode)

```bash
uip eval execute-and-evaluate \
  --process-key "9e4b2f17-7c3a-4d81-b592-3f6e8a1d5c09" \
  --eval-set-id "f3a7d219-8b4c-4e62-a951-7d3f6e2c8b04" \
  --output json
```

### Example (inline mode)

```bash
uip eval execute-and-evaluate \
  --process-key "9e4b2f17-7c3a-4d81-b592-3f6e8a1d5c09" \
  --workload-id "a1b2c3d4-0000-0000-0000-000000000001" \
  --items '[{"id":"i1","name":"Test","inputs":{"input":"hello"},"expectedOutput":{},"expectedBehavior":""}]' \
  --evaluators '[{"id":"ev-1","version":"1.0","evaluatorTypeId":"uipath-llm-judge-output-semantic-similarity","evaluatorConfig":{"name":"Semantic","prompt":"Score 0-100...","model":"anthropic.claude-sonnet-4-6","targetOutputKey":"*"}}]' \
  --output json
```

### Output

```json
{
  "Result": "Success",
  "Code": "EvalRunSubmitted",
  "Data": {
    "ProcessKey": "9e4b2f17-7c3a-4d81-b592-3f6e8a1d5c09",
    "Folder": "a1b2c3d4-folder-key",
    "EvalSetId": "f3a7d219-8b4c-4e62-a951-7d3f6e2c8b04",
    "EvalSetRunId": "a1b2c3d4-0000-0000-0000-000000000101"
  }
}
```

---

## Simulatable Components

List what a run can simulate: an agent's tools, escalations, and context indexes, or the connector, agent, and human steps of a Flow or BPMN process (BPMN: also the processes it starts).

### simulatable-components list

```bash
uip eval simulatable-components list \
  --process-key <guid> \
  [--process-type <type>] \
  [--process-version <version>] \
  [--tenant '<tenant>'] \
  --output json
```

| Flag | Required | Description |
|------|----------|-------------|
| `--process-key` | Yes | Process key (GUID) |
| `--process-type` | Flow, BPMN | Type of the deployed process. See [Process type](#process-type). |
| `--process-version` | No | Semantic version; defaults to latest deployed version |
| `--tenant` | No | UiPath tenant name |

Output code: `SimulatableComponentList`. Each component has: Id, Name, Description, ComponentType (agent: `tool`, `escalation`, `context`, with MCP tools as `tool` and SubType `Mcp`; Flow or BPMN: `connector`, `agent`, `hitl`; BPMN also `process`), SubType, IsEnabled, OutputSchema (when available).

Use component IDs from this command when configuring `--simulations` on evaluations.

### Process type

Pass the `ProcessType` that `uip or processes list` shows for the process. Same flag on `evaluation create` and `evaluation update`, which use it to look up `outputSchema`.

| Deployed process | `--process-type` |
|------------------|------------------|
| Agent | Omit (default `Agent`) |
| Flow | `Flow` or `FlowAutomate` |
| BPMN process | `ProcessOrchestration` |

> **A step without a simulation runs for real: it sends emails and writes data.** Before every run of a Flow or BPMN process:
>
> 1. **Check `--process-type`.** A missing or wrong value can give an empty list, an incomplete list, or an error. An empty list does not mean there is nothing to simulate.
> 2. **Compare the list with the steps of the process.** It leaves out other steps that act on real systems, such as HTTP requests, queue items, and Data Fabric writes. For Flow it also leaves out RPA processes and API workflows. Tell the user which steps will run for real and get a confirmation.
> 3. **Before scheduling, check that the service simulates scheduled runs.** On an older Agents service, scheduled Flow and BPMN runs ignore simulations, even when a manual run is simulated. Test on a process where every step is safe to run for real, because the unsimulated ones do run: simulate one step, schedule the set, check that the first result shows the mock value, then delete the test schedule so it does not repeat. If there is no such process, do not schedule: stop and tell the user.
>
> If the `--help` of this command does not show `--process-type`, the `uip` is older and does not list Flow or BPMN steps. Update `uip` first. If no update is available, stop and tell the user which steps would run for real.

---

## Evaluators

CRUD for evaluators scoped by process key.

### evaluator list

```bash
uip eval evaluator list --process-key <guid> [--limit <n>] [--offset <n>] [--tenant '<tenant>'] --output json
```

Output code: `EvaluatorList`. Fields: EvaluatorId, ExternalId, WorkloadId, Name, Description, EvaluatorTypeId, Version, CreatedAt. Includes `Pagination` field.

> **Important**: Use the `ExternalId` (not `EvaluatorId`) when linking evaluators to eval sets via `--evaluator-refs`.

### evaluator get

```bash
uip eval evaluator get <evaluator-id> --process-key <guid> [--tenant '<tenant>'] --output json
```

Output code: `EvaluatorDetails`.

### evaluator create

```bash
uip eval evaluator create \
  --process-key <guid> \
  --workload-id <guid> \
  --folder-key <guid> \
  --name '<name>' \
  --description '<text>' \
  --evaluator-type-id <id> \
  --evaluator-config <json> \
  [--version <version>] \
  [--tenant '<tenant>'] \
  --output json
```

| Flag | Required | Description |
|------|----------|-------------|
| `--process-key` | Yes | Process key (GUID) |
| `--workload-id` | Agents | Workload ID (GUID). Agent: its agent ID. Flow or BPMN process: omit. See [Workload ID](#workload-id). |
| `--folder-key` | Yes | Folder key (GUID) |
| `--name` | Yes | Evaluator name |
| `--description` | Yes | Evaluator description |
| `--evaluator-type-id` | Yes | Type ID (e.g. `uipath-exact-match`, `uipath-llm-judge-output-semantic-similarity`, `uipath-llm-judge-trajectory-similarity`) |
| `--evaluator-config` | Yes | Evaluator config as JSON object. **Must include `name` field inside the JSON.** |
| `--version` | No | Version string (default: `1.0`) |

Output code: `EvaluatorCreated`.

> **Important**: The `--evaluator-config` JSON must include a `name` field. Without it, the Python eval worker fails with `typing.Any must be a subclass of BaseEvaluatorConfig`.

<!--skill-flavor:runtime-evaluator-import-ref:start-->
### evaluator import

Import design-time low-code evaluator files (`evals/evaluators/*.json` of an agent project) into the deployed process. Prefer this to re-creating an evaluator the project already has. Needs a `uip` with the eval tool that has this verb (`uip eval evaluator import --help` answers); on an older CLI, use `evaluator create`. Step-by-step, with the type mapping and failure handling: [runtime-evaluators-guide.md](runtime-evaluators-guide.md).

```bash
uip eval evaluator import \
  --process-key <guid> \
  --workload-id <guid> \
  --folder-key <guid> \
  --input <file-or-directory...> \
  [--tenant '<tenant>'] \
  --output json
```

| Flag | Required | Description |
|------|----------|-------------|
| `--process-key` | Yes | Process key (GUID) |
| `--workload-id` | Agents | Workload ID (GUID). Agent: its agent ID. Flow or BPMN process: omit. See [Workload ID](#workload-id). |
| `--folder-key` | Yes | Folder key (GUID) of the process's folder |
| `--input` | Yes | Evaluator JSON files, or directories whose `*.json` files are all imported |

Output code: `EvaluatorsImported`, one row per file with `EvaluatorId`, `ExternalId` (`lowcode-evaluator-<file id>`), `Name`, `EvaluatorTypeId`, `Version`, `Source`. Every file is checked before any is written (`ValidationError`, exit 3, on a bad file). Re-importing a file with the same `--workload-id` updates its evaluator in place; another workload ID creates a second evaluator. `"model": "same-as-agent"` resolves to the deployed agent's model.
<!--skill-flavor:runtime-evaluator-import-ref:end-->

### evaluator update

```bash
uip eval evaluator update <evaluator-id> \
  --process-key <guid> \
  [--name '<name>'] \
  [--description '<text>'] \
  [--evaluator-type-id <id>] \
  [--evaluator-config <json>] \
  [--version <version>] \
  [--tenant '<tenant>'] \
  --output json
```

At least one optional field must be provided. The command fetches the current state, merges your changes, and PUTs the full object back (the backend has no PATCH endpoint).

Output code: `EvaluatorUpdated`.

### evaluator delete

```bash
uip eval evaluator delete <evaluator-id> --process-key <guid> --yes [--tenant '<tenant>'] --output json
```

`--yes` is required: the delete is irreversible, and without it the command fails with `confirmation_required`. Confirm the target with the user before passing it.

Output code: `EvaluatorDeleted`.

---

## Eval Sets

CRUD for eval sets (dataset containers) scoped by process key.

### eval-set list

```bash
uip eval eval-set list --process-key <guid> [--limit <n>] [--offset <n>] [--tenant '<tenant>'] --output json
```

Output code: `EvalSetList`. Fields: EvalSetId, Name, WorkloadId, Description, Version, BatchSize, EvaluatorRefs, CreatedAt. Includes `Pagination` field.

### eval-set get

```bash
uip eval eval-set get <eval-set-id> --process-key <guid> [--tenant '<tenant>'] --output json
```

Output code: `EvalSetDetails`.

### eval-set create

```bash
uip eval eval-set create \
  --process-key <guid> \
  --workload-id <guid> \
  --folder-key <guid> \
  --name '<name>' \
  [--description '<text>'] \
  [--batch-size <n>] \
  [--timeout-minutes <n>] \
  [--evaluator-refs <refs...>] \
  [--tenant '<tenant>'] \
  --output json
```

| Flag | Required | Description |
|------|----------|-------------|
| `--process-key` | Yes | Process key (GUID) |
| `--workload-id` | Agents | Workload ID (GUID). Agent: its agent ID. Flow or BPMN process: omit. See [Workload ID](#workload-id). |
| `--folder-key` | Yes | Folder key (GUID) |
| `--name` | Yes | Eval set name |
| `--description` | No | Description |
| `--batch-size` | No | Max concurrent evaluations |
| `--timeout-minutes` | No | Timeout per evaluation |
| `--evaluator-refs` | No | Evaluator ExternalIds to link (space-separated) |

Output code: `EvalSetCreated`.

### eval-set update

```bash
uip eval eval-set update <eval-set-id> \
  --process-key <guid> \
  [--name '<name>'] \
  [--description '<text>'] \
  [--batch-size <n>] \
  [--timeout-minutes <n>] \
  [--evaluator-refs <refs...>] \
  [--tenant '<tenant>'] \
  --output json
```

At least one optional field must be provided. Fetches current state, merges changes, PUTs the full object.

Output code: `EvalSetUpdated`.

### eval-set delete

```bash
uip eval eval-set delete <eval-set-id> --process-key <guid> --yes [--tenant '<tenant>'] --output json
```

`--yes` is required: the delete is irreversible, and without it the command fails with `confirmation_required`. Confirm the target with the user before passing it.

Output code: `EvalSetDeleted`.

---

## Evaluation (Data Points)

CRUD for evaluations (test cases / data points) within eval sets.

### evaluation list

```bash
uip eval evaluation list \
  --process-key <guid> \
  --eval-set-id <guid> \
  [--limit <n>] \
  [--offset <n>] \
  [--tenant '<tenant>'] \
  --output json
```

Output code: `EvaluationList`. Fields: EvaluationId, EvalSetId, Name, Inputs, ExpectedOutput, ExpectedBehavior, Simulations (when present), CreatedAt. Includes `Pagination` field.

### evaluation get

```bash
uip eval evaluation get <evaluation-id> \
  --process-key <guid> \
  --eval-set-id <guid> \
  [--tenant '<tenant>'] \
  --output json
```

Output code: `EvaluationDetails`.

### evaluation create

```bash
uip eval evaluation create \
  --process-key <guid> \
  --eval-set-id <guid> \
  --folder-key <guid> \
  --name '<name>' \
  --inputs <json> \
  [--expected-output <json>] \
  [--expected-behavior '<text>'] \
  [--evaluation-criterias <json>] \
  [--simulations <json>] \
  [--process-type <type>] \
  [--tenant '<tenant>'] \
  --output json
```

| Flag | Required | Description |
|------|----------|-------------|
| `--process-key` | Yes | Process key (GUID) |
| `--eval-set-id` | Yes | Eval set ID (GUID) |
| `--folder-key` | Yes | Folder key (GUID) |
| `--name` | Yes | Data point name |
| `--inputs` | Yes | Input values as JSON |
| `--expected-output` | No | Expected output as JSON (for output evaluators) |
| `--expected-behavior` | No | Expected agent behavior (for trajectory evaluators) |
| `--evaluation-criterias` | No | Per-evaluator criteria overrides as JSON, keyed by each evaluator's `ExternalId` (not `EvaluatorId`) |
| `--simulations` | No | JSON array of simulations. See [Simulations](#simulations). |
| `--process-type` | Flow, BPMN | Type of the deployed process. See [Process type](#process-type). |

> Older `uip` does not match `ExternalId` keys in a manual run, so the overrides are ignored. Update `uip` first. Scheduled runs always use `ExternalId`.

Output code: `EvaluationCreated`.

### evaluation update

```bash
uip eval evaluation update <evaluation-id> \
  --process-key <guid> \
  --eval-set-id <guid> \
  [--name '<name>'] \
  [--inputs <json>] \
  [--expected-output <json>] \
  [--expected-behavior '<text>'] \
  [--evaluation-criterias <json>] \
  [--simulations <json>] \
  [--process-type <type>] \
  [--tenant '<tenant>'] \
  --output json
```

At least one optional field must be provided. Fetches current state, merges changes, PUTs the full object.

Output code: `EvaluationUpdated`.

### evaluation delete

```bash
uip eval evaluation delete <evaluation-id> \
  --process-key <guid> \
  --eval-set-id <guid> \
  --yes \
  [--tenant '<tenant>'] \
  --output json
```

`--yes` is required: the delete is irreversible, and without it the command fails with `confirmation_required`. Confirm the target with the user before passing it.

Output code: `EvaluationDeleted`.

---

## Simulations

Simulations control how the agent's tools behave during evaluation. Instead of calling real external services, the tool's response is simulated.

### Simulation strategies

| Strategy | Value | What it does |
|----------|-------|--------------|
| **Llm** | `0` (default) | LLM generates tool response based on instruction and output schema |
| **Mockito** | `1` | Rule-based behavior matching (uses `behaviors` field) |
| **Static** | `2` | Returns a fixed value (uses `mockValue` field) |

### Adding simulations to evaluations

Pass `--simulations` on `evaluation create` or `evaluation update`. Each simulation needs `componentId` and `componentType` (from `simulatable-components list`). For a Flow or BPMN process, also pass [`--process-type`](#process-type):

```bash
# LLM simulation — outputSchema auto-resolved
uip eval evaluation create \
  --process-key "$PROCESS_KEY" --eval-set-id "$EVAL_SET_ID" --folder-key "$FOLDER_KEY" \
  --name "Sim test" --inputs '{"input":"hello"}' \
  --simulations '[{"componentId":"web-search","componentType":"tool","simulationInstruction":"Return search results"}]' \
  --output json

# Static simulation — fixed mock value
uip eval evaluation update <id> \
  --process-key "$PROCESS_KEY" --eval-set-id "$EVAL_SET_ID" \
  --simulations '[{"componentId":"order-lookup","componentType":"tool","simulationStrategy":2,"mockValue":{"status":"shipped"}}]' \
  --output json
```

For LLM strategy (default), `outputSchema` is auto-resolved from the simulatable components API at save time.

### Simulation fields

| Field | Required | Description |
|-------|----------|-------------|
| `componentId` | Yes | Component ID from `simulatable-components list` |
| `componentType` | Yes | `ComponentType` from `simulatable-components list` |
| `simulationStrategy` | No | `0` (Llm), `1` (Mockito), `2` (Static) |
| `simulationInstruction` | No | LLM instructions for generating response |
| `mockValue` | No | Fixed return value for Static strategy. Flow or BPMN step: replaces the whole result, so match the component's `OutputSchema`; a connector's answer goes under `response`, e.g. `{"response":{"ok":true}}`. Another shape gives null outputs or fails the job. |
| `outputSchema` | No | Auto-resolved for LLM; pass manually to override |
| `behaviors` | No | Rule-based behaviors for Mockito strategy |
| `childSimulations` | No | Nested simulations for child components |

Eval-set mode `execute-and-evaluate` passes stored simulations through automatically:

- Each evaluation's own simulations.
- The eval set's own simulations, on every evaluation. For the same `componentId`, the evaluation's entry wins.

> **Older `uip` ignores the eval set's own simulations and runs those components for real, with no warning.** A mocked tool can then send real emails or write real data. Update `uip` before the run, or put the simulation on each evaluation.
>
> `evaluation update --simulations` replaces the whole list. Read the current one with `evaluation get` first, and pass old and new entries together, with camelCase keys as in the table above.

If it fails with `The eval set has a stored simulation that cannot run`, nothing was submitted. Fix the set's simulations in Studio Web, or update `uip`.

---

## Run Results

Query eval run results by process key.

### run list

```bash
uip eval run list --process-key <guid> [--limit <n>] [--offset <n>] [--tenant '<tenant>'] --output json
```

Output code: `EvalSetRunList`. Fields: EvalSetRunId, EvalSetId, Status, Score, EvalsExecuted, Duration, CreatedAt. Includes `Pagination` field.

### run get

```bash
uip eval run get <eval-set-run-id> --process-key <guid> [--tenant '<tenant>'] --output json
```

Output code: `EvalSetRunDetails`.

### run results

```bash
uip eval run results <eval-set-run-id> --process-key <guid> [--tenant '<tenant>'] --output json
```

Output code: `EvalRunResults`. Fields: EvalRunId, DataPoint, Status, Result, CreatedAt.

---

## Schedules

CRUD for scheduled recurring eval runs.

### schedule create

```bash
uip eval schedule create \
  --process-key <guid> \
  --eval-set-id <guid> \
  --cron <expression> \
  [--workload-id <guid>] \
  [--folder-key <guid>] \
  [--tenant '<tenant>'] \
  --output json
```

`--process-key`, `--eval-set-id`, and `--cron` are required. `--workload-id` and `--folder-key` are auto-resolved from the eval set when omitted. Leave both out: each must equal the eval set's own value, and any other value fails with `Eval set … not found`.

Output code: `EvalScheduleCreated`. Fields: ScheduleId, WorkloadId, ProcessKey, FolderKey, EvalSetId, CronExpression, Status, CreatedAt.

### schedule list / get / update / pause / resume / delete

```bash
uip eval schedule list --process-key <guid> --output json
uip eval schedule get <schedule-id> --process-key <guid> --output json
uip eval schedule update <schedule-id> --process-key <guid> [--eval-set-id <guid>] [--cron <expr>] --output json
uip eval schedule pause <schedule-id> --process-key <guid> --output json
uip eval schedule resume <schedule-id> --process-key <guid> --output json
uip eval schedule delete <schedule-id> --process-key <guid> --yes --output json
```

Output codes: `EvalScheduleList`, `EvalScheduleDetails`, `EvalScheduleUpdated`, `EvalSchedulePaused`, `EvalScheduleResumed`, `EvalScheduleDeleted`.

Update requires at least one of `--eval-set-id` or `--cron`. Folder key is immutable after creation. Delete needs `--yes` (irreversible; confirm with the user first).

---

## Typical Workflow — eval-set mode (recommended)

Create evaluators, eval sets, and data points via CRUD, then run from the eval set.
<!--skill-flavor:runtime-evaluator-import-workflow:start-->
If the agent project already has evaluators in `evals/evaluators/`, replace step 2 with [`uip eval evaluator import`](#evaluator-import) and use the `ExternalId`s it returns in step 3.
<!--skill-flavor:runtime-evaluator-import-workflow:end-->

```bash
# 1. List what can be simulated (Flow or BPMN process: add --process-type)
uip eval simulatable-components list --process-key "$PROCESS_KEY" --output json

# 2. Create an evaluator (name inside evaluatorConfig is required)
uip eval evaluator create \
  --process-key "$PROCESS_KEY" --workload-id "$WORKLOAD_ID" --folder-key "$FOLDER_KEY" \
  --name "LLM Judge Evaluator" --description "Semantic similarity scorer" \
  --evaluator-type-id uipath-llm-judge-output-semantic-similarity \
  --evaluator-config '{"name":"LLM Judge Evaluator","targetOutputKey":"*","prompt":"As an expert evaluator, analyze the semantic similarity of these JSON contents to determine a score from 0-100.\n----\nExpectedOutput:\n{{ExpectedOutput}}\n----\nActualOutput:\n{{ActualOutput}}\n","temperature":0,"maxTokens":8192,"model":"anthropic.claude-sonnet-4-6","defaultEvaluationCriteria":{"expectedOutput":{}}}' \
  --output json

# 3. Create an eval set linking the evaluator (use ExternalId from step 2)
uip eval eval-set create \
  --process-key "$PROCESS_KEY" --workload-id "$WORKLOAD_ID" --folder-key "$FOLDER_KEY" \
  --name "Smoke Tests" --evaluator-refs "$EVALUATOR_EXTERNAL_ID" \
  --output json

# 4. Add data points (with optional simulations)
uip eval evaluation create \
  --process-key "$PROCESS_KEY" --eval-set-id "$EVAL_SET_ID" --folder-key "$FOLDER_KEY" \
  --name "Greeting test" --inputs '{"input":"hello"}' \
  --expected-output '{"content":"Hi there!"}' \
  --simulations '[{"componentId":"escalate_escalation_1","componentType":"escalation","simulationInstruction":"Approve with a positive comment"}]' \
  --output json

# 5. Run — CLI fetches evaluations + evaluators from the eval set automatically
uip eval execute-and-evaluate \
  --process-key "$PROCESS_KEY" --eval-set-id "$EVAL_SET_ID" --output json

# 6. Check results
uip eval run list --process-key "$PROCESS_KEY" --output json
uip eval run results "$EVAL_SET_RUN_ID" --process-key "$PROCESS_KEY" --output json

# 7. Schedule recurring runs
uip eval schedule create \
  --process-key "$PROCESS_KEY" --eval-set-id "$EVAL_SET_ID" \
  --cron "0 9 * * *" --output json
```

## Troubleshooting

| Error | Cause | Fix |
|-------|-------|-----|
| `401 Unauthorized` | Auth expired | Run `uip login` |
| `424 Failed to check folder permission in AuthZ` | Session expired or wrong folder | Re-login with `uip login --authority <url>` |
| `Authentication failed` | No active session | Run `uip login` first |
| `Process not found` | Invalid process key | Verify with `uip or processes list` |
| `personal workspace not found` | No personal workspace | Pass `--folder-key` explicitly |
| `typing.Any must be a subclass of BaseEvaluatorConfig` | Evaluator config missing `name` | Update evaluator: add `"name"` inside `--evaluator-config` JSON |
| `WorkloadId must not be equal to zero GUID` | Zero or missing workload ID | See [Workload ID](#workload-id) |
| `The eval set has no evaluations (data points)` | Empty eval set | Add evaluations with `uip eval evaluation create` |
| `--items is not a valid JSON array` | Malformed JSON | Check JSON syntax; must be array of objects |
| `--simulations is not a valid JSON array` | Malformed simulations JSON | Each object needs `componentId` and `componentType` |
| `--evaluator-config is not valid JSON` | Malformed JSON | Pass a valid JSON object |
| `Evaluator ... not found` | Wrong ID in `--evaluator-refs` | Use the evaluator's `ExternalId`, not `EvaluatorId` |

## Anti-patterns

- **Don't pass `evaluatorConfig: {}` (empty) in `--evaluators`.** LLM-based evaluators need `name`, `prompt`, `model`, and `targetOutputKey` in the config. An empty config will fail at runtime.
- **Don't forget `name` inside `--evaluator-config`.** The Python eval worker requires it. Without it you get `typing.Any must be a subclass of BaseEvaluatorConfig`.
- **Don't pass `"model": "same-as-agent"` in inline evaluator configs.** Runtime evals have no access to `agent.json` to resolve this. Use an explicit model ID like `anthropic.claude-sonnet-4-6`.
- **Don't forget `--folder-key` on create commands when not using the personal workspace.** The default personal workspace fallback only works for `execute-and-evaluate` inline mode. CRUD commands require `--folder-key` explicitly.
- **Don't reuse evaluator IDs across different processes.** Evaluators are scoped to a process key. Using IDs from one process in another will fail.
- **Use `--evaluator-refs` with ExternalId, not EvaluatorId.** The eval set links evaluators by their `ExternalId` field.
