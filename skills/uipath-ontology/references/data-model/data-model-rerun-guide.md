# Data Model Rerun Guide — a second run over a model already generated

Read this **before phase 1** of [data-model-pipeline-guide.md](data-model-pipeline-guide.md) whenever a `<MODEL_NAME>-ledger.json` already sits beside the `.ofn`. It also covers resuming a run that failed partway. The phase contracts, the artifact shapes and the hard constraints stay in the pipeline guide.

A rerun is the dangerous half of this pipeline. The entities live in the tenant folder, and the solution holds an imported copy of each. A rerun **updates an existing entity in place**, so its id and every reference to it survive, and then refreshes the imported copy. It never deletes and recreates an entity to apply a change. A field added or re-added gets its column name from the platform, so every changed entity's columns are read back again.

**Native entities: additive only.** A native entity keeps its records, so it is never deleted to apply a change. A new native entity goes through the compiler; a new field on an existing native entity is an `addFields` update (§ The procedure step 6). A changed type, a removed field or a removed entity is **not applied by a rerun**: it is an exception naming the change, for the Developer to approve as its own step, because it loses data.

**Federated entities: updated by delta.** A federated entity holds no records, only a view over its sources, so a field or source removed loses nothing but the column. Each change is a delta on the existing entity (§ The procedure step 6), never a delete and a recreate.

**A rerun is not a fresh run in a cleaned tree.** Deleting the artifacts loses the identity map and the ledger, and with the ledger goes every record of what was chosen over what — so the run re-asks every question a person already answered, and silently re-proposes the binding they overruled.

## The identity map

The entity id in the state file carries an entity's identity on the tenant across a rerun, because an update keeps it. Everything else that carries identity is on disk:

