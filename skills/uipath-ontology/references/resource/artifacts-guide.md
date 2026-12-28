# Ontology Artifacts Guide

The skill writes the ontology's artifact files into `WORKDIR` and attaches them to the Ontology resource with `uip ont files add`. The CLI packages them into the deployable zip. This guide lists the files, their types and how many of each the ontology takes.

| File | Artifact type | Media type | Count |
|---|---|---|---|
| `{name}.ofn` | `schema` | `text/owl-functional` | exactly 1 |
| `{name}-shapes.ttl` | `constraints` | `text/turtle` | 0..1 (for operations) |
| `{name}-constraints[-{area}].ttl` | `constraints` | `text/turtle` | 0+ (optional) |
| `{name}-mapping.yarrrml.yml` | `mapping` | `application/yaml` | exactly 1 |
| `{name}-summary.json` | `summary` | `application/json` | 0..1 |
| `{name}-context.json` | `context` | `application/json` | 0..1 |
| `{name}.d.ts` | `types` | `text/typescript` | generated, 1 |

`{name}` is the Ontology resource name, verbatim, in every file name and every IRI.

Every `uip ont files add` to an ontology with a schema generates `{name}.d.ts` into the zip root from the schema, the shapes file and the mapping, and `files remove` of the `.ofn` removes it. The skill never writes, attaches or removes it: a `.d.ts` given to `files add` fails `ArtifactGenerated`, and a file the type generator cannot read fails `OntologySchemaInvalid`, `OntologyShapesInvalid` or `OntologyMappingInvalid`. The `uip ont operations` commands type their sources from it.

The shapes file is written when the user asks for operations. Other constraints are optional: the ontology service stores a SHACL file without using it, so write one only when the user supplies one or asks for it. Otherwise required, range and value-list rules go in the schema's `rdfs:comment` text.

Per-file format rules:

| Artifact | Guide |
|---|---|
| `schema` | [owl-patterns-guide.md](owl-patterns-guide.md) |
| `constraints` (the shapes file and others) | [shacl-patterns-guide.md](shacl-patterns-guide.md) |
| `mapping` | [mapping-yarrrml-guide.md](mapping-yarrrml-guide.md) |
| `summary`, `context` | [summary-context-guide.md](summary-context-guide.md) |

Check one file at a time with `uip ont artifacts check <PATH>`. The file name decides the type, as in `uip ont files add`; pass `--type` only for a `.json` name that ends in neither `-summary` nor `-context`. That check is offline. Whole-ontology validation (`uip ont validate --local`) calls the ontology service and needs `uip login`.

## Operation metadata

Three files state what an operation may do. The schema declares the objects and fields. The shapes file gives each field its type, required flag (`sh:minCount`), allowed values (`sh:in`), lengths, range and the `ont:` terms (filter, required, sort, group, aggregate, writable). The mapping gives each object its key, the field that reads the column `s` names, and its writes (`operations`). Write them only where an operation or the user's data rules need them: [operations-guide.md](operations-guide.md#what-the-types-come-from), [shacl-patterns-guide.md](shacl-patterns-guide.md#the-shapes-file), [mapping-yarrrml-guide.md](mapping-yarrrml-guide.md#keys-and-writes).

## Write order

1. Schema (`{name}.ofn`): classes, properties, labels and comments.
2. Mapping (`{name}-mapping.yarrrml.yml`): one block per class over the local entity, using the entity and field names exactly as created.
3. Summary and context, each only when the user supplies one or asks for one.
4. The shapes file (`{name}-shapes.ttl`), when the user asks for operations: one shape per class, over terms the schema declares.
5. Constraints (`{name}-constraints.ttl`), only when supplied or asked for: one shape per rule, over terms the schema declares.

Every term in a later file must exist in the schema.

## Files the skill does not own

- `operations/` inside the zip holds one `operations/<name>.ts` source per operation, compiled by the ontology service at install with the kind its `ontology.json` entry registers. Each entry lists `fileName`, `name`, `kind` (`READ` or `WRITE`), the optional `label` and `description`, `sizeBytes` and `checksum`; `uip ont operations create` and `update` write them, and `uip ont files add` copies each source from the ones the skill authors under `ontology/<name>/operations/` ([operations-guide.md](operations-guide.md)). Never write into the zip or `ontology.json`. It is empty until the user asks for operations.
- `{name}.d.ts` is generated; see above.
- The CLI writes `ontology.json` and the zip. The skill never builds, reads or edits either one.

## Entity-backed facts

- The mapping links a class to its entity by name only (`table: <EntityName>`). The service resolves the name in the deployment folder at install.
- System fields are `Id`, `CreateTime`, `UpdateTime`, `CreatedBy` and `UpdatedBy`. Never model them as domain properties, except `Id` as the key field of an object an operation writes ([mapping-yarrrml-guide.md](mapping-yarrrml-guide.md#keys-and-writes)). `$(Id)` is the subject key.
- A relationship is one `RELATIONSHIP` field on the referencing entity. The mapping joins it with `equal(str1=$(customer), str2=$(Id))`.
- A choice-set field is mapped by value name (`xsd:string`), and the schema comment lists its values in this exact form: `Values of choice set <CHOICE_SET>: 'A' | 'B' | 'C' (case-sensitive; copy exactly).` Each value is in single quotes and the separator is ` | `, never a comma list or bare names (a constraints file, when written, lists them with `sh:in`).

## Do not

- Write business rules, functions or actions into any artifact. The ontology describes data only: classes, properties, constraints and mappings.
- Write a Data Fabric identifier of any kind into an artifact. Reference entities, fields and choice sets by name.
- Put a `.txt` or manifest file in the artifact set. The summary is JSON.
