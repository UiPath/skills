<!--skill-flavor:sdk-upgrade:start-->
  Needs `@uipath/maestro-builder-sdk` 6.73.0 or later. Studio Web ships its own SDK: when it refuses `{ name, folder }` or the key-less `prepare`, tell the user that this Studio Web build cannot author a folder entity yet.
<!--skill-flavor:sdk-upgrade:end-->

<!--skill-flavor:folder-entity-resources:start-->
  Run `uip maestro bpmn refresh .` after the merge: it turns the two bindings into the entity's row in `bindings_v2.json`. Do not run `uip solution resources refresh`: it fails in Studio Web. Check with `uip solution resources list --source local --output json` that the solution declares the entity; when it does not, tell the user.
<!--skill-flavor:folder-entity-resources:end-->

<!--skill-flavor:sdk-df-query-paging:start-->
  Needs `@uipath/maestro-builder-sdk` 6.120.0 or later. Studio Web ships its own SDK: when `check` refuses `start: '=js:vars.pageStart'` with `TS2322`, tell the user that this Studio Web build cannot page a Data Fabric query, so the read returns only its first 1,000 records.
<!--skill-flavor:sdk-df-query-paging:end-->

<!--skill-flavor:sdk-df-folder-v2:start-->
  Needs `@uipath/maestro-builder-sdk` 6.122.0 or later. Studio Web ships its own SDK: when it writes `create`, `update`, `get` or `query` on a folder entity with a literal folder key as a V1 task (one `target="query"` row per parameter), the task still runs. Tell the user that this Studio Web build writes V1 Data Fabric tasks for folder entities; do not hand-convert its rows. A folder key written as an `=`-expression is a V1 task on every SDK: say nothing about it.
<!--skill-flavor:sdk-df-folder-v2:end-->

<!--skill-flavor:sdk-df-v3:start-->
  Studio Web ships its own SDK: when it writes a tenant entity's record operations on the curated operations (`CreateEntityRecordCurated`, …) or a file operation as a V1 task, the task still runs; tell the user that this Studio Web build writes older Data Fabric tasks, and do not hand-convert its rows. When it refuses a folder entity's file operation with `BPMN_DATA_SERVICE_FOLDER_FILE_OP`, tell the user that this Studio Web build cannot do it yet; do not fall back to a tenant entity or hand-fill. A folder entity's `delete` on an older build is a V1 task: say nothing about it.
<!--skill-flavor:sdk-df-v3:end-->

<!--skill-flavor:sdk-folder-key:start-->
  Studio Web ships its own `uip` and SDK: when `prepare` answers `unknown option '--folder-key'`, or says `--folder-key` needs a builder SDK release that supports it, name the folder by path with `{ name, folder }` instead, which needs no `--folder-key`.
<!--skill-flavor:sdk-folder-key:end-->

<!--skill-flavor:sdk-v2-connector:start-->
  Needs `@uipath/maestro-builder-sdk` 6.84.0 or later. Studio Web ships its own SDK: when it writes a new `.connector()` task with one `target="path"` / `target="query"` row per parameter and an `operation` context row, the task is V1 and still runs. Tell the user that this Studio Web build writes V1 connector tasks; do not hand-convert its rows.
<!--skill-flavor:sdk-v2-connector:end-->

<!--skill-flavor:sdk-palette-elements:start-->
  Needs `@uipath/maestro-builder-sdk` 6.88.1 or later. Studio Web ships its own SDK: when `decompile` refuses one of these elements with "has no builder equivalent", tell the user that this Studio Web build cannot edit that element yet.
<!--skill-flavor:sdk-palette-elements:end-->

<!--skill-flavor:sdk-typed-element:start-->
  Needs `@uipath/maestro-builder-sdk` 6.122.9 or later. Studio Web ships its own SDK: if a decompiled `Orchestrator.StartFlowProcess` `.activity()` has no `element`, tell the user that editing that node turns it into a call activity.
<!--skill-flavor:sdk-typed-element:end-->

<!--skill-flavor:sdk-process-var-updates:start-->
  A start event, an end event and a sub-process take `updates` on any SDK that has it. On any other node `updates` needs `@uipath/maestro-builder-sdk` 6.129.2 or later. Studio Web ships its own SDK: an older one writes a second `BPMN.Variables` mapping that `validate` refuses (`BPMN.Variables cannot be attached to bpmn:<type>`), so map the result into the node's own variable (its `outputs`, or its default `outputVar`), then write the variable from it in a `.task({ set })` step directly after the node, inside the same sub-process.
