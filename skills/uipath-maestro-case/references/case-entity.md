# Case entity

Read and write the case's own Data Fabric entity from a case plan: the table
variables, `vars.<table>.<Field>` reads, and `.entityWrite`. Read it when the
request touches the case entity (users also say the case record, case data or
case fields), its tables, the case status or case comments, or a gate on one
of its fields.

<!-- RULE:case.entity.cli -->
- Check the versions first. Reads and writes need an SDK and a `uip` that both
  know the case entity: SDK TODO(MST-18413) or later and `uip` TODO(MST-18413)
  or later. An SDK without it refuses a case that has an entity at `decompile`,
  with `stage node "<id>" has unsupported field "domAttributes"` or
  `variable "<table>" has unsupported field "reference"`. A `uip` without it
  reports `CASE_MGMT_VARIABLE_TYPE_UNKNOWN` (`has type "reference"`) on every
  table variable at `validate`, on the plan as the Designer saved it. Neither
  is a fault of the case: do not ask the user to save it again.
<!--skill-flavor:case-entity-upgrade:start-->
  Upgrade the one that is behind (the SDK with `npm install -g
  @uipath/maestro-builder-sdk@latest`), then decompile again. If the refusal
  or the `validate` error is still there after the upgrade, no SDK or `uip` on
  this machine supports the case entity yet: stop and tell the user. Do not
  author a read or a write, and never write a case variable or a hand-written
  output row in its place. Never remove an entity binding, table variable or
  write row the plan already has to pass.
<!--skill-flavor:case-entity-upgrade:end-->

