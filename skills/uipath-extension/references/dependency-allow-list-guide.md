# Function dependency allow lists

Use the live [index policy](https://github.com/UiPath/uipath-extensions/tree/main/policy) and [dependency procedure](https://github.com/UiPath/uipath-extensions/blob/main/docs/CONTRIBUTING.md#add-a-dependency). The official index is `UiPath/uipath-extensions`. Check `uip extension submit --help` before assuming a custom destination is supported. If the requested index cannot be selected, stop and explain. Never silently target another repository.

## Triage

- For JS/TS check `policy/allowed-dependencies.yaml`. An unlisted `@uipath/` package can also pass for publishers in `policy/trusted-uipath-publishers.yaml`. Check both before reporting a block. An npm alias or non-registry version error requires a proper registry version, not a policy change.
- For Python functions check all direct and transitive PyPI packages in `uv.lock` except `uipath` against `policy/python-allowed-dependencies.yaml`. Check `python-allowed-stdlib.yaml`, `python-banned-apis.yaml` and `python-import-aliases.yaml` for imports. A local pass may omit these checks. Coded agents have separate dependency gates.
- If the live list already allows a package, check the selected index, skipped policy reads and bundled gate version. Refresh the CLI if stale, then validate again. Avoid duplicate policy PRs. If access is unavailable, report what could not be verified.

## Ask once

For a check only, report the blocked packages and stop. Otherwise check each license on npm or PyPI. Ask once for all blocked packages, naming the node, packages, licenses and repository. Offer a draft policy PR, implementation without the packages, or stopping. Respect a refusal. Approval covers only that policy PR.

## Approved policy PR

1. Check `gh api repos/UiPath/uipath-extensions --jq .permissions.push`. Without push access, ask the index maintainers for the policy change and stop. The node submission fork workflow does not authorize a policy change.
2. Use a separate checkout outside the node project and branch from the index default branch. Never mix policy changes with a node PR.
3. Edit only the relevant lists. Keep package names normalized and sorted. Add Python aliases when import and package names differ. For an install-script exception use `policy/install-script-exempt-packages.yaml`. License exceptions use `policy/license-exempt-packages.yaml` or `policy/python-license-exempt-packages.yaml`. Missing PyPI metadata may require `policy/python-license-overrides.yaml`. Review any exception separately, use exact package versions for exemptions and update `tests/committed-policy.test.ts` for pinned policies. Never broaden publisher trust to allow one package.
4. Use `chore(policy): allow <NAMES> for <NODE>` for the commit and draft PR title. Follow the index PR template, select the policy change and explain the need, alternatives and licenses. Share the diff and stop for owner review. Never merge or approve it yourself.
5. Wait for the policy PR to merge into the default branch. Then revalidate. For a requested node PR follow the main submission approval steps, including a fresh dry run even when updating an existing PR. Check dependency-tree and license findings in index CI.
