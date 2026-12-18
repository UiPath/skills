# UiPath Solution Workspace

> **A `.uipx` file in this directory marks a UiPath solution. Drive every solution operation through the `uip` CLI.** Never hand-edit the `.uipx`; manage projects with `uip solution projects …`. Load the `uipath-solution` skill before running `uip solution` commands (install the skills with `uip skills install`).

Scaffolded by `uip` `1.209.0-dev.10589`. This file holds only what `--help` and the skills do not say. For every command and option, `uip solution --help` and `uip solution <verb> --help` are the reference for the installed version; the `uipath-solution` skill walks through the lifecycle (develop, pack, publish, deploy, activate, upgrade, Studio Web).

## Output rules

1. **Never redirect or drop stderr** (`2>/dev/null`). Errors, warnings and confirmations go there; hiding them causes false retries.
2. Pass `--output json` and read the result from `Data`. Success: `{ Result: "Success", Code, Data }`. Failure: `{ Result, ErrorCode, Message, Instructions, Retry }` — branch on `ErrorCode` and `Retry`, never on `Message`. `RetryWillNotFix` means change the input, login or access first. `Result` can also be `ValidationError` (an option rejected before the command ran).
3. `--output-filter <jmespath>` runs on `Data`: start with `[]`, not `Data[]`; keys are PascalCase (`[].Name`); on a list command pass an explicit `--limit`, since the filter sees only the rows fetched. A filter that matches nothing returns `Data: []` and exit 0 — read the `Warning` field to tell a bad key from an empty answer.
4. List commands return `Data: []` when empty. A solution-service call with no answer in 60 s fails `network_error` / `RetryLater`, and the change may still have landed: check (`deploy status`, `packages list`) before re-running.

## The `.uipx` manifest and membership

```text
my-solution/
    my-solution.uipx      ← manifest: DocVersion, SolutionId, Projects[{ Type, ProjectRelativePath, Id }]
    AGENTS.md             ← this file
    CLAUDE.md             ← imports this file (@AGENTS.md)
    ProjectA/project.json, bindings_v2.json, …
    ProjectB/project.uiproj, …
    resources/            ← solution resources, one JSON per resource
```

| Intent | Command |
|---|---|
| Create a solution | `uip solution init <name>` |
| Register a project folder already inside the solution dir | `uip solution projects add <project-path>` |
| Copy a project from outside into the solution and register it | `uip solution projects import <path>` |
| Unregister a project (files stay on disk) | `uip solution projects remove <project-path>` |
| List projects and their package ids | `uip solution projects list` |

Membership commands work on local files only and need no `uip login`. `add` and `remove` take the project folder or its manifest file, so a path `pack` quotes back can be pasted into `remove`. The `init` scaffolders below auto-register a project created inside a solution directory (`Data.SolutionRegistration.Status`: `Registered`, `AlreadyRegistered`, `NotInSolution`, `OptedOut`, `Skipped`, `Failed`); pass `--skip-solution-registration` to opt out. Register anything else with `projects add`.

## Project types

| Type | Scaffold with | Skill |
|---|---|---|
| `Process` | `uip rpa create-project --name <name>` (inside the solution: `--location <solution-dir>`, then `projects add`) | `uipath-rpa` |
| `Tests` | `uip rpa create-project --template-id TestAutomationProjectTemplate --name <name>` | `uipath-rpa` |
| `Flow` | `uip maestro flow init <name>` | `uipath-maestro-flow` |
| `CaseManagement` | `uip maestro case init <name>` | `uipath-maestro-case` |
| `ProcessOrchestration` (BPMN) | `uip maestro bpmn init <name>` | `uipath-maestro-bpmn` |
| `Agent` (low-code or coded) | low-code: `uip agent init <path>` · coded: `uip codedagent new [name]`, then `projects add` | `uipath-agents` |
| `AppV2` (coded app) | `uip codedapp init <path>` | `uipath-coded-apps` |
| `Function` (JS / TS / Python) | `uip function new [name]` (then `projects add`) | `uipath-functions` |
| `Api` (API workflow) | `uip api-workflow init <name>` | `uipath-api-workflow` |
| `BusinessRules` (DMN) | `uip rules init <name>` | `uipath-rules` |
| `Entity` (Data Fabric) | `uip df entities create <Name> --local` — never hand-write the `.entity` file or its resource | `uipath-platform` |
| `Connector` | no scaffolder — `uip is connectors` | `uipath-connector-builder` |
| `WebApp` (legacy low-code app) | no scaffolder | none |

