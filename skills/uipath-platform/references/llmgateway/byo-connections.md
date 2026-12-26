# BYO LLM Product Configurations

Register tenant-owned LLM keys with `uip llm-configuration byo-connections`. The user supplies an Integration Service connection, connections folder, and product/feature/model triple; the CLI builds, server-validates, and saves the configuration.

> **Preview** — CLI surface may still change.

## Subcommand Surface

| Command | Purpose |
|---|---|
| `list` | List current-tenant BYO configurations; `--include-connection-details` resolves Integration Service connector metadata. |
| `get <id>` | Fetch one configuration by UUID; `--force-refresh` re-resolves connection details. |
| `create` | Create and server-validate using single-mapping shorthand or repeated `--mapping`. |
| `update <id>` | PUT a fresh wrapper; product and feature are immutable and every mapping is required. |
| `delete <id> --force` | Permanently delete; `--force` is mandatory. |
| `list-product-configs` | Discover products, features, models, api-flavors, and connectors; returns one row per `(product, feature)` with nested allow-lists. |

## Prerequisites

- Log in with `uip login` as an account with the **OrganizationAdmin** role for AI Trust Layer in the target tenant.
- Run `uip is connections list --output json`; use the vendor connection UUID as `--connection-id`. If absent, ask before running `uip is connections create "<connector-key>"` per [Connections](../integration-service/connections.md); translate `--connector-type` with the table below and never fabricate a UUID.
- Run `uip or folders list --output json`; its UUID is what `--folder-key` takes. Use a Standard/shared folder, never `Type: Personal`. If only Personal folders exist, stop and ask for a non-personal folder or permission to create one.

## Connector-Type ↔ IS Connector Key

`--connector-type` is the gateway enum; `uip is connections create "<connector-key>"` requires the different IS connector key. Translate before creating a connection.

| `--connector-type` | Vendor | IS connector key for `is connections create` | Covers api-flavors |
|---|---|---|---|
| `OpenAi` | OpenAI direct | `uipath-openai-openai` | `OpenAiChatCompletions`, `OpenAiResponses`, `OpenAiEmbeddings` |
| `AzureOpenAi` | Azure OpenAI | `uipath-microsoft-azureopenai` | `OpenAiChatCompletions`, `OpenAiResponses`, `OpenAiEmbeddings` |
| `AmazonWebServices` | AWS Bedrock | `uipath-aws-bedrock` | `AwsBedrockInvoke`, `AwsBedrockConverse` |
| `OpenAiV1Compatible` | OpenAI-compatible vendors | `uipath-openai-openaiv1compliant` | `OpenAiChatCompletions`, `OpenAiResponses`, `OpenAiEmbeddings` |
| `GoogleVertex` | Google Vertex AI | `uipath-google-vertex` | `GeminiGenerateContent`, `GeminiEmbeddings` |

Use `--connector-type Custom` only for an uncovered endpoint (in-house gateway or custom auth/body format); follow [custom-connector/custom-connector-guide.md](custom-connector/custom-connector-guide.md) to build, test, publish, and save it.

Always verify the exact key on the target tenant before creating a connection — connector keys can vary by environment:

```bash
uip is connectors list --output json
```

If absent, retry once with `--refresh`; if still absent, stop and tell the user the connector is not enabled on the tenant.

## Two Input Shapes for `create` and `update`

- **Single-mapping shorthand**: `--llm-name`, `--llm-identifier`, `--connector-type`, `--api-flavor`, and `--connection-id`; use for `AnyModelWithOwnAdditions`.
- **Multi-mapping**: repeat `--mapping 'k=v,...'` once per catalog model; required for `AllModels` and `AnyModel`. Keys are `llm-name`, `llm-identifier`, `connector-type`, `api-flavor`, `connection-id`, and optional `default-model`.

The shapes are mutually exclusive.

### `create` — single-mapping example

```bash
uip llm-configuration byo-connections create --product agenthub --feature agenthub-llm-call --folder-key <folder-uuid> --connector-type AmazonWebServices --connection-id <connection-id> --llm-name anthropic.claude-sonnet-4-20250514-v1:0 --llm-identifier eu.anthropic.claude-sonnet-4-20250514-v1:0 --api-flavor AwsBedrockInvoke --output json
```

### `create` — multi-mapping example (AllModels feature)

```bash
uip llm-configuration byo-connections create --product uipath-ecs --feature uipath-ecs-batch-transform-web-search --folder-key <folder-uuid> --mapping 'llm-name=gemini-2.5-flash,llm-identifier=gemini-2.5-flash,connector-type=GoogleVertex,api-flavor=GeminiGenerateContent,connection-id=<connection-id>' --mapping 'llm-name=gemini-2.5-flash-lite,llm-identifier=gemini-2.5-flash,connector-type=GoogleVertex,api-flavor=GeminiGenerateContent,connection-id=<connection-id>' --output json
```

