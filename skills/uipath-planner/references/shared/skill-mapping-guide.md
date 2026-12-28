# Skill Mapping Guide — populating Components

Every genome component and every workflow step maps to exactly one UiPath build skill. Use when writing a genome's **Components** table (authoring, extraction) or planning skill groups (the build).

## Rules

1. **One skill per row.** A step that mixes concerns (UI interaction plus a long calculation, or an API call plus an LLM decision) is split into two steps, each with its own skill.
2. **Build skills only.** Components lists skills that produce a deployable artifact. Skills that operate the UiPath platform (queues, assets, connections, folders, jobs) go under **Platform Dependencies**, never in Components.
3. **One component = one project — except test components.** In a process genome each non-test component maps to one buildable project and therefore to one primary skill. Steps inside a component may still use a second skill when the project is hybrid (XAML + coded files in one RPA project both map to `uipath-rpa`, so a hybrid RPA project is still one skill). Test components all map to the *same* `uipath-rpa` test project ([genome-component-kinds-guide.md § Test Suites](genome-component-kinds-guide.md#test-suites)). Producer and consumer are roles of the Transactional Shape, not Type cell words; a flow divided between a project that adds and one that works stays one `uipath-rpa` component, built as several `uipath-rpa` projects ([genome-format-guide.md § Two Levels](genome-format-guide.md) rule 1).
4. **Orchestration is a step, not an annotation.** When a process coordinates several automations, the coordinator (Flow, BPMN, or Case plan) is its own component with its own row.
5. **Do not invent skill names.** Use only the names in the tables below; a name that is not listed will not resolve at build time — the retired `uipath-rpa-workflows`, `uipath-coded-workflows` and `uipath-coded-agents` included.

## Build Skills

| Component / step type | Skill | Authoring signals (user says) | Extraction signals (source artifact) |
|---|---|---|---|
| RPA workflow: desktop or browser UI automation, Excel, mail, PDF, file system, Object Repository selectors. Also Document Understanding activities, Integration Service connector activities, C# coded business logic, test cases | `uipath-rpa` | "click", "type into", "read the spreadsheet", "download attachments", "scrape", "fill the form", "validate with C#", "call Salesforce connector" | `project.json` with `.xaml` files and/or `.cs` files carrying `[Workflow]` / `[TestCase]` |
| Maestro Flow: lightweight orchestration of deployed processes, agents, connectors; script and HTTP nodes; inline agent steps; approval nodes; connector triggers | `uipath-maestro-flow` | "when X happens in Slack/Jira, run Y", "chain these automations", "a flow that calls the agent then the process" | `.flow` file, `entry-points.json`, `bindings_v2.json` |
| BPMN process orchestration: long-running multi-lane process, gateways, events, human tasks, compensation | `uipath-maestro-bpmn` | "end-to-end process", "swim lanes", "wait for approval for days", "process with stages and gateways" | `.bpmn` file |
| Case management: case plan with stages, tasks, SLAs, ad-hoc human work | `uipath-maestro-case` | "case", "claims handling", "each case has stages and SLAs" | `caseplan.case` / `caseplan.json` |
| Agent: LLM reasoning, tool selection, natural-language decisions, conversational | `uipath-agents` | "decide", "classify with AI", "summarize", "chatbot", "agent that reads the email and picks an action" | `agent.json` with `"type": "lowCode"`; or Python project with `pyproject.toml` plus `langgraph.json` / `main.py` and `uipath.json` without a `functions` map |
| Coded function: deterministic Python or TypeScript/JavaScript unit, no LLM | `uipath-functions` | "a function that computes", "pure transform", "rule-based scoring" | `uipath.json` with a `functions` map |
| Business rule: one DMN rule — a decision table, a formula, or several decisions linked by what each reads — that a process, flow or case evaluates | `uipath-rules` | "decision table", "the business maintains these rules", "look up the approval level by amount and region", "the band decides the rate" | `.dmn` file beside `project.uiproj` |
| API workflow: JSON-defined HTTP and connector sequences | `uipath-api-workflow` | "call these REST endpoints in sequence", "API integration without UI" | `Workflow.json` with `document.dsl`, project type `Api` |
| Coded app: React/TypeScript web app or action app for end users | `uipath-coded-apps` | "a screen where users review", "dashboard", "form for the team" | `.uipath/` folder, `app.config.json`, `action-schema.json`, `package.json` depending on `@uipath/uipath-typescript` |
| Custom Integration Service connector | `uipath-connector-builder` | "connect to our internal REST API as a connector" | `element.json`, `element-metadata.json`, `standard-resources/` |
| Document extraction model (IXP): taxonomy, training, model deployment | `uipath-ixp` | "train a model to extract fields from these documents" | IXP project reference, taxonomy files |
| Process Mining app | `uipath-process-mining` | "analyse the event log", "process app" | dbt models, process-app data mapping |
| MCP server / resource tools | `uipath-mcp-servers` | "expose these as MCP tools" | `uipath`-type MCP server registration |
| Process data layer, `uipath-ontology`'s Data-model mode: a logical data model (`.ofn` + SHACL constraints, customer namespace) realized as native and federated Data Fabric entities. A genome carries it as the `Ontology:` line of its Data model objects table, never as a component. Its Resource mode: an ontology resource under `https://ontology.uipath.com/`, built from a described domain or supplied artifact files or from a PDD or SDD when the user invokes the ontology skill for it; any other PDD or SDD stays with `design` | `uipath-ontology` | "Data Fabric entities from our data model", "the process's data layer"; Resource mode: "an ontology for this domain", "a semantic model over our entities", "classes and relationships the agent can query" | Data-model mode: entity, choice-set and connection resources in the `.uipx`, and `<MODEL_NAME>.yarrrml.yml` beside the `.ofn`; Resource mode: `{name}.ofn`, `{name}-constraints.ttl`, `{name}-mapping.yarrrml.yml`, an Ontology resource in the `.uipx` |
| Remote A2A agent: an external agent (another vendor's or team's) called over A2A | `uipath-a2a-agents` | "call our Agentforce agent", "use the vendor's A2A agent", "register this agent card" | an A2A agent card (`/.well-known/agent-card.json`) the project calls |

**Human approval or validation checkpoints** inside a Flow, BPMN process, Case plan, or agent belong to the containing component's skill. Name `uipath-human-in-the-loop` in the Notes column only for a Flow host; a BPMN, Case or agent human step stays with its host skill ([component-placement-guide.md § HITL](component-placement-guide.md#hitl-human-in-the-loop)). A step with a Decision Capture block ([pdd-analysis-guide.md § HITL Decision Capture](pdd-analysis-guide.md#hitl-decision-capture)) is the exception on any host: the host skill still builds it, and Notes also names `uipath-human-in-the-loop`, which the build hands the block to.

**Built from the SDD.** A build skill that takes the designed SDD itself as its build input gets the SDD unchanged and builds from it, never redesigning it. `uipath-maestro-case` is one: a Case SDD (`### Case Metadata` under its §1, or an older one's `## Section 1: Case Definition`) is its build input. Such a component's genome Interface names that SDD's path, relative to the genome ([genome-component-kinds-guide.md § Components Built from the SDD](genome-component-kinds-guide.md#components-built-from-the-sdd)).

**Shared code of coded projects** — modules several coded functions, agents or apps import, a library component of its own ([genome-format-guide.md § Two Levels](genome-format-guide.md) rule 6) — is built by the skill most of its consumers use: `uipath-functions` for functions, `uipath-agents` for agents, `uipath-coded-apps` for apps.

**Solution packaging** (`.uipx`) is not a Components row. A process genome records it under **Deployment** with `uipath-solution`.

## Platform Dependencies (not Components)

| Resource | Skill that operates it |
|---|---|
| Orchestrator queues, assets, storage buckets, folders, triggers, jobs | `uipath-platform` |
| Integration Service connections | `uipath-platform` |
| Data Fabric entities | `uipath-platform` |
| Action Center tasks at runtime | `uipath-tasks` |
| Document capabilities: uploads, digitization (OCR to markdown), extraction to a schema you write | `uipath-documents` |
| Test Manager cases, sets, reports | `uipath-test` |
| Mobile devices: Android and iOS apps, mobile browser pages, a written test case run on the device | `uipath-mobile` |
| Identity, roles, tenants, audit | `uipath-admin` |
| Maestro community node publishing: gates, upload to a personal workspace or tenant folder, community-index pull request | `uipath-extension` |

## Decision Tree for Ambiguous Steps

1. Step interacts with a screen (desktop or browser), or with what only a robot's machine reaches — Excel and Office files, files and folders on local or network storage, an on-premises database, desktop mail, a terminal → `uipath-rpa`.
2. Step reads or writes Excel, mail, PDF, files, or calls an Integration Service connector activity from a workflow → `uipath-rpa`.
3. Step reads fields from semi-structured documents (invoices, forms, contracts) → a document-extraction step of the component that uses it; training or deploying the extraction model is its own row → `uipath-ixp`.
4. Step decides by a threshold, eligibility or routing table the business maintains → a rule of its own, which the step evaluates → `uipath-rules`. Several such decisions that feed one another are one rule, not one each.
5. Step needs an LLM to decide, classify, summarize, or converse → `uipath-agents` when the agent is a component of its own: a conversation, an agent several components call, an agent with its own evaluations. One reasoning step among a Flow's other steps, with its model, tools and answer contract, is the Flow's inline agent → `uipath-maestro-flow`. A fixed generation step with no decision (summarize, draft) is an LLM activity of the component that runs it.
6. Step is deterministic code with no UI and no LLM, invoked as a unit by other components → `uipath-functions`. If the same logic lives inside an RPA project as C#, keep `uipath-rpa`.
7. Step is a sequence of HTTP or connector calls with no UI, to systems the cloud reaches → `uipath-api-workflow` when standalone; `uipath-rpa` when it lives inside an RPA project.
8. Step waits for a person — an approval, a review, missing data: inside one RPA process, a task in Action Center and a long-running workflow → `uipath-rpa`; inside a coordinator, that coordinator's human step (Notes names `uipath-human-in-the-loop` only for a Flow coordinator, or on any coordinator for a step with a Decision Capture block).
9. Step coordinates other components → `uipath-maestro-flow` for a pipeline of automations with branches; `uipath-maestro-bpmn` for formal gateways, events, timers or subprocesses; `uipath-maestro-case` for a case moving through stages with SLAs. A coordinator is chosen only for coordination one component cannot hold — state that outlives a run (waits of days, events, timers), parallel branches, several automations that run on their own, per-step visibility end to end. A component that calls another automation and uses its result in the same run keeps the call as a step, and starting one dispatcher and its performer needs no coordinator.
10. Step is a user-facing screen → `uipath-coded-apps`.
11. Data several components share is a Data Fabric entity: a Platform Dependency, never a step's skill; the step that reads or writes it takes the skill of the component that runs it.
12. Still ambiguous between `uipath-rpa` and anything else → `uipath-rpa`.

## Common Combinations

| Shape | Example | Level | Components — type (role): skill | Applications |
|---|---|---|---|---|
| One skill, one UI application | Excel rows keyed into a web form | component genome | RPA process: `uipath-rpa` | Excel, the web application |
| One skill, no UI application | API polled, mail sent on change | component genome | RPA process (coded steps for polling and mail): `uipath-rpa` | REST API, mail server |
| Several skills, no UI application | AI-assisted review | process genome | Flow (glue): `uipath-maestro-flow`; Agent (classifier): `uipath-agents`; Coded app (review screen): `uipath-coded-apps` | data through connectors or APIs |
| Several skills, several applications | Invoice processing | process genome | BPMN process (orchestrator, human validation step): `uipath-maestro-bpmn`; RPA process (mailbox intake, Document Understanding extraction, ERP posting): `uipath-rpa`; Agent (exception triage): `uipath-agents` | mailbox, ERP; Platform Dependencies: exception queue, credential assets |

## What a Description Implies

Added to the design even when the user did not name them:

| User mentions | Add |
|---|---|
| PDFs, scanned documents, forms | What § Decision Tree for Ambiguous Steps item 3 names |
| Clicking, typing, reading a screen, desktop app | UI automation in `uipath-rpa` |
| REST APIs, connectors, SaaS systems | Integration Service connector activities (`uipath-rpa`) or `uipath-api-workflow` component when no UI involved |
| Many items processed independently, retries, resilience, several robots | Transactional Shape with its unit of work and the division proposed ([transactional-shape-guide.md](transactional-shape-guide.md) rule 8) |
| Coordinating several automations, waiting on events | The coordinator component § Decision Tree for Ambiguous Steps item 9 names |
| Judgement, classification, summarisation, free-text decisions | What § Decision Tree for Ambiguous Steps item 5 names |
| Human review, approval, sign-off | What § Decision Tree for Ambiguous Steps item 8 names; the person in Overview's During; a PDD's Decision Capture block ([pdd-analysis-guide.md](pdd-analysis-guide.md#hitl-decision-capture)) carried whole beneath the step ([genome-component-kinds-guide.md](genome-component-kinds-guide.md)) |
| Screen for end users, dashboard | `uipath-coded-apps` component |
| Several automations or test suites drive the same application's screens | One `uipath-rpa` library component (screens and shared actions, Interface as per-workflow argument tables) plus consumer components |
| Regression or test scenarios, "per release", "verify that", data-driven cases | One `uipath-rpa` test-case-group component per business area with data variations, all folders of the single test project ([genome-component-kinds-guide.md § Test Suites](genome-component-kinds-guide.md)); Test Manager under Platform Dependencies (`uipath-test`), never in Components |
| Approvals performed as another user, "proxy as", "impersonate", "on behalf of" | Library step that switches user and stops the switch afterwards; one credential asset per persona that can be proxied |
