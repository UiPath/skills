# Community Node Dependencies Guide

A Python function becomes a community Maestro node when the extension tooling adopts it. The index checks every PyPI package in `uv.lock` against an allow list. When a package needs approval, the policy PR and the node PR can be open at the same time.

The `submit` command uses `UiPath/uipath-extensions` as `<INDEX>`. Use the same repository for policy reads, checks, clones and pull requests.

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

Check each package's license on PyPI. Look for an open policy PR targeting `main` whose diff covers the missing packages and reuse it. When the user wants to submit, run the extension CLI’s `submit --dry-run --output json` on a developer machine with the intended arguments, including the security contact for a first registration. Show the plan before asking. Resolve any dry-run failure before asking to submit the node.

Ask once with `AskUserQuestion`. Name the packages, their licenses, the node and `<INDEX>`. Explain that index CI may fail the node PR until the policy change reaches `main`. Offer to open or reuse the policy PR and submit now, request policy only, write the logic without the package, or stop. If the user only asked to add or test a package, offer only the latter three. If the policy PR already exists, show its URL and use it for any approved submission. Policy-only approval does not authorize node submission.

If the user chose stop, undo only the edits you made in this attempt to `pyproject.toml` and `uv.lock`, and run `uv lock` again if you changed `pyproject.toml`. Keep every dependency that was already declared. If the package was already declared, leave it in place and say that the index check fails until the package is allowed or replaced.

If the user chose to write the logic without the package, remove the package and the code that uses it, and run `uv lock` again. That is the change they asked for, even when the package was already declared.

## Open the Policy Pull Request

For a new policy pull request, use these steps.

1. Run `gh api repos/<INDEX> --jq .permissions.push`. If it prints `false`, send the user to `#feat-maestro-community-node` and open no pull request.
2. Clone `<INDEX>` into a new temp folder, never into the project, and branch from `origin/main`. Change only the files that the table names.
3. Commit as `chore(policy): allow <NAMES> for <NODE>`.
4. Open the pull request as a draft: `gh pr create --repo <INDEX> --draft --base main --title "chore(policy): allow <NAMES> for <NODE>" --body-file <BODY_FILE>`. Use the index pull request template and tick "Changes the policy files". The description names the node, says why no allowed package or plain code can do the job, and gives each package's license, its runtime dependencies and whether its wheel holds compiled code.
5. Tell the user that code owners review `policy/`, and ask them to check the diff and mark the pull request ready for review. Never merge, approve, or ping code owners.

| File | When |
|---|---|
| `policy/python-allowed-dependencies.yaml` | Always. Name every PyPI package in `uv.lock` that is missing, direct or not, lowercase and sorted. |
| `policy/python-import-aliases.yaml` | The import name differs from the package name, as `PIL` does for `pillow`. |
| `policy/python-license-exempt-packages.yaml` | The license scan must skip the package. Add the exact `name@version`. |
| `policy/python-license-overrides.yaml` | The PyPI release has no usable license metadata. Map the package name to its SPDX id. |
| `tests/committed-policy.test.ts` | Only together with the alias or exempt rows above. The test pins the exact content of those files. |

## Submit the Node While Policy Review Is Pending

If the user approved submission, run the previewed `submit` command without `--dry-run` as soon as you have the policy PR URL. Keep the dependency in the source, `pyproject.toml` and `uv.lock`. `submit` opens or updates a separate node PR against `main`. Preserve its description and add `Depends on <POLICY_PR_URL> for <PACKAGE_NAMES>` once. Show both URLs and say the node PR needs a passing gate run after policy merges. If submission fails, report its error and reuse the policy PR on retry.

## After the Policy Merges

Run the pre-check again once the policy change reaches `main`. Preview the update with `submit --dry-run` and get the user's approval before running `submit` again as the node PR's author. It brings in `main` and starts a new gate run. Check the report for any remaining failure, including `pypi-dependency-tree` and `license-cve`.

The full procedure is in [Add a dependency](https://github.com/UiPath/uipath-extensions/blob/main/docs/CONTRIBUTING.md#add-a-dependency) in the index repository.
