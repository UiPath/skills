# Data Model Ingest Guide — phases 1 and 2, the typed model and the physical layer

Phases 1 and 2 of [data-model-pipeline-guide.md](data-model-pipeline-guide.md): parse the model into the typed model, then establish each lane's physical layer — derived for native classes, discovered for federated ones, with the connector gates that drop a class. Read it at phase 1. The principles, artifacts, ids, hard constraints and anti-patterns stay in the pipeline guide, and the ledger rules in [data-model-ledger-guide.md](data-model-ledger-guide.md); artifact shapes are [data-model-artifact-shapes-guide.md](data-model-artifact-shapes-guide.md).

## Phase 1 — Ingest

**Responsibility.** Parse the `.ofn` and the SHACL file into one typed model. **No shipped command parses either file** — there is no `.ofn` reader and no SHACL reader in the CLI — so the run parses both itself.

**Handoff.** The typed model, `<MODEL_NAME>-model.json` — committed, because every later walk reads the model from it rather than re-parsing OWL functional syntax. Shape: [data-model-artifact-shapes-guide.md § Shape — the typed model](data-model-artifact-shapes-guide.md). **Where the typed model and the `.ttl` disagree — which a hand edit to either can cause — the typed model wins**, and the disagreement is recorded as a decision. The committed artifact is complete, so no later phase re-parses the `.ttl` to settle it.

**Shape.**

| Level | Fields |
|---|---|
| per class | IRI, label, comment, every annotation, and **`:sourceOfRecord`** — the lane gate |
| per data property | IRI, domain class, the `DataPropertyRange` datatype where the `.ofn` carries one; from SHACL `sh:datatype`, `sh:minCount`, `sh:maxCount`, `sh:maxLength`, `sh:in` |
| per object property | IRI, domain, range; from SHACL `sh:minCount`, `sh:maxCount`, `sh:class` |

SHACL binds to classes through `sh:targetClass`.

**The four constructs the pipeline runs on.** An `.ofn` carrying these and nothing else is a sufficient input; every relational fact of the federated lane comes from phase 2, never from here.

| Construct | Role |
|---|---|
| `Declaration` | the vocabulary — read from the signature, not an axiom |
| `ObjectPropertyDomain` / `ObjectPropertyRange` | the edge graph: every reference and every junction |
| `DataPropertyDomain` | which class each field belongs to |
| `AnnotationAssertion` | labels, comments, `:sourceOfRecord` |

`InverseObjectProperties(P Q)` is read when the model carries it: each of the two properties takes the other as `inverseOf` in the typed model. Phase 4 realizes the pair as one link (partition guide § How a link is realized), phase 6 writes one join for it (mapping guide § Object-property joins rule 4), and phase 7 reads it as one link (access-contract guide § The access contract). A model without it is still a sufficient input.

**`:sourceOfRecord` is the lane gate, per class.** The annotation is read in the model's own namespace. `UiPath` or `UiPath Data Fabric`, in any letter case, sends the class to the native lane (a Business Analysis capture names Data Fabric's own records either way; the second is also a connector's catalog name, and never that connector); any other system name sends it to the federated lane. A model whose classes name a mix of systems is **split by that annotation at phase 4, never forced into one lane**. **No annotation means the source is pending**: the Business Analysis phase closes with a class whose source nobody has named yet, and its check counts it as `sources-pending`. Never a default lane: ask (§ A pending source of record). **An annotation naming a connection, an external object or a field is an input defect** — reported to the model's owner and not worked around, because the model may name a system and nothing narrower.

### A pending source of record

