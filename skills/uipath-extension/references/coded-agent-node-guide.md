# Coded Agent Node Guide

A coded agent node is a Python agent, made with `uip codedagent new`, that Maestro Flow calls as a node. The `uip extension` commands are the same as for a function node. This guide lists what differs. The Critical Rules of the skill still apply.

## Rules That Differ

- **The publisher is `uipath`.** The index accepts coded agent nodes only under the `uipath` publisher, so the identity is `uipath.<NAME>`.
- **The Python environment comes first.** `uip codedagent new` needs a virtual environment that holds an agent framework. The template's `main.py` imports the Bedrock and Vertex chat models, so install the framework with those extras, or `uip codedagent init` fails to import `main.py`.
- **The package is `pyproject.toml`, not `package.json`.** Adopt sets `[project].name` to `uipath-extensions.uipath.<NAME>`. `submit` reads the version from `[project].version`.
- **`uv.lock` must hold the renamed project.** The `uv-lockfile` gate needs the project in `uv.lock` once, as a local source, under its new name.
- **Never edit `entry-points.json` by hand.** Run `uip codedagent init` after every change to the agent's input or output, and it writes the file from the code.

## SKILL.md Sections That Differ

These parts of SKILL.md describe a function node. For a coded agent, read them as follows.

- **Critical Rule 3 and the `contract` gate (Workflow step 4).** A coded agent has no `defineFunction` and no `contract` gate. The `agent-shape` gate reads `operate.json` and `entry-points.json`, and `uip codedagent init` writes both from the input and output models in `main.py`.
- **Skipped gates (Workflow step 4).** A local `validate` runs `uv-lockfile`, `pack-options`, `agent-shape` and, on a newer `uip`, `license-file`. It skips `pypi-dependency-tree` and `package-id`, so `Data.Gates.Skipped` is 2. When `uip` cannot read the index through `gh`, `index-policy` and `publisher-rules` are skipped too, so the count is 4. The index CI runs all six gates.
- **Adopt deletes generated helper files (Workflow step 2).** SKILL.md says adopt never deletes a file. For a coded agent, adopt removes the copies of `AGENTS.md`, `CLAUDE.md` and the `.agent/` files that `uip codedagent init` wrote, when they match what `uipath` ships. It never removes a `.mermaid` diagram or a file the user changed. Show the removals with the plan.
- **Fixtures (Workflow step 4).** A coded agent takes no `fixtures/`. Its source folders are `src`, `maestro` and `assets`, so `submit` fails with `fixtures/ is not on the allow list`. Skip the fixtures step.
- **The version and `--bump` (Workflow step 5).** `submit` sends `[project].version` of `pyproject.toml`. `--bump` does not work for a coded agent yet. Set `[project].version`, run `uv lock`, then run `submit` without `--bump`.
- **Dependencies (What NOT to Do).** The npm allow list is for function nodes. An agent's dependencies are the packages in `uv.lock`: `uv-lockfile` needs each one from `https://pypi.org/simple`, with a wheel, and `pypi-dependency-tree` checks them against PyPI in the index CI. The agent framework, such as `uipath-langchain`, is fine.

## Workflow

1. For a coded agent the user already has (`pyproject.toml`, `uipath.json` and `main.py` from `uip codedagent new`), skip this step: activate its `.venv`, run `uip codedagent setup --force`, and go to step 2 in the project folder. Keep its `main.py` and do not run `uip codedagent new` there.

   For a new agent, create the environment and the project in an empty folder. `uip codedagent new` scaffolds into the current folder, so stay in it for the next steps. Ask the user for the framework with `AskUserQuestion` when the request does not name one. `uipath-langchain[bedrock,vertex]` is the default, and `uipath-llamaindex[bedrock,vertex]` is the other choice, with the same extras.

   ```bash
   uv venv
   source .venv/bin/activate
   uv pip install "uipath-langchain[bedrock,vertex]"
   uip codedagent setup --force
   uip codedagent new <NAME>
   ```

   `uip codedagent setup --force` makes the CLI find the Python of this `.venv`. Without it, a CLI that ran in another project can keep that project's cached Python and fail with `uipath executable not found`.

