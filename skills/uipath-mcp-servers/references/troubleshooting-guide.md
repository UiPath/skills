# Agent Gateway MCP Server Troubleshooting

Text `uip agenthub` prints in a failure's `Message`, `Instructions` or `Errors`, with its fix. Every failure also carries `Instructions`, and often a `NextCommand`: when no row here matches, follow `Instructions`.

## Common errors

- **``Payload keys differ from their fields only in case: …``** — rename each key as listed ([Rule 3](../SKILL.md#critical-rules)); keys copied from `mcp get` or `mcp-tools list` are PascalCase. **HTTP 400 on `create-resource` without `--description`** — pass `--description`.
- **`AgentHub requires a folder context. …`** — add a folder flag ([Folder Context](../SKILL.md#folder-context)). **`No folder named '<NAME>' was found.`** — a typo, or a personal workspace: pass its `Key` as `--folder-key`.
- **`'<INPUT>' resolves to the MCP server '<SLUG>', …`** — pass the stored `<SLUG>` ([Rule 1](../SKILL.md#critical-rules)); if `<INPUT>` is another server's slug, rename `<SLUG>` first. **HTTP 404 on a slug** — wrong folder, or not the slug ([Rules 1, 2](../SKILL.md#critical-rules)).
- **`--uri moves '<SLUG>' to another origin, …`** / **`--spec-url gives '<SLUG>' a new spec, …`** (or `The payload's …` for a `--file` / `--body`) — [Rule 10](../SKILL.md#critical-rules).
- **`This command requires a <EXPECTED_TYPE> MCP server; <SLUG> is <TYPE>.`** — the `mcp-tools` verb does not apply to that type. On `coded` / `command` / `remote` / `swagger`, run the `NextCommand` (`refresh-tools`). On `platform`, its `NextCommand` names `mcp-tools enable` without `--name` or the folder: add both.
- **`Platform MCP is not enabled on this tenant.`**, or HTTP 404 on `create platform` — the feature is off on this tenant: use another tenant or server type.
- **`<OPERATION> isn't supported on the connected environment.`** (`ErrorCode: not_supported`) — the environment does not offer it ([Rule 11](../SKILL.md#critical-rules), [Automation Suite](../SKILL.md#automation-suite)): tell the user, do not retry.

## Input and payloads

| Text | Fix |
|------|-----|
| `HTTP 400: …` with `Errors` | Fix the fields `Errors` lists. Without `Errors`, re-run with `--dry-run` to inspect the resolved body. |
| ``Payload keys differ from their fields only in case: `<KEY>` should be `<FIELD>`, …`` | Rename each key as listed; the `NextCommand` (`--print-schema`) lists the fields. |
| `Use exactly one input source: …` / `Use exactly one of --file, --body, or scalar options.` | Pass scalar flags or `--file` or `--body`, not a mix. `--no-use-relay`, `--no-use-all-tools`, `--connection-id`, `--clear-connection` and every `mcp-tools` content flag count as scalar flags. |
| `No input provided. …` | Pass scalar flags, `--file <PAYLOAD_FILE>` or `--body <JSON>`. On `mcp create` / `mcp update`, the `NextCommand` (`--print-schema`) lists the fields. |
| `Fix the JSON syntax in …` (Instructions) / `Unexpected end of JSON input` | Fix the JSON; pass `"{}"`, not `""`, for an empty schema. |
| ``MCP server type is immutable. Remove the `type` field from the payload.`` | Remove `type` from the payload. To change the type, delete the server and create it again. |
| `error: unknown command '<TYPE>'` on `mcp create` | `selfhosted` / `process-assistant` cannot be created with the CLI. |
| HTTP 409 `Either SwaggerUrl or SwaggerContent must be provided` | Pass `--spec-url`, or `swaggerContent` in a payload. |

## Folders and slugs

| Text | Fix |
|------|-----|
| `Missing required --folder-key or --folder-path. …` (`refresh-tools`) | Add a folder flag ([Folder Context](../SKILL.md#folder-context)). |
| `--folder-key requires a GUID; use --folder-path for folder names.` | Pass the name as `--folder-path <FOLDER_PATH>`. |
| `Folder name '<NAME>' is ambiguous (<N> matches). …` | Re-run with one of the listed full paths or keys. |
| `Pass either --folder-path or --folder-key, not both.` / `Pass either --all-folders or --folder-key/--folder-path, not both.` | Drop one. |
| `error: unknown option '--folder-path'` | `mcp template`, `mcp-tools template`, `platform-services list` and `platform-tools list` take no folder: drop it. |
| `The FolderKey field is required.` (in `Errors`) on `create coded` | The `--file` / `--body` lacks `folderKey`: add the server folder's GUID, or create with flags, which fill it. |
| HTTP 404 with ``Run `uip agenthub mcp list <FOLDER_FLAG>` to see the server slugs.`` | Wrong folder, or not the slug: find the server with `mcp list --all-folders`. |
| Slug rejected (400, `Errors.Slug`) | Pass `--slug` matching `^[a-z0-9-]+$`, 3-50 characters. |
| `Confirmation required: this will delete … and cannot be undone.` | Ask the user, then add `--yes`. |
| `Forbidden (403). …` on `mcp get`, or before `mcp update`, `refresh-tools`, `mcp-tools` or `mcp-user-connections`, with `Instructions` starting `Reading '<SLUG>' needs McpServers.View in the folder.` | The read of the server was refused: the caller lacks McpServers.View in that folder, or the folder is not one of the logged-in tenant's; `Instructions` name the commands that check each. Not the Jobs.Create 403 of `refresh-tools`, which comes after the read. |

## Asset access

On create or update, `This change references assets that cannot be read or do not exist` (403, `10900`) names the affected assets. Older CLI builds can show a generic 403 instead. Check the names, server folder and caller's permissions. A separate read during `refresh-tools` can also fail. An upstream 403 alone does not establish an asset problem.

Find the key with `uip or assets list --folder-path <FOLDER_PATH> --name "<ASSET_NAME>" --limit 100 --output-filter "[].{Name: Name, Key: Key}" --output json`. Match the exact name because `--name` also returns partial matches.

Check metadata with `uip or assets get <ASSET_KEY> --output-filter "{Name: Name, AllowDirectApiAccess: AllowDirectApiAccess}" --output json`. For user and external-app tokens the owner must approve Access Scope **Automations and API**. If supported by `uip or assets update --help`, use `uip or assets update <ASSET_KEY> --folder-path <FOLDER_PATH> --allow-direct-api-access --output json` with that approval. For a new asset, the same flag on `uip or assets create` enables API access with approval. Retry with the original references. Never request or print the values.

## Updates

| Text | Fix |
|------|-----|
| `<FLAGS> apply only to <TYPES> servers; '<SLUG>' is a <TYPE> server.` (`applies` after a single flag: `--uri`, `--process-key`, `--spec-url`) | Run `uip agenthub mcp update <SLUG> --folder-path <FOLDER_PATH> --print-schema --output json` for the fields this type takes. |
| `--service cannot be updated: …` | The service is fixed at creation: create a platform server for the other service. |
| `No stored header '<NAME>' has a masked value to keep, …` / `… is stored as '<STORED_NAME>', …` / `… is stored unmasked, …` | With an unchanged target, `****` works only under a name `mcp get` shows as `****`, spelled exactly the same ([masked values](updating-servers-guide.md#masked-values)). |
| `This change requires supplying the secret values again` (400) or `remove its user connections first` (409) | Check the [target fields](updating-servers-guide.md#moving-a-server-to-another-host), including Relay and same-host paths. Stop until the new destination and credentials are approved. |
| `The payload's uri moves '<SLUG>' to another origin, …` / `The payload's swaggerUrl gives '<SLUG>' a new spec, …` / `The payload's swaggerContent gives '<SLUG>' a new spec, …` | The payload would send stored credentials to a new host: follow [moving a server](updating-servers-guide.md#moving-a-server-to-another-host). |
| `--uri '<URI>' is not an absolute http or https URL.` / `The payload's uri '<URI>' is not an absolute http or https URL.` | Pass the URI with its scheme and host. |
| `--connection-id and --clear-connection cannot be combined: …` | Pass one of the two. |
| `` `selfhosted` MCP servers are registered by the runtime that serves them and cannot be updated here. `` | Change the server in its runtime and restart the runtime. |

## Check

| Text | Fix |
|------|-----|
| `MCP server check isn't supported on the connected environment.` (`ErrorCode: not_supported`) | The environment has no read-only check yet: check the connection with `uip is connections ping <ConnectionId> --force-refresh`, and the tools with `refresh-tools` after saying it is a write (SKILL.md Checking a Server). |
| `The check covers Remote and Swagger servers, not <TYPE>.` | Only `remote` and `swagger` servers have the check: for `coded` / `command`, `refresh-tools` starts a job that lists the tools. |
| `Data.Status: Unreachable` (`Retry: RetryLater`) | Agent Gateway got no answer: check the URL (`mcp get`), and that the host is reachable from the internet or the server uses Relay. |
| `Data.Status: Unauthorized` | The server answered 401 or 403 (`Data.HttpStatus`): check the server's headers and the connection in `Data.Connection`. |
| `Data.Status: ConnectionFailed` | No token from the connection in `Data.Connection`: `uip is connections ping <ConnectionId> --force-refresh`; an expired connection needs its owner to sign in again. |
| `Data.Status: Failed` | The server answered, but not as a working MCP server (remote), or the spec or API probe failed (swagger, `Data.Spec` / `Data.Api`): fix what `Message` names. |

## Refresh

| Text | Fix |
|------|-----|
| `No runtimes available for this MCP server.` | Orchestrator accepted the job start but returned no job: check the server's jobs in Orchestrator (`coded`: its process; `command`: the command and arguments), then refresh again. |
| `HTTP <STATUS>: Orchestrator API Error: …` on `refresh-tools` | Orchestrator refused to start the job (wrong or unpublished process, no robot or license): fix what the message names. |
| `Forbidden (403). …` on `refresh-tools` of a `coded` / `command` server | The caller lacks Jobs.Create in the server's folder. |
| Asset resolution fails with 403 | Check [asset access](#asset-access) in the server folder. |
| ``Tools on `uipath` MCP servers are manually authored and cannot be refreshed.`` | Add tools with `mcp-tools create-resource`. |
| ``Tools on `selfhosted` MCP servers come from the runtime connected to them …`` | Change the tools in the runtime. |
| `Failed to retrieve authentication token from Integration Service connection` on `refresh-tools` of a `remote` server | Ping the connection ([Checking a Server](../SKILL.md#checking-a-server)): an `Expired` one needs its owner to sign in again; one with no stored OAuth refresh token needs its OAuth app changed first, and signing in again alone does not fix it. It must be an OAuth connection of connector `uipath-uipath-mcp`. When the server's connection is active, the refresh may have used your own per-user connection on the server: check its `Status` with `uip agenthub mcp-user-connections list --mcp <SLUG> --folder-path <FOLDER_PATH> --output json` ([Per-User Connections](../SKILL.md#per-user-connections)). |
| `HTTP 400: Response exceeded maximum allowed size of 102,400 bytes` on `refresh-tools` of a `remote` server | The server's tool list is over the 100 KB limit on tool discovery (tool calls allow 5 MB). Ask the user which fix to take: a narrower endpoint of the same server (GitHub: `/mcp/x/repos/readonly`, not `/mcp/readonly`), the server's own header that limits its toolsets (`--header`; on `mcp update` it replaces every stored header), or Relay (`--use-relay` raises the limit to 5 MB; a Relay client must reach the host). Then refresh again. |
| `Failed to connect to MCP server: …` / HTTP 504 `Request timeout` | The remote server is unreachable: check the URI, the headers, and Relay for a private host. |

## Platform

| Text | Fix |
|------|-----|
| `Service '<SERVICE_NAME>' is not available or not enabled` / `Platform service '<SERVICE_NAME>' is not offered on this tenant. …` | Pick a `ServiceName` from `platform-services list`, exactly as cased. |
| `Tools not found in service swagger: <NAMES>` / `Tools not found on <SLUG>: <NAMES>.` / `Tools not found in the <SERVICE_NAME> service: <NAMES>.` | Use names from `platform-tools list --service <SERVICE_NAME>`, exactly as cased (`swagger` in the first message is literal). |
| `<SLUG> exposes All tools, so --tool would not change which tools it exposes.` | Add `--no-use-all-tools` to expose only the `--tool` list. |
| `<SLUG> exposes All tools, so a single tool cannot be disabled.` | Run `uip agenthub mcp update <SLUG> --no-use-all-tools --folder-path <FOLDER_PATH> --output json` first. |
| `--tool has no effect with --use-all-tools: …` | Pass one of the two. |
| `--output-filter requires an explicit --limit: …` | Add `--limit 1000` to the platform list. |

## Tools

| Text | Fix |
|------|-----|
| `Conversational agents cannot be used as MCP tools: <NAMES>` | Pick a non-conversational agent. |
| `--target-name requires --category …` / `Ambiguous --target-name …` / `No <CATEGORY> candidate matched name '<NAME>'.` | Pass `--category`; for a resource in another folder pass `--target-folder-*`; or pick an `Id` from `candidates` and pass it as `--target-identifier`. |
| `Found <N> matching tools.` | Several tools matched `--name` and none is named exactly that: pass a tool id, or `--allow-multiple` to act on every match. `Found 0 matching tools.` (`mcp-tools get`) means none matched: take a name from `mcp-tools list`. |
| `RCS Entities/Search requires the RCS.Search scope. …` (Instructions of a 401 / 403 on `candidates`) | Re-run `uip login`. |

## Per-user connections

| Text | Fix |
|------|-----|
| ``Per-user connections exist only on remote MCP servers, and '<SLUG>' is a `<TYPE>` server.`` | Pass a `remote` server's slug; the `NextCommand` lists them. |
| `Per-user connections are not enabled on this tenant.` | The feature is off: the server's own connection serves every user. Tell the user; change that connection (`mcp update <SLUG> --connection-id <CONNECTION_ID>`) only if they ask, since it changes it for every user. |
| `Forbidden (403). …` on `mcp-user-connections set`, with `Instructions` naming Connections.Edit and McpServers.Edit | A missing permission, or a connection that is not Enabled or that you cannot see (one in another user's personal workspace: see the next row): run `uip is connections ping <CONNECTION_ID> --force-refresh --output json`. When it is not Enabled, its owner re-authenticates it (`uip is connections edit <CONNECTION_ID>`). |
| `You can see no connection of the UiPath MCP connector named '<NAME>'.` | `uip is connections list uipath-uipath-mcp --all-folders --output json` lists the ones you can see. A connection in another user's personal workspace is among them only while you explore that workspace; until then its id with `--connection-id` gets a 403 too. Explore it as [Per-User Connections](../SKILL.md#per-user-connections) says, after asking the user, or have that user run `set --me`. |
| `Error exploring personal workspace` / `Error stopping exploring personal workspace` with `ErrorCode: permission_denied` | Exploring takes a user login and Folders.Edit, Users.View and Roles.View on the tenant; Orchestrator refuses it to an external application or a personal access token whatever they are granted. Tell the user; have that user run `set --me`, or an admin explore the workspace. |
| `You own this Personal Workspace, and an owner cannot explore their own. …` | The connection is your own: `set --me`, or `--user-email` with your email, needs no exploring. |
| `No Personal Workspace is owned by '<OWNER>'. …` / `Personal Workspace '<NAME>' not found. …` | Check the email or name: `uip or folders list --all --type personal --name <TEXT> --output json` lists the workspaces with their `OwnerName`. When the user has none on this tenant (it is created the first time they open Orchestrator there), their connection is in another folder: ask them which, or have them run `set --me`. |
| `<N> connections of the UiPath MCP connector are named '<NAME>'.` / `<N> users in the organization have the email '<EMAIL>'.` | `Instructions` lists each id (connections with folder and state): show them to the user, ask which one, and pass it as `--connection-id` / `--user-id`. |
| `No user in the organization has the email '<EMAIL>'.` | Check the email with the user; `uip admin users list --search <TEXT> --output json` lists users with their emails. |
| `Looking a user up by email needs permission to read the organization's users. …` (Instructions of a 403) | Ask for the user's id and pass `--user-id`. |
| `--me needs a user's login, …` | The login is an external application's: pass `--user-email` or `--user-id`. |
| `'<SLUG>' has no per-user connection for user <USER>.` | Nothing to delete: `mcp-user-connections list` shows the users that have one. |

## Guardrails

| Text | Fix |
|------|-----|
| `MCP guardrail management isn't supported on the connected environment.` (`ErrorCode: not_supported`) | Agent Gateway there has no guardrails: tell the user (SKILL.md Rule 11). |
| `'<SLUG>' already has a <VALIDATOR> guardrail.` | One rule per validator: change it with the `NextCommand` (`update`) and the settings to change. |
| `'<SLUG>' has no <VALIDATOR> guardrail.` | Nothing to get, change or remove: `create` it with the `NextCommand`, after asking the user log or block (SKILL.md Rule 12), or `list` the server's rules. |
| `<VALIDATOR> has no entity '<NAME>'.` | Pick from the names `Instructions` lists ([entities](guardrails-guide.md#entities)). |
| `<ENTITY> has a threshold but is not a selected entity.` | Add the entity with `--entity`, or drop its `--entity-threshold`. |
| `<FLAG> does not apply to <VALIDATOR>.` | Use the flags `Instructions` lists for that validator ([settings](guardrails-guide.md#settings)). |
| `<VALIDATOR> needs --reason with --action block.` | Ask the user for the message callers get, and pass it as `--reason`. |
| `A reason applies only to --action block.` | Drop `--reason`, or use `--action block` if the user wants calls stopped. |
| `This tenant offers no judge model '<NAME>'.` | Use a `Name` from `uip agenthub guardrail-models list --output json`. |
| `Pass at least one setting to change.` | `update` with only `--validator` changes nothing: pass the settings the user wants changed. |
| `Pick at least one entity for <VALIDATOR>.` | Pass `--entity` with at least one name ([entities](guardrails-guide.md#entities)). |
| `llm-as-judge needs --instructions.` / `llm-as-judge needs --model.` | Pass the rule in the user's words as `--instructions`, and a `Name` from `guardrail-models list` as `--model`. |
| `… must be between 0 and 1.` / `… must be one of 0, 2, 4, 6.` | A threshold outside the validator's range: use one inside it ([settings](guardrails-guide.md#settings)). |
| `Pass at most 3 positive examples.` / `Pass at most 3 negative examples.` | Keep three of each: ask the user which. |
| `Both rules apply until the old one is gone. …` (after an `update`) | The new rule was written and an old one was not deleted: run the same `update` again. |
| `Reading an MCP server's guardrails needs McpServers.View in its folder.` | The caller lacks McpServers.View in the server's folder. |
| `Adding a guardrail needs McpServers.Edit in the server's folder.` (or `Changing` / `Removing`) | The caller lacks McpServers.Edit in the server's folder. |

## Network

| Text | Fix |
|------|-----|
| `URL blocked for security reasons: …` (in `Errors`) | Check the host, resolved address and port. Correct a prohibited destination. Use `--use-relay` only for an approved private service reachable by the Relay client. |
