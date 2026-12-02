# Community Node Dependencies Guide

A Python function becomes a community Maestro node when the extension tooling adopts it. The index checks every PyPI package in `uv.lock` against an allow list. When a package is not on the list, ask the user once and do not stop.

## The Python List Is CI-Only

The extension SDK reads no Python allow list locally. Its `validate` and `submit --dry-run` commands run in local mode and skip it. The first failure appears in the index CI, after the node pull request is open, as `dependency "<NAME>" is not on the allow list`. So check before `submit`.

The list is `policy/python-allowed-dependencies.yaml` in `UiPath/uipath-extensions`. Read the live file. It holds one `- <name>` line per package, and the rule covers transitive packages too. This command prints each PyPI package in `uv.lock` that the list does not allow. It needs Python 3.11 or later and `gh` signed in with access to the index.

```bash
gh api -X GET repos/UiPath/uipath-extensions/contents/policy/python-allowed-dependencies.yaml -H "Accept: application/vnd.github.raw" | python3 -c 'import re,sys,tomllib;n=lambda s:re.sub(r"[-_.]+","-",s).lower();ok={n(l[2:].strip()) for l in sys.stdin if l.startswith("- ")};print(*sorted({n(p["name"]) for p in tomllib.load(open("uv.lock","rb"))["package"] if p["source"].get("registry")=="https://pypi.org/simple"}-ok-{"uipath"}),sep="\n")'
```

Run `uv lock` first when the project has no `uv.lock`.

## Ask Once

Check each package's license on PyPI first. Then call `AskUserQuestion` once. The question names the package, the node and the license. It says that a yes opens a draft pull request that adds the package to the allow list, and that `submit` for the node runs after that pull request merges. The options are yes (recommended), write the logic without the package, and stop.

Open no pull request without a yes. After a yes, the pull request changes only `policy/` files. Code owners review it, and the skill never merges, approves or pings them. A node pull request stacked on the policy branch, or one pull request with both, fails. A package that is allowed can still fail `pypi-dependency-tree` or `license-cve`.

If `gh api repos/UiPath/uipath-extensions --jq .permissions.push` prints `false`, send the user to `#feat-maestro-community-node` and open no pull request. The full procedure is in `docs/CONTRIBUTING.md`, section "Add a dependency", in `UiPath/uipath-extensions`. That section may not be merged yet, so this guide works without it.
