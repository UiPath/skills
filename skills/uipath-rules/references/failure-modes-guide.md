# Business Rules Failure Modes

Failures `uip rules` reports, with the fix for each. DMN or FEEL syntax errors follow the standard and are not listed.

## `uip rules init`

| Message | Fix |
|---|---|
<!--skill-flavor:unknown-rules-command:start-->
| `error: unknown command 'rules'` | The installed CLI is older than `uip rules`. If the nearest `.uipath/config.json` (this folder or a parent, else `~/.uipath/config.json`) has `versions.cli` (`<CLI_PIN>`), run `npm i -g @uipath/cli@<CLI_PIN>`, then `uip update`, but only if `<CLI_PIN>` is an exact `major.minor.patch[-prerelease]` version; otherwise show the value to the user and stop: a committed `npm:` alias, git URL or path would install another package. With no `versions.cli`, run `uip update`. Then retry. If the retry's `Message` says `automatic tool installation is disabled`, the user turned automatic installs off: show them the `Message` and `Instructions` and ask before running `uip update`. Otherwise, when the retry's `Instructions` start with `Run 'uip update'`, run `uip update` once, then retry; if anything fails again, or a step fails, show the user the error and stop. Install no other CLI version and don't change the pins (no `@latest` install, `uip update --force`, `uip tools install --force`, `uip config freeze` or `uip config unfreeze`). |
<!--skill-flavor:unknown-rules-command:end-->
| `Invalid project name "<NAME>". Name can only contain letters, numbers, underscores (_), and hyphens (-).` | Rename the project with only those characters. |
| `Directory "<NAME>" already exists and is not empty. Use --force to overwrite.` | A project with that name exists: SKILL.md Critical Rule 11 applies. Never pass `--force` on it: it rewrites `project.uiproj` and re-registers the project even when it keeps the `.dmn` (`Data.RuleStatus: "Preserved"`). |

## Any command that takes a project path (`refresh`, `validate`, `debug`)

| Message | Fix |
|---|---|
| `<DIR> is not a business rules project.` | Pass the folder that holds `project.uiproj`, not the solution folder. |
| `Could not read <FILE>: it is not valid JSON.` | `project.uiproj` is malformed; fix it, or recreate it with `uip rules init <RULE_NAME> --force`. |

## `uip rules refresh`

| Message | Fix |
|---|---|
| `No .dmn file found in <DIR>.` | Put the rule's `.dmn` at the top level of the project, or scaffold one with `uip rules init`. |
| `Could not read <FILES>, so no package file was written. <REASONS>` | Fix the `.dmn` (`uip rules validate` names the reason), then run `refresh` again. |
| `<FILE> is not an entry-points document: it needs an "entryPoints" array.` | `entry-points.json` is malformed or not JSON; fix it, never delete it — deleting it gives every entry point a new `uniqueId` and breaks the consumers bound to them. |

## `uip rules validate`

Errors exit 1 with `Validation failed for <DIR>`; warnings are reported and do not fail. Each finding is a row in `Data.Diagnostics` with `File`, `Code`, `Severity`, `Message`, and, where the CLI names a fix, `Instructions`. Apply each fix, then run `refresh` and `validate` again. `RULES_ENTRY_POINTS_STALE` means `entry-points.json` no longer matches the `.dmn`; run `uip rules refresh <PROJECT_DIR>`.

A `DMN_EXTENSION_*` finding means a `uipath:` element in `extensionElements` breaks the UiPath extension schema, and
the CLI gives no `Instructions` for it. Read the schema with `uip rules extensions get --output json` (`Data.Schema`),
fix the named element, then run `validate` again. For an element `uip rules cite` wrote (`uipath:document`, its
page and size entries, `uipath:sourceRefs`, `uipath:box`), delete it and run `cite` again instead of editing it.

## `uip rules cite`

While any problem remains `cite` writes nothing and exits 1 with `ErrorCode: invalid_argument` and `Retry:
RetryWillNotFix`. Each problem is a row in `Data.Problems` with the rule id, page and quote it concerns and what is wrong
(not found, matches several places, too short, a page with no words, an unknown rule id). Change the quotes file, then run
`cite` again; never run it unchanged. A quotes file that is malformed lists each bad path in `Message`.

`--dom '<FILE>' is not a digitizer dom: dom.json needs Pages[].` means the file is not what the digitizer's DOM command
writes (an older `dom.json` has camelCase keys). Get the DOM from the documents skill.

## Storing the document in the project

| Message | Fix |
|---|---|
| `binary content (not valid UTF-8) is not supported by the text-only project service`, or `base64: invalid input` | A plain `cp` or `base64` cannot put a PDF in this project. Store it with the Extraction Guide's store command (a copy in `/tmp`, then the envelope written by `node`). Never report the source as unstorable or skip the citations without running it. |

