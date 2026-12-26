# Evaluate — evaluators, eval sets, simulations, runs

Manage evaluators, eval sets, data points, and simulations with `uip maestro flow eval`; defining an `inlineAgent(...)` node does not create them. Every `eval` command except `eval sets download` / `upload` takes `--path <project-dir>`, the directory containing `project.uiproj`.

<!--skill-flavor:eval-login:start-->
**Local `add` / `list` / `remove` edit project files and need no login.** Starting a run does — run `uip login` first, and it needs a matching solution in Studio Web.
<!--skill-flavor:eval-login:end-->

Probe the installed CLI once, then let it write the JSON formats and generated file references rather than hand-authoring them:

```bash
uip maestro flow eval --help --output json
```

## Evaluators — how an output is scored

```bash
uip maestro flow eval evaluator add response-quality \
  --type llm-judge-output \
  --model gpt-4.1-2025-04-14 \
  --description "Score the response against the expected result" \
  --target-key '*' \
  --path ./MySolution/MyFlow --output json

uip maestro flow eval evaluator list        --path ./MySolution/MyFlow --output json
uip maestro flow eval evaluator remove <id> --path ./MySolution/MyFlow --output json
```

`llm-judge-output` produces `evaluatorTypeId: "uipath-llm-judge-output-semantic-similarity"`; always pin its model. Prefer `exact-match`, `json-similarity`, or `contains` for deterministic values.

## Evals and eval sets

```bash
uip maestro flow eval set add "Smoke Tests" \
  --entry-point start \
  --path ./MySolution/MyFlow --output json

uip maestro flow eval add "basic case" \
  --set "Smoke Tests" \
  --inputs '{"request":"hello"}' \
  --expected '{"reply":"hello"}' \
  --path ./MySolution/MyFlow --output json

uip maestro flow eval list            --set "Smoke Tests" --path ./MySolution/MyFlow --output json
uip maestro flow eval remove <id>     --set "Smoke Tests" --path ./MySolution/MyFlow --output json
uip maestro flow eval set list        --path ./MySolution/MyFlow --output json
uip maestro flow eval set remove <id> --path ./MySolution/MyFlow --output json
```

Most resources are addressed through their set. `--set` is required on `eval list`, `eval remove`, all three `simulation` commands, and every `run` verb including `status` and `results`; omission fails before execution with `required option '--set <name>' not specified`. Only `set` and evaluator commands omit it.

For `--evaluators`, use the generated evaluator id or filename, not its display name. Omitting `--evaluators` on `eval set add` links all existing evaluators.

Data-point input keys must match declared flow inputs. Declare them with `.input({ … })` in source and compile before `eval add`; the command reads the compiled `.flow` and fails with `Input "<name>" is not declared as an input variable in the flow` when missing. Never edit inputs into the compiled `.flow`: the next `compile -o` rewrites it. The input ids are the keys of `.input({ … })` in `.flow-sdk/<Name>.flow.ts`. With no source (a brownfield `.flow`), read them from the compiled file:

```bash
node -e 'const f = JSON.parse(require("fs").readFileSync(process.argv[1], "utf8")); for (const v of f.variables.globals) if (v.direction === "in") console.log(v.id)' ./MySolution/MyFlow/MyFlow.flow
```

Build expected outputs from real records; invented keys match no record and score a fault instead of an answer.

## Simulations — stop an eval from really sending

A simulation stands in for a component, keyed by component id: its source step id, or the tool name for an inline agent's tool. It is scoped to one data point in one set; all three commands require `--set` and `--data-point`. `add` also requires `--strategy`: `Static` returns `--mock-value` verbatim, while `Llm` generates from `--simulation-instructions`. `add` also requires `--component-type` (`connector`, `agent`, `hitl`, or `Node`) unless `--parent <agent-id>` adds a child-tool simulation, which defaults to `Node`.

```bash
uip maestro flow eval simulation add <component-id> \
  --set "Smoke Tests" --data-point <id> \
  --strategy Static --component-type connector --mock-value '{"response":{"ok":true}}' \
  --path ./MySolution/MyFlow --output json

uip maestro flow eval simulation list \
  --set "Smoke Tests" --data-point <id> --path ./MySolution/MyFlow --output json
uip maestro flow eval simulation remove <component-id> \
  --set "Smoke Tests" --data-point <id> --path ./MySolution/MyFlow --output json
```

`--mock-value` is the component's raw `result`; its top-level keys are the ones the node's `outputs` read as `=result.<key>`; open the node and match them:

- Connector and inline-agent nodes read `=result.response`; pass `{"response": <value>}`.
- A `hitl` quick form maps `output` to `=result` and `status` to `=result.Action`; pass `{"Action":"<outcome name>", "<fieldId>": <value>}`. `Action` is the outcome's `name`, not its id.

`{"status":"Approve","output":{…}}` is wrong for a quick form: both `status` and `output` return null.

