# Data Model Emission Guide — phase 5, creating the entity set

Phase 5 of [data-model-pipeline-guide.md](data-model-pipeline-guide.md): create every entity of the approved manifest through `uipath-platform`'s compiler, and diff what the platform built. Read it once the Developer has approved the manifest. The principles, ledger rules and hard constraints stay in the pipeline guide.

## Phase 5 — Create the entity set

**Responsibility.** Create every entity of the approved manifest, both lanes, as **solution resources**, through the compiler. Nothing reaches a tenant, and nothing is created by hand.

**These resources, the choice sets and the connection resources of pipeline guide § Bootstrap are the whole of what the solution packs and deploys.** No artifact of phases 1–4, 6 or 7 ships. Taking them to a tenant: [data-model-rerun-guide.md § Registration and packaging](data-model-rerun-guide.md#registration-and-packaging).

**Handoff.** `<MODEL_NAME>-plan.json`, `<MODEL_NAME>-result.json` and `<MODEL_NAME>-state.json`, plus the entity and choice-set resource files the CLI writes. Never hand-write a resource file.

**The compiler is `uipath-platform`'s.** Delegate to `uipath-platform` the creation of an approved entity set from one manifest into the solution (its entity-set compiler: `plan --local`, then `apply --local --solution <SOLUTION_DIR>`), with these paths: the manifest, the ledger `<MODEL_NAME>-ledger.json` for `plan`'s `--ledger`, `<MODEL_NAME>-plan.json`, `<MODEL_NAME>-state.json`, and `<MODEL_NAME>-result.json` beside the `.ofn`. `plan` refuses every exception the manifest cites that no resolution closes; that refusal goes back to the review, never to an edit of `decisions`. Never run the compiler's script by path from this skill — not here, and not for the review's compile, which is this same delegation (partition guide § The Developer review). Without `uipath-platform` the phase stops: record an open item handing over the approved manifest, and continue with nothing that needs an entity.

**What each step of the plan is.** One `uip df` create per choice set and per entity, in dependency order — choice sets, then natives with each relationship target first, then federated entities — with `body` exactly what `--body` takes. `body` passes through to `uip df entities create` **unchanged** — no enrichment, no reshaping, no keys of the pipeline's own; every pipeline key, the `decisions` included, sits beside `body`, never inside it. `connectionName` carries the tenant connection's own name, whatever that name is (pipeline guide § Bootstrap).

**Before `apply`, three checks.** The plan's `refused` is empty (else fix the manifest and `plan` again — never edit the plan); every name in the plan's `connections` is a connection resource of the solution; and the tenant login is live when any federated entity has a connector source.

**A refusal by `plan` goes back to the Developer.** Exit 2 creates nothing, and `refused` lists the gates the manifest breaks. Write one exception per refusal, naming the gate and quoting the compiler's message, with a recommended fix. A fix that changes a name, a display name, a field or a type changes the approved manifest. Put it to the Developer and stay at phase 5 until they choose; their answer is the resolution row. Only a fix that changes no decision, such as a misspelled key, is made without asking. Never rename, drop or retype to get past a gate.

**A refused name gets a proposed rename, whoever refused it.** The compiler's name gates mirror the platform's rules and can miss one, so `create` may refuse a name that `plan` passed (`NAME_RESERVED: Entity name 'Event' is a reserved C# or VB keyword`); that `apply` failure is handled the same way. The exception carries:

1. **the refused name and the message**, quoted as the compiler or the platform gave it;
2. **one recommended rename**, qualified by the concept that owns it, so it stays domain-specific (`Event` → `ClubEvent`, `Type` → `CardType`, `Version` → `DocumentVersion`), never a suffix or a number (`Event1`, `EventEntity`), and checked against every gate and against the folder's other names before it is proposed;
3. **what does not change:** the model's IRI stays in `realizes` and `property`, so only the entity, field or choice-set name moves. A rename of an entity also renames the relationship targets and choice sets that carry its name, and the exception lists them.

The Developer's choice is the resolution row. Apply it to `entities.json`, run `plan` again, and resume `apply` with the same state file.

**After `apply`.** Exit 0: every step created and every read-back matched. Exit 1: report `result.json`'s `failed` or `readBack` differences as they are, as an exception naming the step; rerun `apply` with the same state file only after the cause is fixed — it skips what exists. Exit 2: the plan was refused or does not match the target. Never retry a step the platform marked `RetryWillNotFix`.

Rules on a federated body:

1. **Local bodies name connections; tenant bodies name ids.** Local: `connectionName`, `sourceConnectionName`, `relatedConnectionName`. Tenant: `connectionId`, `sourceConnectionId`, `relatedConnectionId`. The tenant lane, its allow-list gate and everything else `uip df entities` accepts are `uipath-platform`'s.
2. **A native source is `entityName` + `fields`** locally (`entityId` on a tenant), and a native side's connection name is its entity name.
3. **The primary is never declared.** It is derived as the source every join starts from. A single-source entity carries no `joins`; a multi-source entity gives **every** join the same `source`.
4. **The join type is hard-coded `LeftJoin`.** A NULL key generates no term, so the triple is skipped rather than minting a bogus IRI — spec-level, unverified against the service, so record it as a touch point rather than relying on it.
5. **Sources and joins are fixed at create, in this lane.** `update --local` is refused outright for a federated entity, so changing either means deleting the resource and creating it again ([data-model-rerun-guide.md](data-model-rerun-guide.md)). The tenant path is weaker — it accepts adding, removing and replacing sources, fields and joins — but this lane emits local resources, so treat topology as settled before the first create call, alongside the field types of pipeline guide § Principles rule 7. Do not state the local refusal as a platform-wide rule.
6. **No `RELATIONSHIP` fields.** A federated entity cannot be the target of one, so every reference stays a plain column for the mapping to join on.

Two preconditions of a federated create, each of which fails it if unmet:

1. **A connector source requires a login.** The connector's field metadata comes from the tenant even though the resource is local, so `--local` does not mean offline here. **Federated field types are not the pipeline's to set** — the command reads them from the connection, and SHACL's types feed the reconciliation instead. Native field types are the manifest's.
2. **Every `connectionName` must already be a connection resource of the solution.** pipeline guide § Bootstrap step 2 produces it and phase 3 names it; the create resolves the body's `connectionName` against the resource's own name, case-insensitively, and validate re-checks it. A name the solution does not hold fails with `CONNECTION_NOT_FOUND`, which lists the connections the solution does hold.

Validation is narrower than it looks: on a federated entity `uip df entities validate` checks that **each of its sources is a resource of the solution**. A federated entity has no project and nothing for `solution pack` to validate, so this is not the stub-and-resource pairing a native entity gets — do not claim more of it than that.

**Native choice sets and relationships with `--local`.** Whether the installed CLI authors a choice-set field or a relationship field into a solution is the compiler owner's to state; follow what `uipath-platform` reports. A refusal there is an exception against the entity, carrying the platform's message — never a field type substituted to get past it.

### What the CLI adds, and why the diff is the point

The resource file is not the plan step's body. For a federated entity the CLI fills in four things the body does not carry:

| Added | Read from | Recorded as |
|---|---|---|
| each field's type, as a SQL type | the connection, through the create body's `EntityFieldDataType` | `Fields[].SqlType.{Name,LengthLimit,DecimalPrecision}` ([data-model-check-guide.md § The vocabulary bridge](data-model-check-guide.md)) |
| each field's derived internal column name | the external field name ([data-model-mapping-guide.md § Column names](data-model-mapping-guide.md)) | `Fields[].Name` |
| the connection's local resource key, per source | the solution | each source's `ExternalConnectionDetail.ConnectionId` |
| `type: "federated"` | the command | the resource wrapper |
| the dependencies list | the sources | **`[{"kind":"Connection","name":"<CONNECTION_NAME>"}]` — by name, not by key.** A native source is `{"kind":"Entity","name":...}`. This is the second place the tenant connection's name lands verbatim (pipeline guide § Bootstrap) |

**Diff the entry against the resource file, per entity, and record the delta as a decision** — but know what the diff can and cannot show. The resource file stores the entity as a **stringified single-line document** under `resource.spec.resourceJson`, so the two are not comparable by eye and a diff tool reports one changed line. Parse the string before comparing, and compare field by field; an unparsed diff shows that something changed and nothing about what.

Two losses to look for, both now confirmed on a live tenant rather than reported:

- **Every string column comes back `NVARCHAR(200)`, whatever `sh:maxLength` declared.** The length is hard-coded, not read from the connection or from the model — a `STRING` field is written with `LengthLimit: 200` and every other type with `LengthLimit: null`. A declared 40 and a declared 4000 land on the same column.
- **Decimal scale is reduced to the connector's declared type, not the column's.** A Snowflake `NUMBER(12,3)` whose connector declares the field as `number` lands on `DECIMAL` with `DecimalPrecision: 2`; a connector `integer` lands on precision 0. The real scale survives nowhere in the entity. Record the loss per column, with the prose type beside it where discovery captured one (phase 2, limit 3).

**Stops.**

- **A validate failure blocks the target mapping for every class in that entity.** Phase 6 reads column names off the created entity, and an entity that did not create has none.
- **Partial failure is not rolled back.** A failure on the k-th step leaves the first k−1 created, recorded in the state file, and their decisions in the ledger. Do not delete them and do not restart from zero — the state file and the resource files are what a resume reads ([data-model-rerun-guide.md § Resuming a failed run](data-model-rerun-guide.md)). Record the failed step as an exception naming it.
- **Three structural-fact failures the model admits are possible.** Each blocks a different artifact, each is detected before phase 5, and none is a reason to emit a partial entity:

| Failure | Detected | Blocks |
|---|---|---|
| a data property with no `sh:datatype` | phase 1 | the third element of its `po:` pair, and the agreement rule for its cell; a native field falls back to `STRING` (phase 1 § No constraints file) |
| a federated class with no derivable key | phase 2 or 3 | every block and every entity of that class — fatal in the federated lane; a native class is keyed by `Id` |
| an object property with a domain and no range | phase 1 | the join's far endpoint, so the join and any fold across it, and a native relationship |
