> when: running any `uip agenthub mcp update`

## Updating Servers

`mcp update <SLUG>` reads the server, then sends that type's full update body. Scalar flags change only what they name and cannot be combined with `--file` / `--body`; a payload keeps or clears what it leaves out as the [payload table](updating-servers-guide.md#what-a-payload-keeps-or-clears) says, in camelCase, without `type`. Every type takes `--name`, `--description` and `--version`. A flag the type does not take is refused (`<FLAGS> apply only to <TYPES> servers; '<SLUG>' is a <TYPE> server.`, `applies` after a single flag), and so is `--service`.

| Type | Change it with |
|------|----------------|
| `uipath` | No other flag; the tools are kept. Change tools with `mcp-tools`: a payload `tools` list replaces them all ([guide](updating-servers-guide.md#uipath-servers)). |
| `coded` | `--process-key`; `folderKey` stays the server's own folder. |
| `command` | `--command`, `--arg` (replaces all arguments), `--env` (replaces all variables; [Rule 4](../SKILL.md#critical-rules)). |
| `remote` | `--uri`, `--header` (replaces all; [Rule 4](../SKILL.md#critical-rules)), `--use-relay` / `--no-use-relay`, `--connection-id <CONNECTION_ID>` or `--clear-connection` (with neither, the connection is kept). |
| `swagger` | `--spec-url` (downloads the spec again, regenerates the tools), `--header` (replaces all), `--use-relay` / `--no-use-relay`. |
| `platform` | `--tool` (replaces the whole selection), `--use-all-tools` / `--no-use-all-tools`; without them the selection and mode are kept. On an All tools server, `--tool` needs `--no-use-all-tools`. |
| `selfhosted`, `process-assistant` | Refused. |

Payload fields per type, the `uipath` tools list, masked values and moving a server to another host: [references/updating-servers-guide.md](updating-servers-guide.md).