Before running a set more than once, simulate every side-effecting component. An unsimulated connector really sends once per eval, every run.

**A child simulation (`--parent <agent-id>`) with `--strategy Llm` needs the
child tool's declared output schema, read from the compiled agent.** Declare the
agent and its tools on `inlineAgent({ tools })` and compile; pass the compiled
node id as `--parent` (the step id with `-` turned into `_`: `agent-1` compiles
to `agent_1`) and the tool's `name` as the component id. Give each tool a
non-empty output schema: a `process`, `agent`, `api`, `flow` or `maestro` tool
with `returns`, or a connector tool. `httpRequest`, `clientside` and most
`builtin` tools carry none. `Parent agent "<id>"
not found in the flow.` means the id is wrong or the agent is not authored yet.
`The tool has no declared outputs` means the tool has no output schema (a
`mock()` never has one): change the tool and recompile. Never invent an
`inputs.source` id or hand-write `agent.json`. `--strategy Static` needs no
declared outputs.

## Running a set

```bash
uip maestro flow eval run start   --set "Smoke Tests" --path ./MySolution/MyFlow --output json
uip maestro flow eval run status  <eval-set-run-id> --set "Smoke Tests" --path ./MySolution/MyFlow --output json
uip maestro flow eval run results <eval-set-run-id> --set "Smoke Tests" --path ./MySolution/MyFlow --output json
uip maestro flow eval run list    --set "Smoke Tests" --path ./MySolution/MyFlow --output json
uip maestro flow eval run compare <eval-set-run-id> --compare-to <eval-set-run-id> \
  --set "Smoke Tests" --path ./MySolution/MyFlow --output json
```

`run start` returns `evalSetRunId` and does not block. Poll `run status` until settled, then read `run results`. `run compare` takes both ids—the subject and `--compare-to`—to show whether a prompt or guidance change helped.

## Never upload as part of an eval workflow

<!--skill-flavor:eval-no-upload:start-->
**Never run `uip solution upload` automatically here. Always ask first.**

`eval run start` needs the solution in Studio Web. If it cannot resolve one, it fails with `solution-id could not be resolved` or a variant; never treat that as permission to upload. `eval run start` itself re-uploads and overwrites the matching Studio Web solution unless `--solution-id` and `--project-id` are passed, so ask before it too. If Studio Web assigns another id, `eval run start` and `flow debug` repoint local `.uipx` `SolutionId` and report `Data.LocalSolutionIdUpdated` (`Path`, `From`, `To`); keep and commit that change, or the next upload creates a second solution.

`uip solution upload` writes to Studio Web, creating or **overwriting** the solution matching local `.uipx` `SolutionId`; it needs no flag and raises no prompt. It can push work in progress to where teammates and triggers pick it up, send partial local state from a `uip solution download` back over whatever else moved, or discard divergent remote state. The overwrite is restorable only through the browser and only if `--no-snapshot` was not passed; recovery is after the fact, by the user, and does not undo work in progress already pushed to teammates and triggers.

Ask and offer either upload now with the user's acknowledgement, or pass `--solution-id` and `--project-id` for an existing Studio Web solution and plumb them through to `eval run start`.
<!--skill-flavor:eval-no-upload:end-->

## Confirm what was written

After authoring, list the evaluator and eval set and read the generated JSON. Confirm the evaluator has the requested `evaluatorTypeId`, the set contains its generated file reference, and the entry point matches the flow.

## Annotating an Extract document node's test documents

For this request, never search for a similarly named IXP project or call `ixp labellings confirm`. A processor key identifies the node's resource, not an IXP project. If the Flow commands are unavailable, report the blocker instead of changing the target.

When the user asks to annotate, label, or confirm the values of an Extract document node's test documents, write the ground truth its evaluations score against with `eval sets download`, edit, then `eval sets upload`. These read and write the node's dataset in Studio Web, not project files, so they take no `--path`. If `uip maestro flow eval sets --help --output json` lists no `download`, the installed CLI predates them: tell the user to update `uip`, and stop.

```bash
uip maestro flow eval sets download --project-id <project-id> --solution-id <solution-id> \
  --node-id <node-id> --output-dir ./dataset --output json
```

<!--skill-flavor:eval-annotate-ids:start-->
Run `uip login` first. Take `<project-id>` and `<solution-id>` from the Studio Web designer URL, `.../designer/<project-id>?solutionId=<solution-id>`; ask for it when they are not in the request. They are Studio Web's ids, not the local `.uipx` `SolutionId`. `<node-id>` is the Extract document step's id in the `.flow`.
<!--skill-flavor:eval-annotate-ids:end-->

`--output-dir` must not exist or be empty. The folder holds:

