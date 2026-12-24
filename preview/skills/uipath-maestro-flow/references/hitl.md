# Human-in-the-Loop

*Exact signatures, fields, and defaults: `hitl()`.*

Pause a Flow for a person with the default inline form, quick-form node, or deployed Action App.

Signature: `hitl({ variant?: 'quick-form' | 'action-app', app?, title?, priority?, labels?, recipient?, fields?, outcomes })`.
The default node is `uipath.human-in-the-loop` at 1.7; `'quick-form'` is its own node type.
`outcomePorts`, `legacyCompleted`, `exposeError` and `handleCustomization` still exist as options, but they have no effect at the default version: `check` warns (`HITL_OUTCOME_PORTS_NO_EFFECT`, `HITL_LEGACY_COMPLETED_OPTION_NO_EFFECT`, `HITL_EXPOSE_ERROR_NO_EFFECT`, `HITL_HANDLE_CUSTOMIZATION_NO_EFFECT`) and the option is not written, so leave them out.

```ts
.var('status', types.string)
.stepSwitch('review', hitl({ title: 'Review invoice',
  fields: [{ id: 'comment', type: 'text', direction: 'output' }],
  outcomes: ['Approve', 'Reject'] }), [
  { value: 'Approve', body: (b) => b.step('pay', script({ … }), { updates: { status: lit('approved') } }) },
  { value: 'Reject', body: (b) => b.step('notify', script({ … }), { updates: { status: lit('rejected') } }) },
])
.return({ status: v('status') })
```

Each outcome exits as its own port, `outcome-<slug>` (lowercase; non-alphanumerics become `-`), on the default node and on quick-form; a task with outcomes never emits `completed`.
`.stepSwitch` provides one arm per outcome; its arms behave like `.switch()` arms: terminal `.return()` arms end, others CONVERGE, so later steps fan in.
That is what makes the single `.return()` above correct, and what a flow VARIABLE is for: each arm assigns it with `{ updates }` and the one return reads it.
Wire every outcome.
A plain `.step()` after the task continues EVERY outcome: each `outcome-<slug>` port gets an edge to that step, so use it only when every outcome leads to the same place and nothing needs to read `Action`.
An outcome with no edge stops the run when picked.
`check` warns of a path that stops (`PATH_STOPS`, naming the exit, for example `outcome-reject`) and of an outcome nothing routes (`HITL_OUTCOME_UNROUTED`); a missing `.stepSwitch` arm shows as `PATH_STOPS`, so give every outcome an arm.

## At a glance

Use `.stepSwitch` for per-outcome routing.
Use `.stepToList('outcome-<slug>', …)` to route one outcome by its port: write it directly after the task's `.step()`, before the next `.step()` (after another step, the edge leaves that step and `check` refuses it as `HANDLE_NOT_IN_CURRENT_MANIFEST`); the outcomes it does not name continue to the next `.step()`.
An edge from `completed` on a task that declares outcomes is refused (`HITL_COMPLETED_PORT_GONE`): the designer draws one port per outcome and remaps `completed` to the first, losing the others.
A decompiled outcome may be `{ name: 'Reject', id: 'outcome-1778015958049' }`; preserve it, route its port as `outcome-outcome-1778015958049` with `.stepToList`, and use the name for `.stepSwitch`.
New outcomes need no `id`.
`check` refuses an edge from an outcome port the task does not declare (`HITL_OUTCOME_PORT_UNKNOWN`).

In `.parallel()`, only one outcome of a task fires, so a join after the task would wait for the other arms' outcomes forever.
This build's `check` does not report it: end an arm on a step after the task, not on the task, and put `.return()` after `.parallel()`.

## Delivery, fields, and routing

