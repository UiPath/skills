# Tenant catalog

Find community nodes in the active tenant and manage their installations. These commands need a login and no local project. Check `uip extension --help` first. An older CLI lacks them, and `install` arrived after the other five. If a verb is missing, say so and stop. Never substitute another verb for it.

## Confirm the target

Run `uip login status --output json` and show the organization and tenant before any change. The commands use the signed-in tenant and accept no `--tenant` option. To use another tenant the user runs `uip login tenant set <tenant-name>`. Never switch it for them.

## Read

| Goal | Command |
|---|---|
| Find nodes | `uip extension search [keyword] [--kind function\|agent\|connector] --output json` |
| Inspect one node | `uip extension view <node-id> --output json` |
| Find newer releases | `uip extension outdated [--kind <kind>] --output json` |

`<node-id>` is the `Id` (`publisher/name`) or the `Package` from search. Each row has `Id`, `Package`, `Publisher`, `Kind`, `InstalledVersion` and `LatestVersion`. `outdated` adds `Major`.

- A null `InstalledVersion` means the tenant has no install record. A null `LatestVersion` means the catalog no longer lists the node.
- An install record covers the tenant and does not name its owner. It can belong to another user, so it does not prove the caller has the node.
- The service keeps older records after an upgrade. `search` lists each one. `view`, `outdated` and changes use the highest version per package.
- An empty `Data` array is a valid answer. Report it as no match.

## Change

Every change needs explicit approval for that node, version and tenant. Show the `view` result and the exact command first. `--yes` records that approval, so never add it on your own. Without `--yes` the command exits 1 and sends nothing.

| Goal | Command |
|---|---|
| Install a node, with or without an install record | `uip extension install <node-id> [--version <version>] --yes --output json` |
| Move to a newer version | `uip extension upgrade <node-id> [--version <version>] --yes --output json` |
| Remove a function or agent | `uip extension uninstall <node-id> --yes --output json` |

- `install` uses the latest catalog version unless `--version` is set. Use it when `InstalledVersion` is null, or when another user holds the latest version and `upgrade` finds nothing newer.
- Never pass a `--version` lower than `InstalledVersion`. The service does not downgrade a node. A current CLI rejects that request, and an older one reports a success that did not happen.
- `upgrade` needs an install record and a newer version. Without a record it fails and names `install`.
- Before asking for approval, compare the major version of `InstalledVersion` with the target. `view` has no `Major` field, and `--version` skips the CLI's own major stop. If the target major is higher, tell the user the change can break flows that use the node. Then pass the approved version with `--version`.
- A matching major does not prove the change is safe for the caller, because the record can belong to another user. Before an `install` over an existing record, ask which version the user has now. If it has a lower major or they do not know, give the same warning.
- Function and agent changes apply to the caller's personal workspace. Connector installs and upgrades apply to the whole tenant, so get approval for that scope. `uninstall` rejects connectors. Tell the user to remove a connector on the Integration Service page of the tenant.
- `uninstall` removes every version from the caller's workspace only. Another user's record stays, so `view` can still show an installed version afterwards. Report that as expected.

## Read the result

A success has `Confirmed: true`, `Status`, `PreviousVersion`, `InstalledVersion` and `TargetScope` (`PersonalWorkspace` or `Tenant`). `Status` is `installed` or `already-installed` for an install or upgrade, and `uninstalled` or `not-installed` for an uninstall. `PreviousVersion` describes the tenant record and is null on a first install.

| Outcome | Action |
|---|---|
| `ErrorCode: confirmation_required` | Approval is missing. Show the plan and wait. |
| Message says the change may have applied | The service gave no clear answer. Run `view` before any retry. Never repeat the change blindly. |
| `No installation found` | For `upgrade` on a catalog node use `install`. Otherwise recheck the id with `search`. |
| `not found in the catalog` | The node has no catalog entry and no install record. Recheck the id with `search`. |
| `lower than the installed version` | Tell the user that a downgrade is not possible. Never uninstall and reinstall to get around it without approval. |
| `Expected a newer semantic version` | The tenant record is already at or above the target. Report it. If the user still needs the node in their own workspace, propose `install` and get approval for it. |
| `ErrorCode: not_supported` | This environment has no community node catalog. Report it and stop. |
| HTTP 401 | Ask the user to run `uip login`. |
| HTTP 403 | Tenant permissions or node policy block the change. Report it. Never try another tenant or version to get around it. |

After a change run `view` again and report the installed version, the status and the scope.
