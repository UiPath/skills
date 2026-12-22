# Data Model Output Shapes Guide — the join checks, the manifest, the check report and the ledger

The JSON shapes of the pack artifacts written from phase 3 on: the join checks, the manifest the compiler reads, the check report, the access contract and a ledger row. The inputs' shapes — the pack manifest, the typed model, the discovery record and the partition manifest — are [data-model-artifact-shapes-guide.md](data-model-artifact-shapes-guide.md), with the conventions both files share. **The guide declares; it does not enforce** ([data-model-pipeline-guide.md § Who enforces a shape](data-model-pipeline-guide.md)), except for the manifest, which the compiler refuses when it breaks its format.

Read it by section — the shape of the artifact being written, not the whole file.

## Shape — the join checks

`<MODEL_NAME>-joins.json`, phase 3, federated lane. The test and its thresholds are the correspondence guide phase 3 § Join feasibility. **No sampled value appears in this file**, only counts and ratios.

The file is one key, `joins` (object[], required), one record per tested join:

| Field | Type | Required | Is |
|---|---|---|---|
| `id` | id | yes | `jn:<FROM_FIELD_SEGMENTS>=<TO_FIELD_SEGMENTS>` |
| `from` | id | yes | the referencing `fld:` |
| `to` | id | yes | the referenced key `fld:` |
| `property` | id \| null | yes, may be null | the `op:` the join carries, or null for a fold that carries none |
| `sampled` | object | yes | `from` and `to`, each the number of rows read |
| `distinct` | object | yes | `from` and `to`, each the number of distinct non-empty values |
| `containment` | number \| null | yes, may be null | `\|distinct(from) ∩ distinct(to)\| / \|distinct(from)\|`, 0–1, three decimals; null when `distinct.from` or `distinct.to` is 0 |
| `toUnique` | number \| null | yes, may be null | `\|distinct(to)\| / \|to\|` over non-empty values, 0–1, three decimals; null when `distinct.to` is 0 |
| `alternatives` | object[] | yes, may be empty | each alternative pair, one side of the bound pair replaced by a candidate column (correspondence guide phase 3 § Join feasibility), whose containment reached `JOIN_CONTAINMENT`: `from` and `to` (the `fld:` pair) and its `containment` |
| `verdict` | string | yes | `pass`, `fail` or `review` — the whole vocabulary |
| `exception` | id \| null | yes, may be null | the `E<n>` a `fail` or `review` wrote. A `pass` with a low or unmeasured containment is a warning and writes none (correspondence guide phase 3 § Join feasibility) |

```json
{"joins":[
 {"id":"jn:<SF_CONNECTION>/WorkOrder/AccountId=<SF_CONNECTION>/Account/Id",
  "from":"fld:<SF_CONNECTION>/WorkOrder/AccountId","to":"fld:<SF_CONNECTION>/Account/Id","property":"op:servicedAccount",
  "sampled":{"from":1000,"to":1000},"distinct":{"from":412,"to":1000},
  "containment":0.983,"toUnique":1.0,"alternatives":[],"verdict":"pass","exception":null}]}
```

Illustrative values. The verdict is `pass` because the referenced side is unique. The containment of 0.983 over 412 distinct references is reported beside it and is above the warning threshold; the 1000 distinct keys on the referenced side are why Jaccard (412 / 1000 at best) would have understated it.

## Shape — the manifest

`<MODEL_NAME>-entities.json`, phase 4, approved before phase 5. The rules that fill it are the partition guide phase 4 § The manifest; the format is the input of `uipath-platform`'s entity-set compiler, which refuses unknown keys, an undecided `review` kind and any platform gate it knows offline.

| Field | Type | Required | Is |
|---|---|---|---|
| `version` | number | yes | `2` |
| `model` | string | yes | `<MODEL_NAME>` |
| `namespace` | string | yes | the model's namespace IRI; each trace row's `iri` is this plus the field's `property` |
| `choiceSets` | object | yes, may be empty | by name: `displayName`, `values` (`name` letters and digits starting with a letter, `displayName` the value as the model writes it) |
| `entities` | object | yes | by entity name, each below |

