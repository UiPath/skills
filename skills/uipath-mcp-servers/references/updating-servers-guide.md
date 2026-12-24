# Updating Agent Gateway MCP Servers

Detail behind [Updating Servers](../SKILL.md#updating-servers). Read it before an `mcp update` with `--file` / `--body`, before sending a `uipath` server's `tools`, and whenever an update is refused.

`uip agenthub mcp update <SLUG> --folder-path <FOLDER_PATH> --print-schema --output json` prints the update fields for the server's type, in camelCase. Only some fields say what leaving them out does (`name`, `version`, `isActive`, `selectedToolNames` and `useAllTools` do not); the table below covers every type. No update payload takes `slug` or `type`.

## What a payload keeps or clears

On a [changed target](#moving-a-server-to-another-host) a `remote` or `command` payload clears the `headers` or `environmentVariables` it omits with no error, and a `swagger` payload that keeps a stored secret is refused with 400. Check credentials first.

In every payload an omitted `name`, `version` or `isActive` is kept, and an omitted `description` is cleared. Scalar flags send the stored description back unless `--description` is passed (`--description ""` clears it).

| Type | `--file` / `--body` |
|------|---------------------|
| `uipath` | `{"server": {...}}`, required. An omitted `tools` keeps every tool ([below](#uipath-servers)). |
| `coded` | `processKey` and `folderKey` are required; `folderKey` must be the server's own folder (`mcp get` shows it). |
| `command` | `command` and `arguments` are required. An omitted `environmentVariables` is cleared. |
| `remote` | `uri` is required. Omitted `headers` are cleared. An omitted, null or stored `connectionId` keeps the connection; `"clearConnectionId": true` removes it (not together with `connectionId`). An omitted `useRelay` turns Relay off. |
| `swagger` | No required field. Omitted or null `headers` are kept, and `"headers": ""` removes them all. `swaggerUrl` downloads the spec again; `swaggerContent` replaces the spec and clears the stored URL unless `swaggerUrl` is sent too; either regenerates the tools, and omitting both keeps them. An omitted `useRelay` turns Relay off. |
| `platform` | `server` is required. `selectedToolNames` replaces the whole selection (omitted means none), and an omitted `useAllTools` means false. |

Scalar flags cannot remove every header of a `remote` or `swagger` server, or every variable of a `command` server: `--header` / `--env` always send at least one entry, and an empty value fails with `Expected <key>=<value>, …`. Use a payload instead.

## `uipath` servers

`--name`, `--description` and `--version` change only the server, and so does a payload without `tools`: `{"server": {"name": …, "description": …, "version": …}}`. Every tool is kept, with its id and guardrails. Change tools with `mcp-tools`: `update` for one tool's fields, `create-resource` to add one, `delete` to remove one.

A payload that sends `tools` replaces every tool, and `"tools": []` removes them all. A list that differs from the stored one in any field recreates every tool with a new id and deletes the tools' guardrails, so send `tools` only to replace the tools on purpose. To build it, read every tool with `uip agenthub mcp-tools list --mcp <SLUG> --folder-path <FOLDER_PATH> --limit 1000 --output json` (check that `Total` equals `Count`) and write each under its camelCase name: `Type`→`type`, `Name`→`name`, `McpName`→`mcpName`, `ProcessType`→`processType`, `Description`→`description`, `TargetIdentifier`→`targetIdentifier`, `TargetFolderKey`→`targetFolderKey`, `InputSchema`→`inputSchema`, `OutputSchema`→`outputSchema`, `Metadata`→`metadata`. Leave out `Id`, `ServerId`, `CreatedAt` and `UpdatedAt`. A key left PascalCase is refused ([Rule 3](../SKILL.md#critical-rules)).

## Masked values

`mcp get` shows secret header and variable values as `****`. The service keeps the stored value only for an unchanged target when `****` arrives under a name it holds masked, spelled exactly the same. So the CLI accepts `"<NAME>=****"` (flags), or in a payload a `<NAME>:****` line of `headers` or a `<NAME>=****` line of a command server's `environmentVariables`, only under a name `mcp get` shows with a `****` value. Other uses can fail CLI validation.

- `No stored header '<NAME>' has a masked value to keep, …` — no such masked header: use an approved reference for a header or supply the value securely.
- `Header '<NAME>' is stored as '<STORED_NAME>', …` — spell the name exactly as stored.
- `Header '<NAME>' is stored unmasked, …` — pass the value `mcp get` shows, e.g. the `%ASSETS/<ASSET_NAME>%` reference.

Variables give the same messages with `Variable`. A command payload line written with `:` instead of `=` is not checked: the service drops it, which deletes that variable. `mcp get` masks secrets either way, so it cannot show afterwards whether a secret was kept.

## Moving a server to another host

Check the destination before sending credentials. A change to a `remote` URI (including a path on the same host) or `useRelay` changes the target. AgentHub rejects a masked (`****`) stored secret with 400 even when CLI origin checks pass; scalar flags send the stored header lines back masked, so an update without `--header` gets it too. A payload that omits `headers` gets no 400: the service clears them and the server loses its authentication. Confirm the new destination and supply the intended secrets securely or use authorized asset references. If unavailable, stop. A remote URI must be an absolute `http` or `https` URL.

On create and target changes the caller must be able to read **every** referenced asset via the API in the server folder. With the same target, the write checks newly referenced assets. See [asset access](troubleshooting-guide.md#asset-access). The CLI also checks moves across origins (scheme, host or port) for flags and payloads.

1. **The server has its own Integration Service connection** (`--uri moves '<SLUG>' to another origin, <ORIGIN>, and the update keeps the stored Integration Service connection, …`). Add `--clear-connection`, or `--connection-id <CONNECTION_ID>` with a connection for the new host. Passing the stored id again is refused. In a payload: `"clearConnectionId": true` or another `connectionId`.
2. **Secret or asset-backed headers.** Pass `--header` for every intended header. An authorized `%ASSETS/<ASSET_NAME>%` reference can be supplied again. `****` cannot carry a secret to a changed target. Never omit headers to work around a refusal.
3. **Users have per-user connections on the server** (`… keeps the per-user Integration Service connection of one user, …` or `… connections of <N> users, …`; the message names each user and their id). Their tokens would go to the new host. Ask the user whether to remove them; for each one they confirm, run `uip agenthub mcp-user-connections delete --mcp <SLUG> --user-id <USER_ID> --folder-path <FOLDER_PATH> --yes --output json` ([per-user connections](../SKILL.md#per-user-connections)), then run the update again.

If the user approved replacing the connection with an asset-backed header, dry-run this command first. Then run `uip agenthub mcp update <SLUG> --uri <NEW_URI> --header "Authorization=%ASSETS/<ASSET_NAME>%" --clear-connection --folder-path <FOLDER_PATH> --output json`.

**Swagger.** Check `--spec-url`, the document's first `servers` URL and Relay. Even `refresh-tools` from the same spec URL can discover a changed API URL and fail with 400 if secrets are stored. Confirm the new API destination before updating with fresh credentials. A new spec can also trigger CLI checks for explicit headers.

**Command.** Check the executable, arguments and effective environment. Changing even a non-secret variable can require supplying secret variables again. Never send `****` to retain one across such a change.

`--dry-run` exercises CLI checks only. The service can still reject the write, including a 409 for per-user connections or a 400 for a default connection the caller cannot resolve. Get consent before clearing or replacing any connection or header.

## Other refusals

The other `mcp update` refusals and their fixes are in the troubleshooting guide: [Updates](troubleshooting-guide.md#updates), [Platform](troubleshooting-guide.md#platform) and [Input and payloads](troubleshooting-guide.md#input-and-payloads).
