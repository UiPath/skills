# Dependency Allow List Guide

A community node can depend only on packages that its index allows. When a package is not allowed, do not stop and do not write around it on your own. Ask the user once, and on a yes open a policy pull request.

This guide covers a JavaScript node, which is what this skill builds.

## The Index

`<INDEX>` is the repository that `submit --index` names, or `UiPath/uipath-extensions` when the flag is absent. Resolve it once, before anything else, and use it for every read, check, clone and pull request below, and for every `submit` run.

The allow list is `policy/allowed-dependencies.yaml` in `<INDEX>`. Read the live file. Do not quote a package count from memory.

## When to Use

- `validate` or `submit` reports `dependency "<NAME>" is not on the allow list`.
- `validate` or `submit` reports `dependency "<NAME>" needs a trusted @uipath publisher`.
- The task needs a library and the live list does not hold it.

A package passes when its name is on the list. An `@uipath/` package that is not on the list also passes when the publisher in the node's package name is in `policy/trusted-uipath-publishers.yaml`. Read both files before you call a package blocked.

Two cases need no policy pull request.

- The live list holds the package, but `validate` still reports it as not allowed. The SDK copy of the list is older than the index. An older SDK build stops `submit` on that miss, and a newer one reports it as a review finding and goes on. If `submit` stops, upgrade the SDK and run `validate` again.
- The error says `is an npm alias` or `is not a registry version range or dist-tag`. The version in `package.json` is the problem, not the list. Use a plain registry version.

## Prerequisites

`gh` must be installed and signed in with access to `<INDEX>`. If it is not, say so, tell the user to run `gh auth login`, and stop.

## Ask Once

Check the license of each package on npm first. A license problem is also a `policy/` change, and the node pull request cannot carry it.

Then call `AskUserQuestion` once. The question names the package or packages, the node, `<INDEX>` and the license. It says that a yes opens a draft policy pull request to `<INDEX>` and nothing more.

Options, in this order:

1. Yes, open the policy pull request (recommended).
2. Write the logic without the package.
3. Stop.

A yes covers the policy pull request only. It is not the go-ahead for `submit`. When the policy pull request has merged, `submit` follows Critical Rule 7 as it always does.

## On Yes

1. Run `gh api repos/<INDEX> --jq .permissions.push`. If it prints `false`, go to No Write Access.
2. Get a working copy of the index. Use a clone the user names. Otherwise run `gh repo clone <INDEX>` into a new temp folder, never into the project.
3. Branch from `origin/main`. Change only the files that the table names.
4. Commit as `chore(policy): allow <NAMES> for <NODE>`.
5. Open the pull request as a draft: `gh pr create --repo <INDEX> --draft --base main --title "chore(policy): allow <NAMES> for <NODE>" --body-file <BODY_FILE>`. Use the index pull request template and tick "Changes the policy files". The description names the node, says why no allowed package or plain code can do the job, and gives the license.
6. Tell the user that code owners review `policy/`, and ask them to check the diff and mark the pull request ready for review. Then stop. Never merge, approve, or ping code owners.

| File | When |
|---|---|
| `policy/allowed-dependencies.yaml` | Always. Add each name, lowercase and sorted. |
| `policy/license-exempt-packages.yaml` | The license scan must skip the package. Add the exact `name@version`. |
| `tests/committed-policy.test.ts` | Only together with the row above. The test pins the exact content of that file. |
| `policy/trusted-uipath-publishers.yaml` | Not for an allowed `@uipath/` package. An entry trusts a publisher for packages that are not on the list. |

## After the Merge

Resume only when the user says the policy pull request merged, or when `gh pr view <NUMBER> --repo <INDEX> --json state --jq .state` prints `MERGED`.

Then run `submit --dry-run`, show the result, and run `submit` after the user approves (Critical Rule 7). This holds for a new node pull request and for one that is already open. For an open one the dry run prints `Action: update #<NUMBER>`, and the real `submit`, run as the author of that pull request, adds a commit that brings in `main` and starts a new gate run.

Read the gate report. A package that is allowed can still fail `dependency-tree` or `license-cve`.

## No Write Access

If `permissions.push` is `false`, or `submit` prints `you cannot push branches to <INDEX>`, send the user to `#feat-maestro-community-node` and stop. Do not try a fork, because index CI does not run for a fork. Never run `gh pr create` in this case.

## Orders That Fail

- A node pull request stacked on the policy branch fails, because the gate reads `policy/` from `main`.
- One pull request with both `policy/` files and a node folder fails, because the index accepts only `nodes/<PUBLISHER>/<NAME>/` in a node pull request.

The full procedure is in [Add a dependency](https://github.com/UiPath/uipath-extensions/blob/main/docs/CONTRIBUTING.md#add-a-dependency) in the index repository.
