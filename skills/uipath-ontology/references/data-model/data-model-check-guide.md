# Data Model Check Guide — phase 7, the check report and the reconciliation

Phase 7 of [data-model-pipeline-guide.md](data-model-pipeline-guide.md): validate the artifact set as a whole, list every class not realized, and report every place the declared model and the built entities or the discovered system disagree. Read it when the target YARRRML is written. The phase contracts, the ledger and the hard constraints stay in the pipeline guide.

Two halves, and they fail differently. The **validation** half asks whether the artifacts are consistent, and a failure there is a defect to fix. The **reconciliation** half asks where the business model, the system of record and the platform disagree, and nothing there is a failure at all: it is the finding the pack was walked to produce, never a gate.

## Where the report lives

`<MODEL_NAME>-check.json`, beside the `.ofn`. **Its shape — every field, its type, whether it is required, and a worked example — is [data-model-output-shapes-guide.md § Shape — the check report](data-model-output-shapes-guide.md); this guide owns what each part means.** The parts, in the order the shape lists them: `verdict`, `realization`, `crossFileChecks`, `sourceChecks`, `joinChecks`, `nativeReadBack`, `datatypeAgreement`, `reconciliation`, `coverage`, `openItems`, `notPerformed`. Phase 7 also writes the access contract (§ The access contract).

The report is machine-read, like every artifact of the pack: nothing in it is rendered for a person, and a `state` string is a value a parser branches on rather than a sentence. **`verdict[].state` is `clear` or `blocked` and nothing else** — a verdict of "mostly clear" is not checkable — with the blocking exceptions in `blockedBy`.

The reconciliation half is a **view over the ledger** — it re-presents decision and exception rows by subject and introduces no fact the ledger does not carry. Every row of it names the record it is about by id, so the walk from a reconciliation row back to the property, the cell and the field it came from is a traversal rather than a name match.

## What is checked, and by whom

**No shipped command checks this pack.** `uip ont validate` would run cross-file rules over the `.ofn`, the SHACL file and the target YARRRML, but it refuses any ontology outside `https://ontology.uipath.com/`, and the model keeps the customer's namespace (pipeline guide § Artifacts, No ontology resource). So the run performs every check below itself and records each, and a check it did not perform goes in `notPerformed` with the reason.

| Part | Performed by |
|---|---|
| which classes were realized, in which lane, and which were dropped | the run (§ Realization) |
| the cross-file checks between the `.ofn`, the SHACL file, the partition manifest, the manifest, the target YARRRML and, where one was handed over, the usage profile | the run (§ The cross-file checks) |
| the native read-back | the compiler at phase 5; this phase reads `<MODEL_NAME>-result.json` (§ Native read-back) |
| the join checks | phase 3; this phase reports them (correspondence guide phase 3 § Join feasibility) |
| the datatype-agreement rule | the run (§ The agreement rule) |
| the declared-versus-observed reconciliation | the run, as a view over the ledger (§ Declared, observed, enforced) |
| anything over the source YARRRML | the run: nine checks (§ The nine checks over the source YARRRML) |

## Realization

**Every class of the model, once.** `realization` lists each class with its lane (`native` or `federated`, or `reused` for an existing entity: partition guide § Reused entities), the entities that carry it, or `dropped` with the gate or exception that dropped it (ingest guide phase 2 § From a source of record to a connector, or *source of record pending* at phase 1). `entities` names every entity that holds the class's fields; for a class in an access-path group that is more than one, and the target YARRRML records which of them it is mapped from. A class absent from this list is the defect § Principles rule 11 forbids. A dropped class is not a failure of the report — it is a finding for the model's owner and the Developer, with its recommendation from the ledger.

## Unmapped properties

**Every property the run did not map, by name.** A dropped class is not only a class: each of its properties is a field the process will not find. `unmapped` lists one row per data or object property that no block of the target YARRRML maps, whatever the cause:

- the class is dropped: a connector gate, *source of record pending*, or *no object*;
- the class is deferred: its records are held in `<MODEL_NAME>-entities.held.json`;
- the class is realized but the property is not: a decision not to map it, an exception that blocks one `po:` entry, a link with a dropped end.

Each row names the reason, and the `E<n>`, `R<n>` or `D<n>` behind it. Check 5 passes only when the mapped properties and `unmapped` together cover the whole model.

