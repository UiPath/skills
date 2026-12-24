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
- Public `.input()`/`.output()` types are `string`, `boolean`, `integer`, `number`, `array`, or `object`. `refresh` also names `json`; the SDK has no `json`; `check` fails `TS2345`. `double`/`float` pass `check`/`compile`/`validate` but `refresh` fails `Unsupported process input/output type "double"`; use `number`. `double` is valid for `.var()` and node output rows.

<!-- RULE:bpmn.variables.reserved-names -->
- `validate`/`refresh` reject `.var()`/`.input()` display names (id unless `name` is supplied), case-insensitively, with `RESERVED_VARIABLE_NAME`: `vars`, `iterator`, `metadata`, `bindings`, `datafabric`, `instanceglobals`, `orchestrator`, `outputs`, `result`, `runtime`, `senderinfo`, `this`. `check` does not report it. A job node's `outputs` key and `outputVar` are variable names too: `outputs: { result: '=result.x' }` fails `validate`, and `check` refuses it (`BPMN_SOURCE_BAD_ARGUMENT`: the key is the name of an expression namespace, not a variable); name the key for its value: `outputs: { message: '=result.message' }`. Public `.output()` may be named `result`.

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
- Write every expression you author as `=js:` JavaScript, in any field: `set`, `when`, row `source`, connector inputs, loop `collection`/`completion`, timer `date`. Plain `=` passes `compile`/`validate` but is C#, which the product is phasing out: beyond bare variable reads it opens the C# editor; a JavaScript method in it (`=vars.d.toLowerCase() == "approve"`) faults `400302`, or in a gateway `when` evaluates false and takes the wrong branch. `check` warns `EXPR_BARE_PREFIX` on every plain `=` text that is more than a bare reference or a literal and prints the `=js:` spelling as the fix (where the text uses C# members such as `.Contains(` or `.ToString(` it says `=js:` and the same text is no fix: rewrite it in JavaScript first), and errors with `EXPR_BARE_PREFIX_JS_SYNTAX` on JavaScript-only syntax such as `.length`. Local `flow-debug` does not show this ([offline checks](operate.md#debug--a-controlled-studio-web-run)). Retain plain forms only where the canvas writes them: a row `source` reading the node's own result (`=result…`, `=response…`, `=Error`, form field `=Action`, agent output `=Decision`), `=bindings.<id>`, `=iterator[0]`, start rows (`=vars.<inputId>`), and human-form `value` (`=vars.<id>`: UiPath expressions, not JavaScript). Imported plain expressions remain C# (`examples/InvoiceApproval.bpmn.ts`): leave them and copy none. In retained plain `=`, `.length` reads `null` with no incident: use `.Count`; `.length` works only in `=js:`. A `.task()` `set` value that is a JSON literal (`true`, `42`, `'ready'`) is written as the same literal in JavaScript (`=js:true`), so `set: { flag: true }` and `'=js:true'` are one row.

<!-- RULE:bpmn.variables.input-name -->
- Match inputs by display `name`; `.input('amount', 'number', { name: 'Amount' })` is supplied under `Amount`. Omit `name` unless the caller key differs from the id.

<!-- RULE:bpmn.variables.node-output-declares-itself -->
- A node's output row (`outputs`, `outputRows`, `outputVar`) declares its own variable when none is declared: an `outputs` row as `json`, a human task's `=Action` as `string`. Who may write and read that variable is `bpmn.variables.process-var-updates`. A start event's input mapping still targets a declared `.var()`. On an `.activity()` row, put JSON Schema on the row as `varSchema` (the id of a `.schema()` declaration), e.g. `outputRows: [{ name: 'response', type: 'jsonSchema', var: 'act_response', source: '=result', varSchema: 'responseSchema' }]`.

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

  An `updates` row reads the result through the node's own output variable, `outputs: { sumResult: '=result.response' }, updates: { total: '=js:vars.sumResult.total' }`, never `=result.<field>`; a human task's `=Action` is read directly.

