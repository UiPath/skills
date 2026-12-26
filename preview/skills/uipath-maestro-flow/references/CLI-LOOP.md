# Authoring and product-CLI loops

<!--skill-flavor:loop-choice:start-->
Choose one loop before any build command, as [SKILL.md — Lifecycle](../SKILL.md#lifecycle) says:

- For product-CLI validation/debug, or when `flowSdk.emitOnly`/`FLOW_SDK_EMIT_ONLY=1` is enabled, use only the product-CLI loop. Its scaffold and full command block are in SKILL.md; the debug flags and projections here are only for runtime-evidence bars.
- Otherwise use this file's local gates.

In product mode, create the solution/project scaffold immediately after choosing the loop, before authoring. After the source first compiles, emit it into that nested project artifact, not `/tmp`, and keep the artifact current after every source edit.
<!--skill-flavor:loop-choice:end-->

Tenant discovery is not a loop phase.
First choose the node ([SKILL.md, "Choose the node before writing it"](../SKILL.md)), except in a [draft skeleton](draft-skeleton.md), which defers discovery to *Build it*; `check` cannot flag a node never written, so a script or `mock()` substitution goes unflagged.
Author from the task's words; source `check` names every owed tenant call with its exact `registry prepare` command ([registry-loop.md](registry-loop.md)).
Run the printed commands once, after the cheap pass finds all other errors.

Do not mix loops or use one mode as the other's probe; their output layouts and evidence contracts differ.

## Source-model and brownfield judgment

A source is read, never run.
The SDK parses the `.flow.ts` and evaluates a static subset: builder chains, constants, small helper functions, and `map` over static values work.
Code that computes at load time does not (a loop that pushes steps, a value read from the environment or a file, a network call); `check` and `compile` refuse it by name (`SOURCE_NOT_STATIC` and the `SOURCE_HELPER_*` codes).
The package entry modules hold types and stubs: a script that imports the builders and runs them itself does nothing useful, and nothing needs it.
Use Flow Branch, Switch, Loop, and action nodes for runtime decisions and work; use a native `if` or `for` only for deliberate author-time graph generation that stays inside the static subset.

When editing an existing Flow, edit the supplied `.flow.ts`, preserve existing step names and unaffected wiring, and route an edge through an inserted step rather than retaining the old bypass.
If given only raw `.flow` JSON, decompile it ([brownfield.md](brownfield.md)); these before/after judgments cannot be established from the final artifact.

## Installing the package

<!--skill-flavor:install-package:start-->
Skip the install only when version 7 or later of the SDK is already installed: `npm ls -g @uipath/maestro-builder-sdk` lists a `7.` version, or a prepared workspace has `node_modules/@uipath/maestro-builder-sdk` whose `package.json` `version` starts with `7.` or higher (a workspace copy is used before a global one).
A copy older than 7 is the previous SDK, not this preview: install version 7 as below, and when a workspace copy older than 7 shadows it, tell the user which version the workspace holds instead of authoring against it.
Every `uip maestro flow` authoring verb (`check`, `compile`, `decompile`, `merge`) and every `uip maestro registry` verb runs from the installed package, so all of them refuse until it is installed; the package cannot bootstrap itself.

Install the preview of `@uipath/maestro-builder-sdk` 7 (a `7.0.0-alpha.N` release, dist-tag `alpha`) globally, once per machine, so the workspace needs no `package.json` or `node_modules/`:

```bash
npm install -g @uipath/maestro-builder-sdk@alpha
```

The preview is published to the team's internal registry only: the registry for the `@uipath` scope must be configured with its authentication (`npm config get @uipath:registry`).
After E401 or E404, tell the user to configure the `@uipath` scope's registry and its authentication themselves, outside the conversation (their `.npmrc`, or `npm login --scope=@uipath --registry <REGISTRY_URL>`), then stop.
Never ask for, accept, read, or print a token or password; do not route around the registry.
After EACCES, do not use `sudo`; install into the workspace instead, which `uip` also finds.
Report other failures (including timeout or mirror refusal) for the user's network and registry to fix.

A pre-release sorts below its release: a project floor of `7.0.0` (`flowSdk.minVersion`) is not met by `7.0.0-alpha.N`.
When `uip` reports the SDK below minimum, upgrade the copy its `Instructions` name (global or workspace).

### Where the API reference is

The installed package holds the shipped API reference: `dist/api-index.md` (symbols), `dist/api-members.md` (fields and methods), `dist/bpmn-api.md` (BPMN builder methods), and the declarations `dist/index.d.ts`, `dist/bpmn/bpmn-sdk.d.ts`, `dist/case/case-sdk.d.ts`.
Find the package folder with:

```bash
node -p "require.resolve('@uipath/maestro-builder-sdk/package.json',{paths:[process.cwd()]})"
```

On error the copy is global: its folder is `$(npm root -g)/@uipath/maestro-builder-sdk`.
Rows give package-relative spans; see [author.md](author.md#api-index-lookups).

### Ask the SDK what it supports

Read this even when the SDK is already installed.
The SDK says which features it has: run `npx --no flow-sdk capabilities`.
`--no` stops npx from downloading anything: it runs the workspace copy, else the global one.
The command prints the name and version, then one feature name per line; `--json` prints one object, `{"ok":true,"name":...,"version":...,"capabilities":[...]}`.
Test one feature with `npx --no flow-sdk capabilities | grep -qx <name>`.

- The list prints and has the name: the feature is there.
- The list prints and lacks the name: the feature is not there; install the preview.
- `error: unknown command 'capabilities'`: the SDK is the older package, not this preview. Install the preview.

| Name | Feature |
|---|---|
| `flow-check-baseline` | `check --baseline <original>.flow` (the same as `--original`; [brownfield.md](brownfield.md#check-only-what-you-changed)) |
| `flow-merge-source` | `merge <Name>.flow.ts --original <Name>.flow`, from the `// @decompiled-from` stamp |
| `flow-decompile-scripts` | decompile prints scripts as functions and takes `--scripts string` |
| `flow-script-metadata` | the `$metadata` parameter of a script function |
| `flow-entry-point-default` | `.entryPoint(id, spec, { default: true })` ([manual-trigger.md](manual-trigger.md#multiple-entry-points)) |
| `prepare-resource`, `prepare-folder-key` | `registry prepare --entity` / `--kind` (no connector key), and `--folder-key` |
| `search-activity-type-id` | `registry search --activity-type-id` |
| `project-min-version` | `flowSdk.minVersion`, below |
| `lint-command` | `flow-sdk flow lint <source>`, a reader-only check |

To pin one SDK floor for a project, add `"flowSdk": { "minVersion": "<version>" }` to its `package.json`.
`compile`, `check`, `decompile`, and `merge` then refuse an older SDK with exit 2 (`SDK_BELOW_PROJECT_FLOOR`), and the message names the upgrade.
<!--skill-flavor:install-package:end-->

## Local authoring hard gates

<!--skill-flavor:local-gates:start-->
Use this section only with emit-only disabled.
Source `check` is the fast no-output loop.
It reads the source (it never runs it), type-checks it against the package's shipped declarations (compiler errors come with file, line, and column), judges each node's inputs against its definition from the registry lock, and reports every finding with its `fix`.
`compile` emits; it does not run `check` and writes any serializable flow, so run `check` clean before relying on a `compile`, and never report a flow done with a `check` error.
There is no compiled-artifact `check`; `validate` is that rung.
`validate` judges connector and other tenant nodes against the node cache `uip maestro flow registry pull` wrote for your login; after a stale-handle error, run `uip maestro flow registry pull --force` once and validate again.
For a brownfield edit, `check` reads the original from the stamp, or `--original <original.flow>` ([brownfield.md](brownfield.md#check-only-what-you-changed)).

Run this sequence in order; run `registry prepare` only for what `check` names:

```bash
uip maestro flow check .flow-sdk/<Name>.flow.ts
# run each fix the check printed, with the exact command it prints, for example:
uip maestro registry prepare <node type>
uip maestro registry prepare <connector-key> --connection '<name>' --folder '<name>'
uip maestro flow check .flow-sdk/<Name>.flow.ts    # re-check until clean
uip maestro flow compile .flow-sdk/<Name>.flow.ts -o <Name>.flow
uip maestro flow validate <Name>.flow --output json
```

- `check` exits 1 while an error stands.
  Review warnings deliberately; task or release policy determines whether one blocks release.
  Ignore an error only when its own message says to.
- `compile -o` overwrites only an absent file, a scaffold stub, or its own last output; onto anything else it refuses and names `merge` and `--force` ([brownfield.md](brownfield.md#compile-never-overwrites-what-the-designer-changed)).
  On a fresh scaffold, the first `compile` may come before the first clean `check`: see [the first check](brownfield.md#the-safe-project-loop).
- `--json` on any verb prints one object: `ok`, `errors`, `warnings`, and `diagnostics[]` with `code`, `severity`, `message`, `unit`, `origin`, and `fix`.
  Under `uip` the same data is `Data.Diagnostics` with PascalCase members and `Result: "Success" | "Failure"`.
- `--source`, `--package`, `--library`, `--connectors-local`, `--bindings`, and `--resources` on `check`/`compile` have no effect on this package, and `--graph` is not built.
  Do not add them to a command; an older command line that carries `--source` still runs, and the flag is ignored.
- `check --no-types` skips only the TypeScript findings.

Layout is not a step in this sequence.
`compile` lays out a source with no `.layout()` the way `uip maestro flow format` does, so the file is ready for `solution upload`, `flow debug`, or a designer.
Do not run `format` on a merged brownfield file, or on one whose source sets `.layout()`: `format` re-lays out every node, so it discards the positions the author chose.
See [`operate.md`](operate.md#layout-of-the-emitted-flow).
<!--skill-flavor:local-gates:end-->

## Product-CLI scaffold

<!--skill-flavor:product-cli-scaffold:start-->
The scaffold (`uip solution init`, `flow init --sdk-source` for the seed, and `--automate` for a Maestro Automate project) is in [SKILL.md — Project layout](../SKILL.md#project-layout); keep it there so copies cannot drift.
<!--skill-flavor:product-cli-scaffold:end-->

## Product-CLI packaging: emit-only

Emit-only rules (mode selection by `package.json`, `compile`/`check` behavior) and the compile, validate, refresh, debug block are in [SKILL.md — Lifecycle](../SKILL.md#lifecycle).
The following adds runtime-evidence detail.

## Product validation and conditional bindings

### Reading product validation

The JSON envelope has top-level `Result`; successful validation also reports `Data.Status: "Valid"` and may contain `Data.Warnings`. Treat warnings as failures except the reviewed shared-connection advisory and `err()` read diagnostics in [`error-handling.md`](error-handling.md#reading-the-failure). Preserve an exception's exact code/text and rationale; do not broaden the allowlist.

`[UNRESOLVED_BINDING]`: the `.flow` lacks the `bindings[]` row a step's `<bindings.NAME>` placeholder needs, and Studio Web refuses to publish it.
Re-emit once through the loop in use, then validate again:

- A new flow: `compile` its source (after the `registry prepare` that `check` printed for the connection).
- An existing `.flow`: `check` and `merge` the decompiled source ([the safe project loop](brownfield.md#the-safe-project-loop)); `merge` re-derives the connection rows from the ledger.
- [A supplied source](brownfield.md#a-supplied-source): rerun its merge. Do not decompile: decompile would overwrite the supplied source.

Validate reads only the `.flow`, so `bindings_v2.json` and solution resources cannot explain it.
A connection that still compiles to the placeholder (the empty GUID, `LEDGER_ROW_MISSING`) is the usual cause: run the `registry prepare ... --connection ... --folder ...` command, then re-emit.
Any other placeholder (queue, IxP) that remains after the merge: report the node and the placeholder.

A warning with no fix in this skill gets one bounded experiment ([below](#bounded-completion)), then is reported as a failure with its code and node.

### Bounded completion

Match final evidence to the acceptance bar after the last edit:

- Validate-only: require `Data.Status: "Valid"` plus the required structural self-check, then stop; do not debug merely for confidence.
- For each distinct behavior claim named by the bar, plan at most one bounded debug with inputs/attachments that exercise it; combine compatible claims and do not repeat equivalent inputs.
- If one unknown blocks final wiring, run one bounded experiment distinguishing the choices, apply its answer, and return to final emit/validate. If it does not settle the choice, stop experimenting: ask, or headless, take the most defensible choice and list it under Open questions. Do not create scratch-solution families.

If evidence cannot be obtained within the bound, report the evidence boundary rather than repeating debug launches.

### Managed HTTP: authored connection bindings

`http({ managed: true, ... })` requires a real connection and folder for connector-authenticated product debug.
Select an enabled HTTP connection and read its real name and folder:

```bash
uip is connections list --all-folders \
  --output-filter "[?ConnectorKey=='uipath-uipath-http'].{Id:Id,FolderKey:FolderKey,Name:Name,Folder:Folder}"
```

Name them in the node, then run the `registry prepare` that `check` prints (`uipath-uipath-http --connection <name> --folder <name>`):

```ts
http({ managed: true, method: 'GET', url: '/me',
  connection: '<CONNECTION_NAME>', folder: '<FOLDER_NAME>' })
```

`compile` writes the connector-authenticated node detail and the required product bindings into `.flow` from the ledger row.
Do not patch them into the artifact after emission; compilation overwrites that edit.
Omit both options only for manual/implicit authentication.

## Refresh, debug, and preserve evidence

<!--skill-flavor:debug-flags:start-->
`flow debug` takes the project directory, not the `.flow` file; run resource refresh first. From the solution directory, `<Name>` names the project. A `500` at `prepare-custom-debug` is transient: retry once. A `403`/`404` there comes from a folder flag: drop it unless the account has no personal workspace ([operate.md](operate.md#debug--a-real-end-to-end-run)). Use only flags required by the claim:

| Need | Exact form |
|---|---|
| JSON inputs | `-i '{"name":"value"}'` or `--inputs @inputs.json` |
| File input | `--attachment <input-name>=<path>`; repeat for multiple files |
| Folder | omit it; debug uses your personal workspace. With none (service-principal or CI token): `--folder-id <number>` |
| Start trigger | `--entry-point <trigger-node-id>`; omit to start at the default root |
| Poll bound | `--timeout <seconds> --poll-interval <milliseconds>`; keep the stated task bound |
| Compact read-back | `--output-filter "<JMESPath>" --output json` |
| Quiet logs | `--log-level error`, or `--log-file <path>` to move them off the stream entirely |
<!--skill-flavor:debug-flags:end-->

<!--skill-flavor:debug-readback:start-->
### `--output-filter` is JMESPath, and three things about it are worth knowing

Use `'single-quoted'` for a string literal, not `` `backticked` ``; backticks delimit a JSON literal, so `` `Completed` `` is invalid. Both forms below work; prefer the first (its failure is loud), wrapped in DOUBLE quotes so the inner `'…'` survives the shell:

```bash
--output-filter "elementExecutions[?status!='Completed']"     # raw string literal
--output-filter 'elementExecutions[?status!=`"Completed"`]'   # JSON literal
```

Project from `Data`, not the envelope: `Result` and `Code` remain top-level, so a filter naming `finalStatus` reads `Data.finalStatus`. Filter rather than pipe through `jq`; a rejected filter exits non-zero with a parse error, so fix it rather than falling back to `--output json | jq`.

### Ready-made projections — copy one, do not compose your own

Use the narrowest verified projection that answers the claim:

```bash
# Did it finish? The cheapest possible check.
--output-filter "{status:finalStatus,instance:instanceId}"

# The standard read-back: status, where to look, what did NOT complete, the
# flow's declared outputs — one <Out>:variables.globals.<Out> pair per output —
# and incidents.
--output-filter "{status:finalStatus,instance:instanceId,url:studioWebUrl,\
failed:elementExecutions[?status!='Completed'].{id:elementId,status:status},\
weatherVerdict:variables.globals.weatherVerdict,incidents:incidents}"

# Every global, including each step's raw output — diagnosis only (see below).
--output-filter "variables.globals"

# Every element's status, when you need the path the run actually took.
--output-filter "elementExecutions[].{id:elementId,status:status}"
```

`variables.globals` is a flat map whose keys may contain dots. A step output is `"<step>.output.<field>"`, alongside each declared global's bare name:

```jsonc
{ "product": 42, "start.output.a": 6, "multiply.output": 42, "multiply.error": null }
```

Read bare globals as `variables.globals.product`; quote dotted keys, flipping shell quoting:

```bash
--output-filter '{status:finalStatus,raw:variables.globals."multiply.output"}'
```

Name only globals needed by the claim; never project all for a verdict. Each step output is whole (HTTP response body/headers, or a connector's full record). One geocoding call can make hundreds of lines; `tail`/`head` can drop `status` and `failed`, requiring another `flow debug` run (~30 s against the cloud). Name each declared output and add a step output only when that step is the claim.

A completed envelope has no `incidents`; its `Data` carries `finalStatus`, `entryPoint`, `instanceId`, `studioWebUrl`, `jobKey`, `runId`, `folderKey`, `solutionId`, `variables`, and `elementExecutions`, plus `variablesFetch` when variable reading retried; `variablesError` replaces `variables` when it fails. Thus `incidents:incidents` is `null`. A fault usually carries `Data.incidents` (absent if PIMS returns none or fetching fails); `--output-filter` projects failure `Data` too, so add `incidents:incidents` to keep them. If missing, fetch with the separate `debug-instance incidents` command below using the returned `instanceId`. With `variablesError`, outputs are unknown, not empty: run the re-read command its `Instructions` give.

For direct-input evidence (a real run: [ask first](operate.md#debug--a-real-end-to-end-run)), refresh first and retain `Result`, status, instance, URL, failed executions, required declared outputs (`<Out>` is each `direction: out` global), and incidents:

```bash
( cd '<Solution>' && uip solution resources refresh --solution-folder . --output json )
( cd '<Solution>' && uip maestro flow debug <Name> --log-level error \
  --inputs @inputs.json \
  --output-filter "{status:finalStatus,instance:instanceId,url:studioWebUrl,failed:elementExecutions[?status!='Completed'].{id:elementId,status:status},<Out>:variables.globals.<Out>,incidents:incidents}" \
  --output json )
```

The envelope still carries `Result`; the projection selects `Data`. `Completed` with expected globals and empty `failed` evidences the product-runtime path; process exit code alone does not. Omit the filter only to diagnose an unretained field. Fetch incidents by `instance` only when a failed run has no `Data.incidents` (`null` in a projection) or the projection dropped it:

```bash
uip maestro flow debug-instance incidents <instanceId> \
  --output-filter "[*].{E:ElementId,C:ErrorCode,M:ErrorMessage,D:ErrorDetails}"
```

`ErrorDetails` commonly contains the service response or unresolved-resource value omitted by the summary.
<!--skill-flavor:debug-readback:end-->

## CLI output conventions

Use `--output json`, not `--format json`; use `--output-filter '<JMESPath>'` for `Data`. Successful commands may print progress/update text to stderr, so judge success from structured `Result`, status, outputs, and incidents—not stderr.

Product debug creates real side effects. Use sandbox resources and serialize runs sharing queues, issues, mailboxes, or other mutable tenant state.
