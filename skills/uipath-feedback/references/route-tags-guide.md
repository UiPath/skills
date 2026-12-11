# Route tags

The fixed list of route tags for Step 2a-2. Each tag becomes a Jira label (hyphens are stripped, so `rpa-uia` becomes `rpauia`), which triage uses to reach the owning team. Use only tags from this file, spelled exactly as shown.

A route tag names **what** the problem belongs to: a skill, a platform service, or a core area. It never names a person.

## Core tags: high-level problems only

| Tag | Use only when |
|---|---|
| `skills-core` | The problem is with skills **in general**, not one skill's content: the wrong skill activated or none did, skills conflict with each other, installing or updating skills (`uip skills ...`) fails, plugin packaging, or conventions shared by all skills. |
| `cli-core` | The problem is in the CLI **framework**, not one tool: `uip login` / `logout` / `--profile`, `uip config`, `uip tools` / `uip update` / auto-install, `uip mcp`, `uip completion`, `uip user`, `uip api`, the `--output` envelope or `--output-filter`, `--log-level`, the daily update check, or the installer. A global flag (`--help`, `--output json`) misbehaving in **one** tool's command is that tool's problem, not `cli-core`. |

**Decision test.** Would the fix be made inside one product's skill folder or one product's CLI tool? If yes, use that product's tag, even when the symptom looks generic (e.g. `uip or jobs list` ignores `--output json` → `platform-orchestrator`). If no, because the fix is in shared machinery, use a core tag.

## Failing command → tag

Match the longest command prefix.

| Command | Tag |
|---|---|
| `uip login`, `logout`, `config`, `tools`, `update`, `skills`, `mcp`, `completion`, `user`, `api`, `feedback`, `platform`, `bridge` | `cli-core` (`uip skills ...` → `skills-core`) |
| `uip or ...` | `platform-orchestrator` |
| `uip is ...` | `platform-integration-service` (authoring a custom connector → `connector-builder`) |
| `uip df ...` | `platform-data-fabric` |
| `uip context-grounding ...` | `platform-context-grounding` |
| `uip guardrails ...` | `platform-guardrails` |
| `uip llm-gateway ...`, `uip llm-configuration ...`, `uip model-hub ...` | `platform-llmgateway` |
| `uip traces ...` | `platform-traces` |
| `uip maestro flow ...`, `uip maestro registry ...` | `maestro-flow` |
| `uip maestro case ...` | `maestro-case` |
| `uip maestro bpmn ...`, and any other `uip maestro ...` that is not flow or case | `maestro-bpmn` |
| `uip rpa uia ...` | `rpa-uia` |
| `uip rpa ...` (everything else), `uip rpa-legacy ...` | `rpa-studio` |
| `uip mobile ...` | `rpa-uia` |
| `uip agent ...`, `uip codedagent ...`, `uip eval ...`, `uip agenthub ...`, `uip conversational ...` | `agents` |
| `uip codedapp ...` | `coded-apps` |
| `uip function ...` | `functions` |
| `uip ixp ...` | `ixp` |
| `uip documents ...` | `documents` |
| `uip solution ...` | `solution` |
| `uip tasks ...` | `tasks` |
| `uip tm ...` | `test` |
| `uip api-workflow ...` | `api-workflow` |
| `uip admin ...` | `admin` |
| `uip gov ...` | `governance` |
| `uip pm ...` | `process-mining` |
| `uip rules ...` | `rules` |
| `uip insights ...` | `insights` |
| `uip ah ...` | `automationhub` |
| `uip ont ...` | `ontology` |
| `uip vss ...` | `vertical-solutions` |
| `uip extension ...` | `extension` |
| `uip aops ...` | `aops` |
| `uip docsai ...`, `uip coder ...` | `skills-core` |
| `uip explorer-engine ...` | `cartographer` |

## Skill → tag

When the problem is wrong or missing guidance in one skill, use that skill's tag: its folder name without `uipath-`.

| Skill folder | Tag |
|---|---|
| `uipath-activity-migrator` | `activity-migrator` |
| `uipath-admin` | `admin` |
| `uipath-agents` | `agents` |
| `uipath-a2a-agents` | `a2a-agents` |
| `uipath-aops` | `aops` |
| `uipath-api-workflow` | `api-workflow` |
| `uipath-automationhub` | `automationhub` |
| `uipath-bundles` | `bundles` |
| `uipath-coded-apps` | `coded-apps` |
| `uipath-connector-builder` | `connector-builder` |
| `uipath-documents` | `documents` |
| `uipath-extension` | `extension` |
| `uipath-feedback` | `skills-core` |
| `uipath-functions` | `functions` |
| `uipath-genome` | `genome` |
| `uipath-governance` | `governance` |
| `uipath-human-in-the-loop` | `human-in-the-loop` |
| `uipath-insights` | `insights` |
| `uipath-ixp` | `ixp` |
| `uipath-maestro-bpmn` | `maestro-bpmn` |
| `uipath-maestro-case` | `maestro-case` |
| `uipath-maestro-flow` | `maestro-flow` |
| `uipath-mcp-servers` | `mcp-servers` |
| `uipath-ontology` | `ontology` |
| `uipath-planner` | `planner` |
| `uipath-platform` | the service tag below |
| `uipath-process-mining` | `process-mining` |
| `uipath-review` | `review` |
| `uipath-rpa` | `rpa-uia` for UI targeting (targets, anchors, selectors, Object Repository, snapshot capture); otherwise `rpa-studio` |
| `uipath-rules` | `rules` |
| `uipath-solution` | `solution` |
| `uipath-tasks` | `tasks` |
| `uipath-test` | `test` |
| `uipath-troubleshoot` | `troubleshoot` |
| `uipath-vertical-solutions` | `vertical-solutions` |

### `uipath-platform` is split by service

Pick the service the problem is about. These match the skill's `references/` folders.

| Service | Tag |
|---|---|
| Orchestrator (folders, jobs, processes, assets, queues, buckets, triggers, packages, users, robots) | `platform-orchestrator` |
| Integration Service (connectors, connections, triggers, HTTP connector) | `platform-integration-service` |
| Data Fabric (entities, records) | `platform-data-fabric` |
| Context Grounding (indexes, sources) | `platform-context-grounding` |
| Guardrails | `platform-guardrails` |
| Licensing (units, consumption) | `platform-licensing` |
| LLM Gateway (models, LLM configuration) | `platform-llmgateway` |
| Traces | `platform-traces` |

If the platform problem is with sign-in, profiles or calling arbitrary endpoints rather than one service, use `cli-core`.

## Other

| Product | Tag |
|---|---|
| Cartographer (Map of Work, document panel, SDD review in Cartographer) | `cartographer` |
