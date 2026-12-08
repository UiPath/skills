# BYO Guardrail (BYOG) Configurations

Manage tenant-registered bring-your-own guardrail configurations with `uip guardrails byo-configurations` (`list` / `list-validators` / `probe` / `create` / `update` / `delete`). A configuration registers an external validator provider through an Integration Service connection for guardrail checks such as PII detection or harmful content, replacing or falling back to UiPath's built-in implementation. It is the guardrail counterpart of [`uip llm-configuration byo-connections`](../llmgateway/byo-connections.md) and Admin → AI Trust Layer → Guardrails Configurations.

> **No `get <id>` verb.** `update` fetches the current record before PUT. Inspect one configuration with `uip guardrails byo-configurations list --output json` and filter by `Id`.

## Subcommand Surface

| Command | Purpose |
|---|---|
| `list` | List tenant BYOG configurations with resolved connection details. |
| `list-validators` | List validators exposed by an Integration Service connection; each `Validator` is a valid `--validator-type`. |
| `probe` | Test a connection/validator pair without creating anything; exits 1 when unavailable. |
| `create` | Register a configuration. Requires `--connection-id`, `--validator-name`, and `--validator-type`; optionally accepts `--fallback-on-ui-path` and `--disabled`. Always probes first and aborts if the probe fails. |
| `update <configuration-id>` | Merge-update connection, fallback, or enabled state. `ValidatorName`/`ValidatorType` are locked at creation; delete and re-create to change them. Supplying `--connection-id` re-probes and aborts on failure. |
| `delete <configuration-id> --force` | Permanently delete; `--force` is mandatory. |

**Prerequisites (all verbs):**
- **Log in with a user token, not an application (client-credentials) token.** The endpoint requires an org-admin **user** session and rejects application tokens.
- The user needs an org-admin role for AI Trust Layer in the target tenant. Insufficient permissions return `403` with the backend reason in `Instructions` (for example, `"User is not a member of the Administrators group"`), distinct from the `404`/`ByoGuardrailsUnavailable` case.
- Before `create` or `update --connection-id`, an **Integration Service connection** to the guardrail provider must already exist. Discover it with `uip is connections list --output json`; pass its UUID as `--connection-id`. See [Connections](../integration-service/connections.md).

## `list`

Run:

```bash
uip guardrails byo-configurations list --output json
```

The response is `Result: "Success"`, `Code: "ByoGuardrailConfigurationsList"`, and `Data` entries containing these fields:

```json
{
  "Id": "e5723bb8-fbc2-4317-c7d7-08de803bc010",
  "ConnectionId": "18fb337c-29b7-4162-a9e8-0c05b01cf4df",
  "ValidatorName": "my-pii-guardrail",
  "ValidatorType": "pii_detection",
  "FallbackOnUiPath": true,
  "Enabled": true,
  "CreatedAt": "2026-07-01T10:00:00Z",
  "UpdatedAt": null,
  "ConnectorKey": "uipath-azure-contentsafety",
  "ConnectorName": "Azure AI Content Safety",
  "ConnectionName": "My Content Safety Connection",
  "ValidConnection": true
}
```

- `Id` is used for `update`/`delete`; agents do not reference it.
- `ConnectionId` is the runtime Integration Service connection GUID. Agents never supply it; the platform resolves it from the validator name.
- `ValidatorName` is a tenant-wide unique alias; coded agents pass it to `ByoValidator(...)`, and `uip agent guardrails list --byo` exposes it as `ByoValidatorName`.
- `ValidatorType` is the raw category, such as `pii_detection` or `harmful_content`, matching the built-in `Validator` name.
- `FallbackOnUiPath` controls fallback to UiPath's built-in validator versus hard failure.
- `Enabled` controls whether the configuration is on. Disabled entries remain in `uip agent guardrails list --byo` with `Status: Disabled`.
- `ValidConnection` indicates whether the underlying connection resolves and is healthy; `false` means disabled, revoked, or rotated.
- `ConnectorKey` / `ConnectorName` / `ConnectionName` are resolved connector/connection metadata and are `null` when unresolved.

`Data: []` is valid and means the tenant has no registered BYOG configurations.

## `create`

**Run both discovery calls first; never fabricate either value.**

1. Run `uip guardrails byo-configurations list --output json` and verify that the tenant-wide unique `ValidatorName` is unused.
2. Run `uip is connections list "<connector-key>" --all-folders --output json`; choose by `ConnectorName`/`Name`, not position, and pass its `Id` as `--connection-id`. A made-up or placeholder GUID fails the probe and creates nothing.

Optionally inspect the pair:

```bash
uip guardrails byo-configurations list-validators --connection-id <guid> --output json
uip guardrails byo-configurations probe --connection-id <guid> --validator-type pii_detection --output json
```

Then run:

```bash
uip guardrails byo-configurations create \
  --connection-id <is-connection-uuid> \
  --validator-name my-pii-guardrail \
  --validator-type pii_detection \
  --output json
```

`--connection-id`, `--validator-name`, and `--validator-type` are required. The server always probes before saving; there is no skip flag and failure persists nothing. `--fallback-on-ui-path` defaults to **false**; configurations are enabled by default, and `--disabled` saves one disabled. Duplicate `--validator-name` values are rejected. Success returns `Code: ByoGuardrailConfigurationCreated` and the created configuration in `Data`; use `Data.Id` for later `update`/`delete`.

## `update`

```bash
uip guardrails byo-configurations update <configuration-id> --connection-id <new-uuid> --output json
uip guardrails byo-configurations update <configuration-id> --disabled --output json   # switch off
uip guardrails byo-configurations update <configuration-id> --enabled --output json    # switch back on
```

