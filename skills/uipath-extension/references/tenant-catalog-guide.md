# Tenant catalog

Find community nodes in the active tenant and manage their installations. These commands need a login and no local project. Check `uip extension --help` first. An older CLI lacks them, and `install` arrived after the other five. If a verb is missing, say so and stop. Never substitute another verb for it.

## Confirm the target

Run `uip login status --output json` and show the organization and tenant before any change. The commands use the signed-in tenant and accept no `--tenant` option. To use another tenant the user runs `uip login tenant set <tenant-name>`. Never switch it for them.

## Read

| Goal | Command |
|---|---|
| Find nodes | `uip extension search "<keyword>" [--kind <kind>] --output json` |
| Inspect one node | `uip extension view <node-id> --output json` |
| Find newer releases | `uip extension outdated [--kind <kind>] --output json` |

`<kind>` is `function`, `agent` or `connector`. Omit the keyword to list every node. It matches as one phrase, so try a shorter word before reporting no match. `<node-id>` is the `Id` (`publisher/name`) or the `Package` from search. Each row has `Id`, `Package`, `Publisher`, `Kind`, `InstalledVersion` and `LatestVersion`. `outdated` adds `Major`.

- A null `InstalledVersion` means the tenant has no install record. A null `LatestVersion` means the catalog no longer lists the node.
- An install record covers the tenant and does not name its owner. A function or agent record can belong to another user, so it does not prove the caller has the node. A connector record applies to the whole tenant and can remain after the connector is removed in Integration Service.
- The service keeps older records after an upgrade. `search` lists each one. `view`, `outdated` and changes use the highest version per package.
- An empty `Data` array is a valid answer. For `search` report no match. For `outdated` report that no tenant record is behind the catalog. The caller's own copy can still be older, and delisted nodes are not listed.

## Change

Every change needs explicit approval for that node, version and tenant. Show the `view` result and the exact command first. `--yes` records that approval, so never add it on your own. Without `--yes` the command exits 1 and sends nothing.

| Goal | Command |
|---|---|
| Install a node, with or without an install record | `uip extension install <node-id> [--version <version>] --yes --output json` |
| Move to a newer version | `uip extension upgrade <node-id> [--version <version>] --yes --output json` |
| Remove a function or agent | `uip extension uninstall <node-id> --yes --output json` |

- `install` uses the latest catalog version unless `--version` is set. Use it when `InstalledVersion` is null, or when another user holds the latest version and `upgrade` finds nothing newer.
- Never pass a `--version` lower than `InstalledVersion`. A current CLI rejects it. An older CLI sends it, and the service then moves the caller's function or agent to the lower version while `view` still shows the higher record.
- `upgrade` needs an install record and a newer version. Without a record it fails and names `install`.
- Before asking for approval, compare the major version of `InstalledVersion` with the target. `view` has no `Major` field, and `--version` skips the CLI's own major stop. If the target major is higher, tell the user the change can break flows that use the node. Then pass the approved version with `--version`.
- A matching major does not prove the change is safe for the caller, because the record can belong to another user. Before an `install` or `upgrade` of a function or agent over an existing record, ask which version the user has now. If it has a lower major or they do not know, give the same warning.
- Function and agent changes apply to the caller's personal workspace. Connector installs and upgrades apply to the whole tenant, so get approval for that scope. `uninstall` rejects connectors. Tell the user to remove a connector on the Integration Service page of the tenant.
- `uninstall` removes every version from the caller's workspace only. Another user's record stays, so `view` can still show an installed version afterwards. Report that as expected.

## Read the result

A success has `Confirmed: true`, `Status`, `PreviousVersion`, `InstalledVersion` and `TargetScope` (`PersonalWorkspace` or `Tenant`). `Status` is `installed` or `already-installed` for an install or upgrade, and `uninstalled` or `not-installed` for an uninstall. `already-installed` means the feed or tenant already held that version. The caller's process can still have been created or moved to it, so do not report that nothing changed. `PreviousVersion` describes the tenant record and is null on a first install.

| Outcome | Action |
|---|---|
| `ErrorCode: confirmation_required` | Approval is missing. Show the plan and wait. |
| Message says the change may have applied, or HTTP 5xx on a change | The result is unknown, even when `Retry` says `RetryLater`. Run `view`. It proves the change only if the version differs from the one shown before. Otherwise ask the user to check the node in Studio Web. Get approval before any retry. |
| HTTP 422 on a change | A step failed, and earlier steps may have applied. Report the reason in `Message`, such as no personal workspace, running jobs or no permission to import connectors. If it says the install may still finish, wait a minute and treat the result as unknown. If it says to try again, wait a minute, get approval and repeat the same command once. Otherwise do not retry until the cause is fixed. |
| HTTP 404 on an install or upgrade | The catalog does not list that package or version. Report it and offer `LatestVersion` if it is set. Never guess another version. |
| `A major upgrade may break flows` | Nothing was sent. Warn the user and get approval for that exact version, then pass it with `--version`. A `--yes` command in `Instructions` is not approval. |
| `No installation found` | For `upgrade` on a catalog node propose `install` and get approval for it. Otherwise recheck the id with `search`. |
| `not found in the catalog` | The node has no catalog entry and no install record. After an uninstall of a delisted node this is expected. Otherwise recheck the id with `search`. |
| `lower than the installed version` | Report that the CLI refuses a version below the highest tenant record, which can belong to another user. Never uninstall to get around it. Another user's record keeps the refusal in place, and the caller loses the node. |
| `Expected a newer semantic version` | If `LatestVersion` is null and no version was passed, the catalog no longer lists the node. Report it and stop. Otherwise the tenant record is already at or above the target. Report it. If the user still needs the node in their own workspace, propose `install` and get approval for it. |
| `No catalog version found` | The catalog lists no version of this node. Report it and stop. Do not pass `--version` as the message suggests. |
| `ErrorCode: not_supported`, or HTTP 404 on a read (older CLI) | This environment has no community node catalog. Report it and stop. |
| `ErrorCode: authentication_required` or HTTP 401 | Ask the user to run `uip login`. |
| `ErrorCode: permission_denied` or HTTP 403 | Tenant permissions or node policy block the request. A new login does not fix it, even though `Result` is `AuthenticationError`. Report `Message`. Never try another tenant or version to get around it. |

After a successful change report `InstalledVersion`, `Status` and `TargetScope` from its result. Then run `view` again. It shows the highest tenant record, which can differ from the caller's copy.