| Identity | Held by | Why it must survive |
|---|---|---|
| what the previous pack was | `<MODEL_NAME>-pack.json` | its `run`, its input hashes and every artifact's hash. It is how a rerun tells *the `.ofn` changed* from *the tenant changed* before it reads a single record, and the new run's `supersedes` names its `run` |
| cell → group | the partition manifest's group records, by `grp:` id, each naming its `cells` | a regenerated partition that cuts differently silently moves properties between entities |
| which groups rest on process context | each group record's `usage`, and `<MODEL_NAME>-usage.json` | a rerun handed no profile must not read that as a profile with no rows (§ The procedure step 1) |
| group → entity name | the group record's `entityName` | `table:` in the target mapping names it, and so does the caller's Data model objects row (a genome's) |
| class → cells | the source YARRRML block keys, `<Class>__<Object>`, which are the `cell:` ids | the key is the cell, so a block that keeps its key keeps its bindings and its hand edits |
| entity → body and id | the approved manifest and `<MODEL_NAME>-plan.json`, keyed by entity name; `<MODEL_NAME>-state.json`'s ids | the body is the record of what was asked for, against which the read-back and the resource file are diffed — the resource after parsing its stringified document, never as raw text (emission guide phase 5 § What the CLI adds). The id is what every update and every re-import names. A manifest entity that resolves to no partition group, or to a group whose `entityName` differs, is the naming fault rather than a silent re-link |
| decision, exception and resolution ids | the ledger | `D<n>` / `E<n>` / `R<n>` are never reused or renumbered, across runs included |

Those seven are the identity map. Keep all seven or the rerun is a first run.

**Every id in the pack is content-derived** (pipeline guide § Ids), so a rerun that finds the same thing mints the same id with no coordination between the runs, and a diff is a comparison of id sets rather than of file positions. Two ids do change when the subject looks the same, and both are real changes this guide already handles: a connection renamed on the tenant re-keys its `con:` and every `obj:` and `fld:` under it (§ The procedure step 1), and an entity renamed re-keys its `grp:` and `ent:`, so the diff reads a rename as a removal plus an addition (§ The three diff classes).

## The three diff classes

Compute the diff per entity — the new manifest against the committed one, matched on entity name — and classify every change before applying any. The class says **how it is applied** and what else has to change:

| Class | What changed | How it is applied, and what it costs |
|---|---|---|
| **additive** | a new entity, a new block, a field or a source added to an existing entity | a new entity through the compiler; on an existing entity, an `addFields`, `addExternalFields` or `addExternalSources` delta. Downstream, only the target mapping's new `po:` rows change |
| **type change** | a property's `sh:datatype` changed, or the connector now declares a different type for a bound field | native: an exception (the opening of this guide). Federated: the connector decides the type, so the field is removed and added again in one delta, and its column may come back renamed. **Every `po:` pair over that column is re-authored**, and a reconciliation row becomes an agreement row or the reverse — rerun the agreement rule for that cell ([data-model-check-guide.md § The agreement rule](data-model-check-guide.md)) |
| **removal** | a class, a cell, a field or a whole entity gone from the new partition | native: an exception. Federated: a `removeExternalFields` or `removeExternalSources` delta, or the entity deleted, each with the Developer's approval. The manifest entry, the imported resource and the source and target blocks go with it |

**An access-path group is additive when it arrives and a removal when it goes, with one difference downstream.** Its classes' blocks move to or from the access-path entity, and every link with one of them at an end is realized again ([data-model-mapping-guide.md § A class with an entity of its own](data-model-mapping-guide.md#a-class-with-an-entity-of-its-own)): a fold becomes a join between entities or the reverse, a link between two spokes gains or loses its realization, and a join to or from a third entity changes the column on the class's side. A change in the bindings over the group's table changes which classes it carries, and each class it gains or loses moves the same way. It can also change which class names the group, and that is a rename (below). So more than new `po:` rows change. A `use:` row gone from a handed-over profile, with no other row keeping its group, makes the group a removal: its entity is deleted only with the Developer's approval.

**An entity renamed reads as a removal plus an addition.** `grp:` and `ent:` both carry the entity name, so a new name is a new id on both, and the diff reports the old id gone and a new one arrived rather than one entity changed. That is the correct reading — the rename changes `table:` in the target mapping and the caller's Data model objects row — and phase 4's decision carrying the old name in `over` is what ties the two ids together.

**A removal nobody asked for is an exception, not a removal.** Discovery failure looks exactly like a dropped class: a connector outside the allow-list, a connection that stopped returning an object, a field renamed upstream. Before removing anything, check the removal against the model — a class still in the `.ofn` whose cells vanished is a discovery finding, and the exception names which.

**A display name changed on its own is an exception.** On a federated entity, an update that carries only `displayName` can fail. Report its output verbatim as the exception; never delete and recreate the entity to rename it.

## The procedure

0. **Retry every deferral before anything else.** For each `R<n>` with `deferredOn` (ledger guide § The ledger rule 7), with no later row that settles its `E<n>`, put the held records back into the manifest and run what the exception stopped at, on its own: the held entity's step through the compiler in the tenant folder, without `--solution` (step 6 imports it with the rest), or the check that wrote it. If it now succeeds, append a decision naming the `R<n>` and the tool version it succeeded on, and the records rejoin the run. If it still fails, append a new exception citing the old `E<n>` and the same issue in `needs`, with the output verbatim; it goes to the Developer like any other.
1. **Read the pack manifest, then the ledger, then re-check the bootstrap.** The manifest says what the previous run was and which inputs it ran against; re-hash the `.ofn` and the constraints `.ttl` against its `inputs` before anything else, because an unchanged input means every difference found later came from the tenant. Re-hash the usage profile against its `artifacts` entry too: it is the third thing that can change with no edit to the model. A rerun handed a profile writes it over the committed one and diffs the rows by `use:` id: a row keeps its committed id while its component, class and `with` set are unchanged (usage-profile guide § The usage profile at the bootstrap), so a changed row is one whose access or evidence moved, and a row whose `with` set changed is one row gone and one added. The row diff goes to the Developer at the review as its own item, rows added, gone and changed, so a profile that shrank is seen before any group is proposed for removal. A rerun handed none keeps the committed file and applies it as it stands: no profile on a rerun is not a profile with no rows.
   Then mint this run's `run` id with `supersedes` naming the previous one. Open exceptions from the previous run are still open — an exception is open while no `R<n>` closes it, computed from the ledger, and a rerun does not clear them, except a join-check exception step 4 closes because the check no longer raises it; any other question a person did not answer is not answered by asking the tenant again. The bootstrap is re-checked, never re-run: the solution must still be there, and so must every connection resource the source YARRRML's `connection:` keys name, which phase 5's import added (pipeline guide § Bootstrap). A connection **renamed on the tenant** since the first run is the case to watch — the imported resource keeps the old name. Re-key every `connection:` that named the old one, as a decision carrying both names, and refresh every entity that uses the connection (step 6). Then check that the connection resource carries the new name; one that still carries the old name is an exception. The rename also re-keys that connection's `con:` id and every `obj:` and `fld:` under it, and the connection record's unchanged `connectionId` is what proves it is the same connection.
2. **Re-run phases 1 and 2 in full.** Never reuse a discovery record from an earlier run: the tenant is the one input that changes with nobody editing a file. Write the new record to the same path — the old one is in git.
3. **Diff the new discovery record against the committed one** before touching correspondence. Fields gone, types changed, a primary key that disappeared: each is a finding, and a disappeared key is a hard stop for every class bound to that object, the same as on a first run.
4. **Re-propose correspondence only for the cells the diff touched.** A cell whose object, key and fields are unchanged keeps its block, its hand edits and its `R<n>` resolution comments (§ The merge rule). **Re-run every join check** of the committed `<MODEL_NAME>-joins.json` ([data-model-correspondence-guide.md § Join feasibility](data-model-correspondence-guide.md#join-feasibility)), whether or not its cells changed: the tenant's rows change with nobody editing a file. Write the new records to the same path. An open exception whose `subject` names a `jn:`, and that the check no longer raises because the join's verdict is now `pass`, is closed by a resolution the run appends: `phase` `3`, `subject` the `jn:`, `closes` the `E<n>`, `decided` the `jn:` id, the pair as bound, which now passes, `why` naming the new record and the rule it passed under. It is the one resolution a run writes without a person, because the question the exception asked is no longer asked. A join whose verdict is still `fail` or `review` keeps its open `E<n>` in its record's `exception` and writes no new one.
5. **Re-run phase 4 and compare the new partition against the manifest.** A group whose boundary moved is a decision with the old boundary in `Over`. A group whose `Forcing signal` is filled did not move by choice — if the new partition moves it, the forcing signal changed, and that is the finding to report rather than the cut to take. A group whose signal is `independent consumption` moves with its `usage` rows, or with the default cover or the source YARRRML bindings its conditions read; either way the move is reported, never taken silently.
6. **Classify every entity change** (§ The three diff classes), then apply it once the Developer approved the new manifest, in this order. Leave the unchanged entities alone.
   1. **Update each changed existing entity.** Delegate to `uipath-platform` the update of entity `<ENTITY_ID>` in folder `<FOLDER_KEY>` with the delta the class names: `addFields` for a native entity; `addExternalFields`, `addExternalSources` with its `joins`, `removeExternalFields`, `removeExternalSources`, `updateSourceJoin` or `replaceJoins` for a federated one. The id comes from the state file. Removing a field or a source, and `replaceJoins`, are destructive and need the Developer's approval and a reason. A removed federated entity is deleted the same way, by its id. Without `uipath-platform`, stop with an open item naming each delta.
   2. **Compile and apply the new manifest** through the compiler as on a first run (`plan`, then `apply --folder-key <FOLDER_KEY> --solution <SOLUTION_DIR>`), with the **same state file** (emission guide phase 5). It creates only the new entities and choice sets, reads every entity back against its new body, and stops on any difference. A difference on an updated entity means the update did not land as planned: report it as an exception and do not import.
   3. **Refresh the imported copy of every entity updated in step 1.** The compiler's import reports `Unchanged` for an entity already in the solution and leaves its resource file as it was, so the solution would deploy the old definition. Delegate the refresh to `uipath-solution`: remove the resource from the solution, then import it again by the same cloud key. Never refresh it with `uip solution resources edit <KEY> --source remote --force` or a second `add`: only the remove and the add rewrite the definition. Then check that the resource file carries the change. Without `uipath-solution`, stop with an open item naming each stale resource.
   4. **Remove the imported copy of every deleted entity** from the solution the same way, by delegation to `uipath-solution`.
7. **Read the column names back for every entity updated or created** ([data-model-mapping-guide.md § Column names](data-model-mapping-guide.md)): `result.json`'s `readBack` columns from step 6.2. A field added or re-added takes its name from the platform, and the collision rename can give it a different name from the one it had — a target mapping carried over unchanged is then wrong in exactly those places.
8. **Re-run phase 7 over the whole set**, not only the changed entities, and rewrite the access contract with it. The cross-file checks are over the file, so one changed block is a new result for the file.
9. **Append to the ledger, and rewrite the pack manifest.** Never renumber and **never rewrite any row** — close an exception by appending its `R<n>`; there is no state cell to flip (ledger guide § The ledger rule 2). The manifest is the one artifact a phase rewrites: refresh every hash it touched, including the ledger's, which changes under every phase.

The compiler has no update step: its `apply` skips a step its state file records as created, so the change to an existing entity is step 6.1's, and the compiler's read-back in step 6.2 is what proves it. Never edit `plan.json` or the state file. **A delete is a federated entity's only, and only with the Developer's approval of the new manifest** — a native entity is never deleted by a rerun (the opening of this guide).

## The merge rule

The source YARRRML is committed, hand-editable and regenerated by a rerun. Three cases:

| The new run | The committed file | Rule |
|---|---|---|
| proposes the same binding | unchanged | rewrite freely |
| proposes a different binding | carries a hand edit, or an `R<n>` resolution comment on that block | **the committed file wins.** Keep the block, and write a decision naming what the run would have proposed and why it was not taken. A resolution comment is a person's answer to an exception; regenerating over it asks the same question twice |
| proposes nothing for the block | the block exists | the removal case of § The three diff classes — check it against the model before deleting |

A hand edit is recognised by the `R<n>` comment a resolution wrote, or by a diff against the previous generated file in git. The manifest's phase-3 hash settles the cheaper half of that question first: a committed file whose `sha256` still matches what the previous run recorded was not edited at all. Nothing else marks one, so **a run that cannot diff the previous generation treats every block as hand-edited** and proposes rather than rewrites.

What the file is authoritative for does not change on a rerun: bindings, subject keys, field names and discovered types are its, and the declared constraints stay in SHACL and are read from the typed model, which phases 6 and 7 read rather than re-parsing the `.ttl` ([federated-source-mapping-guide.md § What this file is, and what reads it](federated-source-mapping-guide.md)).

## Resuming a failed run

Phase 5 writes N entities in N calls and nothing rolls back (emission guide phase 5 § Stops). Recover from the tree rather than from memory:

1. **List what exists.** The state file names every entity and choice set created in the folder, by id; `result.json`'s `imported` names what reached the solution; the plan is the full set that was asked for. The difference is what is left to create or import. The manifest's phase-5 list says which resource files this run wrote and with what hash, so a file the manifest does not carry was left by an earlier run.
2. **Resume `apply` with the same state file.** It skips every step it records as created, reads every entity back again, and imports the whole set; an import of a resource already in the solution reports `Unchanged`. Nothing needs checking by hand first.
3. **A name the folder already holds that the state file does not** is an entity created by a run that stopped before it saved the id. It is an exception naming the entity, for the Developer: never delete it to make room, and never write its id into the state file by hand.
4. **Do not delete the entities that succeeded.** Deleting costs the column names phase 6 already read back, and a new create may name them differently (§ The procedure step 7).
5. **Close the exception** the failed step wrote, with an `R<n>` row naming what the resume created or imported.

## Registration and packaging

After phase 5 the entities exist in the tenant folder, and the solution holds an imported copy of each, which a deploy creates in another folder or tenant. The import writes each resource file; a file copied under `resources/` by hand is no resource, so **never assert that a file under `resources/` is a registered resource**.

When the run is asked to put the entities in another folder or tenant, hand the solution to `uipath-solution`, which owns its lifecycle, in this order:

1. Refresh the solution's resources, then pack it: a dry run first, then the package.
2. Publish the package.
3. Deploy it into the folder the user names, and wait for its status to show the install succeeded and the deployment active.
4. Check the entities on the tenant: list the entities of the deployed folder by its key, every entity of the manifest present with its lane, and one record read of each federated entity through its connection. Only this read proves the entities exist; a successful deploy alone does not.

Without that request, nothing leaves the machine: pack, publish and deploy are open items for the target environment, handed back to the caller (a genome build lists them with its open items). List one more open item with them until a deploy has shown it: check that each deployed component reads the entities of the folder the deploy created them in, not the build folder's.

**What packs is settled, even though packing is not this pipeline's.** The solution carries **entity, choice-set and connection resources only**; no ontology resource is created ([data-model-pipeline-guide.md § Artifacts](data-model-pipeline-guide.md)). A previous run's ontology resource still sitting in the solution is a finding.

## Anti-patterns

1. **Deleting the artifacts to get a clean run.** The committed artifacts and the pack manifest are the identity map; without them every resolved question is asked again (§ The identity map).
2. **Reusing the previous discovery record.** The tenant changes with no file edit, so a rerun that skips phase 2 is checking last week's schema (§ The procedure step 2).
3. **Taking a removal at face value.** A vanished cell is a discovery finding until the model says otherwise (§ The three diff classes).
4. **Regenerating over a resolution comment.** It re-asks a question a person already answered, and the second answer is the pipeline's guess (§ The merge rule).
5. **Carrying the target mapping over an update unchanged.** A field added or re-added takes its column name from the platform, so it can come back renamed (§ The procedure step 7).
6. **Renumbering ledger ids** so the new run reads cleanly, or editing a written row — including reintroducing a state cell so an exception can be closed in place. The ids are the only cross-run identity a person can cite, and a resolution is its own row (ledger guide § The ledger).
7. **Deleting the entities that succeeded** in order to restart phase 5 from zero (§ Resuming a failed run).
8. **Claiming the entities exist because the files are under `resources/`** (§ Registration and packaging).
9. **Starting a rerun without re-hashing the inputs** against the previous manifest. An unchanged `.ofn` and usage profile mean every difference the run finds came from the tenant, which is the single most useful thing to know before reading a record (§ The procedure step 1).
10. **Deleting and recreating an entity to apply a change.** It changes the entity's id, which every reference and the imported copy name; update it in place (§ The procedure step 6).
11. **Trusting the import's `Unchanged` after an update.** The imported copy is still the old definition until it is removed and imported again (§ The procedure step 6.3).
