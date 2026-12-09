# `uipath-solution` rule map

**Short version:** this table gives every rule, anti-pattern, reference file and gotcha heading of today's `skills/uipath-solution` exactly one home in its next generation, `preview/skills/uipath-solution` (authored through the Maestro Solution SDK, UiPath/builder-sdk#2356). A home is one of:

- **dropped**: the rule no longer applies, with the reason;
- **moved**: a `solution-sdk` check code or `apply` step now enforces it, so the reader no longer has to;
- **kept**: a preview file still teaches it (linked).

Counts: **15 dropped, 17 moved, 82 kept** rows: one per item of today's skill (112), plus 2 rows ahead of UiPath/skills#5586, which rewords one rule and one gotcha heading.

`node scripts/check-solution-rule-map.mjs` (run by `npm run skills:test` through `tests/scripts/check-solution-rule-map.test.mjs`) fails when today's skill gains an item this map does not list, and when a `kept` row links a preview file that does not exist. A row whose item the skill does not have is only reported (`note:`), so a skill PR that removes or rewords a rule cannot turn the check red, and a row can be added ahead of the PR that brings its item. To fix a failure, add or edit the row; the script prints the exact item text.

**The preview is a fork, kept in step by a script.** Each preview page is main's text with the SDK change applied, and nothing else: a non-SDK fix lands in `skills/uipath-solution` first and is ported, and an SDK change lands only in the preview. `preview/skills/uipath-solution.upstream.json` records the main version the preview was last synced from, as the git tree hash of `skills/uipath-solution`. A PR that changes `skills/uipath-solution` runs `node scripts/sync-preview-solution.mjs` in the same PR: it replays the change onto each preview page with a 3-way merge and moves the marker. The `Build and inspect every skill package` check fails a PR whose `skills/uipath-solution` does not match the marker. This map is the other half: the script carries text, the map checks that every rule still has a home.

*Example.* A PR rewords three lines of `skills/uipath-solution/references/activate-and-manage.md`. The author runs `node scripts/sync-preview-solution.mjs`, which prints `merged references/activate-and-manage.md` and moves the marker; the PR commits both copies and the marker. When main and the preview changed the same lines, the script writes conflict markers into the preview page and stops; resolve them, then run it again with `--resolved`.

This file is maintainer documentation. It lives under `docs/` so it ships in no package and no plugin.

*Example.* A new gotcha `### Queues need a unique name` under `## Variations and Gotchas` in `skills/uipath-solution/references/develop-solution.md` needs the row:

```
| heading: develop-solution.md § Variations and Gotchas › Queues need a unique name | moved | `check`: SOLUTION_RESOURCE_DUPLICATE |
```


## 1. Critical rules (SKILL.md)

