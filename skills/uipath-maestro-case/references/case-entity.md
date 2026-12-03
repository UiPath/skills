# Case entity

Read and write the case's own Data Fabric entity from a case plan: the table
variables, `vars.<table>.<Field>` reads, and `.entityWrite`. Read it when the
request touches the case entity, its tables, or a gate on one of its fields.

<!-- RULE:case.entity.what -->
- A case entity is a Data Fabric composite entity owned by one case: a primary
  Case table plus `CaseComment`, `CaseDocument` and custom tables. Reads and
  writes are always scoped to the running case. It is not the Data Fabric
  entity picked on an event or connector activity ([Triggers and live
  payloads](case-runtime.md#triggers-and-live-payloads), the bullet on a Data
  Fabric entity there). The entity must already be enabled on the case in the
  Case Designer (Studio Web, case properties, "Case entity", marked Preview):
  the SDK cannot create or declare one yet. Before
  any read or write, look for `entityTables` in the decompiled source's
  `preserveCaseJson(...)` payload. If it is absent the case has no entity: a
  write reports `ENTITY_NOT_ENABLED`, and a read reports only the generic
  `EXPR_UNDECLARED_REF`. Treat both as "no case entity": tell the user to
  enable it in the Designer, then pull and decompile the case.

<!-- RULE:case.entity.tables -->
- The entity's own rows (two bindings and one table variable per table) travel
  in that payload. Never edit or delete them, and never hand-edit an entity row
  in it: the SDK refuses any row that is not in the form the Designer writes, at
  decompile or at compile. If decompile refuses a case entity table, tell the
  user to open and save the case in the Case Designer, then pull it again; a
  plan saved before the Designer's projection fix is refused the same way. The
  table names you use are the table variable ids, for example `IntakeCase`
  (primary) and `IntakeCaseComment`. Find them in the payload's `entityTables`,
  or in the plan's `variables.inputOutputs` rows with `type: "reference"`; a
  row's `body` schema lists the table's fields. The comment table is the one
  whose variable has `reference.entityType: "CaseComment"`.

<!-- RULE:case.entity.reads -->
- Read a field with `vars.<table>.<Field>` in any expression, a string that
  starts with `=`. A member table is rows: read it off a row subscript,
  `vars.<table>[0].<Field>`. A real column read straight off the table, without
  the subscript, is the `check` error `ENTITY_READ_ROWS_NEED_SUBSCRIPT` (an
  unknown name read that way is not reported). `check` never treats `.length`,
  an array member such as `.map(`, or any segment followed by `(` as a field.
  Compile rewrites the read to the stored Data Fabric expression; never write
  the `datafabric[...]` form by hand. A read without the leading `=`, or inside
  a script body, is not rewritten. A read inside a `=jsonString:` value,
  including a value in `.entityWrite` fields, is refused.

  ```ts
  .task('Notify', t => t.process('Notify', { folder: 'Shared' })
    .inputs({ note: '=vars.IntakeCaseComment[0].Comment' }))
  ```

<!-- RULE:case.entity.gate -->
- To gate a stage on a field, put the read as an `expression` on the rule the
  stage's entry already has, rather than adding `when()` beside it: on a stage
  entry `when()` resolves to a `case-entered` rule, so beside a later stage's
  existing rule it becomes a second rule in the same AND group and the gate may
  never fire. Use `when()` only where it is the stage's sole rule.

  ```ts
  .stage('Review', s => s
    .entryWhen(rule('selected-stage-completed', { stage: 'Intake', expression: '=vars.IntakeCase.Status == "Docs collected"' })))
  ```

  The platform validator (and the Designer's Health analyzer) reports the
  warning `ASSIGNMENT_NOT_ALLOWED` ("Did you mean ==?") on a rule that holds a
  lowered entity read, because the stored Data Fabric expression contains
  `"operator":"="`. It is expected and only a warning: do not try to fix it.

<!-- RULE:case.entity.writes -->
- Supported writes, and only these: `.entityWrite(table, 'create', fields)` on
  the case comment table, and `.entityWrite(table, 'update', fields)` on the
  primary Case table, both on a **script** task. A create on the document table
  or a custom table, or any other action or task kind, is refused. Compile
  fills the reserved fields: on create the table's primary key and `CaseId`, on
  update `CaseId`; setting the primary key or `CaseId` is refused on both
  actions. Field names must be fields of the table. A value is a literal or an
  `=` expression. A whole `taskOutput('Stage', 'Task', 'output')` value is
  stored as a variable reference (`=js:vars.<id>`).

  ```ts
  .task('Collect', t => t.script('return 1;')
    .entityWrite('IntakeCaseComment', 'create', { Comment: 'Docs collected' }))
  .task('Close', t => t.script('return 1;')
    .entityWrite('IntakeCase', 'update', { Status: taskOutput('Review', 'Collect Docs', 'docsResult') }))
  ```

<!-- RULE:case.entity.runtime -->
- On the alpha environment on 2026-12-03 an update on the primary table ran
  green, and a create on the comment table failed at run time with a Data
  Fabric uniqueness violation, in Designer-made solutions too. The SDK says the
  likely cause, from reading the engine source and not confirmed in logs, is
  that the engine ignores the table suffix on the target, so the insert reaches
  the primary Case table. `check` reports it as the warning
  `ENTITY_WRITE_MEMBER_CREATE_RUNTIME`, also for a create row the plan already
  has. Pass its advice on to the user: verify on the tenant that the comment
  row is created before relying on it. Do not work around the warning.

<!-- RULE:case.entity.codes -->
- Codes and their fixes:

  | Code | Where | Fix |
  |---|---|---|
  | `ENTITY_NOT_ENABLED` | check, error | The case has no entity: enable it in the Designer, then decompile |
  | `ENTITY_TABLE_UNKNOWN` | check, error | Use a table id the message lists |
  | `ENTITY_FIELD_UNKNOWN` | check, error | A write field, or a read off the primary table or off a row subscript of a rows table, names no field of the table: use one the message lists |
  | `ENTITY_READ_ROWS_NEED_SUBSCRIPT` | check, error | A column is read off a rows table: read a row first, `vars.<table>[0].<Field>` |
  | `ENTITY_WRITE_UNSUPPORTED` | check, error | Only create on the case comment table and update on the primary table, on a script task |
  | `ENTITY_WRITE_RESERVED_FIELD` | check, error | Remove the primary key or `CaseId` from `fields` (create and update) |
  | `ENTITY_WRITE_REQUIRED_FIELD` | check, error | A create omits a required field: add the fields listed |
  | `ENTITY_WRITE_NO_FIELDS` | check, error | Set at least one field (an empty create also reports `ENTITY_WRITE_REQUIRED_FIELD`) |
  | `ENTITY_WRITE_MEMBER_CREATE_RUNTIME` | check, warning | The runtime issue above: tell the user |
  | `ENTITY_TABLE_NAME_COLLISION` | check, error | Rename the case variable that shares a table id (compared without case) |
  | `ENTITY_READ_NOT_EXPRESSION` | check, error | A rule `expression`, `skipWhen` or SLA `when` reads a table without a leading `=`: add `=js:`. Wait-for-connector filters never raise it |
  | `ENTITY_READ_IN_ENCODED_CONFIG` | check, error | A `=jsonString:` value, or an `.entityWrite` field, reads a table: read the field into an ordinary variable or task input first |
  | `CASE_ENTITY_BINDING_MISSING` | compile | The table's entity or folder binding is gone: keep the bindings in the payload |
  | `CASE_ENTITY_READ_IN_ENCODED_CONFIG` | compile | A read inside a `=jsonString:` value, a typed connector or wait configuration, or an `.entityWrite` field: as above |
  | `CASE_ENTITY_WRITE_UNSUPPORTED` | compile | As `ENTITY_WRITE_UNSUPPORTED`; also when the table's binding ids are not plain identifiers: keep the payload as the Designer saved it |
  | `CASE_ENTITY_WRITE_UNKNOWN_TABLE` | compile | As `ENTITY_TABLE_UNKNOWN` |
  | `CASE_ENTITY_WRITE_UNKNOWN_FIELD` | compile | As `ENTITY_FIELD_UNKNOWN`; a value must also be a string, finite number or boolean |
  | `CASE_ENTITY_WRITE_RESERVED_FIELD` | compile | As `ENTITY_WRITE_RESERVED_FIELD` |
  | `CASE_ENTITY_WRITE_NO_FIELDS` | compile | An empty create or update: set at least one field |
  | `PRESERVATION_COLLISION` | compile | An entity table row is not the one the Designer writes: open and save the case in the Designer, pull again |
  | `PRESERVATION_FIELD_COLLISION` | compile | A variable id equals a table id, even differing only by letter case: rename the variable |

<!-- RULE:case.entity.cli -->
- Reads and writes need an SDK and a `uip` that both know them: SDK
  TODO(MST-18413) or later and `uip` TODO(MST-18413) or later. An older SDK
  does not carry the entity through a decompile and recompile.
<!--skill-flavor:case-entity-upgrade:start-->
  Upgrade the one that is behind (the SDK with `npm install -g
  @uipath/maestro-builder-sdk@latest`), then compile.
<!--skill-flavor:case-entity-upgrade:end-->
