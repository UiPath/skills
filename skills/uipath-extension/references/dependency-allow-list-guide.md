# Dependency Allow List Guide

A community node can merge only when its dependencies pass index policy. If a package needs approval, keep it in the node and open two pull requests when the user approves submission. The policy pull request requests approval for the package. The node pull request preserves the code the user built.

This guide covers a JavaScript node, which is what this skill builds.

## The Index

The `submit` command uses `UiPath/uipath-extensions` as `<INDEX>`. Use the same repository for policy reads, checks, clones and pull requests.

The allow list is `policy/allowed-dependencies.yaml` in `<INDEX>`. Read the live file. Do not quote a package count from memory.

## When to Use

- `validate` or `submit` reports `dependency "<NAME>" is not on the allow list`.
- `validate` or `submit` reports `dependency "<NAME>" needs a trusted @uipath publisher`.
- The task needs a library and the live list does not hold it.

A package passes when its name is on the list. An `@uipath/` package that is not on the list also passes when the publisher in the node's package name is in `policy/trusted-uipath-publishers.yaml`. Read both files before you call a package blocked.

Two cases need no policy pull request.

- The live list holds the package, but an older `validate` still reports it as not allowed. Its SDK copy of the list is older than the index. Upgrade `uip` if its bundled SDK stops `submit` on that miss.
- The error says `is an npm alias` or `is not a registry version range or dist-tag`. The version in `package.json` is the problem, not the list. Use a plain registry version.

## Prerequisites

`gh` must be installed and signed in with access to `<INDEX>`. If it is not, say so, tell the user to run `gh auth login`, and stop.

## Ask Once

Check each package's license on npm. Read open policy pull requests for the package and reuse one that targets `main` and whose diff covers the required policy changes.

When the user wants to submit, run the extension CLI’s `submit --dry-run --output json` on a developer machine with the intended arguments, including the security contact for a first registration. Show the node plan before asking. A live allow-list miss can fail `validate`. Use the `submit` dry run to check whether submission can proceed. If the dry run fails for another reason, resolve that failure before asking to submit the node. If the installed version blocks `submit` solely on the missing package, use a supported `uip` build whose `submit` reports the miss as a review finding.

Call `AskUserQuestion` once. Name the packages, their licenses, the node and `<INDEX>`. Explain that index CI may fail the node PR until the policy change reaches `main`. Offer these choices when the user wants to submit and the dry run succeeded.

1. Open or reuse the policy pull request and submit the node now (recommended).
2. Request the policy change only.
3. Write the logic without the package.
4. Stop.

If the user only asked to add or test a dependency, offer choices 2–4. If a policy pull request already exists, show its URL and use it for any approved submission. Approval of a policy-only request does not authorize node submission.

## Open the Policy Pull Request

For a new policy pull request, use these steps.

1. Run `gh api repos/<INDEX> --jq .permissions.push`. If it prints `false`, go to No Write Access.
2. Get a working copy of the index. Use a clone the user names. Otherwise run `gh repo clone <INDEX>` into a new temp folder, never into the project.
3. Branch from `origin/main`. Change only the files that the table names.
4. Commit as `chore(policy): allow <NAMES> for <NODE>`.
5. Open the pull request as a draft: `gh pr create --repo <INDEX> --draft --base main --title "chore(policy): allow <NAMES> for <NODE>" --body-file <BODY_FILE>`. Use the index pull request template and tick "Changes the policy files". The description names the node, says why no allowed package or plain code can do the job, and gives the license.
6. Tell the user that code owners review `policy/`, and ask them to check the diff and mark the pull request ready for review. Never merge, approve, or ping code owners.

| File | When |
|---|---|
| `policy/allowed-dependencies.yaml` | Always. Add each name, lowercase and sorted. |
| `policy/license-exempt-packages.yaml` | The license scan must skip the package. Add the exact `name@version`. |
| `tests/committed-policy.test.ts` | Only together with the row above. The test pins the exact content of that file. |
| `policy/trusted-uipath-publishers.yaml` | Not for an allowed `@uipath/` package. An entry trusts a publisher for packages that are not on the list. |

## Submit the Node While Policy Review Is Pending

If the user approved submission, run the previewed `submit` command without `--dry-run` as soon as you have the policy PR URL. Keep the dependency in the source, manifest and lockfile. `submit` opens or updates the node PR against `main` and returns its URL. Read the node PR description with `gh pr view <NODE_PR_URL> --json body --jq .body`. Keep its contents, append `Depends on <POLICY_PR_URL> for <PACKAGE_NAMES>` if that link is missing, and save it with `gh pr edit <NODE_PR_URL> --body-file <BODY_FILE>`. Show the user both URLs and say that the node PR needs a passing index gate run after the policy merges. If submission fails after the policy PR opens, report its URL and the failure. Reuse that policy PR on retry.

## After the Policy Merges

Once the package is on `main`, run `submit --dry-run` and get approval before submitting again under Critical Rule 7. The dry run should show an update of the existing node PR. Run the approved command as its author. It brings in `main` and starts a new gate run. Read the report for any remaining failure, including `dependency-tree` and `license-cve`.

## No Write Access

If `permissions.push` is `false`, or `submit` prints `you cannot push branches to <INDEX>`, send the user to `#feat-maestro-community-node` and stop. Do not try a fork, because index CI does not run for a fork. Never run `gh pr create` in this case.

## Orders That Fail

- A node pull request stacked on the policy branch fails, because the gate reads `policy/` from `main`.
- One pull request with both `policy/` files and a node folder fails, because the index accepts only `nodes/<PUBLISHER>/<NAME>/` in a node pull request.

The full procedure is in [Add a dependency](https://github.com/UiPath/uipath-extensions/blob/main/docs/CONTRIBUTING.md#add-a-dependency) in the index repository.