`update` fetches the current record and PUTs it with only supplied fields changed. Updatable fields are `--connection-id`, `--fallback-on-ui-path`/`--no-fallback-on-ui-path`, and mutually exclusive `--enabled`/`--disabled`. Supplying `--connection-id` re-probes and aborts on failure; changing only enabled or fallback does not probe, so `update <id> --disabled` works when the provider is down. `ValidatorName` and `ValidatorType` are locked; delete with `--force` and re-create to rename or retype. Passing no updatable field is refused client-side before any API call. Success returns `Code: ByoGuardrailConfigurationUpdated`.

## `delete`

```bash
uip guardrails byo-configurations delete <configuration-id> --force --output json
```

Without `--force`, the command refuses: `"Refusing to delete without --force. Deletion is permanent."` Success returns `Code: ByoGuardrailConfigurationDeleted`, `Data: { Id: <id> }`. Deletion is permanent; low-code or coded guardrails referencing the deleted configuration by `ByoValidatorName` fail at runtime.

## Error paths

### Feature not available

Any verb can return:

```json
{
  "Result": "Failure",
  "Code": "ByoGuardrailsUnavailable",
  "Message": "...",
  "Instructions": "Contact UiPath support to enable bring-your-own guardrails for this tenant."
}
```

This feature-flagged `404` is not transient; report it rather than retrying.

### Configuration not found (update/delete only)

For `update`/`delete`, a `404` may mean a nonexistent id. The CLI distinguishes it from the feature case using the backend body and returns `Code: ByoGuardrailConfigurationNotFound`. Re-run `uip guardrails byo-configurations list --output json` for valid ids.

### Permission errors

Other non-2xx responses, such as `403`, return `Message: "Failed to <verb> BYO guardrail configuration(s)"` and the backend body in `Instructions`, truncated to 1000 characters; for example, `"403 Forbidden: {\"title\":\"Forbidden\",\"detail\":\"User is not a member of the Administrators group\"}"`. Treat this as a missing org-admin role or application token: tell the user to re-authenticate with an admin user account, not as feature unavailability.

## How this feeds agent authoring

Agents reference a BYOG configuration **only by `ValidatorName`**; the platform resolves its connection server-side, and agents never pass a connection id. Discover choices with `uip agent guardrails list --byo` in `uipath-agents`:
- [Low-code guardrails](/uipath:uipath-agents) — `builtInValidator` guardrails use `byoValidatorName`.
- [Coded guardrails](/uipath:uipath-agents) — `ByoValidator(<ValidatorName>)`.

## Validation: mandatory before save

Like [BYO LLM connections](../llmgateway/byo-connections.md), the pair is **always probed server-side before saving, with no skip flag**:

- `create` always probes and persists nothing on failure.
- `update` probes when `--connection-id` is supplied and aborts on failure; changing only `--enabled`/`--disabled` or the fallback flag does not re-probe.

The probe asks the connector for validators, then evaluates benign input with the validator's default parameters. It verifies reachability and that the service serves the requested `--validator-type`; wrong connection ids, wrong service types, and providers without the guardrail contract fail here rather than at runtime.

On failure, the command exits 1 with `Code: ByoGuardrailProbeFailed` and diagnosis in `Data`:

```json
{
  "Result": "Failure",
  "Code": "ByoGuardrailProbeFailed",
  "Message": "Probe failed for validator 'pii_detection' on connection '…' — REACHABILITY_FAILED: Connection […] is invalid or you do not have access to it",
  "Data": {
    "ConnectionId": "…",
    "ValidatorType": "pii_detection",
    "IsAvailable": false,
    "Error": { "Code": "REACHABILITY_FAILED", "Message": "…" }
  }
}
```

### Check the pair before you commit to it

Run these read-only verbs when a create fails or to discover supported validators:

```bash
# Does this connection serve this validator? (probes, creates nothing)
uip guardrails byo-configurations probe --connection-id <guid> --validator-type pii_detection --output json

# Which validators does this connection expose? Each Validator is a valid --validator-type.
uip guardrails byo-configurations list-validators --connection-id <guid> --output json
```

> **Important: no file support for BYO guardrails.** A BYO validator receives text only; attachments are never forwarded, and BYO entries in `uip agent guardrails list` have no `detectionScope` parameter. A guardrail using `byoValidatorName` with `detectionScope: "Files"` or `"Both"` evaluates no file content.

`probe` exits 1 when unavailable. `list-validators` is the fastest remedy for `VALIDATOR_NOT_SUPPORTED`; it returns the exact accepted ids and each one's `AllowedScopes` and `Parameters` schema.

## Diagnostics

**`ValidConnection: false`** means the underlying Integration Service connection is broken. Inspect and repair it directly:

```bash
uip is connections list --output json
uip is connections ping <connection-id> --output json
```

See [Connections](../integration-service/connections.md). To re-probe without changing anything, run `uip guardrails byo-configurations probe --connection-id <id> --validator-type <type>`; then repair the IS connection or run `update <id> --connection-id <new-uuid>` to probe and save a healthy one.

**Unexpected runtime behavior:** check `Enabled` and `FallbackOnUiPath` here first. A disabled configuration, or a dead connection with `FallbackOnUiPath: false`, fails outright instead of falling back. After identifying the cause, run `update <id> --enabled`. See [uipath-troubleshoot § Guardrail Violation](/uipath:uipath-troubleshoot) for trace-span diagnosis.