| Entity field | Type | Required | Is |
|---|---|---|---|
| `kind` | string | yes | `native` or `federated` (`review` is refused) |
| `displayName`, `description` | string | no | the class's `rdfs:label` and `rdfs:comment` |
| `realizes` | object[] | yes | `class` (local name), `role` (`owner`, `part`, `copy`, `junction`, `view`, `extension`), `key` (the field a `part` or `extension` shares with its owner or external object). A junction, native or federated, names both sides with role `junction` |
| `decisions` | string[] | no | the `D<n>` / `R<n>` / `E<n>` ids the entity rests on |
| `fields` | object | native only | by field name: `type` (`STRING`, `MULTILINE_TEXT`, `DECIMAL`, `BOOLEAN`, `DATE`, `DATETIME_WITH_TZ`, `CHOICE_SET_SINGLE`, `CHOICE_SET_MULTIPLE`, `RELATIONSHIP`), `length`, `precision`, `required`, `unique`, `choiceSet`, `target` and `display` (a relationship), `displayName`, `description`, `property`, `decisions` |
| `primary`, `sources` | object, object[] | federated only | each a source: a native `{entity, fields: {from: as}}` (`from` may be `Id`, the native's primary key, with an `as` other than `Id`) or a connector `{connection, connectionId, connector, object, fields: [<FIELD>], properties: {<FIELD>: <property>}, primaryKey}` (`connectionId`: the tenant connection's id from the physical layer, which the folder create names the connection by; `primaryKey`, optional: the external field, or fields joined by commas, keying a source whose connector reports no key; each part in `fields`); each of `sources` has `join` — a field name on both sides, or `{primaryField, field}`; `sources` is omitted for a federated entity over one external object (`federated single-source`) |

```json
{"version":2,"model":"invoice-approval","namespace":"https://acme.example/ontology/invoice-approval#",
 "choiceSets":{"InvoiceStatus":{"displayName":"Invoice status",
   "values":[{"name":"Draft","displayName":"Draft"},{"name":"Posted","displayName":"Posted"}]}},
 "entities":{
  "Invoice":{"kind":"native","realizes":[{"class":"Invoice","role":"owner"}],
   "fields":{
    "InvoiceNumber":{"type":"STRING","length":40,"required":true,"property":"Invoice.Number"},
    "Total":{"type":"DECIMAL","precision":2,"required":true,"property":"Invoice.Total","decisions":["D7"]},
    "Status":{"type":"CHOICE_SET_SINGLE","choiceSet":"InvoiceStatus","property":"Invoice.Status"},
    "SupplierId":{"type":"STRING","length":10,"property":"Invoice.Supplier","decisions":["D9"]}}},
  "SupplierRating":{"kind":"native","realizes":[{"class":"Supplier","role":"extension","key":"VendorId"}],
   "decisions":["D11"],
   "fields":{"VendorId":{"type":"STRING","length":10,"required":true,"unique":true},
             "Rating":{"type":"DECIMAL","precision":0,"property":"Supplier.Rating"}}},
  "Supplier":{"kind":"federated","realizes":[{"class":"Supplier","role":"owner"}],
   "primary":{"connection":"<SAP_CONNECTION>","connectionId":"<SAP_CONNECTION_ID>","connector":"<SAP_CONNECTOR_KEY>","object":"Vendor",
              "fields":["VendorId","Name","Country"],
              "properties":{"Name":"Supplier.Name","Country":"Supplier.Country"}},
   "sources":[{"entity":"SupplierRating","fields":{"VendorId":"RatingVendorId","Rating":"Rating"},
               "join":{"primaryField":"VendorId","field":"VendorId"}}]}}}
```

Illustrative. `Total`'s precision is a default (D7). `SupplierId` is a key field, not a relationship, because `Supplier` is federated (D9); its length is the SAP key column's. `SupplierRating` holds the one field the process writes about a supplier, keyed on SAP's vendor id and joined into `Supplier` as a source (D11).

## Shape — the check report

`<MODEL_NAME>-check.json`, phase 7. What each part means, the cross-file checks, the vocabulary bridge, the agreement rule and the reconciliation are [data-model-check-guide.md](data-model-check-guide.md).

