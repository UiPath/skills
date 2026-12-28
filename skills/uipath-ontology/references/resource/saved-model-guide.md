# Saved model

How Resource mode keeps the confirmed model ([resource-mode-guide.md](resource-mode-guide.md)): the file, its fields, and how a run resumes or updates from it.

The confirmed model lives in `<WORKDIR>/input/model.md`, the only file this skill writes besides the artifacts and `input/entities/`. Its first line is `CONFIRMED_THROUGH: <step>`: `concepts`, `properties` or `labels` while the `derive` verb confirms its tables, `model` once the whole model is confirmed (every verb), `built` once Stage 8 has packed. Below it, one `text` fenced block with these fields, filled as far as confirmed:

```text
ONTOLOGY_NAME: exact slug (unique per folder; the solution's own ontology is upgraded in place, a same-name ontology the solution does not own is a deploy conflict)
ONTOLOGY_IRI: https://ontology.uipath.com/{name}#
DISPLAY_NAME: optional; defaults to ONTOLOGY_NAME
DESCRIPTION: optional
WORKDIR: absolute path of the dedicated {name}/ artifact folder
SOLUTION_DIR: absolute path of the solution folder to create or update; entities and choice sets are authored there locally. Absent for the `draft` verb
CLASS_MAP: class -> entityName; names only, no ids
ENTITY_DEFINITIONS: entityName -> confirmed Data Fabric entity body, authored locally as is; names in place of ids (referenceEntityName, referenceFieldName default Id, choiceSetName)
CHOICE_SETS: choiceSetName -> [value names in order]
RELATIONSHIPS: [{ property, from, to, relationshipField, toColumn }] ([] when none); relationshipField is the RELATIONSHIP field on `from` (toColumn Id), or a plain column when `to` is federated
FEDERATED_SOURCES: entityName -> { sources: [ { connector: <connectorKey>, connectionName, object, fields } | { entityName, fields } ], joins: [ { source, relatedSource, sourceField, relatedField, sourceConnectionName, relatedConnectionName } ] } by name ({} when none); a join's sourceConnectionName/relatedConnectionName is the side's connectionName, or its entityName for a native source. A { entityName } source is a local entity in the same solution. fields entries are external field names or { source, name?, type?, direction?, searchable?, sortable?, requiredForRead? } (field options as in uipath-platform's federated entities). Each connectionName is imported into the solution with uip solution resources add --source remote --kind Connection --name '<connectionName>' --folder-path '<CONNECTION_FOLDER>'; no id is stored anywhere
MAPPING_STATUS: supplied | generate
DOMAIN_MODEL: confirmed classes, properties, relationships, constraints
ANNOTATIONS: confirmed labels, comments, synonyms, value domains, grain, class domains (groups): class -> domain label, and operation metadata: Class.field -> filter/required/sort/group/aggregate/writable values, and Class -> key field and writes (only when operations are asked)
```

`MAPPING_STATUS: supplied` means check and use the supplied mapping (the `rebuild` verb); `generate` means write it, and is invalid while a class-to-entity, field, join or identifier choice is ambiguous.

**Every change goes into the file first.** A fix after a failed step (a renamed entity after `NAME_RESERVED`, a class folded into a property after `XF-009`, a user's correction) is saved to `model.md` before the next command, so a retry or a new session starts from it.

**Update, not resume.** When `model.md` reads `CONFIRMED_THROUGH: built` and the user asks to change that ontology, follow [Updating an existing solution](resource-mode-guide.md#updating-an-existing-solution); do not offer to resume or start over.

**Resume.** When `WORKDIR` already holds `input/model.md` short of `built`, the folder is this skill's own earlier work. Show its `CONFIRMED_THROUGH` step and the confirmed tables or model, and ask whether to continue or start over; overwrite it only when the user starts over. A `model.md` with no `SOLUTION_DIR` is a `draft` run: continuing after `model` re-runs Stage 5 only. Otherwise continuing after `model` re-runs Stages 3–9: an existing `SOLUTION_DIR` is not created again, the duplicate check (Critical Rule 4) reuses the entities and choice sets already authored, and an ontology the solution already has (`uip ont get <Name> --local`) is not created again: `files add` replaces its files. A `WORKDIR` holding files but no `input/model.md` was not written by this skill: ask for another folder.
