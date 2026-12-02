# Coded Agent Node Guide

A coded agent node is a Python agent, made with `uip codedagent new`, that Maestro Flow calls as a node. The `uip extension` commands are the same as for a function node. This guide lists what differs. The Critical Rules of the skill still apply.

## Rules That Differ

- **The publisher is `uipath`.** The index accepts coded agent nodes only under the `uipath` publisher, so the identity is `uipath.<NAME>`.
- **The Python environment comes first.** `uip codedagent new` needs a virtual environment that holds an agent framework. The template's `main.py` imports the Bedrock and Vertex chat models, so install the framework with those extras, or `uip codedagent init` fails to import `main.py`.
- **The package is `pyproject.toml`, not `package.json`.** Adopt sets `[project].name` to `uipath-extensions.uipath.<NAME>`. `submit` reads the version from `[project].version`.
- **`uv.lock` must hold the renamed project.** The `uv-lockfile` gate needs the project in `uv.lock` once, as a local source, under its new name.
- **Never edit `entry-points.json` by hand.** Run `uip codedagent init` after every change to the agent's input or output, and it writes the file from the code.

## Workflow

1. Create the environment and the project in an empty folder. Ask the user for the framework with `AskUserQuestion` when the request does not name one. `uipath-langchain` is the default, and `uipath-llamaindex` is the other choice.

   ```bash
   uv venv
   source .venv/bin/activate
   uv pip install "uipath-langchain[bedrock,vertex]"
   uip codedagent new <NAME>
   ```

2. Adopt it. Preview first, as for a function (Critical Rule 5), then write after the user agrees. Adopt runs `uip codedagent init` when `uipath.json` or `entry-points.json` is missing.

   ```bash
   uip extension init uipath.<NAME> --no-interactive --output json
   uip extension init uipath.<NAME> --yes --output json
   uv lock
   ```

   Run `uv lock` right after `init`. `init` renames the project after the lock was written, and an `init` from SDK 0.1.25 or older does not lock again, so `validate` then fails `uv-lockfile` with `uv.lock must hold the project "<PACKAGE_NAME>" once as a local source, found 0` and `pack-options` with `the packed uv.lock differs from the source uv.lock`. A later `init` relocks by itself, and the extra `uv lock` changes nothing then.

3. Ask the user for the icon, the name and the description, as in Workflow step 3 of the skill. The template is `uipath-extensions.json`, and the icon is the PNG in the project's `assets` folder that `display.icon` names.

4. Write the agent in `main.py`. The input and output models are what Flow shows as the node's inputs and outputs. Then write the entry points again and try the agent on this machine.

   ```bash
   uip codedagent init
   uip codedagent run <ENTRY_POINT> '<INPUT_JSON>'
   ```

   `uip codedagent init` also writes `AGENTS.md`, `CLAUDE.md`, a `.agent/` folder and `<ENTRY_POINT>.mermaid` for coding tools. Leave them. Adopt lists their names in `packOptions.filesExcluded` of `uipath.json`, and `submit` and `upload` never send them.

5. Check the project, then try it on the tenant.

   ```bash
   uip extension validate --output json
   uip extension upload --output json
   uip extension run --input '<INPUT_JSON>' --output json
   ```

   `upload` puts `<VERSION>-dev.<TIMESTAMP>` in the personal workspace feed and creates the process `uipath__<NAME>__dev`. `run` starts that process as a job and waits for it. `Data.Job.Output` holds the agent's output.

   Studio Web treats any release of a `uipath-extensions.*` package as the installed node, the dev release included. Before the user installs the node from the catalog in the same workspace, offer to delete the dev process with `uip or processes delete <PROCESS_KEY> --folder-key <FOLDER_KEY> --yes`, and delete it only after the user agrees.

6. Open the pull request, as in Workflow step 5 of the skill: `submit --dry-run` first, then `submit` after the user approves.

   ```bash
   uip extension submit --security-contact "<SECURITY_CONTACT_EMAIL>" --dry-run --output json
   ```

   When `uip codedagent init` wrote its helper files again after `init`, an SDK 0.1.25 `submit` stops with `ConfirmationRequired`, because its adopt step plans to remove them. Show the user the plan, then repeat with `--yes`. A later SDK leaves the files alone and does not ask.

## Common Failures

| Failure | Cause | Fix |
|---|---|---|
| `uip codedagent new` says no agent framework is installed | No virtual environment, or none with a framework | Run step 1 in the project folder |
| `uip codedagent init` fails importing `main.py` | The framework was installed without the `bedrock` and `vertex` extras | `uv pip install "uipath-langchain[bedrock,vertex]"` |
| `uv-lockfile` and `pack-options` fail in `validate` | `uv.lock` still names the project as it was before `init` | `uv lock`, then `validate` again |
| `submit` refuses `.python-version` | `uv init` wrote it, and the index does not take it | Delete `.python-version`; use `uv venv`, not `uv init` |