2. Write the entry points and the lock, then adopt. Preview first, as for a function (Critical Rule 5), then write after the user agrees.

   ```bash
   uip codedagent init
   uv lock
   uip extension init uipath.<NAME> --no-interactive --output json
   uip extension init uipath.<NAME> --yes --output json
   uv lock
   ```

   Run `uip codedagent init` and `uv lock` before the preview. On a fresh `uip codedagent new` project the preview otherwise stops with `ConfirmationRequired` and empty `writes`, and the `--yes` run then writes the adopt files and removes the generated helper files unseen. After them, the plan lists the adopt writes and the helper files it removes. Show both to the user.

   Run `uv lock` again right after `init --yes`. `init` renames the project after the lock was written, and an `init` from SDK 0.1.27 or older does not lock again, so `validate` then fails `uv-lockfile` with `uv.lock must hold the project "<PACKAGE_NAME>" once as a local source, found 0` and `pack-options` with `the packed uv.lock differs from the source uv.lock`. `validate` reports the SDK as `Data.GateLibraryVersion`. SDK 0.1.28 relocks by itself, and the extra `uv lock` changes nothing then.

3. Ask the user for the icon, the name and the description, as in Workflow step 3 of the skill. The template is `uipath-extensions.json`, and the icon is the PNG in the project's `assets` folder that `display.icon` names.

4. Write the agent in `main.py`. The input and output models are what Flow shows as the node's inputs and outputs. Give every field `Field(description=...)`. `uip codedagent init` copies it into `entry-points.json`, where Flow can read it as the field's help text. Then write the entry points again and try the agent on this machine.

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

   A `uip` without `run` (1.207.0 and older) takes `uip extension upload --run --input '<INPUT_JSON>' --output json` instead of the last two commands.

   `upload` puts `<VERSION>-dev.<TIMESTAMP>` in the personal workspace feed and creates the process `uipath__<NAME>__dev`. `run` starts that process as a job and waits for it. `Data.Job.Output` holds the agent's output.

   Studio Web treats any release of a `uipath-extensions.*` package as the installed node, the dev release included. Before the user installs the node from the catalog in the same workspace, offer to delete the dev process with `uip or processes delete <PROCESS_KEY> --folder-key <FOLDER_KEY> --yes`, and delete it only after the user agrees. The `upload` result holds the keys: `Data.ReleaseKey` is the dev process, `Data.StrayProcessKey` is a second process `upload` leaves named after the package, and `Data.FolderKey` is the workspace folder. Delete both processes.

6. Open the pull request, as in Workflow step 5 of the skill: `submit --dry-run` first, then `submit` after the user approves.

   ```bash
   uip extension submit --security-contact "<SECURITY_CONTACT_EMAIL>" --dry-run --output json
   ```

   When `uip codedagent init` wrote its helper files again after `init`, a `submit` on SDK 0.1.27 or older stops with `ConfirmationRequired`, because its adopt step plans to remove them. Show the user the plan, then repeat with `--yes`. SDK 0.1.28 leaves the files alone and does not ask.

## Common Failures

| Failure | Cause | Fix |
|---|---|---|
| `uip codedagent new` says no agent framework is installed | No virtual environment, or none with a framework | Run step 1 in the project folder |
| `uip codedagent new` says `Refusing to overwrite existing 'main.py'` | The folder already holds an agent | To keep that agent, skip `new` and follow the first paragraph of step 1. For a new agent, run step 1 in an empty folder |
| `uip codedagent init` fails importing `main.py` | The framework was installed without the `bedrock` and `vertex` extras | `uv pip install "uipath-langchain[bedrock,vertex]"` |
| `uv-lockfile` and `pack-options` fail in `validate` | `uv.lock` still names the project as it was before `init` | `uv lock`, then `validate` again |
| `submit` refuses `.python-version` | `uv init` wrote it, and the index does not take it | Delete `.python-version`; use `uv venv`, not `uv init` |
