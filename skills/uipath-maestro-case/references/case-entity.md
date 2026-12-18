# Case entity

The case's own Data Fabric entity in a case plan: table variables,
`vars.<table>.<Field>` reads, `.entityWrite`, custom fields and tables. Read it
when the request touches the case entity (also: case record, case data, case
fields), its tables, the case status or case comments, or a gate on one of its
fields.

<!-- RULE:case.entity.stop -->
- **Stop rule.** Where a rule says *stop*: tell the user what cannot be done
  and why, and author nothing in its place: no case variable, hand-written
  output row, binding, `datafabric[...]` expression or other entity write.
  Never edit or remove an entity binding, table variable or write row the plan
  already has.

<!-- RULE:case.entity.cli -->
- Check the versions first: SDK 6.130.0+, `uip` 1.209.0+. An
  older SDK refuses a case that has an entity at `decompile`, with
  `stage node "<id>" has unsupported field "domAttributes"` or
  `variable "<table>" has unsupported field "reference"`. An older `uip`
  reports `CASE_MGMT_VARIABLE_TYPE_UNKNOWN` (`has type "reference"`) on every
  table variable at `validate`, and with `--strict` also
  `STRICT_BINDINGS_UNREFERENCED` on the entity's binding pair, on the plan as
  the Designer saved it. Neither is a fault of the case: do not ask the user
  to save it again, and never delete the bindings.
