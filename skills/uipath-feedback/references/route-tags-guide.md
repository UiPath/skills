# Route tags

The fixed list of route tags for Step 2a-2. Each tag becomes a Jira label (hyphens are stripped, so `rpa-uia` becomes `rpauia`), which triage uses to reach the owning team. Use only tags from this file, spelled exactly as shown.

A route tag names **what** the problem belongs to: a skill, a platform service, or a core area. It never names a person.

A route tag must never become the same label as an area tag (labels are compared ignoring case and hyphens). Where a skill's name would match its area, the tag carries a `-team` suffix: `agents-team`, `solution-team`, `test-team`, `admin-team`, `tasks-team`, `coded-apps-team`, `api-workflow-team`, `governance-team`. Write these tags with the suffix; never shorten them to the skill name.

## Picking the tag

Use the first rule that yields a tag:

1. **Failing command.** The `uip` command the user's problem is about: the one that produced the reported symptom, not just the latest failure. Use recency only to break a tie, and ignore the diagnostics the feedback skill runs itself (Steps 2b-2c). Look it up in the command table below. Two exceptions: if the wrong skill was active and ran a command meant for another product, the problem is activation: use rule 2. If the right skill told the agent to run the command wrongly (a wrong verb or flag), the problem is that skill's guidance: use rule 3.
2. **Skill activation.** The wrong skill activated, none did, or skills conflicted → `skills-core`. This holds even when the fix is a wording change in one skill's description, because activation is decided across all skills.
3. **Skill guidance.** The problem is wrong or missing guidance in one skill → look that skill's folder up in the Skill table below. The feedback skill counts only when the complaint is about it (`uipath-feedback` → `skills-core`), not when it was activated just to send a report about another skill. Do not derive the tag from the folder name: some skills map to a different tag or are split.
4. **Artifact type.** Only when the artifact or its product misbehaved: `.flow` → `maestro-flow`, `.bpmn` → `maestro-bpmn`, `caseplan.*` → `maestro-case`, `.xaml`/`.cs` → `rpa-studio` (or `rpa-uia` if the problem is UI targeting), `agent.json` or `pyproject.toml` with `uipath` → `agents-team`, `app.config.json` / `action-schema.json` → `coded-apps-team`, `*.uipx` → `solution-team`.
5. **Product named in the error** → that product's tag.
6. **Cross-cutting.** A concrete problem in skills or the CLI *in general*, not in one product (definitions under Core tags) → `skills-core` or `cli-core`. A vague complaint with no evidence is not cross-cutting: omit the tag.

If no rule yields a tag, omit it rather than guess. Never use a core tag for a problem that one product's skill or CLI tool could fix.

## Core tags: high-level problems only

| Tag | Use only when |
|---|---|
| `skills-core` | The problem is with skills **in general**, not one skill's content: the wrong skill activated or none did, skills conflict with each other, installing or updating skills (the `skills` command) fails, plugin packaging, or conventions shared by all skills. Also the feedback skill's own content, which the Skill table maps here. |
| `cli-core` | The problem is in the CLI **framework**, not one tool: the `login` / `logout` commands and `--profile`, `config`, `tools` / `update` / auto-install, `mcp`, `completion`, `user`, `api`, the `--output` envelope or `--output-filter`, `--log-level`, the daily update check, or the installer. A global flag (`--help`, `--output json`) misbehaving in **one** tool's command is that tool's problem, not `cli-core`. |

**Decision test.** Would the fix be made inside one product's skill folder or one product's CLI tool? If yes, use that product's tag, even when the symptom looks generic (e.g. the `or jobs list` command ignores `--output json` → `platform-orchestrator`). If no, because the fix is in shared machinery, use a core tag. Two exceptions, both `skills-core`: the wrong skill activating, or none, even when the fix is a change to one skill's description, because activation is decided across all skills; and a problem in the feedback skill itself, as the Skill table maps it.

## Failing command → tag

The left column is what follows `uip` on the command line (the row `or ...` covers every `or` subcommand). Match the longest command prefix, word by word. The CLI also accepts some aliases: rewrite `functions` as `function` and `orchestrator` as `or` before the lookup.