| Path | What it is |
|---|---|
| `annotations/<documentId>.json` | `{output, attribution}`: edit `output`, the values the document should yield. A document not annotated yet starts from its last prediction. `attribution` maps each value's JSON pointer, table rows by index, to where it sits in the document. Never edit a box; only move an entry with its row or delete it. Upload keeps a stored box whose entry is unchanged, drops one whose entry you delete or whose value you change, and refuses a box that is new or moved to another value. Never delete every entry: an empty `attribution` is refused while stored boxes remain, and one refused document blocks the whole upload. A document never submitted in Studio Web's annotation editor stores no boxes, so its box edits are only warned about |
| `schema.json` | The node's schema; every `output` must follow it |
| `documents/<documentId>.<ext>` | The document itself |
| `digitization/<documentId>/` | `text.txt` and `dom.json` from its last extraction run, to read values from |
| `manifest.json` | What was downloaded; upload compares against it |

`Data.Warnings` names each document missing a digitization (no extraction run yet) or a document file. Read the values from the document and its digitization. Change values and table rows only: keep every key and the shape the file came with, and format each value as the document shows it. A table row may carry a `"$row"` key, which names the stored row it was downloaded from: keep it with that row's values when you edit, move or reorder the row, leave it off rows you add, and never copy it to another row. A table with a field named `$row` in `schema.json` gets no key: there `$row` is a value. Because `attribution` is keyed by row index, whenever a row's index changes (it moved, or rows were added or removed above it), move its entries to the new index, delete a removed row's entries unless they are the last ones (one left as downloaded past the table's new end is ignored), and add no entries for a row you add. With the key, one upload can add, remove or reorder rows and edit others; upload strips it before saving. If the dry run refuses a table with no keys because its rows and values both changed, upload the row changes and the value edits separately. Do not edit `manifest.json` or `schema.json`. Leave a document you did not check untouched; an unedited annotation uploads nothing. So a not-yet-annotated document whose predicted values are all correct shows `unchanged` in the dry run and stays unannotated: name those documents to the user as confirmed but not committed, never as annotated, and never alter a value to force a commit.

Always run `--dry-run` first, including after downloading a fresh folder to recover from a conflict; the previous folder's dry run does not cover the new edits. Read `Data.Documents`: one row per document, with `Action`, for a commit the `Changed` JSON pointers, and any `Warnings`, on a commit or an `unchanged` document (a box dropped because its value changed, or a box edit not stored on a document never submitted in the editor): tell the user about them. Then upload. That commits the edited documents as ground truth, the same as saving in the annotation editor. When the request was only to propose values, show the dry run and ask before uploading.

```bash
uip maestro flow eval sets upload --input ./dataset --dry-run --output json
uip maestro flow eval sets upload --input ./dataset --output json
```

Upload writes nothing when it is blocked or any document is refused or in conflict:

| `Action` / failure | Meaning | Do |
|---|---|---|
| `refused` | `Reason` names the pointer and why: `output` breaks `schema.json` or holds no values, or upload can't take an `attribution` entry or `$row` key | Apply the fix `Reason` names and dry-run again. If it names none, stop and tell the user |
| Blocked before any document row (`Data.Documents` absent) | `schema.json` was edited, or the node moved to another workflow or its dataset file was replaced in Studio Web | Download into a new folder and re-apply the edits |
| `conflict`, `Reason` says the ground truth changed | Someone saved it in Studio Web since the download | Download into a new folder. Its annotation now holds their saved values: check it against the document like any other and re-apply each fix it still lacks. Their save does not make it final |
| `conflict`, `Reason` says unsaved draft | Someone has an unsaved draft for it in Studio Web; a new download still conflicts | Stop and tell the user. Use `eval sets upload --force` only when the user says to overwrite that draft: see below |
| `The project is locked in Studio Web` | The project is open in a designer tab | See below |
| `Data.ManifestRefreshed: false` | Saved, but `manifest.json` was not updated | Do not upload from this folder again; download into a new one first |

<!--skill-flavor:eval-annotate-lock:start-->
A designer tab holds the project's lock; ask the user to close it, then upload again. Never take the lock over.

`eval sets upload --force` skips the draft and ground-truth checks for every edited document in the folder, so it can also overwrite a teammate's change to another document. Once the user approves overwriting a draft:

1. Download into a new folder, re-apply every edit except the approved documents', then dry-run and upload without forcing.
2. Download into another new folder and edit only the approved documents. Dry-run with `eval sets upload --dry-run --force`, check that `Data.Documents` commits only those, then upload:

   ```bash
   uip maestro flow eval sets upload --input ./dataset-force --dry-run --force --output json
   uip maestro flow eval sets upload --input ./dataset-force --force --output json
   ```
<!--skill-flavor:eval-annotate-lock:end-->

After a write, tell the user to reload the dataset in any open Studio Web tab before editing it there.

## Evidence boundary

A score is evidence about this flow's output on these inputs under these evaluators, not evidence that the flow is correct. An `llm-judge-output` score has model variance; one run moving a point or two is noise. Compare runs rather than reading one, and name the eval set and evaluator behind every reported number.
