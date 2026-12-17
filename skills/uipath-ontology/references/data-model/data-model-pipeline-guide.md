# Data Model Pipeline Guide — a logical data model to Data Fabric entities in a solution

`uipath-ontology`'s **Data-model mode**. The input is a logical data model: an `.ofn` in OWL 2 QL functional syntax, in the customer's own namespace, plus its SHACL constraints file. The model is the **process's data layer**: it states which business objects the process reads and writes, their fields and links, and the system that keeps each one's records. This mode realizes the model as Data Fabric entities in a solution, through `uipath-platform`'s entity-set compiler (phase 5), then writes the target mapping over them. **The caller** hands over the model's files and, when it has them, the build context: the solution to build into, the connections and `<CONNECTOR> (<SYSTEM>)` pairings it names, a tenant folder for the entities, the existing entities to reuse, and the person who approves. It also hands over the solution's **usage profile** when it has one: which component of the solution reads or writes which business object, and how (§ Principles rule 12). A genome build is the usual caller (`uipath-genome`, for a genome whose `Ontology:` line names the model); a user who names the files directly is the other. **The Developer** is the person who approves the manifest: the caller's, or the user when nobody else is named. **Two lanes, one run.** `:sourceOfRecord` sends each class down one: `UiPath` to the **native lane** (entities Data Fabric stores), any other system to the **federated lane** (read-only entities over Integration Service connections). Seven phases (§ Phases 1–5, then phases 6 and 7 below); each owns one responsibility and hands off one artifact, whose shape is all the next phase may rely on. § Bootstrap runs first.

**The Developer approves once**, at the end of phase 4, on the manifest. No entity or choice set is created before that approval; the bootstrap's solution is its only write. Nothing after it asks again except a stop the pipeline cannot compute past.

