# Data Model Emission Guide — phase 5, creating the entity set

Phase 5 of [data-model-pipeline-guide.md](data-model-pipeline-guide.md): create every entity of the approved manifest through `uipath-platform`'s compiler, and diff what the platform built. Read it once the Developer has approved the manifest. The principles and hard constraints stay in the pipeline guide, and the ledger rules in [data-model-ledger-guide.md](data-model-ledger-guide.md).

## Phase 5 — Create the entity set

**Responsibility.** Create every entity of the approved manifest, both lanes, in the tenant folder through the compiler, then import each into the solution. Nothing is created by hand.

**The imported entity, choice-set and connection resources are the whole of what the solution packs and deploys.** No artifact of phases 1–4, 6 or 7 ships. Taking them to another tenant: [data-model-rerun-guide.md § Registration and packaging](data-model-rerun-guide.md#registration-and-packaging).

**Handoff.** `<MODEL_NAME>-plan.json`, `<MODEL_NAME>-result.json` and `<MODEL_NAME>-state.json`, plus the resource files the import writes. Never hand-write a resource file.

**The folder.** The caller's tenant folder (a genome's Platform resources answer), else the one the user names. A caller hands over a folder that exists. Resolve its key through `uipath-platform`. A folder that does not resolve stops phase 5 with an exception with an empty `subject`, the folder named in `needs`, `blocks` `<MODEL_NAME>-result.json` and `<MODEL_NAME>-state.json`, and `recommends` creating it; the Developer's resolution either has it created through `uipath-platform` or names the folder to use. The pipeline never picks another folder on its own. A caller that allows no tenant writes (a genome's None) names no folder: phase 5 stops with an open item handing over the approved manifest. With no caller, use the folder the Developer named at phase 2's gate 3, else ask the Developer before `apply`; a run with no Developer to ask stops the same way.

**The compiler is `uipath-platform`'s.** Delegate to `uipath-platform` the creation of an approved entity set from one manifest (its entity-set compiler: `plan`, then `apply --folder-key <FOLDER_KEY> --solution <SOLUTION_DIR>`), with these paths: the manifest, the ledger `<MODEL_NAME>-ledger.json` for `plan`'s `--ledger`, `<MODEL_NAME>-plan.json`, `<MODEL_NAME>-state.json`, and `<MODEL_NAME>-result.json` beside the `.ofn`. `plan` refuses every exception the manifest cites that no resolution closes; that refusal goes back to the review, never to an edit of `decisions`. Never run the compiler's script by path from this skill — not here, and not for the review's compile, which is this same delegation (partition guide § The Developer review). Without `uipath-platform` the phase stops: record an open item handing over the approved manifest, and continue with nothing that needs an entity.

**What each step of the plan is.** One `uip df` create per choice set and per entity, in dependency order — choice sets, then natives with each relationship target first, then federated entities — with `body` exactly what `uip df entities create --file` takes. `body` passes through **unchanged** — no enrichment, no reshaping, no keys of the pipeline's own; every pipeline key, the `decisions` included, sits beside `body`, never inside it. A connector source's `connectionId` is the connection record's `connectionId` from phase 2, and `connection` its name.

**Before `apply`, two checks.** The plan's `refused` is empty (else fix the manifest and `plan` again — never edit the plan), and the folder key resolves.

**A refusal by `plan` goes back to the Developer.** Exit 2 creates nothing, and `refused` lists the gates the manifest breaks. Write one exception per refusal, naming the gate and quoting the compiler's message, with a recommended fix. A fix that changes a name, a display name, a field or a type changes the approved manifest. Put it to the Developer and stay at phase 5 until they choose; their answer is the resolution row. Only a fix that changes no decision, such as a misspelled key, is made without asking. Never rename, drop or retype to get past a gate.

