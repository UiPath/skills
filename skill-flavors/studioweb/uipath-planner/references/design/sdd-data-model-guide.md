<!--skill-flavor:listing-check:start-->
   Write the overview's table by reading the model's `.ofn` and `.ttl`, then do the data model listing check of [SKILL.md](../../SKILL.md) § Check on every SDD that holds the section, after each write of it and whenever the model changes: repair the SDD, never the model.
<!--skill-flavor:listing-check:end-->

<!--skill-flavor:entity-check:start-->
   Write what follows the `Objects used:` line by reading the two files beside the schema, then do the Data Fabric entities check of [SKILL.md](../../SKILL.md) § Check on every SDD that holds the section, after each write of it and once the build has created the entity set: repair the SDD, never the entity set. A result whose `failed` names a step stopped partway and counts as none. A created entity is one whose `entity <NAME>` step has an `id` under the result's `created` and columns under its `readBack`; a native entity's fields are the manifest's fields whose names are among those columns, and a federated entity's columns are the read-back's, each with its `externalField` and source object.
<!--skill-flavor:entity-check:end-->
