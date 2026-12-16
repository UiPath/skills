# Python function nodes

Use this path for a Python function with a job entry point. It requires neither an agent framework nor a JavaScript package.

1. Activate the project's virtual environment. For a new project, enter an empty directory, run `uv venv`, activate it and install `uipath` with `uv pip install uipath`. Check `uip function setup` uses that environment. Both Python tools share the interpreter binding.
2. Only for a new function run `uip function new <NAME> --language py`. It scaffolds into the current directory. Keep existing source when adopting. Define one function in `main.py` with typed input and output. Give input fields descriptions.
3. Run `uip function init --skip-solution-registration` and `uv lock` before the extension preview. Repeat discovery after schema changes. Preserve an existing solution binding. Never edit generated entry points by hand.
4. Follow the main approval workflow with the user's `<publisher>.<name>`. Check that `[project].authors` is populated for packing. Verify `[project].name` in `pyproject.toml`, the function kind and the renamed local project in `uv.lock`. Run `uv lock` to refresh a stale lock.
5. Run `uip function run <ENTRY_POINT> '{"message":"hello","repeat":2}'` with `main` as the entry point for the stock example. Expect the message twice on separate lines. Substitute the actual entry point and check the output for a custom function. Run top-level `test_*.py` and `*_test.py` scripts as scripts, as the index does. Include schema cases under `fixtures/` using the template's operation name, input and expected output. Test handler exceptions in Python code.
6. Check imports and locked packages against the index Python policies before submission, even when local validation passes. Return to the main workflow for validation and only the requested destination.
