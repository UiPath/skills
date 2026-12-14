# SDD Data Model Guide

The optional `### Data model` section of an SDD. Read it when the input carries a data model (a wiki `to-be/data-model.md`, an ontology's `schema.ofn`, or a PDD data model section); [sdd-writing-guide.md](sdd-writing-guide.md) Phase 3 points here.

Optional: written when the input carries a data model and omitted otherwise. **A solution writes it once, in the solution overview SDD**, after Shared Assets & Queues; its project SDDs have no `### Data model`. It is an informative copy and never a blocking item. Which entities exist, their lane (native or federated), connections, keys and joins are decided at build by `uipath-ontology`'s Data-model mode, from the model's own files ([genome-format-guide.md § Platform Dependencies](../shared/genome-format-guide.md)).

1. **Reproduce, never re-infer.** Sources, highest first: the signed-off wiki `to-be/data-model.md` when the hand-off carries it; the ontology files when they ship (`schema.ofn` with `constraints-shapes.ttl`); the PDD's data model section ([pdd-analysis-guide.md § Data Model](../shared/pdd-analysis-guide.md#data-model)). A name, type, bound or source of record a source gives is copied; one no source gives is left empty, never guessed.
2. **One row per business object**, never per entity, named as the model names it; the first column is `Object`. When the ontology ships, the rows are its classes: every class, and no other row. An object only another source names (a BPMN data store such as an approval task, an incident record) is no row; if it needs keeping, that is an Action Required item. **When the ontology ships, the table has no Fields and Links columns**: rule 7's listing holds them. With no ontology the table is their one home. Fields: the object's fields with the model's types. Links: each link to another object, to-one when the model bounds it to one record, to-many otherwise.
3. **Source of record** is the value the build finds the connector by. The connector is the one the system's Application Inventory row names (`Integration Service — <connector>`), taken from the map's application page `Connector:` line or the PDD's systems section; that line outranks the system's name. Take the model's value through this order, first match wins:
   1. `UiPath` or `UiPath Data Fabric` → `UiPath`, never `UiPath Data Fabric`.
   2. The value is the connector's catalog name (`Salesforce`, `Workday REST`) → copy it.
   3. The value names the system and a connector is known → both, connector first, the value copied as the model has it: `Workday` with `Connector: Workday REST` → `Workday REST (Workday)`. A system's name never stands in for a different connector's name: the build would match a connector of that name.
   4. No connector known → the system's name alone, and a non-blocking Action Required item *"Which Integration Service connector reads the <OBJECT> records?"*.

   Never a connection, an object or a field of that system. No `[SME REVIEW]` for a writer of a row.
   - **A pending source** (the PDD's `Not confirmed`, or an ontology class with no `:sourceOfRecord`) → the cell is `pending`, the word alone (in the genome, at most with its `*[Inferred: D<n>]*` mark): a proposed system goes into the question's options, never into the cell. Each pending row gets its own non-blocking Action Required item: *"Which system keeps the <OBJECT> records?"* ([open-questions-guide.md](../shared/open-questions-guide.md)), its options the systems the sources propose plus a built-now *pending*. A general item about entity schemas does not stand in for it. The build creates nothing for the row until it is answered.
4. **Nothing is discovered here.** The system's objects, keys and field bindings, the joins, and how many entities the objects become are found at build ([design-guide.md](design-guide.md) rule 7).
5. **The `Ontology:` line** names the model's `schema.ofn` and, when one ships, its `constraints-shapes.ttl`, each relative to the SDD: `Ontology: <SCHEMA_OFN_PATH> · <CONSTRAINTS_TTL_PATH>`, the genome's line. The namespace stays in the `.ofn`. No ontology ships: the section has no `Ontology:` line.
6. **Existing** is `—`, or the name of one entity already on the tenant that the build reuses for the object instead of creating one: the Level 0 estate sweep's `uip df entities list` returned it and it is a confident match for the object ([design-guide.md](design-guide.md) rule 7). The name only, as the sweep returned it: never a mark in another cell (`Member (reuse)` is not a class). No match, or more than one → `—`, and a non-blocking Action Required item *"Does an existing entity hold the <OBJECT> records?"*. At build, `uipath-ontology`'s Data-model mode reads the entity and compares it with the object instead of creating it.
7. **Fields and links, when the ontology ships: one listing under the table, copied from the model.** The people who sign the SDD off read the fields here, never in the `.ofn`. Write the line `Fields and links, copied from the model; the build reads the model:` and under it a table `| Object | Fields | Links |`, one row per class in the schema's order:
   - **Fields**: each data property of the class, `name: type (bounds)`, comma-separated. Type: the schema's `DataPropertyRange`, else the shape's `sh:datatype`. Bounds, `; `-separated, from the property's shape: `required` (`sh:minCount` 1 or more), `one of A / B` (`sh:in`), `length ≥ N`, `length ≤ N` (`sh:minLength`, `sh:maxLength`), `≥ N`, `≤ N`, `> N`, `< N` (`sh:minInclusive`, `sh:maxInclusive`, `sh:minExclusive`, `sh:maxExclusive`).
   - **Links**: each object property of the class, `name → Target (to-one)` when its shape has `sh:maxCount 1` or the schema declares it functional, `(to-many)` otherwise; `required` as for a field: `(to-one; required)`.
   - A type, bound or target the model does not give is left out, never guessed; a cell with no entry is `—`. A pattern and any other constraint stay in the model.
   - **This listing is the only copy.** The genome's Data model objects table and a solution's project SDDs never repeat it, and the build reads the model, never the listing.

<!--skill-flavor:listing-check:start-->
   Copy the table the first command prints (no `.ttl` shipped: leave its path out), then check every SDD that holds the section, after each write of it and whenever the model changes:

   ```bash
   node "<SKILL_DIR>/scripts/data-model-check.mjs" --print "<SCHEMA_OFN_PATH>" "<CONSTRAINTS_TTL_PATH>"
   node "<SKILL_DIR>/scripts/data-model-check.mjs" "<SDD_PATH>"
   ```

   Each `FAIL:` line quotes the entry as the model gives it: repair the listing, never the model, and run it again until it prints `OK`. The genome's strict check runs the same comparison on the SDD its `Designed in:` line links.
<!--skill-flavor:listing-check:end-->