| Item | Home | Where it lives now, or why |
|---|---|---|
| rule: Probe the CLI surface before the first `uip solution` command in a session. | dropped | Version skew between the pre- and post-rename CLI, which ages out. `apply` fails with the CLI's own message plus the version it was verified on (`@uipath/cli` 1.207.0) and does not retry; [sdk-setup-guide.md](../../preview/skills/uipath-solution/references/sdk-setup-guide.md) says so for the reader |
| rule: Always use `--output json` | moved | `apply` is the one parsing `uip solution` output (stdout only, compared against the files). The deploy references copied unchanged keep `--output json` in every command you type |
| rule: Use the CLI, never roll your own REST for solution operations. | kept | Authoring: `apply` runs only `uip solution` commands. Deploy side, still typed: [SKILL.md rule 3](../../preview/skills/uipath-solution/SKILL.md#critical-rules), verbatim, and anti-pattern 1 |
| rule: Never hand-edit `resources/solution_folder/`. | kept | [SKILL.md rule 4](../../preview/skills/uipath-solution/SKILL.md#critical-rules) (widened to `.uipx` and `.solution-sdk/`); last resort: [manual-edits.md](../../preview/skills/uipath-solution/references/scenarios/manual-edits.md) |
| rule: `.uipx` and `resources/solution_folder/` must always agree on the project set. | moved | `apply`: its plan is that comparison, and it repairs a difference with `projects add` / `remove` (`+ project`, `- project`) |
| rule: Run `uip solution resources refresh` before `pack` or `upload`. | dropped | Stale: `pack` and `upload` sync resources themselves (reproduced with a login on CLI 1.207.0; removed from today's skill in UiPath/skills#5586). `build` and `apply` run refresh anyway |
| rule: AppV2 coded apps register in `.uipx` when authored inside a solution. | kept | [SKILL.md rule 7](../../preview/skills/uipath-solution/SKILL.md#critical-rules): `uip codedapp init` inside the solution folder, then list the path; `apply` has no `init` row for AppV2 |
| rule: Verify the artifact after every CLI mutation. | kept | [SKILL.md rule 8](../../preview/skills/uipath-solution/SKILL.md#critical-rules): `apply` re-reads after each command; you verify what you type (rawResource kinds, deploy). Also [develop-solution.md § Always verify](../../preview/skills/uipath-solution/references/develop-solution.md#always-verify-state-after-every-mutation) |
| rule: A deployment in `Draft` is a failed deploy, not a pending one. | kept | [SKILL.md rule 9](../../preview/skills/uipath-solution/SKILL.md#critical-rules), verbatim. Deploy stays a CLI command with its consent gates |
| rule: A deploy that would permanently delete resources needs explicit consent. | kept | [SKILL.md rule 10](../../preview/skills/uipath-solution/SKILL.md#critical-rules), verbatim. Deploy stays a CLI command with its consent gates |
| rule: Never `deploy uninstall` or `deploy delete` a deployment the user did not ask you to remove. | kept | [SKILL.md rule 11](../../preview/skills/uipath-solution/SKILL.md#critical-rules), verbatim. Deploy stays a CLI command with its consent gates |
| rule: Never pass `--force` to `deploy uninstall` on your own. | kept | [SKILL.md rule 12](../../preview/skills/uipath-solution/SKILL.md#critical-rules), verbatim. Deploy stays a CLI command with its consent gates |
| rule: After `deploy run`, report a deploy as live only when `ActivationStatus` is `SuccessfulActivate` or `Active`. | kept | [SKILL.md rule 14](../../preview/skills/uipath-solution/SKILL.md#critical-rules), verbatim. Deploy stays a CLI command with its consent gates |
| rule: Report a deploy as live only when `ActivationStatus` is `SuccessfulActivate` or `Active`. | kept | Its wording in UiPath/skills#5586, not merged yet: [SKILL.md rule 14](../../preview/skills/uipath-solution/SKILL.md#critical-rules), verbatim from today's wording |
| rule: For multi-environment promotion, switch tenants with `uip login tenant set <tenant>` and pass a per-environment deploy config via `--config-file <path>`. | kept | [SKILL.md rule 13](../../preview/skills/uipath-solution/SKILL.md#critical-rules), verbatim. `.environment()` + `solution-sdk deploy-config` can now write the file ([solution-file-guide.md](../../preview/skills/uipath-solution/references/solution-file-guide.md#environment-per-environment-deploy-settings)); `deploy run` stays typed |

## 2. Anti-patterns (SKILL.md)

| Item | Home | Where it lives now, or why |
|---|---|---|
| anti-pattern: Hand-rolling REST calls for `pack`, `publish`, `deploy run`, or `activate`. | kept | [SKILL.md anti-pattern 1](../../preview/skills/uipath-solution/SKILL.md#anti-patterns) |
| anti-pattern: Editing `resources/solution_folder/` directly. | kept | [SKILL.md anti-pattern 2](../../preview/skills/uipath-solution/SKILL.md#anti-patterns), pointing at the solution file; same home as the rule it repeats, [SKILL.md rule 4](../../preview/skills/uipath-solution/SKILL.md#critical-rules) |
| anti-pattern: Skipping `uip solution resources refresh` before `pack` or `upload`. | dropped | Repeats the stale refresh-before-pack rule (UiPath/skills#5586) |
| anti-pattern: Running `uip codedapp pack` / `publish` / `deploy` on an AppV2 project that's already registered in `.uipx`. | kept | [SKILL.md anti-pattern 4](../../preview/skills/uipath-solution/SKILL.md#anti-patterns) |
| anti-pattern: Creating a new `.uipx` per environment instead of using deploy configs. | kept | [SKILL.md anti-pattern 5](../../preview/skills/uipath-solution/SKILL.md#anti-patterns); `.environment()` makes one file per solution the natural path |
| anti-pattern: Using `uip solution upload` (Studio Web) as a deployment path. | kept | [SKILL.md anti-pattern 6](../../preview/skills/uipath-solution/SKILL.md#anti-patterns) |
| anti-pattern: Trusting exit codes alone after a mutation. | kept | [SKILL.md anti-pattern 7](../../preview/skills/uipath-solution/SKILL.md#anti-patterns), verbatim; same home as [SKILL.md rule 8](../../preview/skills/uipath-solution/SKILL.md#critical-rules) |
| anti-pattern: Uninstalling and redeploying to change a deployment. | kept | [SKILL.md anti-pattern 8](../../preview/skills/uipath-solution/SKILL.md#anti-patterns) and rule 11 |

## 3. Reference files

| Item | Home | Where it lives now, or why |
|---|---|---|
| file: references/activate-and-manage.md | kept | [activate-and-manage.md](../../preview/skills/uipath-solution/references/activate-and-manage.md), copied unchanged |
| file: references/deploy-folder-runtimes.md | kept | [deploy-folder-runtimes.md](../../preview/skills/uipath-solution/references/deploy-folder-runtimes.md), copied unchanged |
| file: references/pack-and-deploy.md | kept | [pack-and-deploy.md](../../preview/skills/uipath-solution/references/pack-and-deploy.md), copied unchanged |
| file: references/pack-build-guide.md | kept | [pack-build-guide.md](../../preview/skills/uipath-solution/references/pack-build-guide.md), copied unchanged (pack is unchanged; the copied deploy pages link it) |
| file: references/develop-solution.md | kept | [develop-solution.md](../../preview/skills/uipath-solution/references/develop-solution.md), main's text with the sections `apply` and `check` took over removed, and SDK notes added: what you still type, and the engine behaviour `apply` inherits. Headings below |
| file: references/solution-overview.md | kept | [solution-overview.md](../../preview/skills/uipath-solution/references/solution-overview.md), main's text plus the solution file, `.solution-sdk/` and `.flow-sdk/` in the file tree, and a command map to the `solution-sdk` verbs |
| file: references/scenarios.md | kept | [scenarios.md](../../preview/skills/uipath-solution/references/scenarios.md), main's index; the two scenarios that became checks point at [check-codes.md](../../preview/skills/uipath-solution/references/check-codes.md), and the resource rows at the solution file |
| file: references/scenarios/failure-modes.md | kept | [failure-modes.md](../../preview/skills/uipath-solution/references/scenarios/failure-modes.md), copied unchanged (deploy side) |
| file: references/scenarios/local-entity-file-field.md | kept | [local-entity-file-field.md](../../preview/skills/uipath-solution/references/scenarios/local-entity-file-field.md), copied unchanged (deploy side) |
| file: references/scenarios/ontology-solution.md | kept | [ontology-solution.md](../../preview/skills/uipath-solution/references/scenarios/ontology-solution.md), copied unchanged (deploy side) |
| file: references/scenarios/manual-edits.md | kept | [manual-edits.md](../../preview/skills/uipath-solution/references/scenarios/manual-edits.md), copied unchanged; `rawResource()` covers the declared case |
| file: references/scenarios/intra-solution-references.md | moved | `check`: `SOLUTION_SIBLING_NOT_MEMBER` reads each member's compiled calls and refuses a call to a non-member; `build` re-runs it after compiling. The `referenceKey` recipe is the member skills' (Flow SDK in-solution steps, #1978) |
| file: references/scenarios/shared-cloud-resource.md | moved | Engine: refresh imports a shared cloud resource once (deduplicated by cloud key). `SOLUTION_RESOURCE_SHADOWS_BINDING` was dropped from the SDK, so nothing else checks it |
| file: references/scenarios/same-name-across-folders.md | kept | [same-name-across-folders.md](../../preview/skills/uipath-solution/references/scenarios/same-name-across-folders.md), main's text plus `remote.*` with `folderPath`, its apply-plan lines and `SOLUTION_REMOTE_NO_FOLDER` |
| file: references/scenarios/virtual-resource.md | kept | [virtual-resource.md](../../preview/skills/uipath-solution/references/scenarios/virtual-resource.md), main's text with `queue()` / `asset()` / `bucket()` as the no-binding path, value per environment via `.environment()` or `deploy config set` |

## 4. `develop-solution.md` headings

| Item | Home | Where it lives now, or why |
|---|---|---|
| heading: develop-solution.md § When to Use | dropped | Routing; the preview SKILL.md description and router replace it |
| heading: develop-solution.md § Prerequisites | kept | [sdk-setup-guide.md § What each verb needs](../../preview/skills/uipath-solution/references/sdk-setup-guide.md#what-each-verb-needs) (login per verb, project manifests) |
| heading: develop-solution.md § Flow | dropped | Diagram of the CLI command order; `build` owns the order. Replaced by [SKILL.md § Workflow](../../preview/skills/uipath-solution/SKILL.md#workflow) |
| heading: develop-solution.md § Step 1: Create a New Solution | moved | `apply` plan line `+ solution` runs `solution init <Name>` from the parent folder, never over an existing `.uipx`; refusals `SOLUTION_FOLDER_NAME`, `SOLUTION_NAME_DOTTED`, `SOLUTION_INIT_OVERWRITES` |
| heading: develop-solution.md § Step 2: Add Existing Projects | kept | [develop-solution.md § Step 2](../../preview/skills/uipath-solution/references/develop-solution.md#step-2-add-existing-projects): coded function / agent prerequisites, library refusal, `ResourcesPending`. Registration itself moved to `apply` (`+ project`) |
| heading: develop-solution.md § Step 3: Import External Projects | kept | [develop-solution.md § Step 3](../../preview/skills/uipath-solution/references/develop-solution.md#step-3-import-external-projects): copy the folder in, then list it; the three-names note |
| heading: develop-solution.md § Step 4: Remove a Project | moved | `apply` plan line `- project` (`projects remove`); `--prune` for a `?` member; `SOLUTION_LAST_PROJECT` |
| heading: develop-solution.md § Step 5: List Projects | kept | [develop-solution.md § Step 5](../../preview/skills/uipath-solution/references/develop-solution.md#step-5-list-projects) |
| heading: develop-solution.md § Step 6: List Resources | kept | [develop-solution.md § Step 6](../../preview/skills/uipath-solution/references/develop-solution.md#step-6-list-resources) |
| heading: develop-solution.md § Step 7: Refresh Resources | moved | `build` / `apply` step 4 runs refresh last and checks it against the members' binding rows |
| heading: develop-solution.md § Step 7: Refresh Resources › What `refresh` actually does | moved | `apply` trusts no refresh `Success`: it exits 1 on a warning or failure and when a queue, asset or bucket binding row did not become a file (UiPath/cli#6873). The RPA `.local/content` note is kept in [develop-solution.md § Step 7](../../preview/skills/uipath-solution/references/develop-solution.md#step-7-refresh-resources) |
| heading: develop-solution.md § Step 7: Refresh Resources › A Flow's bindings come from its `.flow` | kept | [develop-solution.md § A Flow's bindings](../../preview/skills/uipath-solution/references/develop-solution.md#a-flows-bindings-come-from-its-flow) |
| heading: develop-solution.md § Step 7: Refresh Resources › Refresh never removes a resource | moved | `apply` prints `? resource … (no member binds it any more; deploy still provisions it; --prune removes it)` and removes it only with `--prune` |
| heading: develop-solution.md § Step 7: Refresh Resources › A failed Resource Catalog lookup is not a "not found" | kept | [develop-solution.md § A failed Resource Catalog lookup](../../preview/skills/uipath-solution/references/develop-solution.md#a-failed-resource-catalog-lookup-is-not-a-not-found) |
| heading: develop-solution.md § Step 7: Refresh Resources › App resources | kept | [develop-solution.md § App resources](../../preview/skills/uipath-solution/references/develop-solution.md#app-resources) |
| heading: develop-solution.md § Step 7: Refresh Resources › Folder disambiguation | moved | `check`: `SOLUTION_REMOTE_NO_FOLDER`; `apply` prints an ambiguous binding as `(new, local: refresh found no single …)` (UiPath/cli#6874) |
| heading: develop-solution.md § Step 7: Refresh Resources › Repointing a connection leaves the old resource behind | kept | [develop-solution.md § Repointing a connection](../../preview/skills/uipath-solution/references/develop-solution.md#repointing-a-connection-leaves-the-old-resource-behind): `--prune` does not remove connections |
| heading: develop-solution.md § Step 8: Get a Single Resource Configuration | kept | [develop-solution.md § Step 8](../../preview/skills/uipath-solution/references/develop-solution.md#step-8-get-a-single-resource-configuration) |
| heading: develop-solution.md § Step 8: Get a Single Resource Configuration › How resolution works | kept | [develop-solution.md § How resolution works](../../preview/skills/uipath-solution/references/develop-solution.md#how-resolution-works), verbatim |
| heading: develop-solution.md § Step 8: Get a Single Resource Configuration › Local vs remote spec — they're not identical | kept | [develop-solution.md § Local vs remote spec — they're not identical](../../preview/skills/uipath-solution/references/develop-solution.md#local-vs-remote-spec--theyre-not-identical), verbatim |
| heading: develop-solution.md § Step 8: Get a Single Resource Configuration › Why `solution resources list` and `get` aren't symmetric | kept | [develop-solution.md § Why `solution resources list` and `get` aren't symmetric](../../preview/skills/uipath-solution/references/develop-solution.md#why-solution-resources-list-and-get-arent-symmetric), verbatim |
| heading: develop-solution.md § Step 9: Add a Resource Atomically | moved | `.resources(queue(…), asset(…), bucket(…))` and `remote.*`; `apply` runs `resources add` then `edit` (`+ resource`) |
| heading: develop-solution.md § Step 9: Add a Resource Atomically › Output | dropped | The `add` JSON envelope; `apply` reads it, the author does not |
| heading: develop-solution.md § Step 9: Add a Resource Atomically › `--source local` does not check the kind | kept | [develop-solution.md § `--source local`](../../preview/skills/uipath-solution/references/develop-solution.md#--source-local-does-not-check-the-kind): still typed for `rawResource` kinds |
| heading: develop-solution.md § Step 9: Add a Resource Atomically › Coded projects (TypeScript or Python SDK) | kept | [develop-solution.md § Coded projects](../../preview/skills/uipath-solution/references/develop-solution.md#coded-projects-typescript-or-python-sdk) |
| heading: develop-solution.md § Step 9: Add a Resource Atomically › Data Fabric kinds | kept | [develop-solution.md § Data Fabric kinds](../../preview/skills/uipath-solution/references/develop-solution.md#data-fabric-kinds): entities are `rawResource` kinds |
| heading: develop-solution.md § Step 9: Add a Resource Atomically › Ambiguous remote match | kept | [develop-solution.md § Ambiguous remote match](../../preview/skills/uipath-solution/references/develop-solution.md#ambiguous-remote-match): for imports you type; `remote.*` asks for `folderPath` |
| heading: develop-solution.md § Step 9: Add a Resource Atomically › `--cloud-key` that can't be resolved | kept | [develop-solution.md § `--cloud-key`](../../preview/skills/uipath-solution/references/develop-solution.md#--cloud-key-that-cant-be-resolved) |
| heading: develop-solution.md § Step 9: Add a Resource Atomically › How it relates to `refresh` | dropped | Compares two CLI paths; `apply` runs both and plans declared resources again after refresh |
| heading: develop-solution.md § Step 10: Remove a Resource | moved | `apply` plan line `- resource` (`resources remove <key>`); `?` plus `--prune` for undeclared ones. The two ways a removal is undone are kept in [develop-solution.md § Step 10](../../preview/skills/uipath-solution/references/develop-solution.md#step-10-remove-a-resource) |
| heading: develop-solution.md § Step 10: Remove a Resource › Output | dropped | The `remove` JSON envelope; `apply` reads it |
| heading: develop-solution.md § Step 11: Edit a Resource | moved | `apply` plan line `~ resource` patches only the stated fields |
| heading: develop-solution.md § Step 11: Edit a Resource › What the SDK enforces (and silently ignores) | moved | Constructors refuse an unknown option or a wrong JSON type when the file loads; `apply` re-reads after each `resources edit` and fails when a field did not land (UiPath/cli#6714) |
| heading: develop-solution.md § Step 11: Edit a Resource › Output | dropped | The `edit` JSON envelope; `apply` reads it |
| heading: develop-solution.md § Step 11a: Pull a changed cloud definition (`--source remote`) | kept | [develop-solution.md § Step 11a](../../preview/skills/uipath-solution/references/develop-solution.md#step-11a-pull-a-changed-cloud-definition---source-remote), plus a note on stated fields |
| heading: develop-solution.md § Debug or Run the Solution | kept | [develop-solution.md § Debug or Run](../../preview/skills/uipath-solution/references/develop-solution.md#debug-or-run-the-solution) (after `build`) |
| heading: develop-solution.md § Step 12: Upload to Studio Web | kept | [develop-solution.md § Step 12](../../preview/skills/uipath-solution/references/develop-solution.md#step-12-upload-to-studio-web) |
| heading: develop-solution.md § Step 12: Upload to Studio Web › When Studio Web refuses the upload | kept | [develop-solution.md § When Studio Web refuses](../../preview/skills/uipath-solution/references/develop-solution.md#when-studio-web-refuses-the-upload) |
| heading: develop-solution.md § Step 13: Delete from Studio Web | kept | [develop-solution.md § Step 13](../../preview/skills/uipath-solution/references/develop-solution.md#step-13-delete-from-studio-web) |
| heading: develop-solution.md § Complete Example | dropped | CLI command sequence; replaced by the greenfield commands in [SKILL.md § Workflow](../../preview/skills/uipath-solution/SKILL.md#workflow) |
| heading: develop-solution.md § Field-tested gotchas | kept | [develop-solution.md § Field-tested gotchas](../../preview/skills/uipath-solution/references/develop-solution.md#field-tested-gotchas), heading kept; each note below has its own row |
| heading: develop-solution.md § Field-tested gotchas › Always verify state after every mutation | kept | [develop-solution.md § Always verify](../../preview/skills/uipath-solution/references/develop-solution.md#always-verify-state-after-every-mutation); `apply` does the `.uipx`-against-files diff itself |
| heading: develop-solution.md § Field-tested gotchas › `bindings.json` vs `bindings_v2.json` — different files, different schemas | kept | [develop-solution.md § bindings.json vs bindings_v2.json](../../preview/skills/uipath-solution/references/develop-solution.md#bindingsjson-vs-bindings_v2json--different-files-different-schemas) |
| heading: develop-solution.md § Field-tested gotchas › `resources refresh` reports false success on schema errors | moved | `apply` checks refresh against every member's binding rows and exits 1 for a queue, asset or bucket row that left no file, or a row of unknown kind or no name (UiPath/cli#6873) |
| heading: develop-solution.md § Field-tested gotchas › `resources refresh` reports success for a binding it skipped | moved | Its wording in UiPath/skills#5586, not merged yet. `apply` checks refresh against every member's binding rows and exits 1 for a queue, asset or bucket row that left no file (UiPath/cli#6873); it prints an ambiguous lookup as `(new, local: refresh found no single …)` (UiPath/cli#6874) |
| heading: develop-solution.md § Field-tested gotchas › `projects remove` leaves orphan package resources | dropped | Stale on CLI 1.207.0: `projects remove` deletes the package and process files (design §7.14; removed in UiPath/skills#5586) |
| heading: develop-solution.md § Variations and Gotchas | kept | [develop-solution.md § Variations and Gotchas](../../preview/skills/uipath-solution/references/develop-solution.md#variations-and-gotchas), heading kept; each note below has its own row |
| heading: develop-solution.md § Variations and Gotchas › `add` vs `import` | kept | [develop-solution.md § Step 3](../../preview/skills/uipath-solution/references/develop-solution.md#step-3-import-external-projects): a member sits inside the folder; copy it in, then list it |
| heading: develop-solution.md § Variations and Gotchas › `remove` does not delete files | kept | [develop-solution.md § Step 4](../../preview/skills/uipath-solution/references/develop-solution.md#step-4-remove-a-project) |
| heading: develop-solution.md § Variations and Gotchas › `resources refresh` is the sync mechanism | moved | `build` / `apply` run refresh on every full run |
| heading: develop-solution.md § Variations and Gotchas › Virtualizable vs non-virtualizable resources | kept | [develop-solution.md § Virtualizable](../../preview/skills/uipath-solution/references/develop-solution.md#virtualizable-vs-non-virtualizable-resources): the connection-stub rule, verbatim, for a solution with no solution file. With one, `connection()` replaces it ([solution-file-guide.md § `connection()`](../../preview/skills/uipath-solution/references/solution-file-guide.md#connection-a-connection-the-deploy-creates)) |
| heading: develop-solution.md § Variations and Gotchas › `bindings_v2.json` locations | kept | [develop-solution.md § Step 7](../../preview/skills/uipath-solution/references/develop-solution.md#step-7-refresh-resources) (the RPA `.local/content` note) and [§ A Flow's bindings](../../preview/skills/uipath-solution/references/develop-solution.md#a-flows-bindings-come-from-its-flow) |
| heading: develop-solution.md § Variations and Gotchas › Per-user debug overwrites | kept | [develop-solution.md § Per-user debug overwrites](../../preview/skills/uipath-solution/references/develop-solution.md#per-user-debug-overwrites) |
| heading: develop-solution.md § Variations and Gotchas › `upload` decides import or overwrite from what the cloud holds | kept | [develop-solution.md § upload decides](../../preview/skills/uipath-solution/references/develop-solution.md#upload-decides-import-or-overwrite-from-what-the-cloud-holds), plus the `SOLUTION_ID_MISMATCH` follow-up |
| heading: develop-solution.md § Variations and Gotchas › `delete` uses the solution UUID, not the name | kept | [develop-solution.md § delete](../../preview/skills/uipath-solution/references/develop-solution.md#delete-uses-the-solution-uuid-not-the-name) |
| heading: develop-solution.md § Variations and Gotchas › `.uipx` auto-discovery | dropped | `apply` names the `.uipx` in every `projects` command it runs |
| heading: develop-solution.md § Variations and Gotchas › `--solution-folder` defaults to cwd | dropped | `apply` runs every command in the solution folder; the read-only commands kept in develop-solution.md show `--solution-folder` in their examples |
| heading: develop-solution.md § Variations and Gotchas › `add` / `remove` / `edit` / `refresh` require a `.uipx` manifest in the target folder | dropped | `apply` runs them only in the folder that holds the `.uipx`, or creates the `.uipx` first |
| heading: develop-solution.md § Variations and Gotchas › `resources get` for cross-folder inspection | kept | [develop-solution.md § Step 8](../../preview/skills/uipath-solution/references/develop-solution.md#step-8-get-a-single-resource-configuration) |
| heading: develop-solution.md § Cheat sheet | dropped | CLI command table; replaced by the verbs table in [solution-file-guide.md § Verbs](../../preview/skills/uipath-solution/references/solution-file-guide.md#verbs) and the SKILL.md Reference Navigation |
| heading: develop-solution.md § Related | kept | [develop-solution.md § Related](../../preview/skills/uipath-solution/references/develop-solution.md#related), pointing at the preview's pages |

## 5. Gotcha headings in the deploy references

| Item | Home | Where it lives now, or why |
|---|---|---|
| heading: activate-and-manage.md § Variations and Gotchas › `deploy uninstall` vs `solution delete` | kept | [activate-and-manage.md § Variations and Gotchas](../../preview/skills/uipath-solution/references/activate-and-manage.md#variations-and-gotchas), copied unchanged |
| heading: activate-and-manage.md § Variations and Gotchas › Activation Provisions Components | kept | [activate-and-manage.md § Variations and Gotchas](../../preview/skills/uipath-solution/references/activate-and-manage.md#variations-and-gotchas), copied unchanged |
| heading: activate-and-manage.md § Variations and Gotchas › `packages delete` Deletes One Version | kept | [activate-and-manage.md § Variations and Gotchas](../../preview/skills/uipath-solution/references/activate-and-manage.md#variations-and-gotchas), copied unchanged |
| heading: activate-and-manage.md § Variations and Gotchas › `packages download` Uses `--destination` for Files | kept | [activate-and-manage.md § Variations and Gotchas](../../preview/skills/uipath-solution/references/activate-and-manage.md#variations-and-gotchas), copied unchanged |
| heading: activate-and-manage.md § Variations and Gotchas › Uninstall is Destructive | kept | [activate-and-manage.md § Variations and Gotchas](../../preview/skills/uipath-solution/references/activate-and-manage.md#variations-and-gotchas), copied unchanged |
| heading: activate-and-manage.md § Variations and Gotchas › Polling Units | kept | [activate-and-manage.md § Variations and Gotchas](../../preview/skills/uipath-solution/references/activate-and-manage.md#variations-and-gotchas), copied unchanged |
| heading: pack-and-deploy.md § Variations and Gotchas › `publish` vs `upload` | kept | [pack-and-deploy.md § Variations and Gotchas](../../preview/skills/uipath-solution/references/pack-and-deploy.md#variations-and-gotchas), copied unchanged |
| heading: pack-and-deploy.md § Variations and Gotchas › `deploy run` Always Creates a New Folder | kept | [pack-and-deploy.md § Variations and Gotchas](../../preview/skills/uipath-solution/references/pack-and-deploy.md#variations-and-gotchas), copied unchanged |
| heading: pack-and-deploy.md § Variations and Gotchas › `--parent-folder-path` is the Parent | kept | [pack-and-deploy.md § Variations and Gotchas](../../preview/skills/uipath-solution/references/pack-and-deploy.md#variations-and-gotchas), copied unchanged |
| heading: pack-and-deploy.md § Variations and Gotchas › Config `link` Connects to Existing Resources | kept | [pack-and-deploy.md § Variations and Gotchas](../../preview/skills/uipath-solution/references/pack-and-deploy.md#variations-and-gotchas), copied unchanged |
| heading: pack-and-deploy.md § Variations and Gotchas › Cross-Resource References Don't Auto-Update | kept | [pack-and-deploy.md § Variations and Gotchas](../../preview/skills/uipath-solution/references/pack-and-deploy.md#variations-and-gotchas), copied unchanged |
| heading: pack-and-deploy.md § Variations and Gotchas › Config `set --all` is Limited | kept | [pack-and-deploy.md § Variations and Gotchas](../../preview/skills/uipath-solution/references/pack-and-deploy.md#variations-and-gotchas), copied unchanged |
| heading: pack-and-deploy.md § Variations and Gotchas › `deploy list` Folder Filtering | kept | [pack-and-deploy.md § Variations and Gotchas](../../preview/skills/uipath-solution/references/pack-and-deploy.md#variations-and-gotchas), copied unchanged |
| heading: pack-and-deploy.md § Variations and Gotchas › Triggers Deploy Disabled | kept | [pack-and-deploy.md § Variations and Gotchas](../../preview/skills/uipath-solution/references/pack-and-deploy.md#variations-and-gotchas), copied unchanged |
| heading: pack-and-deploy.md § Variations and Gotchas › Units Mismatch | kept | [pack-and-deploy.md § Variations and Gotchas](../../preview/skills/uipath-solution/references/pack-and-deploy.md#variations-and-gotchas), copied unchanged |

## 6. Solution rules that live in the flow skill

A flow-only solution never loads `uipath-solution`, so these rules in `skills/uipath-maestro-flow` need homes too (design §10). They are not checked by the script: the member skills keep their own steps until promotion (design §10.1.1), and they must not mention the SDK before it.

| Rule | Where today | Home in this generation |
|---|---|---|
| Run `find . -maxdepth 2 -name '*.uipx'` before `solution init`; ask which solution, or follow the headless order | `skills/uipath-maestro-flow/SKILL.md` | moved: `apply` runs `init` only when no `.uipx` exists; which solution is decided by where the solution file sits |
| Never run `solution init` over an existing `.uipx` (it resets `SolutionId` and `Projects`) | `skills/uipath-solution` `develop-solution.md` Step 1, enforced by the flow skill's `find` | moved: `apply` never runs `init` where a `.uipx` exists. CLI: fixed on `main` by UiPath/cli#6376, not released |
| Skip `flow init` when the project folder exists; never `--force` | `skills/uipath-maestro-flow/SKILL.md` | moved: `apply` scaffolds only a folder with no project and no files (`SOLUTION_SCAFFOLD_NOT_EMPTY`), and never passes `--force` |
| `resources refresh` before every upload, publish or debug | `skills/uipath-maestro-flow/SKILL.md` | moved: `build` ends with refresh. For upload and pack it is stale (they sync themselves) |
| `projects add` only when registration `Status` is not `Registered` | `skills/uipath-maestro-flow/references/diagnose.md` | moved: `apply` adds a project only when the `.uipx` lacks it |
| Register a sibling (agent, HITL app, RPA, function) with `projects add`, then refresh | `agent.md`, `hitl.md`, `rpa-workflow.md`, `published-function.md`, `agentic-process.md` in the flow skill | moved: list the sibling in `.projects()`; `apply` registers and refreshes, and `SOLUTION_SIBLING_NOT_MEMBER` catches a missing one |

## 7. Other sections of today's SKILL.md

Not checked by the script; listed so nothing is silently lost.

| Section | Home |
|---|---|
| Platform support note, "What is a Solution" | kept: [solution-overview.md](../../preview/skills/uipath-solution/references/solution-overview.md) |
| CLI Surface Probe and its rename table | dropped: pre-rename CLIs are out of support; `apply` names the CLI version it needs. Its place is [SKILL.md § Tool Check](../../preview/skills/uipath-solution/SKILL.md#tool-check) (`solution-sdk --help`), which keeps the `uip` not-installed block |
| Workflow (init → refresh → restore → pack → publish → deploy) | kept: [SKILL.md § Workflow](../../preview/skills/uipath-solution/SKILL.md#workflow), main's steps 3–8 and the `restore` and AppV2 notes verbatim; steps 1–2 are the solution file and `validate`, followed by the greenfield and brownfield paths |
| Start From an Existing Solution; A solution known only by its deployment | kept verbatim: [SKILL.md § Start From an Existing Solution](../../preview/skills/uipath-solution/SKILL.md#start-from-an-existing-solution); [brownfield-guide.md](../../preview/skills/uipath-solution/references/brownfield-guide.md) points there |
| Reference Navigation | kept, reshaped: [SKILL.md § Reference Navigation](../../preview/skills/uipath-solution/SKILL.md#reference-navigation) |

