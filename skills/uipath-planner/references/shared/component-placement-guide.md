# Component Placement Guide

Per-task component placement and Level 3 capability add-ons of product selection. Levels 0–1 and the Constraint Gate: [product-selection-guide.md](product-selection-guide.md).

## Per-task component placement (the to-be, per step)

Type each step and place it on the component that fits — the canonical UiPath placement model. It records **where** API / RPA / Agents / DU / DMN / HITL / Maestro are each needed. In `design` it is applied twice:

- at Phase 1 Step 7, to build the step→executor map that feeds Level 1 (layer 2 before layer 3);
- at Phase 2 Steps 3–4 of the [Design Guide](../design/design-guide.md), to record each placement in the template's inventory table and flag non-primary components as integrated components.

In `author` without an SDD it places each step of the genome's components.

| Task type (verb) | Best-fit component | Routes to |
|---|---|---|
| **Validate / Transfer** — deterministic, rule-based | RPA, or Integration Service / API Workflow if a stable API exists and is reachable from that runtime (rule 5) | `uipath-rpa` / `uipath-platform` / `uipath-api-workflow` |
| **Read / write / transform machine-local data** — Excel/Office files, files & folders on local or network storage, on-prem databases, desktop email | RPA (Excel / Database / Mail activities) — cloud runtimes cannot reach these. API Workflow / Function only when the source is cloud-reachable (rule 5) or the Function is robot-hosted (on-prem endpoints — desktop apps and interactive UI stay RPA) | `uipath-rpa` |
| **Collect** from semi-structured documents | Document Understanding / IXP | `uipath-ixp` (or a DU activity inside RPA/Flow) |
| **Decide** — deterministic: explicit logic over structured data (a threshold, a list, a lookup, a date, eligibility, a route) | A Business Rules project (a decision table, a formula, or several linked decisions), by default (rule 2) — never an RPA workflow, a script or a condition literal | `uipath-rules` |
| **Decide / classify** — judgment over free text, a document or a case nobody can table | AI Agent | `uipath-agents` |
| **Create / author / summarize** free-form | AI Agent; simple generation with no decisioning = an LLM activity inside the host project (no separate project or component) | `uipath-agents` (standalone Agent only) |
| **Review / Escalate / sign-off**, exception handling | HITL — owner per host: [§ HITL](#hitl-human-in-the-loop) | Per § HITL (`uipath-human-in-the-loop` for Flow hosts only) |
| **Wait / approve inside one process** | Long-running RPA (persistence + Action Center); an ordinary scheduled or queue-triggered run is just RPA + an Orchestrator trigger — never Maestro | `uipath-rpa` (trigger config → `uipath-platform`) |
| **Sequence / coordinate multiple automations** — real orchestration only: state outliving a run, parallel / event branches, end-to-end visibility. Synchronous in-run child calls are light orchestration absorbed by the host (Decision table) | Maestro orchestration (Flow / BPMN / Case) | `uipath-maestro-flow` / `-bpmn` / `-case` |
| **Transform / compute** — atomic deterministic custom logic (parsing, scoring, custom-auth API call, ERP query via Integration Service connection) | Host-native code first (rule 6). A Coded Function (TypeScript / JavaScript / Python) when extraction is justified — typed input → deterministic code → typed output; invoked from Maestro / agents / Orchestrator. Runs serverless or robot-hosted — robot-hosted Functions execute inside the environment and reach on-prem endpoints; interactive UI / desktop-app / attended work stays RPA | `uipath-functions` |
| **Aggregate / persist shared data across systems** | Data Fabric entities are the **persistence**, not an executor — the aggregation logic runs in an API Workflow / Function / RPA query that reads and writes the entities | executor per this table + `uipath-platform` (entities) |

Rules:
1. **DU / IXP is extraction from semi-structured documents — not free-form authoring** (that's an Agent). Route document-heavy `Collect` to `uipath-ixp`.
2. **Business Rules / DMN** is its own BusinessRules project (`uipath-rules`), deployed in the solution and called by Maestro (BPMN business rule task, Case `business-rule` task) or RPA. **One project per rule, whatever the number of decisions in it** — a rule holds one decision table, or several decisions linked by what each reads, and the project's `.dmn` holds them all. One project and one task per rule, never one per table: a chain where one answer feeds the next is one rule, and splitting it costs a project and a task for nothing. Separate projects only when the business maintains them apart, different consumers call them, or their lifecycles differ. Rule logic an Agent reasons over stays in the Agent. It is the default home of every deterministic decision, with the values the business can change held as settings: [business-rules-guide.md § A decision runs in Business Rules](../design/business-rules-guide.md#a-decision-runs-in-business-rules). The extraction test (rule 6) does not apply to it.
3. **Data Fabric / Data Service is storage, never an executor** — entities hold the shared data (`uipath-platform`); the computation over them is always placed on an executor (API Workflow / Function / RPA).
4. **Coded Functions are components, not primaries** — a Function is consumed by Maestro / agents / Orchestrator callers; a request that is *only* a Function is a single-project deferral to `uipath-functions`, not a plan.
5. Never default deterministic `Validate` / `Transfer` to RPA when a stable API / connector exists **and is reachable from that executor's runtime** — use Integration Service / API Workflow (API-first). On-prem HTTP(S) APIs can be reached from Automation Cloud via **Automation Relay** (Integration Service + API Workflows only; needs a license tier that includes it plus a Relay client deployed on-network) — offer it and confirm with the user; unconfirmed → RPA + `[SME REVIEW]`. Non-HTTP local interfaces (file shares, desktop apps, raw database connections, terminals) are robot-only → RPA.
6. **Extraction test — a separate deployed component must be justified.** Default is host-native: RPA runs Invoke Code, coded Agents use their own Python, API Workflows use script activities, Maestro transforms data between nodes. Mint a separate component (Coded Function, API Workflow) only when at least one holds:
   - (a) the host's surface cannot express the logic or call (low-code Integration Service-only surface, custom auth the host cannot do);
   - (b) 2+ consumers share it;
   - (c) it needs a lifecycle independent of the host — separate versioning, scaling, or ownership.
7. **A document step takes its strategy before its product.** The `Collect` and `Create / author / summarize` rows are the coarse defaults. A step that collects from, summarizes, reads or searches documents — or an autonomous agent whose harness is in question — is placed by [document-strategy-guide.md](../document-strategy/document-strategy-guide.md): Extract on an IXP model, Summarize, Analyze files, Batch transform, persistent-index search, or the advanced harness, each with its owning skill. Its choice is the step's executor.

   One consumer + host-capable → keep it in the host; no new project or component. A call to a third-party system is not subject to this test: it follows the [Integration Service](#integration-service) tiers, so a system with no catalog connector gets a custom connector even for one consumer. Inverse guard: a headless deterministic compute step needing no UI, no activities, and no attended context prefers a Coded Function over minting an RPA process — RPA is not the default home for pure code.

## Level 3 — Capability Add-ons

These are capabilities added to the primary product, not standalone products. When detected, flag them in the appropriate template section. The genome reads the flags from the SDD and routes the work to the correct skill.

### HITL (Human-in-the-Loop)

**Scope:** Adds approval gates, exception escalation, and write-back validation. Only Flow hosts route to `uipath-human-in-the-loop`; every other host owns its human step. A step with a Decision Capture block ([pdd-analysis-guide.md § HITL Decision Capture](pdd-analysis-guide.md#hitl-decision-capture)) is the exception on every host: the host still owns the node, and its Rationale also names `uipath-human-in-the-loop`:

| Host | Human step | Owner |
|---|---|---|
| Maestro Flow | HITL node | `uipath-human-in-the-loop` in a multi-project design; in a single-project request the Flow specialist (`uipath-maestro-flow`) authors the inline node itself |
| Maestro BPMN | Human step (userTask) | `uipath-maestro-bpmn` |
| Case Management | `action` task detail block in the Case Blueprint | `uipath-maestro-case` |
| RPA | Action Center task in a long-running workflow | `uipath-rpa` |
| Coded Agent | Escalation | `uipath-agents` |

**Signals the PDD needs HITL:**
- "Approval before..."
- "Human reviews..."
- "If confidence is low, escalate..."
- "Validate before writing back..."
- "Fills in missing data..."

**How to flag:** Add a row to the host template's human-task section (node table, agent description), naming the owner the table above gives for that host. In `design` the SDD flags the touchpoint; in a genome, a Flow host's HITL node is built by `uipath-human-in-the-loop` and every other host's human step is part of the host component, built by the host's own skill.

### Integration Service

**Scope:** Adds connector activities (Salesforce, Jira, ServiceNow, Slack, etc.) to RPA, Flow, Case Management, or Agents. Integration Service connectors are the standard integration surface for **API Workflows, Maestro (Flow / BPMN / Case), and Agents** — these consume connector activities, not raw UI. A system with no catalog connector gets a custom connector, not a raw API call.

**Signals the PDD needs Integration Service:**
- Third-party SaaS system mentioned (not a custom web app): Salesforce, Jira, ServiceNow, Slack, HubSpot, Workday, Zendesk, etc.
- "Create a ticket in...", "Post a message to...", "Read records from..."

**Check availability — reuse before build.** For each required integration, retrieve the catalog before assuming a connector exists (auth required; best-effort like tenant library discovery):

```bash
uip is connectors list --output json                          # full catalog
uip is connectors list --filter "<KEYWORD>" --output json     # narrow by system name
```

- **Connector exists →** reuse it, whether or not a connection is configured yet. Flag `Access Method = Integration Service — <CONNECTOR_SLUG>`; the connection is a platform dependency set up by `uipath-platform`, and a missing connection is an `[SME REVIEW]` provisioning item.
- **No connector, and the API is REST+JSON →** build a **custom connector**, for every consumer, including one that could call HTTP itself. Flag `Access Method = Custom connector — <CONNECTOR_SLUG>`; the connector is a component built by `uipath-connector-builder` before its consumers. Do not fall back to a direct HTTP call or an API Workflow wrapper because only one host consumes the API. An unverified connector is an `[SME REVIEW]` item — never assume one exists. The connector is an integrated component — scope is unchanged ([derived-component rule](product-selection-guide.md#solution-signals)).
- **No connector, and a custom connector cannot cover the API** (not REST+JSON, or an auth scheme the connector builder cannot express) → a direct authenticated call (tier 4 below). Flag `Access Method = Direct HTTP`, keep the key in a `Credential` asset, and write the justification in the SDD.

#### Integration mechanism — connection before raw API call

For each third-party system the design talks to, pick the highest tier that works and record it in the SDD:

| Tier | Approach | Use when |
|---|---|---|
| 1 | Integration Service **connector activity** | A catalog connector covers the operation |
| 2 | HTTP request through that connector's **Integration Service connection** | Connector exists, activity missing |
| 3 | **Build a custom connector** (`uipath-connector-builder`) | No catalog connector; REST+JSON API |
| 4 | Direct authenticated call, key in a `Credential` asset | Nothing above fits; justify it in the SDD |

A `Credential` asset keeps the secret safe, not the integration managed: a tier-4 call is absent from `uip is connections list` and cannot be re-pointed per environment. A missing catalog connector argues for tier 3, not tier 4.

### API Workflow (as integrated component)

**Scope:** When API Workflow is not the primary but is called by the primary (Maestro Flow, Maestro BPMN, Case Management, Agent, another API Workflow).

**Signals** (must also pass the extraction test — [placement rule 6](#per-task-component-placement-the-to-be-per-step)):
- The primary product invokes a callable system-to-system integration with structured JSON input/output (not UI), and at least one extraction justifier holds: the host cannot make the call natively (Integration Service-only surface), 2+ consumers share the integration, or it needs independent versioning / scaling / ownership.

A third-party API with no catalog connector gets a custom connector (see Integration Service above), not an API Workflow wrapper.

**How to flag:** In the primary product's template, list API Workflow invocations in the relevant section (Flow nodes, BPMN §3 Steps rows, Agent tools, Case tasks). Each invocation's API Workflow becomes a component built by `uipath-api-workflow`. Scope is unchanged ([derived-component rule](product-selection-guide.md#solution-signals)).

### Reusability & shared assets

For each candidate shared asset, **reuse before build**, and when building new, treat it as its own buildable project built **before** its consumers:

- **RPA Library** — shared/common workflows (date/string/mapping helpers, app wrappers) extracted into a Library (Level 1.5 sub-type). **Reuse:** discover deployed tenant libraries via the [Tenant Library Search](tenant-library-search-guide.md) (Phase 1 Step 5) and reference them in §Packages. **Build new:** a new Library is its own RPA project routed to `uipath-rpa`, consumed by others.
- **Custom connector** — when the catalog has no Integration Service connector (see [Integration Service](#integration-service) above), build a reusable custom connector via `uipath-connector-builder`; one connector serves many projects.
- **Reusable components** — shared components from the Marketplace / org repo (reuse) or new-to-build. List both in the SDD's **Reusable Components** section (reused existing + new reusable).
- **Shared scope / modularity** — an asset used by 2+ projects (Library, custom connector, Integration Service connection, asset, queue) lives at the **parent-folder / solution level**, built once and referenced by all — never duplicated per project.

Flag every reused and new-to-build shared asset in the SDD; each new one becomes a genome component built by its owning skill (Library → `uipath-rpa`; custom connector → `uipath-connector-builder`) before its consumers.
