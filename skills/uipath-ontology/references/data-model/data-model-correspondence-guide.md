# Data Model Correspondence Guide — phase 3, bindings and join checks

Phase 3 of [data-model-pipeline-guide.md](data-model-pipeline-guide.md): which class draws which properties from which discovered object, and whether each join across external objects holds on the data. Read it at phase 3 when at least one class is federated. The source YARRRML syntax is [federated-source-mapping-guide.md](federated-source-mapping-guide.md); the principles and hard constraints stay in the pipeline guide, and the ledger rules in [data-model-ledger-guide.md](data-model-ledger-guide.md).

## Phase 3 — Correspondence

**Native lane: deterministic, and written nowhere of its own.** Each native class's properties are its own entity's fields, one for one, and its subject is the platform's `Id` (`$(Id)` in the target mapping). Phase 4 records the realization; nothing here is a choice.

**Federated lane, below.** **Responsibility.** Decide which class draws which properties from which discovered object. Nothing in the model names an external object and nothing in discovery names a class, so this is the one phase that cannot be made deterministic: propose from the discovered names, confirm with the user, then map property to field. Then test every join that crosses external objects against their data (§ Join feasibility).

**Handoff.** The **source YARRRML** — the correspondence written down, one block per (class, object) pair where the class draws at least one property from that object. The matrix and the file are one artifact: a cell is a block. It is the only place the bindings, the subject keys and the reference fields exist, so nothing downstream reconstructs them. Syntax: [federated-source-mapping-guide.md](federated-source-mapping-guide.md).

**How many blocks.** `max(M, N) ≤ blocks ≤ M × min(N, MAX_SOURCES)`, for M classes and N distinct source objects. The floor holds because every class needs at least one block or it has no manifestation at all, and every object needs at least one or it is not part of the model. Once N exceeds `MAX_SOURCES` the ceiling becomes `M × MAX_SOURCES` and a class can no longer reach every object: the complete case stops being merely wide and becomes unrepresentable. The 1:1 diagonal other tooling assumes is the floor with M = N. A **sparse** matrix is what keeps the entity count tractable: as it fills, every entity becomes a wider join and the `MAX_SOURCES` budget is spent before any folding can happen.

**Shape.** Per cell: the class, connector key, connection id, source object name, and the property-to-field pairs with each field's **discovered** type, so phase 7 can check it against `sh:datatype`. Per class: which cell is the **primary** — the object every join starts at — and the key each cell reads to mint that class's subject.

**Four conditions, all checkable here.** Check all four before writing any cell:

1. At most `MAX_SOURCES` cells for one class (§ A class that needs more sources than fit).
2. Every non-primary cell joinable **directly** off the primary. A chain — a join off a spoke — is refused by the star check with *"Joins must form a star — every join's `source` must be the same primary source"*, a plain error carrying no code. `INVALID_JOIN` is a narrower thing and not this: it covers a join side naming an object that is not one of the entity's sources, and a join of a source to itself.
3. Every cell of a class yields the **same subject key**. Identical subjects are the only thing that makes several blocks describe one object instead of several. Which candidate objects can satisfy that is a decidable test, not a judgement — see § A class over several objects below.
4. The key column of every class folded into another class's entity appears among that entity's selected fields. A folded class still mints its own subject in the target mapping and has nothing to mint from otherwise.

