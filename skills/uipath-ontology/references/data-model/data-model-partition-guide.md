# Data Model Partition Guide — phase 4, lanes, links, names, the manifest and the review

Phase 4 of [data-model-pipeline-guide.md](data-model-pipeline-guide.md): native fields, link realization, the federated partition, entity names, the partition manifest, the manifest and the Developer review. Read it at phase 4. The principles, ledger rules and hard constraints stay in the pipeline guide; artifact shapes are [data-model-artifact-shapes-guide.md](data-model-artifact-shapes-guide.md) and [data-model-output-shapes-guide.md](data-model-output-shapes-guide.md).

## Phase 4 — Lanes, partition, links, names and the manifest

**Responsibility.** Split the classes by lane, partition each lane into entity groups, decide how each link is realized, name every entity, and write every decision into the manifest. Then put the manifest to the Developer.

**Handoff.** The partition manifest, then the approved manifest.

**The lane split comes first.** Every class goes to the lane its `:sourceOfRecord` names, recorded in the partition manifest so nothing downstream silently loses it. A mixed model is split, never forced. A class with no lane was already an exception at ingest, and a federated class that failed a gate of phase 2 is not partitioned: it is listed as dropped.

### Native fields

One native entity per native class by default, role `owner`, every data property one field. Split a class across entities (`part`, sharing the owner's key), add a `junction`, or carry another class's fields (`copy`) only when process context or the sources show it, and name the evidence in the review. Field by field:

| Model | Manifest field |
|---|---|
| `xsd:string` + `sh:maxLength n` | `STRING`, `length: n` (n ≤ 4000); n > 4000 → `MULTILINE_TEXT`, `length: n` (≤ 10000) |
| `xsd:string`, no `sh:maxLength` | `STRING`, `length: 200` — a default, listed in the review |
| `xsd:anyURI` | `STRING`, `length` as for `xsd:string` |
| `xsd:integer` | `DECIMAL`, `precision: 0` |
| `xsd:decimal`, `xsd:double` | `DECIMAL`, `precision` from the sources or process context, else `2` — a default, listed in the review |
| `xsd:boolean`, `xsd:date`, `xsd:dateTime` | `BOOLEAN`, `DATE`, `DATETIME_WITH_TZ` |
| `xsd:time` | `STRING`, `length: 8`, values `HH:MM:SS` — no time type exists; listed in the review |
| `sh:in (…)` | a choice set, values in order, and `CHOICE_SET_SINGLE`; with `sh:maxCount` above 1 or absent, `CHOICE_SET_MULTIPLE` |
| `sh:minCount 1` | `required: true` |
| the class's identifier: the one data property with `sh:minCount 1` and `sh:maxCount 1` that the model names as an identifier — its local name ends in `Id`, `Code`, `Number` or `Key`, or its label or comment says it identifies the instance. Every class is checked, relationship target or not. No candidate, or more than one, is an exception naming the candidates and recommending one. The recommendation among several comes from the model's own words, never from a name pattern: (1) the candidate whose label or comment says it identifies the instance; (2) the candidate whose local name is the class's own name (`zipCode` on `ZipCode`: the class is that value); (3) when the class's comment names several properties together ("by bank code and account number"), **no identifier**, because a native field is unique on its own and the platform has no composite key, and `needs` names the composite; (4) otherwise **no identifier**, and `needs` lists the candidates with their labels. A class name plus a suffix (`schoolCode` on `School`) or the order of suffixes is not evidence: a code can be one part of a longer key. It stays a question either way. No candidate recommends no identifier, which is also an answer the Developer may give | `unique: true` and `required: true`, since a record lookup resolves on it; it is also the recommended `display` field wherever the class is a relationship target (§ How a link is realized). No other field is `unique`: the model has no channel for uniqueness (`HasKey` is skipped and SHACL cannot say it), so any other is a review item with its evidence |
| a data property with more than one value and no `sh:in` | a `part` entity holding one row per value, with a relationship to the owner |
| `rdfs:label`, `rdfs:comment` | `displayName`, `description`; a description is at most 512 characters, so a longer comment is shortened to fit |
| the property's local name | `property` |

**Names the platform accepts.** This list is the one statement of the name rules, and the compiler's `plan` is the check: it refuses a breach offline; `create` stays the final authority (`INVALID_NAME`, `NAME_RESERVED`, `RESERVED_LANGUAGE_KEYWORDS`), and its refusal wins over any list.

- **Entity:** letters and digits, starting with a letter, 3–100 characters. No name the platform reserves, in any letter case: `Order` and `Group`, and the C# and VB keywords. Entities and choice sets share one namespace per folder, because a choice set is stored as an entity: no two of them, of either kind, share a name or a display name in any letter case.
- **Field:** letters and digits, starting with a letter, 3–100 characters. No name the platform reserves, in any letter case (`Order`, `Group`, the C# and VB keywords), no field named `Id`, `CreateTime`, `UpdateTime`, `CreatedBy`, `UpdatedBy`, `RecordOwner` or `Version`, and none named like its own entity in any letter case (a property `School.school` in entity `School`). A property whose local name breaks a rule gets the field name `<localName>Value` (`school` → `schoolValue`, `order` → `orderValue`) — never the class name joined to it, which repeats the entity (`schoolSchool`) — and keeps its name in `property`. A name still invalid after that is an exception. Within one entity, no two fields share a name in any letter case.
- **Choice set:** letters and digits, starting with a letter, 3–100 characters, and no C# or VB keyword in any letter case. It may take `Order` or `Group`.
- **Choice value:** letters and digits, starting with a letter, 3–64 characters, and not a C# or VB keyword as written (`true` → `IsTrue`); its label keeps the model's word. When any value of a set is under 3 characters, every value of that set takes its property's local name as a prefix, both parts starting with a capital (`Atom.element` `b`, `br` → `ElementB`, `ElementBr`; `Client.gender` `F` → `GenderF`), so the set stays uniform.
- **Display name:** at most 128 characters. Within one entity, no two fields share a display name in any letter case. Name a choice set's display name for its entity and property (`Card type`, `Zip code type`), never the bare property label.

### How a link is realized

A Data Fabric relationship field holds the target record's system `Id`, which exists only once that record is created. So a relationship is possible only **between natives**: the target is created first, and a record's link is set by turning the target's business key into its `Id`. A federated entity cannot be a relationship target at all. Every link takes exactly one realization, and each is a decision whose `why` the Developer reads in the review:

| Link | Realized as | Why |
|---|---|---|
| native → native, to-one (`sh:maxCount 1`) | one `RELATIONSHIP` field on the to-one side, with a `display` field the Developer chooses; a link and its declared inverse are one relationship, on the to-one side (the required side when both are to-one), and the inverse side gets no field | Data Fabric keeps integrity, and the target exists before the field |
| native → native, to-many with no inverse, or many-to-many | a `junction` native with a `RELATIONSHIP` to each side; its `realizes` names both sides with role `junction`, as a federated junction's does | a field holds one value |
| native → federated | a plain key field typed from the federated class's key column (phase 2 § Native lane), joined in the target mapping | a federated entity cannot be a relationship target |
| federated → federated, where either class is in an access-path group (§ What the usage profile overrides) and the link is not through a junction object; taken before the rows below | a join in the target mapping between the entities the two classes are mapped from, on the pair phase 3 bound, after the data check (phase 3 § Join feasibility). A `review` pair is written as the pair its exception recommends, and the entity the domain class is mapped from cites that `E<n>`. A failed pair is recorded as a `mapping join` with no join written: its open `E<n>` blocks the `po:` entry, and no entity cites it. Where both classes are mapped from one access-path entity, the link is a `fold` when its pair reads one field on both sides, and otherwise a `mapping join` of that entity with itself on the pair, under the same data check. A pair phase 3 did not bind and check is an exception against the link (§ Stops) | a class in an access-path group is mapped from that group's entity alone, so a fold in another entity no longer carries its link. One row of a single-source entity carries a link only when both ends are that row |
| federated → federated, same star | folded as a spoke off the primary (§ How to choose a partition) | one entity, one query |
| federated → federated, to-many through a junction object | a `junction` federated entity: the junction object is the fact, each side a dimension that stays its own entity (§ The federated junction) | a mapping join is one hop, and the junction's columns hold the join keys, not the sides' subject keys |
| federated → federated, across stars or connectors | a join in the target mapping, after the data check (phase 3 § Join feasibility) | a star cannot hold a chain; the data is the only evidence the join holds |
| federated → native | a join in the target mapping on the native side's key field; a federated entity that holds the native as a source joins on that field, or on the native's `Id` selected under a name of its own | no relationship can leave a federated entity |

A link whose two ends are the same native class (an employee's manager) is a `RELATIONSHIP` to its own entity when to-one; the compiler creates the entity first and adds the field once the entity's id exists. Two classes whose to-one links require each other form a cycle the compiler refuses: the model's own check forbids that pair, so meeting one is an input defect.

### The native extension

A class held in an external system whose process also **writes** some of its fields fits neither lane: a federated entity is read-only, and a native one would copy the external records. Realize it as a federated entity over the connection plus a **native extension**: a native entity, role `extension`, keyed on the external key column, holding only the fields the process writes, joined into the federated entity as one more source. This is a decision taken only on process context — never because a field exists — and its `over` names the alternative of dropping the written fields.

### The federated junction

A to-many link whose source stores it in a junction object (an attendance row naming a member and an event) is realized as a **fact entity over the junction, with the sides as dimensions**. Each side keeps its own entity, its attributes and its subject. The junction entity holds only what the link needs:

1. **The junction object is the primary source.** Its declared key is the junction entity's key.
2. **Each side's object is folded in on one leg**: the junction's reference column joined to the side's column whose values it holds (source mapping guide § Object properties rule 2), each leg checked at phase 3 like any join: that column unique on the side, and the reference's containment in it reported.
3. **From each folded side it selects that side's subject key column and the leg's join column, nothing else.** The compiler requires a join's field to be selected on both sides, so the join column comes too; the side's attributes stay on the side's entity, so nothing is copied and the dimension stays the one place its data is read.
4. **One fold per side object.** The CLI refuses a second join to the same related object (`Duplicate join target`). A junction with two columns to one object (a bond naming two atoms) is two junction entities, one per column, each carrying the same property.
5. **It owns no class.** In the partition manifest its group's `classes` is empty, so each side's class stays in its own group; the pattern is `federated junction`, and the link record names it in `on`. In the entities manifest its `realizes` names both sides with role `junction`.
6. A reference with no matching row on a side reads as null through the fold, and the link is simply absent for that row; report the orphan share from the leg's containment, or say that it was not measured when the containment is null.

The target mapping writes the link from the junction entity in one block, from the two folded key columns ([data-model-mapping-guide.md § A federated junction](data-model-mapping-guide.md#a-federated-junction)). It is decided with its `D<n>`, and the Developer reads the legs' verdicts in the review.

### The lane split for natives

Native groups are recorded in the partition manifest beside the federated ones: one record per native entity, its pattern (`native`, `native part`, `native junction`, `native extension`), the classes it carries, and its entity name — the class's local name, made valid by § Native fields' naming rules.

### The federated partition

**The partition is a decision, not the identity.** One source object is not one entity, and one class is not one entity. Several classes fold into one entity when they draw on the same star; one class spreads across several blocks over one entity, or over two entities when phase 3's § A class that needs more sources than fit landed there, or when the usage profile gives its table an entity of its own (§ What the usage profile overrides). The bounds:

| Count | Floor | Ceiling |
|---|---|---|
| Entities | a star cover of the matrix | M, one per class |

M = classes. The block bound is phase 3's, where the blocks are authored.

### How to choose a partition

**Absent process context, fold maximally: emit the fewest entities the constraints allow, using Data Fabric's expressivity in full.** An external object gets its own entity only when something forces it, never because the model happened to name two classes. The procedure below is the method that chooses **within** § Forced to stand alone and the entity bound above, never around them.

**Why folding is the default and not a preference.** Every join this pipeline emits is an equality between two columns, which is exactly what a federated entity expresses natively. So where a relationship is expressible as a join, a separate entity buys nothing and costs a second query at read time. **Splitting is the thing that needs a reason; folding does not.**

Five of the eight dimensions are computable from the artifacts. The three that are not are process context, and they override the default where they are supplied rather than being asked for before it runs. One of them, the entry point, has a rule so far (§ What the usage profile overrides):

| Dimension | Discriminates | From |
|---|---|---|
| where the data lives | native vs federated | `:sourceOfRecord` |
| fan-out | a to-many edge can never be a baked spoke | `sh:maxCount` |
| envelope fit | at most `MAX_SOURCES` sources, a star off one primary | the correspondence matrix |
| closure | a group with an edge crossing its boundary is not closed — **does not bind here**: a crossing edge becomes a target-mapping join. Computed anyway, because it is what the composite decision later runs on | the matrix |
| relationship cycles | a cycle cannot be plain native relationships — **does not bind here**: no reference becomes a `RELATIONSHIP` field in the federated lane | the matrix |
| read vs write | federated is read-only | **process — override** |
| query shape | which objects are traversed together | **process — override** |
| entry point | whether an access starts from a class's records rather than reaching them from another class in that access | a usage row's `class` — **override** |

In order:

1. **Build the to-one subgraph**: every object property carrying `sh:maxCount 1`. To-many edges are excluded — they cannot fold, because a row would multiply, and they are a forcing condition at step 3.
2. **Classify every class on that subgraph** — **always-fact** (outgoing to-one edges only), **always-dimension** (incoming only), **isolated** (neither), **hybrid** (both). **Only hybrids are a real choice**; the other three are decided by their edges. Record the classification and its basis in the manifest, or the cover cannot be re-derived.
3. **Remove what is forced to stand alone**, each with its ledger reason: the target of a to-many object property; a class in a chain position, since a join off a spoke is refused by the star check; any class whose own cells already exhaust `MAX_SOURCES`.
4. **Cover the rest with stars, greedily, widest first.** A spoke may be absorbed into a hub's entity only when **all** of these hold:
   - the join is an equality on the pair phase 3 bound, and its join check is not `fail` (a warning does not count against it);
   - the related side's field is the key that object is bound on;
   - the related object is reachable **directly** off the primary, not through a third;
   - the resulting entity stays within `MAX_SOURCES` sources, counting the fact.
5. **Tie-break, so the result is reproducible.** When two hubs could absorb the same spoke, or two covers have equal cardinality: prefer the hub with more absorbable spokes; then the hub supplying more data properties; then the lexicographically smaller class IRI local name. **State which tie-break fired**, in the group's `tieBreak`.
6. **Record the cover in the ledger** as a decision per group, with the alternatives it was chosen over. A chain cut is one of them: a chain cannot collapse into one entity, so every path longer than one hop is cut somewhere, and where the model sees a path the platform sees a hub with spokes.
7. **Apply the usage profile**, when one was handed over (§ What the usage profile overrides). The cover of steps 1–6 is the default it overrides, and stays recorded as such.
8. **Name each group** (§ Entity names).

**The procedure is greedy, not provably minimum** — a minimum star cover is set cover, and an exponential search is not worth the certainty. Greedy plus a stated tie-break is **deterministic**, which is the property that matters: the same input yields the same partition, so a difference in output means the pipeline changed rather than the agent's mind. **Do not describe the result as "minimum".**

**What process context overrides.** Where process context *is* supplied, it decides the hybrids and can override a fold: *read versus write* — a federated entity is virtual and read-only, so a class the process writes cannot be one, and when its `:sourceOfRecord` names an external system **and** the process writes it, neither lane serves it, so write the exception and name the conflict rather than picking a lane (not raised from a usage-profile row yet: § What the usage profile overrides); and *query shape* — which objects the process traverses together. **A supplied context that splits a foldable star is a decision with its reason in the ledger, not an exception.**

**What reverse multiplicity cannot tell you.** `sh:maxCount` gives outbound to-one only and `InverseFunctionalObjectProperty` is inert, so **one-to-one and many-to-one are indistinguishable** from the artifacts, and nothing upstream supplies the missing half. Step 2 therefore classifies on edge *direction*, not on parent-side uniqueness: a class that reads as a dimension of two facts may be a fact in its own right. That is why a hybrid is the one real choice — and absent process context it is folded, not inferred into a role the artifacts cannot support.

**Forced to stand alone.** A group cannot absorb a class when any of these holds:

| Signal | Why |
|---|---|
| a to-many target — no `sh:maxCount` on the object property | the row would multiply, and the entity stops having one row per key |
| a chain position — the only join available is off a spoke | refused by the star check: every join's `source` must be the one primary |
| its own cells already exhaust `MAX_SOURCES` | nothing is left in the budget to join it into |

Independent consumption is not one of them: it stops no absorption. It gives a class's table an entity of its own beside the group that absorbed it, and only a usage row can show it (§ What the usage profile overrides); never infer it from the model.

Fan-out itself is not an R2RML problem: duplicated host rows repeat the same subject and the same triples, which is idempotent in RDF. The to-many exclusion rests on the Data Fabric constraint alone. Do not argue it from the mapping — that makes the rule look stronger than it is.

### What the usage profile overrides

The usage profile (`<MODEL_NAME>-usage.json`, pipeline guide § Principles rule 12) lists the solution's access patterns: per component, each class an access starts from and the classes read with it. A rule here reads named fields of its rows and fires on a stated condition over the default cover of steps 1–6 and the bindings of the source YARRRML. One rule is defined, and it reads `class` and `access`. No rule here reads `with`: the profile checks below test it, and phase 7 derives each row's ways from it ([data-model-check-guide.md § The access contract](data-model-check-guide.md#the-access-contract)). A hybrid stays folded. A `write` or `read-write` row on a federated class changes no lane and raises no exception at this step: the read-versus-write exception of § How to choose a partition is not raised from a profile row yet, and the class stays federated. The read side of a `read-write` row is applied as a `read` row's is. A federated entity is read-only, so the entities do not serve the write: the review lists each such row (§ The Developer review) and check 9 fails it. No profile: the default stands and nothing is logged.

**Check the profile first.** Six checks. A row that fails any of them is not applied, whichever field failed, and the others are. Each failed row gets one `exception`, however many checks it failed: `subject` and `blocks` name the `use:` row, since applying the row is what does not happen, `needs` says what to correct, and `recommends` is to apply no rule for that row. Rows that share an id share one exception. A row with no `id` is named in `needs` by its position in `rows`, and its `subject` and `blocks` name the usage profile's path. The file's `model` and `source` are written by the bootstrap and are not checked here.

1. Each `id` is `use:`, its own row's `component`, a slash, its class's local name, a slash and a positive integer. Rows that share an id all fail.
2. Every row field is present, and `access` and `evidence` each hold a value of their vocabulary.
3. `class`, and every id in `with`, is a class of the typed model.
4. No two rows of one component share `class` and the set of `with`. Rows that share both all fail.
5. Each class of `with` is connected to `class` by object properties of the typed model, followed in either direction, through classes of the row alone (`class` and `with`).
6. A `write` or `read-write` row has an empty `with`: a write reads no other class, and a read with other classes is a `read` row of its own (artifact-shapes guide § Shape — the usage profile).

**Independent consumption** fires once per source object. Take T, an `obj:`. Its **spoke cells** are the cells over T that sit in a group of the default cover whose `primaryCell` is over another object and is a cell of another class: each such group holds T as a joined source, for a class it is not built around. A `federated junction` group is never looked at and holds no spoke cell. The rule fires on T when both hold:

1. at least one applied row with `access` `read` or `read-write` has, as its `class`, the class of a spoke cell of T: an access starts from that class's records;
2. every class of a spoke cell of T is bound to T alone: no block of the source YARRRML typed with that class (`[a, ont:<Class>]`) is over another object. A block over a junction object carries no class and is not counted.

When 1 holds and 2 does not, the rule is not defined for T, because an entity over one object cannot carry a class bound to several. Nothing is added for T. Each row that met condition 1 gets one exception, covering every object it met the condition on: `subject` the `use:` row and each such `obj:`, `blocks` the `use:` row, as for a failed check, `needs` naming each class of their spoke cells that is bound to several objects, `recommends` leaving the default cover as it is.

A native, reused or dropped class has no cell in a group. A cell in a group whose `primaryCell` is over T is no spoke cell: that entity already holds every record of T beside that cell's fields. Nor is a further cell of the class its group's `primaryCell` belongs to: that class is read from its primary. None of these makes T fire. T can be the primary of one default group and a joined source of another. The rule then fires on the spoke cells alone and adds a second entity whose primary is T, because no group of the default cover is ever changed.

It adds an **access-path group** for T: `cells` the spoke cells of T, `classes` their classes, `primaryCell` the spoke cell of the class among them with the lexicographically smallest local name, compared by Unicode code point. A class with no row of its own rides with its table. The group's name is derived as it is added (§ Entity names). Every group of the default cover keeps its cells: T stays a joined source there and becomes a primary here.

The firing is one `decision`: `subject` the `obj:`, the added `grp:` and every row that met condition 1; `chose` the added `grp:`; `over` one entry, that the spoke cells of T stay only where the default cover put them, naming the `grp:` ids that hold them; `why` the rule's name and each row's `evidence`. Where the group carries several classes, `why` also names the classes whose stem the name did not take.

**The rule's records follow step 8's.** The rule is evaluated here, at step 7. Its firing decision, then its touch point, are written after step 8's rows, so the default cover's record stands whole ahead of what overrides it. Links are realized after that, on the groups as they then stand (§ How a link is realized), and the link half of § Stops is evaluated then, never on the default cover alone. A link the first row of that table settles has its own decision: `over` names what the default cover alone gives the link, which is `fold`, a join between other entities, or no realization; `why` cites the firing decision and, for a `review` or failed pair, its `E<n>`.

**Why the default does not serve it.** Every join is a `LeftJoin` from the primary (pipeline guide § Hard constraints). A row of a joined table that no row of the primary links to is in no row of the entity: an account with no work order is in no row of the work-order star. A component that reads accounts as an entry point cannot be served from it, and nothing in the model shows that such a component exists.

**Why the default group keeps the table.** No rule removes a joined source yet, and a federated entity stores nothing, so the second entity copies nothing. Whether a join that fewer than two components read is kept is not decided here.

An access-path group:

1. is `federated single-source`: every one of its cells is over T, whose key phase 2 already required, so no group check can fail. It can hold several cells, one per class of T's spoke cells;
2. takes the stem of its primary cell's class as its name (§ Entity names) and counts toward the entity bounds (§ The federated partition);
3. is recorded with `forcingSignal` `independent consumption`, its `property` null, and in `usage` the `use:` ids of its decision's `subject` (§ The partition manifest);
4. is an entity of the manifest whose `realizes` names each of its classes with role `owner` and which cites the firing decision. In the entity of each default group that holds a spoke cell of T, that cell's class has role `view`, and that entity cites the firing decision too: the entity carries the class's fields, and the class is mapped from the access-path entity ([data-model-mapping-guide.md § A class with an entity of its own](data-model-mapping-guide.md#a-class-with-an-entity-of-its-own));
5. has its links' fields selected where they live. For each link the first row of § How a link is realized settles as a join on a pair that passed its check or is under review, each field of the pair is selected in the entity the class at that end is mapped from, in the source over that field's object. The entity the domain class is mapped from, whose block holds the `po:` entry, cites the link's decision and, for a `review` pair, its `E<n>`; the other entity cites that `E<n>` too when it selects its field for no other reason than such pairs. A failed pair selects nothing;
6. puts one `(connection, object)` pair in more than one entity. The compiler's `plan` accepts that. Record a touch point whose `subject` is the `obj:` and every star or single-source `grp:` with a cell over it, whose `chose` is that pair kept as a source of each of those entities, and whose `why` carries the fallback: a create that refuses the pair is phase 5's exception against the entity the refused step creates, which can be any entity over that object; that entity is not created, and check 9 fails each row with reading access whose `class` that entity would have held as its primary (pipeline guide § The ledger rule 6);
7. is held back as any entity is: under a deferral (pipeline guide § The ledger rule 7) its classes are reported deferred, as that rule says, the default entities keep those classes with role `view`, no link is realized again, and check 9 fails each row of its `usage` with the deferral's `E<n>`.

**Reversible, so a prediction may drive it.** The group is one federated entity that stores nothing. Removing it later is the rerun guide's federated removal, with the Developer's approval ([data-model-rerun-guide.md § The three diff classes](data-model-rerun-guide.md#the-three-diff-classes)). A row with `evidence: inferred` fires the rule as a `stated` one does; the review says which it was (§ The Developer review).

### Entity names

Derive, check, and never silently rename.

1. **Derive the stem from the group's primary cell's class** IRI local name: drop non-alphanumerics, keep the rest in PascalCase. The stem alone is the entity name only for a **one-class group** — there the entity *is* the class. Two cases take a suffix on the stem, because the name has to distinguish the entity from the class it was named after:

   | Group | Name | Why |
   |---|---|---|
   | one class | the stem — `PartReservation` | entity and class are the same thing |
   | several classes folded onto one star | the stem, unsuffixed — `Invoice` + `Vendor` → `Invoice` | folding is the default, so a suffix marking it would be on almost every entity; and the name must not move when the partition does |
   | one class over two entities (the two-entity cover of phase 3) | stem + a suffix naming what distinguishes each group | two groups cannot both take the stem, and the suffix is a decision carrying the other candidate in `Over` |

   The suffix is part of the derived name and goes through rule 2 with it. An access-path group (§ What the usage profile overrides) takes the stem of its primary cell's class, which is the class among its classes with the smallest local name, so the name does not move with the usage rows; every other group that holds its table keeps its own name.
2. **Check the name against § Native fields, names the platform accepts**; `plan` is the check (phase 5).
3. **A name failing either is an exception**, carrying the derived name, the constraint it broke and one proposed alternative for the user to confirm. Never rename silently: the entity name is what `table:` carries in the target mapping and what the caller's Data model objects row (a genome's) names, so a rename nobody saw is a rename nothing else follows.
4. **Naming owners split by layer.** Relational identifiers — object and field names — belong to discovery and are never invented. UiPath identifiers belong to this phase, and in the federated lane that is the **entity name only**: a federated entity's column names are derived by the CLI at create and read back at phase 6 ([data-model-mapping-guide.md § Column names](data-model-mapping-guide.md)), never chosen here. Table name and entity name stop being the same string the moment a group folds several objects into one entity.

### Reused entities

A class the caller names an existing tenant entity for (a genome's Existing cell) is realized by that entity, never created. Only the caller or the user names one; a name match found here is never a reason to reuse.

1. **Resolve it** through `uipath-platform`, in the caller's tenant folder, else at tenant level: exactly one entity of that name, read with its fields. None, or more than one, is an exception that blocks the class and recommends creating it; the Developer chooses at the review.
2. **Compare it with the class.** Each data property needs a field of a type it maps to (§ Native fields). A missing field or a type that differs is an exception naming the field. A reused entity is never changed: no field is added, retyped or renamed.
3. **Record it in the partition manifest's `reused`**, never in `native`, `federated` or the manifest's `entities`: nothing is compiled for it. Phase 6 maps it from the fields read at step 1, and phase 7 counts its class realized.
4. **A link to it is not a `RELATIONSHIP`.** The compiler refuses a relationship to an entity not in the file, and a native source of a federated entity must be a native of the file. Each such link is an exception: recommend a plain field holding the related record's `Id`, or no link. Never a type substituted silently.
5. **The review shows each reused entity** beside the created ones, with step 2's result.

### The partition manifest

`<MODEL_NAME>-partition.json`, beside the `.ofn`. Shape: [data-model-artifact-shapes-guide.md § Shape — the partition manifest](data-model-artifact-shapes-guide.md). Ten rules on it:

1. One record per group. **In the default cover every cell is in exactly one group**; a `federated junction` group is not counted, since it holds no class. The two-entity cover of phase 3 splits a class's cells between two groups, both flagged in `forcingSignal`. An access-path group repeats the spoke cells of its table and carries the `forcingSignal` (§ What the usage profile overrides). Which entities hold a class's fields follows from where its cells are; which entity a class is mapped from is the target YARRRML's to record.
2. `primaryCell` is the cell whose object every join starts at; a single-source group of the default cover repeats its only cell there; an access-path group names one of its cells (§ What the usage profile overrides).
3. `forcingSignal` is null when nothing forced the boundary, and names the § Forced to stand alone signal otherwise, or `independent consumption` on an access-path group, with the `op:` that forces it, which is null for `independent consumption` — so a rerun can tell a cut that was forced from a cut that was chosen.
4. `native` holds one record per native entity (§ The lane split for natives), and **every native class appears in at least one**. Omitting it is how a class disappears.
5. `dropped` holds every class realized in neither lane and not reused, with the gate or exception that dropped it. A class of the model is in a `federated` group, a `native` record, `reused` or `dropped` — never in none.
6. `links` holds one record per object property: its realization (§ How a link is realized) and the `D<n>` that chose it.
7. **`toOneSubgraph` and `classification` are the procedure's own inputs, written down.** Step 1 built the subgraph and step 2 classified every class on it; without both recorded the cover cannot be re-derived, and a deterministic partition nobody can re-derive is indistinguishable from a guess.
8. `tieBreak` names which tie-break of § How to choose a partition step 5 fired, and is null when none did. It is the reason the cover was taken, which reproducibility alone does not supply.
9. `expectedCollisions` lists the external field names appearing on more than one of the group's sources. It says where phase 6 will find a rename; **it never predicts the renamed column**, which is read back off the created entity ([data-model-mapping-guide.md § Column names](data-model-mapping-guide.md)).
10. `usage` names the `use:` rows a group exists for, and is empty for every group of the default cover. It separates what process context added from what the artifacts alone produce, so a rerun can tell which groups rest on the profile ([data-model-rerun-guide.md § The three diff classes](data-model-rerun-guide.md#the-three-diff-classes)).

### The manifest

`<MODEL_NAME>-entities.json`, beside the `.ofn`: every entity, field, choice set, source and join the run will create, in the compiler's format, written from the partition manifest and the decisions above. Shape: [data-model-output-shapes-guide.md § Shape — the manifest](data-model-output-shapes-guide.md). Five rules on it:

1. **Definite or pending, never blank.** Every value the compiler needs is in the file — a length, a precision, a display field, a join pair. A value the run could not settle is written as its exception's `recommends`, and the field or entity it sits on names that `E<n>` in `decisions`, so the Developer reviews the whole proposal with every open question marked on it. Phase 5's `plan` refuses each cited exception that no resolution closes, so a recommendation is never created as a decision. A class is left out of the manifest only when its exception has no value to write at all (no object, no key); a `review` kind is never written to get past the gap.
2. **Every entry names its decisions.** An entity or field shaped by a choice — a default length, a split, an extension, a link realization, a join verdict — carries the `D<n>` ids in `decisions`, so the review shows why and a rerun knows what a different answer re-opens.
3. **`property` on every field that carries one**, as the property's local name, and `namespace` set to the model's namespace — the trace from each column back to its IRI starts here.
4. **Federated sources name what discovery found**, verbatim: the connection's tenant name, the connector key, the object, the external field names. No column is renamed: the CLI derives column names at create (phase 6).
5. **Natives before federated, by construction.** A federated entity may take a native extension as a source; never the reverse. The compiler orders creation; the manifest's own order carries no meaning.

### The Developer review

**The one approval of the run.** Show the Developer, before anything is created:

1. **The trace:** one row per class → entity and role; one row per property → entity field, or the source field for a federated class.
2. **What is not realized:** every dropped class with its gate or exception, and every open exception with its recommendation.
3. **Every choice with its reason:** splits, junctions, copies, extensions and folds; each link's realization (§ How a link is realized); each join's data-check verdict, with its numbers; each warning, a join that passed with a containment below the threshold or not measured, which cites its `jn:` id and no ledger row; and every join to a native reported as unverified; each group the usage profile added, with its `use:` rows, whether each was stated or inferred, and what it was chosen over; the profile's rows that failed a check, each with its exception, or the plain statement that every row passed, which cites nothing; each `write` or `read-write` row on a federated class, with the statement that its entity is read-only; and each `use:` row no rule fired on, with every group that holds a cell of its class and that group's decision.
4. **Every default:** lengths, precisions, `xsd:time` fields — one list.
5. **The display field per relationship target.** Never default it silently, but do not ask one question per target when the answers have one shape. Every target whose identifier is definite gets **one** exception for all of them: it lists each target with its identifier as the recommended `display`, and every `RELATIONSHIP` field to those targets cites it. The Developer accepts it whole or names the targets to change. A target with no definite identifier (none, or an open identifier question) is its own exception, recommending the field its identifier answer gives, or `Id`.
6. **Unverified platform behaviour** this run relies on, as touch points (pipeline guide § The ledger rule 6).

**Compile before you show it.** Delegate the compiler's `plan --ledger` on the manifest to `uipath-platform`, the same delegation phase 5 uses ([data-model-emission-guide.md § Phase 5](data-model-emission-guide.md#phase-5--create-the-entity-set)) — never the script by path — with the plan written to `<MODEL_NAME>-plan.review.json` beside the `.ofn`, which is not a pack artifact, since `<MODEL_NAME>-plan.json` is phase 5's. `plan` reports the open exceptions beside every other refusal in one response. The only refusals it may return are the open exceptions the manifest cites, which are this review's questions. Any other refusal (a reserved name, a shared display name, a field named like its entity) is fixed in the manifest before the Developer sees it, so an approval is never spent on a manifest the platform would refuse.

The review is read from the files, never only from chat: name the manifest and ledger paths, and every row of the review cites its `D<n>` or `E<n>`, or for a warning its `jn:`. Change the manifest on each answer, and log each answer as a `resolution` or a new `decision`. **Wait for approval.** Without it, phase 5 does not start; a run with no Developer to ask stops here and hands over the manifest with the review as an open item.

### Stops

A group that exceeds `MAX_SOURCES`, or whose cells do not form a star off one primary, is an exception against the group and runs the procedure of phase 3 § A class that needs more sources than fit — never a group to split silently. A link whose realization the table above does not settle is an exception against the link.