**Ask before phase 2**, because the lane and the connector gates need the answer. One question per pending class, or one listing them all, each with its label and comment. The choices are `UiPath` (native) and the `Name` of every connector `uip is connectors list` returns. Recommend the source of record the caller names for the class (a genome's Data model objects row, its Open Decision answered), when it names one; otherwise recommend one only where the class's label or comment names a system, and none when neither does.

1. **On an answer**, write exactly one axiom into the `.ofn`: `AnnotationAssertion(:sourceOfRecord :<Class> "<answer>")`, adding `Declaration(AnnotationProperty(:sourceOfRecord))` if the model has none. Change nothing else, and keep every other byte of the file. This is the one edit pipeline guide § Principles rule 8 allows.
2. **Log it:** an exception *source of record pending* naming the class, and a resolution closing it with `decided` set to the answer and `why` carrying the `.ofn`'s hash before and after the edit. The pack manifest's `inputs` then carry the new hash, so a rerun sees the edited file as its input.
3. **Re-ingest the class**, which now has a lane and goes through gate 1 like any other. Report the edit to the model's owner in phase 7's `openItems`, because the model's source (the Business Analysis capture) still lacks it.
4. **With no answer, or no Developer to ask**, the exception stays open, blocks that class only, and phase 7 lists the class as not realized and its properties as unmapped.

**Cross-check `DataPropertyRange` against `sh:datatype`.** A model may declare a datatype in both places, and a supplied model usually does. This lane **authors** no `DataPropertyRange` — every datatype it writes stays in SHACL — but it reads every one the `.ofn` carries into the typed model's `range`, and a disagreement with `datatype` is an exception at ingest, exactly as `sh:class` against `ObjectPropertyRange` is. A range the grammar skipped (`xsd:date` or `xsd:boolean` inside an axiom, § Stops) leaves `range` null and SHACL as the only declaration.

**Cross-check `sh:class` against `ObjectPropertyRange`.** They should name the same class for every object property, and the check is cheap. A disagreement is an exception at ingest — the two declare the same edge's far end and the correspondence phase reads the range to choose the object to join to.

**SHACL is spent here or nowhere.** The ontology service retired SHACL: it stores a `.ttl` and never parses or uses it. So this pipeline is the only consumer of the constraints file, which is why every constraint has to be spent at generation time — on a native field (required, length, choice set) or in phase 7's reconciliation; nothing downstream will enforce one.

**Check the model's namespace and names before anything else.** Three input checks, all decidable here:

1. **The `:` prefix is the model's own namespace**, whatever its host: an absolute IRI ending in `#` or `/`, and the ontology IRI is that namespace or that namespace without its trailing `#` (`Prefix(:=<https://acme.example/ontology/invoice-approval#>)` with `Ontology(<https://acme.example/ontology/invoice-approval>`). A prefix that ends in neither cannot prefix a term; an ontology IRI under another namespace leaves the model's terms outside it. Either is an input defect.
2. **Every term is declared with the bare `:` prefix** of that namespace, or nothing in the model parses as declared.
3. **Every data property's local name is `<Class>.<property>`**, and the class part names the property's `DataPropertyDomain`. The pack's ids, the manifest's `property` and the target mapping's predicates all rest on it.

Each failure is an **input defect, not something to repair**: pipeline guide § Principles forbids editing the model, and rewriting an IRI silently rebases every term in it. Write the exception against the model and stop. Never move a model into another namespace to satisfy a tool: `uip ont`'s namespace rules are the reason this pipeline runs no `uip ont` command (pipeline guide § Artifacts, No ontology resource), not a rule on the model.

**Stops.** A failed input check, per above. Otherwise none — an axiom outside the accepted set is reported with its location and skipped, into the typed model's `skipped` list ([data-model-artifact-shapes-guide.md § Shape — the typed model](data-model-artifact-shapes-guide.md)). The accepted set is the grammar the ontology tooling reads, `owl2ql-ontop.ebnf` — **supplied with the model, not checked into either the skills or the CLI repository** — and it is **not** the W3C OWL 2 QL profile; read the grammar rather than assuming the profile. Four consequences bite later:

- **`HasKey` is rejected** — warned about and skipped. No key is declared in the `.ofn`: a federated class's key comes from a source YARRRML subject template (phase 3 § Where the keys come from); a native class is keyed by the `Id` the platform mints.
- **`FunctionalObjectProperty` and `InverseFunctionalObjectProperty` load but are inert.** `sh:maxCount` is the only to-one signal that works.
- **`xsd:date` and `xsd:boolean` are rejected only inside an OWL axiom.** The grammar's `builtInDatatype` production refuses them, so an `.ofn` `DataPropertyRange` naming either is skipped — and this pipeline authors no `DataPropertyRange`, because every datatype stays in SHACL. A data property carrying `sh:datatype xsd:date` or `xsd:boolean` is **not** an exception: the mapping carries the range as its third element like any other, and `DATE` and `BOOLEAN` are field types the create body can hold. A native field takes its type from the model's `sh:datatype` (phase 4 § Native fields). A federated column's type is the **connector's** declaration, never the model's: the CLI keys it off the connector's declared field type, so a connector that declares its date columns as `string` gets `STRING` ([data-model-check-guide.md § The vocabulary bridge](data-model-check-guide.md)).
- **Never author either EXT rule.** `ObjectMinCardinality(1 P)` and nested existential fillers are accepted only behind hard-coded flags the tooling's own source marks temporary. One consequence is worth stating in full: nested existentials, which the W3C profile forbids, are **accepted** here, so nothing in the accepted set bounds graph depth. A partition rule that assumes depth ≤ 1 is leaning on the W3C profile rather than on what this tooling reads — the depth bound this pipeline actually has is `MAX_SOURCES` and the star rule, both checked at phases 3 and 4.

`ObjectSomeValuesFrom` in superclass position is legal and says *every Loan has an Account*, but it duplicates `sh:minCount 1`. One home per fact: leave it in SHACL. The highest-value future addition to the accepted set is `SubClassOf(C D)` with both classes named — the one addition that would change the relational decomposition — and it is the model owner's to request, not this pipeline's to author.

**No constraints file, or constraints written as prose.** This skill's Resource mode treats a constraints file as optional and routes required, range and value-list rules into `rdfs:comment` prose instead. It confirms one reviewable model with a person; this one consumes SHACL at generation time. **Do not stop the run.** Degrade it, and record every degradation as a decision:

| Missing | What has no declared side | What the run does |
|---|---|---|
| `sh:datatype` | the mapping's third element, the agreement rule, and a native field's type | author every data property as a two-element pair, which R2RML reads as `xsd:string`, and log one decision per property. A native field becomes `STRING` with the default length (phase 4 § Native fields), listed in the review. Where `rdfs:comment` names a range, put it to the model's owner as an `sh:datatype` to add — **never transcribe a prose range into a third element**: a range nobody declared is not a declaration |
| `sh:maxCount` on an object property | to-one, so nothing may fold, and no native relationship | treat every object property as to-many. The federated partition degenerates to one entity per class, which is the conservative cover and always legal (phase 4); every native link becomes a junction |
| `sh:in` | a native choice set | a native field stays a plain field of its type. The federated lane emits no choice set either way (pipeline guide § Out of scope, decided) |

Phase 7 then reports coverage rather than agreement, and says so in the verdict.

## Phase 2 — The physical layer

**Responsibility.** Establish what each class's records will sit in. **Native lane:** derive it from the model (§ Native lane, below). **Federated lane:** find out what the external systems actually hold — pure observation that asks the model nothing.

**Handoff.** The discovery record, one entry per connection, when any class is federated. The native derivation hands off nothing of its own: phase 4 writes it into the partition manifest and the manifest.

### Native lane

Nothing is discovered. The native physical layer is the model's classes, fields and links, realized by the rules of phase 4 § Native fields and § How a link is realized. Phase 2 contributes one thing to it: **a native field that holds an external key** — a link from a native class to a federated one — takes the type of the federated class's key column, which only discovery knows. Such a field waits for this phase's federated half.

### Federated lane

**Shape.** Per connection: connector key, connection id, the objects it exposes. Per object: its fields with their declared types, its **declared primary-key field**, the reference fields that point at other objects, and the one observation channel.

**One observation channel, not three.** `describe` projects a field as `name`, `type`, `displayName`, and, only where the connector declares them, `description`, `reference`, `enum`, `primaryKey`, `searchable`, `searchableOperators`, `searchableNames` — rendered with PascalCase keys (`Name`, `Type`, `PrimaryKey`, `SearchableOperators`, `Enum`), so match either casing. That list is the whole channel budget: **there is no nullable flag and no length anywhere in it**, on any connector, so `sh:minCount` and `sh:maxLength` have no observation channel at all and phase 7 reports both as coverage rather than agreement.

| Channel | Observes | Caveat |
|---|---|---|
| `enum` on the field | `sh:in` | present only where the connector declares a picklist (Salesforce does; database connectors do not) |
| `reference` on the field | the reference target, not a declared constraint | a projection key, not a guarantee: connectors often leave it empty, so treat an empty `Reference target` cell as *no connector declaration*, never as *no reference in the source* |

**Length survives only as description prose**, where a connector writes the real column type into `description` (limit 3 below) — never as a field of its own. A declared `sh:maxLength` checked against prose is a weaker reading than one checked against a channel, and the report says which it was.

**What discovery can and cannot see.** Three limits, all verified against the tooling rather than assumed.

1. **The metadata is catalog-served.** Discovery observes the connector's *declaration* of an object, not the live object: a field appearing in `describe` does not prove the live system has it, and a declared type is a second declaration rather than an observation. Treat a disagreement between it and the model as two declarations in conflict. **A `Failed` connection still answers, and answers partially**: it lists a subset of the objects an `Enabled` connection on the same connector lists. A partial schema is worse than none: it reads as success, and a class whose object is simply absent looks like a model that names an object the system does not have. Check the state before reading a resource list, and never diagnose a missing object before the connection is `Enabled`.
2. **Uniqueness beyond the primary key is invisible to the metadata.** The resource summary carries no uniqueness flag, so a table with no declared primary key cannot be keyed from discovery alone. It can still be keyed by a **nominated key**, named by the Developer (§ A nominated key).
3. **Type fidelity varies by connector, and some flatten it.** A connector may report every column as `string` or `number` while the real SQL type — `TIMESTAMP_NTZ`, `DATE`, `NUMBER(12,3)` — survives only in the field's description prose. Where that happens, transcribe the prose type beside the declared one and record which of the two the model was built on, because a declared model resting on prose is a weaker claim than one resting on a type.

Nothing here is reason to doubt a connector's field *names*; the limits are on types, keys and liveness.

**How.** Five commands, in order. The first two are gates, not a convenience:

```bash
uip df connectors list --output json
uip is connectors list --output json
uip is connections list --all-folders --refresh --output json
uip is resources list <CONNECTOR_KEY> --connection-id <CONNECTION_ID> --output json
uip is resources describe <CONNECTOR_KEY> '<OBJECT>' --connection-id <CONNECTION_ID> --operation List --output json
```

`df connectors list` returns the tenant's allow-list of connectors usable as federated sources, backed by the `fqs-connectors-list` feature flag — an empty list means the flag is unset, not that nothing is supported. **A connector outside that list can never back a federated entity**, so describing its objects is wasted work and every class bound to it is dead before phase 5. Allow-list membership and connection state are independent: a connector can be allow-listed with every connection `Failed`, or `Enabled` with no allow-list entry at all. Require both.

Connection resolution, folder scope and connector keys are `uipath-platform`'s. All five commands only read — no artifact and no tenant object is written in this phase — but they authenticate against a tenant, so a run with no login fails here rather than later.

**The override check: once per connector key, before the fourth command.** Connector-specific discovery rules are `uipath-platform`'s too. For each connector key that passed gates 1–2, delegate one question to `uipath-platform`: *does Integration Service have an object-discovery override for `<CONNECTOR_KEY>`?* Its Integration Service workflow lists them at its discovery step. The answer is one of three, each with one next step:

| Answer | Then |
|---|---|
| no override | the five commands as written |
| an override | before the fourth command, read each `Enabled` connection's part the way the override says and write it to the connection record's `part`. For `uipath-sap-odata` on S/4HANA the part is the OData service: the last path segment of `Data.BaseUrl` from `uip is connections base-url <CONNECTION_ID> --output json`. Run the fourth command on one connection per part a class needs; a class with no known part needs every part. Gate 3 then judges by part |
| `uipath-platform` absent | the five commands as written; every `no object` on that connector says the check did not run |

A class's part is the one the caller or the Developer names, else the single part the override's hints give for it, else unknown: no hint fits, or several do.

**`:sourceOfRecord` scopes which connections to describe.** The annotation is not only phase 4's lane gate: it is this phase's input. A tenant carries more connections than a model has systems, so describing every allow-listed connection is both slow and a worse starting point for phase 3, which then proposes a correspondence across objects no class could plausibly bind to. Find each class's connector (gate 1 below) and match it against the connector behind each connection, describe the objects of the matching connections, and record the ones you skipped and why. Two consequences to write down rather than infer: a class whose `:sourceOfRecord` names a system with **no allow-listed connection** is dead before phase 5, so raise it here rather than at emission; and a class whose system has several connections is an ambiguity for phase 3 to resolve, not a reason to pick the first — unless an object-discovery override says which part of the system each connection covers: then describe the connections on the parts the classes need, bind each class through the connection on its part, and treat only several connections on the same part as an ambiguity.

**From a source of record to a connector, in four gates.** `:sourceOfRecord` holds the Integration Service connector's catalog name (`Salesforce`, `Database Hub`, `Workday REST`): `uip is connectors list` returns each connector's `Name` and `Key`, `uip df connectors list` only keys, so the two are joined on the key. A model may instead name the system as the business does (`SQL Server`); the caller then pairs it with its connector as `<CONNECTOR> (<SYSTEM>)` (a genome's Data model objects row). Every federated class passes all four gates or is dropped — an exception naming the gate it failed, carried to phase 7's report — and never moved to the native lane:

| Gate | Passes when | Fails as |
|---|---|---|
| 1 connector | the caller pairs the value with a connector (`<CONNECTOR> (<SYSTEM>)`, `<SYSTEM>` equal to the value) whose `Name` it equals: that connector, even when the value is itself another connector's name (`Workday` paired as `Workday REST (Workday)` is `uipath-workday-workdayrest`, not the connector named `Workday`); no pairing → the value equals a connector's `Name`. Letter case ignored, no other matching: a value close to a name is the failure, with the close names in `recommends` | `no connector` |
| 2 allow-list | that key is in `allowListedConnectors` | `connector not allow-listed` |
| 3 connection | the tenant holds an `Enabled` connection on that key (several: phase 3 resolves); where an object-discovery override applies, an `Enabled` connection whose `part` is the class's part (part unknown: any `Enabled` connection, and phase 3 searches every part) | `no connection`, or `connection not enabled` when one exists in another state — ask (§ A missing or failed connection); a miss on the part is also `no connection`, its exception naming the part (for `uipath-sap-odata`, the OData service) |
| 4 object | phase 3 binds the class to at least one object | `no object` (raised at phase 3) |

Gates 1–3 settle here, so a dead class costs no `describe` call.

### A missing or failed connection

**Gate 3 is a question, asked before phase 3**, and only after gate 2 passes: a connection on a connector off the allow-list could never back a federated entity, so never send anyone through consent for one. Creating or re-authenticating a connection is the person's step, because it needs their consent in a browser; the agent stays read-only and gives the command:

| Found | Ask the person to run | Then |
|---|---|---|
| no connection on the connector key | `uip is connections create <CONNECTOR_KEY> --folder-path '<FOLDER>'`, `<FOLDER>` the tenant folder the entities are created in: the caller's, or with no caller the one the Developer names at this question, which phase 5 then uses without asking again. When that folder does not exist yet, the person is asked to create it first | re-run `uip is connections list <CONNECTOR_KEY> --all-folders --refresh` and re-check gate 3 |
| a connection that is not `Enabled` | `uip is connections edit <CONNECTION_ID>` (re-authenticate) | `uip is connections ping <CONNECTION_ID>`, then re-check gate 3 |
| `Enabled` connections, none on the part of the system that holds a class's object (where an object-discovery override applies) | name an existing connection on that part, or run the same `create` selecting it — for `uipath-sap-odata`, the OData service, which the question names | re-run `uip is connections list <CONNECTOR_KEY> --all-folders --refresh`, read the new connection's part, and re-check gate 3 |

Run from an agent with nobody at the terminal, `create` returns `AuthorizationPending` with an `AuthUrl` instead of opening a browser: that is a write to the tenant, so the agent never runs it, and a person runs the command themselves. On a pass, the class continues; phase 5's import adds the connection resource. With no answer, the class is dropped with the gate's reason, as an exception whose `recommends` is the command above.

**The discovery record.** `<MODEL_NAME>-discovery.json`, beside the `.ofn`. Shape: [data-model-artifact-shapes-guide.md § Shape — the discovery record](data-model-artifact-shapes-guide.md). Ten rules on what goes in it:

1. **One field record per field** `describe` returns, including fields the model does not use. Phase 3 proposes a correspondence from the discovered names and cannot propose from a filtered list.
2. **The object's `primaryKey` is the whole of the key claim.** There is no per-field key or uniqueness flag anywhere in the record — uniqueness beyond the primary key is invisible (limit 2), so a field has nowhere to claim what the metadata does not support.
3. **`proseType` is filled only where the declared type was flattened** (limit 3). Null means the declared type stands, and `declaredType` and `proseType` are never both absent.
4. **`referenceTargetDeclared` is the object the field points at, as discovery reports it** — the object, never the class; `referenceTarget` is that string resolved to an `obj:` id. No connector declares a foreign key, and `reference` came back empty on every field of all three connectors run, so null means the connector exposes no reference, not that the source has none.
5. **`values` carries `enum`, verbatim and in order**, and is null everywhere the connector declares no picklist — which is everywhere outside Salesforce on the connectors run. It is the only declared-constraint channel there is.
6. **No `nullable` key and no `length` key.** Neither is in the `describe` projection, on any connector, so either would be null on every field and would read as *observed and unconstrained* rather than *not observable*. A declared `sh:minCount` or `sh:maxLength` is carried to phase 7 as a declaration with no observation, never as a disagreement. A width inside a `proseType` — `VARCHAR(32)` — is read from there, and is the only trace of a length there is.
7. **An object with no declared primary key is still written into the record**, with `primaryKey: null`, so a rerun does not describe it again to learn the same thing. A nominated key never goes here: the record says what `describe` returned, and the nomination lives in the ledger and the manifest.
8. **`displayName` is recorded per field.** It is the one human-readable signal in the channel, and phase 3 settles real bindings on it — `InstallDate` over `CreatedDate` on the strength of *"Install Date"* — so a correspondence decision that cites it needs it in the record.
9. **A field list that is a subset says so.** Rule 1 is one record per field returned; a 120-field object cut to the model's own columns, a field family held back because it is personal data, and a dotted compound name such as `BillingAddress.street` — **which cannot be a flat federated column at all** — each go in the object's `excluded` list with its reason, against a `fieldsExposed` count of what `describe` returned. A filtered list with no such statement is indistinguishable from a thin object.
10. **The allow-list is recorded as the roster, not as a verdict.** `allowListedConnectors` carries every connector key `uip df connectors list` returned, so each connection's `allowListed` is checkable rather than asserted and a class that needs a different source is re-sourced against a list the run already has.

**Stops.** An object with **no declared primary key** stops every class that would bind to it until a key is nominated (§ A nominated key). It is an exception against the object and the classes that want it, never a silent skip. **Composite uniqueness is out of scope.**

### A nominated key

A database connector (Snowflake, JDBC) declares no primary key on any object, so its tables are keyed by nomination: **the Developer names the key.** The key does triple duty downstream: it mints the subject IRI, the star joins on it, and the virtual knowledge graph declares it to its query engine as the table's primary key. A column declared unique that is not unique makes that engine drop rows without an error, and nothing in the metadata shows uniqueness, so the answer is the Developer's, who knows the table:

1. **The candidate** is the column that holds the class's identifier: the property the partition guide's identifier rule picks, bound by phase 3. No identifier, or a tie, leaves the question with no candidate.
2. **Ask the Developer for the object's primary key, before phase 3**, because the subject and the joins need it. One exception per object, or one listing them all, each naming the object and recommending the candidate when there is one. Never read the table to prove a key: a source table can hold millions of rows, and paging it through the connection takes longer than the run.
3. **The answer is the key.** A resolution names the column; it is not checked against the data. The resolution's `why` says the uniqueness rests on the Developer's answer.
4. **Carry it** as the connector source's `primaryKey` in the manifest (§ Shape — the manifest of [data-model-output-shapes-guide.md](data-model-output-shapes-guide.md)), and as the subject key of the class's blocks. From here on it is the object's key, as a declared one would be.
5. **A CLI that refuses `primaryKey`** holds the nomination back as a deferral on the CLI issue that refusal names (ledger guide § The ledger rule 7), and a rerun on a fixed CLI picks it up.