<!-- RULE:case.entity.what -->
- A case entity is a Data Fabric composite entity owned by one case: a primary
  Case table plus `CaseComment`, `CaseDocument` and custom tables. Reads and
  writes are always scoped to the running case. It is not the Data Fabric
  entity picked on an event or connector activity ([Triggers and live
  payloads](case-runtime.md#triggers-and-live-payloads), the bullet on a Data
  Fabric entity there). The entity must already be enabled on the case in the
  Case Designer (Studio Web, case properties, "Case entity", marked Preview):
  the SDK cannot create or declare one yet. Before any read or write, look for
  `entityTables` in the decompiled source's `preserveCaseJson(...)` payload.

<!-- RULE:case.entity.absent -->
- If `entityTables` is absent, the case has no case entity: `check` reports a
  write as `ENTITY_NOT_ENABLED` and a read only as the generic
  `EXPR_UNDECLARED_REF`. Stop and tell the user to enable the case entity in
  the Case Designer, save the case, and give you the saved copy; decompile
  that copy before going on. Author nothing in its place: no case variable,
  hand-written output row, binding or `datafabric[...]` expression as a
  stand-in. If `entityTables` is present, `EXPR_UNDECLARED_REF` on a
  `vars.<name>` read means `<name>` is not a table id (a typo): use an id the
  payload lists.

<!-- RULE:case.entity.tables -->
- The entity's own rows (two bindings and one table variable per table) travel
  in that payload. Never edit or delete them, and never hand-edit an entity row
  in it: the SDK refuses any row that is not in the form the Designer writes, at
  decompile or at compile. If an SDK that knows the case entity (the versions
  above) refuses a table at decompile (`so it cannot be preserved as a case
  entity table`), tell the user to open and save the case in the Case Designer
  and give you the saved copy; a plan saved before the Designer's projection
  fix is refused the same way. The table names you use are the table variable
  ids, for example `ClaimCase` (primary) and `ClaimCaseComment`. Find them in
  the payload's `entityTables`, or in the plan's `variables.inputOutputs` rows
  with `type: "reference"`; a row's `body` schema lists the table's fields. The
  comment table is the one whose variable has
  `reference.entityType: "CaseComment"`.

<!-- RULE:case.entity.reads -->
- Read a field with `vars.<table>.<Field>` in any expression, a string that
  starts with `=`. A member table is rows: read it off a row subscript,
  `vars.<table>[0].<Field>`. A real column read straight off the table, without
  the subscript, is the `check` error `ENTITY_READ_ROWS_NEED_SUBSCRIPT` (an
  unknown name read that way is not reported). A segment followed by `(` is
  never a field. On a rows table without a subscript, `.length` and an array
  member such as `.map(` are not fields either; on the primary table, or after
  a row subscript, they are, so `vars.<primary table>.length` reports
  `ENTITY_FIELD_UNKNOWN`. Compile rewrites the read to the stored Data Fabric
  expression; never write the `datafabric[...]` form by hand. A read without
  the leading `=` is not rewritten. A read inside a `=jsonString:` value is
  refused.

  ```ts
  .task('Notify', t => t.process('Notify', { folder: 'Shared' })
    .inputs({ note: '=vars.ClaimCaseComment[0].Comment' }))
  ```

<!-- RULE:case.entity.script -->
- Never read a table in a script body: `vars.<table>` there is left as
  written, and neither `check` nor compile reports it. Read the field where
  compile rewrites it: a rule `expression`, `skipWhen`, an SLA `when`, an
  `.entityWrite` field value, or an input of a task that takes inputs (above).
  A script task's inputs are fixed (`vars` and `metadata`), so no input carries
  a field into a script.

<!-- RULE:case.entity.gate -->
- To gate a stage on a field, put the read as an `expression` on the rule the
  stage's entry already has, rather than adding `when()` beside it: on a stage
  entry `when()` resolves to a `case-entered` rule, so beside a later stage's
  existing rule it becomes a second rule in the same AND group and the gate may
  never fire. Use `when()` only where it is the stage's sole rule. A second
  `.entryWhen()` call is an OR alternative, so the first still lets the stage
  in ungated: put the expression on the existing rule, in the existing call.

  ```ts
  .stage('Assessment', s => s
    .entryWhen(rule('selected-stage-completed', { stage: 'Triage', expression: '=vars.ClaimCase.Priority == "High"' })))
  ```

  The platform validator (and the Designer's Health analyzer) reports the
  warning `ASSIGNMENT_NOT_ALLOWED` ("Did you mean ==?") on a rule that holds a
  lowered entity read, because the stored Data Fabric expression contains
  `"operator":"="`. It is expected and only a warning: do not try to fix it.

<!-- RULE:case.entity.writes -->
- Supported writes, and only these: `.entityWrite(table, 'create', fields)` on
  the case comment table, and `.entityWrite(table, 'update', fields)` on the
  primary Case table, both on a **script** task. A create on the document table
  or a custom table, or any other action or task kind, is refused
  (`ENTITY_WRITE_UNSUPPORTED`): stop and tell the user that this write is not
  supported yet. Author nothing in its place: no supported write on another
  table, and no case variable or hand-written output row as a stand-in. Compile
  fills the reserved fields: on create the table's primary key and `CaseId`, on
  update `CaseId`; setting the primary key or `CaseId` is refused on both
  actions. Field names must be fields of the table. A value is a literal or an
  `=` expression, which may read a table (`'=vars.ClaimCase.Priority'`); only
  a read inside a `=jsonString:` value is refused. A whole
  `taskOutput('Stage', 'Task', 'output')` value is stored as a variable
  reference (`=js:vars.<id>`). Several writes on one task are stored in the
  order of the `.entityWrite()` calls.

  ```ts
  .task('Log', t => t.script('return 1;')
    .entityWrite('ClaimCaseComment', 'create', { Comment: 'Escalated' }))
  .task('Close', t => t.script('return 1;')
    .entityWrite('ClaimCase', 'update', { Priority: taskOutput('Triage', 'Assess Claim', 'assessment') }))
  ```

<!-- RULE:case.entity.runtime -->
<!-- TODO(MST-18413): revisit this bullet and ENTITY_WRITE_MEMBER_CREATE_RUNTIME once the engine honours the table suffix (observed 2026-12-03). -->
- On the alpha environment on 2026-12-03 an update on the primary table ran
  green, and a create on the comment table failed at run time with a Data
  Fabric uniqueness violation, in Designer-made solutions too. The likely
  cause, from reading the engine source and not confirmed in logs, is that the
  engine ignores the table suffix on the target, so the insert reaches the
  primary Case table. `check` reports it as the warning
  `ENTITY_WRITE_MEMBER_CREATE_RUNTIME`, also for a create row the plan already
  has. Author the create as asked and relay the warning to the user: verify on
  the tenant that the comment row is created before relying on it. Do not work
  around the warning, drop the create, or write something else in its place.

<!-- RULE:case.entity.codes -->
- Codes and their fixes. `check` prints the compile refusals (`CASE_ENTITY_*`,
  `PRESERVATION_*`) too, as errors:

  | Code | Where | Fix |
  |---|---|---|
  | `ENTITY_NOT_ENABLED` | check, error | The case has no entity: stop and tell the user to enable it in the Designer (above) |
  | `ENTITY_TABLE_UNKNOWN` | check, error | Use a table id the message lists |
  | `ENTITY_FIELD_UNKNOWN` | check, error | A write field, or a read off the primary table or off a row subscript of a rows table, names no field of the table: use one the message lists. Also a row subscript on the primary table, which holds one record: drop the subscript |
  | `ENTITY_READ_ROWS_NEED_SUBSCRIPT` | check, error | A column is read off a rows table: read a row first, `vars.<table>[0].<Field>` |
  | `ENTITY_WRITE_UNSUPPORTED` | check, error | Only create on the case comment table and update on the primary table, on a script task: stop and tell the user (above) |
  | `ENTITY_WRITE_RESERVED_FIELD` | check, error | Remove the primary key or `CaseId` from `fields` (create and update) |
  | `ENTITY_WRITE_REQUIRED_FIELD` | check, error | A create omits a required field: add the fields listed |
  | `ENTITY_WRITE_NO_FIELDS` | check, error | Set at least one field (an empty create also reports `ENTITY_WRITE_REQUIRED_FIELD`) |
  | `ENTITY_WRITE_MEMBER_CREATE_RUNTIME` | check, warning | The runtime issue above: keep the create and tell the user |
  | `ENTITY_TABLE_NAME_COLLISION` | check, error | Rename the case variable that shares a table id (compared without case) |
  | `ENTITY_READ_NOT_EXPRESSION` | check, error | A rule `expression`, `skipWhen` or SLA `when` reads a table without a leading `=`: add `=js:`. Wait-for-connector filters never raise it |
  | `ENTITY_READ_IN_ENCODED_CONFIG` | check, error | A `=jsonString:` value, in an `.entityWrite` field or carried by the plan, reads a table: read the field into an ordinary variable or task input first |
  | `CASE_ENTITY_BINDING_MISSING` | compile, check | The table's entity or folder binding is gone: keep the bindings in the payload |
  | `CASE_ENTITY_READ_IN_ENCODED_CONFIG` | compile, check | A read inside a `=jsonString:` value: a typed connector or wait configuration, or an `.entityWrite` field value of that form: as above |
  | `CASE_ENTITY_WRITE_UNSUPPORTED` | compile, check | As `ENTITY_WRITE_UNSUPPORTED`; also a value that is not a string, finite number or boolean (`check`: `ENTITY_WRITE_UNSUPPORTED`), and a table whose schema cannot carry the write (no primary key, no `CaseId` foreign key, binding ids that are not plain identifiers): keep the payload as the Designer saved it |
  | `CASE_ENTITY_WRITE_UNKNOWN_TABLE` | compile, check | As `ENTITY_TABLE_UNKNOWN`. On a case with no entity compile raises it for every write (`the plan carries no case entity`) and there is no id to pick: treat it as `ENTITY_NOT_ENABLED` |
  | `CASE_ENTITY_WRITE_UNKNOWN_FIELD` | compile, check | As `ENTITY_FIELD_UNKNOWN` |
  | `CASE_ENTITY_WRITE_RESERVED_FIELD` | compile, check | As `ENTITY_WRITE_RESERVED_FIELD` |
  | `CASE_ENTITY_WRITE_NO_FIELDS` | compile, check | An empty create or update: set at least one field |
  | `PRESERVATION_COLLISION` | compile, check | An entity table row is not the one the Designer writes: tell the user to open and save the case in the Designer and give you the saved copy |
  | `PRESERVATION_FIELD_COLLISION` | compile, check | A variable id, a task output id or a trigger output equals a table id, even differing only by letter case: rename the variable or output |