<!--skill-flavor:sdk-process-var-updates:end-->

<!--skill-flavor:sdk-variable-updates:start-->
  Needs `@uipath/maestro-builder-sdk` 6.122.9 or later. Studio Web ships its own SDK, and an older one writes no `updateRows`: merge the edit (`bpmn.brownfield.merge`), which keeps the original's mapping on every node you did not edit, and do not compile the source bare.
<!--skill-flavor:sdk-variable-updates:end-->

<!--skill-flavor:sdk-no-message:start-->
  Needs `@uipath/maestro-builder-sdk` 6.122.5 or later. Studio Web ships its own SDK: when a decompiled source carries `message: ''` instead of `message: NO_MESSAGE`, this Studio Web build compiles it to one nameless `Message_1` that `validate` rejects; tell the user that this Studio Web build cannot round-trip a message event with no message chosen yet. Do not invent a message name or drop `message` to get past it: either changes what the event waits for.
<!--skill-flavor:sdk-no-message:end-->

<!--skill-flavor:sdk-script-result:start-->
  Needs `@uipath/maestro-builder-sdk` 6.93.7 or later. Studio Web ships its own SDK, and an older `check` does not report it: read `=result.response` yourself.
<!--skill-flavor:sdk-script-result:end-->

<!--skill-flavor:sdk-script-type:start-->
  Needs `@uipath/maestro-builder-sdk` 6.93.8 or later. Studio Web ships its own SDK, and an older one writes whatever `type` says: never pass `type`.
<!--skill-flavor:sdk-script-type:end-->

<!--skill-flavor:sdk-http-manual:start-->
  Needs `@uipath/maestro-builder-sdk` 6.93.9 or later. Studio Web ships its own SDK: when `compile` writes the old manual form (`mode="manual"` with the request as context rows), the run faults, so tell the user that this Studio Web build cannot write a plain HTTP call yet.
  From 6.93.9, `outputVar` is the body, so read `vars.<id>_response.x`, not `vars.<id>_response.body.x`, which read the old form's whole response.
<!--skill-flavor:sdk-http-manual:end-->

<!--skill-flavor:sdk-hitl-app:start-->
  Needs `@uipath/maestro-builder-sdk` 6.120.18 or later. Studio Web ships its own SDK: when `check` refuses `folder`, or `compile` writes the task with an `appId` row, tell the user that this Studio Web build cannot bind an Action App yet and write the inline form.
<!--skill-flavor:sdk-hitl-app:end-->

