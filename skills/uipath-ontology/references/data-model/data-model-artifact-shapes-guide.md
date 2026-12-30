# Data Model Artifact Shapes Guide — the JSON shape of every pack artifact

The schema reference for the pack of [data-model-pipeline-guide.md](data-model-pipeline-guide.md): every field of every JSON artifact, its type, whether it is required, and a worked example from a real run. **The spine is the procedure a run follows; the shapes are schema reference consulted while writing an artifact.**

Which artifact each phase hands off, the ids they are keyed by and every phase contract stay in the pipeline guide, and the ledger's rules in [data-model-ledger-guide.md](data-model-ledger-guide.md). **The guide declares; it does not enforce** ([data-model-pipeline-guide.md § Who enforces a shape](data-model-pipeline-guide.md)): this skill ships no schema file and no checker, and a run that wants the check writes its own throwaway script against this file. The manifest is the exception: the compiler refuses one that breaks its format.

Read it by section — the shape of the artifact being written, not the whole file. The shapes of the join checks, the manifest, the check report, the access contract and a ledger row are [data-model-output-shapes-guide.md](data-model-output-shapes-guide.md).

Neither YARRRML file has a shape here. They are YARRRML, carry no `id` key and need none ([federated-source-mapping-guide.md § Block shape](federated-source-mapping-guide.md), [data-model-mapping-guide.md § Block shape](data-model-mapping-guide.md)).

**Most examples below are from one real run** — a five-class, all-federated `fieldservice` model over Salesforce, Snowflake and Database Hub, trimmed to what illustrates the shape. The usage-profile, manifest, join-check and check-report examples are illustrative, for a model with native, federated and dropped classes, and say so. Connection names, connection ids and timestamps stand as placeholders in these examples; the artifacts themselves carry the real values.

**The casing of the examples is not arbitrary.** `fieldservice` is the ontology IRI's last segment taken verbatim, so it stems every file of the pack; `ServiceWorkOrder` and `PartReservation` are entity names derived from class local names and are PascalCase because the classes are ([data-model-pipeline-guide.md § Artifacts](data-model-pipeline-guide.md)).

## Shape — the pack manifest

`<MODEL_NAME>-pack.json`. Its rules — every phase rewrites it, it never lists itself and carries no hash of itself — are [data-model-pipeline-guide.md § The pack manifest](data-model-pipeline-guide.md).

| Field | Type | Required | Is |
|---|---|---|---|
| `model` | string | yes | `<MODEL_NAME>` |
| `namespace` | string | yes | the model's namespace IRI, ending in `#` or `/` |
| `run` | string | yes | `run:<MODEL_NAME>/<START_TIMESTAMP>`, minted once at the pipeline guide § Bootstrap and never re-derived. A resume keeps it; a rerun mints a new one |
| `startedAt` | string | yes | when the run started. ISO 8601 UTC, `YYYY-MM-DDTHH:MM:SSZ` |
| `writtenAt` | string | yes | when this manifest was last rewritten — so a pack handed over mid-run says how far it got |
| `supersedes` | string \| null | no | the `run` of the run this one reruns; `null` or absent on a first run |
| `cli` | string | yes | what `uip --version` printed. Every shape in this pipeline is read or written by that build |
| `inputs` | object[] | yes | the files the run ran against: the `.ofn` always, the constraints `.ttl` when one shipped (ingest guide phase 1 § No constraints file). One or two entries |
| `artifacts` | object | yes | every artifact of the pack, **keyed by the phase that produced it** — `"1"`–`"7"`, `"bootstrap"`, or `"all"` for the ledger. Each value is a list, because phase 4 produces the partition manifest and the manifest, phase 5 the plan, the result and one resource file per entity, and the bootstrap one connection resource file per connection, plus the usage profile when one was handed over |

