# SDD Data Model Guide

The optional `### Data model` section of an SDD. Read it when the input carries a data model (a wiki `to-be/data-model.md`, an ontology's `schema.ofn`, or a PDD data model section); [sdd-writing-guide.md](sdd-writing-guide.md) Phase 3 points here.

Optional: written when the input carries a data model and omitted otherwise. **A solution writes it once, in the solution overview SDD**, after Shared Assets & Queues; its project SDDs have no `### Data model`. `### Data Fabric entities` follows it and shows how the entities the build creates cover the objects (rule 8). It is an informative copy and never a blocking item. Which entities exist, their lane (native or federated), connections, keys and joins are decided at build by `uipath-ontology`'s Data-model mode, from the model's own files ([genome-format-guide.md § Platform Dependencies](../shared/genome-format-guide.md)).

1. **Reproduce, never re-infer.** Sources, highest first: the signed-off wiki `to-be/data-model.md` when the hand-off carries it; the ontology files when they ship (`schema.ofn` with `constraints-shapes.ttl`); the PDD's data model section ([pdd-analysis-guide.md § Data Model](../shared/pdd-analysis-guide.md#data-model)). A name, type, bound or source of record a source gives is copied; one no source gives is left empty, never guessed.
2. **One row per business object**, never per entity, named as the model names it; the first column is `Object`. When the ontology ships, the rows are its classes: every class, and no other row. An object only another source names (a BPMN data store such as an approval task, an incident record) is no row; if it needs keeping, that is an Action Required item. **When the ontology ships, the table has no Fields and Links columns**: rule 7's listing follows the table. With no ontology the table is their one home. Fields: the object's fields with the model's types. Links: each link to another object, to-one when the model bounds it to one record, to-many otherwise.
3. **Source of record** is the value the build finds the connector by. The connector is the one the system's Application Inventory row names (`Integration Service — <connector>`), taken from the map's application page `Connector:` line or the PDD's systems section; that line outranks the system's name. Take the model's value through this order, first match wins:
   1. `UiPath` or `UiPath Data Fabric` → `UiPath`, never `UiPath Data Fabric`.
   2. The value is the connector's catalog name (`Salesforce`, `Workday REST`) → copy it.
   3. The value names the system and a connector is known → both, connector first, the value copied as the model has it: `Workday` with `Connector: Workday REST` → `Workday REST (Workday)`. A system's name never stands in for a different connector's name: the build would match a connector of that name.
   4. No connector known → the system's name alone, and a non-blocking Action Required item *"Which Integration Service connector reads the <OBJECT> records?"*.

   Never a connection, an object or a field of that system. No `[SME REVIEW]` for a writer of a row.
   - **A pending source** (the PDD's `Not confirmed`, or an ontology class with no `:sourceOfRecord`) → the cell is `pending`, the word alone (in the genome, at most with its `*[Inferred: D<n>]*` mark): a proposed system goes into the question's options, never into the cell. Each pending row gets its own non-blocking Action Required item: *"Which system keeps the <OBJECT> records?"* ([open-questions-guide.md](../shared/open-questions-guide.md)), its options the systems the sources propose plus a built-now *pending*. A general item about entity schemas does not stand in for it. The build creates nothing for the row until it is answered.
4. **Nothing is discovered here.** The system's objects, keys and field bindings, the joins, and how many entities the objects become are found at build ([design-guide.md](design-guide.md) rule 7).
5. **The `Ontology:` line** names the model's `schema.ofn` and, when one ships, its `constraints-shapes.ttl`, each relative to the SDD: `Ontology: <SCHEMA_OFN_PATH> · <CONSTRAINTS_TTL_PATH>`, the genome's line. The namespace stays in the `.ofn`. No ontology ships: the section has no `Ontology:` line.
6. **Existing** is `—`, or the name of one entity already on the tenant that the build reuses for the object instead of creating one: the Level 0 estate sweep's `uip df entities list` returned it and it is a confident match for the object ([design-guide.md](design-guide.md) rule 7). The name only, as the sweep returned it: never a mark in another cell (`Member (reuse)` is not a class), and never where the object comes from (the model, the ontology). No match, or more than one → `—`, and a non-blocking Action Required item *"Does an existing entity hold the <OBJECT> records?"*. At build, `uipath-ontology`'s Data-model mode reads the entity and compares it with the object instead of creating it.
7. **Fields and links, when the ontology ships: one listing, in the SDD that holds the `Ontology:` line.** That SDD is a solution's overview SDD, or a single project's SDD. The people who sign the design off read the fields there, never in the `.ofn`: a line that points at the model never stands in for the listing. **A solution's project SDD holds no listing**: it has no `### Data model`. The names in the listing are the model's, never an entity field's: the build decides those, and rule 8 lists them. Under the table, write the line `Fields and links, copied from the model; the build reads the model:` and a table `| Object | Fields | Links |`, one row per class in the schema's order:
   - **Fields**: each data property of the class, `name: type (bounds)`, comma-separated. Type: the schema's `DataPropertyRange`, else the shape's `sh:datatype`. Bounds, `; `-separated, from the property's shape: `required` (`sh:minCount` 1 or more), `one of A / B` (`sh:in`), `length ≥ N`, `length ≤ N` (`sh:minLength`, `sh:maxLength`), `≥ N`, `≤ N`, `> N`, `< N` (`sh:minInclusive`, `sh:maxInclusive`, `sh:minExclusive`, `sh:maxExclusive`).
   - **Links**: each object property of the class, `name → Target (to-one)` when its shape has `sh:maxCount 1` or the schema declares it functional, `(to-many)` otherwise; `required` as for a field: `(to-one; required)`.
   - A type, bound or target the model does not give is left out, never guessed; a cell with no entry is `—`. A pattern and any other constraint stay in the model.
   - **This listing is the only copy.** The genome's Data model objects table never repeats it, and the build reads the model, never the listing.

<!--skill-flavor:listing-check:start-->
   Copy the table the first command prints (no `.ttl` shipped: leave its path out) into that SDD, then check every SDD that has a `### Data model`, after each write of it and whenever the model changes:

   ```bash
   node "<SKILL_DIR>/scripts/data-model-check.mjs" --print "<SCHEMA_OFN_PATH>" "<CONSTRAINTS_TTL_PATH>"
   node "<SKILL_DIR>/scripts/data-model-check.mjs" "<SDD_PATH>"
   ```

   It fails:
   - a listing that differs from the model, each `FAIL:` line quoting the entry as the model gives it;
   - an `Ontology:` line with no listing under the table, or a listing in a solution's project SDD;
   - an `Ontology:` path not found relative to the SDD (rule 5);
   - a row of the table that is no class of the schema, a class with no row, and a class with two (rule 2);
   - a Source of record that reads `UiPath Data Fabric`, or `pending` with anything beside it (rule 3);
   - an Existing cell that is neither `—` nor one entity name (rule 6). The cells are checked with no ontology too.

   Repair the SDD, never the model, and run it again until it prints `OK`. The genome's strict check runs the same check on the SDD its `Designed in:` line links or the one written from the genome, and on each child SDD that SDD lists; there an SDD with no listing passes.
<!--skill-flavor:listing-check:end-->
8. **Data Fabric entities: how the created entities cover the objects, when the ontology ships.** The model's objects map N:M onto entities at build. `### Data Fabric entities` shows, per object, the entities that hold it and how many of its fields they carry. It is for the people who read the design: the build hands each project its entities and columns itself and never reads this section, and the genome carries no copy of it. The section follows `### Data model` in the SDD whose `### Data model` has the `Ontology:` line: a solution's overview SDD, or a single project's SDD. With no ontology no SDD has one: rule 2's table then holds the fields the build creates. It holds one of two things:
   - **Until the entity set is created** → the line `Entities: written once the entity set is created.`, and no table. The set is not created while no `<MODEL_NAME>-result.json` sits beside the schema, or while the one there records a failed step.
   - **Once it is created** (the model was realized before this design, or the build has created the entities since) → in place of that line, the table `| Object | Entities | Fields covered |`, one row per class of the schema in the schema's order: the rows of rule 2's table.
     - **Entities**: each created entity that holds the object, `; `-separated, an entity whose role is `owner` first: `<ENTITY> (<KIND>): <FIELD>, <FIELD>`.
       - `<KIND>` is `native`, `federated, read-only`, or `existing` for a tenant entity the build reused as it is. An entity that holds the object in a role other than `owner` names that role after the kind, as the manifest gives it: `SupplierRating (native, extension)`.
       - The fields are the entity's fields that carry a field of this object, under the names the entity stores them by. A field that carries a link, and a key or join column that carries no field of the object, are not listed: the manifest holds every field. An entity that carries no field of the object has no field list.
       - An entity that holds several objects is in each of their rows. No entity holds the object → `—`.
     - **Fields covered**: `<N> of <T>`, how many of the object's fields the entities of its row carry.
       - `<T>` counts the object's fields: the data properties the model declares for the class, the entries of its Fields cell in rule 7's listing. A link is not a field and is never counted.
       - `<N>` counts the fields, among those `<T>`, that at least one entity of the row's Entities cell carries. A field two entities carry counts once. A field no entity of the row carries does not count, whatever an entity of another row holds.
       - So `5 of 5` says every field of the object is stored in an entity that holds it, and `3 of 5` says two of its fields are stored in none. Below `<T>`, name the fields not covered, as the model names them: `3 of 5 (not covered: dueDate, currency)`.
       - No entity holds the object → `0 of <T>`, with no names. An `existing` entity holds it → `—`: the entity set does not hold that entity's fields.
       - Take the count from the entity set, never from the field names of the Entities cell: those are the entity's names, not the model's, and two of them may carry the same field.

     Example, a model of three objects:

     | Object | Entities | Fields covered |
     |---|---|---|
     | Invoice | Invoice (native): InvoiceNumber, Total, Status | 3 of 3 |
     | Supplier | Supplier (federated, read-only): Name, Country, Rating; SupplierRating (native, extension): Rating | 3 of 3 |
     | PaymentRun | — | 0 of 1 |

     `Supplier` has three fields. `Rating` is stored in `SupplierRating` and read through `Supplier`: one field, counted once. `PaymentRun` has one field and no entity.
   - **Copied, never derived.** Which entities an object becomes, their names and a federated entity's column names are decided at build (rule 4). Never write an object's name as an entity's, or a model field's name as an entity field's. Copy them from the created entity set: the files `uipath-ontology`'s Data-model mode leaves beside the schema, `<MODEL_NAME>-entities.json` (the approved manifest) and `<MODEL_NAME>-result.json` (what was created and read back), `<MODEL_NAME>` being the last path segment of the ontology IRI. A manifest with no result beside it is approved and not created, and a result that records a failed step stopped partway: copy nothing from either.
   - **A solution's project SDD holds no table.** When its project reads or writes an object of the model, its § 5 Data has `### Data Fabric entities` with two lines, written at `design` and never by the build:
     - `Objects used:`, each object whose Written by or Read by cell in the overview's rule 2 table names this project, named as the model names it, with how the project uses it: `Objects used: Invoice (reads), Supplier (reads, writes)`. `writes` for Written by, `reads` for Read by, `reads, writes` for both.
     - `Entities: see the solution overview SDD.`

     The overview SDD and a single project's SDD have no `Objects used:` line: their rule 2 table names who reads and writes each object.

<!--skill-flavor:entity-check:start-->
   Write what the first command prints into the section, never a count or a name worked out by hand, then check every SDD whose `### Data model` has the `Ontology:` line or that holds the section, after each write of it and once the build has created the entity set:

   ```bash
   node "<SKILL_DIR>/scripts/entity-fields-check.mjs" --print "<SDD_PATH>"
   node "<SKILL_DIR>/scripts/entity-fields-check.mjs" "<SDD_PATH>"
   ```

   It fails an SDD whose `### Data model` has the `Ontology:` line and that has no `### Data Fabric entities`, an entity or a field the created entity set does not hold, an entity or a count written otherwise than the set gives it, a table written before any entity is created, a table in a solution's project SDD, and an object of `Objects used:` that is no class of the model, each `FAIL:` line quoting the entry as the set gives it: repair the SDD, never the entity set, and run it again until it prints `OK`. It checks nothing in a design with no `Ontology:` line. The genome's strict check runs it on the same SDDs as rule 7's; there an SDD with no section passes, and two findings are a `NOTE:`, not a failure: an SDD that still holds the pending line once the entities exist, and a table with no finished result to read it against (no `<MODEL_NAME>-result.json` beside the schema, or one that records a failed step), which may be an earlier run's.
<!--skill-flavor:entity-check:end-->

   **Who writes the section.** `design` writes it at each write or revise of the SDD, as the entity set then gives it. Once the build has created the entity set, `edit`'s "Record the created entities" writes it again in the SDD that holds the table ([edit-guide.md](../edit/edit-guide.md)); a solution's project SDDs are not touched. The SDD fingerprint leaves the pending line and the table out, so the genome's `Designed in:` line stays current. A project SDD's two lines are design: a change to either changes the fingerprint.
