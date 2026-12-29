# Agent Gateway MCP Server Tools

Detail behind [Tools](../SKILL.md#tools-uip-agenthub-mcp-tools). Every verb taking `--mcp` needs the server's exact slug and folder ([Folder Context](../SKILL.md#folder-context)).

Apply by server type:

| Server type | Sections |
|-------------|----------|
| `uipath` | [Binding resources](#binding-resources-on-a-uipath-server), [Tool annotations](#tool-annotations), [Changing and removing tools](#changing-and-removing-tools-on-a-uipath-server), [Listing and reading](#listing-and-reading-tools-on-any-server) |
| `platform` | [Platform selection](#platform-selection-on-a-platform-server), [Listing and reading](#listing-and-reading-tools-on-any-server) |
| `coded`, `command`, `remote`, `swagger` | [Listing and reading](#listing-and-reading-tools-on-any-server) only: tools come from `refresh-tools` ([Rule 7](../SKILL.md#critical-rules)); no `mcp-tools` verb changes them |

## Binding resources on a `uipath` server

`create-resource` supports `--mcp <SLUG>`, `--name`, `--description`, `--category <CATEGORY>`, `--target-identifier <RESOURCE_ID>` or `--target-name <NAME>`, `--target-folder-key` / `--target-folder-path`, `--input-schema`, `--output-schema`, `--metadata`, `--file` / `--body`, `--dry-run`, and the server's folder. Each call creates one tool.

1. Discover targets: `uip agenthub mcp-tools candidates --category <CATEGORY> --name <SUBSTR> --output json`. It returns one page (`--limit`, default 50, and `--offset`). If `Total` exceeds `Count`, narrow with `--name` or page. Each `Items[]` row has `Id` (the `--target-identifier`), `Name`, `Description`, `Folder {Key, Name}`, `EntityType`, and `EntitySubType`. `candidates` is tenant-wide unless a folder flag narrows it. `--category agent` also lists conversational agents, which the service refuses as tools (`Conversational agents cannot be used as MCP tools: …`).
2. Create with `--target-identifier <RESOURCE_ID>` and the row's `Folder.Key` as `--target-folder-key`.

With scalar flags, always pass `--description` (otherwise the CLI sends an empty string, rejected by the service) and `--category` (otherwise `processType` is `resource`; `--target-name` requires it). `--name` falls back to `--target-name`.

No content flag (`--name`, `--description`, `--category`, `--target-name`, `--target-identifier`, `--input-schema`, `--output-schema`, `--metadata`) may accompany `--file` / `--body`, including on `create-raw` (`Use exactly one of --file, --body, or scalar options.`). `--target-folder-*` may accompany them and overrides the payload's `targetFolderKey`.

Target-folder precedence is explicit `--target-folder-path` / `--target-folder-key` (never both), then the `--target-name` candidate's folder, then the server folder. A `--file` / `--body` payload retains its own `targetFolderKey` (always set it) unless explicit `--target-folder-*` overrides it.

`--target-name <NAME>` resolves in the catalog within `--category`, searching only the specified `--target-folder-*` folder or otherwise the server folder. For another folder, pass that folder or use `--target-identifier`. An exact case-sensitive name wins; otherwise all catalog hits count, so one partial match binds silently—check `TargetIdentifier`. Several matches fail (`Ambiguous --target-name '<NAME>' (<N> matches). Pass --target-identifier <guid>.`, candidates in `Data.candidates`); no match fails (`No <CATEGORY> candidate matched name '<NAME>'.`).

`--metadata`, `--input-schema`, and `--output-schema` are optional JSON strings. Build each in a file and pass `--metadata "$(cat metadata.json)"`; do NOT assemble multi-KB JSON inline. Pass `--output-schema "{}"` when there are no response fields; an empty string fails with `Unexpected end of JSON input`.

`--file` / `--body` accept camelCase only: `type`, `name`, `mcpName`, `processType`, `description`, `targetIdentifier`, `targetFolderKey`, `inputSchema`, `outputSchema`, `metadata`, [`annotations`](#tool-annotations). Required fields are `type`, `name`, `processType`, `description`, `targetIdentifier`, and `targetFolderKey`, for example `{"type": 0, "name": "<NAME>", "processType": "agent", "description": "<DESCRIPTION>", "targetIdentifier": "<RESOURCE_ID>", "targetFolderKey": "<RESOURCE_FOLDER_KEY>"}`; `type` is 0; `targetIdentifier` and `targetFolderKey` are the candidate row's `Id` and `Folder.Key` (GUIDs); `processType` must match the resource's `--category` value (`automation`, `agent`, `agentic-process`, `api-workflow`), although the service does not validate it. `mcp-tools template resource` and `template raw` print this payload with `processType` `automation`; set `processType` and both ids and fill its empty `description`. A differently cased key such as `TargetIdentifier` is refused ([Rule 3](../SKILL.md#critical-rules)). `mcpName` is optional and defaults from `name`. `create-raw` ignores scalar flags and sends an empty body: use it only with `--file` / `--body`. `--continue-on-error` / `--fail-fast` are deprecated no-ops.

The result is the stored tool (`Id`, `McpName`, `TargetIdentifier`, `TargetFolderKey`, …).

## Tool annotations

On a `uipath` server, process and activity tools accept an optional `annotations` object alongside `description`. Keep activity configuration in `metadata`. Hints are advisory and never change permissions or guardrails. Never infer them from the tool's name, description or configuration.

First check `uip agenthub mcp create uipath --print-schema --output json` for `annotations` on the `tools` items. If absent, tell the user a CLI upgrade is needed before writing annotations or replacing the tool list. Older builds can silently drop them even when a dry run shows them.

Use `--file` or `--body`. For `mcp-tools create-resource` or `create-raw`, add `annotations` to the [tool payload](#binding-resources-on-a-uipath-server). For `mcp create uipath` or a deliberate [full replacement](updating-servers-guide.md#uipath-servers) with `mcp update`, put it on each applicable `tools[]` entry.

To edit one tool, run `uip agenthub mcp-tools get <TOOL_ID> --mcp <SLUG> --folder-path <FOLDER_PATH> --output json` first. The individual `PUT` **replaces the whole annotation object** when supplied. Include every field to keep. For example, if the publisher wants just a title and two hints, save this as `tool.json` and run `uip agenthub mcp-tools update <TOOL_ID> --mcp <SLUG> --folder-path <FOLDER_PATH> --file tool.json --output json`.

```json
{
  "annotations": {
    "title": "<DISPLAY_TITLE>",
    "readOnlyHint": true,
    "destructiveHint": false
  }
}
```

- `readOnlyHint`, `destructiveHint`, `idempotentHint` and `openWorldHint` are optional booleans. Keep explicit `false`. Leave undeclared hints absent.
- `title` accepts up to 4,000 characters. MCP `tools/list` shows it as both `title` and `annotations.title` without renaming the tool. With a blank or absent title, a resolved process uses its name for `annotations.title`.
- `{"annotations": {}}` clears all annotations. Omitting `annotations` or passing `null` on an individual update preserves them unless the target identifier or folder changes. Use only hints declared for the new target.
- Verify `Data.Annotations` in the tool result or with `mcp-tools get` after the write. For a server write, check `Data.Items[].Annotations` with `mcp-tools list`. Report any mismatch, including a missing `false`.

## Changing and removing tools on a `uipath` server

- Select by id (`mcp-tools update <TOOL_ID>`) or `--name <SUBSTR>`, never both. Name selection is case-insensitive substring matching; an exact case-sensitive name wins. Several matches without an exact one fail (`Found <N> matching tools.`, candidates in `Data.candidates`) unless `--allow-multiple`, which acts on every match.
- To edit a title or behavior hint, [read the current annotations first](#tool-annotations).
- `mcp-tools update` sends only supplied fields: `--rename`, `--description`, `--target-identifier`, `--target-folder-*`, `--input-schema`, `--output-schema`, `--metadata`, or `--file` / `--body`.
- `--rename` changes `Name`, not `McpName` (the MCP-client name). `type`, `processType`, and `mcpName` cannot be updated; delete and recreate the tool.
- A new `--target-identifier` without `--target-folder-*` sets `targetFolderKey` to the server folder; pass the target's folder when elsewhere. A `--target-folder-*` flag alone is not an update (`No input provided. …`); pass it with `--target-identifier`.
- After user confirmation, run `uip agenthub mcp-tools delete <TOOL_ID> --mcp <SLUG> --folder-path <FOLDER_PATH> --yes --output json` (several ids may follow). `--name <SUBSTR>` uses the same selection rules; with `--allow-multiple` it deletes every match. The command refuses without `--yes`, even with `--dry-run`, and stops at the first failed delete.

## Platform selection on a `platform` server

Run `uip agenthub mcp-tools enable --mcp <SLUG> --name <TOOL_NAME> --folder-path <FOLDER_PATH> --output json`; repeat `--name` or pass a JSON array of names with `--file` / `--body`. `disable` removes named tools and keeps the rest. Names come from `uip agenthub platform-tools list --service <SERVICE_NAME>`.

- On an All tools server, `enable` sends nothing and only checks names (`Tools not found on <SLUG>: <NAMES>.` otherwise). `disable` is refused (`<SLUG> exposes All tools, so a single tool cannot be disabled.`). First run `uip agenthub mcp update <SLUG> --no-use-all-tools --folder-path <FOLDER_PATH> --output json`; it keeps every current tool selected.
- On a curated server, undefined names fail, including with `--dry-run`: `enable` returns `Tools not found in service swagger: <NAMES>`, and `disable` returns `Tools not found in the <SERVICE_NAME> service: <NAMES>.` Disabling a defined but unselected name succeeds without changing anything. An empty name fails (`A tool name cannot be empty.`).
- Both operations return the server without its selection. Confirm with `uip agenthub mcp-tools list --mcp <SLUG> --folder-path <FOLDER_PATH> --output json`.

## Listing and reading tools on any server

- `mcp-tools list --mcp <SLUG>` supports `--name <SUBSTR>` and client-side `--limit` (default 50) / `--offset`. `Total` counts matches and `Count` printed rows; the list is complete only when equal. A nonexistent slug returns 404, not an empty list.
- On a `platform` server, `list` shows every service tool when All tools is enabled, otherwise the selection.
- `mcp-tools get <TOOL_ID> --mcp <SLUG>` reads one tool and ignores `--name`. `get --name <SUBSTR>` uses update's matching rules and fails on no match or several without an exact one (`Found <N> matching tools.`); with `--allow-multiple`, it returns every match as a list, including an empty list when none match. On `platform`, use `get --name`: tools are not stored, so `get <TOOL_ID>` returns 404.
- `mcp-tools get` without an id or `--name` is refused before any read.