`inputs[]` and each `artifacts` entry: `path` (string, required, relative to the `.ofn`), `sha256` (string, required, `sha256:<LOWERCASE_HEX>` over the file's committed bytes — `shasum -a 256 <PATH>`), and on an artifact entry `format` (string, required, `json` or `yarrrml`).

```json
{"model":"fieldservice","namespace":"https://ontology.example.org/fieldservice#",
 "run":"run:fieldservice/<START_TIMESTAMP>","startedAt":"<START_TIMESTAMP>","writtenAt":"<WRITE_TIMESTAMP>",
 "supersedes":null,"cli":"<CLI_VERSION>",
 "inputs":[{"path":"schema.ofn","sha256":"<SHA256>"},
           {"path":"constraints-shapes.ttl","sha256":"<SHA256>"}],
 "artifacts":{
   "1":[{"path":"fieldservice-model.json","format":"json","sha256":"<SHA256>"}],
   "2":[{"path":"fieldservice-discovery.json","format":"json","sha256":"<SHA256>"}],
   "3":[{"path":"fieldservice-source.yarrrml","format":"yarrrml","sha256":"<SHA256>"}],
   "4":[{"path":"fieldservice-partition.json","format":"json","sha256":"<SHA256>"},
        {"path":"fieldservice-entities.json","format":"json","sha256":"<SHA256>"}],
   "5":[{"path":"fieldservice-plan.json","format":"json","sha256":"<SHA256>"},
        {"path":"fieldservice-result.json","format":"json","sha256":"<SHA256>"},
        {"path":"resources/solution_folder/entity/federated/ServiceWorkOrder.json","format":"json","sha256":"<SHA256>"},
        {"path":"resources/solution_folder/entity/federated/PartReservation.json","format":"json","sha256":"<SHA256>"},
        {"path":"<CONNECTION_RESOURCE_PATH>","format":"json","sha256":"<SHA256>"}],
   "6":[{"path":"fieldservice.yarrrml.yml","format":"yarrrml","sha256":"<SHA256>"}],
   "7":[{"path":"fieldservice-check.json","format":"json","sha256":"<SHA256>"},
        {"path":"fieldservice-access-contract.json","format":"json","sha256":"<SHA256>"}],
   "all":[{"path":"fieldservice-ledger.json","format":"json","sha256":"<SHA256>"}]}}
```

The run above shipped its model as `schema.ofn` beside a `constraints-shapes.ttl`, so `<MODEL_NAME>` is the ontology IRI's last segment and not the file's base name — `fieldservice`, verbatim and uncased ([data-model-pipeline-guide.md § Artifacts](data-model-pipeline-guide.md)).

## Shape — the usage profile

`<MODEL_NAME>-usage.json`, written at the bootstrap when a usage profile is handed over, absent otherwise. One profile covers every process of the solution. What it is for is [data-model-pipeline-guide.md § Principles](data-model-pipeline-guide.md) rule 12; what phase 4 does with it is the usage-profile guide § What the usage profile overrides. It is in the model's terms throughout: no entity, table or column exists when it is written.

| Field | Type | Required | Is |
|---|---|---|---|
| `model` | string | yes | `<MODEL_NAME>` |
| `source` | string | yes | who handed it over: `caller` (the skill that invoked this one) or `user` (a file the user named) — the whole vocabulary. Written by the bootstrap, as `model` is |
| `rows` | object[] | yes | one row per access pattern per component: the class an access starts from and the classes read with it. Rows are never merged: a component that reads a class alone in one step and with other classes in another has two rows, and two steps with the same `class` and the same `with` set are one row. A class has no row of its own when the component reaches it only inside accesses that start at another class: it is in those rows' `with`. No row names a data property |

| Row field | Type | Required | Is |
|---|---|---|---|
| `id` | id | yes | `use:<COMPONENT_NAME>/<CLASS_LOCAL_NAME>/<N>`, `<N>` the row's 1-based position among its component's rows for that class, in hand-over order. A rerun keeps a committed row's id ([data-model-usage-profile-guide.md § The usage profile at the bootstrap](data-model-usage-profile-guide.md#the-usage-profile-at-the-bootstrap)). No two rows share one |
| `component` | string | yes | the component's name, as the caller names it, unique across the solution |
| `class` | id | yes | the `cls:` the access starts from: the class the component stands on when the access begins. That is a record of it the component holds from an earlier step, or the class it lists or queries as an entry, is triggered by, or is handed a record of by key. Further records of `class` reached back through another class are read standing on that other class: their row starts at it and has `class` in `with` |
| `access` | string | yes | what the access does to the records of `class`: `read`, `write` or `read-write` — the whole vocabulary. The classes of `with` are read. A write reads no other class. `read-write` is the one row for a component that both reads `class` alone and writes it |
| `with` | id[] | yes, may be empty | every other `cls:` the access reaches from `class` through the model's links, directly or through another class of `with`, however a build splits the read; empty when the access reads `class` alone, and always empty on a `write` or `read-write` row |
| `evidence` | string | yes | `stated`: the process's own source says it. `inferred`: the caller derived it. The whole vocabulary |

```json
{"model":"fieldservice","source":"caller",
 "rows":[
  {"id":"use:DispatchTriage/ServiceWorkOrder/1","component":"DispatchTriage","class":"cls:ServiceWorkOrder",
   "access":"read","with":["cls:ServiceAccount","cls:InstalledAsset"],"evidence":"stated"},
  {"id":"use:DispatchTriage/ServiceWorkOrder/2","component":"DispatchTriage","class":"cls:ServiceWorkOrder",
   "access":"read","with":[],"evidence":"stated"},
  {"id":"use:AccountCoverageReview/ServiceAccount/1","component":"AccountCoverageReview","class":"cls:ServiceAccount",
   "access":"read","with":[],"evidence":"stated"}]}
```

Illustrative. `DispatchTriage` reads work orders with their account and asset in one step and alone in another: two rows. It reaches an account only from a work order, so the account is in `with` and has no row of its own. `AccountCoverageReview` starts from accounts, including accounts no work order names. The model declares a single to-one link from work order to account and cannot say either, and the second is the one phase 4 acts on. Phase 4 checks every row before it applies any, and the rule it applies fires per source object, not per class (usage-profile guide § What the usage profile overrides).

## Shape — the typed model

`<MODEL_NAME>-model.json`, phase 1. The committed record of what the `.ofn` and the SHACL parse yielded, so every later walk reads the model without re-parsing OWL functional syntax.

| Field | Type | Required | Is |
|---|---|---|---|
| `model` | string | yes | `<MODEL_NAME>` |
| `ontologyIri` | string | yes | the `Ontology(<…>)` IRI (ingest guide phase 1 § Check the model's namespace and names); the namespace itself is the pack manifest's `namespace` |
| `classes` | object[] | yes | one record per class |
| `dataProperties` | object[] | yes | one record per data property |
| `objectProperties` | object[] | yes | one record per object property |
| `skipped` | object[] | yes, may be empty | every axiom outside the accepted set, reported with its location and skipped (ingest guide phase 1 § Stops) |

| Record | Field | Type | Required | Is |
|---|---|---|---|---|
| class | `id` | id | yes | `cls:<CLASS_LOCAL_NAME>` |
| | `iri` | string | yes | the class IRI |
| | `label` | string \| null | yes, may be null | `rdfs:label`; null feeds the coverage count ([data-model-check-guide.md § Coverage](data-model-check-guide.md)) |
| | `comment` | string \| null | yes, may be null | `rdfs:comment`; same count |
| | `sourceOfRecord` | string \| null | yes, may be null | the `:sourceOfRecord` annotation, verbatim — the lane gate. **Null is a pending source: an exception at ingest, never a default** |
| | `annotations` | object | yes, may be empty | every other annotation, keyed by annotation property IRI |
| data property | `id` | id | yes | `dp:<PROPERTY_LOCAL_NAME>` |
| | `iri` | string | yes | the property IRI |
| | `domain` | id | yes | the `cls:` its `DataPropertyDomain` names |
| | `label` | string \| null | yes, may be null | `rdfs:label`, which the manifest field's `displayName` comes from; null feeds the coverage count |
| | `comment` | string \| null | yes, may be null | `rdfs:comment`, the field's `description`; same count |
| | `range` | string \| null | yes, may be null | the `DataPropertyRange` axiom's datatype as an `xsd:` name, where the `.ofn` carries one. **A model may declare both, and this pipeline authors neither** — the range is read, never written, and a disagreement with `datatype` is an exception at ingest, the same cross-check `shClass` gets against `range`. Null where the axiom is absent or the grammar skipped it (`xsd:date` and `xsd:boolean` inside an axiom, phase 1 § Stops) |
| | `datatype` | string \| null | yes, may be null | `sh:datatype` as an `xsd:` name. Null is the degraded case of the ingest guide phase 1 § No constraints file, and the mapping then authors a two-element pair |
| | `minCount` | number \| null | yes, may be null | `sh:minCount`. No observation channel exists for it (ingest guide phase 2) |
| | `maxCount` | number \| null | yes, may be null | `sh:maxCount` |
| | `maxLength` | number \| null | yes, may be null | `sh:maxLength`. No observation channel, and every string column is `NVARCHAR(200)` whatever it says |
| | `in` | string[] \| null | yes, may be null | `sh:in`, verbatim and in order |
| object property | `id` | id | yes | `op:<PROPERTY_LOCAL_NAME>` |
| | `iri` | string | yes | the property IRI |
| | `domain` | id | yes | the `cls:` its `ObjectPropertyDomain` names |
| | `label` | string \| null | yes, may be null | `rdfs:label`, the relationship field's `displayName` |
| | `comment` | string \| null | yes, may be null | `rdfs:comment` |
| | `range` | id \| null | yes, may be null | the `cls:` its `ObjectPropertyRange` names. **A range fixes a join's endpoints, never its validity** ([data-model-pipeline-guide.md § Principles](data-model-pipeline-guide.md) rule 5). Null blocks the join and any fold across it (emission guide phase 5 § Stops) |
| | `shClass` | id \| null | yes, may be null | the `cls:` of `sh:class`. A disagreement with `range` is an exception at ingest |
| | `minCount` | number \| null | yes, may be null | `sh:minCount` |
| | `maxCount` | number \| null | yes, may be null | `sh:maxCount` — **the only to-one signal that works** |
| | `inverseOf` | id \| null | yes, may be null | the `op:` an `InverseObjectProperties` axiom pairs this property with, written on both properties of the pair. A property and its declared inverse are one link read from its two ends. Null when the model declares no inverse for it, or when the grammar skipped the axiom (it is then in `skipped`) |
| skipped | `construct` | string | yes | the axiom's construct, e.g. `HasKey` |
| | `location` | string | yes | where in the `.ofn` it sat |
| | `reason` | string | yes | why it was skipped |

```json
{"model":"fieldservice","ontologyIri":"https://ontology.example.org/fieldservice#",
 "classes":[
   {"id":"cls:ServiceWorkOrder","iri":"https://ontology.example.org/fieldservice#ServiceWorkOrder",
    "label":"Service work order","comment":"One dispatched field job.","sourceOfRecord":"Salesforce","annotations":{}},
   {"id":"cls:InstalledAsset","iri":"https://ontology.example.org/fieldservice#InstalledAsset",
    "label":"Installed asset","comment":"A serialised unit in the field.","sourceOfRecord":"Salesforce","annotations":{}},
   {"id":"cls:ServiceContract","iri":"https://ontology.example.org/fieldservice#ServiceContract",
    "label":"Service contract","comment":"The terms a customer is served under.","sourceOfRecord":null,"annotations":{}}],
 "dataProperties":[
   {"id":"dp:ServiceWorkOrder.grandTotal","iri":"https://ontology.example.org/fieldservice#ServiceWorkOrder.grandTotal",
    "domain":"cls:ServiceWorkOrder","label":"Grand total","comment":null,"range":"xsd:decimal","datatype":"xsd:decimal",
    "minCount":1,"maxCount":1,"maxLength":null,"in":null},
   {"id":"dp:InstalledAsset.serialNumber","iri":"https://ontology.example.org/fieldservice#InstalledAsset.serialNumber",
    "domain":"cls:InstalledAsset","label":"Serial number","comment":null,"range":"xsd:token","datatype":"xsd:token",
    "minCount":null,"maxCount":1,"maxLength":128,"in":null},
   {"id":"dp:InstalledAsset.isInternalAsset","iri":"https://ontology.example.org/fieldservice#InstalledAsset.isInternalAsset",
    "domain":"cls:InstalledAsset","label":null,"comment":null,"range":null,"datatype":"xsd:boolean",
    "minCount":null,"maxCount":1,"maxLength":null,"in":null}],
 "objectProperties":[
   {"id":"op:concernsAsset","iri":"https://ontology.example.org/fieldservice#concernsAsset",
    "domain":"cls:ServiceWorkOrder","label":"Concerns asset","comment":null,"range":"cls:InstalledAsset","shClass":"cls:InstalledAsset",
    "minCount":null,"maxCount":1,"inverseOf":null},
   {"id":"op:hasPartReservation","iri":"https://ontology.example.org/fieldservice#hasPartReservation",
    "domain":"cls:ServiceWorkOrder","label":"Has part reservation","comment":null,"range":"cls:PartReservation","shClass":"cls:PartReservation",
    "minCount":null,"maxCount":null,"inverseOf":null}],
 "skipped":[{"construct":"DataPropertyRange","location":"<OFN_LOCATION>",
             "reason":"builtInDatatype refuses xsd:boolean inside an axiom; the range stays in SHACL"}]}
```

`isInternalAsset` carries `datatype` and no `range`: the grammar refuses `xsd:boolean` inside an axiom, so the axiom was skipped and SHACL is the only declaration left. `hasPartReservation` carries no `maxCount` — its absence is the to-many signal, and it is what forces `PartReservation` to stand alone at phase 4. `sourceOfRecord` names each class's system, except on `ServiceContract`: null is a pending source, asked at ingest and, unanswered, an open exception that blocks that class only.

## Shape — the discovery record

`<MODEL_NAME>-discovery.json`, phase 2. The rules on what goes in each field are the ingest guide phase 2 § The discovery record.

| Field | Type | Required | Is |
|---|---|---|---|
| `model` | string | yes | `<MODEL_NAME>` |
| `allowListedConnectors` | string[] | yes | every connector key `uip df connectors list` returned, verbatim. It is what every `allowListed` below is read from, and the roster a class that needs a different source is re-sourced against. **An empty list means the `fqs-connectors-list` flag is unset**, not that nothing is supported |
| `connections` | object[] | yes | one record per connection |

| Record | Field | Type | Required | Is |
|---|---|---|---|---|
| connection | `id` | id | yes | `con:<CONNECTION_RESOURCE_NAME>` |
| | `resourceName` | string | yes | the tenant connection's own name: the name phase 5's import gives the connection resource, and deploy resolves it by (pipeline guide § Bootstrap) |
| | `connectorKey` | string | yes | e.g. `uipath-salesforce-sfdc`, never a display name |
| | `connectorName` | string | yes | the connector's `Name` from `uip is connectors list`, e.g. `Salesforce`: what a `:sourceOfRecord` matches at gate 1 |
| | `connectionId` | string | yes | the tenant connection id. It survives a tenant rename, so it is how a rerun tells a rename from a different connection |
| | `allowListed` | boolean | yes | whether `uip df connectors list` returned the connector. **False means no federated entity can ever be backed by it** |
| | `state` | string | yes | the connection state, verbatim. Independent of `allowListed` — require both |
| | `part` | string \| null | no | the part of the system the connection covers, where an Integration Service object-discovery override applies to its connector (`uipath-sap-odata` on S/4HANA: the OData service, e.g. `API_BUSINESS_PARTNER`). Absent or `null` where no override applies or the check did not run. Gate 3 judges by it (ingest guide phase 2 § The override check) |
| | `objects` | object[] | yes | one record per object described |
| object | `id` | id | yes | `obj:<CONNECTION_RESOURCE_NAME>/<OBJECT_NAME>` |
| | `of` | id | yes | the `con:` it was described on |
| | `object` | string | yes | the object name exactly as `uip is resources list` returns it |
| | `fieldsExposed` | number | yes | how many fields `describe` returned. Equal to `fields.length` unless `excluded` is non-empty, and the pair is the only thing that says a field list is a subset rather than the whole object |
| | `primaryKey` | id \| null | yes, may be null | the `fld:` of the declared primary key, as `describe` returned it. **Null stops every class that would bind here until a key is nominated** (ingest guide phase 2 § A nominated key); a nomination is never written here |
| | `stop` | id \| null | yes, may be null | the `E<n>` recorded against the object, so a rerun does not describe it again to learn the same thing |
| | `excluded` | object[] | yes, may be empty | the fields `describe` returned that this record deliberately does not carry: `field` (string, the name or the family) and `reason` (string). **Rule 1 of the ingest guide phase 2 § The discovery record is one record per field returned**, so a non-empty list is a departure the record has to state rather than hide — a 120-field object cut to the model's own columns, a field family held back because it is personal data, and a **dotted compound name such as `BillingAddress.street`, which cannot be a flat federated column at all** |
| | `fields` | object[] | yes | one record per field `describe` returns, **including fields the model does not use** |
| field | `id` | id | yes | `fld:<CONNECTION_RESOURCE_NAME>/<OBJECT_NAME>/<FIELD_NAME>` |
| | `of` | id | yes | the `obj:` it belongs to |
| | `name` | string | yes | the field name as `describe` returns it, case-sensitive |
| | `displayName` | string \| null | yes, may be null | `displayName` as `describe` returns it. It is the one human-readable signal in the channel and phase 3 settles real bindings on it — `InstallDate` over `CreatedDate` on the strength of *"Install Date"* — so a correspondence decision citing it needs it recorded |
| | `declaredType` | string | yes | the connector's declared type. Never null — `declaredType` and `proseType` are never both absent |
| | `proseType` | string \| null | yes, may be null | the real column type transcribed from `description`, **only where the declared type was flattened** (ingest guide phase 2 limit 3). Null means the declared type stands. A width inside it (`VARCHAR(32)`) is the only trace of a length there is, and it is read from here rather than given a key of its own |
| | `referenceTargetDeclared` | string \| null | yes, may be null | the `reference` projection verbatim. Null means *the connector declares no reference*, never *the source has none* |
| | `referenceTarget` | id \| null | yes, may be null | the `obj:` that string resolves to on the same connection, when it resolves |
| | `values` | string[] \| null | yes, may be null | `enum`, verbatim and in order. Null where the connector declares no picklist — which is everywhere outside Salesforce on the connectors run |

**Three keys the record does not have, on purpose.** No `nullable` and no `length` anywhere: neither is in the `describe` projection on any connector, so either key would be null on every field and would read as *observed and unconstrained* rather than *not observable*. And **no per-field key or uniqueness flag**: the object's one `primaryKey` is the whole of what the metadata declares, so a field has no key field in which to claim a uniqueness the metadata cannot support.

```json
{"model":"fieldservice",
 "allowListedConnectors":["uipath-salesforce-sfdc","uipath-snowflake-snowflake","uipath-servicenow-servicenow",
                          "uipath-uipath-jdbc","uipath-sap-c4cv2","uipath-workday-workdayrest",
                          "uipath-microsoft-azureactivedirectory","uipath-coupa-coupa","uipath-sap-odata"],
 "connections":[
  {"id":"con:<SF_CONNECTION>","resourceName":"<SF_CONNECTION>","connectorKey":"uipath-salesforce-sfdc","connectorName":"Salesforce",
   "connectionId":"<SF_CONNECTION_ID>","allowListed":true,"state":"Enabled",
   "objects":[
    {"id":"obj:<SF_CONNECTION>/Asset","of":"con:<SF_CONNECTION>","object":"Asset","fieldsExposed":110,
     "primaryKey":"fld:<SF_CONNECTION>/Asset/Id","stop":null,
     "excluded":[{"field":"<the 98 fields no class binds>","reason":"scenario-relevant subset recorded; E9"}],
     "fields":[
      {"id":"fld:<SF_CONNECTION>/Asset/Id","of":"obj:<SF_CONNECTION>/Asset","name":"Id","displayName":"Asset ID",
       "declaredType":"string","proseType":null,"referenceTargetDeclared":null,"referenceTarget":null,"values":null},
      {"id":"fld:<SF_CONNECTION>/Asset/InstallDate","of":"obj:<SF_CONNECTION>/Asset","name":"InstallDate",
       "displayName":"Install Date","declaredType":"string","proseType":null,
       "referenceTargetDeclared":null,"referenceTarget":null,"values":null},
      {"id":"fld:<SF_CONNECTION>/Asset/Status","of":"obj:<SF_CONNECTION>/Asset","name":"Status",
       "displayName":"Status","declaredType":"string","proseType":null,
       "referenceTargetDeclared":null,"referenceTarget":null,
       "values":["Shipped","Installed","Registered","Obsolete","Purchased"]},
      {"id":"fld:<SF_CONNECTION>/Asset/AccountId","of":"obj:<SF_CONNECTION>/Asset","name":"AccountId",
       "displayName":"Account ID","declaredType":"string","proseType":null,
       "referenceTargetDeclared":null,"referenceTarget":null,"values":null}]}]},
  {"id":"con:<SNOW_CONNECTION>","resourceName":"<SNOW_CONNECTION>","connectorKey":"uipath-snowflake-snowflake","connectorName":"Snowflake",
   "connectionId":"<SNOW_CONNECTION_ID>","allowListed":true,"state":"Enabled",
   "objects":[
    {"id":"obj:<SNOW_CONNECTION>/PARTS_RESERVATION","of":"con:<SNOW_CONNECTION>","object":"PARTS_RESERVATION",
     "fieldsExposed":11,"primaryKey":null,"stop":"E2",
     "excluded":[],
     "fields":[
      {"id":"fld:<SNOW_CONNECTION>/PARTS_RESERVATION/RESERVATION_ID","of":"obj:<SNOW_CONNECTION>/PARTS_RESERVATION",
       "name":"RESERVATION_ID","displayName":"RESERVATION_ID","declaredType":"string","proseType":"VARCHAR(32)",
       "referenceTargetDeclared":null,"referenceTarget":null,"values":null},
      {"id":"fld:<SNOW_CONNECTION>/PARTS_RESERVATION/WO_ID","of":"obj:<SNOW_CONNECTION>/PARTS_RESERVATION",
       "name":"WO_ID","displayName":"WO_ID","declaredType":"string","proseType":"VARCHAR(64)",
       "referenceTargetDeclared":null,"referenceTarget":null,"values":null},
      {"id":"fld:<SNOW_CONNECTION>/PARTS_RESERVATION/WO_REFERENCE","of":"obj:<SNOW_CONNECTION>/PARTS_RESERVATION",
       "name":"WO_REFERENCE","displayName":"WO_REFERENCE","declaredType":"string","proseType":"VARCHAR(64)",
       "referenceTargetDeclared":null,"referenceTarget":null,"values":null},
      {"id":"fld:<SNOW_CONNECTION>/PARTS_RESERVATION/QTY_REQUESTED","of":"obj:<SNOW_CONNECTION>/PARTS_RESERVATION",
       "name":"QTY_REQUESTED","displayName":"QTY_REQUESTED","declaredType":"number","proseType":"NUMBER(12,3)",
       "referenceTargetDeclared":null,"referenceTarget":null,"values":null},
      {"id":"fld:<SNOW_CONNECTION>/PARTS_RESERVATION/CREATED_ON","of":"obj:<SNOW_CONNECTION>/PARTS_RESERVATION",
       "name":"CREATED_ON","displayName":"CREATED_ON","declaredType":"string","proseType":"TIMESTAMP_NTZ(9)",
       "referenceTargetDeclared":null,"referenceTarget":null,"values":null}]}]}]}
```

Three readings the example carries. `PARTS_RESERVATION` has a null `primaryKey`: Snowflake declares none on any object, so `E2` stops `PartReservation` until a key is nominated (ingest guide phase 2 § A nominated key). The confirmed `RESERVATION_ID` goes on the manifest's connector source, never back into this record. `WO_ID` and `WO_REFERENCE` are both `VARCHAR(64)`, neither name matches a Salesforce column and `referenceTargetDeclared` is null on both — which is why the work-order reference is a phase 3 exception rather than a binding. And every Snowflake field carries a `proseType`: the connector flattens every column to `string` or `number`, so the real type survives in `description` alone and every agreement row over this object reads **unverifiable**.

## Shape — the partition manifest

`<MODEL_NAME>-partition.json`, phase 4. The rules on it are the partition guide phase 4 § The partition manifest, and the procedure that fills it is its § How to choose a partition.

| Field | Type | Required | Is |
|---|---|---|---|
| `model` | string | yes | `<MODEL_NAME>` |
| `toOneSubgraph` | id[] | yes, may be empty | the `op:` ids carrying `sh:maxCount 1` — the subgraph step 1 of the procedure built, and the input every later step ran on. An object property absent from it is to-many and forces its target to stand alone |
| `classification` | object[] | yes | one record per federated class: `class` (the `cls:`), `role` (`always-fact`, `always-dimension`, `isolated` or `hybrid` — **the whole vocabulary**) and `basis` (string, the edges it was classified on). **Only a hybrid was a choice**; the other three were decided by their edges, so a cover that cannot be re-derived from this table is not reproducible |
| `federated` | object[] | yes | one record per group. **In the default cover every cell is in exactly one group**; a `federated junction` group is not counted. The two-entity cover of phase 3 splits a class's cells between two groups, both carrying a `forcingSignal`. An access-path group repeats the spoke cells of its table and carries the `forcingSignal` and its `usage` (usage-profile guide § What the usage profile overrides) |
| `native` | object[] | yes, may be empty | one record per native entity. **Omitting it is how a class disappears** |
| `reused` | object[] | yes, may be empty | one record per class an existing tenant entity realizes (partition guide § Reused entities): `class` (the `cls:`), `entity` (string, its name), `folder` (string, the folder key; null at tenant level) and `exceptions` (the `E<n>` ids its comparison raised; may be empty) |
| `dropped` | object[] | yes, may be empty | every class realized in neither lane and not reused |
| `links` | object[] | yes, may be empty | one record per object property: how it is realized |

| Record | Field | Type | Required | Is |
|---|---|---|---|---|
| group | `id` | id | yes | `grp:<ENTITY_NAME>` |
| | `entityName` | string | yes | the name phase 4 derived and `create` adjudicates (partition guide phase 4 § Entity names) |
| | `classes` | id[] | yes | the `cls:` ids folded into this group |
| | `cells` | id[] | yes | the `cell:` ids the group covers |
| | `primaryCell` | id | yes | the cell whose object every join starts at. A single-source group of the default cover repeats its only cell; an access-path group names one of its cells |
| | `pattern` | string | yes | `federated star`, `federated single-source` or `federated junction` — the whole vocabulary. A `federated junction` group has empty `classes` and realizes one link (partition guide phase 4 § The federated junction) |
| | `forcingSignal` | object \| null | yes, may be null | null when nothing forced the boundary, so a rerun can tell a forced cut from a chosen one. Otherwise `signal` (string, the partition guide phase 4 § Forced to stand alone signal, or `independent consumption` on an access-path group) and `property` (the `op:` that forces it, or null) |
| | `tieBreak` | string \| null | yes, may be null | which tie-break of the partition guide phase 4 § How to choose a partition step 5 fired when two hubs could have absorbed the same spoke or two covers tied, and null when none did. **Without it the cover is reproducible and the reason it was taken is not** |
| | `expectedCollisions` | string[] | yes, may be empty | the external field names appearing on more than one of the group's sources, computed from the matrix. Phase 6 reads the real names back and **never predicts them** ([data-model-mapping-guide.md § Column names](data-model-mapping-guide.md)); this list only says where to look |
| | `usage` | id[] | yes, may be empty | the `use:` rows the group exists for. Empty for a group of the default cover, so a rerun can tell what process context added from what the artifacts alone produce |
| native | `id` | id | yes | `grp:<ENTITY_NAME>` |
| | `entityName` | string | yes | the native entity's name |
| | `classes` | id[] | yes | the `cls:` ids it carries |
| | `pattern` | string | yes | `native`, `native part`, `native junction` or `native extension` — the whole vocabulary |
| | `sourceOfRecord` | string | yes | the annotation that sent its class to the native lane |
| | `decision` | id \| null | yes, may be null | the `D<n>` behind a part, junction or extension; null for the default one entity per class |
| dropped | `class` | id | yes | the `cls:` |
| | `reason` | string | yes | the gate of the ingest guide phase 2 § From a source of record to a connector (`no connector`, `connector not allow-listed`, `no connection`, `connection not enabled`, `no object`, `no key`: no declared key and none nominated), or `source of record pending` |
| | `exception` | id | yes | the `E<n>` |
| link | `property` | id | yes | the `op:` |
| | `realization` | string | yes | `relationship`, `junction`, `key field`, `fold` or `mapping join` — the whole vocabulary (partition guide phase 4 § How a link is realized) |
| | `on` | string \| null | yes, may be null | the entity and field that carry it — the relationship or key field, or the junction entity; null for a fold or a mapping join |
| | `joinCheck` | id \| null | yes, may be null | the `jn:` that tested it, where one did |
| | `decision` | id | yes | the `D<n>` that chose it |

```json
{"model":"fieldservice",
 "toOneSubgraph":["op:servicedAccount","op:concernsAsset","op:installedAtAccount","op:drawsFromStock"],
 "classification":[
  {"class":"cls:ServiceWorkOrder","role":"always-fact","basis":"outgoing to-one only: servicedAccount, concernsAsset"},
  {"class":"cls:ServiceAccount","role":"always-dimension","basis":"incoming to-one only"},
  {"class":"cls:InstalledAsset","role":"hybrid","basis":"incoming concernsAsset, outgoing installedAtAccount"},
  {"class":"cls:PartReservation","role":"always-fact","basis":"outgoing drawsFromStock; its only incoming edge is to-many"},
  {"class":"cls:PartStockPosition","role":"always-dimension","basis":"incoming to-one only"}],
 "federated":[
  {"id":"grp:ServiceWorkOrder","entityName":"ServiceWorkOrder",
   "classes":["cls:ServiceWorkOrder","cls:ServiceAccount","cls:InstalledAsset"],
   "cells":["cell:ServiceWorkOrder__WorkOrder","cell:ServiceAccount__Account","cell:InstalledAsset__Asset"],
   "primaryCell":"cell:ServiceWorkOrder__WorkOrder","pattern":"federated star","forcingSignal":null,
   "tieBreak":null,
   "expectedCollisions":["Id","AccountId","Name","Status","CreatedDate"],"usage":[]},
  {"id":"grp:PartReservation","entityName":"PartReservation",
   "classes":["cls:PartReservation","cls:PartStockPosition"],
   "cells":["cell:PartReservation__PARTS_RESERVATION","cell:PartStockPosition__WarehouseInventory"],
   "primaryCell":"cell:PartReservation__PARTS_RESERVATION","pattern":"federated star",
   "forcingSignal":{"signal":"to-many target","property":"op:hasPartReservation"},
   "tieBreak":null,
   "expectedCollisions":[],"usage":[]}],
 "native":[],"reused":[],"dropped":[{"class":"cls:ServiceContract","reason":"source of record pending","exception":"E1"}],
 "links":[{"property":"op:concernsAsset","realization":"fold","on":null,"joinCheck":null,"decision":"D5"},
          {"property":"op:hasPartReservation","realization":"mapping join","on":null,"joinCheck":null,"decision":"D6"}]}
```

Two groups over five classes, which is the entity floor — a star cover — against a ceiling of five, one per class. `ServiceWorkOrder` holds 3 sources and 2 joins, `PartReservation` 2 and 1; both are inside `MAX_SOURCES` 6. `PartReservation` could not be absorbed into the work-order star at all: `hasPartReservation` carries no `sh:maxCount`, which is the forcing signal recorded against it. `native` is empty because every class with a source names an external system; `ServiceContract`, whose source is pending, is `dropped` on its open exception, never put in a lane by default. A model with native classes adds one record per native entity, for example `{"id":"grp:Invoice","entityName":"Invoice","classes":["cls:Invoice"],"pattern":"native","sourceOfRecord":"UiPath","decision":null}`.

That run had no usage profile, so every group's `usage` is empty. With the profile of § Shape — the usage profile, `federated` gains a third record and `grp:ServiceWorkOrder` stays as it is: `{"id":"grp:ServiceAccount","entityName":"ServiceAccount","classes":["cls:ServiceAccount"],"cells":["cell:ServiceAccount__Account"],"primaryCell":"cell:ServiceAccount__Account","pattern":"federated single-source","forcingSignal":{"signal":"independent consumption","property":null},"tieBreak":null,"expectedCollisions":[],"usage":["use:AccountCoverageReview/ServiceAccount/1"]}`. `cell:ServiceAccount__Account` is then in two groups, and each link with `cls:ServiceAccount` at an end is recorded as a `mapping join` between the two entities.