- `recipient` is `{ channels?, assignee: { type, value? }, connections? }`. Channels: `'Slack' | 'teams' | 'Email' | 'ActionCenter'`; assignee types: `user`, `group`, `staticEmail`, `staticGroupName`, `workload`, `roundRobin`, `custom`. Omit it for default channels: Email + Action Center on default and `'quick-form'`; Action Center only on `'action-app'`. Omitted recipients and assignees without `value` create an unassigned task. `user` and `staticEmail` require `value`; this build's `check` does not warn when it is missing, so write it yourself.
- `labels` is one comma-separated string shown in Action Center.
- Field `direction` is `'input'` (shown), `'output'` (asked), or `'inOut'` (pre-filled/editable; provide `value`). The reviewed value returns at its field id. An asked field writes to Flow variable `variable` (name only, no `vars.` prefix), defaulting to its field id; read it with `v('<variable>')`, or bind a shown field with `value: v('<variable>')`. Studio Web names it `<Step>_<field>`; `variable: 'P_comments'` writes `vars.P_comments`. Preserve decompiled names or downstream reads fail `EXPR_UNDECLARED_REF`. `check` reports `HITL_FIELD_VARIABLE` for `variable` on a field that is not `direction: 'output'`; a `vars.` prefix or a dotted path is not caught, so keep to the name. The answer is also always `out('<step>', '<id>')`.
- Field `type` is one of 11 quick-form types: `'string'`, `'number'`, `'integer'`, `'float'`, `'double'`, `'boolean'`, `'date'`, `'datetime'`, `'file'`, `'object'`, `'array'`. `'text'` and `'date-time'` are accepted as older spellings of `'string'` / `'datetime'`; leave them as they are in existing source (an unknown type is `HITL_FIELD_TYPE_UNKNOWN`).
- Picker types are `'singleSelect'` and `'enum'` (single-choice dropdown, `string` answer) or `'multiSelect'` (multi-select, `array` answer), with `options: [{ id, value, label }]` and all three keys required. Never replace them with `'string'` or `'array'`; preserve spellings and options in decompiled forms.
- A field also takes the platform's settings keys, with the platform's names and shapes: `controlType` (`'text'`, `'textarea'`, `'numberInput'`, `'datePicker'`, `'dateAndTimePicker'`, `'checkbox'`, `'dropdown'`, `'radioGroup'`, `'multiSelect'`, `'checkboxGroup'`, `'fileUpload'`), `defaultValue` (string or multi-select list), `colSpan` (1 to 12), `rules` (`{ id, conditions: [{ when, is?, ... }], operator?, effects }`), `requiredMessage`, and `description`. Preserve `type: 'string', controlType: 'dropdown'` and its `options`; removing `controlType` makes a text box. This build's `check` does not validate the values of these keys, so keep `colSpan` on the 1 to 12 grid yourself.

  A row key the SDK has no option for comes back in the field's `extra`, for instance `extra: { variable: 'vars.order.note' }`. Compile writes it back as it was, so you can edit the node; keep `extra` as decompile printed it. To change a key that rides in `extra`, change it in `extra`: setting the typed option of the same name next to it is refused (`HITL_FIELD_EXTRA_CONFLICT`). Never add `extra` to a field you write: use the typed keys above.
- A quick form or base task whose `inputs.schema` has no `schemaId` is refused at run time with "Invalid input for the HITL task"; `check` reports it (`HITL_SCHEMA_ID_MISSING`).

`variant: 'document-validation'` is not usable in this preview: in my probes `check` and `compile` refused the step for every spelling of `document`.
Report the gap instead of working round it, and use a quick form to let a person confirm extracted values.

## Action App inputs and answers

For `variant: 'action-app'`, name the deployed app as `app: { name, key, folderPath, inputs }`; the node leaves on `completed`, so route downstream with `out('<step>', 'Action')`.
Outcomes live in the app: an approve/reject task whose outcomes all lead to one place compiles and validates, and the mistake surfaces only at runtime.
`app.actionSchema` takes the app's schema, using either spelling unchanged:

- Coded action app `action-schema.json`: each `inputs`, `outputs`, `inOuts`, and `outcomes` section is `{ type: 'object', properties: { <name>: { type, required? } } }`.
- Platform action schema from solution resource `spec.actionSchema` (`resources/solution_folder/app/codedAction/<App>.json`): each section is an array of `{ name, type: 'System.String', required, isList }`. It is a JSON string; parse it and pass the object (an invalid one is `HITL_APP_SCHEMA_INVALID`).

If neither file exists, ask the user for the schema; never write one by hand.
This build's `check` does not compare `app.inputs` or a read of an answer field with the schema, so the names are yours to match: copy them from the app's schema, and bind every required input.
Decompile prints `app.actionSchema` when it compiles exactly to the node's `inputSchema`; otherwise it prints the node schema as `app.inputSchema`.
Preserve that form and provide `actionSchema` or `inputSchema`, not both.

## Variant judgment

Use the scenario's explicit variant.
Default and quick-form own fields in the Flow; action-app delegates to a deployed app.
For app tasks, resolve key, name, folder, and argument names from the same tenant resource and pass its schema as `app.actionSchema`.

A coded Action App in the SAME solution (`app: { location: 'in-solution' }`) is not built in this preview: `check` answers that "an app that is a project of the solution is not written yet".
Deploy the app first and name it by its folder, or tell the user.

## Live debug of a flow with a human task

<!--skill-flavor:hitl-live-debug:start-->
Debug suspends at the task until a person completes it; a long `--timeout` only waits.

1. `uip maestro flow debug <project-dir> --timeout 90 --output json` ends in `Result: Failure`, `ErrorCode: timeout` while suspended. Expected: proceed. The id is `Data.instanceId` (also in `Message`).
2. `uip maestro flow debug-instance status <instanceId> --output json`: the HITL element's `ExternalLink` ends in the task id; `FolderKey` is the folder.
3. `uip tasks complete <task-id> --type QuickFormTask --folder-key <FolderKey> --action <outcome> --data '<output fields as JSON>'` (`AppTask` for an action app).
4. Poll `debug-instance status` until `Completed`, then read `debug-instance variables <instanceId>`.

Never hunt the task with `uip tasks list`: it is empty or shows other runs' tasks.
<!--skill-flavor:hitl-live-debug:end-->

## Evidence boundary

Offline execution scripts the selected action and output fields; it proves wiring and downstream routing, not that a real task appeared or a person participated.
Live evidence should preserve the Action Center task identity, human-selected outcome, supplied answers, and resumed path.
