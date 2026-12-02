# Dependency Allow List Guide

A community node can depend only on packages that the index allow list holds. When a package is not on the list, do not stop and do not write around it on your own. Ask the user once, and on a yes open a policy pull request.

The allow list is a set of YAML files under `policy/` in the index repository `UiPath/uipath-extensions` (or the index that `submit --index` names). `policy/allowed-dependencies.yaml` is for JavaScript and `policy/python-allowed-dependencies.yaml` is for Python. Read the live file. Do not quote a package count from memory.

## When to Use

- `validate` or `submit` reports `dependency "<NAME>" is not on the allow list`.
- A Python function and the pre-check below finds a package that is not allowed.
- The task needs a library and the live list does not hold it.

A JavaScript package that the live list already holds, but that `validate` still blocks, is an old SDK copy. Upgrade the SDK and run `validate` again. Do not open a policy pull request for it.

## Prerequisites

`gh` must be installed and signed in with access to `UiPath/uipath-extensions`. If it is not, say so, tell the user to run `gh auth login`, and stop. A Python project needs a committed `uv.lock`. Without one, run `uv lock` first.

## Python Pre-check

`validate` and `submit --dry-run` run in local mode, and local mode does not read the Python allow list. Only the index CI does, after the node pull request is open. So run this before `submit`.

```bash
gh api -X GET repos/UiPath/uipath-extensions/contents/policy/python-allowed-dependencies.yaml -H "Accept: application/vnd.github.raw" | python3 -c 'import re,sys,tomllib;n=lambda s:re.sub(r"[-_.]+","-",s).lower();ok={n(l[2:].strip()) for l in sys.stdin if l.startswith("- ")};print(*sorted({n(p["name"]) for p in tomllib.load(open("uv.lock","rb"))["package"] if p["source"].get("registry")=="https://pypi.org/simple"}-ok-{"uipath"}),sep="\n")'
```

The command needs Python 3.11 or later. It prints each PyPI package in `uv.lock` that the list does not allow. The list applies to every PyPI package in the lock, so transitive packages count. `uipath` and the project root are exempt.

## Ask Once

Check the license of each package on PyPI or npm first. A license problem is also a `policy/` change, and the node pull request cannot carry it.

Then call `AskUserQuestion` once. The question names the package or packages, the node, and the license. It says what a yes does. A yes covers two actions. The skill opens a draft policy pull request to the index, and after that pull request merges it runs `submit` for the node.

Options, in this order:

1. Yes, open the policy pull request (recommended).
2. Write the logic without the package.
3. Stop.

A yes is the go-ahead that Critical Rule 7 asks for, because the question names the node pull request. Still run `submit --dry-run` and show the result before the real `submit`. Ask again only when the dry run differs from the question, for example another package or another node id.

## On Yes

1. Run `gh api repos/UiPath/uipath-extensions --jq .permissions.push`. If it prints `false`, go to No Write Access.
2. Get a working copy of the index. Use a clone the user names. Otherwise run `gh repo clone UiPath/uipath-extensions` into a new temp folder, never into the project.
3. Branch from `origin/main` and change only `policy/` files. Add each name to the list file, lowercase and sorted.
4. Commit as `chore(policy): allow <NAMES> for <NODE>`.
5. Open the pull request as a draft with the index pull request template. The description names the node, why no allowed package or plain code can do the job, and the license. For Python it also says whether the wheel is compiled.
6. Tell the user that code owners review `policy/` and that the next step is the merge. Never merge, approve, or ping code owners.

## After the Merge

If the node pull request does not exist, run `submit --dry-run` and then `submit`. If it exists, run `submit` again as its author. That adds a commit that brings in `main` and starts a new gate run.

Read the gate report. A package that is allowed can still fail `dependency-tree`, `pypi-dependency-tree` or `license-cve`. A package uploaded less than 14 days ago is a `review` finding, not a failure.

## No Write Access

If `permissions.push` is `false`, or `submit` prints `you cannot push branches to UiPath/uipath-extensions`, send the user to `#feat-maestro-community-node` and stop. Do not try a fork, because index CI does not run for a fork. Never run `gh pr create` in this case.

## Orders That Fail

- A node pull request stacked on the policy branch fails, because the gate reads `policy/` from `main`.
- One pull request with both `policy/` files and a node folder fails, because the index accepts only `nodes/<PUBLISHER>/<NAME>/` in a node pull request.

The index repository holds the full procedure in `docs/CONTRIBUTING.md`, section "Add a dependency". That section may not be merged yet, so this guide works without it.
