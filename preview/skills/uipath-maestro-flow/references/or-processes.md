# Orchestrator Processes

Orchestrator has several process types:

- Agent - see [Agent](agent.md)
- Api - see [API Workflow](api-workflow.md)
- CaseManagement
- Flow
- Function
- Process
- ProcessOrchestration - see [Agentic Process](agentic-process.md)
- TestAutomationProcess
- WebApp

## Finding a process

List the available processes with the process type using either of the following commands, depending on if you know the folder:

```shell
uip or processes list --all-folders --process-type !!ProcessType!! --limit 200 --output json
uip or processes list --folder-path '<folder>' --process-type !!ProcessType!! --limit 200 --output json
```

Replace `!!ProcessType!!` with the process type, e.g. `Agent` or `ProcessOrchestration`.

The `list` command is paginated.
If the output field *Pagination.HasMore* flag is true, there are more results available.
Use `--offset` to move to the next set of results.

The resulting list will have *Name*, *ProcessKey*, and sometimes *Description* fields that may help identify the process you need.
Note that there is a flag *IsLatestVersion* in case there are multiple published versions with the same process key.
The *Key* field (GUID) is the unique id for the process.

## Getting the inputs and outputs

A step that starts a published process needs its `key` (the release key: the end of the node type, `uipath.core.<type>.<key>`), its `name`, and its `folderPath`.
`check` and `compile` refuse a step with no `key` (`RPA_NO_KEY`, `APIWF_NO_KEY`, `FUNCTION_NO_KEY`, `AGENTIC_NO_KEY`, `AGENT_NO_KEY`).
This build does not read the key from a recorded process: give it.

1. Find the node type and take the key from its end:

```shell
uip maestro flow registry search '<process name>' --output json
```

The row whose `NodeType` starts with the process type's prefix (`uipath.core.api-workflow.`, `uipath.core.rpa-workflow.`, `uipath.core.function.`, `uipath.core.agentic-process.`, `uipath.core.agent.`) and whose `DisplayName` is the name is the process; when several rows have the name, take the one whose folder path matches.
Never invent a key: a well-formed key that resolves to nothing on the tenant compiles and fails at run time.

2. Put the node's definition in the lock, so `check` can judge `inputs` against it:

```shell
uip maestro registry prepare uipath.core.<type>.<key>
```

On a host that cannot ask the tenant, save `uip maestro flow registry get <node type> --output json` to a file and run `uip maestro registry prepare <node type> --definition <file>`.
Without the entry, `check` warns `NODE_TYPE_NO_DEFINITION` and judges nothing about the step's inputs.

3. Read the process's argument names and types (the tenant facts and the loop around them are in [registry-loop.md](registry-loop.md)):

```shell
uip maestro registry prepare --kind Process --name '<process name>' --folder-path '<FOLDER_PATH>'
```

It records the process in the resolution ledger (`.flow-sdk/registry/resolved.json`) and prints the process type, its inputs and its outputs:

```text
registry-prepare: type ProcessOrchestration
registry-prepare: inputs productId: integer
registry-prepare: outputs status: boolean
```

Write `inputs` with those names, and `returns` for each output field you read: `out('<step>', '<field>')`.
`--folder-key <FOLDER_KEY>` names the folder by key instead of by path.
The ledger row is data of the tenant: do not copy it into a source or a skill.

Orchestrator often leaves a process's contract blank (common for API workflows and some RPA processes).
`prepare` then prints `not recorded` for that side.
Keep your `inputs`, and declare `returns` for the fields you read; `registry get <node type>` shows what the platform synthesizes (`inputDefinition`, `outputDefinition`).

With the definition in the lock, `check` reports `NODE_INPUT_INVALID` for an input whose value breaks the definition's input schema, for example a number where the schema wants a string:

```text
error [NODE_INPUT_INVALID] lookupCount: Node lookupCount: inputs.name breaks the input schema of its definition: it wants a value of type string, and has 5.
```

Fix the value, or the name of the input, and run `check` again.
An input the schema does not list is not refused when the schema is open: confirm the names against what `prepare --kind Process` printed.

### Argument types (`inputSchema`)

Compile declares each passed input with a type taken from its value: a number, boolean, array or object literal by its shape, and anything else (an expression, `input()`, `out()`) as `string`.
When the process types an argument differently (an object filled from an expression, or an argument the step does not pass), write the argument JSON Schema as `inputSchema` on the step.
It is a claim that `check` compares with the definition; a decompiled step carries `inputSchema` when its saved definition holds more than compile would infer, and you keep it.
An `inputSchema` that is not a plain object is refused (`PROCESS_INPUT_SCHEMA_INVALID`, `AGENT_INPUT_SCHEMA_INVALID`).

```ts
inputs: { payload: input('request') },
inputSchema: { type: 'object', properties: { payload: { type: 'object' } } },
```

## Notes

Sometimes you need to search across multiple process types.
For example, the **ProcessOrchestration**, **CaseManagement**, and **Flow** process types could all be considered "Agentic Processes".
The `--process-type` filter does not accept multiple entries.
When performing a `list` command, the default fields returned do not include *ProcessType* so you will need either to use the `--all-fields` option or run multiple `list` commands with each process type.
