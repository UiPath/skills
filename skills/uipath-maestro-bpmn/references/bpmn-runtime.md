# BPMN runtime decisions

Runtime choices static validation cannot make; exact signatures are in the generated API. Registry extension types: [bpmn-registry.md](bpmn-registry.md); metadata, packaging, layout, validation layers: [bpmn-packaging.md](bpmn-packaging.md).

## Variables and the process contract

<!-- RULE:bpmn.variables.public-scope -->
- Declare the public contract with `.input()`/`.output()`, not `.var()`. Top-level input scopes to the manual start; top-level output scopes to the end event whose mapping writes it (`elementId`); `.var()` is internal state. Use `elementId` only for element scope.

<!-- RULE:bpmn.variables.output-end-mapping -->
- A process returns only what its end event maps. A task that writes an `.output()` variable directly (`outputs: { score: '…' }`) sets it in the run, but the caller and job receive `null`; validation/completion pass, Maestro debug reveals it, and local `flow-debug` does not ([offline checks](operate.md#debug--a-controlled-studio-web-run)). Compute into a variable (owned as `bpmn.variables.process-var-updates` says), map it at each end event that finishes the process (a terminate or message end event with `updates: { score: '=js:vars.scoreValue' }`, because another end event may own the `.output()`), and read that variable before the event, never `.output()`:
  ```ts
  .output('score', 'number')
  .var('scoreValue', 'number', { elementId: 'calc' })
  .scriptTask('calc', { script: '…', outputs: { scoreValue: '=result.response' } })
  .endEvent('done', { payload: { type: 'BPMN.Variables', outputRows: [
    { name: 'score', type: 'number', source: '=js:vars.scoreValue', var: 'score' },
  ] } })
  ```

<!-- RULE:bpmn.variables.public-types -->
- Public `.input()`/`.output()` types are `string`, `boolean`, `integer`, `number`, `array`, or `object`. `refresh` also names `json`; the SDK has no `json`; `check --source` fails `TS2345`. `double`/`float` pass `check`/`compile`/`validate` but `refresh` fails `Unsupported process input/output type "double"`; use `number`. `double` is valid for `.var()` and node output rows.

<!-- RULE:bpmn.variables.reserved-names -->
- `validate`/`refresh` reject `.var()`/`.input()` display names (id unless `name` is supplied), case-insensitively, with `RESERVED_VARIABLE_NAME`: `vars`, `iterator`, `metadata`, `bindings`, `datafabric`, `instanceglobals`, `orchestrator`, `outputs`, `result`, `runtime`, `senderinfo`, `this`. `check` does not report it. A job node's `outputs` key and `outputVar` are variable names too: `outputs: { result: '=result.x' }` fails `validate`, and a newer SDK refuses it in `check` (`BPMN_JOB_OUTPUT_VAR_RESERVED`); name the key for its value: `outputs: { message: '=result.message' }`. Public `.output()` may be named `result`.

<!-- RULE:bpmn.variables.inputs-through-start -->
- Inputs belong to the start event; later `vars.<inputId>` is `A variable is unresolved`, and `validate` may warn `VARIABLE_NOT_SET`, which must be fixed. At the start, map each read input into a start-scoped variable and read that variable. If already mapped, read that row's `var` and add no row.
  ```ts
  .input('amount', 'number')
  .var('amountIn', 'number', { elementId: 'start' })
  .var('total', 'number')
  .startEvent('start', { payload: { type: 'BPMN.Variables', outputRows: [
    { name: 'amount', type: 'number', source: '=vars.amount', var: 'amountIn' },
  ] } })
  .task('double', { set: { total: '=js:vars.amountIn * 2' } })
  ```
  A start row does not declare its variable: declare `.var()` or `check` fails `EXPR_UNDECLARED_REF`.

<!-- RULE:bpmn.expression.js-everywhere -->
- Write every expression you author as `=js:` JavaScript, in any field: `set`, `when`, row `source`, connector inputs, loop `collection`/`completion`, timer `date`. Plain `=` passes `check`/`compile`/`validate` but is C#: beyond bare variable reads it opens the C# editor; a JavaScript method in it (`=vars.d.toLowerCase() == "approve"`) faults `400302`, or in a gateway `when` evaluates false and takes the wrong branch. Local `flow-debug` does not show this ([offline checks](operate.md#debug--a-controlled-studio-web-run)). Retain plain forms only where the canvas writes them: a row `source` reading the node's own result (`=result…`, `=response…`, `=Error`, form field `=Action`, agent output `=Decision`), `=bindings.<id>`, `=iterator[0]`, start rows (`=vars.<inputId>`), and human-form `value` (`=vars.<id>`: UiPath expressions, not JavaScript). Imported plain expressions remain C# (`examples/InvoiceApproval.bpmn.ts`): leave them and copy none. In retained plain `=`, `.length` reads `null` with no incident: use `.Count`; `.length` works only in `=js:`. `.task()` `set` values are strings (an `=js:` expression or a literal): use `'=js:true'`, not `true` (`check`: `TS2322`; `compile`: `value.startsWith is not a function`).

<!-- RULE:bpmn.variables.input-name -->
- Match inputs by display `name`; `.input('amount', 'number', { name: 'Amount' })` is supplied under `Amount`. Omit `name` unless the caller key differs from the id.

<!-- RULE:bpmn.variables.node-output-declares-itself -->
- A node's output row (`outputs`, `outputRows`, `outputVar`) declares its own variable when none is declared: an `outputs` row as `json`, an inline form's `=Action` as `string`. Who may write and read that variable is `bpmn.variables.process-var-updates`. A start event's input mapping still targets a declared `.var()`. Put JSON Schema on the row as `varSchema`, e.g. `outputRows: [{ name: 'response', type: 'jsonSchema', var: 'act_response', source: '=result', varSchema: 'responseSchema' }]`.

<!-- RULE:bpmn.variables.process-var-updates -->
- Every variable has one owner: the element its `elementId` names, or the process for a `.var()` without `elementId`. The runtime ignores the owner; `validate` and Studio Web check every write and read against it. The owner's scope is the sub-process holding the owning node, or the whole process for a root node or the process itself, and includes every sub-process nested inside it. A plain row is `outputs`, `outputRows`, `outputVar`, or an event or sub-process `payload`; a custom row is `updates`, a `.task({ set })` step, or a decompiled `custom: true` row. A sub-process is a node at its own level, and its body is inside its scope. A message or timer start event and a message or terminate end event are nodes here; a start or end event with no event definition is the one exception the tables name. `UNMARKED_VARIABLE_UPDATE` also makes Studio Web's Update variables list the variable as one that no longer exists.

  | A write into the variable | Plain row | Custom row |
  | --- | --- | --- |
  | The writing node owns it | clean | clean |
  | The process or another node owns it, and the writer is inside the owner's scope | `UNMARKED_VARIABLE_UPDATE`; clean from a start or end event with no event definition | clean |
  | A node inside a sub-process owns it, and the writer is outside that sub-process | `MISSING_ROOT_VARIABLE` | `MISSING_REFERENCED_VARIABLE` |

  | A read of the variable | Result |
  | --- | --- |
  | The process owns it, read anywhere, before or after its writers | clean |
  | A node owns and writes it, read after that node inside the owner's scope | clean |
  | A node owns it, read before that node runs, or after a sub-process when only that sub-process's body writes it | `VARIABLE_NOT_SET` |
  | A node owns it, read outside the owner's scope | `VARIABLE_NOT_SET` |
  | A sub-process owns it and only its body writes it, read after the sub-process | `VARIABLE_NOT_SET`; clean when the sub-process's own `payload` writes it |

  Choose each variable's owner from the tables:
  - When one node writes it and every read comes after that node inside its scope, that node owns it: write `outputs` into an undeclared id, or declare `.var(id, type, { elementId: '<nodeId>' })` for a type or default.
  - When several nodes write it, all inside one writer's scope, and every read comes after that writer, that writer owns it and writes with `outputs`; every other writer uses `updates`, as `manualTriage` does in [Smart triage](patterns/smart-triage-guide.md).
  - Otherwise the process owns it: declare `.var(id, type)` without `elementId`, and every writer uses `updates` or `.task({ set })`.

  An `updates` row reads the result through the node's own output variable, `outputs: { sumResult: '=result.response' }, updates: { total: '=js:vars.sumResult.total' }`, never `=result.<field>` (`check`: `CUSTOM_ROW_RESULT_UNRESOLVED`); a human task's `=Action` is read directly.
<!--skill-flavor:sdk-process-var-updates:start-->
  A start event, an end event and a sub-process take `updates` on any SDK that has it. On any other node `updates` needs `@uipath/maestro-builder-sdk` 6.129.2 or later; an older SDK writes a second `BPMN.Variables` mapping that `validate` refuses (`BPMN.Variables cannot be attached to bpmn:<type>`), so upgrade the SDK copy `uip` uses (workspace copy, else global).
<!--skill-flavor:sdk-process-var-updates:end-->

<!-- RULE:bpmn.variables.element-id-is-placement -->
- `elementId` names a variable's owner (`bpmn.variables.process-var-updates`). `uip maestro bpmn validate` 1.203 requires the attribute on every variable, and compile writes the process id when `.var()` omits it. The runtime ignores it: declarations share one flat, document-wide-unique namespace. For inputs see `bpmn.variables.inputs-through-start`.

<!-- RULE:bpmn.variables.array-forms -->
- `.vars([…])`, `.bindings([…])`, and `.schemas([…])` take complete blocks; non-internal entries use `direction: 'input' | 'output'`. Singular `.var()`/`.input()`/`.output()`/`.binding()`/`.schema()` mix freely. Prefer arrays for more than a handful, as `bpmn decompile` writes them.

<!-- RULE:bpmn.variables.preserve-block -->
- `.preserve({ … })` is source-only state, currently `variableOrder`; `bpmn decompile` writes it. Leave it and add nothing; authorable data goes in the typed builder. If declarations change, update every id or delete the call; on a partial list `check` warns `VARIABLE_ORDER_INCOMPLETE`, `VARIABLE_ORDER_UNKNOWN_ID`, or `VARIABLE_ORDER_DUPLICATE_ID`, and the block silently reorders.

## Script tasks

<!-- RULE:bpmn.script.compute-step -->
- A new step whose job is computation (totalling or counting over a collection, filtering, combining several values, deciding) is a `.scriptTask()` everywhere outside a draft skeleton (bare `.task()` only there).
  `.task()` with `set` assigns or copies values (a per-item append, a status flag, one simple expression). The designer shows a `set` task as an Assign step, hiding its computation. Leave an import's existing `.task()`/`set` steps unchanged.

<!-- RULE:bpmn.script.result-response -->
- A v3 script task (`scriptVersion` v3, written by `.scriptTask()`) returns `result.response`; read `=result.response` or `=result.response.<field>`, never `=result.<field>`. Use `return value;`, not `return { response: value };`, which double-wraps to `result.response.response`. `check` reports `=result.<field>` on a v2-or-later script as `SCRIPT_RESULT_NOT_RESPONSE` and names the corrected expression; `compile`/`validate` accept it, and the run completes with empty output.
<!--skill-flavor:sdk-script-result:start-->
  Needs `@uipath/maestro-builder-sdk` 6.93.7 or later; an older `check` does not report it, so upgrade the SDK copy `uip` uses (workspace copy, else global).
<!--skill-flavor:sdk-script-result:end-->

  ```ts
  .scriptTask('score', { script: 'return vars.amount * 0.01;', outputs: { riskScore: '=result.response' } })
  ```

  Returning an object: `script: 'return { severity: s, nextSteps: n };'` with `outputs: { severity: '=result.response.severity', nextSteps: '=result.response.nextSteps' }`.

<!-- RULE:bpmn.script.mapping-type -->
- Do not pass `type` to `.scriptTask()`; mapping type is always `BPMN.Variables`. Any other value (including `BPMN.ScriptTask`, which `registry get` lists) replaces the extension type, so the task does not run and outputs are null; it fails `BPMN_SCRIPT_TASK_TYPE_INVALID`. `.activity(id, 'BPMN.ScriptTask', …)` fails `BPMN_ACTIVITY_SCRIPT_TASK_TYPE`; use `.scriptTask()`.
<!--skill-flavor:sdk-script-type:start-->
  Needs `@uipath/maestro-builder-sdk` 6.93.8 or later; an older SDK writes whatever `type` says, so upgrade the SDK copy `uip` uses (workspace copy, else global).
<!--skill-flavor:sdk-script-type:end-->

<!-- RULE:bpmn.script.ts-string-escapes -->
- `script` and every `=js:` value is a TypeScript string. Escapes are processed first: quoted `\n` becomes a newline and faults `300501` "Invalid or unexpected token" although `check`/`validate` pass; `\d` becomes `d`. Double every backslash the script needs (`\\n`, `\\d`); in backticks also escape `\${` and ``\` ``.

<!-- RULE:bpmn.script.error-row -->
- Typed script errors use the task-scoped `Error` output row: `source: '=Error'`, `type: 'jsonSchema'`, and the platform error-envelope schema. It is not an error boundary/second end event. `.scriptTask()` has no `errorVar`, so spell both rows with `outputRows`, which replaces `outputs`:

  ```ts
  import { bpmn, errorSchema } from '@uipath/maestro-builder-sdk/bpmn';

  .scriptTask('score', {
    script: 'return vars.amount * 0.01;',
    outputRows: [
      { name: 'scriptResponse', type: 'double', var: 'riskScore', source: '=result.response' },
      { name: 'Error', type: 'jsonSchema', var: 'score_Error', source: '=Error', varSchema: errorSchema },
    ],
  })
  ```

  Each row declares its variable (`score_Error` is scoped to the task), so add no `.var()`. Script `Error` fields are PascalCase (`Code`, `Message`, `Detail`, `Category`, `Status`, `Element`); read `vars.score_Error.Message`.

## Events and timers

<!-- RULE:bpmn.event.payload-live -->
- Connector payloads and timer firing are runtime facts; static validation proves declarations, not tenant subscriptions.

<!-- RULE:bpmn.event.timer-units -->
- Write timer durations in days, hours, minutes, and seconds, e.g. `P7D`, not `P1W`. Week/month/year designators fail at runtime while `check`/`validate` only warn `TIMER_DURATION_NOT_RUNTIME_PARSEABLE` and `TIMER_DURATION_WEEK_UNSUPPORTED`; treat either warning as an error.

<!-- RULE:bpmn.event.net-scope -->
- An event subprocess catches failures only in its direct container. At process level it ends the whole run on first failure; inside a multi-instance subprocess it ends only that iteration. Place `.eventSubProcess()` in the intended scope.

<!-- RULE:bpmn.activity.retry -->
- Configure retry as `retry: { maxRetries, backoff, backoffType, exponentialBase, maxDuration, allErrors }` (compiles to `<uipath:retry maxRetryCount retryBackoff …>`, Studio Web Error handling → Retry). `maxDuration` caps each delay, not total time. Set `allErrors: true` only when every step failure is transient (it also retries business errors); otherwise only `errorMapping` rows with `retryable: true` retry; neither means no retry. `errorMapping.code` is the **id of a declared `bpmn:error`**, whose `errorCode` matches the failure's code (HTTP/connector: the status as a string, `"429"`); `code: '429'` passes checks but retries nothing. To retry one status, declare it with a boundary, e.g. `t.onError({ name: 'RateLimited', code: '429' }, { id: 'onRateLimit' }, …)` (also catches it once retries run out); compile, read the id from `<bpmn:error id="Error_1" … errorCode="429">` (numbered in declaration order), use it in the row, compile again. HTTP/connector 5xx already retry 3 times internally; 4xx such as 429 do not. Never draw a retry loop; `.goto()` rerunning a business block such as a parallel block ([Draft skeleton](draft-skeleton.md)) is a process step, not retry.

<!-- RULE:bpmn.event.error-context -->
- Failed-element errors use capital `Error`. Boundary `errorVar` and event-subprocess captures use lowercase `code`, `message`, `detail`, `category`, `status`, `response`, `element`; script `Error` rows use PascalCase; other task rows are unverified. `.eventSubProcess({ error: true })` captures by default at its start into `vars.<net>_Error` (net `failures`: `vars.failures_Error`); `errorVar` renames it, `errorVar: false` omits it. Every event-subprocess capture is a JSON **string**: parse it (`=js:JSON.parse(vars.failures_Error).message`; in a script, `JSON.parse(vars.failures_Error).code`). A plain `vars.failures_Error.message` reads undefined; a condition on it always takes the other arm; direct boundary/script-row captures are not strings. `vars.Error` never resolves. Reading a `vars.<id>` that no capture or declaration provides is `VARIABLE_DOES_NOT_EXIST`. A boundary captures nothing unless `errorVar` is set.

<!-- RULE:bpmn.event.non-interrupting-path -->
- A non-interrupting boundary runs beside the continuing token; its path must end on its own: rejoining runs later work twice; the builder rejects an open handler path.

## HTTP and Orchestrator work

<!-- RULE:bpmn.http.webhook-url -->
- Reach a connection webhook with manual `.http('ping', { url: '<WEBHOOK_URL>', method: 'GET' })` and no `connection`. Run `uip is webhooks config <CONNECTOR_KEY> --connection-id <CONNECTION_ID> --output json` and use `Data.WebhookUrl`; never use `uip is connections base-url`. If it reports `has no element instance id`, verify with `uip is connections list <CONNECTOR_KEY> --output json`. Only `uipath-http-webhook` can fire this event.

<!-- RULE:bpmn.orchestrator.names -->
- Address published work by name and folder; queue items require a folder. Only a live run proves a resource exists and runs.

<!-- RULE:bpmn.orchestrator.process-type -->
- Choose by `ProcessType`, never name/label. Run `uip or processes list --folder-path <FOLDER_PATH> --all-fields --output json`; default output omits it:

  | `ProcessType` | Method |
  |---|---|
  | `Agent` (low-code or coded agent) | `.startAgent()` |
  | `Process` (RPA) | `.startProcess()` |
  | `Api` | `.executeApiWorkflow()` |
  | `ProcessOrchestration` | `.startAgenticProcess()` |
  | `CaseManagement` | `.startCaseProcess()` |
  | `WebApp` (an Action App) | `.humanTask(id, { app, folder })`, per [Human tasks](#human-task-outcomes) |
  | `Flow` | `.activity(id, 'Orchestrator.StartFlowProcess', { context: { name, folderPath } })`, or `…StartFlowProcessAsync` |
  | `Function` (a Coded Function, not an agent) | `.activity(id, 'Orchestrator.ExecuteFunctionAsync', { context: { name, folderPath } })` (Preview) |
  | An agent behind an Integration Service connection | `.externalAgent()`, with its own connection binding |

  A `ProcessType` not in the table cannot be called from a process. Never author `A2A.AgentExecution`.

<!-- RULE:bpmn.orchestrator.in-solution-process -->
- A Maestro BPMN sibling in the same solution is called without deploying it: bind by name with a binding pair whose `resourceKey` is the project name and whose `folderPath` binding has no value, then call `.startAgenticProcess()`:
  ```ts
  .binding('childName', { name: 'name', value: 'CreditAssessment', resource: 'process',
    propertyAttribute: 'name', resourceKey: 'CreditAssessment', resourceSubType: 'ProcessOrchestration' })
  .binding('childFolder', { name: 'folderPath', resource: 'process',
    propertyAttribute: 'folderPath', resourceKey: 'CreditAssessment', resourceSubType: 'ProcessOrchestration' })
  // …
  .startAgenticProcess('assess', { process: '=bindings.childName', folder: '=bindings.childFolder',
    input: { annualIncome: '=js:vars.annualIncome' }, outputs: { score: '=result.score' } })
  ```
  The child must map outputs at its end event ([output end mapping](#variables-and-the-process-contract)) or `result.score` is `null`.
<!--skill-flavor:in-solution-debug:start-->
  Studio Web Debug starts the child project; local `uip maestro bpmn debug` uploads only this project and faults `[170007] The job's associated process could not be found`. Debug the child separately with the CLI and the pair in Studio Web, and say so.
<!--skill-flavor:in-solution-debug:end-->

<!-- RULE:bpmn.orchestrator.sibling-resource -->
- Bind a resource another skill builds for this process after it is deployed, in order:
  1. Create its project in the process's solution.
  2. Hand its authoring, with the inputs and outputs the process needs, to the owning skill (uipath-rpa, uipath-api-workflow, uipath-agents, uipath-maestro-flow, uipath-functions, uipath-maestro-case); without that skill, tell the user to build it and stop.
<!--skill-flavor:sibling-deploy:start-->
  3. With the user's go-ahead, pack the solution with `uip solution pack <SolutionDir> <OutputDir> --version <VERSION> --output json`,
     publish it to the tenant feed as [Orchestrator publish and deploy](operate.md#orchestrator-publish-and-deploy) does (not a Studio Web upload), then deploy it with
     `uip solution deploy run --name <DEPLOYMENT_NAME> --package-name <PACKAGE_NAME> --package-version <VERSION> --folder-name <FOLDER_NAME> --parent-folder-path <FOLDER_PATH> --output json`.
<!--skill-flavor:sibling-deploy:end-->
  4. Find it with `uip or processes list --all-folders --name <PROCESS_NAME> --all-fields --output json`: folder is `OrganizationUnitFullyQualifiedName` (`--all-fields` omits `FolderPath`), type is `ProcessType`. Only then write the node with that `process` and `folder`.

  `folder: 'solution_folder'` compiles to a literal folder with no binding (`bindings_v2.json` stays empty); for a Maestro BPMN sibling use the `RULE:bpmn.orchestrator.in-solution-process` binding pair instead. The owning skill handing the project back is not the end.
<!--skill-flavor:sibling-redeploy:start-->
  A new `deploy run` name deploys to a new folder, so ship the finished solution into the same deployment: with the user's go-ahead, pack it with a higher `--version` than step 3's, publish it, then
  `uip solution deploy upgrade --name <DEPLOYMENT_NAME> --package-name <PACKAGE_NAME> --version <NEW_VERSION> --output json`.
  Never run a second `deploy run`: the node's folder would no longer hold the resource.
<!--skill-flavor:sibling-redeploy:end-->

<!-- RULE:bpmn.orchestrator.job-outputs -->
- Job output arguments are `result` fields; map with node `outputs`, e.g. `.executeApiWorkflow('greet', { process, folder, input, outputs: { message: '=result.message' } })`. The same applies to `.startProcess()`, `.startAgent()`, and waited `.startAgenticProcess()`/`.startCaseProcess()` without `async`. These builders take no `outputRows`, and only `.startAgenticProcess()`/`.startCaseProcess()` take `async`: an older SDK drops either silently, a newer one refuses it (`BPMN_UNKNOWN_OPTION`). `outputVar` (default `<id>_processResponse`) holds the whole `result`, every output argument in one object: use it to pass them on together, and `outputs` for an argument a later node reads. Use the deployed workflow's own argument name; if no live run has shown it, say the mapping is unverified.
  The source is an expression, not a key: read a non-identifier name (`test-123`, a space, unicode) with brackets, `outputs: { test123: '=this["test-123"]' }`, written `source="=this[&quot;test-123&quot;]"`. Use the name exactly as declared, unescaped (a TypeScript string literal still needs its own escapes); an empty name or one containing `"` or `]` cannot be mapped: report it unsupported. Bare `=result.test-123` is subtraction: a wrong number (`27` when `result.test` is `150`) or an empty variable, with no error.
<!--skill-flavor:sdk-job-outputs:start-->
  Map a job result field with `outputs` (`outputs: { summary: '=result.summary' }`). A custom `updates` or `updateRows` row on `.startProcess()`, `.startAgent()`, and `.executeApiWorkflow()` needs `@uipath/maestro-builder-sdk` 6.129.2 or later; an older SDK writes a second `BPMN.Variables` mapping that `validate` refuses on a service task (`BPMN.Variables cannot be attached to bpmn:serviceTask`), so upgrade the SDK copy `uip` uses (workspace copy, else global). Read that row as `=js:vars.<id>_processResponse.<field>`, not `=result.<id>_processResponse.<field>`: that id is the job's own output variable, not a field of `result`.
<!--skill-flavor:sdk-job-outputs:end-->

<!-- RULE:bpmn.http.manual -->
- Manual no-connection HTTP is `.http(id, { url, method, parameters, headers, body })` with no `connection` (`ImplicitConnection`). `outputVar` defaults to `<id>_response`; `<id>_code`, `<id>_headers`, and `<id>_Error` hold the rest. Never put a credential (bearer token, API key, password) in `headers`/`url`: it is stored in plain text in `.bpmn` and Studio Web. Use a connection ([connectors](connectors.md)); ask the user when none exists; if they insist on a literal, say where it will be visible before upload. `check` warns `HTTP_MANUAL_V1` on the old manual form (`mode="manual"`, request as context rows), which faults 102018 `Body cannot be null`; rewrite it as `.http()` and compile.
<!--skill-flavor:sdk-http-manual:start-->
  Needs `@uipath/maestro-builder-sdk` 6.93.9 or later; an older SDK still writes the old manual form, with `outputVar` holding the whole response and no `HTTP_MANUAL_V1` warning, so upgrade the SDK copy `uip` uses (workspace copy, else global) and compile again. Since 6.93.9 `outputVar` is the body: read `vars.<id>_response.x`, not `.body.x`.
<!--skill-flavor:sdk-http-manual:end-->

<!-- RULE:bpmn.http.connector -->
- For an existing connection and catalog-absent endpoint use `.http(id, { method, url, connection, folder, connectorKey })`. First run `uip is connections base-url <CONNECTION_ID> --output json`; it must host the target API, else do not bind it or send this API's path relative to it: use the manual form above with the absolute URL (its SDK note applies). An API needing a credential rejects it until rebuilt on a connection for that host; name that connection on `Needs:` ([connectors](connectors.md)). `url` is the vendor endpoint relative to that base (Slack's `/team.info` under `https://slack.com/api`), never an Integration Service `Path` from `uip is resources list`/`describe` (vendor 404, `[102021] Received failure from vendor system`); another-host absolute URLs fail 400 `Invalid request URL` (`MANAGED_HTTP_ABSOLUTE_URL`). Get `connectorKey` from `uip is connections list --all-folders --output json`; omit only for `uipath-uipath-http`. A wrong/missing key passes `check`, fails `validate` with `MISSING_BINDING`. `connection`/`folder` bind `ConnectionId`/`folderKey` (the connection's `Id` and `FolderKey`, or what `prepare` wrote); folder is required (`EMPTY_REQUIRED_FIELD folderKey`). `outputVar` (`<id>_response`) is the body; `<id>_code`, `<id>_headers`, `<id>_Error` hold the rest.

  ```ts
  .binding('gh', { resource: 'Connection', propertyAttribute: 'ConnectionId', value: '<CONNECTION_ID>' })
  .binding('ghFolder', { resource: 'Connection', propertyAttribute: 'folderKey', value: '<FOLDER_KEY>' })
  .http('rateLimit', { method: 'GET', url: '/rate_limit', connection: 'gh', folder: 'ghFolder', connectorKey: 'uipath-microsoft-github' })
  ```

<!-- RULE:bpmn.http.url-placeholders -->
- Replace every `{name}` or `<NAME>` in an HTTP URL before compile with a discovered/given value or `=js:` expression; never invent one. `/repos/{owner}/{repo}` passes static checks but is sent literally.

<!-- RULE:bpmn.orchestrator.business-rule -->
- A deployed rule is `.businessRule(id, { process, folder, input, outputs })`, nothing else (one exception follows); the builder writes version, `BusinessRule` bindings, and `output`/`Error` rows. Results are decision-keyed: use `=result.<decisionKey>.<column>`, as in `outputs: { decision: '=result.eligibility.tier' }`, or `vars.<id>_businessRuleResponse.eligibility.tier`, never `=result.tier` or `=response.tier`. `releaseKey` is refused; rules are not addressed by process key.
<!--skill-flavor:business-rule-key:start-->
  `<decisionKey>` is the property name under `OutputArguments.properties` from `uip rules describe <RULE_NAME> --folder-path <FOLDER_PATH> --output json` (e.g. `decision1`), not the entry point's `DisplayName`: a display name reads null. Whole `=result` mapping also works. Only a decision-keyed rule with `x-uipath-decision-keyed` fits this row.
<!--skill-flavor:business-rule-key:end-->
  The exception is writing a rule result into a process `.var()`, such as `.var('<var>', '<var type>')`: an `outputs` row for it warns `UNMARKED_VARIABLE_UPDATE`. On the custom row, read `=js:vars.<id>_businessRuleResponse.<decisionKey>.<column>`. `<id>` below is the business rule's id. Keep the decision key from above.
<!--skill-flavor:business-rule-update-merge:start-->
  `.businessRule()` has no `outputRows` option, and `.activity()` does not read `process` or `folder`. Write the scratch as `.businessRule(...)`. Keep existing `outputs` whose variable is not `<var>`. Do not leave `<var>` in `outputs` and also put it in `updates`. Put `<var>`, and any existing `updates` for a different variable, in `updates: { <var>: '=js:vars.<id>_businessRuleResponse.<decisionKey>.<column>' }`. If `<var>` was an `outputs` entry, such as `outputs: { tier: '=result.eligibility.tier' }`, drop it from `outputs` and put the rewritten source in `updates` only. An `outputs` value that reads `=result.<path>` is the activity result. Rewrite a result expression that moves onto a custom row from `=result.<path>` to `=js:vars.<id>_businessRuleResponse.<path>`. Run `mkdir -p /tmp/bpmn-scratch/<Name>`, `compile` that source to `/tmp/bpmn-scratch/<Name>/<Name>.bpmn`, `uip maestro bpmn format` that file, and `validate` it. A scratch compile has no diagram until `format`; without it `validate` reports `BPMN_PARSE_ERROR` (`No diagrams found`). On the released SDK that `validate` reports `BPMN.Variables cannot be attached to bpmn:businessRuleTask`.
  `decompile /tmp/bpmn-scratch/<Name>/<Name>.bpmn -o /tmp/bpmn-scratch/<Name>/<Name>.out.bpmn.ts --style nested` (always pass `-o`; without it `decompile` writes into `.flow-sdk/`). The scratch call comes back as `.activity(...)` with `typeVersion: 'v3'`, `context: { name: '=bindings.<id>_name', folderPath: '=bindings.<id>_folderPath', _label: '<process>' }`, and the `.bindings()` entries those references use (`resource: 'BusinessRule'`, `propertyAttribute` `name` and `folderPath`). Keep that context and those bindings. On that call, each `updateRows` row replaces the `outputRows` row with the same `var`, or is appended after `output` and `Error` when no row has that `var`. Each variable has exactly one row. The `<var>` row is `source` `=js:vars.<id>_businessRuleResponse.<decisionKey>.<column>`, `type` `<var type>`, `custom: true`. Unrelated output rows stay, even one that warns `UNMARKED_VARIABLE_UPDATE`. The `output` and `Error` rows stay. Delete `updateRows`. Do not pass `outputRows` to `.businessRule()`. `outputRows` replaces the builder's rows, so keep the `output` row (`source: '=result'`, `var: '<id>_businessRuleResponse'`) and the `Error` row. Compiling `updateRows` writes the same mapping. A new process compiles that corrected source to `<Project>/<Name>.bpmn`. In the program below, the `tier` row replaced `outputs: { tier: '=result.eligibility.tier' }`. `auditId` is a different variable the user did not ask to change, so its `=result.eligibility.id` row stays, and `validate` still warns `UNMARKED_VARIABLE_UPDATE` for it:

  ```ts
  import { bpmn } from '@uipath/maestro-builder-sdk/bpmn';

  export default bpmn('rule-rows')
    .name('RuleRows')
    .bindings([
      { id: 'rule_name', name: 'Business rule', value: 'EligibilityRules', resource: 'BusinessRule', resourceKey: 'Shared.EligibilityRules', propertyAttribute: 'name' },
      { id: 'rule_folderPath', name: 'folderPath', value: 'Shared', resource: 'BusinessRule', resourceKey: 'Shared.EligibilityRules', propertyAttribute: 'folderPath' },
    ])
    .vars([
      { id: 'tier', type: 'string' },
      { id: 'auditId', type: 'string' },
      { id: 'rule_businessRuleResponse', type: 'object', elementId: 'rule' },
      { id: 'rule_Error', type: 'object', elementId: 'rule' },
    ])
    .flowMode('sequence')
    .startEvent('start')
    .activity('rule', 'Orchestrator.BusinessRules', {
      typeVersion: 'v3',
      context: { name: '=bindings.rule_name', folderPath: '=bindings.rule_folderPath', _label: 'EligibilityRules' },
      contextVerbatim: true,
      outputRows: [
        { name: 'output', type: 'jsonSchema', var: 'rule_businessRuleResponse', source: '=result' },
        { name: 'Error', type: 'jsonSchema', var: 'rule_Error', source: '=Error' },
        { name: 'auditId', type: 'string', var: 'auditId', source: '=result.eligibility.id' },
        { name: 'tier', type: 'string', var: 'tier', source: '=js:vars.rule_businessRuleResponse.eligibility.tier', custom: true },
      ],
    })
    .endEvent('done')
    .build();
  ```
  An existing process is a brownfield edit (`bpmn.brownfield.merge`): its source is the stamped `<Name>.bpmn.ts` from `decompile <Project>/<Name>.bpmn -o <Name>.bpmn.ts --style nested`. Replace the node's `.businessRule(...)` call with that scratch `.activity(...)` call. If the node is already `.activity(...)`, copy the moved rows onto its `outputRows` and do not replace the call. Add the `.bindings()` and `.vars()` entries that call uses and this file does not declare (`EXPR_UNDECLARED_REF`). Do not `compile` into `<Project>/<Name>.bpmn`, and do not replace this file with the scratch decompile (`MERGE_ORIGINAL_CHANGED`).
<!--skill-flavor:business-rule-update-merge:end-->

<!-- RULE:bpmn.runtime.metadata -->
- `metadata.*` is empty in local `flow-debug`; for offline checks use literals or `vars.*`.

## Human task outcomes

<!-- RULE:bpmn.hitl.inline-form-default -->
- Author an inline form unless the request names an Action App (`bpmn.hitl.app-task`): `.humanTask(id, { form: { fields, outcomes }, outputs: { decision: '=Action' } })`; the form travels in `.bpmn`. Never substitute `.task()`.
- Field `direction`: `input` (shown, `value: '=vars.x'`), `output` (answer lands in `variable`, default id), `inOut` (shown, editable, written back); `type` is the data type: `{ id: 'amount', label: 'Amount', type: 'number', direction: 'input', value: '=vars.amount' }`; `type: 'input'` fails `check` (`TS2322`). Field ids are plain non-reserved identifiers (`reviewNote`, not `review-note` or `default`), never `Action`; outcome ids are unique, derived ids included (`Needs review` and `Needs-review` collide); one form field per answer variable; no answer variable equals an `outputs` key (field `decision` beside `outputs: { decision: '=Action' }` is refused); pickers (`singleSelect`, `multiSelect`, `enum`, dropdown `controlType`) require `options`, e.g. `[{ id: 'o1', value: 'high', label: 'High' }]`.
- Inline forms need the tenant's quick-form flag; without it the human task fails `170004` `Invalid input for the HITL task` (pre-mid-September 2026 engines: `170015` `No app … found`). Tell the user to enable it on the tenant; never fall back to `.task()` or to an `app` the user did not name. Studio Web Edit Schema does not open for inline forms.

<!-- RULE:bpmn.hitl.app-task -->
- When the request names a deployed Action App, bind it by its name and Orchestrator folder path, never an app id: `.humanTask(id, { app: 'InvoiceApproval', folder: 'Shared', title: 'Approve the invoice', input: { invoiceId: '=js:vars.invoiceIdIn' }, outputs: { decision: '=Action' } })`. The SDK declares both bindings; `app` without `folder` is refused (`BPMN_HUMAN_TASK_APP_NO_FOLDER`). `bindings_v2.json` with no row for the app after `refresh` is expected: the run resolves the app from the `.bpmn` bindings.
<!--skill-flavor:sdk-hitl-app:start-->
<!--skill-flavor:sdk-hitl-app:end-->
- The app owns its fields and outcomes. Read them before writing `input` keys, `outputs` sources or a gateway condition:
  ```bash
  uip maestro case registry pull --force --output json
  uip maestro case registry search '<APP_NAME>' --type action-apps --output-filter 'Resources[].Resource.{Id:Id,App:DeploymentTitle,Folder:DeploymentFolder.FullyQualifiedName}' --output json
  uip maestro case tasks describe --type action --id '<ID>' --output-filter '{Inputs:Inputs[].{name:name,type:type,required:required},Outputs:Outputs[].{name:name,type:type,outcomes:options[].value}}' --output json
  ```
  Use only the row whose `App` is the name the user gave and whose `Folder` is the folder they gave, ignoring case; with no folder given, use the row only when it is the one row with that name. `Inputs[].name` are the `input` keys: map every `required` one, and report one the process has no value for. Each answer in `Outputs` maps as `outputs: { <VARIABLE>: '=<name>' }`, and the `Action` row's `outcomes` are the values to route on. Do not look the app up with `uip solution resources list --kind App`: it can omit a deployed Action App.
- With no single matching row, or when the lookup fails: when the user gave both name and folder, write them as given, list the app under the report's `Needs:` as not found or not checked (name any other folder that has it), and list the `input` keys and outcomes you guessed under `Assumed:`; otherwise write the inline form and list the app or folder there. Never invent either.

<!-- RULE:bpmn.hitl.no-completer-identity -->
- Inline forms return fields and `Action`, not completer identity: `hitlTask` `CompletedByUser`, `AssignedToUser`, `CompletionTime` come only from Action App tasks. On an app task, map the completer with `outputs: { completedBy: '=hitlTask.CompletedByUser.EmailAddress' }` and read `vars.completedBy`. Never derive identity controls (four-eyes, "a different approver", an audit "who") from typed fields; when the request names no Action App, build the approvals as separate tasks and tell the user the control is not enforced until they use a deployed Action App or Action Center assignee groups with no shared members.

<!-- RULE:bpmn.hitl.task-settings -->
- `.humanTask()` writes only Action Center settings `title` and, on an inline form, `priority` (`Low`, `Medium`, `High`, `Critical`) and string `labels`. On an app task `check` accepts `priority` and `labels` but `compile` drops them: do not write them; tell the user to set them in Studio Web. Task timer (task SLA: reminder, reassign, unassign or auto-complete after a time) and assignee are set in Studio Web; `Timer` fails `check --source` (`TS2353`), compile alone drops it. Tell the user to set SLA in the panel. If the panel shows no Task timer (feature-flagged), or the process must act on breach (notify a manager), draw a non-interrupting `onTimer` in the task body and call it a process timer, not task SLA.

<!-- RULE:bpmn.hitl.output-map -->
- Map decisions used by routing through `outputs`, or `updates` when the task does not own the variable (`bpmn.variables.process-var-updates`); typed platform output is not populated by local runtime. Exercise every important outcome.

<!-- RULE:bpmn.hitl.default-path -->
- Without injected outcome, local debug takes the gateway default. Choose it deliberately and use `--hitl-response` to test non-default outcomes.

## Connectors and bindings

Operation choice and the author → check → prepare → check → compile loop: [`connectors.md`](connectors.md). These rules cover bindings.

<!-- RULE:bpmn.connector.bindings -->
- Keep connection/folder values symbolic in TypeScript and resolve them from `bindings.json`; only a live run proves environment bindings.

<!-- RULE:bpmn.binding.value-vs-resource-key -->
- `value` is the runtime value; `resourceKey` is never resolved. `=bindings.<id>` reads `value` (`default` on the wire); resolution is `supplied[id] ?? supplied[name] ?? value`, so a binding with neither is `UNRESOLVED` and a dispatching run refuses to start, naming each. `resourceKey` is design-time provenance for deploy re-resolution; it equals `value` when the property is the resource's identity (a queue's name); set both when they differ. A `folderPath` picked with its resource has no `value`, since the folder is not knowable when the resource is picked; keep a folder you are given (`folder: 'Shared'` writes `default="Shared"`). Author-side `bindings.json` reverses them (`resourceKey` = tenant value, `default` = offline placeholder); never carry semantics between files.

<!-- RULE:bpmn.connector.folder-companion -->
- `folderKey` is a connection companion, not a resource of its own: its `resourceKey` is the connection key; only `value` is the folder key. Declare the pair once, `.binding(c, { resource: 'Connection', propertyAttribute: 'ConnectionId', value })` and `.binding(f, { resource: 'Connection', propertyAttribute: 'folderKey', value })`, and read both from one node (`connection: '=bindings.c'`, `folderKey: '=bindings.f'`). A folder-keyed folder binding fails `validate` `MISSING_BINDING`; `check` warns `FOLDER_BINDING_KEYED_BY_FOLDER`/`FOLDER_BINDING_UNPAIRED` on bad pairing.

<!-- RULE:bpmn.connector.data-service -->
- Data Fabric records/files use `.dataService(id, { entity, connection, folder, op, … })`, with exactly `create`, `update`, `get`, `query`, `delete`, `downloadFile`, `uploadFile`, `deleteFile`. It writes `Intsvc.ActivityExecution`, needs no connector library or `prepare`, and declares `<id>_response`/`<id>_Error`; read record id as `=js:vars.<id>_response.Id`. A `downloadFile` response is a job attachment: pass `=js:vars.<id>_response` as an `uploadFile`'s `file`. Map results at the end event (`payload: { type: 'BPMN.Variables', outputRows: [{ name, type, var, source: '=js:vars.<id>_response' }] }`). Do not hand-fill `.activity('Intsvc.ActivityExecution', …)` for these operations; the library ships one Data Service operation (`query-entity-records`), so `.connector()` cannot author the rest; keep `.dataService()` as the default. `examples/ContractRegistry.bpmn.ts` is the full lifecycle.

<!-- RULE:bpmn.connector.data-service-paging -->
- A `query` returns at most `limit` records (`100` when omitted), and `limit` stops at `1000`: the connector returns the first 1,000 and nothing says the rest were dropped.
  When the design reads every record ("every row", "all open invoices"), page it unless the design caps the entity at 1,000 records; never one query:
  ```ts
  .var('pageStart', 'integer', { default: 0 })
  .var('rows', 'array', { default: [] })
  // …
  .exclusiveGateway('nextPage')
  .dataService('page', { ...df, op: 'query', sortBy: 'Id', ascending: true, start: '=js:vars.pageStart', limit: 1000 })
  .task('collect', { set: { rows: '=js:vars.rows.concat(vars.page_response)', pageStart: '=js:vars.pageStart + 1000' } })
  .choose('more', [
    { when: '=js:vars.page_response.length === 1000', body: (b) => b.goto('nextPage') },
    { otherwise: true, body: (b) => b },
  ])
  .sequenceFlow('nextPage', 'page')
  ```
  Sort on a field that never changes, such as `Id`, or a page repeats or skips records. Keep the `where` the design gives on `page`. The gateway is the loop's join: without it `check` warns `FAKE_JOIN`.
  The loop is the design's one read; name it on the final report's `Assumed:` line (Critical Rule 8).
<!--skill-flavor:sdk-df-query-paging:start-->
  Needs `@uipath/maestro-builder-sdk` 6.120.0 or later; an older `check` refuses `start: '=js:vars.pageStart'` with `TS2322`, so upgrade the SDK copy `uip` uses (workspace copy, else global) and check again.
<!--skill-flavor:sdk-df-query-paging:end-->

<!-- RULE:bpmn.connector.data-service-folder-entity -->
- Folder entities (picker shows it under a folder; request says "folder entity" or "entity scope: folder") use `entity: { name, folder: '<folder path>' }`, not plain name/hand-found keys. On `bpmn check --source` `RESOURCE_UNRESOLVED`, run `uip maestro registry prepare --entity <name> --folder-path <path>` in the `bpmn check`/`compile` directory (records `./.flow-sdk/resources.json`), then `check` again. Without a folder, `prepare` searches all folders: it records one match and names the folder to pin, or lists several and records none. `entity.folder` holds the ENTITY; the `folder` option holds the CONNECTION: two options even when the same folder. Every operation, file operations included, writes `_V3` (`CreateEntityRecord_V3`, …, `UploadFileToRecordField_V3`) as a V2 task: a folder entity as a picker binding, a tenant entity as `entityScope: 'tenant'` and `tenantEntityName` in `queryParameters`, a file field as `{"_fieldName": …}` in `body`.
<!--skill-flavor:sdk-upgrade:start-->
  Needs `@uipath/maestro-builder-sdk` 6.73.0 or later; an older SDK refuses `{ name, folder }` and has no key-less `prepare`, so upgrade the SDK copy `uip` uses (workspace copy, else global). If `uip maestro registry prepare --entity …` reports `missing required argument 'connector-key'`, run `npx flow-sdk registry prepare --entity …`.
<!--skill-flavor:sdk-upgrade:end-->
<!--skill-flavor:sdk-df-folder-v2:start-->
  Needs `@uipath/maestro-builder-sdk` 6.122.0 or later; an older SDK writes every record operation on a folder entity as a V1 task, which still validates and runs, so upgrade the SDK copy `uip` uses (workspace copy, else global) and compile again when a V2 task is asked for; do not hand-convert its rows.
<!--skill-flavor:sdk-df-folder-v2:end-->
<!--skill-flavor:sdk-df-v3:start-->
  An older SDK writes a tenant entity's record operations on the curated operations (`CreateEntityRecordCurated`, …), every file operation as a V1 task, and refuses a folder entity's file operation with `BPMN_DATA_SERVICE_FOLDER_FILE_OP`: upgrade the SDK copy `uip` uses (workspace copy, else global) and compile again; do not hand-convert its rows.
<!--skill-flavor:sdk-df-v3:end-->
<!--skill-flavor:folder-entity-resources:start-->
  Run `uip maestro bpmn refresh <project>` after `compile`, then, when the project has a solution, refresh `<SolutionDir>`'s resources with the `uipath-solution` skill (the folder holding the `.uipx`, `<Name>Solution/` in the default scaffold); the first writes the entity row to `bindings_v2.json`, the second declares it in the solution.
<!--skill-flavor:folder-entity-resources:end-->
- Do not pass folder entity name as plain `entity`, hand-fill `.activity()`, or add entity bindings; compile writes the pair. A V2 task reads it, so its entity can be re-pointed per environment at deploy. `entity: { name, folderKey }` is allowed for a known key; run the `uip maestro registry prepare --entity <name> --folder-key <key>` that `check` prints, then check again.
<!--skill-flavor:sdk-folder-key:start-->
  If `uip` answers `unknown option '--folder-key'`, run `npx flow-sdk registry prepare --entity <name> --folder-key <key>`. If `uip` says `--folder-key` needs a builder SDK release that supports it, or `npx flow-sdk` answers `unknown option '--folder-key'`, use `{ name, folder }` instead.
<!--skill-flavor:sdk-folder-key:end-->
- An `=` folder key cannot be recorded and produces V1 with no solution declaration; prefer `{ name, folder }`. Decompile keeps any connector task with a saved picker, folder entity included, as `.activity()` with its rows and bindings; it compiles back unchanged. `.eventTrigger()` takes the folder entity in its picker parameter, `parameters: { entityScope: 'folder', folderEntityName: { name, folder } }`, and shares the entity's pair with a `.dataService()` on it ([connector events](connectors.md#6-connector-events)).

<!-- RULE:bpmn.connector.parameter-rows -->
- `.connector()`, `.dataService()`, `.eventTrigger()`, `.waitForEvent()` write V2 (`activityConfigurationVersion: v2`), as Studio Web's connector panel saves and `uip maestro bpmn registry get --input-details` builds: path parameters in one JSON `pathParameters` row (`target="pathParameters"`), query parameters in `queryParameters` (`target="queryParameters"`), body in one `target="body"` row, multipart parts in `target="file"`; use library names (`send_as`, not `sendAs`). `.dataService()` writes V1 only for an `=` folder key.
<!--skill-flavor:sdk-v2-connector:start-->
  Needs `@uipath/maestro-builder-sdk` 6.84.0 or later; an older SDK writes a new `.connector()` task as V1 (rows below), so upgrade the SDK copy `uip` uses (workspace copy, else global) and compile again; do not hand-convert old rows.
<!--skill-flavor:sdk-v2-connector:end-->
- Imported V1 tasks keep one `target="path"`/`target="query"` row per parameter plus `operation`; leave them. New tasks beside them are V2; mixing is fine. Leave process-level `uipath:intsvcActivityConfig` marker as found; never add it to an existing workflow: Studio Web would read every unversioned V1 task as V2. Through `.activity()`, copy `registry get --input-details` `Data.V2.ElementXml` context rows, including `activityConfigurationVersion: 'v2'`; body fields go in `inputs` (JDBC `inputs: { script }` becomes body `{"script": …}`), path/query parameters in `inputs: { pathParameters: { … }, queryParameters: { … } }`. `inputRows` replaces `inputs`: spell every row, body row included (`{ name: 'body', type: 'json', target: 'body', body: { script } }`), or request fields are silently dropped. A row without `target` is not sent; `check` fails `CONNECTOR_INPUT_ROW_NO_TARGET`. See [connectors §4](connectors.md#4-when-the-connector-is-not-in-the-library).

## Brownfield editing

<!-- RULE:bpmn.brownfield.merge -->
- For targeted edits, decompile the original, edit source, then `merge` it back. Bare recompile rewrites untouched elements and loses layout; merge keeps them byte for byte. Renaming a process or start id: [`bpmn.package.derived`](bpmn-packaging.md#packaging-and-layout).

<!--skill-flavor:brownfield-merge-form:start-->
  ```bash
  uip maestro bpmn decompile <Project>/<Name>.bpmn -o <Name>.bpmn.ts --style nested
  # edit <Name>.bpmn.ts, then run check --source --baseline <Project>/<Name>.bpmn until no (edited) error is left
  # (bpmn.brownfield.check-baseline)
  uip maestro bpmn merge <Name>.bpmn.ts --original <Project>/<Name>.bpmn
  ```
  `merge` overwrites `--original`; pass no `-o`. Preserve line 1 stamp `// @decompiled-from … sha256:…`; pass no decompile options to merge. To fix source after a merge, edit the same `.bpmn.ts` and merge again, even after `format`. On `MERGE_ORIGINAL_CHANGED`, `MERGE_SOURCE_NOT_STAMPED`, or `MERGE_SOURCE_STAMP_UNREADABLE`, it writes nothing: decompile again and reapply. On `MERGE_OPTION_CONFLICT`, omit the merge decompile option. Needs `@uipath/maestro-builder-sdk` 6.95.0 or later; on an older SDK run the install command the ConfigError prints and merge again.
<!--skill-flavor:brownfield-merge-form:end-->
- Then `refresh` and `validate`; `format` only as `bpmn.brownfield.format` allows.

<!-- RULE:bpmn.brownfield.check-baseline -->
- Check only what you changed: pass the original `.bpmn` to `check` as `--baseline`.
  Without it, `check` judges the whole process, so a defect the original already has on an element you did not touch fails every edit.
  For instance, an import whose connector tasks name no connection gets one `INTSVC_CONNECTION_MISSING` error per task, and a one-word fix in a script task can never get a clean check.
  With `--baseline`, `check` decompiles the original, checks it the same way, and marks each finding:

  ```text
  $ uip maestro bpmn check <Name>.bpmn.ts --source --baseline <Project>/<Name>.bpmn
    ✗ [EXPR_UNDECLARED_REF] in scriptTask "Task_A" input: Expression references `vars.ghost`, ... (edited)
    ⚠ [INTSVC_CONNECTION_MISSING] "Activity_x" (Intsvc.ActivityExecution) names no connection ... (pre-existing, not counted)
  check: 1 error(s) in edited elements, 0 pre-existing SDK defect(s), 1 pre-existing warning(s).
  ```

  - **`(edited)`** (with `--output json`, `Origin: "edited"` under `Data.Diagnostics`; each finding's `NodeId` names its element): fix it. It is on an element you changed or added, or on an untouched element your edit broke (the original does not have it). A renamed element is a new element: its findings count. The exit code is 1 only while one is left.
  - **`(pre-existing, not counted)`**: the original already has it, on an element you did not change. It is a warning. Leave it unless the user asked you to fix it.
  - **`(pre-existing)` worded as a probable SDK defect** (`Class: "lowering"`): `compile` cannot write that element, so `merge` refuses too and the edit cannot be finished. Stop, do not edit the element to get around it, name the element, and tell the user it is a probable SDK defect to report at <https://github.com/UiPath/builder-sdk/issues>.
  - **`CHECK_INCOMPLETE`**: check stopped at a refusal about the whole process (two elements with one id), so the rest was not judged. Fix that refusal first, even if the original has it, then check again.

  "Unchanged" means the element builds the same from your source as from a fresh decompile of the original, payload included; wiring is not part of it. So keep line 1 of the `.bpmn.ts` (the decompile stamp): `check` decompiles the original with the options it records.
  Pass the original, not a compiled baseline. On the first `check` of an unedited decompile, every finding is pre-existing, so run that one without `--baseline` when you need to see the original's own problems.
<!--skill-flavor:sdk-check-baseline:start-->
  Needs `@uipath/maestro-builder-sdk` 6.98.0 or later and a `uip` that declares `--baseline` on `bpmn check` (the release with UiPath/cli#6080). `error: unknown option '--baseline'` comes from `uip` itself: an older `uip` rejects the flag before it loads any SDK, so upgrade `uip`, not the SDK. Until then, run `check --source` without `--baseline` and fix only the errors on elements you changed. A `uip` that has it refuses an older SDK with a ConfigError naming `--baseline on bpmn check`: run the install command the ConfigError prints, then check again.
<!--skill-flavor:sdk-check-baseline:end-->

<!-- RULE:bpmn.brownfield.nested-style -->
- `bpmn decompile --style nested` lifts boundaries, gateways, and event subprocesses, uses `flowMode('sequence')`, and verifies the lifted graph before writing. It keeps original flow ids, pinning each with `.flowIds([{ source, target, id }])` once at the top; merge requires this: it keys every process child by id (a renamed flow leaves an untouched gateway's `default` naming a missing id: `MISSING_CONDITION_EXPRESSION` at validate). `--keep-flow-ids` limits lifting to already matching derived ids, for source with no pin table. A non-`Flow_<source>_<target>` id remains flat without changing graph or ids.

<!-- RULE:bpmn.brownfield.connector-lift -->
- With `--library <dir>` (else the registry-pull cache; `--connectors-local <dir>` overlays it), decompile lifts only V2 `Intsvc.ActivityExecution` tasks the library can name into `.connector(key, action, inputs, { connection, folder, outputVar, errorVar, outputs })`, compiling and comparing each lift before writing; others stay verbatim `.activity()` with `contextVerbatim` and metadata, each reason reported (V1: `a V1 connector task, kept verbatim so it stays V1`). Copy the lifted `.connector()` form when adding a connector task to an import. Kept verbatim: a body field the static library does not declare (Data Fabric update entity columns; `registry prepare` loads them), a `connection` not a `=bindings.<id>` reference, a designer row with an attribute no option spells. A lifted task keeps the file's `jsonSchema` declaration as an explicit `.vars([…])` entry. Lifted canvas metadata is regenerated, so a no-edit `merge` round trip is not byte-identical for them; `--connectors verbatim` preserves tasks byte-identically. `examples/InvoiceApproval.bpmn.ts` shows both forms; its six `.connector()` calls predate the V2-only lift (from V1 tasks, now compiling to V2); a fresh decompile keeps all twelve verbatim.

<!-- RULE:bpmn.brownfield.unused-bindings -->
- `bpmn decompile` drops unreferenced bindings and reports them; a binding without `value` is unresolved and blocks dispatch. Pass `--keep-unused-bindings` only when the source must match the original row for row. `merge` carries the cleanup to the tenant (it takes the edited source's extension block).

<!-- RULE:bpmn.brownfield.palette-elements -->
- Decompile writes complex gateways as `.complexGateway(id, { name, default })` and bare call activities as `.plainTask(id, { element: 'bpmn:callActivity' })`; do not author bare calls (`validate` rejects, `check` reports `CALL_ACTIVITY_NO_PAYLOAD`). Use an `Orchestrator.Start*Process` type through `.activity()` with a process binding. Data objects/references/store references are omitted; preserve the `// DATA ELEMENTS LEFT TO THE ORIGINAL` header so merge retains them; bare compile drops them.
<!--skill-flavor:sdk-palette-elements:start-->
  Needs `@uipath/maestro-builder-sdk` 6.88.1 or later; an older SDK refuses every element above with "has no builder equivalent", so upgrade the SDK copy `uip` uses (workspace copy, else global) and decompile again.
<!--skill-flavor:sdk-palette-elements:end-->
- Decompile refuses a complex gateway with `activationCondition` or bare call with `calledElement`; removing either from the source `.bpmn` changes nothing at run time, so tell the user, remove it, and decompile again. The bare call still fails `validate` (`CALL_ACTIVITY_NO_PAYLOAD`) until given the type and binding above.

<!-- RULE:bpmn.brownfield.typed-element -->
- A typed node whose task element differs from the registry's decompiles with `element`, e.g.
  `.activity(id, 'Orchestrator.StartFlowProcess', { ..., element: 'bpmn:serviceTask' })`:
  Studio Web writes that type as a `bpmn:serviceTask`, the registry as a `bpmn:callActivity`.
  Keep `element` when you edit the node: without it, compile writes the registry's element
  and the node changes kind in the merged file.

<!--skill-flavor:sdk-typed-element:start-->
  Needs `@uipath/maestro-builder-sdk` 6.122.9 or later; an older `decompile` writes no
  `element`, so upgrade the SDK copy `uip` uses (workspace copy, else global) and
  decompile again.
<!--skill-flavor:sdk-typed-element:end-->

<!-- RULE:bpmn.brownfield.variable-updates -->
- A plain `bpmn:task` decompiles its primary `BPMN.Variables` rows as `.task(id, { set })`,
  for example `.task('sum', { set: { total: '=js:1' } })`.
  A script task keeps a `custom` row of that mapping in `outputRows`,
  for example `.scriptTask('sum', { script: 'return { total: 1 };', outputRows: [{ name: 'total', type: 'number', var: 'total', source: '=js:1', custom: true }] })`.
  A start event, an end event, and a subprocess keep that mapping in `payload`.
  A subprocess row the edit writes to a process variable is `custom: true`; without it `validate` warns `UNMARKED_VARIABLE_UPDATE`. Whether a start or end event row needs `custom` follows `bpmn.variables.process-var-updates`.

  ```ts
  import { bpmn } from '@uipath/maestro-builder-sdk/bpmn';

  export default bpmn('payloads')
    .name('Payloads')
    .flowMode('sequence')
    .var('total', 'number')
    .startEvent('start', { payload: { type: 'BPMN.Variables', outputRows: [{ name: 'total', type: 'number', var: 'total', source: '=js:1' }] } })
    .subProcess('box', (sp) => sp.startEvent('boxStart').endEvent('boxEnd'), { payload: { type: 'BPMN.Variables', outputRows: [{ name: 'total', type: 'number', var: 'total', source: '=js:vars.total', custom: true }] } })
    .endEvent('done', { payload: { type: 'BPMN.Variables', outputRows: [{ name: 'total', type: 'number', var: 'total', source: '=js:vars.total' }] } })
    .build();
  ```

  `decompile` writes `updateRows` only for a second `BPMN.Variables` mapping after the payload.
  Any other activity, such as a business rule, keeps those rows as `custom` outputs of its
  `uipath:activity`, which `decompile` writes in `outputRows`.
  Keep the option `decompile` emitted. Do not move a payload row into `updateRows`.
  Move a second-mapping row into the payload only when `validate` refused that mapping
  (`bpmn.orchestrator.business-rule`). `validate` refuses a `BPMN.Variables` mapping on
  any other activity and names the elements that can carry one.
  Change a row only when the user asked to change that assignment. A header comment that starts `// VARIABLE UPDATES LEFT TO THE ORIGINAL` names
  a node whose extra mapping the source cannot state; keep it, and merge the edit
  (`bpmn.brownfield.merge`), which keeps that mapping from the original.

<!--skill-flavor:sdk-variable-updates:start-->
  Needs `@uipath/maestro-builder-sdk` 6.122.9 or later; an older `decompile` writes no
  `updateRows` and no header note, so upgrade the SDK copy `uip` uses (workspace copy, else global) and decompile again.
<!--skill-flavor:sdk-variable-updates:end-->

<!-- RULE:bpmn.brownfield.no-message -->
- A message event with no message chosen (a bare `<bpmn:messageEventDefinition />`, as
  Studio Web saves it on events that host a connector wait or call) decompiles as
  `message: NO_MESSAGE`, imported from the SDK beside `bpmn`. Keep it: it compiles back
  to the bare definition. Do not replace it with `message: ''`: a blank name is refused
  with `BPMN_MESSAGE_NAME_EMPTY`, because it would declare a `bpmn:message` with no name,
  which `validate` rejects (`EVENT_OBJECT_EMPTY_REQUIRED_FIELD`). To make the event wait
  for or throw a named message, give it the name: `message: 'OrderPlaced'`.

<!--skill-flavor:sdk-no-message:start-->
  Needs `@uipath/maestro-builder-sdk` 6.122.5 or later; an older SDK decompiles the event
  as `message: ''` and compiles that to one nameless `Message_1` shared by every such
  event, which `validate` rejects. Upgrade the SDK copy `uip` uses (workspace copy, else global) and decompile again.
<!--skill-flavor:sdk-no-message:end-->

<!-- RULE:bpmn.brownfield.format -->
- Do not relayout a merged process unless the user asks for a tidy-up. Merge keeps original shapes, edges, pools, lanes, colors, placement (growing a lane, pool or expanded sub-process that lacks room and shifting shapes below, rerouting edges the edit rewired) and draws only additions. `format --relayout` lays out the whole diagram, keeping pools, lanes, colors but moving every placed shape; plain `format` on a CLI whose help lacks `--relayout` also relayouts, dropping pools, lanes, colors, placement. Run plain `format` only when `refresh`/`validate` reports `BPMN_PARSE_ERROR` with `No diagrams found`, `MISSING_DI_SHAPE`, or `MISSING_DI_EDGE`; then `refresh` and `validate`; on a CLI without `--relayout`, when the original had a diagram (`MISSING_DI_SHAPE`/`MISSING_DI_EDGE`), tell the user the canvas layout was reset. For a one-start/at-most-one-end template or user-chosen replacement, run `format --relayout` (a CLI without the flag: [Critical Rule 5](../SKILL.md#critical-rules)), then `refresh` and `validate`.