### Optional `create` flags

`--default-model` selects the primary model for an operation group with alternatives and defaults to `--llm-name`; `--name` overrides the auto-generated wrapper name (default: `feature-unix-millis`); `--enabled` / `--no-enabled` default true; `--tenant <name>` targets another tenant. The CLI auto-derives `name` (from feature + epoch ms when omitted), `defaultModel` (equals `--llm-name` when omitted), `configurationType` (always `SelfServe`), and `organizationId` / `tenantId` (from login context).

## `update` — full PUT, no merge

`update` reads the existing record only for locked `product` and `operationGroupName`, and to default `--folder-key` / `--name`; it then PUTs exactly the supplied mappings. Re-supply every desired mapping; there is no patch mode. To change `(product, feature)`, run `delete` + `create`.

```bash
# Replace the model on a single-mapping config
uip llm-configuration byo-connections update <id> --llm-name gpt-5-2025-08-07 --llm-identifier gpt-5 --connector-type OpenAi --connection-id <connection-id> --api-flavor OpenAiResponses --output json
```

```bash
# Re-supply every mapping for a multi-mapping AllModels config
uip llm-configuration byo-connections update <id> --mapping 'llm-name=gemini-2.5-flash,llm-identifier=gemini-2.5-flash,connector-type=GoogleVertex,api-flavor=GeminiGenerateContent,connection-id=<connection-id>' --mapping 'llm-name=gemini-2.5-flash-lite,llm-identifier=gemini-2.5-flash,connector-type=GoogleVertex,api-flavor=GeminiGenerateContent,connection-id=<connection-id>' --output json
```

## Discovery: `list-product-configs`

Each row represents `(product, feature)` and contains `models[]` with `model`, `allowedApiFlavors`, `allowedConnectors`, and optional `alternatives[]`. Optional `modelsConfigurationOption` values are `AllModels`, `AnyModel`, or `AnyModelWithOwnAdditions`, determining the input shape. `addYourOwn` is a connector → api-flavors map present only for `AnyModelWithOwnAdditions` and non-catalog customer models.

Use `--product <name>`, `--feature <name>` (within `--product`), and `--models-only`. `--models-only` removes per-model and per-alternative `allowedApiFlavors` / `allowedConnectors` but retains `addYourOwn` and the synthetic generic-alternative entry.

```bash
uip llm-configuration byo-connections list-product-configs --product agents --feature agents-design-eval-deploy --output json
```

```bash
uip llm-configuration byo-connections list-product-configs --product jarvis --feature jarvis-natural-language-query --output json
```

## Validation: mandatory before save

`create` and `update` always run `POST .../validate` before saving; there is no skip flag. The probe summary is keyed by model name and every multi-mapping model gets a verdict. If any model has `isAvailable: false` or `isCompatible: false`, saving aborts and the command exits 1.

Client-side preflight runs before sending validate, catching the most common errors offline; it requires:

1. `--connector-type` is one of `OpenAi`, `AzureOpenAi`, `AwsBedrock`, `AmazonWebServices`, `GoogleVertex`, `OpenAiV1Compatible`.
2. `--llm-name` is in the operation group's `models[]`, unless it is `AnyModelWithOwnAdditions`.
3. `--api-flavor` matches the model's per-model probes when present, otherwise the intersection of feature probes and vendor catalog.

Fix the offending mapping and retry.

## Diagnostics

The gateway exposes no per-request logs through CLI. Re-probe the configuration and its underlying Integration Service connection.

### "This config was working yesterday, now LLM calls fail"

1. Run `uip llm-configuration byo-connections get <id> --force-refresh --output json`; check `connectionState` / `enabled` for disabled, revoked, or rotated credentials.
2. Re-run validation with an idempotent `update`; it always runs `POST .../validate` and reports current `isAvailable: false` / `isCompatible: false` reasons.

   ```bash
   uip llm-configuration byo-connections update <id> \
     --llm-name <same> --llm-identifier <same> \
     --connector-type <same> --api-flavor <same> \
     --connection-id <same> --output json
   ```

3. Run `uip llm-configuration byo-connections list-product-configs --product <product> --feature <feature> --output json`; compare `models[]` and `addYourOwn[<connector-type>]` with saved `llmName` and `apiFlavor`.
4. For policy-shaped gateway rejection (vendor blocked or model not allowed), resolve tenant AI Trust Layer policy:

   ```bash
   uip gov aops-policy deployed-policy resolve \
     --product AITrustLayer --license-type <type> --tenant '<name>' --output json
   ```

   See [uipath-governance](/uipath:uipath-governance) for full AOps policy diagnostics.

