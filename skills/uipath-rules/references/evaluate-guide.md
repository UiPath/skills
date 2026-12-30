# Business Rules Evaluate Guide

A rule's tests are evaluation sets of data points, each scored by exact match against the rule's decisions. `uip rules eval` writes them under `<PROJECT_DIR>/evals/rule/`, the folder Studio Web's Evaluate tab reads; the tab and the CLI open each other's sets. Every `uip rules eval` command refuses a project with more than one `.dmn` ([SKILL.md](../SKILL.md) Critical Rule 2).

## Critical Rules

1. **Exact match only.** `--type exact-match` is the only evaluator type; the CLI refuses every other one. When the user asks for an LLM judge, similarity, or contains scoring, say business rules are scored by exact match only, create an exact-match evaluator, and narrow what it compares with `--target-key`.
2. **Expect every output of every decision, each taken from what the reviewed design returns for those inputs.** `runs start` sends an output the data point leaves out as `null`, so an evaluator on `*` (the default) misses it; to check only part of the rule, narrow the evaluator with `--target-key` instead. Never copy a value from an existing data point without checking it against the design. Key it by decision, then output: `{"<DECISION_NAME>":{"<OUTPUT_NAME>":<VALUE>}}`, intermediate decisions included. `<DECISION_NAME>` is the `<decision>` element's `name` attribute, not its `label`. A decision with one unnamed output, or a literal expression, is keyed by the decision's name twice.
3. **Write eval files only through `uip rules eval`.** Never hand-edit `evals/rule/**` (the one exception: the initial bulk fill of the [Extraction Guide](extraction-guide.md)'s own cases (including the fuller tests it offers once the user accepts them, not other tests the user asked for); those points are not checked against the `.dmn` before the run). Each data point keeps a copy of its expected output per evaluator (`evaluationCriterias`); a hand edit to `expectedOutput` leaves those copies stale, and the run scores against them. The CLI also checks inputs and expected outputs against the `.dmn` before it saves.
<!--skill-flavor:run-approval:start-->
4. **Run `uip rules eval runs start` only after the user accepts the upload.** It uploads the solution and overwrites the Studio Web solution with no prompt; Studio Web edits made since the last upload are lost. A request to run the set is not that acceptance: ask, name the overwrite, and run only after the user agrees. A request that already accepts the upload counts, even when it says not to ask. When the user has not accepted it and no one can answer, stop after the local files and give the user the `runs start` command to run. For the [Extraction Guide](extraction-guide.md)'s own cases (including the fuller tests it offers once the user accepts them, not other tests the user asked for), `runs start` is covered as `debug` is. A run of a draft (`--draft-id`, step 4) uploads nothing and leaves the Studio Web solution as it is, so it needs no acceptance.
<!--skill-flavor:run-approval:end-->

## Workflow

`--path` takes the rules project directory (the one holding `project.uiproj`) or a solution folder holding exactly one rules project. It defaults to the current directory.

### 1. Evaluator

```bash
uip rules eval evaluators list --path <PROJECT_DIR> --output json
uip rules eval evaluators create '<EVALUATOR_NAME>' --type exact-match --path <PROJECT_DIR> --output json
uip rules eval evaluators delete <EVALUATOR_REF> --path <PROJECT_DIR> --output json
```

Reuse an existing exact-match evaluator when one fits. `--target-key` picks what the evaluator compares:

| `--target-key` | Compares |
|---|---|
| `'*'` (default; quote it, or omit the flag) | Every output of every decision; one the data point leaves out is compared as `null` |
| `<DECISION_NAME>` | One decision's outputs |
| `<DECISION_NAME>.<OUTPUT_NAME>` | One output |

### 2. Set

```bash
uip rules eval sets list --path <PROJECT_DIR> --output json
uip rules eval sets create '<SET_NAME>' --evaluators <EVALUATOR_REF> [<EVALUATOR_REF>...] --path <PROJECT_DIR> --output json
uip rules eval sets delete <SET_REF> --path <PROJECT_DIR> --output json
```

`--evaluators` takes evaluator ids or names, space-separated; without it, the set links every evaluator in the project. A name two evaluators share is refused: pass the id. A set's evaluators are fixed at creation; to change them, create a new set.

### 3. Data points

```bash
uip rules eval create '<DATA_POINT_NAME>' --set '<SET_NAME>' --inputs '<INPUTS_JSON>' --expected '<EXPECTED_JSON>' --path <PROJECT_DIR> --output json
uip rules eval list --set '<SET_NAME>' --path <PROJECT_DIR> --output json
uip rules eval delete <DATA_POINT_REF> --set '<SET_NAME>' --path <PROJECT_DIR> --output json
```

- When the request names no cases, add one data point per row of each decision's table, named after the row's Annotation, plus one per boundary the policy names (e.g. `579`, `580`, `700` for `< 580` and `[580..700)`). Each data point gives every input and expects every decision (Critical Rule 2).
- In a decision graph, choose inputs that reach a downstream row through its upstream decisions, take every other decision's expected output from the reviewed design for those same inputs, and skip a row no input can reach.
- Example, one decision `decision1` with output `riskBand`: `--inputs '{"creditScore":579,"income":50000}' --expected '{"decision1":{"riskBand":"High"}}'`.
- `--inputs` is keyed by input-argument name. Give each value the JSON type of its DMN type: `number` → number, `boolean` → `true`/`false`, `string`, `date`, `time`, `date and time` and durations → string.
- `--expected` is required and must give at least one output a non-null, non-empty value; exact match has nothing to compare otherwise.
- There is no update command. To change a data point, `delete` it and `create` it again.

After authoring, run `uip rules eval list` and compare every data point with the design.

### 4. Run

<!--skill-flavor:run-command:start-->
```bash
uip rules eval runs start --set '<SET_NAME>' --wait --path <PROJECT_DIR> --output json
```

To run the set without changing the Studio Web solution, upload the rule as a draft ([SKILL.md](../SKILL.md) step 5) and run it by id:

```bash
uip rules draft upload --file "<PROJECT_DIR>/<RULE>.dmn" --output json
uip rules eval runs start --set <SET_NAME> --draft-id <DRAFT_ID> --wait --path <PROJECT_DIR> --output json
```

`<DRAFT_ID>` is `Data.DraftId` from the upload. `runs start` then uploads nothing: the draft's stored model runs, while the set and each decision's outputs still come from `<PROJECT_DIR>`. So after every edit to the `.dmn`, upload it again with `--draft-id <DRAFT_ID>` before the next run; a run of a stale draft scores the old rule. Never pass `--draft-id` with `--solution-id` or `--project-id`. A draft's runs are not listed in Studio Web's Evaluate tab.
<!--skill-flavor:run-command:end-->

`--wait` polls until the run ends (default 600 seconds; `--timeout <SECONDS>`, at most 3600) and prints one envelope with `Code: RulesEvalRunCompleted` and each data point's result in `Data.Results`. The misses are what `runs results <RUN_ID> --only-failed` lists (step 5): a data point that errored or that any evaluator scored below full marks.

<!--skill-flavor:run-folder:start-->
Without a folder flag the rule is evaluated in the personal workspace, which needs a user login (`uip login`); pass `--folder-path` or `--folder-key` (never both) for another folder. A run of a draft takes the same folder default, and needs a user login whatever the folder: the evaluation service runs no draft for an external application. Without `--draft-id`, `runs start` needs the project inside its solution folder, as `uip rules init` creates it.
<!--skill-flavor:run-folder:end-->

### 5. Read results

```bash
uip rules eval runs results <RUN_ID> --only-failed --verbose --path <PROJECT_DIR> --output json
uip rules eval runs status <RUN_ID> --path <PROJECT_DIR> --output json
uip rules eval runs list --set '<SET_NAME>' --path <PROJECT_DIR> --output json
uip rules eval runs compare <RUN_ID> --compare-to <OTHER_RUN_ID> --path <PROJECT_DIR> --output json
```

`<RUN_ID>` is `Data.EvalSetRunId` from `runs start`, or a row's `EvalSetRunId` from `runs list`.
<!--skill-flavor:run-record:start-->
The read commands find the run from a record `runs start` keeps on this machine; elsewhere, pass `--project-id <PROJECT_ID>` (`Data.ProjectId` from `runs start`), or `--draft-id <DRAFT_ID>` for a run of a draft (`Data.DraftId`).
<!--skill-flavor:run-record:end-->

When the `--compare-to` run was started under another project (a re-imported solution), also pass `--compare-to-project-id <OTHER_PROJECT_ID>`.

A failing data point means a table or the expected output is wrong. Check the row the inputs should hit against the policy, fix the table (then `refresh` and `validate`) or recreate the data point, and run again. Stop after 3 rounds and show the user the tables and the failing data points.

## Failures

| Error | Fix |
|---|---|
| `Evaluator type "<TYPE>" is not available for` / `Unknown evaluator type "<TYPE>"` | Use `--type exact-match` (Critical Rule 1) |
| `Input "<NAME>" is not an input of the rule` | Key `--inputs` by the `.dmn`'s input names; the message lists them |
| `Input "<NAME>" must be of type <TYPE>` | Give the value the JSON type in step 3 |
| `"<NAME>" is not a decision of the rule` / `is not an output of decision` | Key `--expected` by decision `name`, then output; the message lists both |
| `The expected output gives no decision an output value` | Give at least one output a non-null, non-empty value |
| `evaluators delete`: `is the last exact-match evaluator of "<SET>"` | Keep the evaluator, or delete that set first (`sets delete`); a set's evaluators cannot be changed |
| `Evaluator name "<NAME>" matches 2 evaluators` | Pass the evaluator id |
| `holds 2 .dmn files` | Keep one `.dmn` per project ([SKILL.md](../SKILL.md) Critical Rule 2) |
| `runs start`: `has no data points` / `links no evaluators` / `expects nothing` | Fix the set locally; `runs start` refuses it before login or upload |
<!--skill-flavor:runs-start-upload-row:start-->
| `runs start`: `holds no .uipx`, `returned no project named`, `did not let the rules engine read the uploaded project`, or another upload or login error | `runs start` uploads as `rules debug` does: follow that error's row in the [Failure Modes Guide](failure-modes-guide.md) |
| `runs start --draft-id`: data points fail with `DRAFT_NOT_FOUND` | The draft expired after its 7 days, was deleted, or was uploaded by another login. Upload the `.dmn` again without `--draft-id` and run with the new `Data.DraftId` |
| `runs start`: `--draft-id cannot be used with --project-id or --solution-id` / `--draft-id "<ID>" is not a GUID` | Pass only `--draft-id`, with `Data.DraftId` from `uip rules draft upload` |
<!--skill-flavor:runs-start-upload-row:end-->
<!--skill-flavor:personal-workspace-row:start-->
| `runs start`: `permission_denied` on the personal workspace | Log in as a user with `uip login`, or pass `--folder-path` or `--folder-key` |
<!--skill-flavor:personal-workspace-row:end-->
| `runs start`: `Cannot find a personal robot configured` | The user has no personal robot on the tenant. For the [Extraction Guide](extraction-guide.md)'s own cases (including the fuller tests it offers once the user accepts them, not other tests the user asked for), run them with `debug` instead; otherwise tell the user |
| `runs start`: `Could not find your personal workspace` | Pass `--folder-path` or `--folder-key` for a folder the user can run in |
| `runs start --wait`: `Result: TimeoutError`, exit 4 | The run is still going; check it with the `runs status` command in `Instructions`, or wait longer with `--timeout` |
| `runs start --wait`: `Evaluation run finished with status "<STATUS>"` (`failed`, `workloadFailed`), `Result: Failure` | The rule did not run. Read each data point's error in `Data.Results`; run `uip rules refresh` so decision names match the `.dmn` |
<!--skill-flavor:no-run-record-row:start-->
| `No local record of eval run` / `No local run records for evaluation set` (`not_found`) | Pass `--project-id <PROJECT_ID>`, or `--draft-id <DRAFT_ID>` for a run of a draft |
<!--skill-flavor:no-run-record-row:end-->
| `Business Rules is not available on tenant` / `is a preview feature and is not enabled` | Stop and relay the CLI's instruction ([SKILL.md](../SKILL.md) Critical Rule 8) |
<!--skill-flavor:unknown-eval-command:start-->
| `error: unknown command 'eval'` | The installed CLI predates `uip rules eval`. Update it as the `unknown command 'rules'` row of the [Failure Modes Guide](failure-modes-guide.md) says, then retry |
<!--skill-flavor:unknown-eval-command:end-->