## The cross-file checks

The run reads the files on disk, never its own record of them, and records each check in `crossFileChecks` with what it found:

| # | `check` | Demands |
|---|---|---|
| 1 | `namespaceAgrees` | the target YARRRML's `ont:` prefix, the source YARRRML's and the SHACL file's term prefix are the `.ofn`'s ontology IRI |
| 2 | `termsDeclared` | every `ont:` term the target YARRRML uses — class, data property, object property — is declared in the `.ofn` with the bare `:` prefix |
| 3 | `joinsOnObjectProperties` | every join's predicate is a declared object property, and every `RELATIONSHIP`-backed `po:` row's too |
| 4 | `tablesCreated` | every `table:` names an entity `<MODEL_NAME>-result.json` reports created |
| 5 | `propertiesCovered` | every data and object property of **every** class is mapped in some block, or is a row of the report's `unmapped` with its reason (§ Unmapped properties) |
| 6 | `subjectsAgree` | all blocks of one class mint one subject: the same template, over a column that holds the class's key. Which column depends on the block's kind (§ Which column a subject reads) |
| 7 | `traceComplete` | every manifest field that carries a property (a native field's `property`, an entry of a connector source's `properties`) appears under that property's IRI in a block whose `table:` is the entity carrying the field, on the column the result's read-back gives that field. A column an entity carries for a class whose `realizes` role there is `view` is exempt: the class is mapped from its access-path entity ([data-model-mapping-guide.md § A class with an entity of its own](data-model-mapping-guide.md#a-class-with-an-entity-of-its-own)), or deferred with it. Read the role from the manifest's `realizes`; the plan's trace and the result's give every connector column the role `federated` |
| 8 | `shapesTargetDeclared` | every `sh:targetClass`, `sh:path` and `sh:class` names a declared term |
| 9 | `usageServed` | one result row per row of `<MODEL_NAME>-usage.json`, its `use:` id in `subject`, or for a row with no `id` the usage profile's path and the row's position in `rows`. `fail`, whatever else holds, for a row an exception of phase 4's profile step names in `subject` or, for a row with no `id`, by its position in `needs`, and for a `write` or `read-write` row on a federated class, whose entity is read-only: its `message` says so and, for a `read-write` row, whether its read side meets the test below. Otherwise `pass` when the row's class is in `realization` with a lane other than `dropped`; for a reading `access` on a federated class, a `federated star` or `federated single-source` group holds a cell of the class, has its `primaryCell` over that cell's object, and has its entity reported created in `<MODEL_NAME>-result.json`; and the row has at least one way (§ The access contract rules 9–11). The ways are read off the artifacts alone, so they are derived before this check runs. An entity created but not imported into the solution still passes, and the row's `message` names the import's exception. Where every class of `with` is reached, `message` also names, for each class of `with` that another object property of the typed model joins to a class of the row, usable or not, other than the declared inverse of a property followed, the route rule 10 of § The access contract followed and each such other property with why it was not followed, in the order that rule fixes. A `fail` names in `message` what is missing — the start class's realization, its entity, for a class the two-entity cover splits both records rule 9 found and that the start cannot be decided, or each class of `with` that no usable link reaches, each link that stops it and the record a link was refused for — and the `E<n>` that explains it where one exists: the profile step's, a create refusal's, a deferral's, a dropped class's or a `blocked` link's. With no usage profile the check goes in `notPerformed`, its `why` that none was handed over |

### Which column a subject reads

A class's subject is one value, but not every block reads it from the same column. The owner's block reads the key itself; a part's or a junction's block reads a column that holds the owner's key. Checks 6 here and 2–3 over the source YARRRML judge each block by its kind, and a block matching its row passes even though its `$()` differs from the owner's:

| Block | Its subject reads |
|---|---|
| owner, native | `$(Id)` |
| owner, federated | the object's key, declared or nominated: the natural key |
| part, native | the part's key field, the one its `realizes` row names in `key` |
| junction, native (no `[a, …]` row) | the junction's `RELATIONSHIP` field to the subject's class: it holds that class's `Id` |
| junction, federated (no `[a, …]` row) | the subject side's folded key column: that side's subject key, folded in on its leg ([data-model-partition-guide.md § The federated junction](data-model-partition-guide.md#the-federated-junction) rule 3) |

A block of any kind whose subject reads another column fails. Record the kind beside each pass in `message`, so a reader can tell a junction's pass from an owner's.

Checks 3 and 6 replace the ones `uip ont validate` would have run, without its two known false rejections: every block of a class is checked, not only its first, and a same-row join with no `condition:` is legal where both blocks sit on one entity ([data-model-mapping-guide.md § An intra-entity join is not represented](data-model-mapping-guide.md)).

## Native read-back

`<MODEL_NAME>-result.json` carries, per created entity, what was sent and what the platform stored, and its `readBack[].differences`. Report each native entity in `nativeReadBack` with its field count and differences, verbatim. **A difference is a defect**, never a reconciliation row: for a native field the model's declaration is what was sent, so a stored length, precision, required flag, choice set or relationship target that differs is the platform storing something else. The exception names the step; the compiler's rerun with the same state is the fix path.

### The nine checks over the source YARRRML

**Phase 7's obligation, and it runs over the committed file.** The source YARRRML is committed and hand-editable, and the rerun merge rule makes the committed file win ([data-model-rerun-guide.md § The merge rule](data-model-rerun-guide.md)). So a hand edit that breaks the star, drops an `[a, ont:<Class>]` row or renames a `$()` to a field discovery never saw passes phase 7 in silence unless this phase re-reads the file. Phase 3's four conditions are **pre-write** conditions: they protect generation and do nothing for the artifact's later life. Run all nine against the file on disk, never against phase 3's record of it.

| # | `check` | Demands |
|---|---|---|
| 1 | `blockKeyForm` | every block key has the `<Class>__<Object>` form |
| 2 | `subjectReadsPrimaryKey` | each owner block's subject reads its object's key, declared or nominated; a junction block reads the subject side's folded key column (§ Which column a subject reads) |
| 3 | `oneSubjectKeyPerClass` | all blocks of one class mint the same subject template, each over a column holding the owner's key (§ Which column a subject reads) |
| 4 | `fieldInDiscovery` | every `$()` field exists in the discovery record |
| 5 | `blockCountInBounds` | the block count falls within `max(M, N) ≤ blocks ≤ M × min(N, MAX_SOURCES)` — M classes, N distinct source objects (correspondence guide phase 3 § How many blocks) |
| 6 | `starWithinBudget` | each class's cells are within `MAX_SOURCES` and form a star off one primary |
| 7 | `foldedKeySelected` | every folded class's key column appears among its host entity's selected fields |
| 8 | `classTypeRow` | `[a, ont:<Class>]` present in every block that types a class. A junction block carries none |
| 9 | `subjectKeyMatchesManifest` | the subject keys agree with the correspondence recorded in the partition manifest |

**None of the nine has a shipped checker.** A source block names an external object, which no shipped rule reads. The run performs all nine itself and records each in the report's `sourceChecks` ([data-model-output-shapes-guide.md § Shape — the check report](data-model-output-shapes-guide.md)). They run only when a federated class exists.

## The vocabulary bridge — `xsd` to Data Fabric

**Federated lane.** A native field's type is the manifest's, set from the model by the pipeline guide's phase 4 § Native fields table, and read back by the compiler; it needs no bridge. The agreement rule compares three vocabularies: SHACL's `sh:datatype` (an `xsd:` IRI), the connector's declared field type (the connector's own vocabulary, in the discovery record) and the Data Fabric field type the CLI set on the created entity. Nothing bridges the first to the third, so **build the bridge before running the rule — it is this phase's first task.**

**The bridge has two layers, and both are read back.** The create body carries an `EntityFieldDataType` — `STRING`, `DECIMAL`, `BOOLEAN`, `DATE`, `DATETIME_WITH_TZ` — which the CLI derives from the connector's declared type; the platform stores a SQL type beneath it. Read the created entity by the id `<MODEL_NAME>-result.json` records under `created`:

```bash
uip df entities get <ENTITY_ID> --folder-key <FOLDER_KEY> --output json
```

Under `Data` in the command's JSON envelope, `Fields[].FieldDataType.{Name,LengthLimit,DecimalPrecision}` is the first layer, by `Fields[].Name`. The SQL type of a federated field sits under its source: `ExternalFields[].Fields[].FieldMetaData.FieldDataType.Name`, matched to the column by `FieldMetaData.Name`. The imported resource file carries the SQL type as `Fields[].SqlType.{Name,LengthLimit,DecimalPrecision}`, after its `resourceJson` string is parsed (emission guide phase 5 § What the CLI adds). The two layers, end to end:

| Connector declares | `EntityFieldDataType` (create body) | `SqlType.Name` (observable) | Qualifiers observed |
|---|---|---|---|
| `string`, or anything unmapped | `STRING` | `NVARCHAR` | `LengthLimit: 200`, always |
| `integer`, `int` | `DECIMAL` | `DECIMAL` | `DecimalPrecision: 0` |
| `number`, `decimal`, `float`, `double` | `DECIMAL` | `DECIMAL` | `DecimalPrecision: 2` |
| `boolean` | `BOOLEAN` | `BIT` | — |
| `date` | `DATE` | `DATE` | — |
| `datetime` | `DATETIME_WITH_TZ` | `DATETIMEOFFSET` | — |

**Build the right-hand columns from the entity, not from this table**, for the types the model actually declares: the table is what the run that wrote it observed, and a wrong type name makes every agreement row wrong in the same direction.

**A date arrives as a date only where the connector declares `date`.** The map keys off the connector's declaration, so a connector that declares its date columns as `string` (Salesforce, Snowflake and Database Hub do) lands every `xsd:dateTime` property on `NVARCHAR(200)`. Report every such property as a declared-versus-created reconciliation row, not as a defect.

Two questions the bridge no longer leaves open, both answered by the run:

- a string property with **no `sh:maxLength`** is given `NVARCHAR(200)`, the same as one with any `sh:maxLength`;
- `sh:maxLength` **exceeding** 200 is not an error and not a cap negotiation — the declaration is ignored and the column is `NVARCHAR(200)`. The excess is a reconciliation row, and values over 200 characters are a runtime question this pipeline does not own: flag it as a touch point.

## The agreement rule

No shipped rule looks at a mapping's third element, so the run writes this one. Per cell of the correspondence matrix — and per native field, which has no observed reading — gather four readings — they are the `declared`, `observed`, `created` and `authored` fields of a `datatypeAgreement` row, and a reading that is absent is `null`, never a passing comparison:

| # | Reading | From |
|---|---|---|
| 1 | **declared** | the property's `sh:datatype` |
| 2 | **observed** | the field's type in the discovery record — the prose type first where the declared type was flattened |
| 3 | **created** | the field's type on the created entity (`uip df entities get`) |
| 4 | **authored** | the third element of the `po:` pair in the target YARRRML; a two-element pair is `xsd:string` |

Then three comparisons, and they have different meanings:

| Comparison | Field | A disagreement is |
|---|---|---|
| 1 against 4 | `declaredVsAuthored` | a **defect in the generated artifact** — fix the mapping. These are the same vocabulary and must be equal |
| 1 against 2, through the bridge | `declaredVsObserved` | a **reconciliation row** — the model and the system of record disagree on the type. Never a fix |
| 1 against 3, through the bridge | `declaredVsCreated` | federated: a **reconciliation row** — what the platform did with the type; field types are read from the connection, not set by this pipeline. Native: a **defect** — the type was set from the declaration, so a difference is the § Native read-back failure |

**Where it degrades.** A connector that flattened its types (ingest guide phase 2, limit 3) gives reading 2 nothing to compare: the comparison becomes a presence check and the row is reported **unverifiable**, never as agreement. Reporting a flattened `string` as agreeing with `xsd:string` is the exact failure this rule exists to prevent.

**With no constraints file** reading 1 is absent for every property, so the rule reports coverage only and the verdict says so (ingest guide phase 1 § No constraints file).

## Declared, observed, enforced

Principle 3 of the pipeline guide as a procedure. **Every row is declared in the model whatever discovery found.** The *enforced* column records where the platform will not hold the line, which is a reason to report and never a reason to drop the declaration — letting the discovered schema quietly win throws away the one signal that says the business model and the system of record disagree.

| Declared fact | Discovery observes it | Enforced on a federated field | A mismatch means |
|---|---|---|---|
| `sh:datatype` | yes, as the field's type | mirrored from the connector's declaration, not from the source column | the model and the system disagree on the type — the highest-signal row |
| `sh:maxCount` on an object property | partly, through the source's own keys | not applicable | the model says to-one, the source permits many |
| `sh:in` | sometimes, through the field's `enum` | open — unverified whether a federated field can be a choice set, and the federated lane emits none | the source admits values the model forbids |
| `sh:minCount` | **no channel at all** — `describe` carries no nullable flag on any connector | open | nothing is observed, so nothing is a mismatch: the row reports coverage |
| `sh:maxLength` | **no channel at all** — `describe` carries no length on any connector; prose is the only trace | **no — every string column is `NVARCHAR(200)`, whatever was declared.** The length is hard-coded, not read from the model or the connection | nothing is observed, so nothing is a mismatch: the row reports coverage, and the 200 is reported as a flat loss |
| decimal scale behind `sh:datatype xsd:decimal` | only as prose, where the connector wrote the real type there | **no — the scale is the connector's declared type, not the column's.** `number` → `DECIMAL` precision 2, `integer` → precision 0, whatever the source's real scale | a declared `NUMBER(12,3)` arriving as `DECIMAL(,2)` is a silent scale loss, and this row is the only place it is recorded |

**One observation channel, not three.** `enum` is the whole budget (ingest guide phase 2 § One observation channel). `sh:minCount` and `sh:maxLength` are carried as declarations with no observation, which this table reports as coverage — never as agreement and never as a mismatch. Claiming agreement from an absent channel is the same failure as reporting a flattened connector type as agreement (§ The agreement rule).

**Each row carries what the platform built, beside whether it holds the line.** `created` is the third reading — `NVARCHAR(200)`, `DECIMAL` precision 2 — and `enforced` is yes or no; they are not the same fact, and the created type is what a reader needs to see the loss rather than be told about it. The row's `subject` is a list, because one declaration contradicted the same way across six properties is **one** finding: six `xsd:dateTime` properties all landing on `NVARCHAR(200)` is the model and the system disagreeing about timestamps once, not six times.

**The inverse row.** A row may carry no declaration at all: where the **source** constrains values the model leaves open — Salesforce exposing a picklist on six properties that carry no `sh:in` — `declared` is null and the note says what was observed. It is a report to the model's owner, never an edit, and it is as much a finding as the rows where a declaration went unhonoured.

**The reconciliation is the report's substance, not a pass or a fail.** It lists every declaration the source does not honour and leaves them standing as declarations. The two constraints the federated lane pushes nowhere — `sh:in` and `sh:minCount` — still appear here: they are real facts about the model, and the only place they surface is this report.

**A native field is enforced by construction.** Its type, length, required flag and choice set were sent from the declaration, so it gets no reconciliation row; its check is § Native read-back. What a native entity cannot hold is reported here instead: a default the run had to pick (a length, a precision, an `xsd:time` stored as a string), each with its decision, and a join to a native side reported as unverified because the entity started empty.

## Coverage

Two counts, both reported rather than fixed.

1. **Label and comment coverage.** A term with no `rdfs:label` or `rdfs:comment` reaches the entity as a bare name, with no display name or description. Count terms with a label and terms with a comment **per kind** — class, data property, object property — and report the shortfall as an open item for the model's owner. A flat total reports the same shortfall and says nothing about where it sits, which is the only part anyone can act on. This pipeline never writes an `rdfs:comment` into the `.ofn` (pipeline guide § Principles rule 8).
2. **Constraint coverage.** Data properties with no `sh:datatype`, object properties with no `sh:maxCount`, and classes with no `:sourceOfRecord` — each a count, and each the reason some other row of this report reads *unverifiable* rather than *agreed*, or some native field carries a default.

## The access contract

`<MODEL_NAME>-access-contract.json`, beside the `.ofn`, written last. It is what the caller hands to whatever queries the entities. An automation is authored against entities and columns, never against classes, and no other artifact says in one place which entity a class is read from. **Its shape is [data-model-output-shapes-guide.md § Shape — the access contract](data-model-output-shapes-guide.md).** Every value is read off an artifact that already exists; nothing is decided here. For each usage row it lists every correct way the entities serve the row and what each way costs. Which step of a component uses a row, and which way that step takes, is the caller's choice: this file never names a step.

1. **One `objects` record per block of the target YARRRML.** `class` is the class the block's `[a, …]` row names; a junction block has no such row and takes its domain class. `entity` is the entity the block sits over, and `role` the class's `realizes` role in that entity. So a class with an entity of its own has its record over that entity, and none over an entity that carries its columns with role `view`. A class with several blocks has one record per block. A dropped or deferred class has none.
2. **`rowKey` is the column to sort and page on**: the column that carries the key of the entity's primary source, and `Id` on a native entity. The source is the entity's `primary` in the manifest; its key is the discovery record's `primaryKey` for that object, or the nominated one (the manifest's `primary.primaryKey`); and the result's read-back gives the column that carries it. A reused entity, which the manifest does not hold, takes its block's `key` as `rowKey`. It is unique per row. **`key` is the column this block's subject reads.** It identifies the class's records, and equals `rowKey` only where the block's class is read from the primary source; on any other block a record repeats once per row that reaches it. The read-back of a federated entity shows no `Id` column and no key flag, so the record is the one place a caller learns either.
3. **`columns` maps each data property to the column its `po:` entry reads**, keyed by the property's name after `<Class>.` (`accountName` for `dp:ServiceAccount.accountName`). The names are the platform's, read back at phase 6.
4. **`links` holds one record per object property the block carries, and one per object property of its class that the check report lists as `unmapped` with an exception.** Its `form` is one of four:
   - `same row`: a reference with no `condition:`. Both ends are columns of one row, `toEntity` is `entity`, and `toColumn` is the far class's key column on that row.
   - `join`: a reference with a `condition:`. `column` on this entity equals `toColumn` on `toEntity`.
   - `reference`: an IRI built from a column of this row, the form of a native `RELATIONSHIP` and of a junction's link. `column` holds the far class's key, `toColumn` is the far block's key and `toEntity` its entity.
   - `blocked`: the property is `unmapped` with an exception. `exception` is its `E<n>`, `to` is the property's range in the typed model, and `toEntity` and both columns are null. The record goes on the block where the class's role is `owner` or `reused`.
5. **`warning` says the link's pair is not known to match.** It is true when the join check the partition manifest names for the property (`links[].joinCheck`) has a `containment` that is null or below `JOIN_CONTAINMENT`, whatever its verdict, or is `unverified` because one side is native. `warningReason` is then `not measured`, `containment <n>` or `native side`. For a link through a junction it is true when either leg's join check, one of the join checks whose `property` is the link's `op:`, meets this test. A join check whose `toUnique` is below 1 is a warning too, with `warningReason` `key side not unique`. Where several reasons apply, `warningReason` is the first of `native side`, `not measured`, `containment <n>`, `key side not unique`. Otherwise `warning` is false and `warningReason` null.
6. **`kind` is `federated` or `native`, as the manifest has it**; a federated entity is read-only. A reused entity, which the manifest does not hold, takes `kind` and `role` `reused`. **`imported` is true when the result's `imported` lists the entity, and false otherwise.** `importException` is then the latest open exception whose `subject` names the entity's `ent:`, or null when none does, as for an import that never ran because an earlier step failed. A reused entity, which the run neither creates nor imports, takes `imported` null. **Each record's `folderKey` is the folder its entity is in**: the top-level `folderKey` for an entity this run created, and the partition manifest's `reused[].folder` for a reused entity, null when it was resolved at tenant level. An entity that is not imported exists and can be read, and the solution does not carry it.
7. **One `views` record per created entity and class whose `realizes` role in that entity's manifest entry is `view`.** The entity carries the class's fields from the source over the object of the class's cell, joined to the entity's own primary (partition guide § What the usage profile overrides, an access-path group rule 4). `key` is the field the subject of that cell's source YARRRML block reads, at the column `<MODEL_NAME>-result.json`'s read-back gives it in that entity. `columns` maps each data property that source's `properties` carries, keyed by its name after `<Class>.`, to the column the read-back gives its field. `property` is the `op:` that source is joined to the entity's primary by: the `property` of the join check in `<MODEL_NAME>-joins.json` whose `from` and `to` are the two fields of that source's `join` in the manifest, in either order; null when that join check carries none. `entityName`, `folderKey` and `imported` are read as rule 6 reads them. A view holds only the records of the class that a primary record of the entity links to, so it serves a record reached from the row's own primary record, and never an access that starts from the class.
8. **One `patterns` record per row of the usage profile**, when there is one: the row's `use:` id, component, class, `with` and access, with check 9's result and message for the row as `served` and `message`, and `ways` by rules 9–12. A row an exception of phase 4's profile step names was not applied, and its `ways` is empty.
9. **A way's `start` is the block the start class is read from:** the `objects` record of the row's `class` whose role is `owner` or `reused` and whose entity holds every record of the class. That is a native entity, a reused entity, or a federated entity whose manifest `primary` is the source the block's subject reads, so the record's `key` is its `rowKey`. Two records qualify for a class the two-entity cover splits: each of its two groups is a star off a cell of the class, and the cell that is not the class's primary is a 1:1 extension that may lack a row for some records ([data-model-correspondence-guide.md § A class that needs more sources than fit](data-model-correspondence-guide.md#a-class-that-needs-more-sources-than-fit)). Take the record whose entity's partition-manifest group has the class's primary cell as its `primaryCell`, where an artifact records which cell that is. No artifact this pipeline writes records it: every source YARRRML block reads its own object's key and carries no primary marker, and each group's `primaryCell` is only that group's. So when two records qualify, no start is taken: the row has no way, and check 9 fails it, naming both records. Never pick one by order, since the extension's entity would drop the records it has no row for while the row passes. Where no record qualifies, the row has no way.
10. **`reach` follows usable links from the start, breadth first: one entry per class of `with`.** Take the start class, then each class in the order it was reached. For the class taken, go through the typed model's object properties that have it at one end and a class of `with` not yet reached at the other, in `op:` id order compared by Unicode code point: each such class is reached through the first of them that has a usable link. Of a property and its declared inverse only one carries a join or a `RELATIONSHIP` ([data-model-mapping-guide.md § Object-property joins](data-model-mapping-guide.md#object-property-joins) rule 4, partition guide § How a link is realized), so only one of the two can have a usable link, and the entry names that one. A link is usable when the block of the property's `domain` class carries a `links` record for the property whose `form` is not `blocked` and whose `toEntity` is the entity of the block of the other class. Of the two blocks, the taken class's is the one it is read at (the `start` block, or its own entry's `block`), and the class being reached is read at its `objects` record with role `owner` or `reused`. Three kinds of link are not usable:
   - a link realized through a junction: it sits on the junction's block;
   - a `join` or `reference` onto a record whose `key` is not its entity's `rowKey`. That record sits on rows built around another object, where its key repeats once per row that reaches it and a record no row of that primary links to is absent, so a join onto it repeats rows and loses matches. A `same row` link is unaffected: it reads the class being reached on the row the taken class is read on;
   - any link to a class the two-entity cover splits, whose two `objects` records both meet rule 9's test: no artifact shows which is over its primary cell, as rule 9 says for a start.

   The entry for the class reached:
   - `from` is the class taken, and `property` the `op:`.
   - `direction` is `forward` when `from` is the property's `domain` in the typed model, and `inverse` otherwise.
   - `many` is true for an `inverse` entry, because the model declares no multiplicity on the reverse side (partition guide § How to choose a partition, What reverse multiplicity cannot tell you), and for a `forward` entry whose property's `maxCount` in the typed model is not 1. False otherwise.
   - `form` is the link record's `form`.
   - `block` is the reached class's `objects` record, `view` is null, and `entity` is that record's entity.
   - `column` and `toColumn` are, for `join` and `reference`, the column on the entity `from` is read at and the column on `entity` it equals: the link record's `column` and `toColumn` for a `forward` entry, swapped for an `inverse` one. Both are null for `same row`.

   A row names classes, never links, so an entry follows the first route even where another property joins its class to the row, and check 9's `message` names the others. A property and its declared inverse (each other's `inverseOf` in the typed model) are one link read from its two ends, and the `message` names them as one. When every class of `with` is reached, the `message` takes the classes of `with` in the order of way (a)'s `reach`. A property is followed when a `reach` entry of way (a) follows it. For each class joined to a class of the row (the start, another class of `with`, or the class itself) by an object property of the typed model that is neither followed nor the declared inverse of a followed property, the `message` names the route followed (its `from` and `property`), then each such property in `op:` id order, with the class at its other end and why it was not followed. Of a declared pair neither of which is followed, it names one: the first in `op:` id order whose domain class's block carries a `links` record for it, or the first in `op:` id order where neither does. The reason is judged as for a link reaching this class from the class at the other end: a link from the class to itself, which no row can name, where both ends of the property are this class; another route was taken first, where that link is usable; otherwise why it is not usable: `blocked` with its `E<n>`, through a junction, onto a record whose `key` is not its `rowKey` (naming the record), or no `links` record of the property that reaches the record this class is read at. A property that joins two classes of `with` is named under each. So two runs on the same artifacts name the same links in the same order; only the wording may differ. The row's result does not change.

   A class of `with` that no usable link reaches leaves the row with no way, and check 9's `message` names the class and each link that stops it, a declared pair once and by the property the paragraph above would name, with the record a link was refused for: the record whose `key` is not its `rowKey`, or both records of a split class.
