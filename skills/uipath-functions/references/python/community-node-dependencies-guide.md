# Community Node Dependencies Guide

A Python function becomes a community Maestro node when the extension tooling adopts it (`uipath-extensions.json` at the project root). The index then adds three limits that an ordinary function does not have: no resource bindings, a source scan of vendor calls, and an allow list of PyPI packages.

## No Resource Bindings

Keep `bindings.json` at `"resources": []`. `uip extension validate` refuses any entry with `Python functions must have no resource bindings`. Take a connection as an input tagged `x-uipath-resource-kind: Connection` instead, as the workflow guide shows.

## Vendor Calls

Call a vendor only through `sdk().connections.execute_http` or `execute_activity` (SKILL.md Python Rule 9). The general Rule 4 exception, a direct call with a key from an Orchestrator asset, does not apply here. The `python-source-scan` gate in `@uipath/uipath-extensions-gates` (from the release that ships UiPath/uipath-extensions-sdk#169) rejects:

- `requests` and `httpx`, and `connections.retrieve_token`
- an `execute_http` url that is full or computed. Pass a literal path such as `"/v1/items"` or `f"/v1/items/{item_id}"`.
- an `execute_activity` object that is not a literal (`"tickets"`, `f"tickets/{id}"`), or that is the `http-request` passthrough
- either call used as a value, such as through a variable or `partial`. Call it directly.

## Packages

The index checks every PyPI package in `uv.lock` against an allow list. When a package is not on the list, ask the user once and do not stop.

`<INDEX>` is the repository that `submit --index` names, or `UiPath/uipath-extensions` when the flag is absent. Resolve it once and use it for every read, check, clone and pull request below, and for every `submit` run.

## The Python List Is CI-Only

The extension SDK reads no Python allow list locally. Its `validate` and `submit --dry-run` commands run in local mode and skip it. The first failure appears in the index CI, after the node pull request is open, as `dependency "<NAME>" is not on the allow list`. So check before `submit`.

The list is `policy/python-allowed-dependencies.yaml` in `<INDEX>`. Read the live file. It holds one `- <name>` line per package, and the rule covers transitive packages too.

## Pre-check

1. Note whether the package is already declared in `pyproject.toml`. That note decides what a decline undoes. If it is not declared, add it. Run `uv lock` and confirm the package is in `uv.lock`. A lock from before the edit hides the package and its new transitive packages. Do this before the pre-check and before you ask.
2. Save the list and compare it with the lock. This needs Python 3.11 or later and `gh` signed in with access to `<INDEX>`.

```bash
LIST=$(mktemp)
if gh api -X GET "repos/<INDEX>/contents/policy/python-allowed-dependencies.yaml" -H "Accept: application/vnd.github.raw" > "$LIST"; then
python3 - "$LIST" <<'PY'
import re, sys, tomllib
norm = lambda s: re.sub(r"[-_.]+", "-", s).lower()
item = re.compile(r"- +(['\"]?)([A-Za-z0-9](?:[A-Za-z0-9._-]*[A-Za-z0-9])?)\1(?: +#.*)?")
not_string = re.compile(r"(?i)true|false|null|yes|no|on|off|0x[0-9a-f]+|0o[0-7]+|[0-9][0-9_]*(?:\.[0-9_]*)?(?:e[-+]?[0-9]+)?")
allowed = set()
for line in open(sys.argv[1]):
    if not line.strip() or line.lstrip().startswith("#"):
        continue
    m = item.fullmatch(line.rstrip())
    if not m:
        sys.exit("unknown: the allow list is not a plain list of names")
    if not m.group(1) and not_string.fullmatch(m.group(2)):
        sys.exit("unknown: the allow list has an unquoted value that YAML reads as a boolean, null or number")
    allowed.add(norm(m.group(2)))
if not allowed:
    sys.exit("unknown: the allow list read as empty, so no package can be called missing")
lock = tomllib.load(open("uv.lock", "rb"))["package"]
pypi = {norm(p["name"]) for p in lock if p["source"].get("registry") == "https://pypi.org/simple"}
missing = sorted(pypi - allowed - {"uipath"})
if missing:
    print(*missing, sep="\n")
PY
else
echo "unknown: could not fetch the allow list"
fi
rm -f "$LIST"
```

The script prints each PyPI package in `uv.lock` that the list does not allow, and prints nothing when every package is allowed. `uipath` and the project root are exempt. If it prints `unknown: ...`, the policy could not be read or is not a plain list. Say so and do not call any package missing.

## Ask Once

Check each package's license on PyPI first. Then call `AskUserQuestion` once. The question names the package, the node, `<INDEX>` and the license. It says that a yes opens a draft pull request that adds the package to the allow list, and nothing more. The options are yes (recommended), write the logic without the package, and stop.

Open no pull request without a yes. A yes covers the policy pull request only. It is not the go-ahead for `submit`.

If `gh` or Python is not available, as in Studio Web, skip the pre-check and the question. Name the package, tell the user to run the pre-check and follow the On Yes and After the Merge steps on a developer machine, and do not offer the pull request.

If the user chose stop, undo only the edits you made in this attempt to `pyproject.toml` and `uv.lock`, and run `uv lock` again if you changed `pyproject.toml`. Keep every dependency that was already declared. If the package was already declared, leave it in place and say that the index check fails until the package is allowed or replaced.

If the user chose to write the logic without the package, remove the package and the code that uses it, and run `uv lock` again. That is the change they asked for, even when the package was already declared.

## On Yes

1. Run `gh api repos/<INDEX> --jq .permissions.push`. If it prints `false`, send the user to `#feat-maestro-community-node` and open no pull request.
2. Clone `<INDEX>` into a new temp folder, never into the project, and branch from `origin/main`. Change only the files that the table names.
3. Commit as `chore(policy): allow <NAMES> for <NODE>`.
4. Open the pull request as a draft: `gh pr create --repo <INDEX> --draft --base main --title "chore(policy): allow <NAMES> for <NODE>" --body-file <BODY_FILE>`. Use the index pull request template and tick "Changes the policy files". The description names the node, says why no allowed package or plain code can do the job, and gives each package's license, its runtime dependencies and whether its wheel holds compiled code.
5. Tell the user that code owners review `policy/`, and ask them to check the diff and mark the pull request ready for review. Then stop. Never merge, approve, or ping code owners.

| File | When |
|---|---|
| `policy/python-allowed-dependencies.yaml` | Always. Name every PyPI package in `uv.lock` that is missing, direct or not, lowercase and sorted. |
| `policy/python-import-aliases.yaml` | The import name differs from the package name, as `PIL` does for `pillow`. |
| `policy/python-license-exempt-packages.yaml` | The license scan must skip the package. Add the exact `name@version`. |
| `policy/python-license-overrides.yaml` | The PyPI release has no usable license metadata. Map the package name to its SPDX id. |
| `tests/committed-policy.test.ts` | Only together with the alias or exempt rows above. The test pins the exact content of those files. |

## After the Merge

Resume only when the user says the policy pull request merged, or when `gh pr view <NUMBER> --repo <INDEX> --json state --jq .state` prints `MERGED`. Run the pre-check again, then run `submit --dry-run`, show the result, and run `submit` after the user approves. This holds for a new node pull request and for one that is already open. For an open one the dry run prints `Action: update #<NUMBER>`, and `submit` must run as the author of that pull request.

A package that is allowed can still fail `pypi-dependency-tree` or `license-cve`. A node pull request stacked on the policy branch, or one pull request with both, fails. Do not try a fork, because index CI does not run for a fork.

The full procedure is in [Add a dependency](https://github.com/UiPath/uipath-extensions/blob/main/docs/CONTRIBUTING.md#add-a-dependency) in the index repository.