**No key, no individual.** Every external table a class binds to carries a key: its declared primary key, or a nominated one ([data-model-ingest-guide.md § A nominated key](data-model-ingest-guide.md#a-nominated-key)). OWL 2 QL names an individual only by IRI, the subject IRI is minted from that column, and a relational row offers nothing else. That column does triple duty: it mints the subject, it is what the class's other cells must mint an identical subject from, and it is what the federated star joins on.

**Fields spanning several objects is the ordinary shape, not an edge case.** A federated entity takes one primary object and joins the rest, so a class may bind to several objects and carry one block per cell — all minting an identical subject. Two conditions bound it, and they are conditions 1 and 2 above. A class whose sources form a chain rather than a star is the case that does not fit.

### A class over several objects

Condition 3 says every cell mints the same subject key. **Which objects can be a cell follows from that, and the test is decidable.** The class has no declared key — `HasKey` is rejected, so nothing in the `.ofn` says what identifies an instance. Its key is the **primary cell's declared primary key**, fixed here, flowing upward from the physical layer.

A further object qualifies as a cell of the same class **only if its own key, declared or nominated, carries that same value**. It must be a 1:1 extension of the class, which makes the join primary-key to primary-key by construction. Three candidates that look workable and are not:

| Candidate | Why it fails |
|---|---|
| the shared column is **not** that object's primary key | the object permits many rows per key, so the cell mints one subject repeatedly and the entity stops having one row per key |
| a **parent** reached from the primary | its primary key identifies the parent, never the class, so no column in it can mint the class's subject at all |
| an object keyed on a different value space | the cells cannot agree on a subject, and reaching it needs a chain the star check refuses |

**The column names differ and that is expected.** `emp_details.id` and `emp_compensation.emp_id` are the same value under two spellings; each block's subject template reads **its own object's** primary-key column, and condition 3 is about the value, never the name. Do not look for one spelling across the cells.

**What no channel can verify.** That two primary-key columns share a value space is unobservable — no connector declares a foreign key, and the metadata carries nothing that relates one object's key to another's. Two GUID primary keys in one database is the strongest evidence available and it is still inference. So a multi-cell class is a **decision**, recorded with the evidence it rests on and what it was chosen over, never a fact the discovery record asserts. A class whose extension cannot be justified that way stands alone.

**The contrary direction needs none of this.** Several classes reading **one** object — different column subsets of the same table — requires no shared key at all, because each class mints from that object's primary key and they are different classes with different subjects. That case is unconstrained and is where most of a sparse matrix's second dimension comes from.

**An object property carries a second question.** A data property asks only which field holds the value. An object property asks that **and** whether the pair of fields can carry the join: a usable field on both sides and, for a fold, the related side's field being the key the related object is bound on and the related object reachable directly off the primary. Usually yes — which is why the check gets skipped. When it is no, the axiom is still sound and the binding is still wrong, and that is a **different** exception from "which field is it".

### A class that needs more sources than fit

More than `MAX_SOURCES` objects for one class is an exception whose `Needs` cell names three options and what each costs. **Compute first, then ask** — a stop condition is not a procedure, and a user handed "this class is too wide" cannot answer it.

1. **Rank the cells** by how many of the class's properties each supplies, and name the cheapest — the cells whose removal costs the fewest properties, with the properties listed, not counted.
2. **Test a two-entity cover.** Partition the cells into two groups where each group is at most `MAX_SOURCES` cells, is a star off its own primary, and carries the class's subject key column. Report whether such a cover exists and what it is. A class legitimately has one block per entity, so two entities for one class is a supported shape rather than a workaround: the target mapping gives the class two blocks minting an identical subject.
3. **Put all three options**, each with its concrete consequence:

| Option | What it gives up | Who acts |
|---|---|---|
| drop the cheapest cells until the class fits | the properties those cells supplied, by name | the pipeline, on the answer |
| accept two entities for the class | nothing structural — one more entity, two blocks for the class, a second star inside the same budget | the pipeline, on the answer, when step 2 found a cover |
| split the class in the model | nothing here: the `.ofn` changes and the run re-ingests | the model's owner. This pipeline never edits the model (pipeline guide § Principles rule 8) |

4. **Write the exception and stop short of the class's blocks.** The pipeline does not resolve it by taking the cheapest option.

**What wins on a hand edit.** The source YARRRML is committed and hand-editable. What it is authoritative for, and what it never carries, is [federated-source-mapping-guide.md § What this file is, and what reads it](federated-source-mapping-guide.md).

**Stops.** Write a ledger exception and stop short of the mapping that would rest on the guess when: two fields of the right type and neither name matches; a field that might be the reference and might be a label; a class two objects could serve; an object property whose field pair cannot carry the join. The exception names the property, the candidates weighed, and why none won. Never pick the better-looking candidate.

**Where the keys come from.** `HasKey` is rejected at ingest, so the key is not in the `.ofn`. Each source YARRRML block's subject template carries it, and this phase's per-cell subject key is what that template must say. Phase 7 checks the two against each other.

### Join feasibility

**A range axiom fixes a join's endpoints, never its validity** (pipeline guide § Principles rule 5), and no connector declares a foreign key. Where both sides of a join hold data, the data is the only evidence. So every candidate join between two **external** objects — a fold across a star, a spoke reached from a primary, a join the target mapping will write between two federated entities — is tested before phase 4 relies on it. A join with a **native** side is not tested: a native entity starts empty, so there is nothing to sample. It is recorded as unverified and stands on the model.

**The test.** For the referencing column A and the referenced key column B:

1. **Sample.** Read up to `SAMPLE_ROWS` (1000) rows of each object, paging until reached or the object ends:

   ```bash
   uip is resources run list "<CONNECTOR_KEY>" '<OBJECT>' --connection-id "<CONNECTION_ID>" --output json
   uip is resources run list "<CONNECTOR_KEY>" '<OBJECT>' --connection-id "<CONNECTION_ID>" --query 'nextPage=<NEXT_PAGE_TOKEN>' --output json
   ```

   Keep in memory, for the computation only, the values of A, of B and of every **candidate column**: each column of B's object whose declared type matches A's, and each column of A's object whose declared type matches B's.
2. **Containment of A in B:** `|distinct(A) ∩ distinct(B)| / |distinct(A)|`, over A's non-empty values. Jaccard, `|A ∩ B| / |A ∪ B|`, is not used: it understates a correct join whenever B is much larger than A, which a key column usually is.
3. **Uniqueness of B:** `|distinct(B)| / |B|` over B's non-empty values. A to-one join needs 1.
4. **Verdict: uniqueness of B is the only gate.** A column *has no reading* when its sample holds no non-empty value (its `distinct` count is 0), whether no row was read or every row read had it empty. `fail` when B has a reading and its uniqueness is below 1: the join would repeat the referencing rows. It blocks the join and anything folded across it — an exception carrying both numbers, the sample sizes, and as `recommends` the candidate column of B's object that is unique and has the highest containment, or `none: no other column of <OBJECT> is unique in the sample`. When B is its object's key, that key is the defect: `subject` adds the `obj:`, and for a nominated key `recommends` is to nominate another (ingest guide § A nominated key). `pass` when B's uniqueness is 1, or when B has no reading and B is its object's key, declared (`primaryKey` in the discovery record) or nominated. `review` when B has no reading and B is not its object's key: its uniqueness cannot be established. Its exception carries both counts and recommends keeping the pair as bound; it goes to the Developer at the phase 4 review, never decided by the run. A rerun whose check passes it closes it (rerun guide § The procedure step 4).
5. **Containment is reported, never judged.** Every join is a `LeftJoin` (pipeline guide § Hard constraints), so a referencing row with no match is a valid row with nothing joined, and a low containment blocks nothing: the join stands, and so does anything folded across it. Containment ranks the candidate columns when a pair is proposed, and the record's `alternatives` lists each pair that replaces one side of the bound pair with a candidate column of that side's object, the other side kept, whose containment reached `JOIN_CONTAINMENT` (0.9) and, where B is replaced, whose replacement is unique in the sample. A `pass` is a **warning** when its containment is below `JOIN_CONTAINMENT`, or was not measured because A or B has no reading (`containment: null`). The phase 4 review lists it with its numbers and its `alternatives`. When A has a reading and the containment is 0, the warning says that no referenced value was found: the pair is wrong, or the two objects hold disjoint data. Where B was read in full (`sampled.to` below `SAMPLE_ROWS`) that is conclusive for the tenant; otherwise the samples are unpaired first pages, and a correct join over a large table can read low too. A warning is no exception, is closed by nothing and blocks nothing.

**Record.** `<MODEL_NAME>-joins.json` — one record per tested join with its counts, ratios and verdict, never a sampled value ([data-model-output-shapes-guide.md § Shape — the join checks](data-model-output-shapes-guide.md)). Logs and the ledger carry the same counts and ratios only. A sample of customer data stays on the machine that read it and is never written to a pack file.