- The type is `ProjectType` in `project.uiproj`, or `designOptions.outputType` (else `ProjectType`) in `project.json`. A `uipath.json` registers only a code-first Functions project (one with a `functions` map); a coded app registers from the `project.uiproj` that `codedapp init` writes, never from its `uipath.json` or `package.json`.
- **`Library` is not a project type.** `projects add` refuses it (`not_supported`). Publish it on its own (`uip rpa pack`, then `uip or libraries upload`) and attach it with `uip solution resources add --source remote --kind Library --name <library-name>`.
- **Member package ids come from folder names:** `<uipx-name>.<type>.<member-folder>`. Spaces and dots collapse to one dot and ids ignore case, so `collide me` and `Collide.Me` clash; an id over 100 characters fails. Both fail `pack` with `invalid_argument` / `RetryWillNotFix`, and only renaming the folder or the `.uipx` fixes them. `pack --name` renames the archive, not the ids; without it the archive is named after the `.uipx` file, not the folder that holds it.

## Traps

Each line is behavior the commands do not explain where you would look. Read `--help` or the skill for the rest.

**Develop and resources**

- **Debugging is not deploying.** To run or test, run `uip solution resources refresh`, then the lead project's own debug command (`uip maestro flow debug`, `uip maestro case debug`, `uip agent debug`, `uip rpa debug start`). A debug runs in your Personal Workspace and publishes nothing. Use `pack` → `publish` → `deploy run` only to deploy.
- **A Flow's bindings come from its `.flow`.** `refresh`, `pack` and `upload` ignore the `bindings_v2.json` beside it, even after a hand edit: change the `.flow` (with the Builder SDK: `uip maestro flow decompile`, edit, `merge`). The `.flow` and every `$ref` chunk must sit inside the project folder. An unreadable `.flow` warns on refresh and stops pack and upload; it never falls back to an old binding file.
- **A coded app (`source/uipath_resources.ts`), a function (`uipath_resources.ts` or `.py`) or a coded agent (`uipath_resources.py`) can declare its resources.** `refresh`, `pack` and `upload` derive its bindings from it and write nothing into the project; a bindings file beside it counts only for a kind the file cannot express yet. Run `uip <codedapp|function|codedagent> resources add <name> --kind <kind>`, `list` or `sync --all` from the project folder (a coded app's `source/`). No folder (or `.`) makes it the solution's own resource, never an imported same-named one. To drop one, delete its line: `uip solution resources remove` alone is undone by the next `refresh` or `pack`.
- **`projects add` / `import` may leave `Data.ResourcesPending: true`.** The resources then arrive at the next `refresh`, `pack` or `upload`; a coded app needs `uip tools install codedapp` first.
- **Refresh never overwrites a resource imported from the cloud** (pull a cloud change with `resources edit --source remote`), **and never removes a declaration a project stopped binding**: when it warns that a process or app is declared but no project binds it, deploy still provisions it until you run `resources remove <key>`.
- **A failed Resource Catalog lookup is not a "not found".** On a 401/403, an outage, or no login on `pack`, nothing is created for the binding. Refresh exits 0 with a warning; `pack` and `upload` fail (`permission_denied`, `authentication_required`, `rate_limited`, `server_error`). For CI on an external app: refresh under a user login, commit `resources/`, then pack in the pipeline.
- **`resources add --source local` accepts kinds that cannot be virtual** (process, app, index, entity) and they fail only at deploy. When refresh warns `Link it before deploy`, link it with `deploy config link`. A same name with a different `--type` is refused; `--type ""` is refused.
- **`resources edit --patch` keys must match the casing `resources get` prints** (`Value`, not `value`); a mismatched key is ignored.
- **`resources remove` refuses** a project's own resources, a resource another one references, and a `package` declaration (`invalid_argument`).
- **`Resource key <key> is used by: <files>`**: two files share a key. Keep the one other files and bindings reference by name, delete the rest, then refresh. For `(missing)` or `""` keys the files are different resources: give each its own key.

**Pack**

- **On a failed pack, read `Data.Projects`**, not `Message`: one entry per member with `Path`, `Type`, `Result` and `Findings` (`Source`, `ErrorCode`, `FilePath`, `ActivityIdRef`). `Message` names no file.
- **Governance does not gate.** When AutomationOps cannot be asked (unreachable, or an external-app login) `pack` still exits 0 with the shipped rules or your `--governance-file-path`; the only sign is a stderr warning, which `--log-level error` hides. A stage that must enforce governance reads that warning.
- `--governance-file-path` takes the AutomationOps export as exported, envelope included; the inner `data` alone is refused, and an unreadable file fails the pack.
- **`--feed-folder` adds that folder's package feed to the tenant's library feeds; it does not replace them.** For a folder that uses the tenant package feed, that is the tenant Processes feed, as the Robot uses it. An unknown folder, or a feed that cannot be resolved, fails the command. NuGet has no source priority: never publish one id and version with different content to both.
- **`--exclude-configured-sources` leaves only the tenant's library feeds, the `--feed-folder` feed and the ones you name.** Restore then works only where the tenant includes the host libraries feed (UiPath-Official on Automation Cloud); otherwise pair it with a `NuGet.config` that points at your mirror.
- **`solution pack` builds every coded app** (install when `node_modules/` is missing, then the `build` script, with the lockfile's package manager) and caches the result in `.uipath-build.json` — git-ignore it. A failed build is `invalid_argument` / `RetryWillNotFix`: fix the build, don't retry. A failed install is `execution_failed` / `RetryLater`. The build runs without `UIPATH_CLI_AUTH_TOKEN` / `UIPATH_ACCESS_TOKEN`. `--dry-run` and a `.uis` input install from scratch. No HTML entry point under `config.bundlePath` fails the pack: build the app or repoint the path.
- **`solution cleanup` has no prompt and no `--yes`**, and the feeds it resolves decide what it deletes. Run it against the feeds you pack against, run `--dry-run` first, and commit the tree.

**Publish, deploy, Studio Web**

- **Publish 409**: bump the version and pack again. Never delete a published version unless the user asks: `packages delete --yes` is the only check.
- **`deploy list --folder-key` takes the key of the `FolderPath` folder.** A row's `FolderKey` is the solution folder one level below it and matches nothing. `--folder-path` needs the full path, and subfolders are not included.
- **A feed that could not be searched is not a missing name.** When the failure's `ErrorCode` is not `not_found`, the name may be right: follow `Instructions`.
- **`upload` 401/403**: when `Instructions` name `invalid_token`, Studio Web rejected the token itself, so one fresh `uip login` (in CI, a new token) is worth a try. Any other 401/403 is not a login problem (`uip login` returns the same token, and a user's 401 still reads `authentication_required`): check the identity's Studio Web access (`StudioWebS2S` grants for an external app). A `SolutionId` from another tenant answers 404, not 401/403. Upload error 20039 / HTTP 500 is a failed overwrite: `Message` holds Studio Web's reason (`invalid characters` means a project file name it rejects; rename it).
- **When `deploy run` refuses a connection's values** (`CNS1039` for `pollingInterval`, a 400 `5005` for `connectorVersion`), its `Instructions` name every broken value with the `deploy config get` / `deploy config set` fix, so set every value they list, not only the one the server named, before re-running with `--config-file`. `uip maestro flow nodes configure` leaves `connectorVersion` out when Integration Service could not return the connection. A connection no node uses can go instead: `uip solution resources remove <key>`, then pack again.
- Deploy, activate, upgrade, drafts, uninstall and deployment configuration: the `uipath-solution` skill and each command's `--help` cover them; failures carry the next step in `Instructions` and `NextSteps`.

## Commands near a solution

`uip login` · `uip or folders|assets|queues|buckets|libraries` · `uip rpa` · `uip maestro` · `uip agent` / `uip codedagent` · `uip codedapp` · `uip function` · `uip df` · `uip is` · `uip tools`.

## UiPath documentation

Check the UiPath docs instead of guessing how UiPath products work: start at `https://docs.uipath.com/llms.txt`.