**A refused name gets a proposed rename, whoever refused it.** The compiler's name gates mirror the platform's rules and can miss one, so `create` may refuse a name that `plan` passed (`NAME_RESERVED: Entity name 'Event' is a reserved C# or VB keyword`); that `apply` failure is handled the same way. A name the folder already holds that this run's state did not create is refused the same way. Never overwrite it, and never reuse it unless the partition manifest's `reused` names it ([data-model-partition-guide.md § Reused entities](data-model-partition-guide.md#reused-entities)). The exception carries:

1. **the refused name and the message**, quoted as the compiler or the platform gave it;
2. **one recommended rename**, qualified by the concept that owns it, so it stays domain-specific (`Event` → `ClubEvent`, `Type` → `CardType`, `Version` → `DocumentVersion`), never a suffix or a number (`Event1`, `EventEntity`), and checked against every gate and against the folder's other names before it is proposed;
3. **what does not change:** the model's IRI stays in `realizes` and `property`, so only the entity, field or choice-set name moves. A rename of an entity also renames the relationship targets and choice sets that carry its name, and the exception lists them.

The Developer's choice is the resolution row. Apply it to `entities.json`, run `plan` again, and resume `apply` with the same state file.

**After `apply`.** Exit 0: every step created, every read-back matched, every resource imported. Exit 1: report `result.json`'s `failed` or `readBack` differences as they are, as an exception naming the step (an import failure's step ends in `import`); a read-back difference stops the run before anything is imported. Rerun `apply` with the same state file only after the cause is fixed — it skips what exists and imports again. Exit 2: the plan was refused or does not match the target. Never retry a step the platform marked `RetryWillNotFix`.

**The import.** `--solution` imports every created resource by its key, in plan order, after the read-back. Each brings its dependencies: a native its choice sets and relationship targets, a federated entity its native sources and its connections, each connection under the tenant connection's own name. The import writes the solution's resource files and creates nothing on the tenant.

Rules on a federated body:

1. **Bodies name ids.** A connector source is `connectionId` + `object` + `fields`; a native source is `entityId` + `folderKey` + `fields`. Each join names its sides as `sourceConnectionId` and `relatedConnectionId`: a connection id, or a native side's entity id. The tenant lane, its allow-list gate and everything else `uip df entities` accepts are `uipath-platform`'s.
2. **The primary is never declared.** It is derived as the source every join starts from. A single-source entity carries no `joins`; a multi-source entity gives **every** join the same `source`.
3. **The join type is hard-coded `LeftJoin`.** A NULL key generates no term, so the triple is skipped rather than minting a bogus IRI — spec-level, unverified against the service, so record it as a touch point rather than relying on it.
4. **Sources and joins are settled before the first create**, alongside the field types of pipeline guide § Principles rule 7. A change after create is a rerun's ([data-model-rerun-guide.md § The procedure](data-model-rerun-guide.md#the-procedure) step 6).
5. **No `RELATIONSHIP` fields.** A federated entity cannot be the target of one, so every reference stays a plain column for the mapping to join on.

Two preconditions of a federated create, each of which fails it if unmet:

1. **A connector source needs a live login.** The connector's field metadata comes from the connection. **Federated field types are not the pipeline's to set** — the command reads them from the connection, and SHACL's types feed the reconciliation instead. Native field types are the manifest's.
2. **The login must reach the connection by its id.** A connection id the login cannot read fails the create with HTTP 404 (`Connection [...] is invalid or you do not have access`); re-resolve it at phase 2, never by name here.

### What the CLI adds, and why the diff is the point

The imported resource file is not the plan step's body. For a federated entity the platform fills in what the body does not carry:

| Added | Read from | Recorded as |
|---|---|---|
| each field's type, as a SQL type | the connection, through the create body's `EntityFieldDataType` | `Fields[].SqlType.{Name,LengthLimit,DecimalPrecision}` ([data-model-check-guide.md § The vocabulary bridge](data-model-check-guide.md)) |
| each field's derived internal column name | the external field name ([data-model-mapping-guide.md § Column names](data-model-mapping-guide.md)) | `Fields[].Name` |
| the connection's element instance, connector and folder, per source | the connection | each source's `ExternalConnectionDetail.{ElementInstanceId,ConnectorKey,FolderKey}` beside its `ConnectionId` |
| `type: "federated"` | the command | the resource wrapper |
| the dependencies list | the sources | **`[{"kind":"connection","name":"<CONNECTION_NAME>"}]` — by name, not by key.** A native source is `{"kind":"Entity","name":...}`. The tenant connection's name lands here verbatim (pipeline guide § Bootstrap) |

**Diff the entry against the resource file, per entity, and record the delta as a decision** — but know what the diff can and cannot show. The resource file stores the entity as a **stringified single-line document** under `resource.spec.resourceJson`, so the two are not comparable by eye and a diff tool reports one changed line. Parse the string before comparing, and compare field by field; an unparsed diff shows that something changed and nothing about what.

Two losses to look for:

- **Every string column comes back `NVARCHAR(200)`, whatever `sh:maxLength` declared.** The length is hard-coded, not read from the connection or from the model — a `STRING` field is written with `LengthLimit: 200` and every other type with `LengthLimit: null`. A declared 40 and a declared 4000 land on the same column.
- **Decimal scale is reduced to the connector's declared type, not the column's.** A Snowflake `NUMBER(12,3)` whose connector declares the field as `number` lands on `DECIMAL` with `DecimalPrecision: 2`; a connector `integer` lands on precision 0. The real scale survives nowhere in the entity. Record the loss per column, with the prose type beside it where discovery captured one (phase 2, limit 3).

**Stops.**

- **A create or read-back failure blocks the target mapping for every class in that entity.** Phase 6 reads column names off the created entity, and an entity that did not create has none.
- **Partial failure is not rolled back.** A failure on the k-th step leaves the first k−1 created, recorded in the state file, and their decisions in the ledger. Do not delete them and do not restart from zero — the state file is what a resume reads ([data-model-rerun-guide.md § Resuming a failed run](data-model-rerun-guide.md)). Record the failed step as an exception naming it.
- **Three structural-fact failures the model admits are possible.** Each blocks a different artifact, each is detected before phase 5, and none is a reason to emit a partial entity:

| Failure | Detected | Blocks |
|---|---|---|
| a data property with no `sh:datatype` | phase 1 | the third element of its `po:` pair, and the agreement rule for its cell; a native field falls back to `STRING` (phase 1 § No constraints file) |
| a federated class with no derivable key | phase 2 or 3 | every block and every entity of that class — fatal in the federated lane; a native class is keyed by `Id` |
| an object property with a domain and no range | phase 1 | the join's far endpoint, so the join and any fold across it, and a native relationship |
