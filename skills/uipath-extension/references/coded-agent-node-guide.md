# Python coded agent nodes

Use the author's `<publisher>.<name>`. The community index accepts third-party agent publishers. The `uipath` namespace requires write access. An agent must be non-conversational with `contentType` set to `agent`, `targetRuntime` set to `python` and one agent entry point with object input and output schemas.

## Prepare the agent

For an existing project, activate its virtual environment and preserve `main.py` and its framework. Run `uip codedagent setup --force` to bind this environment if the CLI cached another project's interpreter. Never run `new` in an existing agent folder.

For a new agent, confirm the framework if unspecified. The LangGraph example below includes the Bedrock and Vertex imports used by its scaffold. For LlamaIndex use `uipath-llamaindex[bedrock,vertex]` instead. Run in an empty folder. The scaffold uses the current directory.

```bash
uv venv
source .venv/bin/activate
uv pip install "uipath-langchain[bedrock,vertex]"
uip codedagent setup --force
uip codedagent new '<NAME>'
```

Give model fields `Field(description=...)` help text. Use `uip codedagent init` after input or output changes to regenerate entry points. Never edit `entry-points.json` directly.

## Preview and verify

1. Run `uip codedagent init` and `uv lock` before the adoption preview. Otherwise the preview can return `ConfirmationRequired` without listing writes or removals.
2. Follow the main adoption workflow. Include `Data.Removes` in the plan. Adoption may remove unchanged generated copies of `AGENTS.md`, `CLAUDE.md` and `.agent/` files. Stop if any user edits would be lost. Never delete a diagram or user guidance to make a check pass.
3. Check that `[project].authors` is populated for packing. Verify `[project].name` in `pyproject.toml` is `uipath-extensions.<publisher>.<name>`. Run `uv lock` after the rename. The lock must include exactly one local project under its normalized new name. Check PyPI sources and wheel availability. The index checks the dependency tree separately. The npm allow list and function fixtures do not apply to agents. Do not add `fixtures/`.
4. Run discovered pytest cases, preferably with a fake model for local behavior tests. For an authorized, safe run use `uip codedagent run <ENTRY_POINT> '<INPUT_JSON>'` and check the actual output. The scaffold can invoke an external model. Report skipped calls. If discovery recreates helper files, inspect pack exclusions and any new adoption plan before proceeding.
5. Return to the main validation and destination steps. A passing local check can still need manual review in the index. Inspect any rejected files such as `.python-version`. Add the file name to `packOptions.filesExcluded` in `uipath.json` and delete it only with the user's approval.

## Dev workspace cleanup

A dev process can make Studio Web show the node as installed. Before a catalog install in that workspace, inspect the upload result for `Data.FolderKey`, `Data.ReleaseKey` and an optional `Data.StrayProcessKey`. Verify each belongs to this dev upload. Only after approval for the exact processes run `uip or processes delete <PROCESS_KEY> --folder-key <FOLDER_KEY> --yes` for each approved key.
