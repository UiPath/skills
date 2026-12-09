# Solution Scenarios

Real multi-project recipes that the step-by-step files don't cover head-on. Each scenario has the setup, the behavior to expect, the gotcha that bites, and a fix. Read these before starting on a complex solution — most of them surface during `solution resources refresh` or `solution deploy run`.

> All scenarios assume you've already read [develop-solution.md](develop-solution.md) and [pack-and-deploy.md](pack-and-deploy.md). Each file links back to the relevant step.
>
> Authoring problems surface earlier than these, as `solution-sdk` codes and apply-plan lines: see [Check codes](check-codes.md) and [Read an apply plan](apply-plan-guide.md).

---

## Symptom triage

Land here from a grep on an error message? Pick the matching row.

| You see... | Open |
|---|---|
| A `SOLUTION_*` code, or a member `skipped` / `stale` / `unchecked` | [Check codes](check-codes.md) |
| A `?` line, a `remote` line or `(new, local)` in an apply plan | [Read an apply plan](apply-plan-guide.md) |
| Suffix `_1` (or `_N`) on a resource file you didn't ask for | [same-name-across-folders](scenarios/same-name-across-folders.md) |
| Tool dialog in Studio Web won't open for one of two same-name tools | [same-name-across-folders](scenarios/same-name-across-folders.md) |
| A project calls a sibling that is not a member: `SOLUTION_SIBLING_NOT_MEMBER` | [Check codes](check-codes.md); the in-solution call recipe is the member skill's |
| Two projects bind the same cloud resource (queue/asset/bucket) — what does refresh do? | Refresh imports it once (deduplicated by cloud key); nothing to do |
| `[1009] <kind> <name>: Invalid argument 'Value'` at deploy | [virtual-resource](scenarios/virtual-resource.md) |
| A connection refused at deploy (`[CNS1055]`, `[CNS1059]`, `[CNS1039]`) | [Develop a Solution § Resource kinds the file cannot create](develop-solution.md#resource-kinds-the-file-cannot-create) |
| New asset/queue not on cloud — how do I ship it as part of the solution? | [virtual-resource](scenarios/virtual-resource.md) |
| `Synced 0 resources (1 already in solution)` on re-refresh | [virtual-resource](scenarios/virtual-resource.md) (idempotency section) |
| I want to add one virtual queue / asset / bucket without going through bindings | `queue()` / `asset()` / `bucket()` in `.resources()`, then `solution-sdk apply` — see [Solution file and commands](solution-file-guide.md#local-resources-queue-asset-bucket) |
| I want to import one existing remote resource into the solution | `remote.*` with its `folderPath`, then `apply` — see [Solution file and commands](solution-file-guide.md#remote-cloud-resources-no-member-binds) |
| I want to delete a single resource | Remove it from the file; `apply` plans `- resource`. An undeclared one shows as `?` and goes only with `--prune` — see [Read an apply plan](apply-plan-guide.md) |
| I want to change a field on an existing resource's spec | State the field in the file; `apply` plans `~ resource` and patches only the stated fields |
| I edited a spec field but `refresh` didn't pick it up | Expected — `refresh` never overwrites a resource already in the solution. State the field in the file and `apply`. |
| I changed the resource **in the cloud** (new entity field, queue setting) and `refresh` reports it under `Skipped` | `uip solution resources edit <resource-key> --source remote --force` — see [develop-solution.md Step 11a](develop-solution.md#step-11a-pull-a-changed-cloud-definition---source-remote) |
| `resources edit` silently ignored a property I passed | The SDK skips unknown / reference / read-only props by design — see [manual-edits](scenarios/manual-edits.md) for what's editable vs not |
| My hand-edit got reverted on the next refresh | [manual-edits](scenarios/manual-edits.md) (the SDK re-derives bindings) |
| `… will permanently delete <k> resource(s) along with their data` at deploy / upgrade | [failure-modes](scenarios/failure-modes.md) — consent with `--acknowledge-permanent-deletion`, or keep the resources linked or shared (older servers: unlink to keep the copy) |
| `… would permanently delete the installed copy … this server does not support keeping the installed copy` at deploy | [failure-modes](scenarios/failure-modes.md): `--delete-installed-copy` on the link and confirm, or unlink to keep the copy |
| `deploy uninstall` fails with "uncompleted jobs", "permanently deletes these resources" or "cannot get past" | [failure-modes](scenarios/failure-modes.md) -- `--force` only with the user's consent, never for "cannot get past" |
| Ontology name conflict at deploy (`allowedActions: [Replace, RenameInSolution]`), or `EntityConflict` / `InstallError` from an ontology solution | [ontology-solution](scenarios/ontology-solution.md) |
| `[TypeIncompatible] … ReferenceEntity: existing=EntityAttachment, incoming=(none)` on an upgrade | [local-entity-file-field](scenarios/local-entity-file-field.md) |
| Other deploy / refresh failures (folder collision, suffix amplification, missing bindings, version collision) | [failure-modes](scenarios/failure-modes.md) |

---

## Scenarios

| File | When you need it |
|---|---|
| [same-name-across-folders](scenarios/same-name-across-folders.md) | Two bindings target a resource with the same name in different cloud folders. The SDK suffixes the second one `_1`. |
| [virtual-resource](scenarios/virtual-resource.md) | Brand-new asset/queue/bucket shipped with the solution — no cloud counterpart yet. Refresh creates a virtual stub; deploy needs a value or link. |
| [manual-edits](scenarios/manual-edits.md) | The CLI doesn't cover the field you need to edit. What's safe to hand-edit on solution-level files and deploy configs, what isn't. |
| [failure-modes](scenarios/failure-modes.md) | Cross-cutting symptom→cause→fix table for deploy and refresh failures that don't fit a single scenario. |
| [ontology-solution](scenarios/ontology-solution.md) | A solution that carries an ontology: name conflicts (`Replace` / `RenameInSolution`), what a deployer can edit, the post-deploy check and install errors. |
| [local-entity-file-field](scenarios/local-entity-file-field.md) | Every upgrade of a solution whose locally authored entity has a `FILE` field is rejected with `TypeIncompatible`: keep the entity with `UseExisting` and finish the draft. |

Two scenarios of the CLI generation are now checks: a project calling a sibling that is not a member is `SOLUTION_SIBLING_NOT_MEMBER`, and two members binding one cloud resource is handled by refresh, which imports it once.

---

## Related

- [solution-overview.md](solution-overview.md) — Overview, lifecycle diagram, command tree
- [solution-file-guide.md](solution-file-guide.md) — The solution file and the `solution-sdk` commands
- [develop-solution.md](develop-solution.md) — Step-by-step: new, project add, refresh, list
- [pack-and-deploy.md](pack-and-deploy.md) — Step-by-step: pack, publish, deploy, configuration
- [activate-and-manage.md](activate-and-manage.md) — Activate, uninstall, manage packages
