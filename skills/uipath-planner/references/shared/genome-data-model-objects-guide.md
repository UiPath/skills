# Genome Data Model Objects — the Platform Dependencies table's data rows

Read when a genome's Platform Dependencies hold a **Data model objects** table ([genome-format-guide.md](genome-format-guide.md)).

**Columns:** Object · Source of record · Fields · Links · Written by · Read by · Existing.

**The data model decides.** Rows are objects of the process's data layer, which `uipath-ontology`'s Data-model mode maps N:M onto Data Fabric entities at build. An `Ontology: <SCHEMA_OFN_PATH> · <CONSTRAINTS_TTL_PATH>` line under the table (relative to the genome; `.ttl` when shipped) names the model the build hands to `uipath-ontology`'s Data-model mode. With it the table has no Fields and Links columns: both stay in the model. Without it, `UiPath` is native, any other source federated, and Fields (`name: type`) and Links (`field → object`, to-one or to-many) are what the build creates. Source of record: `UiPath` (never `UiPath Data Fabric`), the connector's catalog name, `<CONNECTOR> (<SYSTEM>)` for a system name, or `pending` (builds nothing; an Open Decision); never a connection, object or field. Existing: `—`, or the name of the tenant entity the build reuses for the object instead of creating one, copied from the SDD; nothing else in the cell. Extracted genomes: from the deployed entity, no `Ontology:` line.
