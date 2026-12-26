# Agent

*Exact signatures, fields, and defaults: `agent()`.*

Start a coded or low-code agent and wait for its output. It may be published in Orchestrator or registered as a sibling project in this solution.

Signature: `agent({ key, name, folderPath?, location?, projectId?, inputs, inputSchema?, returns?, flavour? })`

`key` is required: it is the end of the node type `uipath.core.agent.<key>`, and `check` refuses a step without it (`AGENT_KEY_MISSING`, `AGENT_NO_KEY`).
This build does not read the key from a recorded process; find it as [Orchestrator Processes](or-processes.md#getting-the-inputs-and-outputs) says (`registry search`, then `registry prepare uipath.core.agent.<key>`), and read the agent's argument names with `registry prepare --kind Process`.

```ts
.step('count', agent({
  key: '<AGENT_RELEASE_KEY>', name: 'CountLetters', folderPath: 'Shared',
  inputs: { inputString: input('inputString') },
  returns: { count: 'integer' },
  flavour: 'coded'
}))
```

See [Orchestrator Processes](or-processes.md) and use the `Agent` process type to locate an agent process and determine its contract.

## At a glance

`agent()` references a published or in-solution sibling agent; it does not create one. For a task-created sibling, scaffold and register it before calling it. Verify resource identity and answer quality live. `.onError(...)` is supported.

## General

- *flavour* is either "coded" or "lowcode"; it affects presentation only, not the runtime contract. `uip or processes get` returns no equivalent field.
- `.onError(...)` is supported on agent steps.

## Reuse a published agent, or create one in the solution

Two shapes; the request decides which. When the request names an agent that may already exist, look for it first:

```bash
uip maestro flow registry search "uipath.core.agent" --output json
uip maestro flow registry get "uipath.core.agent.<key>" --output json
```

Registry reads are cached for 30 minutes. If the agent is missing or redeployed with a new schema, run `uip maestro flow registry pull --force` once, then search again.

To learn a published agent's argument names and return shape, run
`uip maestro registry prepare --kind Process --name <AgentName> --folder-path <FOLDER_PATH>`;
see [Orchestrator Processes](or-processes.md#getting-the-inputs-and-outputs).
`uip maestro registry` (the SDK's prepare) and `uip maestro flow registry` (node
manifests, above) are two command groups; both exist.
If `prepare` prints `not recorded` for a side, read it from `registry get`
instead: `inputDefinition.properties` and `outputDefinition`.

When asked to CREATE a coded agent in this solution, scaffold it as a sibling project; do not substitute an inline low-code agent. Creating one the tenant already publishes is duplication, and binding a pre-existing one when the request said to build it is a different task, so read the request; do not guess from what the registry happens to hold.

**Never invent `key` or `projectId`.** Tooling mints both; read them back. If no source below yields one, stop on that field rather than provide a plausible GUID: `check` accepts a well-formed key that resolves to nothing on the tenant, so a fabricated key fails at run time, not author time.

## Task-created in-solution coded agent

<!--skill-flavor:agent-scaffold:start-->
1. Scaffold the solution and Flow project.
2. Scaffold and implement the coded agent as a sibling directory.
3. Register the sibling with `uip solution projects add`.
4. Read both identifiers back, then author the Flow with `agent({ location: 'in-solution', ... })`.
5. Compile into the nested Flow project, validate, refresh resources, and debug the Flow ([ask first](operate.md#debug--a-real-end-to-end-run)).

```bash
uip solution init '<SolutionName>' --output json
( cd '<SolutionName>' && uip maestro flow init '<FlowName>' --output json )

mkdir -p '<SolutionName>/<AgentProject>'
( cd '<SolutionName>/<AgentProject>' \
  && uv venv --python 3.13 \
  && uv pip install <framework-package> \
  && uip codedagent setup --force --output json \
  && uip codedagent new '<AgentName>' )
```

**Install the framework package BEFORE `new`.** `new` defaults to `--type auto` and selects the template from the active venv; without an installed framework it scaffolds a coded FUNCTION.

Verify the scaffold before continuing: `<framework>.json` beside `main.py` (`langgraph.json` for `uipath-langchain`) indicates the agent template. `uipath.json` with a `functions` map and no `<framework>.json` is the function fallback; install the package, delete the generated files, and re-run `new`.

Scaffold from INSIDE the agent directory, with its framework venv already present. From the solution root (the directory containing `.uipx`), `uip codedagent new <AgentName>` creates `<AgentName>/`; elsewhere it scaffolds in place.

Implement the project, then run these commands from that directory:

```bash
uv sync
uip codedagent init
uip codedagent review . --output json
```

Run `uv sync` before `init`: `uip codedagent init` imports the entry-point graph and fails when declared dependencies are absent; a failed `init` leaves `uipath.json` scaffolded without its entry-point map.

**`uip codedagent run` is not part of this path.** It executes the graph and requires `UIPATH_ACCESS_TOKEN` plus access to the LLM gateway. If either is absent, `run` fails at the platform client; the import and virtualenv errors it emits on the way there are environmental, not project defects; do not chase them. `uip codedagent review` is the offline check and does not run the model.

Register the sibling, refresh, and read both identifiers back:

```bash
( cd '<SolutionName>' && \
  uip solution projects add '<AgentProject>' '<SolutionName>.uipx' --output json )
uip solution resources refresh --solution-folder '<SolutionName>' --output json
uip maestro flow registry list --local --output json
```

Run `registry list --local` from the Flow project directory; it is the authoritative source for the minted key. The generated resource file carries the same pair:

- `resource.key` → `key`
- `resource.projectKey` → `projectId`

Find that file; do not assume its path. `uip solution projects add` reads the project type from the manifest. A `uipath.json` without `ProjectType` falls back to `Function` when it has a `functions` map, including an empty scaffolded map, so the resource may be under `process/function/<AgentProject>.json` rather than `process/agent/`. Glob for it instead of hard-coding either:

```bash
ls '<SolutionName>'/resources/solution_folder/process/*/'<AgentProject>.json'
```

`uip solution projects list --output json` reports the type resolved from the manifest. `Type: Function` on a coded agent is this fallback, not a wiring error; re-adding the project or hand-editing `uipath.json` will not change it. Read the identifiers and wire the Flow instead.
<!--skill-flavor:agent-scaffold:end-->

```ts
.step('analyze', agent({
  key: localResourceKey,
  name: '<AgentProject>', location: 'in-solution',
  projectId: localProjectKey,
  inputs: { sentence: input('sentence') },
  returns: { result: 'integer' }, flavour: 'coded',
}))
```

An in-solution agent has no `folderPath`: its generated binding uses the bare local resource key and its definition carries the sibling project id.

## In-solution rules

- An in-solution agent is written with `key` and `projectId` as above, and no `folderPath`: the in-solution binding's folder is empty, filled in at deploy.
  `rpaWorkflow`, `apiWorkflow`, `publishedFunction` and `agenticProcess` refuse a `folderPath` beside `location: 'in-solution'` (`RPA_LOCAL_HAS_FOLDER`, `APIWF_LOCAL_HAS_FOLDER`, `FUNCTION_LOCAL_HAS_FOLDER`, `AGENTIC_LOCAL_HAS_FOLDER`); `agent()` does not, so leave it off yourself.
- `project: '<ProjectName>'` (naming the sibling by its project instead of copying the two ids) is not built in this preview: `check` answers that a project of the solution needs the host's reading of the solution.
  Read the two ids from the resource file as above.
  `project` beside `location: 'published'` is refused (`IN_SOLUTION_PROJECT_PUBLISHED`).
- A decompiled in-solution step (folder `''`) comes back as `location: 'in-solution'`: keep it that way when editing, and never add a `folderPath`.
- Which of the five builders fits the sibling is the sibling's own type, not something `check` tells you: a coded agent can land under `process/function/` ([published-function.md](published-function.md#in-the-same-solution)), and a wrong builder compiles and dispatches the wrong service type.

To type an argument differently from its value (for example an object filled from an expression), add `inputSchema`; keep one a decompiled step carries.
See [Orchestrator Processes](or-processes.md#argument-types-inputschema).

## Evidence boundary

A green live run proves only that a real job received inputs and returned the declared shape, not that the model answer is correct. Preserve the job identity, input/output witnesses, and a scenario-specific semantic assertion; offline seeds should also rule out a hard-coded answer.
