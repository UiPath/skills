# Connections

Connections are authenticated connector sessions storing credentials/tokens, shareable across automations in a folder. For full syntax, run `uip is --help` and `--help` on each subcommand.

## Response Fields

| Field | Show? | Meaning |
|---|---|---|
| **`Name`** | **Yes** | Primary user-facing identifier. |
| **`State`** | **Yes** | `Enabled` or another status; only Enabled connections can be used. |
| **`IsDefault`** | **Yes** | `Yes` or `No`; recommend the default but let the user confirm. |
| **`Owner`** | **Yes** | Creator's email. |
| **`Folder`** | **Yes** | Containing folder name. |
| `ConnectorName` | **Yes** | Human-readable connector name. |
| `ByoaConnection` | **Yes** | `Yes` or `No`; BYOA means the customer registered the external OAuth app and is required for some webhook triggers. |
| `Id` | Internal | Use only in `--connection-id`; never show it. |
| `ConnectorKey` | Internal | Use only in CLI args. |
| `FolderKey` | Internal | Use only in `--folder-key`; never show it. |
| `ElementInstanceId` | Internal | Use only in `--element-instance-id` for `uip is webhooks config`. |

## Command Syntax

`<connector-key>` is positional, not a flag. Always pass it and `--all-folders` for discovery:

```bash
uip is connections list "uipath-salesforce-slack" --all-folders --output json
```

Do not run `uip is connections list` without a connector key; it returns a noisy paginated tenant-wide list. Do not use `--connector-key`. If the call reports "connector not found" or unexpectedly returns empty, run:

```bash
uip is connectors list --filter "<vendor>" --output json
```

