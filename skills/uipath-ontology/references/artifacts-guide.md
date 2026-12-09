# Ontology Artifacts Guide

The skill writes the ontology's artifact files into `WORKDIR` and attaches them to the Ontology resource with `uip ont files add`. The CLI packages them into the deployable zip. This guide lists the files, their types and how many of each the ontology takes.

| File | Artifact type | Media type | Count |
|---|---|---|---|
| `{name}.ofn` | `schema` | `text/owl-functional` | exactly 1 |
| `{name}-constraints[-{area}].ttl` | `constraints` | `text/turtle` | 0+ (optional) |
| `{name}-mapping.yarrrml.yml` | `mapping` | `application/yaml` | exactly 1 |
| `{name}-summary.json` | `summary` | `application/json` | 0..1 |
| `{name}-context.json` | `context` | `application/json` | 0..1 |

`{name}` is the Ontology resource name, verbatim, in every file name and every IRI.

Constraints are optional. The ontology service stores a SHACL file without using it, so write one only when the user supplies one or asks for it. Required, range and value-list rules go in the schema's `rdfs:comment` text.

Per-file format rules:

| Artifact | Guide |
|---|---|
| `schema` | [owl-patterns-guide.md](owl-patterns-guide.md) |
| `constraints` | [shacl-patterns-guide.md](shacl-patterns-guide.md) |
| `mapping` | [mapping-yarrrml-guide.md](mapping-yarrrml-guide.md) |
| `summary`, `context` | [summary-context-guide.md](summary-context-guide.md) |

Check one file at a time with `uip ont artifacts check <PATH>`. The file name decides the type, as in `uip ont files add`; pass `--type` only for a `.json` name that ends in neither `-summary` nor `-context`. That check is offline. Whole-ontology validation (`uip ont validate --local`) calls the ontology service and needs `uip login`.

## Operation metadata

Operations are typed from the schema and the mapping alone. The schema carries each field's type, required flag, allowed values, lengths and the `ont:` annotations (filter, sort, group, aggregate, writable); the mapping carries each class's one source, its `s` record identity and, optionally, its `operations`. Write the annotations and axioms only where an operation or the user's data rules need them: [operations-guide.md](operations-guide.md#what-each-operation-needs-from-the-schema-and-mapping), [owl-patterns-guide.md](owl-patterns-guide.md#field-metadata-for-operations).

## Write order

1. Schema (`{name}.ofn`): classes, properties, labels and comments.
2. Mapping (`{name}-mapping.yarrrml.yml`): one block per class, with one source over the local entity and an `s` record identity, using the entity and field names exactly as created.
3. Summary and context, only when they add value.
4. Constraints (`{name}-constraints.ttl`), only when supplied or asked for: one shape per rule, over terms the schema declares.

Every term in a later file must exist in the schema.

## Files the skill does not own

- `operations/` inside the zip holds the operations as `.ts` sources (`operations/<name>.ts`), compiled by the ontology service when the solution is deployed. The CLI copies them from the `.ts` sources the skill authors under `.ontology-operations/` ([operations-guide.md](operations-guide.md)); never write into it. It is empty until the user asks for operations.
- The CLI writes `ontology.json` and the zip. The skill never builds, reads or edits either one.

## Entity-backed facts

- The mapping links a class to its entity by name only (`table: <EntityName>`). The service resolves the name in the deployment folder at install.
- System fields are `Id`, `CreateTime`, `UpdateTime`, `CreatedBy` and `UpdatedBy`. Never model them as domain properties. `$(Id)` is the default record identity in `s`; a business column (with `ont:filter` `eq` on its field) replaces it where an operation writes one record ([mapping-yarrrml-guide.md](mapping-yarrrml-guide.md#subject-template-s)).
- A relationship is one `RELATIONSHIP` field on the referencing entity. The mapping joins it with `equal(str1=$(customer), str2=$(Id))`.
- A choice-set field is mapped by value name (text), and the schema comment lists its values in this exact form: `Values of choice set <CHOICE_SET>: 'A' | 'B' | 'C' (case-sensitive; copy exactly).` Each value is in single quotes and the separator is ` | `, never a comma list or bare names (a constraints file, when written, lists them with `sh:in`).

## Do not

- Write business rules, functions or actions into any artifact. The ontology describes data only: classes, properties, constraints and mappings.
- Write a Data Fabric identifier of any kind into an artifact. Reference entities, fields and choice sets by name.
- Put a `.txt` or manifest file in the artifact set. The summary is JSON.