### Tenant audit — "which BYO configs are pointing at dead connections?"

Run `list --include-connection-details` and filter records whose `connectionState` is not `Enabled`:

```bash
uip llm-configuration byo-connections list \
  --include-connection-details --output json \
  --output-filter "[?ConnectionState!='Enabled'].{id: Id, product: Product, feature: OperationGroupName, connectionState: ConnectionState}"
```

### Cross-checking with trace evidence

With a trace ID, run:

```bash
uip traces spans get <trace-id> --output json
```

Cross-reference actual model/provider with the expected BYO record. A mismatch (wrong vendor or platform-default fallback) means the BYO record was not selected. Common causes: `modelsConfigurationOption` is `AllModels` but only some models were mapped; `enabled: false`; or AI Trust Layer policy overrode routing.

### What the CLI does NOT expose

There is no `uip llm-configuration logs`, per-request gateway history, or historical probe-result query. Diagnosis is limited to current state (`get` / `list` / `update` re-probe) and trace evidence owned by `uipath-agents` / `uipath-troubleshoot`. For runtime issues requiring per-call routing history, raise a support ticket with the trace ID.

## Typical Flow

1. Run `list-product-configs --product P --feature F --output json`; read `modelsConfigurationOption`. `AllModels` and `AnyModel` require multi-mapping; `AnyModelWithOwnAdditions` uses single-mapping.
2. Ask which connector/vendor to register unless explicitly supplied. Offer supported values relevant to `addYourOwn` / `allowedConnectors`: typically `OpenAi`, `AzureOpenAi`, `AmazonWebServices`, `GoogleVertex`, `OpenAiV1Compatible`. Do not infer intent from an existing connection.
3. Run `uip is connections list --output json`; copy the chosen vendor UUID. If absent, stop and ask whether to run `uip is connections create "<connector-key>"` (see [Connections](../integration-service/connections.md)); choose the table key for the intended `--connector-type` and api-flavor. Do not invent a UUID or proceed without one.
4. Run `uip or folders list --output json`; choose a non-`Personal` folder. If only Personal folders are returned, stop and ask for a non-personal folder or its creation.
5. Present catalog `models[]` filtered to those whose `allowedConnectors` include the chosen `--connector-type`. For `AnyModelWithOwnAdditions`, always offer "Add a custom model"; for custom models, the user supplies `--llm-name` and `--api-flavor` must be in `addYourOwn[<connector-type>]`.
6. By default the deployment/identifier sent to the vendor matches `--llm-name`, but they often differ — e.g. Azure OpenAI deployment names, AWS Bedrock region-prefixed inference profile IDs (`eu.anthropic.claude-...`), or OpenAI-compatible aliases. Ask explicitly whether the vendor identifier equals `--llm-name` or needs a different `--llm-identifier`; skip only when both values were supplied.
7. Invoke `byo-connections create` with the correct input shape; server validation runs automatically.
8. Confirm with `byo-connections list --output json`.
9. Inspect with `byo-connections get <id> --output json`.

## Expected Output

| Code | Command | Data |
|---|---|---|
| `AiByoConnectionsList` | `list` | Array of wrapper records, each with `llmConfigurations[]`; `[]` is valid. |
| `AiByoConnectionsGet` | `get <id>` | One wrapper record. |
| `AiByoConnectionsCreated` | `create` | `{ configuration, validation: { modelName: { isAvailable, isCompatible, isModelNameSimilar } } }`; each multi-mapping model has an entry. |
| `AiByoConnectionsUpdated` | `update <id>` | Same shape as `create`. |
| `AiByoConnectionsDeleted` | `delete <id>` | `{ id }`. |
| `AiByoProductConfigs` | `list-product-configs` | Array of `(product, feature)` rows. |

A non-zero exit code means client preflight failure, server validation failure (probe summary attached), or HTTP/API failure. The error path always emits `Result: Failure` with `Message` and `Instructions`.

## Common Pitfalls

- `AllModels` / `AnyModel` require one `--mapping` per catalog model in `models[]`; shorthand fails preflight.
- `update` is full replacement: supply every desired mapping; only `--folder-key` and `--name` default from the existing record.
- `delete` without `--force` is a deliberate no-op failure; re-run with `--force`.
- `--connection-id` must already exist in Integration Service; missing connections fail server validation with an unavailability reason.
- Validation in `create` / `update` is mandatory; any failed probe aborts saving.
- `--product` and `--feature` are case-sensitive; use exact `list-product-configs` values.
- Lists are unpaginated; there are no `--limit` / `--offset` flags.