11. **At most two ways, in this order.** Way (a) reads the start at `start` and every class of `with` at its `objects` record, as rule 10 reaches it. Way (b) is way (a) with a view read in place of a block, for each class of `with` for which the start's entity has a `views` record whose `property` is the `property` of that class's entry in way (a), whose entry has `from` the start class, `direction` `forward` and `many` false, and which is the `from` of no other entry. A view joined by another link holds a different linked record, so it never replaces the entry. The class's entry in way (b) takes `form` `same row`, `block` null, `view` and `entity` the start's entity, `column` and `toColumn` null. Way (b) is listed only when at least one class is read from a view, so it always differs from way (a). A row with no way is unserved, and its `ways` is empty.
12. **`entities` counts the distinct entities a way reads:** the `start` block's entity and each `reach` entry's `entity`. **`sources` sums the source objects those entities join:** a federated entity of the manifest counts its `primary` and each entry of its `sources`, so a `federated single-source` entity counts 1, and a native or reused entity counts 1. **`recommended`** is true on exactly one way of a served row: the way with the fewest `entities`, then the fewest `sources`, then the first listed. It is false on every other way, and on every way of an unserved row. An unserved row keeps the ways rules 9–11 give it, as a `write` row on a federated class does, and its `message` says why it is unserved.
13. **Every run rewrites the file.** The pack manifest lists it under phase 7 with its hash, and no other artifact cites it.

