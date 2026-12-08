# Develop a Solution

Members and local resources are authored in `<Name>.solution.ts` and applied with `solution-sdk` (see [SKILL.md](../SKILL.md)). This page holds the `uip solution` commands that stay CLI commands while you develop: listing, Studio Web download / upload / delete, and debug.

| Older step | In this generation |
|---|---|
| Create a solution (`init`) | A new solution file, then `solution-sdk apply --no-refresh` |
| Add / import / remove a project | Create the member with its type's `init` inside the solution folder, list it in `.projects()`, `build`; remove its line and `apply` |
| Refresh resources | `solution-sdk build` (or `apply`), which runs refresh last and checks its result |
| Add / edit / remove a local queue, asset or bucket | `.resources(queue(…), asset(…), bucket(…))`, then `apply` |
| Import a cloud resource no member binds | `remote.queue('<name>', { folderPath })` (also `asset`, `bucket`, `process`, `library`), then `apply`; needs a login |

## Start from Studio Web

```bash
uip solution download <solution-id> --destination <dir> --extract --output json
( cd <Data.ExtractedTo> && solution-sdk decompile . --no-members )
```

Then the round-trip gate of [SKILL.md](../SKILL.md#existing-solution).

## Step 5: List Projects

Enumerate the projects registered in the local `.uipx` manifest. Reads only on-disk metadata — no backend call, so safe to use offline or in CI checks.

When the user asks to show or list registered projects, run this command. Reading the `.uipx` directly is useful as a follow-up verification step, but it is not a replacement for the CLI list surface.

```bash
# from inside the solution dir
uip solution projects list --output json

# or with an explicit solution folder
uip solution projects list --solution-folder ./InvoiceAutomation --output json
```

`Name` is read from each project's `project.uiproj`, falling back to the directory basename if the manifest is missing or unreadable. Empty solutions return `Data: []`.

## Step 6: List Resources

Show resources declared in the solution, available in Orchestrator, or both. Pass `--kind` to narrow to one resource kind. Run from inside the solution directory (default), or pass `--solution-folder <path>` to target another location.

```bash
# from inside the solution dir
uip solution resources list --kind Queue --output json
uip solution resources list --kind Process --source local --output json
uip solution resources list --kind Queue --search "Invoice" --output json

# explicit folder
uip solution resources list --kind App --solution-folder ./InvoiceAutomation --output json
```

| Option | Values | Default |
|--------|--------|---------|
| `--solution-folder <path>` | Path to solution root | Current working directory |
| `--kind <kind>` | `Queue`, `Asset`, `Bucket`, `Process`, `Connection`, `App`, `Index`, `Trigger`, `Entity`, `ChoiceSet` (any RCS kind) | All kinds |
| `--search <term>` | Name substring match | No filter |
| `--source <source>` | `all`, `local`, `remote` | `all` |
| `--login-validity <minutes>` | Minimum minutes left on token before refresh | `10` |


## Debug or Run the Solution

**Debugging is not deploying.** To debug, run or test a solution, run its lead project (the one the user names, or the one that starts the process and calls the others) with that project type's debug command, after a `build`:

```bash
solution-sdk build <Name>.solution.ts
uip maestro flow debug <PROJECT_DIR>                                   # Flow
uip maestro case debug <PROJECT_DIR>                                   # Case
uip agent debug <PROJECT_DIR>                                          # Agent
uip rpa debug start --file-path <FILE> --project-dir <PROJECT_DIR>    # RPA
```

Flow, case and agent debugs upload to Studio Web and run in your Personal Workspace by default; the flow and case upload overwrites the Studio Web solution whose `SolutionId` the `.uipx` holds, so confirm with the user before debugging a solution downloaded from Studio Web. `rpa debug start` runs on this machine, in headless Studio by default (`--remote`: the configured unattended robot), so confirm with the user before running the workflows of a solution they did not write. None of them publishes a package or creates a deployment or folder. Use `pack` → `publish` → `deploy run` only when the user means to deploy.

## Step 12: Upload to Studio Web

Upload the solution for browser-based editing. Accepts a directory, `.uipx` file, or `.uis` archive.

```bash
uip solution upload ./InvoiceAutomation --output json
```

The CLI probes Studio Web for the bundled `SolutionId` and picks the operation itself, so the same command serves the first upload and every one after it. `Data.Action` reports which ran — `"Imported"` or `"Overwritten"`. See [`upload` decides import or overwrite from what the cloud holds](#upload-decides-import-or-overwrite-from-what-the-cloud-holds) for the decision rules, snapshot recording, and failure modes.

| Flag | Purpose | Default |
|------|---------|---------|
| `--no-snapshot` | Skip recording the restorable pre-overwrite version. Overwrite only | Version recorded |
| `--force` | Assert the solution exists and overwrite it without the probe. Not normally needed; fails `not_found` when the cloud solution is gone | Probe runs |
| `--login-validity <minutes>` | Minimum minutes left on token before refresh | `10` |

The bundle leaves out `.venv/`, `node_modules/`, `__pycache__/`, `.git/`, `.local/` and `.env*` files on its own. To leave more out, add a `.uipignore` file with `.gitignore` syntax — at the solution root (patterns relative to the solution) or inside a project next to its `project.uiproj` (patterns relative to that project, applying to it only):

```gitignore
# build output and logs anywhere in the solution
dist/
*.log
!important.log
# one project's generated code
MyAgent/generated/
```

A pattern that would drop a project the `.uipx` lists is refused with `ErrorCode: invalid_argument` — take the project out of the solution file and `solution-sdk apply` instead. `uip codedapp push` reads the same `.uipignore`; `uip solution pack` does not.

### When Studio Web refuses the upload

| Failure | Cause | Fix |
|---|---|---|
| 401 or 403 whose `Instructions` name `invalid_token` | Studio Web rejected the token itself: expired, or issued for another environment or audience | Logging in again is worth one try (in CI, mint a new client-credentials token). Confirm the token was issued for the organization being called. If the same refusal comes back, treat it as the next row |
| Any other 401 or 403 | The token is valid and not allowed to do this in Studio Web, so logging in again mints the same token and fails the same way. `ErrorCode` is `permission_denied`, except a user's 401, which keeps `authentication_required`; it is still not a login problem | Do not log in again. Read `Instructions`. For an external app, check its Studio Web (`StudioWebS2S`) grants, not only the Orchestrator and Solutions ones; for a user, check Studio Web access in the tenant. Confirm you are logged into the organization and tenant the solution belongs to |
| HTTP 500 with `Context.ErrorCode: 20039` (`Path contains invalid characters`) on a `.uis` upload | A file inside a project folder has a control character or one of `: * ? " < > |` in its name; Studio Web does not say which | Retrying fails the same way. Rename the file, or upload the solution directory instead — the CLI then names the file (`invalid_argument`) before sending anything. `.uipignore` can also leave it out |

A `SolutionId` from another tenant is not a 401/403: Studio Web answers 404 for an id the session cannot see. `upload` then imports it as a new solution (from a directory, it writes the new id to the `.uipx`); with `--force` it fails `ErrorCode: not_found` instead.

> A project's target framework (platform) is fixed at creation and **cannot be mutated** — re-uploading or editing configuration will not change it. To target a different platform (e.g., Windows → Cross-platform), **recreate the project** with the correct target framework and upload that.

## Step 13: Delete from Studio Web

Remove a solution from Studio Web by its UUID (returned by `upload`).

```bash
uip solution delete <solution-id> --output json
```

Deletes the Studio Web copy only -- local files and published packages are not affected.

---


### `upload` decides import or overwrite from what the cloud holds

The `SolutionId` in `.uipx` determines identity. Before uploading, the CLI probes Studio Web for that id:

- **Cloud has no solution with that id** → imported as new. This is the freshly `solution init`-ed flow. Studio Web assigns its own `SolutionId` — it never honors the one in the archive — so the CLI repoints the local `.uipx` to the assigned id and reports the rewrite under `Data.LocalSolutionIdUpdated` (`Path`, `From`, `To`). That link is what makes the next upload an update rather than a second cloud solution. The file is written only when the id actually changed.
- **Cloud already has that id** → overwritten in place under the same id. The solution's Studio Web version history is **kept** — history rows key on the solution id, which does not change. The contents being replaced are recorded first as a restorable version (`Data.SnapshotCreated: true`), so an overwrite is recoverable. The local `.uipx` is not touched.

The probe covers the whole organization. Studio Web solutions do not belong to a tenant, so switching tenants with `uip login tenant set` does not change which solution an upload overwrites.

`--no-snapshot` suppresses that recording. Anything edited **in Studio Web** since the last upload is then lost with no way back; local files are never affected.

`--force` asserts that the solution exists — it is not a request to replace history. Not normally needed: a plain upload overwrites an existing cloud solution on its own. Use it when the probe cannot run, since the probe needs read access to the solution. When that solution is gone, the upload fails with `ErrorCode: not_found` (exit 1, `Retry: RetryWillNotFix`) rather than importing a duplicate. With no `SolutionId` bundled it changes nothing: the upload imports as new.

A direct `.uis` upload has no local `.uipx` to read, so the CLI takes the `SolutionId` out of the archive (`SolutionStorage.json`, root `.uipx` as fallback, GUID-shaped values only). Re-uploading a `.uis` produced by `uip solution download` therefore updates the solution it came from instead of minting a `"<name> 1"` copy each time. An archive carrying no usable id imports as new.

<!--skill-flavor:upload-as-new:start-->
To upload as an unrelated new cloud solution rather than overwriting, for example a second copy of a solution in the same org, scaffold a fresh solution from a new solution file, or replace the `SolutionId` in the local `.uipx` with a fresh GUID and re-run `upload` — removing the field entirely fails `.uipx` validation.
<!--skill-flavor:upload-as-new:end-->

### `delete` uses the solution UUID, not the name

Get the UUID from `upload` output or Studio Web -- the name string is not accepted.

## Older step names

Pages written for the CLI generation link to these steps. Each now maps to the solution file.

## Step 2: Add Existing Projects

Create the member with its type's `init` inside the solution folder (or copy an existing project into it), list it in `.projects()`, and run `solution-sdk build`. A library is never a member: declare it as `remote.library('<name>')`.

## Step 7: Refresh Resources

`solution-sdk build` (or `apply`) runs `uip solution resources refresh` last, prints each resource it created or imported, and fails when a binding did not become a resource file. It needs a login.

### A Flow's bindings come from its `.flow`

Refresh reads a Flow member's bindings from its compiled `.flow`, so `build` compiles the members before it refreshes.

### A failed Resource Catalog lookup is not a "not found"

When refresh cannot reach the tenant's resource catalog, `apply` reports the refresh failure; do not read it as "the resource does not exist". Fix the login or the network and run `build` again.

## Step 9: Add a Resource Atomically

Declare it in `.resources(…)`: `queue(…)`, `asset(…)`, `bucket(…)` for a new local one, `remote.<kind>(…)` to import a cloud one, `rawResource(…)` for a kind with no constructor. Then `solution-sdk apply`.

## Step 10: Remove a Resource

Delete it from `.resources(…)` and run `solution-sdk apply`. One no `apply` declared shows as `?`; `--prune` removes it.

## Step 11: Edit a Resource

Change the option in `.resources(…)` and run `solution-sdk apply`; `apply` re-reads the file and fails when a field did not land.

## Field-tested gotchas

### Always verify state after every mutation

`apply` re-reads the `.uipx` and the resource files after each command it runs. Still read the plan it prints, and list the projects or resources the user asked to see.

## Step 11a: Pull a changed cloud definition (`--source remote`)

The case this exists for: you imported an entity, queue or asset, then changed it **in Orchestrator or Data Fabric** — added a field, changed a setting. `refresh` will not pick it up. It reports the resource under `Skipped` and says so in `Status`, because overwriting on every re-scan would wipe local edits (a rename you made before deployment, a patched retry count). `edit --source remote` is the explicit override.

```bash
# 1. What would change? Writes nothing.
uip solution resources edit <resource-key> --source remote --output json

# 2. Apply it.
uip solution resources edit <resource-key> --source remote --force --output json
```

**Step 1 exits `1`, on purpose.** When the local and cloud definitions differ it reports a failure, not a success:

```json
{
  "Result": "Failure",
  "ErrorCode": "invalid_argument",
  "Message": "2 properties differ from the cloud definition: description, fields",
  "Instructions": "Overwriting discards the local values of those properties. Re-run with --force to apply: uip solution resources edit <key> --source remote --force"
}
```

A script that forgot `--force` must not read "nothing was written" as "done". When there is no drift it exits `0` with `Code: ResourceRemoteDrift` and `Data.Changed: []`.

With `--force` it writes and reports what it replaced:

```json
{
  "Result": "Success",
  "Code": "ResourceEdited",
  "Data": {
    "key": "8f3a1b2c-...",
    "Changed": ["description", "fields"],
    "Applied": true,
    "Status": "Overwrote 2 properties with the cloud definition"
  }
}
```

**`--force` is destructive** — the local value of every listed property is gone. Run step 1 first and read `Changed`.

Four ways it refuses:

| Situation | Message |
|---|---|
| `--patch` passed with `--source remote` | `--patch cannot be combined with --source remote` — two sources for the same spec would race |
| `--force` passed without `--source remote` | `--force only applies to --source remote` |
| No cloud reference recorded for the resource | `Resource has no cloud definition to sync from`. Two causes: it has no cloud counterpart (a `--source local` stub, a project's own artefact resource), **or** the reference belongs to another user or tenant — it lives in `userProfile/<your-user-id>/debug_overwrites.json` and is not shared, so a teammate who cloned the solution hits this for a resource that *was* imported. Fix the second case with `resources add --source remote` to record a reference for yourself |
| The cloud definition can't be read for the comparison | `Could not read the cloud definition to compare against` — it does **not** report "no drift" on evidence it doesn't have. Check the resource still exists in the cloud, or pass `--force` |

> This replaces the old remove-and-re-add workaround. `resources remove <key>` followed by `refresh` still works, but it drops every local edit rather than the ones you were shown, and it needs the binding to still exist.