<!--skill-flavor:brownfield-merge-form:start-->
  In Studio Web, merge through the round trip of the [Validation loop](../SKILL.md#validation-loop): it compiles the edit to `<Draft>/edited/` and merges that file, never the `.bpmn.ts`.
<!--skill-flavor:brownfield-merge-form:end-->

<!--skill-flavor:sibling-deploy:start-->
  3. With the user's go-ahead, publish the open solution as [Publish and deploy](operate.md#publish-and-deploy) says, and have the user confirm it in Publish history.
     A personal-workspace publish deploys itself: run no `deploy run`. A shared-location publish is deployed once with `uip solution deploy run`, as that section says.
<!--skill-flavor:sibling-deploy:end-->

<!--skill-flavor:sibling-redeploy:start-->
  Ship the finished process by publishing the open solution again to the same destination.
  A personal-workspace publish deploys itself. After a shared-location publish, with the user's go-ahead, move step 3's deployment to it with
  `uip solution deploy upgrade --name <DEPLOYMENT_NAME> --package-name <PACKAGE_NAME> --output json` (with no `--version`, it takes the newest published one).
  Never run a second `deploy run`: it deploys to a new folder, which the node does not name.
<!--skill-flavor:sibling-redeploy:end-->

<!--skill-flavor:business-rule-key:start-->
  `<decisionKey>` is the decision's `OutputArguments` property name (such as `decision1`), not its display name: a display name reads null. Studio Web cannot read a rule's output contract, so read `vars.<id>_businessRuleResponse.<decisionKey>.<column>` downstream, the whole result the builder already maps; ask the user for the decision's output name when a later node needs one column, and whether the rule is decision-keyed when that is not known.
<!--skill-flavor:business-rule-key:end-->

<!--skill-flavor:business-rule-update-merge:start-->
  Write the variable row on the decompiled `.activity(id, 'Orchestrator.BusinessRules', { typeVersion: 'v3', context, outputRows })` in `.flow-sdk/<Name>.bpmn.ts` from step 1 of the [Validation loop](../SKILL.md#validation-loop). `.businessRule()` has no `outputRows` option, and `.activity()` does not read `process` or `folder`. Do not pass `outputRows` to `.businessRule()`, do not leave `updates` on the file you merge, do not rerun step 1's decompile, and do not compile into the target `.bpmn`.
  1. A rule already in the file decompiles to `.activity()` with `typeVersion: 'v3'` and `name` / `folderPath` context bindings. Keep that context and those `.bindings()`. For a rule added in this edit, or a node that is still `.businessRule(...)`, run `mkdir -p <Draft>/scratch` and write the scratch `.businessRule(...)` in `<Draft>/scratch/<Name>.bpmn.ts`. Keep existing `outputs` whose variable is not `<var>`. Do not leave `<var>` in `outputs` and also put it in `updates`. Put `<var>`, and any existing `updates` for a different variable, in `updates`. If `<var>` was an `outputs` entry, such as `outputs: { tier: '=result.eligibility.tier' }`, drop it from `outputs`. Rewrite a result expression that moves onto a custom row from `=result.<path>` to `=js:vars.<id>_businessRuleResponse.<path>`. Compile it to `<Draft>/scratch/<Name>.bpmn`, then `decompile <Draft>/scratch/<Name>.bpmn -o <Draft>/scratch/<Name>.out.bpmn.ts --style nested`. Always pass `-o`: without it `decompile` overwrites `.flow-sdk/<Name>.bpmn.ts`, and `merge` then deletes the user's other nodes. The scratch call comes back as `.activity(...)`. Replace the node's `.businessRule(...)` call with that `.activity(...)` call, and copy the scratch `.bindings()` and `.vars()` entries this file does not declare. That copy is not step 1 and does not touch `.flow-sdk/original` or the baseline. If the node is already `.activity(...)`, keep the call and edit its `outputRows` in place. On the `.activity(...)` call, each `updateRows` row replaces the `outputRows` row with the same `var`, or is appended after `output` and `Error` when no row has that `var`. Each variable has exactly one row. The `<var>` row is `{ name: '<var>', type: '<var type>', var: '<var>', source: '=js:vars.<id>_businessRuleResponse.<decisionKey>.<column>', custom: true }`. Unrelated output rows stay, even one that warns `UNMARKED_VARIABLE_UPDATE`. The `output` and `Error` rows stay. Delete `updateRows`. `outputRows` replaces the builder's rows, so keep the `output` row (`source: '=result'`, `var: '<id>_businessRuleResponse'`) and the `Error` row.
  2. Run validation-loop steps 2–4.
<!--skill-flavor:business-rule-update-merge:end-->

<!--skill-flavor:in-solution-debug:start-->
  Debug runs the open solution, so it starts the child project; before reporting that the pair
  works, read the child's returned values from the parent run (`debug-instances variables-all`).
<!--skill-flavor:in-solution-debug:end-->

<!--skill-flavor:sdk-job-outputs:start-->
  Map a job result field with `outputs` (`outputs: { summary: '=result.summary' }`). A custom `updates` or `updateRows` row on `.startProcess()`, `.startAgent()`, and `.executeApiWorkflow()` needs `@uipath/maestro-builder-sdk` 6.129.2 or later. Studio Web ships its own SDK: an older one writes a second `BPMN.Variables` mapping that `validate` refuses on a service task (`BPMN.Variables cannot be attached to bpmn:serviceTask`), so write the variable as `bpmn.variables.process-var-updates` says for an older SDK. Read that row as `=js:vars.<id>_processResponse.<field>`, not `=result.<id>_processResponse.<field>`: that id is the job's own output variable, not a field of `result`.
<!--skill-flavor:sdk-job-outputs:end-->

<!--skill-flavor:sdk-check-baseline:start-->
  Needs `@uipath/maestro-builder-sdk` 6.98.0 or later. Studio Web ships its own SDK and `uip`: when `check` refuses `--baseline` (a ConfigError naming `--baseline on bpmn check`, or `unknown option '--baseline'`), this Studio Web build does not have it yet. Run `check --source` without `--baseline` and fix only the errors on elements you changed. For a probable SDK defect, stop and tell the user, as above.
<!--skill-flavor:sdk-check-baseline:end-->