<!-- RULE:bpmn.variables.element-id-is-placement -->
- `elementId` names a variable's owner (`bpmn.variables.process-var-updates`). `uip maestro bpmn validate` 1.203 requires the attribute on every variable, and compile writes the process id when `.var()` omits it. The runtime ignores it: declarations share one flat, document-wide-unique namespace. For inputs see `bpmn.variables.inputs-through-start`.

<!-- RULE:bpmn.variables.array-forms -->
- `.vars([…])`, `.bindings([…])`, and `.schemas([…])` take complete blocks; non-internal entries use `direction: 'input' | 'output'`. Singular `.var()`/`.input()`/`.output()`/`.binding()`/`.schema()` mix freely. Prefer arrays for more than a handful, as `bpmn decompile` writes them.

<!-- RULE:bpmn.variables.preserve-block -->
- `.preserve({ … })` is read and reported as ignored (info `BPMN_SOURCE_IGNORED`) and changes nothing, and `bpmn decompile` does not write it. Do not author it; delete one you inherit only if the user asks.

## Script tasks

<!-- RULE:bpmn.script.compute-step -->
- A new step whose job is computation (totalling or counting over a collection, filtering, combining several values, deciding) is a `.scriptTask()` everywhere outside a draft skeleton (bare `.task()` only there).
  `.task()` with `set` assigns or copies values (a per-item append, a status flag, one simple expression). The designer shows a `set` task as an Assign step, hiding its computation. Leave an import's existing `.task()`/`set` steps unchanged.

<!-- RULE:bpmn.script.result-response -->
- A v3 script task (`scriptVersion` v3, written by `.scriptTask()`) returns `result.response`; read `=result.response` or `=result.response.<field>`, never `=result.<field>`. Use `return value;`, not `return { response: value };`, which double-wraps to `result.response.response`. `check`, `compile`, and `validate` all accept `=result.<field>` on a v2-or-later script and the run completes with empty output, so read the rule yourself.

  ```ts
  .scriptTask('score', { script: 'return vars.amount * 0.01;', outputs: { riskScore: '=result.response' } })
  ```

  Returning an object: `script: 'return { severity: s, nextSteps: n };'` with `outputs: { severity: '=result.response.severity', nextSteps: '=result.response.nextSteps' }`.

<!-- RULE:bpmn.script.mapping-type -->
- Do not pass `type` to `.scriptTask()`; mapping type is always `BPMN.Variables`. Any other value (including `BPMN.ScriptTask`, which `registry get` lists) replaces the extension type, so the task does not run and outputs are null; it fails `BPMN_SCRIPT_TASK_TYPE_INVALID`. `.activity(id, 'BPMN.ScriptTask', …)` fails `BPMN_ACTIVITY_SCRIPT_TASK_TYPE`; use `.scriptTask()`.