| Field | Type | Required | Is |
|---|---|---|---|
| `model` | string | yes | `<MODEL_NAME>` |
| `run` | string | yes | the manifest's `run`, so a report is attributable to one run of the pack |
| `verdict` | object[] | yes | one row per artifact **and per input**: `artifact` (its `path` as the pack manifest lists it — the `.ofn` and the constraints `.ttl` take a row of their own, because an exception against an input blocks every artifact derived from it), `state` (`clear` or `blocked` — **the whole vocabulary**), `blockedBy` (the `E<n>` ids, empty when clear) |
| `realization` | object[] | yes | one row per class of the model: `class` (a `cls:`), `lane` (`native`, `federated`, `reused` or `dropped`), `entities` (the entity names that carry it, empty when dropped), `reason` (string, **required when dropped**: the gate or exception, or `deferred on <issue>` for a deferral), `exception` (the `E<n>` when dropped). A class missing here is a defect |
| `crossFileChecks` | object[] | yes | one row per check of [data-model-check-guide.md § The cross-file checks](data-model-check-guide.md), and for `usageServed` one row per `use:` row: `check` (`namespaceAgrees`, `termsDeclared`, `joinsOnObjectProperties`, `tablesCreated`, `propertiesCovered`, `subjectsAgree`, `traceComplete`, `shapesTargetDeclared`, `usageServed`), `subject` (the id or path it ran against), `result` (`pass` or `fail`), `message` (**required on a fail**) |
| `sourceChecks` | object[] | yes, may be empty | one row per check of [data-model-check-guide.md § The nine checks over the source YARRRML](data-model-check-guide.md), run against the **committed** source YARRRML: `check` (`blockKeyForm`, `subjectReadsPrimaryKey`, `oneSubjectKeyPerClass`, `fieldInDiscovery`, `blockCountInBounds`, `starWithinBudget`, `foldedKeySelected`, `classTypeRow`, `subjectKeyMatchesManifest`), `subject`, `result`, `message`. Empty when no class is federated |
| `joinChecks` | object[] | yes, may be empty | one row per join of `<MODEL_NAME>-joins.json`: `join` (a `jn:`), `verdict` (`pass`, `fail`, `review` or `unverified` — the last for a join with a native side), `containment` (number or null, as the join record has it; null for `unverified`), `warning` (boolean: the verdict is `pass` and the containment is null or below `JOIN_CONTAINMENT`), `exception` (the `E<n>` when it blocks) |
| `nativeReadBack` | object[] | yes, may be empty | one row per native entity: `entity`, `fields` (number), `differences` (string[], verbatim from `<MODEL_NAME>-result.json`; any entry is a defect) |
| `datatypeAgreement` | object[] | yes | one row per cell per property, and per native field — the four readings and the three comparisons |
| `reconciliation` | object[] | yes | one row per declared fact |
| `coverage` | object | yes | the counts of [data-model-check-guide.md § Coverage](data-model-check-guide.md) |
| `unmapped` | object[] | yes, may be empty | one row per data or object property no block maps ([data-model-check-guide.md § Unmapped properties](data-model-check-guide.md#unmapped-properties)): `property` (a `dp:` or `op:`), `class` (a `cls:`), `reason` (the gate's reason, `source of record pending`, `deferred on <issue>`, or the decision or exception's own words), `ledger` (the `D<n>`, `E<n>` or `R<n>`) |
| `deferred` | object[] | yes, may be empty | one row per deferral: `exception` (the `E<n>`), `resolution` (the `R<n>`), `deferredOn` (the issue), `holds` (the entity names in `<MODEL_NAME>-entities.held.json`), `classes` (the `cls:` ids dropped for it) |
| `openItems` | object[] | yes, may be empty | what goes to the target environment or the model's owner: `subject` (an id), `item` |
| `notPerformed` | object[] | yes | every check this run did not run, `check` (string) and `why` (string). It always holds `uip ont validate`, because the model's namespace is the customer's; without this key a check that never ran is indistinguishable from one that passed |

A `datatypeAgreement` row: `cell` (a `cell:`, or null for a native field), `entity` and `field` (for a native field), `property` (a `dp:`), `discovered` (an `fld:`, or null), `declared` / `observed` / `created` / `authored` (the four readings, each a string or null — a missing reading is null, never a passing comparison), and `declaredVsAuthored` / `declaredVsObserved` / `declaredVsCreated`, each `agree`, `defect`, `reconciliation` or `unverifiable`.

A `reconciliation` row: `declared` (string \| null, the SHACL term — **null where the observation is the one with no declaration**, which is the inverse row a source that constrains what the model leaves open produces), `subject` (id[], the `dp:` or `op:` ids the row covers — **several, because one declaration contradicted the same way across six properties is one finding, not six**), `observed`, `created` (what the platform actually built, which is a third reading and not the same as `enforced`), `enforced` (whether the platform holds the line), `note`.

An illustrative report, trimmed, for a model with one native and one federated class and one dropped:

```json
{"model":"invoice-approval","run":"run:invoice-approval/<START_TIMESTAMP>",
 "verdict":[
  {"artifact":"schema.ofn","state":"clear","blockedBy":[]},
  {"artifact":"invoice-approval-entities.json","state":"clear","blockedBy":[]},
  {"artifact":"invoice-approval.yarrrml.yml","state":"clear","blockedBy":[]}],
 "realization":[
  {"class":"cls:Invoice","lane":"native","entities":["Invoice"]},
  {"class":"cls:Supplier","lane":"federated","entities":["Supplier"]},
  {"class":"cls:PaymentRun","lane":"dropped","entities":[],"reason":"connector not allow-listed","exception":"E3"}],
 "crossFileChecks":[
  {"check":"termsDeclared","subject":"invoice-approval.yarrrml.yml","result":"pass"},
  {"check":"tablesCreated","subject":"invoice-approval.yarrrml.yml","result":"pass"},
  {"check":"traceComplete","subject":"invoice-approval-entities.json","result":"pass"}],
 "sourceChecks":[{"check":"subjectReadsPrimaryKey","subject":"cell:Supplier__Vendor","result":"pass"}],
 "joinChecks":[{"join":"jn:<SAP_CONNECTION>/Invoice/SupplierId=<SAP_CONNECTION>/Vendor/VendorId","verdict":"unverified","containment":null,"warning":false}],
 "nativeReadBack":[{"entity":"Invoice","fields":7,"differences":[]}],
 "datatypeAgreement":[
  {"cell":null,"entity":"Invoice","field":"Total","property":"dp:Invoice.Total","discovered":null,
   "declared":"xsd:decimal","observed":null,"created":"DECIMAL","authored":"xsd:decimal",
   "declaredVsAuthored":"agree","declaredVsObserved":"unverifiable","declaredVsCreated":"agree"}],
 "reconciliation":[
  {"declared":"sh:datatype xsd:decimal","subject":["dp:Invoice.Total"],"observed":null,"created":"DECIMAL(,2)","enforced":"yes",
   "note":"precision 2 is a default (D7): the model declares no scale"}],
 "coverage":{
  "terms":[{"kind":"class","count":3,"withLabel":3,"withComment":3},
           {"kind":"dataProperty","count":12,"withLabel":12,"withComment":5}],
  "dataPropertiesWithoutDatatype":0,"objectPropertiesWithoutMaxCount":0,"classesWithoutSourceOfRecord":0},
 "openItems":[{"subject":"cls:PaymentRun","item":"no allow-listed connector for the system the model names"}],
 "notPerformed":[
  {"check":"uip ont validate","why":"the model's namespace is the customer's, which uip ont refuses"},
  {"check":"usageServed","why":"no usage profile was handed over"},
  {"check":"whether a file under resources/ is a registered solution resource","why":"pack, publish and deploy were not run"}]}
```

Why `coverage.terms` is a list and not three numbers: a model whose properties carry labels and no comments is the common shape. Flat totals would report the same shortfall and say nothing about where it sits, and the shortfall is reported per kind or not usefully at all. The totals are the sum of the rows.

## Shape — the access contract

`<MODEL_NAME>-access-contract.json`, written at phase 7 ([data-model-access-contract-guide.md § The access contract](data-model-access-contract-guide.md#the-access-contract)).

| Field | Type | Required | Is |
|---|---|---|---|
| `model` | string | yes | `<MODEL_NAME>` |
| `folderKey` | string \| null | yes, may be null | the tenant folder the entities were created in, as the result has it; null when none were created |
| `objects` | object[] | yes | one record per block of the target YARRRML |
| `views` | object[] | yes, may be empty | one record per created entity and class whose `realizes` role in that entity is `view` |
| `patterns` | object[] | yes, may be empty | one record per row of the usage profile; empty with no profile |

| Record | Field | Type | Required | Is |
|---|---|---|---|---|
| object | `class` | id | yes | the `cls:` the block carries; a junction block's domain class |
| | `block` | id | yes | the `blk:` the record was read from |
| | `entity` | id | yes | the `ent:` the block sits over |
| | `entityName` | string | yes | that entity's name, as created |
| | `kind` | string | yes | `federated`, `native` or `reused` — the whole vocabulary |
| | `folderKey` | string \| null | yes, may be null | the folder the entity is in: the top-level `folderKey`, or for a reused entity the partition manifest's `reused[].folder`; null for a reused entity at tenant level |
| | `role` | string | yes | the class's `realizes` role in that entity; `reused` for a reused entity |
| | `rowKey` | string | yes | the column carrying the key of the entity's primary source, `Id` on a native entity, and a reused entity's block `key`: unique per row |
| | `key` | string | yes | the column the block's subject reads |
| | `columns` | object | yes | each data property's name after `<Class>.` → the column its `po:` entry reads |
| | `imported` | boolean \| null | yes, may be null | true when the result's `imported` lists the entity; null for a reused entity |
| | `importException` | id \| null | yes, may be null | for an entity not imported, the latest open `E<n>` whose `subject` names it; null when none does |
| | `links` | object[] | yes, may be empty | one record per object property the block carries or that is blocked |
| link | `property` | id | yes | the `op:` |
| | `to` | id | yes | the `cls:` the link reaches |
| | `toEntity` | id \| null | yes, may be null | the `ent:` of the block the link reaches; null for `blocked` |
| | `form` | string | yes | `same row`, `join`, `reference` or `blocked` — the whole vocabulary |
| | `column` | string \| null | yes, may be null | for `join` and `reference`, the column on this entity; null otherwise |
| | `toColumn` | string \| null | yes, may be null | the far block's key column, or for `join` the column `column` equals; null for `blocked` |
| | `warning` | boolean | yes | the pair is not known to match |
| | `warningReason` | string \| null | yes, may be null | `not measured`, `containment <n>`, `native side` or `key side not unique`; null when `warning` is false |
| | `exception` | id \| null | yes, may be null | for `blocked`, the `E<n>` that blocks the property |
| view | `class` | id | yes | the `cls:` the entity carries with role `view` |
| | `entity` | id | yes | the `ent:` that carries it |
| | `entityName` | string | yes | that entity's name, as created |
| | `folderKey` | string | yes | the folder the entity is in: the top-level `folderKey` |
| | `key` | string | yes | the column carrying the class's key on the entity's row |
| | `columns` | object | yes | each data property's name after `<Class>.` → the column carrying it on the entity |
| | `property` | id \| null | yes, may be null | the `op:` the class's source is joined to the entity's primary by; a way reads the view only for a `reach` entry over this property |
| | `imported` | boolean | yes | true when the result's `imported` lists the entity |
| pattern | `use` | id | yes | the `use:` row |
| | `component` | string | yes | the row's component |
| | `class` | id | yes | the row's `cls:`: the start class |
| | `with` | id[] | yes, may be empty | the row's `with` |
| | `access` | string | yes | the row's access |
| | `served` | boolean | yes | check 9's result for the row: true for `pass` |
| | `message` | string | yes | check 9's message for the row |
| | `ways` | object[] | yes, may be empty | each correct way to serve the row, at most two; empty when none exists |
| way | `start` | id | yes | the `blk:` the start class is read from; its entity holds every record of the class |
| | `reach` | object[] | yes, may be empty | one record per class of `with`; empty when `with` is |
| | `entities` | number | yes | how many distinct entities the way reads |
| | `sources` | number | yes | how many source objects those entities join, in total |
| | `recommended` | boolean | yes | true on exactly one way of a served row; false on every way of an unserved row |
| reach | `class` | id | yes | the `cls:` of `with` it reaches |
| | `from` | id | yes | the `cls:` it is reached from: the start class or another class of `with` |
| | `property` | id | yes | the `op:` followed |
| | `direction` | string | yes | `forward` when `from` is the property's domain, `inverse` otherwise — the whole vocabulary |
| | `many` | boolean | yes | true when one `from` record can reach several |
| | `form` | string | yes | `same row`, `join` or `reference` — the whole vocabulary |
| | `block` | id \| null | yes, may be null | the `blk:` of the `objects` record the class is read from; null when `view` is set |
| | `view` | id \| null | yes, may be null | the `ent:` of the `views` record for this `class` that the class is read from; null when `block` is set. Exactly one of `block` and `view` is set |
| | `entity` | id | yes | the `ent:` the class is read from |
| | `column` | string \| null | yes, may be null | for `join` and `reference`, the column on the entity `from` is read at; null for `same row` |
| | `toColumn` | string \| null | yes, may be null | for `join` and `reference`, the column on `entity` that `column` equals; null for `same row` |

```json
{"model":"fieldservice","folderKey":"<FOLDER_KEY>",
 "objects":[
  {"class":"cls:ServiceAccount","block":"blk:ServiceAccount","entity":"ent:ServiceAccount","entityName":"ServiceAccount",
   "kind":"federated","folderKey":"<FOLDER_KEY>","role":"owner","rowKey":"IdField","key":"IdField",
   "columns":{"accountName":"Name","customerTier":"CustomerTierC"},"imported":true,"importException":null,"links":[]},
  {"class":"cls:ServiceWorkOrder","block":"blk:ServiceWorkOrder","entity":"ent:ServiceWorkOrder","entityName":"ServiceWorkOrder",
   "kind":"federated","folderKey":"<FOLDER_KEY>","role":"owner","rowKey":"IdField","key":"IdField",
   "columns":{"workOrderNumber":"WorkOrderNumber"},"imported":true,"importException":null,
   "links":[
    {"property":"op:servicedAccount","to":"cls:ServiceAccount","toEntity":"ent:ServiceAccount","form":"join",
     "column":"AccountId","toColumn":"IdField","warning":true,"warningReason":"not measured","exception":null},
    {"property":"op:concernsAsset","to":"cls:InstalledAsset","toEntity":"ent:ServiceWorkOrder","form":"same row",
     "column":null,"toColumn":"AssetIdField","warning":true,"warningReason":"not measured","exception":null}]},
  {"class":"cls:InstalledAsset","block":"blk:InstalledAsset","entity":"ent:ServiceWorkOrder","entityName":"ServiceWorkOrder",
   "kind":"federated","folderKey":"<FOLDER_KEY>","role":"owner","rowKey":"IdField","key":"AssetIdField",
   "columns":{"serialNumber":"SerialNumber"},"imported":true,"importException":null,"links":[]}],
 "views":[
  {"class":"cls:ServiceAccount","entity":"ent:ServiceWorkOrder","entityName":"ServiceWorkOrder","folderKey":"<FOLDER_KEY>",
   "key":"AccountIdField","columns":{"accountName":"AccountName","customerTier":"CustomerTierC"},
   "property":"op:servicedAccount","imported":true}],
 "patterns":[
  {"use":"use:DispatchTriage/ServiceWorkOrder/1","component":"DispatchTriage","class":"cls:ServiceWorkOrder",
   "with":["cls:ServiceAccount","cls:InstalledAsset"],"access":"read","served":true,
   "message":"every class of with is reached from blk:ServiceWorkOrder. cls:InstalledAsset: followed op:concernsAsset from cls:ServiceWorkOrder; op:installedAtAccount joins it to cls:ServiceAccount, not usable: onto blk:InstalledAsset, whose key AssetIdField is not its rowKey IdField. cls:ServiceAccount: followed op:servicedAccount from cls:ServiceWorkOrder; op:installedAtAccount joins it to cls:InstalledAsset, not followed: another route was taken first",
   "ways":[
    {"start":"blk:ServiceWorkOrder","entities":2,"sources":4,"recommended":false,
     "reach":[
      {"class":"cls:InstalledAsset","from":"cls:ServiceWorkOrder","property":"op:concernsAsset","direction":"forward",
       "many":false,"form":"same row","block":"blk:InstalledAsset","view":null,"entity":"ent:ServiceWorkOrder",
       "column":null,"toColumn":null},
      {"class":"cls:ServiceAccount","from":"cls:ServiceWorkOrder","property":"op:servicedAccount","direction":"forward",
       "many":false,"form":"join","block":"blk:ServiceAccount","view":null,"entity":"ent:ServiceAccount",
       "column":"AccountId","toColumn":"IdField"}]},
    {"start":"blk:ServiceWorkOrder","entities":1,"sources":3,"recommended":true,
     "reach":[
      {"class":"cls:InstalledAsset","from":"cls:ServiceWorkOrder","property":"op:concernsAsset","direction":"forward",
       "many":false,"form":"same row","block":"blk:InstalledAsset","view":null,"entity":"ent:ServiceWorkOrder",
       "column":null,"toColumn":null},
      {"class":"cls:ServiceAccount","from":"cls:ServiceWorkOrder","property":"op:servicedAccount","direction":"forward",
       "many":false,"form":"same row","block":null,"view":"ent:ServiceWorkOrder","entity":"ent:ServiceWorkOrder",
       "column":null,"toColumn":null}]}]},
  {"use":"use:DispatchTriage/ServiceWorkOrder/2","component":"DispatchTriage","class":"cls:ServiceWorkOrder",
   "with":[],"access":"read","served":true,
   "message":"grp:ServiceWorkOrder has its primary over WorkOrder and its entity is created",
   "ways":[{"start":"blk:ServiceWorkOrder","entities":1,"sources":3,"recommended":true,"reach":[]}]},
  {"use":"use:AccountCoverageReview/ServiceAccount/1","component":"AccountCoverageReview","class":"cls:ServiceAccount",
   "with":[],"access":"read","served":true,
   "message":"grp:ServiceAccount has its primary over Account and its entity is created",
   "ways":[{"start":"blk:ServiceAccount","entities":1,"sources":1,"recommended":true,"reach":[]}]}]}
```

Illustrative, trimmed: `objects` shows three of the model's blocks, and their `links` only those the patterns follow. Left out are the blocked `hasPartReservation` on the work order's block and `installedAtAccount` on the asset's, a `join` to `ServiceAccount` because the account is mapped from that entity. It joins two classes of the dispatch triage's `with`, so its `message` names it under each, after the route that class was reached by: under the account as a usable route not taken, and under the asset as no route, since reaching the asset from the account would join onto its `AssetIdField` on the work-order entity, whose `key` is not its `rowKey`. Every `views` and `patterns` record the profile of [data-model-artifact-shapes-guide.md § Shape — the usage profile](data-model-artifact-shapes-guide.md#shape--the-usage-profile) gives is shown, as [data-model-access-contract-guide.md § The access contract](data-model-access-contract-guide.md#the-access-contract) rules 7–12 derive it. In each `reach`, the asset comes before the account because `op:concernsAsset` sorts before `op:servicedAccount`. The account review starts from accounts, so its one way reads `ServiceAccount` and pages on `IdField`. The work-order entity carries the account's columns too, as a view: it holds only accounts some work order names, so no account review is pointed at it. The dispatch triage starts from work orders. Its first way joins to `ServiceAccount` for the account; its second reads the account off the work-order row through the view, one entity instead of two, and is recommended. The view may replace the join only because it was joined by `op:servicedAccount`, the property the reach follows. In both the asset is on the same row. Assets are read from the work-order entity: their `key` is `AssetIdField`, which repeats once per work order that names the asset, so a reader pages on the `rowKey`.

## Shape — a ledger row

`<MODEL_NAME>-ledger.json`. The three row kinds, when each is written, and the seven rules on them — ids never reused, append-only with no state field, every decision naming what it chose between, every exception naming what it blocks, every exception recommending, a touch point being a decision, a deferral naming its issue — are [data-model-ledger-guide.md § The ledger](data-model-ledger-guide.md). A flat `rows` array in write order.

| Field | Type | Required | Is |
|---|---|---|---|
| `id` | string | yes | `D<n>`, `E<n>` or `R<n>` |
| `kind` | string | yes | `decision`, `exception` or `resolution` |
| `phase` | string | yes | `bootstrap`, or `1`–`7` |
| `subject` | id[] | yes | the records the row is about. A row whose subject is a name not yet a record carries an empty array and says it in `why` |
| `chose` | string | `decision` only | what was taken — an id where the choice was between records, free text otherwise |
| `over` | string[] | `decision` only | what it was chosen over. Non-empty, except for a touch point (rule 3) |
| `why` | string | `decision`, `resolution` | the reason; for a touch point, the fallback |
| `blocks` | string[] | `exception` only | what does not get written: a record id, or an artifact's `path` as the pack manifest lists it |
| `needs` | string | `exception` only | what a person must resolve. Where the blocked thing is narrower than a whole record — one `po:` entry of a block — `blocks` names the record and `needs` names the entry |
| `recommends` | string | `exception` only | what the pipeline would take if the person said nothing, and **never what it did take**. Every stop in this pipeline computes before it asks ([data-model-pipeline-guide.md § Anti-patterns](data-model-pipeline-guide.md) 5), so an exception with no recommendation is a bare stop handed to someone who cannot answer it. `none: <REASON>` is a recommendation, for a class or key the model names no candidate for. Where the run proceeded on the recommendation rather than waiting, the `D<n>` that did so names this `E<n>` in `why` and the cost of a different answer belongs in `needs` |
| `closes` | string | `resolution` only | the `E<n>` this row closes |
| `decided` | string | `resolution` only | what the person decided, or for a join-check exception a rerun closed, the passing `jn:` — an id where the answer was a record |
| `deferredOn` | string | `resolution`, when it defers | the external issue (key or URL) the held records wait on. Present only on a deferral ([data-model-ledger-guide.md § The ledger](data-model-ledger-guide.md) rule 7) |

```json
{"rows":[
 {"id":"E1","phase":"1","kind":"exception",
  "subject":["cls:ServiceContract"],
  "blocks":["cls:ServiceContract"],
  "needs":"which system keeps the ServiceContract records: UiPath, or the Name of a connector uip is connectors list returns",
  "recommends":"none: neither the class's label nor its comment names a system"},
 {"id":"D2","phase":"3","kind":"decision",
  "subject":["cell:InstalledAsset__Asset","dp:InstalledAsset.installedOn"],
  "chose":"fld:<SF_CONNECTION>/Asset/InstallDate","over":["fld:<SF_CONNECTION>/Asset/CreatedDate"],
  "why":"the field's displayName is \"Install Date\"; CreatedDate is the record's own creation"},
 {"id":"E2","phase":"3","kind":"exception",
  "subject":["op:hasPartReservation"],
  "blocks":["cell:ServiceWorkOrder__WorkOrder","blk:ServiceWorkOrder"],
  "needs":"which pair carries the work-order reference: WorkOrder.Id to WO_ID, or WorkOrder.WorkOrderNumber to WO_REFERENCE, or the swap. Both child columns are VARCHAR(64) and no referential metadata exists. A different answer re-authors the po: entry in both YARRRML files",
  "recommends":"WorkOrder.Id to WO_ID"},
 {"id":"E3","phase":"3","kind":"exception",
  "subject":["op:drawsFromStock"],
  "blocks":["cell:PartReservation__PARTS_RESERVATION","ent:PartReservation"],
  "needs":"whether MATERIAL_NO or UNIT_SERIAL matches WarehouseInventory.ProductSKU. The entity was created on the recommendation, so a different answer costs an update of the join and a new read-back",
  "recommends":"MATERIAL_NO"},
 {"id":"D9","phase":"5","kind":"decision","subject":["ent:ServiceWorkOrder","ent:PartReservation"],
  "chose":"LeftJoin","over":[],
  "why":"touch point — the join type is hard-coded, confirmed on the created entity as SourceJoinCriterias[].JoinType. A NULL key is expected to generate no term; no fallback exists in the federated lane"},
 {"id":"D13","phase":"4","kind":"decision","subject":["grp:ServiceWorkOrder"],
  "chose":"ServiceWorkOrder","over":["ServiceWorkOrderView"],
  "why":"the stem of the group's primary cell's class, taken without the folded-group suffix and accepted by create"}
]}
```

`E1` is a pending source of record: it blocks its one class, which phase 7 lists as not realized, and the run goes on with the rest. It recommends no system because the model names none, and no lane is ever taken by default. `D9` is the one row with an empty `over`: a touch point had no alternative to weigh, and its value is the fallback in `why`. `E3` is the dangerous shape — an exception the run proceeded past, where the answer now costs an update of a created entity, which is why that cost sits in `needs`.
