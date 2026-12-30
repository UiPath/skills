# Errors Guide

Act on each violation's `rule`, `file` and `suggestion` (`Rule`, `File`, `Suggestion` in a success envelope; lower case in a failure's `Data`); never re-implement a check. Per-file rules come from `artifacts check`, `files add` and `validate`; cross-file rules from `validate`. Error codes come in the `Code` of a failure envelope; `NAME_RESERVED` and the field-name rules of `uip df` come in its `Instructions`.

## Recovery table

| Signal | Source | Action |
|---|---|---|
| `OFN-001`, `OFN-002`, `OFN-004`, `OFN-005`, `OFN-009` | local | Fix `{name}.ofn` per [owl-patterns-guide.md](owl-patterns-guide.md); `artifacts check`, `files add`, validate |
| `SHC-002`, `SHC-003`, `SHC-004`, `SHC-006`, `SHC-007`, `SHC-008`, `SHC-009`, `SHC-010` | local | Fix the shapes or constraints file per [shacl-patterns-guide.md](shacl-patterns-guide.md); same loop |
| `SHC-011` | local | WARNING: the `.ttl` declares no SHACL shape, so it is probably another artifact type under the wrong extension. Rename it to its real type's extension, or drop it with `uip ont files remove` (constraints are optional) |
| `MAP-002`, `MAP-004`, `MAP-005`, `MAP-006` | local | Fix the mapping per [mapping-yarrrml-guide.md](mapping-yarrrml-guide.md); same loop |
| `SUM-003` | local | The summary has a root `@context`, so it is the context file: rename it `{name}-context.json` (or `--type context`), or remove `@context` from the summary; same loop |
| `CTX-001`, `CTX-002`, `CTX-003`, `CTX-005`, `CTX-006`, `CTX-007`, `SUM-001`, `SUM-002` | local | Fix the context or summary per [summary-context-guide.md](summary-context-guide.md), or drop it with `uip ont files remove`; same loop |
| `MAP-012` | local | Remove every Data Fabric id from the mapping; keep `table: <Entity>` |
| `XF-001` | local | Exactly one schema, one mapping, any number of constraints (optional) of which at most one is the shapes file `<name>-shapes.ttl`, at most one summary and one context; `files add` / `files remove` |
| `XF-002` | local | WARNING: re-run `uip ont files add` to rebuild the zip. ERROR: rebuild it with `files add` for every artifact |
| `XF-003`, `XF-004` | local | Use `https://ontology.uipath.com/<name>#` for the ontology's terms, `https://ontology.uipath.com/ont#` for `ont:` in the shapes file, and `https://ontology.uipath.com/shapes#` for `shape:` |
| `XF-005` | local | Remove the construct outside OWL 2 QL; record the rule in `rdfs:comment`, or for operations in the shapes file ([owl-patterns-guide.md](owl-patterns-guide.md#field-metadata-for-operations)) |
| `XF-006`, `XF-008` | local | Declare the term in the schema, or fix the name in the mapping or constraints |
| `XF-007` | local | Add `rdfs:label` and `rdfs:comment` to every class and property |
| `XF-009` | local | Give the class a property and a mapping block over a local entity, or fold it into a comment |
| `XF-010` | local | Map every property; give every class a `sh:targetClass` shape |
| `XF-012`, `XF-013` | local | The entity is missing from the solution or the column isn't a field. Add the local entity (`cd "<SOLUTION_DIR>" && uip df entities create <E> --local --body "$(cat "<BODY_FILE>")" --output json`) and link it (`uip ont update <Name> --local --add-entity <E> --solution-folder "<SOLUTION_DIR>" --output json`), or fix the name; when the field is genuinely missing, after confirmation `cd "<SOLUTION_DIR>" && uip df entities update <E> --local --body "$(cat "<CHANGE_FILE>")" --output json` adding it, then validate |
| `XF-014`, `XF-015` | local | Declare the object property or add the join per [mapping-yarrrml-guide.md](mapping-yarrrml-guide.md#joins) |
| `XF-017` | local | A relationship cycle among the ontology's entities. After confirmation, remove one RELATIONSHIP field of the loop locally (`cd "<SOLUTION_DIR>" && uip df entities update <E> --local --body "$(cat "<CHANGE_FILE>")" --output json` with `removeFields`), keep the inverse in the schema ([owl-patterns-guide.md](owl-patterns-guide.md#inverse-properties)), then validate |
| `XF-019` | local | Copy the choice-set value names exactly into `sh:in`; add a missing value with `cd "<SOLUTION_DIR>" && uip df choice-set-values create <C> <VALUE> --local --output json`, or author a missing choice set with `cd "<SOLUTION_DIR>" && uip df choice-sets create <C> --local --output json` and its values, then validate |
| `XF-022` | local | Change the property's `DataPropertyRange` to `xsd:string` in `{name}.ofn`: that range is what fails at deploy. Then drop `xsd:anyURI` from its mapping entry and its `sh:datatype`, so the three files agree; `artifacts check`, `files add`, validate |
| `ZIP-001` | local | The zip exceeds the service limits. Split large constraint files or trim summary and context, then `uip ont files add` again |
| `SVC-001` | service | Every service finding is `SVC-001` on the named file. Fix the syntax it names; same loop |
| `ENTITY_ID_IGNORED` | service | An `SVC-001` WARNING naming it; same fix as `MAP-012` |
| `ValidationFailed` | CLI | The ERRORs are in `Data`; fix each per the rows above, then validate |
| `ServiceValidationUnavailable` | CLI | Service validation needs `uip login`; ask for it, then validate again; stop if the service stays unreachable |
| `ServiceValidationFailed` | CLI | The service could not validate; `Instructions` carries its answer (`Not Found` when the tenant has no validate endpoint) and `Data` the local results. Stop and tell the user; never pack as validated |
| `ArtifactCheckFailed` | CLI | The ERRORs are in `Data.violations`; nothing was attached. Fix them, then `files add` again |
| `ArtifactTypeUnresolved`, `InvalidArtifactFileName` | CLI | Rename the file to the `{name}-…` convention (`{name}-summary.json`, `{name}-context.json`) or pass `--type`; never name a file `ontology.json` |
| `ArtifactTypeAlreadyPresent` | CLI | Re-add under the existing file name, or `files remove` the old one first |
| `ArtifactTypeNotSupported` | CLI | Drop the file; only the five artifact types are supported |
| `ArtifactNotFound` | CLI | Check `uip ont files list <Name> --local` and use the listed name |
| `NoParentSolution` | CLI | `--solution-folder` holds no `.uipx`; fix `SOLUTION_DIR` or init the solution (Stage 3) |
| `OntologyNotFound` | CLI | Create the resource (Stage 6), or fix the name from `uip ont list --local` |
| `OntologyNameTaken` | CLI | The name is used in the solution: ask for another, or update the existing resource |
| `InvalidOntologyName` | CLI | Use a name matching the `ONTOLOGY_NAME` pattern |
| `EntityNotFound` | CLI | Author it locally with `uip df entities create <E> --local --body "$(cat "<BODY_FILE>")"` (Stage 4), or fix the name |
| `LocalFlagRequired` | CLI | Add `--local`: every command that acts only on the solution needs it, `operations create`, `update` and `delete` and `mock-records` included |
| `MockRecordsCsvMissing` | CLI | `mock-records import --dir` found no CSV for an object; `Data.problems` names each missing file. Add them, each with at least one row (`mock-records generate <Name> --local --empty --dir <folder>` writes the header rows to fill; a header-only file is refused), or load one object with `--file`. Nothing written |
| `LocalAndFolderConflict`, `FolderKeyAndPathConflict`, `InvalidArguments` | CLI | Drop the flag that doesn't belong to the local flow (`files list` takes `--local` or `--package`, never both) |
| `InvalidFolderKey`, `InvalidFolderPath` | CLI | The local flow passes no folder key or path; drop it |
| `ConfirmationRequired` | CLI | `uip ont delete` and `uip ont operations delete` need `--yes`; ask the user first |
| `InvalidOperationName`, `OperationNameTaken` | CLI | The name is a letter then letters, digits, `-` or `_` (100 characters at most), unique ignoring case. `OperationNameTaken` means the ontology already registers it: change it with `uip ont operations update`, or pick another name |
| `OperationNotFound`, `OperationSourceMissing` | CLI | Check `uip ont operations list --ontology <Name> --local`. `update` of a name the ontology does not register: `create` it with `--kind`. A registered operation with no source: restore its `.ts` under `ontology/<Name>/operations/` |
| `OperationNotRegistered` | CLI | `files add` or a mock run was given a `.ts` with no entry in the ontology's `ontology.json`, or a zip rebuild met a `.ts` entry with no kind. Run the command the instructions name: `uip ont operations create <name> --kind READ\|WRITE --local`, which registers the file as written, or `update <name> --kind READ\|WRITE` for an entry with no kind. A `.js` or `.ttl` entry of that name goes first with `files remove`. Nothing was attached |
| `OperationNotTypeScript` | CLI | `operations update` named a `.js` or `.ttl` operation, whose kind its own file holds; leave it as it is |
| `OntologySchemaInvalid` | CLI | The `.ofn` cannot be used. `Message` gives the line and column and what to fix. There is no `Data.problems`. Fix the file in `WORKDIR`, `artifacts check`, `files add`, retry; nothing was attached |
| `OntologyShapesInvalid` | CLI | The shapes file cannot be used. `Message` names the field and what to fix: a class or path the schema does not declare, an unknown `ont:` term, a value a term does not take (such as `ont:filter lists "eq"`, which takes `"="`), a term stated twice. There is no `Data.problems`. Fix the file in `WORKDIR`, `artifacts check`, `files add`, retry; nothing was attached |
| `OntologyMappingInvalid` | CLI | The mapping cannot be used. `Message` names the object and the line: text that is not YAML, no `mappings`, an operation other than `select`, `insert`, `update` and `delete`. There is no `Data.problems`. Fix the file in `WORKDIR`, `artifacts check`, `files add`, retry; nothing was attached |
| `OntologyFilesMissing` | CLI | The ontology has no schema in its zip: `operations create` and the mock run need it. Attach the `.ofn`, the shapes file and the mapping with `files add`, then retry |
| `OntologyTypesMissing` | CLI | The zip has a schema but no `<name>.d.ts`. Add the `.ofn` again with `files add`, which generates it |
| `ArtifactGenerated` | CLI | `files add` was given a `.d.ts`, or `files remove` named the generated one. The declarations follow the schema, the shapes file and the mapping: add those, or remove the `.ofn`. Nothing changed |
| `OperationsSdkInstallFailed` | CLI | The first mock run could not install the operations compiler: npm is not on PATH or cannot reach the registry that serves `@uipath` packages. The message carries npm's error. Nothing was left behind; once npm works, run again |
| `OperationCheckFailed` | CLI | The mock run's type check found errors, or the file breaks a `COMPILE_*` rule that needs no ontology. Each `Data.problems` entry has `file`, `line`, `code` and `reason`. Fix those lines and run again. When a `TSnnnn` reason says a method is missing on a field (`eq`, `asc`, `groupBy`, `sum`, an update of the field), add the missing term to that field's shape; when a write is refused, the object needs a key field or the write in its mapping's `operations` ([operations-guide.md](operations-guide.md#what-the-types-come-from)). Ask the user first before adding `ont:writable`. A returned row that does not match the return type is a `TS2322`: a selected field that may be empty is `T \| null` |
| `OperationCompileFailed` | CLI | The source type-checks but the platform refuses it. Each `Data.problems` entry has `file`, `line`, `reason` and a `COMPILE_*` `code`: fix it as the [compile codes](#compile-codes) say and run again. The ontology service refuses the same sources at install, and `files add` does not compile, so mock-run before adding |
| `OperationInputInvalid` | CLI | `--input` must be one JSON object of at most 1 MiB |
| `OperationRunFailed` | CLI | The mock run failed, with the platform's code in `Data.error.code` (`MISSING_REQUIRED_PARAM`, `MALFORMED_REQUEST`, `SCRIPT_FAILED`, `RECORD_NOT_FOUND`, `MORE_THAN_ONE_RESULT`, `WRITE_KEY_NOT_UNIQUE`): a missing or mistyped input, a bad statement, a thrown error, a value the sample table refuses, a read with no `limit()` over more than 200 sample rows (write `limit(n)`, page with `offset()`, or narrow the `where()`), a select of every field with no `where()` and a `limit()` of 1000 or more (`select()` the fields used, or add a `where()`), a run past one of the platform's limits ([operations-guide.md § Run limits](operations-guide.md#run-limits)), a call the function leaves un-awaited, or a `sample-records.json` that is not an object of arrays by object name. Fix the input, the source or the samples and run again |
| `OperationSourceUnsafe` | CLI | An operation file or folder is a link, over 512 KiB or outside the solution. Nothing changed; replace it with a regular file inside `ontology/<Name>/operations/` |
| `OperationSourceOutside` | CLI | `files add` was given an operation source outside `ontology/<Name>/operations/`. Nothing attached; pass the source from that folder |
| `stale` or `unregistered` in `operations list` | CLI | `stale`: the zip's entry differs from the source (the starting file, an older source, or a `.js` entry): `uip ont files add <Name> "<SOLUTION_DIR>/ontology/<Name>/operations/<name>.ts" --local`. `unregistered`: a file with no entry: `uip ont operations create <name> --kind READ\|WRITE --local` registers it as written |
| `ResourceFileMissing`, `InvalidResourceArchive` | CLI | Rebuild the zip with `uip ont files add` for every artifact |
| `InvalidAttachedFile`, `FileAttachNotSupported`, `ResourceNotFound` | CLI | The attach was refused; read `Instructions`, fix the solution state, then `files add` again |
| `PackageNotFound`, `OntologyNotInPackage` | CLI | Pass the `PACKAGE_PATH` pack reported; if the ontology is missing, validate and pack again |
| `OntologyManifestNotWritten` | CLI | Re-run `uip ont files add`; if it repeats, stop and report the CLI version |
| `Ambiguous match`, `No remote resource found with key` | connection import | Pass `--folder-path '<CONNECTION_FOLDER>'` to the `--kind Connection` import, or, after the user picks one of the listed candidates, `--cloud-key '<CLOUD_KEY>'` |
| `CONNECTION_NOT_FOUND`, or a federated connection missing from the solution | `uip df` | Import the connection (Stage 3), then create the federated entity again |
| `Not logged in` on a federated `uip df entities create … --local` | `uip df` | A connector source makes that create read the connection and the source object's fields from the tenant; ask for `uip login`, then retry. A federated entity over local native sources only never needs it |
| `unknown command 'operations'` | `uip` | The installed `uip` has no `uip ont operations`. Stop and ask the user to update `uip`, then re-run; write no operation source |
| `unknown command 'ont'` | `uip` | The installed `uip` predates the ontology tool. Stop and ask the user to update `uip`, then re-run from the saved model. Never pack, refresh or import resources instead: a package without the ontology is not the result |
| `NAME_RESERVED` (in `Instructions`) | `uip df` | The entity is named `Order` or `Group`. Propose a domain name (`SalesOrder`), confirm it, use it in the class map, every body and the mapping, then create it |
| `REFERENCE_TARGET_NOT_FOUND`, `CHOICE_SET_NOT_FOUND` | `uip df` | The create order is wrong or a name is misspelled: create the target entity or choice set first, then retry |
| `RELATIONSHIP_CYCLE` | `uip df` | The field would close a reference cycle. Keep the relationship on one side and express the inverse with `InverseObjectProperties` ([relationships-guide.md](relationships-guide.md)) |
| `RELATIONSHIP_TARGET_FEDERATED` | `uip df` | A federated entity can't be a `RELATIONSHIP` target: use a plain column joined to its key column |
| `FEDERATED_UPDATE_NOT_SUPPORTED` | `uip df` | After confirmation, `uip df entities delete <F> --local --yes`, then create it again with the changed body |
| `ENTITY_IN_USE`, `CHOICE_SET_IN_USE` | `uip df` | Another entity's field still references it: after confirmation, change that field first (`uip df entities update <E> --local`) |
| `CHOICE_SET_NAME_TAKEN`, `CHOICE_SET_VALUE_NAME_TAKEN`, `ENTITY_NAME_TAKEN`, "Entity '<E>' already exists" | `uip df` | The duplicate check was skipped: reuse the existing choice set, value or entity (names are unique regardless of case) |
| `INVALID_NAME` | `uip df` | The choice-set name breaks the naming rules or is a reserved keyword: pick a domain name per [entity-guide.md](entity-guide.md) |
| `INVALID_FEDERATED_SOURCE`, `INVALID_JOIN`, `UNSUPPORTED_SOURCE_COLUMN` | `uip df` | Fix the federated body: each source names an `entityName` or a `connectionName` + `object`, each join side names a source of this entity, no join relates the primary source to itself, and every native source column it maps or joins on is a plain column. A relationship, choice-set, file or auto-number column, or an imported type such as `INT`, is refused even with a `type` override: leave it out of `fields` and joins ([entity-guide.md](entity-guide.md#federated-entities)) |
| `referenceEntityName` or `choiceSetName` unknown, or local choice sets or federated create unknown | `uip df` | The `uip` build cannot author these locally. Stop and ask for a newer CLI; never substitute `STRING` |
| `InstallError` "Missing in the target folder" | deploy, via `uipath-solution` | The entity, column or choice set is not in the solution. Add it locally (`cd "<SOLUTION_DIR>" && uip df entities create <E> --local --output json`, or `entities update`), validate, pack, and redeploy through `uipath-solution` |
| `InstallError` naming an operation, a line and a `COMPILE_*` code | deploy, via `uipath-solution` | The ontology service refused the source at install, as a mock run would have. Fix the `.ts` as the [compile codes](#compile-codes) say, `files add` it, validate, pack, and redeploy through `uipath-solution` |
| Packed listing differs from the validated set | `files list --package` | `files add` again, validate, pack |
| `BLOCKED_AMBIGUITY` | skill | A class-to-entity, join or identifier has no unique answer: stop and ask |

## Compile codes

`OperationCheckFailed` and `OperationCompileFailed` name each refusal with a `TSnnnn` or one of these codes, the file and the line, and an install error names the same codes. The type check runs first: its `TSnnnn` errors come before any `COMPILE_*` check of the file, so fix those first. Fix the line the problem names; a refusal that needs the ontology says which term, key or write to add (see [operations-guide.md](operations-guide.md#what-the-types-come-from)).

| Code | Fix |
|---|---|
| `COMPILE_SYNTAX_ERROR` | The source does not parse. Fix the syntax at the line |
| `COMPILE_SYNTAX_REFUSED` | Valid TypeScript the compile does not take: a decorator, `with`, a top-level `await` (put it inside the function), or syntax that writes code instead of only types (an `enum`, a `namespace` with values, a class parameter property). Use a plain object or `const`, and `x as T` for a cast |
| `COMPILE_TYPE_REFUSED` | Type-level programming: conditional, mapped, `infer`, template literal and intersection types, a generic type alias or interface, `declare`. Write plain annotations |
| `COMPILE_GLOBAL_REFUSED` | The sandbox has no such global (`Intl`, `Atomics`, or `console`, `setTimeout`, `fetch` and the others when their type error is suppressed). `ontology`, `globalThis`, `eval`, `Function` and `arguments` are refused too: read and write through `ctx.objects`. Delete the use, or compute the value with the language's built-ins |
| `COMPILE_NAME_RESERVED` | A name starting with `__` belongs to the compiled code. Rename the variable or parameter |
| `COMPILE_TOO_LARGE` | The source and the module compiled from it are together over 512 KiB, or one statement is over 32768 characters of SQL. Split the operation or the query |
| `COMPILE_TOO_DEEP` | The source nests more than 200 levels. Split deep expressions into `const`s |
| `COMPILE_IMPORT_REFUSED` | Delete every `import` (also `import type`) and every `export` except `export default async function defineOperation(…)`. `Context`, the value types and the ontology's types are globals |
| `COMPILE_OPERATION_REFUSED` | Make the file `export default async function defineOperation(ctx: Context, …): Promise<…>` with its parameters typed in place. `ctx.params` and the `defineOperation({ … })` object form are refused |
| `COMPILE_OUTPUTS_REFUSED` | The return type does not fit the registered kind, or a READ's columns are outside the grammar. A READ returns `Promise<{ … }[]>` or `Promise<{ … }>` with columns typed `string`, `number`, `boolean`, `Integer`, `Decimal`, `LocalDate` or `Timestamp` (`T[]` for a list, `T \| null` for one that may be empty); a WRITE returns `Promise<void>`. Fix the return type, or the kind with `operations update` |
| `COMPILE_KIND_REFUSED` | The registered kind is missing or not `READ` or `WRITE`, or the label or description is not text. Set it with `uip ont operations update <name> --kind READ\|WRITE --local` |
| `COMPILE_NAME_REFUSED` | The file name, or an object, field or column name in a query, is not one a statement can hold. A file name is a letter, then up to 99 letters, digits, `-` or `_`; create the operation again under a valid name |
| `COMPILE_PARAMETER_REFUSED` | A parameter is named like something every object has, such as `constructor` or `toString`, or is not a name the platform accepts, or its type is not one the grammar has |
| `COMPILE_CHAIN_REFUSED` | A query the compiler cannot follow or the query service would refuse: a call the operations API does not have (`toSql()`), a field or object the ontology lacks (the reason suggests the name), a `limit` or `offset` out of range (the reason gives the range), or more joins, comparisons, sort keys, aggregates or group-by keys than the query service takes |
| `COMPILE_SQL_REFUSED` | `ctx.sql` is not available. Build the query with the object's query steps |
| `COMPILE_WRITE_REFUSED` | A write the rules refuse: a write in a READ, in a loop or a callback, two writes that always run, an insert of anything but one record written field by field, an update or delete not named by `where(f.<key>.eq(value))`, or an update that sets the field it names the record by. Make the write the one `insert`, `update` or `delete`, as the last data call |
| any other `COMPILE_*` code | Read the problem's `reason`; it says what to change, and the code stays the same when the wording changes. If no change is clear from it, show the problem to the user and stop |

Deploy-stage rejections other than "Missing in the target folder" (`TypeIncompatible`, `EntityConflict`, an ontology rename onto a taken name) belong to `uipath-solution`.
