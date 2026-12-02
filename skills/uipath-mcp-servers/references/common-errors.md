> when: acting on a failed `uip agenthub` command's error message

## Troubleshooting

- **``Payload keys differ from their fields only in case: …``** — rename each key as listed ([Rule 3](../SKILL.md#critical-rules)); keys copied from `mcp get` or `mcp-tools list` are PascalCase. **HTTP 400 on `create-resource` without `--description`** — pass `--description`.
- **`AgentHub requires a folder context. …`** — add a folder flag ([Folder Context](../SKILL.md#folder-context)). **`No folder named '<NAME>' was found.`** — a typo, or a personal workspace: pass its `Key` as `--folder-key`.
- **`'<INPUT>' resolves to the MCP server '<SLUG>', …`** — pass the stored `<SLUG>` ([Rule 1](../SKILL.md#critical-rules)); if `<INPUT>` is another server's slug, rename `<SLUG>` first. **HTTP 404 on a slug** — wrong folder, or not the slug ([Rules 1, 2](../SKILL.md#critical-rules)).
- **`--uri moves '<SLUG>' to another origin, …`** / **`--spec-url gives '<SLUG>' a new spec, …`** (or `The payload's …` for a `--file` / `--body`) — [Rule 10](../SKILL.md#critical-rules).
- **`This command requires a <EXPECTED_TYPE> MCP server; <SLUG> is <TYPE>.`** — the `mcp-tools` verb does not apply to that type. On `coded` / `command` / `remote` / `swagger`, run the `NextCommand` (`refresh-tools`). On `platform`, its `NextCommand` names `mcp-tools enable` without `--name` or the folder: add both.
- **`Platform MCP is not enabled on this tenant.`**, or HTTP 404 on `create platform` — the feature is off on this tenant: use another tenant or server type.
- **`<OPERATION> isn't supported on the connected environment.`** (`ErrorCode: not_supported`) — the environment does not offer it ([Rule 11](../SKILL.md#critical-rules), [Automation Suite](../SKILL.md#automation-suite)): tell the user, do not retry.
