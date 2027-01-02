# UiPath Coded Agents — Quickstart

For initial project scaffolding, follow [lifecycle/setup.md](lifecycle/setup.md) — it covers preflight, framework selection, starting points, and the workflow.

## Project State Detection (run once, before step 1)

Inspect the working directory and its ancestors. Compute the variables below — every later step branches on them. Re-running the flow is safe: each step is gated on these signals and skips itself when its work is already done.

| Variable | How to detect | Used by |
|---|---|---|
| `project_state` | `local-workspace` if any ancestor contains `.sw-path-marker` or `.local/folder.lock` (Studio Web–specific markers — `*.uipx` alone does NOT qualify). Else `existing-coded` if cwd has `pyproject.toml` with `uipath` dep + a `<framework>.json`. Else `greenfield`. | Steps 1, 2, 3, 8, 9 |
| `framework` | Read from existing `<framework>.json` (`langgraph.json` / `llama_index.json` / `openai_agents.json` / `uipath.json` with `functions`). `none` if absent. | Step 1 |
| `has_venv` | `.venv/` exists in cwd | Step 2 |
| `has_entry_points` | `entry-points.json` exists | Steps 2, 6 |
| `has_bindings` | `bindings.json` exists | Step 4 |
| `has_smoke_set` | `evaluations/eval-sets/smoke-test.json` exists | Step 7 |
| `has_evaluators` | any `evaluations/evaluators/*.json` exists | Step 7 |
| `has_project_id` | `.env` contains `UIPATH_PROJECT_ID=<guid>` | Step 8 |