<!-- RULE:bpmn.script.ts-string-escapes -->
- `script` and every `=js:` value is a TypeScript string. Escapes are processed first: quoted `\n` becomes a newline and faults `300501` "Invalid or unexpected token" although `check`/`validate` pass; `\d` becomes `d`. Double every backslash the script needs (`\\n`, `\\d`); in backticks also escape `\${` and ``\` ``.

<!-- RULE:bpmn.script.error-row -->
- Typed script errors use the task-scoped `Error` output row: `source: '=Error'` and `type: 'jsonSchema'`; the compile declares its variable with the platform error-envelope schema. It is not an error boundary/second end event. `.scriptTask()` has no `errorVar`, so spell both rows with `outputRows`, which replaces `outputs`:

  ```ts
  .scriptTask('score', {
    script: 'return vars.amount * 0.01;',
    outputRows: [
      { name: 'scriptResponse', type: 'double', var: 'riskScore', source: '=result.response' },
      { name: 'Error', type: 'jsonSchema', var: 'score_Error', source: '=Error' },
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
  | `WebApp` (an Action App) | `.humanTask()` with an inline form, per [Human tasks](#human-task-outcomes): the SDK cannot yet bind the app |
  | `Flow` | `.activity(id, 'Orchestrator.StartFlowProcess', { context: { name, folderPath } })`, or `…StartFlowProcessAsync` |
  | `Function` (a Coded Function, not an agent) | `.activity(id, 'Orchestrator.ExecuteFunctionAsync', { context: { name, folderPath } })` (Preview) |
  | An agent behind an Integration Service connection | not built in this preview (`.externalAgent()` is refused by `check`): write a bare `.task()` naming it and tell the user |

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
- Job output arguments are `result` fields; map with node `outputs`, e.g. `.executeApiWorkflow('greet', { process, folder, input, outputs: { message: '=result.message' } })`. The same applies to `.startProcess()`, `.startAgent()`, and waited `.startAgenticProcess()`/`.startCaseProcess()` without `async`. These builders take no `outputRows`, and only `.startAgenticProcess()`/`.startCaseProcess()` take `async`: `check` refuses either (`BPMN_SOURCE_UNKNOWN_OPTION`, naming the options the call does take). `outputVar` (default `<id>_processResponse`) holds the whole `result`, every output argument in one object: use it to pass them on together, and `outputs` for an argument a later node reads. Use the deployed workflow's own argument name; if no live run has shown it, say the mapping is unverified.
  The source is an expression, not a key: read a non-identifier name (`test-123`, a space, unicode) with brackets, `outputs: { test123: '=this["test-123"]' }`, written `source="=this[&quot;test-123&quot;]"`. Use the name exactly as declared, unescaped (a TypeScript string literal still needs its own escapes); an empty name or one containing `"` or `]` cannot be mapped: report it unsupported. Bare `=result.test-123` is subtraction: a wrong number (`27` when `result.test` is `150`) or an empty variable, with no error.

<!-- RULE:bpmn.http.manual -->
- Manual no-connection HTTP is `.http(id, { url, method, parameters, headers, body })` with no `connection` (`ImplicitConnection`). `outputVar` defaults to `<id>_response`; `<id>_code`, `<id>_headers`, and `<id>_Error` hold the rest. Never put a credential (bearer token, API key, password) in `headers`/`url`: it is stored in plain text in `.bpmn` and Studio Web. Use a connection ([connectors](connectors.md)); ask the user when none exists; if they insist on a literal, say where it will be visible before upload. An imported old manual form (`mode="manual"`, request as context rows) faults 102018 `Body cannot be null`; rewrite it as `.http()` and merge.

<!-- RULE:bpmn.http.connector -->
- For an existing connection and catalog-absent endpoint use `.http(id, { method, url, connection, folder, connectorKey })`. First run `uip is connections base-url <CONNECTION_ID> --output json`; it must host the target API, else do not bind it or send this API's path relative to it: use the manual form above with the absolute URL (its SDK note applies). An API needing a credential rejects it until rebuilt on a connection for that host; name that connection on `Needs:` ([connectors](connectors.md)). `url` is the vendor endpoint relative to that base (Slack's `/team.info` under `https://slack.com/api`), never an Integration Service `Path` from `uip is resources list`/`describe` (vendor 404, `[102021] Received failure from vendor system`); another-host absolute URLs fail 400 `Invalid request URL`. Get `connectorKey` from `uip is connections list --all-folders --output json`; omit only for `uipath-uipath-http`. A wrong/missing key passes `check`, fails `validate` with `MISSING_BINDING`. `connection`/`folder` are the connection's real `Name` and the folder's name, exactly as `connections list` shows them, written as for a `.connector()` ([connectors §3](connectors.md#3-the-loop-author--check--prepare--check--compile)): `check` warns `LEDGER_ROW_MISSING` and prints the `registry prepare --connection … --folder …` that records their ids; the folder is required. `outputVar` (`<id>_response`) is the body; `<id>_code`, `<id>_headers`, `<id>_Error` hold the rest.

  ```ts
  .http('rateLimit', { method: 'GET', url: '/rate_limit', connection: 'GitHub Prod', folder: 'Shared', connectorKey: 'uipath-microsoft-github' })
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
  `.businessRule()` has no `outputRows` option and writes no custom row (`validate` refuses a second `BPMN.Variables` mapping there: `BPMN.Variables cannot be attached to bpmn:businessRuleTask`), so spell such a node as `.activity('Orchestrator.BusinessRules', …)` with the `BusinessRule` binding pair, `contextVerbatim: true`, and `outputRows`: keep the `output` row (`source: '=result'`, `var: '<id>_businessRuleResponse'`) and the `Error` row, keep every unrelated row (a row that reads `=result.<path>` is the activity result, and `validate` still warns `UNMARKED_VARIABLE_UPDATE` for one that writes a process variable), and give the `<var>` row `source` `=js:vars.<id>_businessRuleResponse.<decisionKey>.<column>`, `type` `<var type>`, `custom: true`. Each variable has exactly one row. In the program below, the `tier` row replaced `outputs: { tier: '=result.eligibility.tier' }`, and `auditId` is a different variable the user did not ask to change:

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
    .endEvent('done');
  ```
  An existing process is a brownfield edit (`bpmn.brownfield.merge`): decompile it, replace the node's `.businessRule(...)` call with this `.activity(...)` call (or, when the node is already `.activity(...)`, copy the moved rows onto its `outputRows`), add the `.bindings()` and `.vars()` entries it uses that the source does not declare (`EXPR_UNDECLARED_REF`), and `merge`.
<!--skill-flavor:business-rule-update-merge:end-->

<!-- RULE:bpmn.runtime.metadata -->
- `metadata.*` is empty in local `flow-debug`; for offline checks use literals or `vars.*`.

## Human task outcomes

<!-- RULE:bpmn.hitl.inline-form-default -->
- Always author inline forms: `.humanTask(id, { form: { fields, outcomes }, outputs: { decision: '=Action' } })`; the form travels in `.bpmn`. `.humanTask(id, { app })` writes v1 `Actions.HITL` with only `appId`: `validate` rejects it (`MISSING_BINDING`/`MISSING_RESOURCE`), the engine does not read it. For a deployed Action App, author the inline form, tell the user it is unbound and to switch it in Studio Web; never substitute `.task()`.
- Field `direction`: `input` (shown, `value: '=vars.x'`), `output` (answer lands in `variable`, default id), `inOut` (shown, editable, written back); `type` is the data type: `{ id: 'amount', label: 'Amount', type: 'number', direction: 'input', value: '=vars.amount' }`; `type: 'input'` fails `check` (`TS2322`). Field ids are plain non-reserved identifiers (`reviewNote`, not `review-note` or `default`), never `Action`; outcome ids are unique, derived ids included (`Needs review` and `Needs-review` collide); one form field per answer variable; no answer variable equals an `outputs` key (field `decision` beside `outputs: { decision: '=Action' }` is refused); pickers (`singleSelect`, `multiSelect`, `enum`, dropdown `controlType`) require `options`, e.g. `[{ id: 'o1', value: 'high', label: 'High' }]`.
- Inline forms need the tenant's quick-form flag; without it the human task fails `170004` `Invalid input for the HITL task` (pre-mid-September 2026 engines: `170015` `No app … found`). Tell the user to enable it on the tenant; never fall back to `.task()` or `app`. Studio Web Edit Schema does not open for inline forms.

<!-- RULE:bpmn.hitl.no-completer-identity -->
- Inline forms return fields and `Action`, not completer identity: `hitlTask` `CompletedByUser`, `AssignedToUser`, `CompletionTime` come only from Action App tasks, which the SDK cannot bind. Never derive identity controls (four-eyes, "a different approver", an audit "who") from typed fields; route instead and tell the user to switch to an Action App in Studio Web or use Action Center assignee groups.

<!-- RULE:bpmn.hitl.task-settings -->
- `.humanTask()` writes only Action Center settings `title`, `priority` (`Low`, `Medium`, `High`, `Critical`), and string `labels`. Task timer (task SLA: reminder, reassign, unassign or auto-complete after a time) and assignee are set in Studio Web; `Timer` fails `check` (`TS2353`), compile alone drops it. Tell the user to set SLA in the panel. If the panel shows no Task timer (feature-flagged), or the process must act on breach (notify a manager), draw a non-interrupting `onTimer` in the task body and call it a process timer, not task SLA.

<!-- RULE:bpmn.hitl.output-map -->
- Map decisions used by routing through `outputs`, or `updates` when the task does not own the variable (`bpmn.variables.process-var-updates`); typed platform output is not populated by local runtime. Exercise every important outcome.

<!-- RULE:bpmn.hitl.default-path -->
- Without injected outcome, local debug takes the gateway default. Choose it deliberately and use `--hitl-response` to test non-default outcomes.

## Connectors and bindings

Operation choice and the author → check → prepare → check → compile loop: [`connectors.md`](connectors.md). These rules cover bindings.

<!-- RULE:bpmn.connector.bindings -->
- Write a connector node's connection and folder by their real names (`connection: 'Jira Prod', folder: 'Shared'`); never an id in source. `registry prepare` records the ids in the ledger (`.flow-sdk/registry/resolved.json`), and `compile`/`merge` write the binding rows and `bindings_v2.json` from it; only a live run proves environment bindings. An unanswered name compiles to the empty connection id: `check` warns `LEDGER_ROW_MISSING` and prints the exact `registry prepare` to run ([connectors §3](connectors.md#3-the-loop-author--check--prepare--check--compile)). `bindings.json`, `connectors-local`, and `resources.json` no longer exist; the flags `--bindings`, `--library`, `--connectors-local`, and `--resources` are accepted and not read.

<!-- RULE:bpmn.binding.value-vs-resource-key -->
- `value` is the runtime value; `resourceKey` is never resolved. `=bindings.<id>` reads `value` (`default` on the wire); resolution is `supplied[id] ?? supplied[name] ?? value`, so a binding with neither is `UNRESOLVED` and a dispatching run refuses to start, naming each. `resourceKey` is design-time provenance for deploy re-resolution; it equals `value` when the property is the resource's identity (a queue's name); set both when they differ. A `folderPath` picked with its resource has no `value`, since the folder is not knowable when the resource is picked; keep a folder you are given (`folder: 'Shared'` writes `default="Shared"`).

<!-- RULE:bpmn.connector.folder-companion -->
- `folderKey` is a connection companion, not a resource of its own: its `resourceKey` is the connection key; only `value` is the folder key. A `.connector()` or connected `.http()` writes the pair for you from its `connection`/`folder` names. Declare one by hand only for `.dataService()`, whose `connection` and `folder` name two bindings the process declares once, `.binding(c, { resource: 'Connection', propertyAttribute: 'ConnectionId', value })` and `.binding(f, { resource: 'Connection', propertyAttribute: 'folderKey', value })`, and read both from one node (`connection: 'c', folder: 'f'`, as `examples/ContractRegistry.bpmn.ts` does). A folder-keyed folder binding fails `validate` `MISSING_BINDING`; a placeholder `value` draws `CONNECTION_BINDING_NOT_GUID` from `check`, and `refresh` refuses it.

<!-- RULE:bpmn.connector.data-service -->
- Data Fabric records use `.dataService(id, { entity, connection, folder, op, … })`, with `op` exactly `create`, `update`, `get`, `query`, or `delete`. It writes `Intsvc.ActivityExecution`, needs no registry lock entry or `prepare`, and declares `<id>_response`/`<id>_Error`; read the record id as `=js:vars.<id>_response.Id`. `.dataService()` takes no `outputs`: map results at the end event (`payload: { type: 'BPMN.Variables', outputRows: [{ name, type, var, source: '=js:vars.<id>_response' }] }`). Not built in `.dataService()`, each refused by `check`: the file operations `downloadFile`, `uploadFile`, `deleteFile`, and a folder-scoped entity. A file to or from a record goes through `.connector()` (a file input or file response of a connector task is built; [Data Fabric](connectors.md#5-data-fabric)). For a folder-scoped entity build the rest of the process, write the step as a bare `.task('<id>', { name: '<operation, entity>' })`, and tell the user it is not built in this preview. Do not hand-fill `.activity('Intsvc.ActivityExecution', …)` for these operations. `examples/ContractRegistry.bpmn.ts` is the lifecycle of the five.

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
  Sort on a field that never changes, such as `Id`, or a page repeats or skips records. Keep the `where` the design gives on `page`. The gateway is the loop's join: without it `check` warns `FAKE_JOIN`. `df` is `{ entity, connection, folder }` with `connection` and `folder` the ids of the two declared bindings.
  The loop is the design's one read; name it on the final report's `Assumed:` line (Critical Rule 8).

<!-- RULE:bpmn.connector.data-service-folder-entity -->
- A folder-scoped entity (the picker shows it under a folder; the request says "folder entity" or "entity scope: folder") is not built in `.dataService()`: `entity: { name, folder: '<folder path>' }` is refused by `check`, and so is a connection key in place of a declared binding id. `uip maestro registry prepare --entity <ENTITY_NAME> --folder-path <FOLDER_PATH>` (also `--folder-key <KEY>`) records a folder entity's resource row in the ledger, and `--kind <KIND> --name <NAME>` does the same for a published resource (`Process`, `Asset`, `Queue`, `Bucket`, `Index`, `App`, `Trigger`, `ChoiceSet`, `Connection`, `Entity`), but no BPMN builder call reads those rows in this preview. Use a tenant entity (`entity: '<ENTITY_NAME>'`), or write the step as a bare `.task()` and tell the user. A decompiled task that already carries a saved picker keeps it as `.activity()` with its rows and bindings; leave it.

<!-- RULE:bpmn.connector.parameter-rows -->
- `.connector()`, `.dataService()`, `.eventTrigger()`, `.waitForEvent()` write V2 (`activityConfigurationVersion: v2`), as Studio Web's connector panel saves: path parameters in one JSON `pathParameters` row (`target="pathParameters"`), query parameters in `queryParameters` (`target="queryParameters"`), body in one `target="body"` row, multipart parts in `target="file"`; use the operation page's names (`send_as`, not `sendAs`). Output rows follow the designer's shape: `response`, any extra output the operation has (Slack's `ts`), and `Error`.
- Imported V1 tasks keep one `target="path"`/`target="query"` row per parameter plus `operation`; leave them. New tasks beside them are V2; mixing is fine. Leave the process-level `uipath:intsvcActivityConfig` marker as found; never add it to an existing workflow: Studio Web would read every unversioned V1 task as V2. Through `.activity()`, copy the `registry get --input-details` `Data.V2.ElementXml` context rows, including `activityConfigurationVersion: 'v2'`; body fields go in `inputs` (JDBC `inputs: { script }` becomes body `{"script": …}`), path/query parameters in `inputs: { pathParameters: { … }, queryParameters: { … } }`. `inputRows` replaces `inputs`: spell every row, body row included (`{ name: 'body', type: 'json', target: 'body', body: { script } }`), or request fields are silently dropped. A row without `target` is not sent. See [connectors §4](connectors.md#4-when-prepare-cannot-reach-the-operation).

## Brownfield editing

<!-- RULE:bpmn.brownfield.merge -->
- For targeted edits, decompile the original, edit source, then `merge` it back. Bare recompile rewrites untouched elements and loses layout; merge keeps them. A merge of a source you did not edit changes nothing in the file. Renaming a process or start id: [`bpmn.package.derived`](bpmn-packaging.md#packaging-and-layout).

  ```bash
  uip maestro bpmn decompile <Project>/<Name>.bpmn -o <Name>.bpmn.ts
  # edit <Name>.bpmn.ts, then run check --baseline <Project>/<Name>.bpmn until no edited error is left
  # (bpmn.brownfield.check-baseline)
  uip maestro bpmn merge <Name>.bpmn.ts --original <Project>/<Name>.bpmn
  ```

  Line 1 of the source is the stamp `// @decompiled-from … sha256:…`; keep it, because `merge` finds the original and checks it unchanged through it. `--original` names the artifact when the stamp's path is not it. By default `merge` overwrites the original and restamps the source; `-o <OUTPUT>` writes the merged artifact elsewhere and leaves the original alone, and `--dry-run` reports the write set and changes nothing. To fix the source after a merge, edit the same `.bpmn.ts` and merge again, even after `format`. `decompile` over a source that has edits since its last stamp refuses and says to merge them or pass `--force`.
  `compile -o` onto the original is refused (`OUTPUT_IS_ORIGINAL`, naming `merge` and `--force`), because `compile` keeps nothing `merge` keeps (layout, ids and members the source does not state, the rest of the document); `--force` replaces the artifact with what the source says, with a warning.
  On `MERGE_ORIGINAL_CHANGED`, `MERGE_SOURCE_NOT_STAMPED`, or `MERGE_SOURCE_STAMP_UNREADABLE`, it writes nothing: decompile again and reapply.
- Then `refresh` and `validate`; `format` only as `bpmn.brownfield.format` allows.

<!-- RULE:bpmn.brownfield.check-baseline -->
- Check only what you changed: pass the original `.bpmn` to `check` as `--baseline` (`--original` is the same option).
  Without it, `check` judges the whole process, so a defect the original already has on an element you did not touch fails every edit.
  With `--baseline`, `check` decompiles the original, checks it the same way, and marks each finding:

  ```text
  $ uip maestro bpmn check <Name>.bpmn.ts --baseline <Project>/<Name>.bpmn
  bpmn check: error: in work: the expression `=js:vars.nope` reads `vars.nope`, but no variable of the process has the name "nope"; …
  bpmn check: 1 error, 0 warnings (0 pre-existing)
  ```

  - A finding on an element you changed or added, or on an untouched element your edit broke, is **edited**: fix it. With `--json` its entry carries `"origin": "edited"` and a `unit` naming its element. A renamed element is a new element: its findings count. The exit code is 1 only while an error is left.
  - A finding the original already has, on an element you did not change, is **pre-existing**: with `--json` `"origin": "pre-existing"`; the summary counts it as `N pre-existing`. It is not counted against the edit; leave it unless the user asked you to fix it.
  - "Unchanged" means the element builds the same from your source as from a fresh decompile of the original, payload included; wiring is not part of it. So keep line 1 of the `.bpmn.ts` (the decompile stamp). Pass the original, not a compiled baseline. On the first `check` of an unedited decompile, every finding is pre-existing, so run that one without `--baseline` when you need to see the original's own problems.

<!-- RULE:bpmn.brownfield.nested-style -->
- `bpmn decompile` lifts boundaries, gateways, and event subprocesses into nesting wherever it can verify the lifted graph compiles to the same one, uses `flowMode('sequence')`, and leaves the rest flat with a printed reason; `--style` is accepted and ignored. Merge keys every process child by id: a renamed flow becomes a new one, its old diagram edge is deleted, and a gateway `default` naming a missing id fails `validate` (`MISSING_CONDITION_EXPRESSION`). Keep the flow ids `decompile` wrote (an explicit `.sequenceFlow(a, b, { id })` or `.flowIds([…])` pin) and rename none.

<!-- RULE:bpmn.brownfield.connector-lift -->
- Decompile lifts a V2 `Intsvc.ActivityExecution` task the registry lock can name into `.connector(key, action, inputs, { connection, folder, outputVar, errorVar, outputs })`, compiling and comparing each lift before writing; others stay verbatim `.activity()` with `contextVerbatim` and metadata, each reason reported (V1: `a V1 connector task, kept verbatim so it stays V1`). With no lock entry for the operation, run `registry prepare uipath.connector.<KEY>.<ACTION>` and decompile again to get the lifted form. Copy the lifted `.connector()` form when adding a connector task to an import. Kept verbatim: a body field the lock's definition does not declare, a `connection` that is not a `=bindings.<id>` reference, a designer row with an attribute no option spells. A lifted task keeps the file's `jsonSchema` declaration as an explicit `.vars([…])` entry. `examples/InvoiceApproval.bpmn.ts` shows both forms.

<!-- RULE:bpmn.brownfield.unused-bindings -->
- `merge` removes a binding only when the edit orphaned it (the original read `=bindings.<id>` and the result does not); a binding without `value` is unresolved and blocks dispatch. The decompile flags `--keep-unused-bindings` and `--keep-flow-ids` are accepted and do nothing.

<!-- RULE:bpmn.brownfield.palette-elements -->
- Decompile writes complex gateways as `.complexGateway(id, { name, default })` and bare call activities as `.plainTask(id, { element: 'bpmn:callActivity' })`; do not author bare calls (`validate` rejects, `check` reports `CALL_ACTIVITY_NO_PAYLOAD`). Use an `Orchestrator.Start*Process` type through `.activity()` with a process binding. Data objects/references/store references are omitted; preserve the `// DATA ELEMENTS LEFT TO THE ORIGINAL` header so merge retains them; bare compile drops them.
- Decompile refuses a complex gateway with `activationCondition` or bare call with `calledElement`; removing either from the source `.bpmn` changes nothing at run time, so tell the user, remove it, and decompile again. The bare call still fails `validate` (`CALL_ACTIVITY_NO_PAYLOAD`) until given the type and binding above.

<!-- RULE:bpmn.brownfield.typed-element -->
- A typed node whose task element differs from the registry's decompiles with `element`, e.g.
  `.activity(id, 'Orchestrator.StartFlowProcess', { ..., element: 'bpmn:serviceTask' })`:
  Studio Web writes that type as a `bpmn:serviceTask`, the registry as a `bpmn:callActivity`.
  Keep `element` when you edit the node: without it, compile writes the registry's element
  and the node changes kind in the merged file.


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
    .endEvent('done', { payload: { type: 'BPMN.Variables', outputRows: [{ name: 'total', type: 'number', var: 'total', source: '=js:vars.total' }] } });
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


<!-- RULE:bpmn.brownfield.no-message -->
- A message event with no message chosen (a bare `<bpmn:messageEventDefinition />`, as
  Studio Web saves it on events that host a connector wait or call) decompiles as
  `message: NO_MESSAGE`, imported from the SDK beside `bpmn`. Keep it: it compiles back
  to the bare definition. Do not replace it with `message: ''`: a blank name would declare a `bpmn:message` with no name,
  which `validate` rejects (`EVENT_OBJECT_EMPTY_REQUIRED_FIELD`). To make the event wait
  for or throw a named message, give it the name: `message: 'OrderPlaced'`.


<!-- RULE:bpmn.brownfield.format -->
- Do not relayout a merged process unless the user asks for a tidy-up. Merge keeps original shapes, edges, pools, lanes, colors, placement (growing a lane, pool or expanded sub-process that lacks room and shifting shapes below, rerouting edges the edit rewired) and draws only additions. `format --relayout` lays out the whole diagram, keeping pools, lanes, colors but moving every placed shape; plain `format` on a CLI whose help lacks `--relayout` also relayouts, dropping pools, lanes, colors, placement. Run plain `format` only when `refresh`/`validate` reports `BPMN_PARSE_ERROR` with `No diagrams found`, `MISSING_DI_SHAPE`, or `MISSING_DI_EDGE`; then `refresh` and `validate`; on a CLI without `--relayout`, when the original had a diagram (`MISSING_DI_SHAPE`/`MISSING_DI_EDGE`), tell the user the canvas layout was reset. For a one-start/at-most-one-end template or user-chosen replacement, run `format --relayout` (a CLI without the flag: [Critical Rule 5](../SKILL.md#critical-rules)), then `refresh` and `validate`.