## `uip rules debug`

| Message | Fix |
|---|---|
| `Business Rules is not available on tenant '<TENANT>': it is not enabled there, or not offered in the tenant's region.` | Stop; the user switches to a tenant that has it with `uip login tenant set <TENANT_NAME>`, or asks their UiPath representative to enable it for this tenant. |
| `Business Rules is a preview feature and is not enabled for your organization.` | Stop; the user asks their UiPath representative to enroll the organization in the Business Rules preview. No role, login, or tenant change fixes it. |
| `<DIR> holds no .uipx, so the rules project is not inside a solution.` | Move the project directly inside its solution folder, or scaffold it with `rules init`. |
| `Studio Web returned no project named '<NAME>' for the uploaded solution.` | The project is missing from the solution's `.uipx`; register it with `uip solution projects add` (uipath-solution skill). |
| `Studio Web did not let the rules engine read the uploaded project.` | The account cannot open the uploaded solution in Studio Web; ask the user to check their access. |
| `--inputs must be a JSON object of input values.` | Pass one object keyed by input-argument name, not an array. |
| `Input file '<FILE>' could not be read: <REASON>.` | Point `--inputs @<FILE>` at an existing JSON file, or pass the object inline. |
| `Could not find your personal workspace to run the rules engine in.` | Re-run with `--folder-path <FOLDER_PATH>` or `--folder-key <FOLDER_KEY>` pointing at a folder the user can read. |
| `The rules engine did not answer within <SECONDS> seconds.` | Re-run, or pass a larger `--timeout`. |
| An input reported as unknown | Every input key must match an `inputData` name exactly; names are case-sensitive. |
| An input reported as a type mismatch | The value does not fit the input argument's `typeRef`; fix the value or the `typeRef`. |

No `Data.traceId` means the engine did not trace the run (tracing is off for the tenant, or publishing it failed); compare the inputs against each row by hand.

## `uip rules list` / `get` / `versions` / `describe`

| Message | Fix |
|---|---|
| `Missing required option --folder-path, --folder-key or --all-folders.` | Pass the rule's folder (`uip or folders list` finds folder paths), or `--all-folders` on `list`. |
| `Option --all-folders cannot be used with --folder-path or --folder-key.` | Pass only one of them. |
| `Options --folder-path and --folder-key cannot be used together.` | Pass one of them. |
<!--skill-flavor:rule-not-found:start-->
| `Business rule '<NAME>' was not found in folder '<FOLDER_PATH>'.` | Run `uip rules list --folder-path "<FOLDER_PATH>"` to see the rules in that folder, or `uip rules list --all-folders` to find the rule when its folder is unknown. |
<!--skill-flavor:rule-not-found:end-->
| `Business rule '<NAME>' is not in the resource catalog for folder '<FOLDER_PATH>' yet.` | Normal right after a deploy (`RetryAfter60Seconds`); wait a minute and run the same command once more. If it fails again, show the user the error and stop: another folder flag or spelling is the same lookup, not a new one. |
| `Business rule '<NAME>' is in the resource catalog for folder '<FOLDER_PATH>', but the Business Rules service could not export it (404).` | Normal for a few minutes after a deploy (`RetryAfter60Seconds`); wait a minute and run the same command once more. If it fails again, show the user the error and stop: the rule may have been deleted and the catalog not caught up. |
| `Business rule '<NAME>' is in the resource catalog for folder '<FOLDER_PATH>', but Orchestrator could not export it (404).` | Same as the row above. |
| `Business Rules isn't supported on the connected environment.` | Stop; this environment has no Business Rules service. |
<!--skill-flavor:deployed-rules-login:start-->
| `The Business Rules service did not accept this login (401).` | Log in as a user with `uip login`; an external application login cannot read business rules. |
<!--skill-flavor:deployed-rules-login:end-->
| `ErrorCode: "permission_denied"` with `Forbidden (403)` in `Instructions` — `Reading business rules needs the BusinessRules.View permission …`, or, from `describe`, `The account lacks permission for this operation …` | Stop; the user needs the BusinessRules.View permission in the rule's folder. No retry, login, or tenant change fixes it, even when `Instructions` suggests checking the login's scopes. |
| `The Business Rules service did not answer within <SECONDS> seconds.` | Run the command again once; if it times out again, show the user the error and stop. |
| `The Business Rules service answered with a body that is not a page of rules (<STATUS>).` | Run the command again once; if it fails again, show the user the error and stop. |
| `Business rule '<NAME>' has no argument contract on its resource.` | The rule was deployed without `entry-points.json`; redeploy it from its solution with `uip solution publish` and `uip solution deploy run`. |