When `project_state == local-workspace`, also read [lifecycle/local-workspace.md](lifecycle/local-workspace.md) for files-owned-by-Studio-Web and anti-patterns. The lifecycle itself is the One-Prompt Flow below — Local Workspace differs at step 8 (auto-sync replaces options A and B; the user is asked only C or Skip) and at step 9 (deploy options remain available, but Studio Web's publish-from-UI button is the most common path).

**State signals are recomputed implicitly by reading the filesystem at the step that consumes them.** Steps that mutate state (Setup creates `.venv`; Build/Run can rerun `init` and update `entry-points.json`; Evaluate creates `evaluations/`; Delivery may write `UIPATH_PROJECT_ID` to `.env`) update the underlying files; later steps read fresh values, not the initial table. Treat the table above as a snapshot at flow start, not a frozen contract.

## CLI Conventions

| Command family | Accepts `--output json` |
|---|---|
| `uip login`, `uip login status`, `uip login tenant list`, `uip login tenant set`, `uip logout` | yes |
| `uip codedagent setup` | yes |
| `uip codedagent new`, `init`, `run`, `dev`, `eval`, `deploy`, `push`, `pull`, `invoke` | no (forwarded to the Python CLI) |

Use `uip codedagent <cmd>`, not `uv run uipath <cmd>`. The wrapper injects session credentials (`UIPATH_URL`, `UIPATH_ACCESS_TOKEN`, org/tenant identifiers) from your `uip login` session into the Python subprocess; `uv run uipath` skips that injection.

## Critical Rules

- **NEVER add a `[build-system]` section to `pyproject.toml`**. No `hatchling`, no `setuptools`, no build backend. UiPath agents do not use a build system. Only include `[project]`, `[dependency-groups]`, and `[tool.*]` sections.
- **Never remove `authors` from `[project]` in `pyproject.toml`.** When editing the scaffolded `pyproject.toml`, replace the placeholder author with a real value instead of deleting the line — packing rejects a project without `authors`.
- **Install the framework package before `uip codedagent new`.** The package installed in the active venv selects the agent template; with none installed, `new` fails with an error naming what to install. With several installed, pass `--agent-framework <FRAMEWORK_PACKAGE>`. After `new`, confirm `<framework>.json` exists — do not hand-write it; recovery is in [lifecycle/setup.md](lifecycle/setup.md) § Verify the Scaffold.
- **Always create a smoke evaluation set.** Every agent must include `evaluations/eval-sets/smoke-test.json` with 2-3 test cases covering the primary happy path (not exhaustive error-case coverage — the smoke set exists to catch regressions, not to fully validate behavior). Create it in the Evaluate step, not during Build.
- **Select a framework before writing any code.** If the prompt clearly implies a framework (e.g., mentions tools, RAG, multi-step orchestration, or a specific SDK), pick the best match. If the prompt is ambiguous, ask the user to choose from: LangGraph, LlamaIndex, or OpenAI Agents.
- **Never switch an existing project's framework.** When `framework != none` (a `<framework>.json` is already present), the framework is fixed: do not migrate to another framework, swap the `<framework>.json`, or change framework dependencies in `pyproject.toml`. Work within the existing framework's capabilities; if a request cannot be met within them, tell the user the limitation and let them decide.
- **Correct SDK import: `from uipath.platform import UiPath`** — not `from uipath import UiPath` (that path does not exist and will cause `ImportError`). Always instantiate `UiPath()` inside functions/nodes, never at module level.
- **Refresh the CLI's Python executable path after venv changes.** If `uip codedagent` reports that the UiPath CLI/Python executable is not recognized, or any error indicates a stale `uipathExePath`, activate the project venv and run `uip codedagent setup --force`. This rewrites the CLI configuration to point at the current `.venv` executable.
- **Auth check is one-shot.** Run `uip login status --output json` once, at step 5. If the user supplied environment + organization + tenant or explicitly asked to connect to a specific tenant, have the user run the matching one-shot `uip login --organization '<ORG>' --tenant '<TENANT>' --output json` in their own terminal after the status check, even if another session is already logged in — it is a browser sign-in (see the interactive-sign-ins rule in [../authentication.md](../authentication.md)); if you run it yourself, first tell the user a browser window is about to open. Otherwise, the wrapper auto-refreshes tokens on subsequent cloud calls (no `uip login refresh` exists); re-auth only on a real `401`.
- **Use `uip codedagent run` from non-interactive shells.** `uip codedagent dev` auto-appends `--interactive`.
- **Runtime captures only the last node's delta as output.** `Annotated[list, operator.add]` reducers accumulate inside the graph but vanish from `--output-file` JSON and eval trajectories. Carry aggregate fields forward in each node's return (`{"items": [*state.get("items", []), x]}`) — see [frameworks/langgraph-integration.md](frameworks/langgraph-integration.md) § Runtime Output Quirk.
- **Verify the JSON, not the streamed display.** After `uip codedagent run --output-file out.json`, inspect `out.json` — the streamed view shows per-node deltas; the JSON is the runtime's actual final result. Mismatches expose the runtime quirk above.
- **Use `uip codedagent deploy` for packaging/publishing.** `uip codedagent pack` and `uip codedagent publish` are filtered by the wrapper.
- **NEVER run `uip login` without `--tenant`.** The interactive tenant picker does not work from Claude's Bash tool. Use the one-shot form `uip login --organization '<ORG>' --tenant '<TENANT>'`, adding `--authority` for a non-default host (see [../authentication.md](../authentication.md)).
- **Auth MUST be an interactive question only when needed and values are missing.** If the session check fails and the user did not provide all of environment / organization / tenant, your ENTIRE response must be a single direct question. Do NOT wrap it in bullet points, "Next Steps" headers, or status summaries. Just ask and stop:

  > What is your UiPath **environment** (cloud, or your custom host URL), **organization name**, and **tenant name**?
- **In a flow, coded agents are referenced via the `agent` plugin (uipath-maestro-flow skill)** — node type `uipath.core.agent.{key}`, `Orchestrator.StartAgentJob`. See [flow-integration.md](flow-integration.md) for the three patterns: in-solution sibling folder, Orchestrator-published, tool resource.

## Lifecycle Stages

Each stage has a reference file with detailed instructions. Read **only** the relevant reference when you reach that stage — do not preload.

| Stage | Reference | CLI Commands |
|-------|-----------|-------------|
| **Auth** | [../authentication.md](../authentication.md) | `uip login` |
| **Setup** | [lifecycle/setup.md](lifecycle/setup.md) | `uv venv --python 3.13`, `source .venv/bin/activate`, `uv pip install <framework-package>`, `uip codedagent setup --force`, `uip codedagent new <name>`, `uv add uipath-dev --dev`, `uv sync`, `uip codedagent init` |
| **Build** | [lifecycle/build.md](lifecycle/build.md) | Code agent logic with framework patterns |
| **Bindings** | [lifecycle/bindings-reference.md](lifecycle/bindings-reference.md) | Sync resource overrides in `bindings.json` |
| **Env vars** | [lifecycle/environment-variables.md](lifecycle/environment-variables.md) | Which store the cloud runtime reads (not `.env`); `%ASSETS/<ASSET_NAME>%` to pull a value from an Orchestrator asset |
| **Run** | [lifecycle/running-agents.md](lifecycle/running-agents.md) | `uip codedagent run` |
| **Evaluate** | [lifecycle/evaluate.md](lifecycle/evaluate.md) | `uip codedagent eval` |
| **Deploy** | [lifecycle/deployment.md](lifecycle/deployment.md) | `uip codedagent deploy`, `uip codedagent invoke` |
| **Sync** | [lifecycle/file-sync.md](lifecycle/file-sync.md) | `uip codedagent push`, `uip codedagent pull` |
| **Flow Integration** | [flow-integration.md](flow-integration.md) | Inline, published node, or tool resource in Flow |

## Build Scenarios

Two top-level build paths. Pick one before starting — the lifecycle and publish mechanism differ.

- **Scenario 1 — Standalone Coded Agent** — the agent is its own tenant resource, published via `uip codedagent deploy`. Use when the agent runs on its own, is called from multiple flows, or needs independent versioning.
- **Scenario 2 — In-Solution Coded Agent in a Flow** — the agent lives as a **sibling folder** to a flow project, registered into the solution (the `uipath-solution` skill). The flow references it as an in-solution `uipath.core.agent.<resourceKey>` node, where `<resourceKey>` is the local UUID minted when the agent is registered in the solution and discoverable via `uip maestro flow registry list --local`. Use when the agent is tightly coupled to one flow. Start with the solution and the flow, and scaffold the agent inside the solution — even when the request describes the agent first.

## Quick Start: Scenario 1 — Standalone Coded Agent

When the user asks to create and deploy an agent end-to-end, follow these steps in order. Skip stages that are already done.

**IMPORTANT: Do NOT stop between steps to ask "would you like me to continue?" or list next steps. Execute the entire flow automatically.** Pause only when (a) you hit an **architectural fork** — a step with multiple valid implementations (framework choice, HITL pattern, evaluator type, deploy target, conversational vs not, etc.) — or (b) you need data only the user has (credentials, project ID). At a fork, apply **infer-or-ask**: if the prompt or context names the choice, infer it and continue; otherwise output ONLY the choice question as your entire response, then STOP and wait. **Exception — infeasible named choice:** if the user named a framework that cannot meet a stated requirement, that fork is always an ask, never an inference — state the limitation, then STOP and let the user choose. Never silently substitute a different framework. For missing data, output ONLY the data request. After getting the answer, resume immediately. Forks for each step are documented in that step's referenced file — read the reference when you reach the step; do not guess.

Steps 8 and 9 are mandatory stops **for greenfield**: always ask the user, even if the user only said "build". They are **automatically resolved** for `local-workspace` (auto-sync) and for `existing-coded` with `has_project_id == true` (push) — see steps 8 and 9 for the branch logic.

1. **Framework** — **Skip if `framework != none`** (already chosen — verify the right `<framework>.json` is present and continue). Else select per the [Framework Selection](#framework-selection) section below.
2. **Setup** — Idempotent by `project_state` and `has_venv`:
   - `local-workspace` → Studio Web already scaffolded `pyproject.toml` / `<framework>.json` / `entry-points.json` / `bindings.json`. Run **only** the venv prep block when `has_venv == false`:

     ```bash
     uv venv --python 3.13
     source .venv/bin/activate                 # Windows: .venv\Scripts\activate
     uv sync
     uip codedagent setup --force
     ```

     If `has_venv == true`, just `source .venv/bin/activate` and continue. Do **not** run `uip codedagent new`. Re-run `init` only when schemas change — see step 6 for the full rule.
   - `existing-coded` → `source .venv/bin/activate`. If `has_venv == false`, run `uv venv --python 3.13 && source .venv/bin/activate && uv sync`. Then `uip codedagent setup --force` (idempotent — refreshes `uipathExePath`). Skip `uip codedagent new`. Run `uip codedagent init` only if `has_entry_points == false` or schemas changed.
   - `greenfield` → Full Workflow in [lifecycle/setup.md](lifecycle/setup.md). Infer the project name from the user's prompt or the current directory.

   **Do NOT authenticate yet** — auth happens after build (step 5).

   **Exception — Integration Service / SaaS-connector agents:** if the agent calls IS connector activities (`sdk.connections.invoke_activity`), you cannot author its `body_fields` / `ActivityMetadata` without `uip is resources describe` output, which is auth-gated. For these agents, do the step-5 auth one-shot **and** IS discovery (per [capabilities/integration-service.md](capabilities/integration-service.md) § Discovery) NOW, before Build, then resume at Build with the discovered metadata in hand. Non-IS agents keep the default order (auth after build).
3. **Build** — Implement agent logic using the selected framework's patterns. **For `local-workspace`: skip only the scaffold-cleanup sub-step below** — Studio Web supplied a clean shell, so the module-level-client checks aren't needed. Logic edits in `main.py` proceed normally. For `greenfield` / `existing-coded`, after scaffolding and before running `uip codedagent init`, inspect the generated code and clean up scaffold hazards:
   - No module-level `UiPathChat`, `UiPathAzureChatOpenAI`, `UiPath`, or other auth-dependent clients.
   - Instantiate LLM/SDK clients inside graph nodes/functions only.
   - Ensure importing `main.py` works without UiPath auth.

   See [lifecycle/build.md](lifecycle/build.md) § Additional Instructions for the detailed Build-stage rules. After implementing, re-run `uip codedagent init` to update schemas from the actual code.
4. **Bindings** — Sync `bindings.json` with the code using [lifecycle/bindings-reference.md](lifecycle/bindings-reference.md).
5. **Auth (one-shot)** — Run `uip login status --output json` once. If the user supplied environment + organization + tenant, have them run the matching one-shot login command from [../authentication.md](../authentication.md) in their own terminal, using both `--organization` and `--tenant` in the same `uip login` command (a browser sign-in — if you run it yourself, first tell the user a browser window is about to open). Do this even when `Status: Logged in`, because the existing session may be for a different tenant. If no credentials were supplied and `Status: Logged in`, trust the wrapper for the rest of the run (it auto-refreshes tokens). Otherwise ask for credentials — output ONLY this question as your entire response:

> What is your UiPath **environment** (cloud, or your custom host URL), **organization name**, and **tenant name**?

Then STOP and wait. On reply, hand the user the matching one-shot login from [../authentication.md](../authentication.md) to run in their own terminal (maps environment → `--authority`), then confirm with `uip login status --output json`. Never run `uip login` without `--tenant`.
6. **Run** — Re-run `uip codedagent init` first whenever any of these changed since the last init, **or** when `has_entry_points == false`:
   - `Input`/`Output`/`State` Pydantic models or TypedDicts — any field added, removed, renamed, or retyped counts (the class name being the same does not).
   - The entry function's signature (parameters or return type annotation).
   - `<framework>.json` (`langgraph.json` / `llama_index.json` / `openai_agents.json` / `uipath.json` `functions`).

   Skip init only when the edit is purely inside node bodies / helpers (logic, prompts, business rules) and leaves every schema and the entry signature byte-identical. After an `init`, re-run the bindings [entry-point step](lifecycle/bindings-reference.md#step-4-resolve-entrypoint-bindings) when `bindings.json` has entry-point fields. Then test locally with `uip codedagent run <ENTRYPOINT> '<input>'` (use the entrypoint name from `entry-points.json`, e.g., `main`).
7. **Evaluate** — Run `uip codedagent eval <ENTRYPOINT> evaluations/eval-sets/smoke-test.json --no-report`. Idempotent by `has_evaluators` / `has_smoke_set`: create the missing one(s) only — **never overwrite an existing evaluator config or smoke set**, the user may have tuned them.

   **Default the smoke evaluator to an output-based type, never a trajectory or tool-call evaluator** (those score 0.0 on single-step agents — use them only for multi-step / tool-using agents). Pick:

   - **Deterministic or structured output** (a fixed string, number, or JSON shape) → `uipath-exact-match`, `uipath-contains`, or `uipath-json-similarity`. No LLM, no tenant model needed, binary/continuous scoring. Prefer this whenever the task allows it.
   - **Natural-language output** (summaries, reports, free text) → `uipath-llm-judge-output-semantic-similarity` (`LLMJudgeOutputEvaluator`). Scores output semantics, works without tracing.

   **If `has_evaluators == false`**, create `evaluations/evaluators/llm-judge-output.json` (default for NL output; swap to a deterministic type above when the output is fixed/structured). For any `uipath-llm-judge-*` type, if the default `model` below is not available in the user's tenant, run `uip codedagent list-models` and substitute an available model name.

   ```json
   {
     "version": "1.0",
     "id": "LLMJudgeOutputEvaluator",
     "evaluatorTypeId": "uipath-llm-judge-output-semantic-similarity",
     "evaluatorConfig": {
       "name": "LLMJudgeOutputEvaluator",
       "model": "gpt-4o-mini-2024-07-18",
       "defaultEvaluationCriteria": {
         "expectedOutput": {"<output_field>": "A correct, on-topic response for the given input."}
       }
     }
   }
   ```

   **If `has_smoke_set == false`**, create `evaluations/eval-sets/smoke-test.json` with 2-3 test cases based on the agent's input/output schema (version is string `"1.0"`, top-level `id`/`name` required, test cases in `evaluations` array). Key each case's criteria on the evaluator `id` you created above, and shape `expectedOutput` to match the agent's actual output field(s):
   ```json
   {
     "version": "1.0",
     "id": "smoke-test",
     "name": "Smoke Test",
     "evaluatorRefs": ["LLMJudgeOutputEvaluator"],
     "evaluations": [
       {
         "id": "test-1",
         "name": "Basic test",
         "inputs": {"<input_field>": "value"},
         "evaluationCriterias": {
           "LLMJudgeOutputEvaluator": {
             "expectedOutput": {"<output_field>": "A correct, on-topic response for this input."}
           }
         }
       }
     ]
   }
   ```

   **Finally**, run `uip codedagent eval <ENTRYPOINT> evaluations/eval-sets/smoke-test.json --no-report` (use the entrypoint name from `entry-points.json`).
8. **Delivery target.** Single branch point. **Evaluate branches in order — Local Workspace projects also have `UIPATH_PROJECT_ID` set in `.env`, so the `local-workspace` check MUST come before the `has_project_id` check, or Local Workspace will incorrectly fall into the push branch:**

<!--skill-flavor:local-workspace-delivery:start-->
   - **(1) `project_state == local-workspace`** → Studio Web auto-syncs saves to the remote SW project, so options A and B (manual push / solution upload) are skipped — they would be redundant or break sync identity. The user may still want a local dev console. Stop and ask the user (single choice, "Delivery"):
<!--skill-flavor:local-workspace-delivery:end-->

     **Question:** *Studio Web is auto-syncing this workspace. Do you want a local dev console too?*

     | # | Label (≤5 words) | Description |
     |---|---|---|
     | C | Local dev web server | I start `uip codedagent dev` (default `http://localhost:8080`) so you can interact with the agent in the browser. Studio Web continues to auto-sync. |
     | — | Skip — continue to deploy | No console; proceed to step 9. |

     On reply:
     - **C** → run `uip codedagent dev` in the background; surface the URL. Prereq: `uipath-dev` (added during scaffold). **STOP — do NOT proceed to step 9.** Local dev is a terminal choice.
     - **Skip** → continue to step 9.

     Do **not** run `uip codedagent push` for this branch (that's recovery only — see [lifecycle/local-workspace.md](lifecycle/local-workspace.md) § Studio-Web-Auto-Sync). Do **not** present options A or B.
   - **(2) `has_project_id == true` (cloud workspace, project ID already set)** → Run `uip codedagent push` to upload local edits, then continue to step 9. No fork question — the delivery choice was made in a prior session.
   - **(3) Else (greenfield / cloud workspace not yet wired)** → Stop and ask the user (single choice, "Delivery").

     **Question:** *How do you want to use the agent next?*

     | # | Label (≤5 words) | Description |
     |---|---|---|
     | A | Studio Web — you set it up | You open Studio Web, create a Coded Agent project inside a solution, paste the project ID. I'll write `UIPATH_PROJECT_ID` to `.env` and run `uip codedagent push`. |
<!--skill-flavor:delivery-option-b-row:start-->
     | B | Studio Web — I package & upload | I create a solution, import the agent, strip `.venv`, and run `uip solution upload`. No Studio Web setup needed from you. |
<!--skill-flavor:delivery-option-b-row:end-->
     | C | Local dev web server | I start `uip codedagent dev` (default `http://localhost:8080`) so you can interact with the agent in the browser. Nothing is published. |
     | — | Skip — I'm done | Stop here. The agent is built and evaluated. |

     On reply:
     - **A** → wait for the project ID, write `UIPATH_PROJECT_ID=<id>` to `.env`, then run `uip codedagent push`.
<!--skill-flavor:delivery-option-b:start-->
     - **B** → run the local-solution flow. Create the solution `"<SOLUTION_NAME>"` for an agent project with the `uipath-solution` skill from the parent directory of the agent: it lands at `<cwd>/<SOLUTION_NAME>/` (sibling, not ancestor). `uip solution upload` archives verbatim and does NOT honor `packOptions.directoriesExcluded` — strip `.venv` from the imported copy or upload fails with `code 20001: solution archive is corrupt`. From the parent directory of the agent:

       ```bash
       # create the solution "<SOLUTION_NAME>" for an agent project with the uipath-solution skill, then:
       cd "<SOLUTION_NAME>"
       # import the agent project "../<AGENT_PROJECT_DIR>" with the uipath-solution skill, then:
       rm -rf "<AGENT_PROJECT_DIR>/.venv" "<AGENT_PROJECT_DIR>/__pycache__" \
              "<AGENT_PROJECT_DIR>/__uipath" "<AGENT_PROJECT_DIR>/eval-results.json"
       uip solution upload . --output json
       ```
<!--skill-flavor:delivery-option-b:end-->
     - **C** → run `uip codedagent dev` in the background; surface the URL (default `http://localhost:8080`). Prereq: `uipath-dev` (added during scaffold). **STOP — do NOT proceed to step 9.** Local dev is a terminal choice.
     - **Skip** → continue to step 9.

<!--skill-flavor:deploy-reachability:start-->
9. **Deploy.** Reachable from any `project_state` after option **Skip** at step 8 (greenfield or local-workspace), after the auto-push in branch (2), or after options **A** / **B** in greenfield. After option **C** at step 8, the run ends — do not ask. Stop and ask the user (single choice, "Deploy target").
<!--skill-flavor:deploy-reachability:end-->

   If `bindings.json` has an `EventTrigger`, `uip codedagent deploy` creates no trigger: ask only whether to deploy, then deploy through a solution per [lifecycle/bindings-reference.md](lifecycle/bindings-reference.md#event-trigger-integration-service) § Event Trigger.

   **Question:** *Do you want to deploy the agent? If yes, which target?*

   | # | Label (≤5 words) | Description |
   |---|---|---|
   | A | Personal workspace | Run `uip codedagent deploy --my-workspace`. |
   | B | Tenant feed | Run `uip codedagent deploy --tenant`. |
   | C | Specific folder | Ask for the folder name, then run `uip codedagent deploy --folder '<FOLDER_NAME>'`. On `Folder '<name>' not found`, follow [lifecycle/deployment.md](lifecycle/deployment.md#folder-without-its-own-feed) § Folder without its own feed. |
   | — | Skip deployment | Stop here. |

   On reply, run `uip codedagent deploy <target-flag>`. If re-deploying, bump the patch version in `pyproject.toml` first.

   > **For `project_state == local-workspace`:** the user can still choose A/B/C to publish a package via `uip codedagent deploy` — that targets package feeds (personal workspace / tenant / folder) **outside** the Studio Web project lifecycle. It is a separate distribution path from Studio Web's own publish-from-UI button, which remains available in the SW browser. Skip deployment is the most common answer here, since Studio Web's publish UI typically covers the user's intent.

10. **Continue to flow wiring if the prompt asked for it.** If the original request also describes wiring the agent into a Maestro Flow (phrases like *"use that agent in a flow"*, *"build a flow that calls it"*, *"hand off to maestro flow"*, *"wire the agent in as a node"*), deploy is not the final step. Do the hand-off **with a tool call, not narration** — invoke the `Skill` tool with `skill: uipath-maestro-flow` directly; do NOT emit a text-only "now switching to the flow skill" message in place of the invocation.

    For a Published coded agent, the flow project lives in its OWN directory, NOT as a sibling of the coded agent. After loading the `uipath-maestro-flow` skill, author the flow per the `uipath-maestro-flow` skill's workflow. If the flow registry misses the just-deployed agent, run `uip maestro flow registry pull --force` and look again (registry reads are cached for 30 minutes). Done when the requested `.flow` file exists and `uip maestro flow validate` passes on it.

Read the relevant reference file at each step — do not guess.

## Quick Start: Scenario 2 — In-Solution Coded Agent in a Flow

<!--skill-flavor:scenario-two-ownership:start-->
Use when the coded agent is tightly coupled to one flow and lives as a sibling folder inside the same solution. The agent is wired to the flow via `--local` registry discovery — no separate Orchestrator deployment for the agent, no separate skill hand-off. **`uipath-agents` owns this scenario end-to-end** — solution scaffolding, flow scaffolding, agent build, registration, and flow wiring all happen here. Do not invoke `uipath-maestro-flow` as a separate skill; run the maestro-flow CLI commands directly from this workflow.
<!--skill-flavor:scenario-two-ownership:end-->

Execute the following in order, end-to-end, in one pass — do not pause for confirmation between steps.

<!--skill-flavor:flow-project-creation:start-->
1. **Scaffold the solution first — before the agent, even when the request describes the agent first.** From the working directory:

   Create the solution `"<SolutionName>"` for a Flow project with the `uipath-solution` skill.

   Do not build the agent in the working directory and bring it into the solution later: importing copies the folder and leaves the original outside the solution.

   It creates `<SolutionName>/<SolutionName>.uipx`. All subsequent project paths are relative to the solution root.

2. **Scaffold the flow project inside the solution** (the layout is always double-nested `<Solution>/<Flow>/<Flow>.flow`):

   ```bash
   cd "<SolutionName>"
   uip maestro flow init '<FlowName>' --output json
   ```

   This already registers the flow as a project in the `.uipx`. Right after it, still register the Flow project `<FlowName>` with the `uipath-solution` skill, so the solution skill can record it (on the CLI route this changes nothing). Whether it is already registered is that skill's call; an "already registered" or "already exists" answer means carry on.
<!--skill-flavor:flow-project-creation:end-->

<!--skill-flavor:agent-scaffold-solution-root:start-->
3. **Scaffold the coded agent as a sibling folder.** From the solution root (still inside `<SolutionName>/`), create the agent folder first and run everything inside it — the venv and the framework package that selects the template must exist there before `new`. `uip codedagent new` scaffolds into the current directory; only when run from the solution root itself (the directory holding the `.uipx`) does it create `<AgentName>/`.
<!--skill-flavor:agent-scaffold-solution-root:end-->

   ```bash
   mkdir "<AgentName>"
   cd "<AgentName>"
   uv venv --python 3.13
   source .venv/bin/activate        # .venv\Scripts\activate on Windows
   uv pip install <framework-package>   # e.g. uipath-langchain for LangGraph
   uip codedagent setup --force
   uip codedagent new '<AgentName>'
   uv add uipath-dev --dev
   uv sync
   ```

   `uv add` requires the `pyproject.toml` that `codedagent new` generates — run it only after `new`, never at the solution root. Confirm `<framework>.json` exists before continuing (see [lifecycle/setup.md](lifecycle/setup.md) § Verify the Scaffold).

<!--skill-flavor:agent-scaffold-result-paths:start-->
   Result: `<SolutionName>/<AgentName>/` sibling to `<SolutionName>/<FlowName>/`.

   Agent already built outside the solution? Move its folder into the solution root (`mv "<AgentName>" "<SolutionName>/"`), then recreate its venv there: `rm -rf .venv && uv venv --python 3.13 && source .venv/bin/activate && uv sync && uip codedagent setup --force` (a moved `.venv` keeps its old absolute paths). Do not import it: that leaves a second copy outside the solution.
<!--skill-flavor:agent-scaffold-result-paths:end-->

4. **Implement the agent's `main.py`** with lazy LLM initialization (LLM clients inside graph nodes only — never at module top level), then regenerate entry-points / bindings (still inside `<AgentName>/`):

   ```bash
   uip codedagent init
   ```

   Refer to [frameworks/](frameworks/) for the chosen framework's patterns. Verify locally with `uip codedagent run <entrypoint> '<input>'`.

5. **Register the agent in the solution.** This step mints the `resource.key` UUID the flow node will reference:

   ```bash
<!--skill-flavor:agent-solution-registration:start-->
   cd ..
   # register the agent project <AgentName> with the uipath-solution skill
<!--skill-flavor:agent-solution-registration:end-->
   ```

   After registration, `resources/solution_folder/process/agent/<AgentName>.json` holds the `resource.key`. Read that file (or the `--output json` response) to capture the UUID — it is what the flow node's `type` (`uipath.core.agent.<resourceKey>`) and `model.bindings.resourceKey` will reference.

6. **Discover the agent's flow-side definition** (no `uip login` required for `--local`):

   ```bash
   cd "<FlowName>"
   uip maestro flow registry list --local --output json
   uip maestro flow registry get "uipath.core.agent.<resourceKey>" --local --output json
   ```

   The second command's `Data.Node` object is what gets pasted verbatim into the flow's top-level `definitions[]` array.

<!--skill-flavor:flow-sdk-coded-agent-gate:start-->
   **Builder-SDK Flow projects (`.flow.ts`) — the default:** replace step 7 with one `agent({ key, name, ... })` step in `<Name>.flow.ts` and a `compile` — see [agent.md](../../../uipath-maestro-flow/references/agent.md). Step 7's JSON edits apply to a JSON-authored `.flow`.

<!--skill-flavor:flow-sdk-coded-agent-gate:end-->
7. **Wire the agent node into the `.flow` file.** Edit `<FlowName>.flow` directly:
   - Add a `uipath.core.agent.<resourceKey>` node to `nodes[]` with one `inputs.<field>` entry per property in the agent's input schema (see step 6's `Data.Node.inputDefinition`) and `model.section: "In this solution"`.
   - For input field values, see [embedding-in-flows.md § Wiring the Agent's Inputs](embedding-in-flows.md#wiring-the-agents-inputs).
   - Add the definition from step 6 to `definitions[]`.
   - Add a top-level `bindings[]` entry for the agent (no duplicates per `(resourceKey, propertyAttribute)`).
   - Add edges from upstream nodes to the agent's input port and from its output port downstream.
   - To surface the agent's output as a flow-level result, declare an `out` global and map it on the End node with `"source": "=js:$vars.<agentNodeId>.output.<field>"` (outputs DO use `=js:`; only inputs do not).

   See [embedding-in-flows.md](embedding-in-flows.md) for the directory layout and [flow-integration.md § Pattern 1](flow-integration.md#pattern-1-in-solution-coded-agent) for the JSON shape.

8. **Validate and format:**

   ```bash
   uip maestro flow validate '<FlowName>.flow' --output json
   uip maestro flow format '<FlowName>.flow' --output json
   ```

   Resolve any validation errors before declaring the scenario complete. Done when both commands return success and the flow file contains the wired agent node.

## Framework Selection

> **First — is this an agent at all?** Apply [SKILL.md](../../SKILL.md) § Project Type Detection step 1: deterministic logic with no LLM reasoning (validate data, call an API with custom auth, transform records, upload/download files) is a **Coded Function** — not an agent — even when the user calls it an agent. Use the [`uipath-functions`](/uipath:uipath-functions) skill (Python or TypeScript/JavaScript) instead of this one, and do not run `uip codedagent new` / `init`. Coded Functions use typed I/O (Pydantic `BaseModel` in Python, `defineSchema<T>()` in TS) and a `functions` map in `uipath.json`; what distinguishes an agent is LLM reasoning and a framework graph.

If the task needs LLM reasoning, infer the framework from the user's prompt when possible. If ambiguous, ask them to choose:

1. **LangGraph** (recommended — best integrated with the UiPath ecosystem) — StateGraph with conditional routing, tool use, interrupts. Best for complex LLM agents.
2. **LlamaIndex** — Workflow with events and RAG support. Most complete LangGraph alternative.
3. **OpenAI Agents** — Lightweight agent with tools and handoffs. Best for simple LLM agents; lacks HITL, process invocation, and state persistence. Input always carries a required `messages` conversation field (OpenAI Agents runner constraint — context fields are added alongside it, never instead), so it cannot meet a strict named-field / no-`messages` input contract — see [frameworks/openai-agents-integration.md](frameworks/openai-agents-integration.md) § Input.

**Inference hints:** mentions of tools/tool calling, multi-step, or orchestration → LangGraph. Simple handoffs or lightweight LLM → OpenAI Agents. Strict typed input contract (named field(s) only, no `messages`, invoked programmatically) → not OpenAI Agents (its SDK runner accepts only conversation input); LangGraph if the user has not named a framework. No LLM needed → not an agent — use [`uipath-functions`](/uipath:uipath-functions). Summarize / research / synthesize over PDF or TXT (incl. bucket files, attachments) → not a framework choice — see [capabilities/deeprag/planning.md](capabilities/deeprag/planning.md). Per-row CSV extraction → see [capabilities/batch-transform/planning.md](capabilities/batch-transform/planning.md). When in doubt, ask.

**Always tell the user which framework you selected and why** before proceeding to build. Example: "I'll use **LangGraph** for this agent since it involves tool calling and multi-step orchestration."

**Never silently substitute a framework the user named.** If the requested framework cannot meet a stated requirement, do not pick another one and continue — explain the limitation, attribute it to the framework itself, and let the user decide. Build only after they answer.

## Troubleshooting

| Error | Cause | Solution |
|-------|-------|----------|
| `Project authors cannot be empty` | Missing `authors` in `pyproject.toml` | Add `authors = [{ name = "Your Name" }]` to `[project]` section |
| `Version already exists` on deploy | Same version already published | Bump patch version in `pyproject.toml` before re-deploying |
| `Your local version is behind...Aborted!` | Push needs interactive confirmation | Use `uip codedagent push --overwrite` to force push |

## Resources

- **UiPath Python SDK**: https://uipath.github.io/uipath-python/
- **UiPath Evaluations**: https://uipath.github.io/uipath-python/eval/
