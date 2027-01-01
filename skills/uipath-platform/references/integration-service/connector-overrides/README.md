# Connector Overrides

Per-connector override files. Each `<connector-key>.md` aggregates all overrides that apply to one connector, organized as H2 sections by override type. Two override types are defined (Connection Selection, Object Discovery); more may be added.

---

## Connection Selection Override

Connector-specific carve-outs from the auto-select rule in [../connections.md — Selecting a Connection](../connections.md#selecting-a-connection). 99% of connectors follow the default rule (silent auto-select when the default enabled connection lives in the user's personal workspace). Entries here are operations where the default rule fails because the bound connection cannot satisfy operation-specific requirements (e.g., bot scope, BYOA).

### How the override fires

1. Extract the connector key from the node type — `uipath.connector.<key>.<op>`, `uipath.connector.trigger.<key>.<op>`.
2. Look up the key in the Connector-Specific Overrides table in [../connections.md](../connections.md#connector-specific-overrides).
3. If the entry's scope (node-type pattern or operation list) matches, read the linked file and follow its rules. Override supersedes the auto-select rule.
4. No match → proceed to the auto-select rule.

### File schema (Connection Selection section of a connector file)

The `## Connection Selection Override` section of a connector file follows this shape:

- **`## Connection Selection Override`** — H2 heading for this override type.
- **`### When this override applies`** — node-type pattern or operation list. Multiple scopes on one connector → H4 sub-sections.
- **`### Override behavior`** — auto-select disabled (default for all overrides), list filter (optional), post-selection verification (optional), recovery on empty.
- **`### Why`** — one-paragraph rationale.
- **`### User-facing presentation`** — exact prefix wording the agent uses when presenting the list.

The connector file's H1 is `# <Connector Display Name> — Connector Overrides` with `**Connector key:** <kebab-case-key>` directly below.

---

## Object Discovery Override

Connector-specific carve-outs from the default discovery flow in [../agent-workflow.md — Step 4: Discover Capabilities](../agent-workflow.md#step-4-discover-capabilities). Entries are connectors where one connection exposes only part of the vendor system, so an object absent from `resources list` is not necessarily absent from the vendor system.

### How the override fires

1. Take the connector key from Step 1.
2. Look it up in the Connector-specific overrides table in [../agent-workflow.md — Step 4](../agent-workflow.md#step-4-discover-capabilities).
3. If the entry matches, read the linked file and follow its rules; the file states which connections it covers. Override supersedes the Step 2 connection choice, Step 4b's missing-resource handling, and the "data does not exist" rule in [../integration-service.md](../integration-service.md).
4. No match → proceed with Step 4 as written.

### File schema (Object Discovery section of a connector file)

- **`## Object Discovery Override`** — H2 heading for this override type.
- **`### When this override applies`** — which of the connector's connections the rules cover, and how to tell (for example, a base-URL pattern read with `uip is connections base-url`).
- **`### Why`** — one-paragraph rationale.
- **`### Behavior`** — numbered steps: how to tell what a connection covers, how to recommend or request the connection that holds an object, when an object may be reported missing.
- **`### Service hints`** (optional) — where common business data lives in the vendor system.
- **`### User-facing presentation`** — exact wording the agent uses when asking the user which part of the system holds an object, or for a connection on it.

---

## How to add a new override

1. Add `<connector-key>.md` in this directory using the schema above, or add the override type's H2 section to the connector's existing file.
2. Add a row to the override type's lookup table: Connection Selection → [../connections.md](../connections.md#connector-specific-overrides); Object Discovery → [../agent-workflow.md — Step 4](../agent-workflow.md#step-4-discover-capabilities).
3. Specify the scope precisely: a node-type pattern for Connection Selection (operation-scoped, not blanket connector-wide), the connector key for Object Discovery, with the connections it covers stated in the file.

## File naming

`<connector-key>.md` — kebab-case connector key as it appears in `uip is connectors list`. Multiple override scopes for one connector live in the same file as H4 sub-sections under the relevant H3.

## Existing overrides

- [uipath-microsoft-teams.md](uipath-microsoft-teams.md) — `send-bot-*` activities require bot scope.
- [uipath-salesforce-slack.md](uipath-salesforce-slack.md) — Trigger node types require BYOA.
- [uipath-sap-odata.md](uipath-sap-odata.md) — Object discovery: one S/4HANA connection reaches one OData service.