Keys are source-prefixed: `uipath-<vendor>-<service>` for catalog connectors and `custom-entity-*` for tenant-built connectors. See [connectors.md — Connector Disambiguation](connectors.md#connector-disambiguation).

## Selecting a Connection

### Connector-Specific Overrides

Check this table before auto-selection; a match supersedes auto-selection. Read and follow its linked rules.

| Connector key | Applies when | Action | Detail |
|---|---|---|---|
| `uipath-microsoft-teams` | `send-bot-*` activity node types | Ask the user and warn that bot scope is required. | [uipath-microsoft-teams.md → Connection Selection Override](connector-overrides/uipath-microsoft-teams.md#connection-selection-override) |
| `uipath-salesforce-slack` | Webhook trigger node types (allow-list — excludes `button-clicked`) | Ask the user and filter `--byoa` from the start. | [uipath-salesforce-slack.md → Connection Selection Override](connector-overrides/uipath-salesforce-slack.md#connection-selection-override) |

To add an override, see [connector-overrides/README.md](connector-overrides/README.md).

**Auto-select without prompting only when all three hold:** `IsDefault: Yes`, `State: Enabled`, and `Folder` is the user's personal workspace. Bind silently and skip presentation. Once per session, run:

```bash
uip or folders list --all --output json
# → Data: [{ Name, Key, Path, Description, Type, ParentKey }]
# Filter entries where Type == "Personal"
```

Match `connection.FolderKey` to the personal workspace `Key`. If there are multiple personal workspaces (admin tenant) or no match, use presentation flow. If the auto-select conditions do not all hold, present connections, recommend the default, and let the user confirm.

### Folder Scoping (`--all-folders`)

Always pass `--all-folders` when discovering connections; otherwise only the active folder is searched. After selection, capture `FolderKey` for downstream binding; do not pass `--folder-key` during discovery. `--all-folders` spans every accessible folder and works with or without positional `<connector-key>`. It is mutually exclusive with `--folder` / `--folder-key`; using both returns `Result: Failure`, `Message: "Conflicting folder flags..."`, exit code 1.

### For Native Connectors

1. Run:
   ```bash
   uip is connections list "<connector-key>" --all-folders --output json
   ```
2. Present every enabled connection using **Name, Owner, and Folder**, never UUIDs; recommend one with `IsDefault: Yes` and `State: Enabled`:
   - "I found these connections: 1) **Salesforce Prod** by user@example.com (default, enabled, Shared folder) ← recommended 2) **Salesforce Dev** by admin@example.com (enabled, Shared folder). Which should I use?"
3. Even with one enabled connection, ask for confirmation.
4. Ping every selection, including auto-selected and user-confirmed:
   ```bash
   uip is connections ping "<connection-id>" --output json
   ```
5. If ping fails, or the list or ping says it is not Enabled, ask the user to re-authenticate with `is connections edit <id>`, then re-ping.
6. If step 1 is empty, bypass cache before concluding there are none:
   ```bash
   uip is connections list "<connector-key>" --all-folders --refresh --output json
   ```
   If the calling workflow marks this connection optional, ask whether to connect before creating one. Continue to creation only if the user agrees. On explicit decline, return to the caller without creating.

   If still empty, run `uip is connections create "<connector-key>" --no-wait --output json` (add `--folder-path` or `--folder-key` for a folder other than Personal Workspace) and give the user the whole `AuthUrl` it prints, and say when it expires (`ExpiresAt` is epoch time: give it as local time or minutes from now). Never build a connections URL by hand. After the user finishes, list again, then [name the new connection](#name-a-new-connection).

### Name a New Connection

A connection created with `uip is connections create` in the browser is named after the user's email, so several connections end up with the same name. Users cannot tell them apart in a list, and a solution deploy links a connection by name, so two of the same connector in one folder are ambiguous. If the connection you just created has the email as its name, rename it after its connector and tell the user the new name:

```bash
uip is connections rename "<connection-id>" --name 'Outlook 365' --output json
```

Name an HTTP connection (`uipath-uipath-http`) after the vendor it calls, such as `Apify`: [For HTTP Fallback](#for-http-fallback) finds it by that name.

If another connection already has that name, add what sets this one apart, such as `Outlook 365 - Finance`. Ask before renaming a connection that existed before this session: others may use its name.

### For BYOA Connections (Webhook Triggers)

BYOA uses an OAuth app registered by the customer. Requirements are per event object, not connector; read `byoaConnection` from `triggers objects`.

1. Get any enabled connection for the next call:
   ```bash
   uip is connections list "<connector-key>" --all-folders --output json
   ```
2. Query the event:
   ```bash
   uip is triggers objects "<connector-key>" "<OPERATION>" \
     --connection-id "<id>" --output json
   ```
3. If `byoaConnection: true`, do not use step 1's connection. Filter BYOA across folders:
   ```bash
   uip is connections list "<connector-key>" --byoa --all-folders --output json
   ```
   If empty, retry:
   ```bash
   uip is connections list "<connector-key>" --byoa --all-folders --refresh --output json
   ```
   If still empty, stop and tell the user: "This trigger requires a BYOA connection for `<connector-key>`. None found. Create one in the Integration Service portal or with `uip is connections create "<connector-key>"`, then re-run." After they create one, [name it](#name-a-new-connection). Never build a portal URL by hand.
4. If `byoaConnection: false`, use step 1's connection and verify it:
   ```bash
   uip is connections ping "<id>" --output json
   ```

Surface connector-specific OAuth-app setup from the trigger's `design.textBlocks` field in the `triggers objects` response verbatim; do not invent guidance. For webhook URL retrieval after the trigger is configured, see [triggers.md — Webhook URL Retrieval](triggers.md#webhook-url-retrieval).

### For HTTP Fallback

1. List connections for `uipath-uipath-http`.
2. Find connections whose **Name** contains the target vendor using a case-insensitive substring match.
3. Present matches; let the user choose if multiple.
4. If none match, present all HTTP connections and ask the user to choose or offer to create one, then [name it](#name-a-new-connection) after the vendor.

Name matching is best-effort; if names do not follow vendor conventions, present all HTTP connections.

## Folder Scoping

`uip is connections list <connector-key>` defaults to the current folder and may return:

```json
{"Message":"No connections found for connector '<connector-key>'."}
```

To search a specific folder, run:

```bash
uip is connections list "<connector-key>" --folder "<folder-name-or-key>" --output json
```

To enumerate folders, run:

```bash
uip or folders list --output json
# → for each folder, call:
uip is connections list "<connector-key>" --folder "<folder-name-or-key>" --output json
```

If the user says a connection exists in the personal workspace but is unseen, suspect folder filtering and re-list with `--folder` set to that workspace before creating one. For discovery across all folders, use `--all-folders` as specified above.

## Identifying a JDBC Connection's Target DB

For `uipath-uipath-jdbc` ("Database Hub"), `connections list` hides `jdbcUrl` and `driverClass`; only `connection.name` indicates the target. Match case-insensitively as a weak signal and say "likely <DB>", never "is <DB>":

| DB | Name substrings |
|---|---|
| Snowflake | `snowflake`, `sf` |
| Databricks | `databricks`, `dbx` |
| Postgres | `postgres`, `postgresql`, `pg` |
| MySQL | `mysql` |
| SQL Server | `sqlserver`, `mssql` |
| Oracle | `oracle` |
| Redshift | `redshift` |
| BigQuery | `bigquery`, `bq` |

An explicitly named connection overrides name matching; bind it directly. Used by the [connectors.md — JDBC Gateway](connectors.md#jdbc-gateway--database-sql-intent) decision matrix.

## Getting a Connection's Vendor Base URL

Run `uip is connections base-url <connection-id>` to get the exact vendor base URL for proxied calls, including raw `http-request` and Managed HTTP Request in connector mode. Manual-mode invocations do not use it; the connection must be Enabled.

```bash
uip is connections base-url "<connection-id>" --output json
# → { "Result": "Success", "Code": "ConnectionBaseUrl",
#     "Data": { "ConnectionId": "<id>", "BaseUrl": "https://..." } }
```

| Connector | Returned `BaseUrl` |
|---|---|
| `uipath-atlassian-jira` | `https://api.atlassian.com/ex/jira/<site-id>/rest/api/2` |
| `uipath-microsoft-outlook365` | `https://graph.microsoft.com/v1.0` |
| `uipath-uipath-marketo` | `https://<account>.mktorest.com/rest` |

Use this to compose a relative `url` for `http-request` or Managed HTTP Request in connector mode. See [http-request.md](http-request.md).

## Scope-Related Errors

`Enabled` does not guarantee optional OAuth scopes. Missing scopes typically cause **403 Forbidden** during execute. Symptoms: ping succeeds with `State: Enabled`; execute returns 403 or a vendor-specific insufficient-permissions error; the operation works with a broader-scoped connection.

Recovery:
1. Tell the user the connection may need broader OAuth scopes for the activity.
2. Re-authorize: `uip is connections edit <connection-id>`.
3. Ping again to verify, then retry the operation.