<!--skill-flavor:case-entity-upgrade:start-->
  Upgrade the one that is behind, then decompile again. The SDK: find the copy
  `uip` resolves and upgrade that copy, as the **Version** bullet under
  [Triggers and live payloads](case-runtime.md#triggers-and-live-payloads)
  does, against the floor above. `uip`: `uip update`. If the refusal or the
  `validate` error is still there after the upgrade: stop.
<!--skill-flavor:case-entity-upgrade:end-->

<!-- RULE:case.entity.what -->
- A case entity is a Data Fabric composite entity owned by one case: a primary
  Case table plus `CaseComment`, `CaseDocument` and custom tables, all scoped
  to the running case. It is not the Data Fabric entity picked on an event or
  connector activity (that bullet under [Triggers and live
  payloads](case-runtime.md#triggers-and-live-payloads)). A case gets one in
  the Case Designer (Studio Web, case properties, "Case entity"), or from
  `.caseEntity()` (create rule below). Before any read or write, look for
  `entityTables` in the decompiled source's `preserveCaseJson(...)` payload,
  or a `.caseEntity(...)` call in the source.

<!-- RULE:case.entity.absent -->
- `entityTables` and `.caseEntity(...)` both absent: the case has no case
  entity. `check` reports a write as `ENTITY_NOT_ENABLED` and a read only as
  the generic `EXPR_UNDECLARED_REF`. Create one only when the user asks for
  a case entity (create rule), with the custom fields and tables the request
  needs (custom fields rule). Otherwise
  stop: tell the user the case has no case entity, and that it is enabled in
  the Case Designer or created from code when they ask for one.
  With `entityTables` present,
  `EXPR_UNDECLARED_REF` on a `vars.<name>` read means `<name>` is not a table
  id: use an id the payload lists.

<!-- RULE:case.entity.create -->
- **Create.** `.caseEntity('<Name>')` on the case builder creates the entity
  the Designer's toggle creates. It needs SDK 6.131.0+ (earlier SDKs
  have no such method). Check the SDK
  `uip` resolves first: below that floor, never call `.caseEntity()`; upgrade
  it as the versions rule above says, against this floor instead of the one
  there. Where that rule says stop, or the method is still missing after the
  upgrade, stop as for an absent entity: the user enables the entity in the
  Case Designer. Call it once, before the stages. `<Name>` starts with a
  letter and holds only letters, digits and `_`.

  ```ts
  casePlan('claims').caseEntity('Claim', { displayName: 'Claim' })
  ```

  It creates the three standard tables, `<Name>Case`,
  `<Name>CaseComment` and `<Name>CaseDocument`, with their standard fields
  only: `<Name>Case` holds only `CaseId`, which is reserved, so an
  `.entityWrite` needs a custom field first: declare the fields the request
  names in the same call (custom fields rule below).
  Reads of the standard fields work at once (`=vars.ClaimCase.CaseId`).

  `case compile` writes the entity's resource file,
  `resources/solution_folder/entity/case/<Name>.json`, into the solution
  that holds the project (the platform creates the entity from it at deploy),
  and prints the path. Once the file exists, compile merges the declaration
  into it, add-only (custom fields rule). Outside a solution
  it warns `CASE_ENTITY_FILE_PENDING` and writes only the plan: compile
  again inside the solution before packing. Never write or edit that file by
  hand. A case decompiled from a plan with a standard entity reads back as
  `.caseEntity('<Name>')`, or with `{ key: '…' }` when the entity's key is
  not the one derived from the case id and name. Keep the call as printed:
  never add a `key` to the bare form, and never drop one that is printed.

<!-- RULE:case.entity.custom -->
- **Custom fields and tables** (the custom fields rule). Declare
  them in `.caseEntity()`, compile, then read them with `vars.` and write them
  with `.entityWrite`. Needs SDK `TODO(MST-20641-sdk)`+; a custom-table
  write also needs `uip` `TODO(MST-20641-uip-schema)`+ (an older `uip` writes
  the row to the Case table at run time, and the write fails). The
  `STRICT_CASE_ENTITY_*` table and field checks need `uip`
  `TODO(MST-20641-uip-strict)`+; an older `uip` does not run them, so a clean
  `--strict` there proves nothing about the tables. Check both first, as the
  versions rule says, against these floors; below them, stop and tell the
  user to upgrade the SDK or `uip` to the floor. Never call the entity
  absent: it may exist.

  Declare a field or table only when the user asks for one, or names data
  the entity lacks (a status, an amount to store). A read or write of a
  field `check` reports unknown (`ENTITY_FIELD_UNKNOWN`) is a wrong name
  first: use a field the message lists before declaring a new one.

  ```ts
  casePlan('claims').caseEntity('Claim', {
    fields: { Case: [{ name: 'ClaimAmount', type: 'decimal' }, { name: 'Region', type: 'text', length: 100 }] },
    tables: { Payment: [{ name: 'Amount', type: 'decimal', required: true }, { name: 'Payee', type: 'text' }] },
  })
  ```

  - `fields` adds fields to a standard table, keyed `Case`, `CaseComment` or
    `CaseDocument`. `tables` adds a custom table: key `Payment` is the table
    `<Name>Payment` (`ClaimPayment`). The SDK adds its link to the case,
    `CaseCaseId`: never declare it.
  - A field: `{ name, type, displayName?, description?, required?, unique?,
    ...type options }`. `displayName` defaults to the name split at capitals.
  - Never `required` on a `fields.Case` field (`CASE_ENTITY_FIELD_INVALID`):
    the runtime creates the case's Case record itself at case start, with no
    value for the field, so every case would fault at start. Leave it
    optional and set it with an `update` write. Custom tables, `CaseComment`
    and `CaseDocument` take `required`. A Case field the Designer marked
    required decompiles without it, with a comment; the file keeps the flag.

    | `type` | Data Fabric type | Options |
    |---|---|---|
    | `text` | NVARCHAR | `length` 1-4000 (default 200) |
    | `multiline` | MULTILINE | `length` 1-10000 (default 10000), or `max: true` (unbounded; at most 10 per table, counting the ones the entity file already has: compile refuses `CASE_ENTITY_FIELD_INVALID` past ten, before writing anything) |
    | `decimal` | DECIMAL | `precision` 0-10 (default 2), `min`, `maxValue` |
    | `integer` | DECIMAL, 0 places | `min`, `maxValue` |
    | `boolean` | BIT | — |
    | `date` | DATE | — |
    | `datetime` | DATETIMEOFFSET | — |

  - Names (Data Fabric's rules): 3 to 64 letters and digits, starting with a
    letter; no `_`. Never `Id`, `CreatedBy`, `CreateTime`, `UpdatedBy`,
    `UpdateTime`, `RecordOwner`, `Version`, nor a standard field of that
    table; unique without letter case. A table key follows the same rule, is
    never `Case`, `CaseComment` or `CaseDocument`, and with `<Name>` before
    it makes at most 64 characters (`ClaimPayment` is 12 characters).
  - Also refused: an option the type does not take (`precision` on `text`),
    `length` together with `max: true`, `min` above `maxValue`, a non-whole
    `min` or `maxValue` on `integer`, and a bound beyond ±9007199254740991.
    A refused declaration is `CASE_ENTITY_FIELD_INVALID` /
    `CASE_ENTITY_TABLE_INVALID`, naming it.
  - Choice sets, file fields, relations to other entities and changes to an
    existing field (type, length, rename, removal) are not authorable: stop
    and tell the user to make them in the Case Designer's entity editor.
  - Compile merges add-only into the entity file: what the file lacks is
    added (`added <Field> to <Member>`, `added table <Member>`), and it
    reports the file `wrote`, `updated` or `kept`. It never drops, retypes or
    reorders what the file has. The file wins: a declared field it has in
    another shape is kept as the file has it, with the warning
    `CASE_ENTITY_FIELD_CONFLICT`; use the file's shape, or another name. The
    plan's tables follow the merged file.
  - An entity the Designer made or changed is safe to edit: decompile prints
    it as `.caseEntity('<Name>', { fields, tables })`, with `key` and
    `bindings` when the Designer minted its own. Keep `key` and `bindings` as
    printed, and add to `fields` and `tables`.
    Removing a printed field or table from the call removes nothing from the
    file. A table decompile cannot type stays file-only, with a comment in
    the source: leave it.
  - After any Designer edit to the case or its entity, decompile the saved
    plan again before changing code: an old source can add back a field or
    table the Designer removed. Read compile's `added` lines: each should be
    one you declared this turn.

<!-- RULE:case.entity.tables -->
- The entity's own rows (two bindings and one table variable per table) travel
  in that payload. The SDK refuses a row that is not in the form the Designer
  writes: at decompile with `so it cannot be preserved as a case entity
  table`, at compile with `PRESERVATION_COLLISION`. Tell the user to open and
  save the case in the Case Designer, then decompile the saved plan again.
  Table names are the table variable ids, for example `ClaimCase` (primary),
  `ClaimCaseComment` and a custom `ClaimPayment`. Find them in
  `entityTables`, in the `.caseEntity()` call (`<Name>` plus a `tables` key),
  or in the plan's `variables.inputOutputs` rows with `type: "reference"`: a
  row's `body` schema lists the table's fields, and its
  `reference.entityType` the kind (`Case` is the primary table, `case` a
  custom table). A field or table declared this turn is in the plan only
  after compile.

<!-- RULE:case.entity.reads -->
- Read a field with `vars.<table>.<Field>` in any expression: a string that
  starts with `=` or `=js:`. Both are accepted and lowered the same way;
  without the prefix the text is a literal. Read a rows table off a row
  subscript (`vars.<table>[0].<Field>`, custom tables too:
  `vars.ClaimPayment[0].Amount`); read the primary table directly. A row
  subscript reads at run time only from SDK `TODO(MST-20641-sdk)`+ (it
  compiles to `.records[n]`); with an older SDK, read the primary table
  only. The
  subscript is a literal number: a computed index, `.length` and `.map` on a
  rows table fail at run time. Compile rewrites the read to the stored Data
  Fabric expression: never write the `datafabric[...]` form by hand. A read
  inside a `=jsonString:` value is refused. Put reads in task inputs and
  conditions only: not in an `.entityWrite` value and not in a task output
  `assign` (plain or `=js:`), where the read is null at run time (observed
  on alpha, 2026-12; neither `check` nor `--strict` reports it); read it into
  a task input first. A read of a field the table
  lacks compiles but reads nothing; only `check` reports it
  (`ENTITY_FIELD_UNKNOWN`), so run `check` before every compile.

  ```ts
  .task('Notify', t => t.process('Notify', { folder: 'Shared' })
    .inputs({ note: '=vars.ClaimCaseComment[0].Comment' }))
  ```

<!-- RULE:case.entity.script -->
- Never read a table in a script body: `vars.<table>` there is left as
  written, and neither `check` nor compile reports it. Compile rewrites a read
  only in a rule `expression`, `skipWhen`, an SLA `when`, an `.entityWrite`
  field value, or an input of a task that takes inputs. A script task takes
  none (only `vars` and `metadata`). At run time a read is evaluated only in
  task inputs and conditions: in an `.entityWrite` value it is written as
  text (writes rule), and in a task output `assign` it is null.

<!-- RULE:case.entity.gate -->
- To gate a stage on a field, put the read as an `expression` on the rule the
  stage's entry already has. Never add `when()` beside that rule: on a stage
  entry it resolves to a `case-entered` rule in the same AND group, and the
  gate may never fire. Use `when()` only where it is the stage's sole rule.
  Never add a second `.entryWhen()` call: it is an OR alternative, so the
  first still lets the stage in ungated.

  ```ts
  .stage('Assessment', s => s
    .entryWhen(rule('selected-stage-completed', { stage: 'Triage', expression: '=vars.ClaimCase.Priority == "High"' })))
  ```

  `validate` (and the Designer's Health analyzer) warns
  `ASSIGNMENT_NOT_ALLOWED` ("Did you mean ==?") on a rule that holds an entity
  read. Expected: do not try to fix it.

<!-- RULE:case.entity.writes -->
- Writes, always on a **script** task:
  - `.entityWrite('<Name>Case', 'update', fields)`: the primary table's row of
    this case, custom fields included. Setting `CaseId` is refused.
  - `.entityWrite('<Name><Table>', 'create', fields)` on a custom table: adds
    a row linked to this case (the SDK sets `CaseCaseId`).
  - A custom table takes `create` only. An `update` on it is refused
    (`ENTITY_WRITE_UNSUPPORTED`) until the SDK takes a row key: without one the
    engine finds more than one row of this case and faults ("Multiple records
    found"), so nothing changes. When the user asks to change a custom-table
    row, stop and tell them to make that write in the Case Designer.
  - Setting `Id` or `CaseCaseId` on a custom table is refused.

  When the task the user names is already a script task, add the write to
  that task; never add a task for it. Compile writes only the fields you set
  and scopes the row to the running case. Field names must be fields of the
  table, declared ones included. A value is a string, finite number or
  boolean, a whole `taskOutput('Stage', 'Task', 'output')` (stored as
  `=js:vars.<id>`), or an `=js:` or `=metadata.` expression. Never a table
  read (`'=vars.ClaimCase.Priority'`): at run time it is written as text
  (observed on alpha, 2026-12; neither `check` nor `--strict` reports it). A
  literal its column cannot hold (text into a `decimal`) warns
  `ENTITY_WRITE_VALUE_TYPE` and is written as given: give the column's type.
  Several writes on one task are stored in call order.

  ```ts
  .task('Close', t => t.script('return 1;')
    .entityWrite('ClaimCase', 'update', { Region: taskOutput('Triage', 'Assess Claim', 'region') })
    .entityWrite('ClaimPayment', 'create', { Amount: 120, Payee: 'Acme' }))
  ```

  Anything else is `ENTITY_WRITE_UNSUPPORTED`. One answer per cause:
  - The write is asked on a task that is not a script task ("when the Approve
    action task completes, set Status"): add a script task after that task in
    the same stage, with the entry `rule('selected-tasks-completed', { tasks:
    ['<that task>'] })`, put the write on it, and tell the user you added it.
  - A value is not a string, finite number or boolean: give one of those.
  - Any other table or action (`upsert` or `delete`, a create on the Case,
    comment or document table, an update of a custom, comment or document
    table): stop. A Designer-saved write row the plan already has (a comment
    create, a custom-table update) decompiles as a carried output: leave it
    untouched.

<!-- RULE:case.entity.codes -->
- Codes: the `check` code, then the compile refusal with the same fix.
  `check` prints the compile refusals too, as errors.

  | Code | Fix |
  |---|---|
  | `ENTITY_NOT_ENABLED` / `CASE_ENTITY_WRITE_UNKNOWN_TABLE` with `the plan carries no case entity` | No case entity: stop, as for absent `entityTables` |
  | `ENTITY_TABLE_UNKNOWN` / `CASE_ENTITY_WRITE_UNKNOWN_TABLE` | Use a table id the message lists |
  | `ENTITY_FIELD_UNKNOWN` / `CASE_ENTITY_WRITE_UNKNOWN_FIELD` | Use a field the message lists. On a row subscript of the primary table, which holds one record: drop the subscript. Declare a new field only when the user asked for one |
  | `ENTITY_READ_ROWS_NEED_SUBSCRIPT` | Read a row first: `vars.<table>[0].<Field>` |
  | `ENTITY_WRITE_UNSUPPORTED` / `CASE_ENTITY_WRITE_UNSUPPORTED` | By cause, as the writes rule lists. Compile only: the table's schema cannot carry the write: keep the payload as the Designer saved it |
  | `ENTITY_WRITE_RESERVED_FIELD` / `CASE_ENTITY_WRITE_RESERVED_FIELD` | Remove the primary key or `CaseId` from `fields`; on a custom table, `Id` or `CaseCaseId` (the write sets both) |
  | `ENTITY_WRITE_NO_FIELDS` / `CASE_ENTITY_WRITE_NO_FIELDS` | Set at least one field |
  | `ENTITY_TABLE_NAME_COLLISION` / `PRESERVATION_FIELD_COLLISION` | A case variable, task output id or trigger output equals a table id (compared without letter case): rename it |
  | `ENTITY_READ_NOT_EXPRESSION` | A rule `expression`, `skipWhen` or SLA `when` reads a table as a literal: start the expression with `=` (or `=js:`). Wait-for-connector filters never raise it |
  | `ENTITY_READ_IN_ENCODED_CONFIG` / `CASE_ENTITY_READ_IN_ENCODED_CONFIG` | A `=jsonString:` value reads a table: read the field into an ordinary variable or task input first |
  | `ENTITY_VERBATIM_UNMATCHED` (warning; SDK newer than 6.130.0) | An expression the Designer saved, listed in the payload's `entityVerbatim`, was edited, moved or removed: remove that entry from the payload |
  | `CASE_ENTITY_BINDING_MISSING` | The table's entity or folder binding is gone: keep the bindings in the payload |
  | `CASE_ENTITY_DECLARED_TWICE` | Call `.caseEntity()` once, and not on a case whose payload already has `entityTables` |
  | `CASE_ENTITY_NAME_INVALID` / `CASE_ENTITY_KEY_INVALID` | Give a name that starts with a letter (letters, digits, `_`); a `key` is a lower-case uuid |
  | `CASE_ENTITY_KEY_MISMATCH` | The solution already has `<Name>.json` with another key: pass that key, `.caseEntity('<Name>', { key: '…' })`, as the message says, or use another name |
  | `CASE_ENTITY_FILE_PENDING` (warning) | No solution holds the project: compile again inside the solution |
  | `CASE_ENTITY_FIELD_INVALID` / `CASE_ENTITY_TABLE_INVALID` | Fix the field or table the message names (custom fields rule) |
  | `CASE_ENTITY_FIELD_CONFLICT` (warning) | The entity file has that field or table in another shape, and keeps it: declare it as the file has it, or use another name |
  | `CASE_ENTITY_FILE_INVALID` | The entity file is unreadable, not a case entity, or changed during compile: compile again; if it stays, never edit it by hand: the user restores it |
  | `CASE_ENTITY_FILE_NOT_PLAIN` | The entity file, or a folder on its path, is a link: never write through it; the user replaces it with a plain file or folder |
  | `CASE_ENTITY_FILE_MISSING` (warning) | The entity was made in the Designer, but the solution lacks its file: download the solution from Studio Web (`uip solution download`), then decompile and compile again |
  | `ENTITY_WRITE_VALUE_TYPE` (warning) | A literal does not suit its column: give a number for `decimal`/`integer`, `true`/`false` for `boolean`, text for `date`/`datetime` |
  | `STRICT_CASE_ENTITY_RESOURCE_MISSING` (warning) / `STRICT_CASE_ENTITY_RESOURCE_KEY_MISMATCH` (`validate --strict`, `uip` 1.209.0+; an older `uip` does not check the file, so a clean `--strict` there is no proof it exists) | The entity's resource file is missing from the solution, or has another key: run `case compile` again inside the solution; for a key mismatch, pass the key the message names |
  | `STRICT_CASE_ENTITY_RESOURCE_INVALID` (`validate --strict`, `uip` 1.209.0+) | The file at the entity's path is not a case entity resource (not JSON, or not `kind: entity`, `type: case`): never edit it by hand; the user restores it, or use another name |
  | `STRICT_CASE_ENTITY_TABLE_MISSING` / `STRICT_CASE_ENTITY_FIELD_MISSING` / `STRICT_CASE_ENTITY_FIELD_TYPE_MISMATCH` (`validate --strict`, `uip` `TODO(MST-20641-uip-strict)`+) | The plan reads or writes a table or field the entity file lacks, or types it otherwise: declare it in `.caseEntity()` and compile again inside the solution, or use one the message lists |
  | `STRICT_CASE_ENTITY_WRITE_ENTITYTYPE` (`validate --strict`, `uip` `TODO(MST-20641-uip-strict)`+) | A custom-table write row is not `casemember` (without it the engine writes the row to the Case table and fails with "Required field CaseId is not provided"): write it with `.entityWrite()`, never by hand |
  | `PRESERVATION_COLLISION` | The message names `entityVerbatim`: the source was decompiled by an older SDK, so decompile the plan again. Otherwise an entity table row is not as the Designer writes it: the user saves the case in the Case Designer again (tables rule) |
