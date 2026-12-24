# Solution file and commands

**Short version:** `<Name>.solution.ts` default-exports `solution(name).projects(…).resources(…).build()`. The file states what the solution holds. `solution-sdk` compares it with the folder and runs one `uip solution` command per difference. This page lists every construct and every verb, each with an example.

Contents: [The file](#the-file) · [Constructs](#constructs) · [Local resources](#local-resources-queue-asset-bucket) · [`remote.*`](#remote-cloud-resources-no-member-binds) · [`connection()`](#connection-a-connection-the-deploy-creates) · [`rawResource`](#rawresource-kinds-with-no-constructor) · [`.environment()`](#environment-per-environment-deploy-settings) · [Verbs](#verbs) · [Files the SDK writes](#files-the-sdk-writes)

## The file

```ts
// InvoiceAutomation/InvoiceAutomation.solution.ts
import { asset, bucket, env, project, queue, remote, solution } from '@uipath/maestro-solution-sdk';

export default solution('InvoiceAutomation', { id: '<SolutionId from InvoiceAutomation.uipx>' })
  .projects(
    project('./Intake', { id: '<its Id in the .uipx>' }),  // an existing member
    './Reporter',                                                          // a plain path works too
    project('./Claims', { type: 'Case' }),                                 // new: apply runs `case init`
  )
  .resources(
    queue('InvoiceQueue', { maxNumberOfRetries: 3 }),
    asset('ApiKey', { type: 'Text' }),
    bucket('Invoices', { description: 'Scanned invoices' }),
    remote.library('Finance.Common'),
    remote.queue('Escalations', { folderPath: 'Sales/CRM' }),
  )
  .environment('prod', {
    set:  { ApiKey: { value: env('PROD_API_KEY') } },
    link: { InvoiceQueue: { folderPath: 'Finance/Prod', name: 'InvoiceQueue' } },
  })
  .build();
```

- It sits beside `<Name>.uipx`, in a folder named after the solution.
- `export default` the builder or its `.build()`; both work.
- Every verb takes the file as `<source>`: `InvoiceAutomation.solution.ts`, or `InvoiceAutomation` (the `.solution.ts` is added).

## Constructs

| Construct | Declares | Example |
|---|---|---|
| `solution(name, { id })` | The solution and its `.uipx` `SolutionId` | `solution('Billing', { id: '<SolutionId>' })` |
| `.projects(…)` | Members, by folder. Call it more than once to add more | `.projects('./Intake', './Reporter')` |
| `project(path, { id })` | An existing member, with its `.uipx` `Id`. Its type is read from its own `project.uiproj` / `project.json` | `project('./Intake', { id: '556dec2b-…' })` |
| `project(path, { type })` | A member whose folder holds no project yet. `apply` runs that type's `init` | `project('./Claims', { type: 'Case' })` |
| `queue()`, `asset()`, `bucket()` | Local resources, created on deploy | `queue('InvoiceQueue', { maxNumberOfRetries: 3 })` |
| `connection(name, { connectorKey })` | A connection the deploy creates | `connection('SlackConn', { connectorKey: 'uipath-salesforce-slack' })` |
| `remote.<kind>(name, { folderPath })` | A cloud resource no member's bindings name. Kinds: `queue`, `asset`, `bucket`, `process`, `library` | `remote.queue('Escalations', { folderPath: 'Sales/CRM' })` |
| `rawResource({ … })` | A kind with no constructor, with its resource file's content less `key` | `rawResource({ kind: 'index', name: 'PolicyDocs', apiVersion: 'ecs.uipath.com/v2', spec: { name: 'PolicyDocs', indexConfigurationJson: '' } })` |
| `env('NAME')` | A value read from an environment variable when a deploy config is written. Never stored | `asset('ApiKey', { value: env('API_KEY') })` |
| `.environment(name, { set, link })` | One environment's deploy settings | below |

**Member types `apply` can scaffold.** `Flow` (`uip maestro flow init <Name> --skip-solution-registration --sdk-source`), `Case` (`case init`, then `case decompile` to write `.flow-sdk/<Name>.case.ts`), `Bpmn` (`bpmn init`, then `bpmn decompile` to write `.flow-sdk/<Name>.bpmn.ts`). `Case` also accepts `CaseManagement`, `Bpmn` accepts `ProcessOrchestration`. A member must sit inside the solution folder.

**Only Flow, Case and BPMN members go in `.projects()`.** Any other type (RPA, agent, coded agent, coded function, API workflow, AppV2 coded app, a type the SDK does not know) is foreign: its own tool registers it, and listing it is refused (`SOLUTION_MEMBER_FOREIGN`), with or without a `type`. For example, `project('./Rp')` on an RPA project fails `check`; delete the line, and `apply` shows `= project   Rp                   (RPA; not managed by the solution file)` ([Foreign members](sdk-route.md#foreign-members)).

**A member's source goes in after `apply` creates it.** Every `init` refuses a folder that holds anything, and `apply` never passes `--force`. Order: declare `project('./Intake', { type: 'Flow' })`, `apply --no-refresh`, then edit `Intake/.flow-sdk/Intake.flow.ts`, `Claims/.flow-sdk/Claims.case.ts` and `Escalation/.flow-sdk/Escalation.bpmn.ts`, the sources `apply` wrote. Keep sources in `.flow-sdk/`: `uip solution pack` packs a `.ts` at the member root into the project. A source written first makes `apply` refuse with `SOLUTION_SCAFFOLD_NOT_EMPTY`.

**Membership is by name.** A library is never a member (`SOLUTION_LIBRARY_MEMBER`): publish it on its own and declare it with `remote.library('<name>')`.

**What not to declare.** A cloud resource a member binds (a queue a flow reads, a connection a connector step uses) comes from the member's bindings through refresh. Write nothing for it. A member's own package and process files are the member's.

## Local resources: `queue`, `asset`, `bucket`

Option names are the field names in the resource file under `resources/solution_folder/`, so there is one spelling to learn.

| Kind | `type` → stored type | Options |
|---|---|---|
| `queue(name, opts)` | none | `enforceUniqueReference`, `encrypted`, `acceptAutomaticallyRetry`, `maxNumberOfRetries`, `slaInHours`, `riskSlaInHours`, `retentionAction`, `retentionPeriod`, `staleRetentionAction`, `staleRetentionPeriod`, `description` |
| `asset(name, opts)` | `Text` (default) → `stringAsset`, `Integer`, `Bool`, `Json`, `Credential`, `Secret` | `type`, `scope`, `description`, `value` (only as `env()`) |
| `bucket(name, opts)` | `Orchestrator` (default) → `orchestratorBucket` | `type`, `description` |

```ts
queue('IncomingOrders', { maxNumberOfRetries: 5, description: 'Orders from the web shop' }),
asset('RetryLimit', { type: 'Integer', scope: 'PerRobot' }),
asset('ApiKey', { type: 'Text', value: env('API_KEY') }),
bucket('Invoices'),
```

- **Only what you state is compared.** A field you leave out keeps whatever the file has, including a Studio Web edit.
- **An unknown option, or a value of the wrong JSON type, throws** when the file loads. `maxRetries` on a queue fails here instead of being dropped silently by `resources edit`.
- **A subtype cannot change.** `asset('ApiKey', { type: 'Integer' })` over a `stringAsset` file is refused (`SOLUTION_RESOURCE_TYPE_CHANGED`). Declare the file's type, or remove the resource and add it again, which gives it a new key.
- **No secret literal.** An asset `value` must be `env('NAME')` (`SOLUTION_SECRET_LITERAL` otherwise). `apply` never writes it; it is a deploy-time value, set through `.environment()` or `deploy config set`.
- **A local asset deploys only with a value or a link.** With neither, deploy refuses it (`[1009] asset <name>: Invalid argument 'Value'`). See [virtual-resource](scenarios/virtual-resource.md).
- Amazon and Azure buckets have no constructor (they hold credentials): `decompile` writes them as `rawResource`.

## `remote.*`: cloud resources no member binds

```ts
remote.library('Finance.Common'),                               // a published library the solution carries
remote.queue('Escalations', { folderPath: 'Sales/CRM' }),
remote.process('Notifier', { folderPath: 'Shared' }),
```

- `apply` runs `uip solution resources add --source remote --kind <Kind> --name <name> --folder-path <path>` **on every run**, with or without `--no-refresh`, so it needs a login. The CLI answers `Unchanged` when the solution holds it already.
- A `queue`, `asset`, `bucket` or `process` needs its `folderPath` (`SOLUTION_REMOTE_NO_FOLDER`): a name alone can match one made later in another folder. A library lives in the tenant feed and takes none.
- An ambiguous name fails with the CLI's list of candidates. Give the folder. `remote.*` takes no cloud key: a key is tenant-specific.
- A second same-name import from another folder is stored as `<Name>_1`. That is expected ([same-name-across-folders](scenarios/same-name-across-folders.md)).
- Dropping a `remote.*` line removes its resource on the next `apply`.
- A cloud resource a member binds is not a `remote.*` row. Refresh imports it.

## `connection()`: a connection the deploy creates

Declare a new connection with `connection()`, never as a `rawResource` over a stub. On `uip` 1.207.0, `uip solution resources add --source local --kind Connection` writes a stub with an empty `authenticationType` and `connectorKey` and no `pollingInterval`, even with `--type`. `pack --dry-run` says `Valid` for it, and deploy refuses it (`[CNS1055]`, `[CNS1059]`, `[CNS1039]`) and leaves a pending draft.

```ts
connection('SlackConn', { connectorKey: 'uipath-salesforce-slack' })
// with every option:
connection('SlackConn', {
  connectorKey: 'uipath-salesforce-slack',            // required
  authenticationType: 'AuthenticateAfterDeployment', // the default; 'ConfigurableByUsers': deploy creates no connection
  connectorVersion: '2.17.2',                        // give it; never guessed
  pollingInterval: 5,                                // minutes, 1 to 1440; 1 when left out
  description: 'Team chat',
})
```

- **`apply` creates it and fills the stub.** It runs `resources add --source local --kind Connection --name SlackConn --type uipath-salesforce-slack`, then `resources edit <key> --patch` with only the values the file lacks, and re-reads the file after each. An existing stub the file declares is patched the same way and keeps its key; the plan shows `~ resource  Connection/SlackConn (authenticationType "" -> "AuthenticateAfterDeployment", …)`.
- **Give `connectorVersion`.** Take it from `Data[0].Version` of `uip is connectors metadata <connectorKey> --output json` (needs a login, no connection of that connector). A version the connector lacks fails the install (`[CNS1056]`). Left out, the file keeps the empty version the CLI writes.
- **The connector key cannot change.** A different key is `SOLUTION_RESOURCE_TYPE_CHANGED`.
- **A connection that already exists in the tenant is not declared.** A member that binds it brings it in through refresh. There is no `remote.connection`.
- **A stub nothing fixes is reported.** `check`, `apply` and `validate` report `SOLUTION_CONNECTION_NOT_DEPLOYABLE` for a connection file with an empty `authenticationType` or `connectorKey` (a `rawResource` one included). Fix: declare it with `connection(name, { connectorKey })` and run `apply`.
- **Dropping a `connection()` line leaves the resource as `?`**, even with `--prune`. The plan line gives the `uip solution resources remove <key>` to run.

## `rawResource`: kinds with no constructor

An index, an entity, a choice set, a trigger, an app, an Amazon bucket. `rawResource` declares the resource so `apply` counts it as yours (not `?`). It holds the resource file's `resource` content less `key`, as `decompile` writes it.

```ts
rawResource({ kind: 'index', name: 'PolicyDocs', apiVersion: 'ecs.uipath.com/v2', spec: { name: 'PolicyDocs', indexConfigurationJson: '' } }),
```

- **`apply` never adds, edits or prunes a `rawResource` file.** It notes each stated field that differs from the file and leaves the file alone. A field changed outside since the last `apply` is named in that note with its old and new value; it is never refused.
- **No command creates one for you.** If the file is missing, `apply` refuses with `SOLUTION_RAW_RESOURCE_MISSING`. Create it with `uip solution resources add` (or in Studio Web), then run `apply`.
- **Not for a connection.** A connection is `connection()` ([above](#connection-a-connection-the-deploy-creates)); a `rawResource` connection over a stub is reported as `SOLUTION_CONNECTION_NOT_DEPLOYABLE`.
- A secret field in it (a password, token, key or credential) must be `env('NAME')` or left out.

## `.environment()`: per-environment deploy settings

`.environment(name, { set, link })` is a patch over the package's default deploy config. `solution-sdk deploy-config` writes the file that `uip solution deploy run --config-file` takes. It deploys nothing.

```ts
.resources(queue('InvoiceQueue'), asset('ApiKey', { type: 'Text' }), asset('Token', { type: 'Secret' }))
.environment('prod', {
  set:  { ApiKey: { value: env('PROD_API_KEY') }, Token: { secretValue: env('PROD_TOKEN') } },
  link: { InvoiceQueue: { folderPath: 'Finance/Prod', name: 'InvoiceQueue' } },
})
```

```
$ PROD_API_KEY=… PROD_TOKEN=… solution-sdk deploy-config InvoiceReader.solution.ts --env prod -o /secure/prod.json
deploy-config: InvoiceReader 1.0.0, environment prod
  ~ Asset/ApiKey value: "" -> "env(PROD_API_KEY)"
  ~ Asset/Token secretValue: null -> "env(PROD_TOKEN)"
  ~ Queue/InvoiceQueue linkToResource: null -> {"name":"InvoiceQueue","folderPath":"Finance/Prod","deleteInstalledCopy":false}
deploy-config: wrote /secure/prod.json (holds 2 value(s) read from the environment; do not commit it)
next: uip solution deploy run --name <deployment> --package-name InvoiceReader --package-version 1.0.0 --config-file /secure/prod.json --parent-folder-path <folder>
```

- A `set` or `link` key is a declared resource's name, or `Kind/Name` when two kinds share it (`'Queue/X'`).
- `set`'s inner keys are the server config's keys (`value`, `secretValue`, `maxNumberOfRetries`, `conflictFixingAction`), not the resource file's. A key the server config does not have fails and names the keys it has.
- A secret must be `env('NAME')`. An unset variable fails and names it. The file is written with mode `0600`, and a file holding secrets is refused inside the solution folder.
- `link` writes `linkToResource: { name, folderPath, deleteInstalledCopy: false }`.
- Getting the default config needs a login and a published package (`pack`, then `publish`). `--from <file>` reads a file `deploy config get -d` wrote instead.
- The file is the whole config. Passed to `deploy upgrade --config-file`, it also resets every resource it does not patch to the package default.
- `deploy run` stays a command a person or pipeline types, with its consent flags (SKILL.md rules 8-13).

## Verbs

Run each from the solution folder. `--json` prints one line of JSON. Exit codes: `0` worked, `1` failed, `2` usage error.

| Verb | Does | Online |
|---|---|---|
| `solution-sdk check <source> [--project <path>] [--no-members] [--jobs <n>]` | The file against the `.uipx` and member manifests, then each member's own check, then the cross-project check. Prints the `registry prepare` commands still owed | No |
| `solution-sdk build <source> [--no-refresh] [--jobs <n>]` | Compile spec → `apply --no-refresh` → compile every member → cross-project check → `apply`. Stops at the first failed stage | Refresh only |
| `solution-sdk apply <source> [--dry-run] [--no-refresh] [--prune] [--new-identity]` | Prints the plan, then runs one `uip solution` command per line. `<source>` may be the spec `.json` | Refresh and `remote.*` |
| `solution-sdk validate <source> [--project <path>] [--no-members]` | Each member's product validator, then `uip solution pack <folder> --dry-run` | No |
| `solution-sdk decompile <dir> [-o <file> \| -o -] [--no-members]` | Writes `<Name>.solution.ts` from an existing folder, then each member's own decompile where it has no source | No |
| `solution-sdk prepare <source> [--project <path>] [--dry-run]` | Runs exactly the `uip maestro registry prepare` commands the members' checks owe, each in its member folder | Yes |
| `solution-sdk compile <source> [-o <file>] [--no-members]` | Writes the spec `<Name>.solution.json`, then compiles every member. The common path never needs it: `build` and `apply` compile the `.ts` in memory | No |
| `solution-sdk deploy-config <source> --env <name> -o <file> [--from <file>]` | Writes a deploy config for one environment | Yes, unless `--from` |

Examples:

```
$ solution-sdk check Billing.solution.ts
  ✓ solution  Billing
  ✓ Intake    Flow
  ✗ Claims    Case
      ✗ [NO_STAGES] Claims: Case has no stages.
      ✗ [NO_CASE_COMPLETION] Claims: Case has no completion rule — add .completeWhen(rule('required-stages-completed')).
check: Billing: 2 error(s); members: 1 passed, 1 failed, 0 skipped, 0 stale
```

```
$ solution-sdk build Billing.solution.ts --no-refresh
build: [1/5] compile spec
  wrote /work/Billing/Billing.solution.json
build: [2/5] apply --no-refresh
Unchanged
apply: Billing: Unchanged
build: [3/5] compile members
  ✓ Intake    Flow
  ✓ Claims    Case
  recorded 2 compiled member(s) in .solution-sdk/compiled.json
build: [4/5] cross-project
  ✓ every member calls only members
build: [5/5] apply
Unchanged
apply: Billing: Unchanged
build: Billing: built, 5 stage(s) passed
```

```
$ solution-sdk validate Billing.solution.ts
  ✓ Intake    Flow
  ✗ Claims    Case
      ✗ [CASE_MGMT_ROOT_CASE_EXIT_CONDITIONS_MISSING] Claims: Case has no completion rules. Add at least one completion rule to define when this case completes.
      ✗ [CASE_MGMT_NO_STAGE_NODE] Claims: No stage nodes. Your case requires at least one stage node to start running from.
      ✗ [CASE_MGMT_CASE_ENTERED_ENTRY_MISSING] Claims: Case has no stage with a Case Entered entry rule. Your case flow requires a stage to include a Case Entered entry rule, or the Case will never start executing when entered.
  ✓ pack --dry-run
validate: Billing: 3 error(s); members: 1 passed, 1 failed, 0 skipped, 0 stale; pack --dry-run passed
```

A fresh Case scaffold fails its own check and `case validate` while `pack --dry-run` says `Valid`. Write the case before you read that as a solution problem.

- **The member commands** each verb runs, in the member folder: Flow `uip maestro flow check|compile|validate`, Case `uip maestro case …` (`validate --strict`), BPMN `uip maestro bpmn …` (`compile` is followed by `bpmn format`), and nothing for a foreign member, which is skipped as `NOT_MANAGED`: its own tool checks it.
- **`compile` refuses a member the `.uipx` does not register yet** (`SOLUTION_MEMBER_UNREGISTERED`), because a member's compile reads its in-solution siblings from the files `apply` writes. `build` handles the order.
- **`--project <path>`** runs one member. It is still checked against every listed member for sibling calls.

## Files the SDK writes

| File | Written by | Commit |
|---|---|---|
| `<Name>.solution.ts` | You, or `decompile` (never over an existing file) | Yes |
| `<Name>.solution.json`, the spec | `compile`, `build`, a real `apply` given the `.ts` | Yes |
| `.solution-sdk/last-applied.json` | `apply`, after a real run. Member paths and resource kinds and names, and `observed`: the stated fields' values and the `remote.*` imports as `apply` left them. Never an id, a key or a secret | Yes: it decides what a later removal means, and what changed outside the SDK (`SOLUTION_CHANGED_OUTSIDE_SDK`) |
| `.solution-sdk/compiled.json` | `compile`, `build`. A hash of each member's source and compiled file | Yes: it decides `stale` |
| `.uipx`, `resources/solution_folder/` | Only the CLI engine, through `apply` | Yes |

`uip solution pack` leaves `.solution-sdk/` out of the package.