## Stops

1. **An exception still open in the ledger blocks its artifact**, and the verdict table names which exception blocks what. A report that lists an open exception and still calls the artifact clear is wrong.
2. **A missing reading is not a passing comparison.** A cell with no observed type, an entity whose columns were never read back, a declared `sh:minCount` or `sh:maxLength` with no channel to check it against, a join to a native side: each is reported as unverified, by name. A join that passed with no containment reading is reported with `warning: true` and `containment: null`, never as a bare pass. A whole **check** that did not run goes in `notPerformed` with the reason — `uip ont validate`, every run, because of the namespace; the source checks when no class is federated; anything outside the pipeline. Without `notPerformed` a check that never ran is indistinguishable from one that passed.

## Anti-patterns

1. **Adding a `condition:` to a correct same-row join** to match what `uip ont validate` would have demanded ([data-model-mapping-guide.md § An intra-entity join is not represented](data-model-mapping-guide.md)).
2. **Checking only the first block of a class.** Every block is checked (§ The cross-file checks rule 6).
3. **Guessing a Data Fabric type name** into the bridge instead of reading it off a created entity (§ The vocabulary bridge).
4. **Reporting a flattened connector type as agreement** rather than unverifiable (§ The agreement rule).
5. **Treating the reconciliation as a pass/fail gate** and "fixing" the model to clear it (§ Declared, observed, enforced).
6. **Writing `rdfs:comment` into the `.ofn`** to fill the coverage count (§ Coverage).
7. **Calling an artifact clear while an exception against it is open** (§ Stops).
8. **Reporting a native read-back difference as a reconciliation row.** The native field was sent from the declaration; a difference is a defect (§ Native read-back).
9. **Leaving a dropped class out of `realization`** (§ Realization).
