# Genome Data Model Objects — the Platform Dependencies table's data rows

Read when a genome's Platform Dependencies hold a **Data model objects** table ([genome-format-guide.md](genome-format-guide.md)).

**Columns:** Object · Source of record · Fields · Links · Written by · Read by · Existing.

**The data model decides.** Rows are objects of the process's data layer, which `uipath-ontology`'s Data-model mode maps N:M onto Data Fabric entities at build. An `Ontology: <SCHEMA_OFN_PATH> · <CONSTRAINTS_TTL_PATH>` line under the table (relative to the genome; `.ttl` when shipped) names the model the build hands to `uipath-ontology`'s Data-model mode. With it the rows are the model's classes, each under its local name in the `.ofn` (`PurchaseRequisition`, never its label `Purchase requisition`), and the table has no Fields and Links columns: both stay in the model. Without it, `UiPath` is native, any other source federated, and Fields (`name: type`) and Links (`field → object`, to-one or to-many) are what the build creates. Source of record: `UiPath` (never `UiPath Data Fabric`), the connector's catalog name, `<CONNECTOR> (<SYSTEM>)` for a system name, or `pending` (builds nothing; an Open Decision); never a connection, object or field. Existing: `—`, or the name of the tenant entity the build reuses for the object instead of creating one, copied from the SDD; nothing else in the cell. Extracted genomes: from the deployed entity, no `Ontology:` line.

## Data model use

`### Data model use`, the kind after Data model objects. Write it under every Data model objects table that has an `Ontology:` line, and under no other. It says how each component uses each object, which the data model cannot say. The build hands its rows to `uipath-ontology`'s Data-model mode as the solution's usage profile.

**Columns:** Component · Object · Access · Extent · With.

1. **One row per component per object it uses.** A process genome's table covers every component of the process, and its component genomes carry none; a standalone component genome's covers that component.
2. **Component** is the component's name: in a process genome as the Components table gives it, in a component genome as its `# Genome:` heading gives it. **Object** is a row of the Data model objects table. In a process genome the component is named in that row's Written by or Read by, to match Access, and every component those cells name has its row.
3. **Access** is `read`, `write` or `read-write`.
4. **Extent** is `all` when the component reads records of the object as an entry point: a query or a list over the object, a trigger on it, a record it is handed by its key. It is `linked` when the component reads only records it reaches from a record of another object it reads. A component that does both takes `all`.
5. **With** names the objects the component reaches from this one, separated by commas, or `—`. It reaches an object when it reads that object's records through the link; using a link's key without reading the far records reaches nothing. Every `linked` row is reached: following With from one of the component's `all` rows arrives at its object.
6. **A reading the source does not state is marked.** Append `*[Inferred: D<n>]*` to the Extent cell ([genome-questions-guide.md § Ambiguity Marker](genome-questions-guide.md)); one entry, of the reading tier, may ask about several rows. A marked row is handed over and builds as an unmarked one does; what it changes is for `uipath-ontology`'s Data-model mode to decide and report at its review.
7. **Never an entity, table, connection or column name.** The table is in the model's terms, as the rows above it are.