| Command (after `uip`) | Tag |
|---|---|
| `login`, `logout`, `config`, `tools`, `update`, `mcp`, `completion`, `user`, `api`, `feedback`, `bridge` | `cli-core` |
| `skills ...` | `skills-core` |
| `platform ...` (licenses, users, groups, tenants) | `platform-licensing` |
| `or ...` (alias `orchestrator`) | `platform-orchestrator` |
| `is ...` | `platform-integration-service` (authoring a custom connector → `connector-builder`) |
| `df ...` | `platform-data-fabric` |
| `context-grounding ...` | `platform-context-grounding` |
| `guardrails ...` | `platform-guardrails` |
| `llm-gateway ...`, `llm-configuration ...`, `model-hub ...` | `platform-llmgateway` |
| `traces ...` | `platform-traces` |
| `maestro flow ...`, `maestro registry ...` | `maestro-flow` |
| `maestro case ...` | `maestro-case` |
| `maestro bpmn ...`, and any other `maestro ...` that is not flow or case | `maestro-bpmn` |
| `rpa uia ...` | `rpa-uia` |
| `rpa ...` (everything else), `rpa-legacy ...` | `rpa-studio` |
| `mobile ...` | `mobile` |
| `agent ...`, `codedagent ...`, `eval ...`, `agenthub ...`, `conversational ...` | `agents-team` |
| `agenthub mcp ...`, `agenthub mcp-tools ...`, `agenthub mcp-user-connections ...`, `agenthub mcp-guardrails ...`, `agenthub guardrail-models ...`, `agenthub platform-services ...`, `agenthub platform-tools ...` | `mcp-servers` |
| `agenthub remote-a2a-agent ...`, `agenthub remote-a2a-agent-user-connections ...` | `a2a-agents` |
| `codedapp ...` | `coded-apps-team` |
| `function ...` (alias `functions`) | `functions` |
| `ixp ...` | `ixp` |
| `documents ...` | `documents` |
| `solution ...` | `solution-team` |
| `tasks ...` | `tasks-team` |
| `tm ...` | `test-team` |
| `api-workflow ...` | `api-workflow-team` |
| `admin ...` | `admin-team` |
| `gov ...` | `governance-team` |
| `pm ...` | `process-mining` |
| `rules ...` | `rules` |
| `insights ...` | `insights` |
| `ah ...` | `automationhub` |
| `ont ...` | `ontology` |
| `vss ...` | `vertical-solutions` |
| `extension ...` | `extension` |
| `aops ...` | `aops` |
| `docsai ...`, `coder ...` | `skills-core` |
| `explorer-engine ...` | `cartographer` |

## Skill → tag

When the problem is wrong or missing guidance in one skill, look its folder up here. Do not derive the tag from the folder name: several skills map to a different tag or are split.

| Skill folder | Tag |
|---|---|
| `uipath-activity-migrator` | `activity-migrator` |
| `uipath-admin` | `admin-team` |
| `uipath-agents` | `agents-team` |
| `uipath-a2a-agents` | `a2a-agents` |
| `uipath-aops` | `aops` |
| `uipath-api-workflow` | `api-workflow-team` |
| `uipath-automationhub` | `automationhub` |
| `uipath-bundles` | `bundles` |
| `uipath-coded-apps` | `coded-apps-team` |
| `uipath-connector-builder` | `connector-builder` |
| `uipath-documents` | `documents` |
| `uipath-extension` | `extension` |
| `uipath-feedback` | `skills-core` |
| `uipath-functions` | `functions` |
| `uipath-genome` | `genome` |
| `uipath-governance` | `governance-team` |
| `uipath-human-in-the-loop` | `human-in-the-loop` |
| `uipath-insights` | `insights` |
| `uipath-ixp` | `ixp` |
| `uipath-maestro-bpmn` | `maestro-bpmn` |
| `uipath-maestro-case` | `maestro-case` |
| `uipath-maestro-flow` | `maestro-flow` |
| `uipath-mcp-servers` | `mcp-servers` |
| `uipath-mobile` | `mobile` |
| `uipath-ontology` | `ontology` |
| `uipath-planner` | `planner` |
| `uipath-platform` | the service tag below |
| `uipath-process-mining` | `process-mining` |
| `uipath-review` | `review` |
| `uipath-rpa` | `rpa-uia` for UI targeting (targets, anchors, selectors, Object Repository, snapshot capture); otherwise `rpa-studio` |
| `uipath-rules` | `rules` |
| `uipath-solution` | `solution-team` |
| `uipath-tasks` | `tasks-team` |
| `uipath-test` | `test-team` |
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