**Phases 1–4 run before the review, and write their files.** Only three setup questions are asked before it, as they arise, because the phases after them cannot run without the answer: a pending source of record at phase 1, a missing or failed connection at phase 2's gate 3, and the primary key of a source object that declares none at phase 2 (ingest guide). All three are configuration, not the approval. Writing the pack beside the `.ofn` — the usage profile when one was handed over, typed model, discovery record, source YARRRML, join checks, partition manifest, manifest, ledger — creates nothing: it is the record the review is read from. Run them first, read-only against the tenant, and only then put the review to the Developer. A review that exists only as chat text has no manifest to approve, and the approval it gets binds nothing. **Where the entities go is the caller's answer; the Developer is asked only when nobody called the skill, or when the caller's folder does not resolve.** Every entity and choice set is created in the tenant folder the caller names (a genome's Platform resources answer), then imported into the solution (§ Bootstrap), so the projects that read them build against real entities before a deploy ([data-model-emission-guide.md § Phase 5](data-model-emission-guide.md#phase-5--create-the-entity-set)). An RPA project is the exception: it cannot install a folder's entity yet, so the caller leaves it unbuilt, as an open item. A folder the caller hands over exists; one that does not resolve is created only on the Developer's resolution (emission guide § Phase 5, The folder). With no caller the Developer is asked for one before phase 5; a caller that allows no tenant writes names none, and phase 5 stops with an open item handing over the approved manifest.

The mapping language is **YARRRML**; **R2RML** names what it compiles to. Never "YAML", never bare "RML". This mode shares no step with the skill's legacy modes ([ontology-modes-guide.md](../legacy/ontology-modes-guide.md)), which write an ontology under `https://ontology.uipath.com/` over entities they author, and none of their rules or stages applies here.

Reads, each opened by the phase or condition that needs it:

| Read | When |
|---|---|
| this guide, whole | before anything else |
| each phase's guide (§ Phases 1–5) | at that phase |
| [data-model-artifact-shapes-guide.md](data-model-artifact-shapes-guide.md), [data-model-output-shapes-guide.md](data-model-output-shapes-guide.md) | by section, as each JSON artifact is written |
| [federated-source-mapping-guide.md](federated-source-mapping-guide.md) | phase 3, when at least one class is in the federated lane |
| [data-model-mapping-guide.md](data-model-mapping-guide.md) | phase 6 — the entities exist and their columns can be read back |
| [data-model-check-guide.md](data-model-check-guide.md) | phase 7 — the target YARRRML is written |
| [data-model-rerun-guide.md](data-model-rerun-guide.md) | **before phase 1**, when a `<MODEL_NAME>-ledger.json` already sits beside the `.ofn`, or a previous run stopped partway |

Where the lanes differ, each phase says so under **Native lane** and **Federated lane**; § The two lanes summarizes the differences.

## Principles

1. **The federated physical layer is discovered, never derived; the native one is derived, never discovered.** For a federated class, which columns, keys and reference fields an external object has are facts about that system, not consequences of the model, and nothing downstream of phase 2 may settle them before phase 2 ran. A native class has no external system: its fields, keys and junctions follow from the model, and the derivation rules are this guide's.
2. **Scope is artifact consistency, not runtime.** Three obligations: each artifact internally consistent; the artifacts consistent with each other; each consistent with the constraints its own syntax imposes. Runtime behaviour of the ontology service and of the Federated Query Engine is out of scope — flag a touch point in the ledger, do not design around it.
3. **Declared, observed and enforced are three different things.** The model declares, discovery observes, the platform enforces some subset. Record each separately and never collapse them: a declaration the source contradicts is a ledger exception, not a correction. The reconciliation of the three is a primary output of this pipeline, not a side effect ([data-model-check-guide.md § Declared, observed, enforced](data-model-check-guide.md)).
4. **Structural and enforcement facts, not OWL and SHACL.** Three SHACL facts are structural and none of them can move into the `.ofn`: `sh:datatype`, because a field must have a type and without one every field is `STRING` — **a different entity, not a weaker one**; `sh:maxCount` on an object property, the only thing separating a foldable spoke from a to-many target; `sh:in`, which in other lanes is a separate resource rather than a validation on a string. Everything else in SHACL tightens an existing field and is genuinely optional.
5. **An object-property axiom is not a join constraint.** `ObjectPropertyDomain` / `ObjectPropertyRange` are OWL entailment rules — they add types and are never violated. `sh:class` is a validation. Referential integrity is a closed-world guarantee of the source system, which a connector-backed object may not have at all, and a federated join is an execution instruction with a platform-imposed shape. **A range axiom fixes a join's endpoints, never its validity.** Reading one as a referential guarantee emits joins that are structurally legal and semantically wrong.
6. **Ambiguity is flagged, never guessed** (phase 3 § Stops). A wrong binding is invisible downstream: the mapping is syntactically valid, the entity is created, and the mistake surfaces as wrong data much later.
7. **Field types and entity topology are settled before the first create call in phase 5.** A change after it is a rerun's: the entity is updated in place and keeps its id, and only a native type change or removal is an exception. The rule is the rerun guide's alone ([data-model-rerun-guide.md § The three diff classes](data-model-rerun-guide.md#the-three-diff-classes)).
8. **The model is never edited here.** A contradicted datatype, an ignored value list, a missing `rdfs:comment`, a class too wide to fit the source budget: each is a report to the model's owner, never an edit to the `.ofn` or its SHACL file. **One exception:** a pending `:sourceOfRecord` the Developer names at phase 1 is written into the `.ofn` as that one annotation, and nothing else ([data-model-ingest-guide.md § A pending source of record](data-model-ingest-guide.md#a-pending-source-of-record)).
9. **Scope discipline.** Add no capability nobody asked for, and tighten no success condition beyond what the artifact contract requires.
10. **The agent decides; the compiler executes.** Phases 2–4 are judgement, each decision a ledger row with what it was chosen over. Phase 4 writes every decision into the manifest; the compiler (`uipath-platform`'s entity-set compiler) turns the approved manifest into creates with no judgement of its own and refuses a manifest with anything left undecided.
11. **A class is never dropped silently.** A class the pipeline cannot realize — no source of record, a connector off the allow-list, no Enabled connection, no object discovery can bind — is an exception, and phase 7's report lists it with its reason. It never falls back to the other lane.
12. **Process context overrides the default; it never replaces it.** The model says what the business objects are, never how a process uses them. Use arrives as the **usage profile** (`<MODEL_NAME>-usage.json`, § Artifacts): rows in the model's own terms, covering every process of the solution, handed over by the caller or named as a file by the user. It is never read off the model and never inferred here. Phases 1–3 do not read it. Phase 4 computes its default from the artifacts first, then applies each override the profile supports, as a `decision` whose `subject` names the `use:` rows and whose `over` names the default ([data-model-partition-guide.md § What the usage profile overrides](data-model-partition-guide.md#what-the-usage-profile-overrides)). With no profile the default stands. The one rule defined so far adds an entity, maps its classes from it and realizes their links from it.

## Artifacts

Every phase leaves one deliverable on disk, so which step lost which information is visible rather than argued. Together they are **the pack**, and the pack is machine-read: **no artifact here is surfaced to a person as it stands.** An agent or a deterministic parser walks it to find where a fault entered, and a user reporting an issue hands over the whole pack for the same walk. Everything sits beside the `.ofn` except the solution resources, and everything is committed.

**The name every artifact is keyed by.** Fixed at § Bootstrap and never re-derived by a later phase — a phase that recomputes it renames the artifact set mid-run.

| Name | Is | Derived from |
|---|---|---|
| `<MODEL_NAME>` | the artifact stem: every file of the set is `<MODEL_NAME>-*`, and the target mapping is `<MODEL_NAME>.yarrrml.yml` | the **last path segment of the ontology IRI** (`Ontology(<…>)`), without a trailing `#` or `/`, **verbatim, with no case transformation** — `https://acme.example/ontology/invoice-approval` stems every artifact on `invoice-approval`. Never the `.ofn`'s file name: a model delivered as `schema.ofn` would stem every artifact on `schema`, and the file name is incidental to the model while the IRI is intrinsic to it |

| Artifact | File | Format | Phase | Carries uniquely | Cannot carry |
|---|---|---|---|---|---|
| pack manifest | `<MODEL_NAME>-pack.json` | JSON | rewritten by every phase | what the pack is: the run, the inputs it ran against, every artifact and its hash | its own hash |
| usage profile | `<MODEL_NAME>-usage.json` | JSON | bootstrap, only when one is handed over | each access pattern of each component, never merged: the class the access starts from, what it does to that class's records, and the classes read with it | an entity, a table or a column: it is written before any exists |
| typed model | `<MODEL_NAME>-model.json` | JSON | 1 | classes, edges, cardinality, declared types, `:sourceOfRecord` | keys; to-one declared in OWL |
| discovery record | `<MODEL_NAME>-discovery.json` | JSON | 2, federated lane | real field types, declared primary keys, reference fields, the `enum` channel, the allow-list | uniqueness beyond the primary key; liveness; any nullable or length reading |
| source YARRRML | `<MODEL_NAME>-source.yarrrml` | YARRRML | 3, federated lane | class↔object and property↔field bindings, the subject key each block mints from | a class with no counterpart object; sources forming a chain; more than `MAX_SOURCES` objects for one class; a table with no declared key |
| join checks | `<MODEL_NAME>-joins.json` | JSON | 3, federated lane | each candidate join across external objects with its sampled containment and uniqueness (§ Phase 3 § Join feasibility) | any sampled value |
| partition manifest | `<MODEL_NAME>-partition.json` | JSON | 4 | the entity groups of both lanes, their patterns, the entity names, each link's realization, and the to-one subgraph and class classification the cover was derived from | a name over 100 characters, or a reserved one such as `Order` or `Group` |
| manifest | `<MODEL_NAME>-entities.json` | JSON | 4, approved before 5 | every entity, field, choice set, source and join to create, each tied to the decisions it rests on — the compiler's input | anything undecided: a `review` kind is refused |
| held manifest | `<MODEL_NAME>-entities.held.json` | JSON | 4, only on a deferral | the records a deferral holds back, in the manifest's shape, each citing its `E<n>` (§ The ledger rule 7) | being compiled in this run |
| plan, result, state | `<MODEL_NAME>-plan.json`, `<MODEL_NAME>-result.json`, `<MODEL_NAME>-state.json` | JSON | 5 | the create bodies in order and the trace (plan); what was created, read back and differed (result); ids for a resume (state) | — |
| entity resources | `resources/solution_folder/entity/...` | JSON | 5 | what the platform built | the platform's own enrichment, until diffed against the plan's body |
| target YARRRML | `<MODEL_NAME>.yarrrml.yml` | YARRRML | 6 | class → entity binding for every entity of both lanes, keyed by `schema.ofn`'s IRIs | — |
| check report | `<MODEL_NAME>-check.json` | JSON | 7 | every declared-versus-observed disagreement, and every class not realized with its reason | — |
| access contract | `<MODEL_NAME>-access-contract.json` | JSON | 7 | for each block of the target YARRRML, the entity it sits over, the column to page on, the class's key and columns, and each link's form; for each class an entity carries with role `view`, its key and columns there; for each usage row, whether it is served and every correct way to serve it, with each way's cost. What a caller hands to whatever queries the entities | a class's place in an entity that neither the target YARRRML nor the manifest's `realizes` records; which step of a component uses a pattern |
| ledger | `<MODEL_NAME>-ledger.json` | JSON | all | every decision taken alone, every exception a person must resolve, and every resolution | — |

**Every JSON artifact's field list is [data-model-artifact-shapes-guide.md](data-model-artifact-shapes-guide.md)**, by section, with a worked example; this table is what each one uniquely carries and what it cannot. The plan, result and state shapes are the compiler's, owned by `uipath-platform`.

Two readings the set exists for: the **two YARRRML files are the same language over different sources**, so a diff between them is what changed when the model met the platform; and the gap between a plan step's body and the written resource file is what the platform added on its own (phase 5 § What the CLI adds).

**No ontology resource.** The model's namespace is the customer's own, and `uip ont files add` and `ont validate` refuse an ontology outside `https://ontology.uipath.com/` (rules `OFN-001`, `XF-003`, `XF-004`). So no `uip ont` command runs in this pipeline, nothing is attached as an ontology artifact, and phase 7 performs the cross-file checks itself ([data-model-check-guide.md](data-model-check-guide.md)). The source YARRRML still carries no `.yml` extension, so no resolver can ever claim it as a mapping ([federated-source-mapping-guide.md § What this file is, and what reads it](federated-source-mapping-guide.md)).

### Why the two YARRRML files stay YARRRML

**Never converted to JSON.** Both are machine-parseable, which is all the pack requires; YARRRML is the language Data Fabric-side mappings are written in; and one language over two sources makes their diff the account of what changed when the model met the platform.

Neither file carries an `id` key and neither needs one (§ Ids).

### Ids

**Every record carries an id, and every record names the upstream ids it was derived from.** Linking by name breaks exactly when naming goes wrong; with ids, a naming mistake is a wrong field on one record and a dangling reference the walk reports. **The walk is a graph traversal, never a string match on a name.**

An id is `<prefix>:<segment>[/<segment>…]`. It is **opaque**: nothing parses an id back into its parts, because every record also carries those parts as its own fields. Equality is the only operation.

| Record | Id | Minted at |
|---|---|---|
| usage row | `use:<COMPONENT_NAME>/<CLASS_LOCAL_NAME>/<N>` — the component's name as the caller gives it, unique across the solution; `<N>` the row's 1-based position among its component's rows for that class (§ Bootstrap, The usage profile) | bootstrap |
| class | `cls:<CLASS_LOCAL_NAME>` | 1 |
| data property | `dp:<PROPERTY_LOCAL_NAME>` — the local name as the predicate writes it, `<Class>.<prop>` | 1 |
| object property | `op:<PROPERTY_LOCAL_NAME>` | 1 |
| connection | `con:<CONNECTION_RESOURCE_NAME>` | 2 |
| source object | `obj:<CONNECTION_RESOURCE_NAME>/<OBJECT_NAME>` | 2 |
| discovered field | `fld:<CONNECTION_RESOURCE_NAME>/<OBJECT_NAME>/<FIELD_NAME>` | 2 |
| correspondence cell | `cell:<SOURCE_BLOCK_KEY>` — the source YARRRML block key, `<Class>__<Object>` | 3 |
| join check | `jn:<FROM_FIELD_SEGMENTS>=<TO_FIELD_SEGMENTS>` — the two `fld:` ids' segments, the referencing side first | 3 |
| partition group | `grp:<ENTITY_NAME>` | 4 |
| entity | `ent:<ENTITY_NAME>` | 5 |
| mapping block | `blk:<TARGET_BLOCK_KEY>` — `<Class>`, or `<Class>__<Entity>` for a class with several blocks | 6 |
| ledger row | `D<n>` decision, `E<n>` exception, `R<n>` resolution | all |

Five rules on them:

1. **Derived from content, never from position.** No segment comes from a row number, an array index or the order a phase wrote. Reordering any file changes no id. One segment is the exception: a usage row's `<N>`, because two rows of one component and class differ only in their `with` set, which no segment can carry. A rerun keeps the id of every committed row whose component, class and `with` set are unchanged (§ Bootstrap, The usage profile), so reordering a handed-over profile changes no committed id.
2. **Each segment is the thing's own identity in the layer that owns it**, verbatim and case-sensitive: the model's local names, which this pipeline never invents; the connector's object and field names, which discovery never invents; the entity name phase 4 derived and `create` adjudicated. A rerun that finds the same field in the same object on the same connection mints the same `fld:`, with no coordination between the runs.
3. **No hashes.** An id is emitted directly by the phase that mints it, with no library and no digest. The pack's only digests are the content hashes in the manifest, which hash files, not identities.
4. **An id changes only when the thing changed.** Two cases where it changes and the subject looks the same, both of which the lane already treats as a real change: a **connection renamed on the tenant** — the solution resource is re-added under the new name, so its `con:`, every `obj:` and every `fld:` under it take new ids and the rerun re-keys every reference as a decision ([data-model-rerun-guide.md § The procedure](data-model-rerun-guide.md) step 1); and an **entity renamed** — `grp:` and `ent:` both carry the entity name, so a rename reads as a removal plus an addition, which is what phase 4's "never silently rename" requires.
5. **Block keys are unique per file, so cell and mapping-block ids are too.** Where one class binds to same-named objects on two connections, the source block key — and with it the cell id — takes the connection's name as a third segment, `<Class>__<Object>__<Connection>`.

**How the YARRRML files join the graph.** A block's key *is* its id — a source block keyed `ServiceWorkOrder__WorkOrder` is `cell:ServiceWorkOrder__WorkOrder`. And because every id is derived from content, a block that carries the content carries the ids: its `connection:` and `object:` mint the `con:` and `obj:`, each `$(<FIELD>)` mints an `fld:`, each `ont:<Class>.<prop>` predicate names a `dp:`, `[a, ont:<Class>]` names a `cls:`, and the target block's `table:` names an `ent:`. A walker mints a block's upstream ids from what the block says: no index, no name match.

### Who enforces a shape

**The shapes guides are the contract:** [data-model-artifact-shapes-guide.md](data-model-artifact-shapes-guide.md) and [data-model-output-shapes-guide.md](data-model-output-shapes-guide.md) give every field of every JSON artifact, its type and whether it is required. Only the manifest has an enforcer: the compiler refuses one that breaks its format or a platform gate (phase 5).

### The pack manifest

`<MODEL_NAME>-pack.json`, the statement of what the pack's files are. **Every phase rewrites it** after writing its own artifact — it is the one artifact that is rewritten rather than appended, because the ledger's hash changes under every phase. It is not self-describing: it never lists itself and carries no hash of itself. Shape: [data-model-artifact-shapes-guide.md § Shape — the pack manifest](data-model-artifact-shapes-guide.md).

## The ledger

`<MODEL_NAME>-ledger.json`, beside the `.ofn` it belongs to. One append-only file, written by every phase: a flat `rows` array in write order. Three row kinds:

| `kind` | Written when | Carries |
|---|---|---|
| `decision` | the pipeline settled something on its own — a class bound to an object, a property bound to a field, a partition cut, a name derived | what it chose **and what it chose between** |
| `exception` | it cannot settle something — a declared type the source contradicts, a value list the source does not honour, a class with no counterpart object, a table with no unique column, sources forming a chain, a property whose field is ambiguous, a class it cannot realize in either lane | what it blocks, and what a person must resolve |
| `resolution` | a person settled an exception, or a rerun's join check no longer raises it ([data-model-rerun-guide.md § The procedure](data-model-rerun-guide.md#the-procedure) step 4) | the `E<n>` it closes and what was decided |

Decisions accumulate. **An exception blocks what it feeds** until a resolution closes it: the run writes the exception and stops short of that artifact, and continues on the classes the exception does not touch. A rerun appends; it never rewrites. Phase 7's reconciliation is a view over this file, not a second document.

**What a row is.** Shape: [data-model-output-shapes-guide.md § Shape — a ledger row](data-model-output-shapes-guide.md).

Seven rules on it:

1. **Ids are never reused or renumbered**, across runs included. `D<n>` for a decision, `E<n>` for an exception, `R<n>` for a resolution.
2. **Append-only, with no exception. No row is ever edited or deleted, and no field of a written row ever changes.** An exception is closed by appending a `resolution` row whose `closes` names it. **There is no state field, and none may be added**: an exception is open while no resolution closes it and closed by the `R<n>` that does, computed from the file. A mutable cell in a machine-read log gives one cell two writers, and it erases the log's own history — which is what the pack is walked for.
3. **Every decision names what it chose between.** A decision with an empty `over` is not a decision, it is the only option — do not log it. The value of the ledger is the alternatives, because that is what a person needs to overrule it. **One exception, and it is rule 6's:** a touch point carries `over: []`, because there was no alternative for the pipeline to weigh. Its value is the fallback in `why`, not the alternatives. No other row may carry an empty `over`.
4. **An exception names what it blocks, not just the problem.** `blocks` is what does not get written, which is what makes the stop checkable.
5. **Every exception carries a recommendation.** Every stop in this pipeline computes before it asks (§ Anti-patterns 5), so `recommends` is what the pipeline would take if the person said nothing — and never what it did take. Where the model names no system or key to recommend, `none: <REASON>` is the recommendation: the pipeline takes nothing and waits. A recommendation written into the manifest cites its `E<n>` in `decisions`, and phase 5's `plan` refuses it until a resolution closes the exception. Where the run proceeded on the recommendation rather than waiting, the `D<n>` that did so names the `E<n>` in `why`, and the cost of a different answer — an update of a created entity, a `po:` entry re-authored in both YARRRML files — belongs in `needs`.
6. **A touch point is a decision, not an exception, and it is rule 3's one exception.** Runtime behaviour this pipeline does not own — the `LeftJoin`, whether the service reads a `condition:`-less join as same-row — is recorded as a decision whose `why` carries the fallback and whose `over` is empty, and blocks nothing.
7. **A deferral is a resolution that holds work back, not one that settles it.** When a person answers an exception by holding its records back until an external fix lands (a CLI or platform bug, with its issue), the `R<n>` carries `deferredOn`: the issue's key or URL. It closes the exception for this run, so the run goes on without the held records, but the exception is **deferred, not resolved**:
   - The held records leave the entities manifest and go, unchanged and still citing the `E<n>`, to `<MODEL_NAME>-entities.held.json` beside it. That file is never compiled in this run: a `plan` on it proves nothing, because the bug it waits on is past `plan`: a keyless source, for one, passes `plan` and is refused at `create`.
   - Phase 7 reports every class the held records carry as `dropped`, `reason` `deferred on <issue>`, `exception` the `E<n>`; the report's `deferred` lists each one. A class a held record carries only with role `view` is not counted while its access-path entity stays in the manifest: that entity carries it ([data-model-partition-guide.md § What the usage profile overrides](data-model-partition-guide.md#what-the-usage-profile-overrides)).
   - A rerun retries each deferred exception first ([data-model-rerun-guide.md § The procedure](data-model-rerun-guide.md#the-procedure) step 0).
   A resolution without `deferredOn` that answers "hold it back" is the defect this rule exists for: it reads as settled while the bug persists.

## Bootstrap — the solution

**Not a phase.** It reads nothing from the model and writes at most two artifacts of § Artifacts: it **mints the `run` id and writes the first `<MODEL_NAME>-pack.json`**, carrying the run, the CLI version and the input hashes, so a run that dies at phase 1 still hands over a pack that says what it ran against; and it writes the usage profile when the caller hands one over (below). It exists because phase 5 imports the entities into a solution, and a run that starts from a bare `.ofn` has none. Run it first. Its ledger rows carry `bootstrap` in `phase`, and only where there was an alternative to weigh — which of several connections a system's classes bind to, a connection renamed on the tenant since the last run. A name with one candidate is not a decision (§ The ledger rule 3); it lives in the artifact that uses it. `<MODEL_NAME>` is not a decision: it is the IRI segment verbatim.

**The solution.** Use the solution the caller names (a process genome build's target solution), else the one the user names, and run everything after this from inside it. A caller that builds no solution (a component genome's build) names the one to create for the entities alone: it holds only the imported entities, choice sets and connections, and the component reads the entities from the tenant folder. When a solution must be created, its creation is `uipath-solution`'s: delegate it, and stop with an open item when that skill is absent. No connection resource is added here: phase 5's import adds each one a federated entity uses.

**The usage profile.** When the caller hands over the solution's usage profile, or the user names a file holding one, write its rows as `<MODEL_NAME>-usage.json` beside the `.ofn` and list it in the first pack manifest (shape: [data-model-artifact-shapes-guide.md § Shape — the usage profile](data-model-artifact-shapes-guide.md)). A caller hands each row in the model's terms: the component, the start class by its local name, the access, the classes read with it by their local names, and the evidence. Write each as a row of the shape, minting its `id` and its `cls:` ids, and change no value and merge no rows: a row is the caller's statement, and a gap in it is not filled here. `<N>` in a row's id counts its component's rows for that class in the order they were handed over, from 1. On a rerun, a row whose component, class and `with` set match a committed row keeps that row's id, and each other row, in hand-over order, takes the next `<N>` above every `<N>` its component and class already carry, in the committed profile or minted in this run, so an id never passes to a different pattern. A file the user names is written the same way, and ids it already carries are kept. `model` and `source` are this run's to write. Phase 4 checks and applies it; phase 7 lists every way the entities serve each row and whether it is served. On a first run with no profile there is no file, and phase 4 takes its defaults; a rerun keeps a committed one ([data-model-rerun-guide.md § The procedure](data-model-rerun-guide.md#the-procedure) step 1).

**A connection keeps the tenant connection's own name.** The import records each connection resource under the name the tenant gives the connection, and deploy resolves the resource against the tenant connection by that name. Never rename the resource to something tidier. So whatever the tenant calls the connection — an email address, a person's name, an environment string — lands verbatim in the connection resource's file name, in every entity resource file's `dependencies` list (phase 5 § What the CLI adds), in the packed zip, in the pack's `con:`, `obj:` and `fld:` ids (§ Ids), and in the deployed entity's `ExternalConnectionDetail.ConnectionName`. That is the platform's behaviour and the run neither strips it nor works around it.

## Phases 1–5

Each phase's procedure lives in the guide read at that phase; the phase headings and their `§` names are the same there.

| Phase | Responsibility | Hands off | Guide |
|---|---|---|---|
| 1 Ingest | parse the `.ofn` and SHACL into the typed model; check the namespace and names | typed model | [data-model-ingest-guide.md](data-model-ingest-guide.md) |
| 2 The physical layer | native: derive it; federated: connector gates, discovery | discovery record | [data-model-ingest-guide.md](data-model-ingest-guide.md) |
| 3 Correspondence | bind classes to discovered objects; test joins across external objects on data | source YARRRML, join checks | [data-model-correspondence-guide.md](data-model-correspondence-guide.md) |
| 4 Lanes, partition, links, names and the manifest | native fields, link realization, the federated partition, names; the Developer review | partition manifest, approved manifest | [data-model-partition-guide.md](data-model-partition-guide.md) |
| 5 Create the entity set | compile and apply the manifest through `uipath-platform`; diff what was built | plan, result, state, resource files | [data-model-emission-guide.md](data-model-emission-guide.md) |

## Phase 6 — Target mapping

**Responsibility.** Write the target YARRRML over every entity that now exists, both lanes: for a federated class, rewrite its source YARRRML block against the created entity; for a native class, write its block from the manifest's trace.

**Handoff.** The target YARRRML — **one** file over every entity, its predicates the IRIs of `schema.ofn`, so every created column traces to the model. Its syntax — block shape, subject identity, native blocks, folded classes, join form, datatypes, column names — is [data-model-mapping-guide.md](data-model-mapping-guide.md).

**It cannot run beside phase 5.** The target mapping cannot use the source objects' field names: the CLI derives an internal column name at create, and a federated entity has one flat column namespace across every source, so a collision renames the later source's column. None of that is derivable from the model. **Read the column names back** — `<MODEL_NAME>-result.json`'s `readBack` columns and filled `trace` carry them for every entity — before writing a single block.

**Stops.** A column the matrix expects and the created entity does not carry is an exception against that entity, not a column to guess at. So is a trace row the result left without a column, or marked ambiguous.

## Phase 7 — Check

**Responsibility.** Validate the whole set, report every declared-versus-observed disagreement, list every class not realized, and list **every property left unmapped** with the gate, exception or deferral that left it so.

**Handoff.** `<MODEL_NAME>-check.json` (shape: [data-model-output-shapes-guide.md § Shape — the check report](data-model-output-shapes-guide.md)), then `<MODEL_NAME>-access-contract.json` (shape: [§ Shape — the access contract](data-model-output-shapes-guide.md)), and the final rewrite of `<MODEL_NAME>-pack.json`. The report's parts, the cross-file checks the run performs in place of `uip ont validate`, the `xsd`-to-Data Fabric bridge, the agreement rule the run has to write and the reconciliation table are [data-model-check-guide.md](data-model-check-guide.md).

**Stops.** An exception still open in the ledger fails the report for the artifact it blocks. The report states which artifacts are clear and which are blocked, by exception.

## Hard constraints

Every row is statically checkable. Check them at the phase that can, not at emission.

| Constraint | Value / rule | Source of truth |
|---|---|---|
| `MAX_SOURCES` | 6 — counts the fact table **and** its dimensions | the compiler's `plan`; `create` refuses a seventh: "supports at most 6 sources (got 7)" |
| `MAX_DIMENSIONS` | `MAX_SOURCES - 1` = 5 — the join count | a star with N sources needs exactly N−1 joins |
| Topology | every join's `source` is the primary; every other source joined directly to it; one field pair per source pair | the compiler's `plan`; `create` refuses the rest |
| Source identity | each `(object, connection)` pair appears once per entity, for connector sources; a native source carries no `object` and is skipped by the check | the compiler's `plan`; `create` refuses a repeat |
| Blocks in the source YARRRML | `max(M, N) ≤ blocks ≤ M × min(N, MAX_SOURCES)` | M = classes, N = distinct source objects |
| Entities | floor a star cover; ceiling M, one per class | — |
| Key | federated: a declared primary key per bound table, or one the Developer nominates (ingest guide § A nominated key); composite uniqueness out of scope. Native: the platform's `Id` | OWL 2 QL names individuals only by IRI; the VKG declares the subject column to its engine as the table's primary key |
| Names | entity, field, choice-set and value names: [data-model-partition-guide.md § Native fields](data-model-partition-guide.md#native-fields), names the platform accepts | the compiler's `plan`; `create` adjudicates last (`INVALID_NAME`, `NAME_RESERVED`, `RESERVED_LANGUAGE_KEYWORDS`) |
| Native field lengths | `STRING` 1–4000, `MULTILINE_TEXT` 1–10000 | the compiler's `plan` |
| Relationships | native target only, created first; no cycle | `RELATIONSHIP_TARGET_FEDERATED`; the compiler's `plan` |
| Join checks | a unique key side is the only gate; containment below `JOIN_CONTAINMENT` (0.9) is a warning; both read on a sample of `SAMPLE_ROWS` (1000) | phase 3 § Join feasibility |
| Field types | settled before the first create; a later change is a rerun's (§ Principles rule 7) | confirmed by the domain owner |
| Entity topology | sources and joins settled before the first create; a later change is a rerun's (§ Principles rule 7) | the compiler |
| Join type | always `LeftJoin`; the create body has no join-type key | the CLI |

## Out of scope, decided

Never build these.

1. **A choice set on a federated field.** Values arrive from the source and nothing enforces a list on a virtual column. `sh:in` stays in the declared model and feeds the ledger; no choice-set resource is emitted for a federated class. A native field gets its choice set (phase 4 § Native fields).
2. **`sh:minCount` enforcement on a federated column.** A required flag on a column the platform never writes cannot be enforced. Recorded as declared, never pushed. A native field takes `required`.
3. **Composite and case entities** (a closed star of tables with no dependency outside itself). Choosing one needs process context no model carries: how the process queries the tables. Every composite is a merge of the 1:1 units this pipeline builds.
4. **Composite uniqueness as a key** (phase 2 § Stops).
5. **Any `uip ont` command, and an ontology resource in the solution.** The model keeps the customer's namespace, which `uip ont` refuses (§ Artifacts, No ontology resource). Phase 7 runs the cross-file checks itself.

## The two lanes

The same parse, the same classes, the same edges and the same seven phases. A phase's responsibility *widens* for the native lane rather than disappearing; five differences decide the rest:

| | Native lane | Federated lane |
|---|---|---|
| physical layer (phase 2) | derived from the model: fields, junctions, key columns | discovered: objects, fields, declared keys |
| correspondence (phase 3) | deterministic, one field per property | proposed from discovered names, confirmed, then joins tested on data |
| a reference | a `RELATIONSHIP` to a native target; a key field toward a federated one | a plain column, joined — a federated entity cannot be a relationship target |
| key | the platform's `Id`; keylessness is survivable, and the subject template is `$(Id)` | the primary object's key, declared or nominated; a keyless object waits for a nomination |
| SHACL | configures fields: type, length, required, choice set | reconciles declarations against what the connector declares |

## Anti-patterns

1. **Guessing an ambiguous binding.** Picking the better-looking of two candidate fields, or the more plausible of two candidate objects, instead of writing the exception. The mapping validates, the entity creates, and the error surfaces as wrong data much later (§ Principles rule 6, phase 3 § Stops).
2. **Deriving a federated physical layer from the model.** Assuming an external object has the fields, the key or the reference the ontology implies, and skipping or short-cutting phase 2. Column names, key columns and reference fields are facts about the source system, read from discovery and — after create — read back off the entity (§ Principles rule 1, phase 6).
3. **Treating a range axiom as referential integrity.** (§ Principles rule 5).
4. **Conflating `MAX_SOURCES` with the dimension count.** `MAX_SOURCES` is 6 **including** the fact table, so a star holds at most 5 dimensions and 5 joins. Reading 6 as six dimensions emits a seven-source entity that `plan` and `create` refuse.
5. **Raising a bare stop where a procedure exists.** "This class needs too many sources", "this group is over budget", "this name is reserved" are not answerable by a user on their own: each has a procedure that computes the options first (phase 3 § A class that needs more sources than fit, phase 4 § Entity names).
6. **Defaulting a class with no `:sourceOfRecord` into either lane**, building a mixed model as if every class were in one lane, or moving a federated class that failed a gate into the native lane (phase 1, phase 2 § From a source of record to a connector).
7. **Bounding graph depth on the W3C profile.** Nested existentials are accepted by the grammar this tooling reads, so the only depth bound is `MAX_SOURCES` and the star rule (phase 1 § Stops).
8. **Writing the target mapping from the source objects' field names.** The created entity's column names are derived and may be renamed on collision; a mapping written before they are read back is wrong in exactly the places a collision occurred ([data-model-mapping-guide.md § Column names](data-model-mapping-guide.md)).
9. **Correcting the model to match the source.** (§ Principles rules 3 and 8).
10. **Splitting an over-wide group silently**, or dropping a to-many class into a group to stay under `MAX_SOURCES` (phase 4 § Stops).
11. **Stopping the run because no constraints file shipped.** The run degrades and logs the degradation; it does not refuse to generate (phase 1 § No constraints file).
12. **Rerunning by deleting the artifacts and starting over.** The committed pack is the identity map ([data-model-rerun-guide.md](data-model-rerun-guide.md)).
13. **Converting either YARRRML file to JSON** (§ Why the two YARRRML files stay YARRRML).
14. **Mutating a ledger row**, or adding back a state field so an exception can be flipped to closed in place (§ The ledger rule 2).
15. **Linking a record to an upstream one by name.** (§ Ids).
16. **Handing over a pack whose manifest is stale**, or leaving the manifest unwritten because the run did not finish (§ The pack manifest).
17. **Shipping a schema file or a checker from this skill.** (§ Who enforces a shape).
18. **Splitting a foldable star for want of process context**, or putting the partition to the user before the default has run. Folding needs no reason and splitting does; absent that context the cover is computed, and a hybrid is folded rather than asked about (phase 4 § How to choose a partition).
19. **Creating entities outside the compiler**, by hand, for part of the set. The state file then misses ids and later relationships cannot resolve; and nothing created by hand passed the Developer review (phase 5).
20. **A `RELATIONSHIP` toward a federated class.** A federated entity cannot be a relationship target; the link is a key field and a join (phase 4 § How a link is realized).
21. **Writing a sampled value anywhere.** The join check keeps counts and ratios; a value read from a customer's system never reaches a pack file, a log or the ledger (phase 3 § Join feasibility).
22. **Writing `kind: "review"` into the manifest to get past an open question.** The compiler refuses it, and the question belongs in the Developer review as an exception with its recommendation (phase 4 § The manifest).
23. **Moving the model into `https://ontology.uipath.com/` so `uip ont` accepts it.** That rebases every IRI; the model keeps its own namespace (phase 1).
24. **Calling the cover minimum.** It is greedy with a stated tie-break: deterministic, not optimal (phase 4 § How to choose a partition).
25. **Reading process use off the model**, or applying the usage profile before the default cover exists. A class's label, its comment and its place in the graph are no evidence of how a component reads it. The usage profile is the only source, and it overrides a default already computed (§ Principles rule 12).
