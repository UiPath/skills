# Errors Guide

Act on each violation's `rule`, `file` and `suggestion` (`Rule`, `File`, `Suggestion` in a success envelope; lower case in a failure's `Data`); never re-implement a check. Per-file rules come from `artifacts check`, `files add` and `validate`; cross-file rules from `validate`. Error codes come in the `Code` of a failure envelope; `NAME_RESERVED` and the field-name rules of `uip df` come in its `Instructions`.

## Recovery table

| Signal | Source | Action |
|---|---|---|
| `OFN-001`, `OFN-002`, `OFN-004`, `OFN-005`, `OFN-009` | local | Fix `{name}.ofn` per [owl-patterns-guide.md](owl-patterns-guide.md); `artifacts check`, `files add`, validate |
| `SHC-002`, `SHC-003`, `SHC-004`, `SHC-006`, `SHC-007`, `SHC-008`, `SHC-009`, `SHC-010` | local | Fix the constraints file per [shacl-patterns-guide.md](shacl-patterns-guide.md); same loop |
| `SHC-011` | local | WARNING: the `.ttl` declares no SHACL shape, so it is probably another artifact type under the wrong extension. Rename it to its real type's extension, or drop it with `uip ont files remove` (constraints are optional) |
| `MAP-002`, `MAP-004`, `MAP-005`, `MAP-006` | local | Fix the mapping per [mapping-yarrrml-guide.md](mapping-yarrrml-guide.md); same loop |
| `SUM-003` | local | The summary has a root `@context`, so it is the context file: rename it `{name}-context.json` (or `--type context`), or remove `@context` from the summary; same loop |
| `CTX-001`, `CTX-002`, `CTX-003`, `CTX-005`, `CTX-006`, `CTX-007`, `SUM-001`, `SUM-002` | local | Fix the context or summary per [summary-context-guide.md](summary-context-guide.md), or drop it with `uip ont files remove`; same loop |
| `MAP-012` | local | Remove every Data Fabric id from the mapping; keep `table: <Entity>` |
| `XF-001` | local | Exactly one schema, one mapping, any number of constraints (optional), at most one summary and one context; `files add` / `files remove` |
| `XF-002` | local | WARNING: re-run `uip ont files add` to rebuild the zip. ERROR: rebuild it with `files add` for every artifact |
| `XF-003`, `XF-004` | local | Use `https://ontology.uipath.com/<name>#` and `https://ontology.uipath.com/shapes#` for `shape:` |
| `XF-005` | local | Remove the construct outside OWL 2 QL; record the rule in `rdfs:comment` or SHACL. The field metadata constructs of [owl-patterns-guide.md](owl-patterns-guide.md#field-metadata-for-operations) are not to be removed: when `XF-005` rejects one, the installed `uip` predates them. Tell the user to update `uip` |
| `XF-006`, `XF-008` | local | Declare the term in the schema, or fix the name in the mapping or constraints |
| `XF-007` | local | Add `rdfs:label` and `rdfs:comment` to every class and property |
| `XF-009` | local | Give the class a property and a mapping block over a local entity, or fold it into a comment |
| `XF-010` | local | Map every property; give every class a `sh:targetClass` shape |
| `XF-012`, `XF-013` | local | The entity is missing from the solution or the column isn't a field. Add the local entity (`cd "<SOLUTION_DIR>" && uip df entities create <E> --local --body '<BODY>' --output json`) and link it (`uip ont update <Name> --local --add-entity <E> --solution-folder "<SOLUTION_DIR>" --output json`), or fix the name; when the field is genuinely missing, after confirmation `cd "<SOLUTION_DIR>" && uip df entities update <E> --local --body '<CHANGE>' --output json` adding it, then validate |
| `XF-014`, `XF-015` | local | Declare the object property or add the join per [mapping-yarrrml-guide.md](mapping-yarrrml-guide.md#joins) |
| `XF-017` | local | A relationship cycle among the ontology's entities. After confirmation, remove one RELATIONSHIP field of the loop locally (`cd "<SOLUTION_DIR>" && uip df entities update <E> --local --body '<CHANGE>' --output json` with `removeFields`), keep the inverse in the schema ([owl-patterns-guide.md](owl-patterns-guide.md#inverse-properties)), then validate |
| `XF-019` | local | Copy the choice-set value names exactly into `sh:in`; add a missing value with `cd "<SOLUTION_DIR>" && uip df choice-set-values create <C> <VALUE> --local --output json`, or author a missing choice set with `cd "<SOLUTION_DIR>" && uip df choice-sets create <C> --local --output json` and its values, then validate |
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
| `EntityNotFound` | CLI | Author it locally with `uip df entities create <E> --local --body '<BODY>'` (Stage 4), or fix the name |
| `LocalFlagRequired` | CLI | Add `--local` |
| `LocalAndFolderConflict`, `FolderKeyAndPathConflict`, `InvalidArguments` | CLI | Drop the flag that doesn't belong to the local flow (`files list` takes `--local` or `--package`, never both) |
| `InvalidFolderKey`, `InvalidFolderPath` | CLI | The local flow passes no folder key or path; drop it |
| `ConfirmationRequired` | CLI | `uip ont delete` and `uip ont operations delete` need `--yes`; ask the user first |
| `InvalidOperationName`, `OperationNameTaken`, `OperationKindInvalid` | CLI | The name is a letter then letters, digits, `-` or `_` (100 characters at most), unique ignoring case; `--kind` is `read` or `write`. Pick another name or kind |
| `OperationNotFound`, `OperationSourceMissing` | CLI | Check `uip ont operations list --ontology <Name> --local`; `create` an operation with no source, or restore its `.ts` under `.ontology-operations/<Name>/` |
| `OntologySchemaInvalid` | CLI | The `.ofn` cannot be used. `Message` names the field and what to fix (a malformed annotation value, a range or axiom the field cannot have). There is no `Data.problems`. Fix the file in `WORKDIR`, `artifacts check`, `files add`, retry |
| `OntologyMappingInvalid` | CLI | The mapping cannot be used. `Message` names the object (a column the entity lacks, a class with no source or more than one, no `s`). There is no `Data.problems`. Fix the file in `WORKDIR`, `artifacts check`, `files add`, retry |
| `OperationTypesFailed` | CLI | No object in the ontology can back a scaffold. Its instructions name the annotation to add (for example `ont:filter` on a field, or for a write scaffold `ont:writable` on a field of an object with one identity field, per [operations-guide.md](operations-guide.md#what-each-operation-needs-from-the-schema-and-mapping)). Add it in `WORKDIR`, `artifacts check`, `files add`, retry |
| `OperationCheckFailed` | CLI | Type errors in a source. Each `Data.problems` entry has `file`, `line` and `reason` (a `TSnnnn` error): fix those lines (a field the class lacks, a write in a READ, a wrong parameter type), then `operations update`. A type-check reason is raw TypeScript (for example `Property 'eq' does not exist on type ...`): when it says a method is missing on a field (`eq`, `asc`, `groupBy`, `sum`, an update of the field), check that field's annotation in the `.ofn` and add the missing one ([operations-guide.md](operations-guide.md#what-each-operation-needs-from-the-schema-and-mapping)); ask the user first when it is `ont:writable`. A compile-stage refusal (`OperationCompileFailed`) says `add AnnotationAssertion(...)` itself. Nothing was attached |
| `OperationCompileFailed` | CLI | The source type-checks but the platform refuses it. Each `Data.problems` entry has `file`, `line`, `reason` and a `COMPILE_*` `code`: fix it as the [compile codes](#compile-codes) say (remove the construct, or add what it lacks to the schema or mapping), then `operations update`. Nothing was attached. The ontology service refuses the same sources at install |
| `OperationInputInvalid` | CLI | `--input` must be one JSON object of at most 1 MiB |
| `OperationRunFailed` | CLI | The mock run failed: a missing or mistyped input (`ONTOLOGY.OPERATIONS.INPUT.INVALID` in `Data.error.code`), a bad statement, a value the sample table refuses (`CHECK constraint failed: <field>`: the value is outside the field's allowed values or over its length; fix the input or the sample), a read with no `limit()` over more than 50 sample rows (write `limit(n)`, page with `offset()`, or narrow the `where()`), a write whose key is null or missing (pass the key), or a malformed `sample-records.json` (an object of arrays by class name). Fix the input, the source or the samples and run again |
| `OperationSourceUnsafe` | CLI | An operation file or folder is a link, over 512 KiB or outside the solution. Nothing changed; replace it with a regular file inside `.ontology-operations/` |
| `stale` or `not-packaged` in `operations list` | CLI | The zip's operation differs from the source (or is a `.js` entry), or is not there yet. `operations update <name>`; it replaces the entry with the `.ts` and leaves `current` |
| `ResourceFileMissing`, `InvalidResourceArchive` | CLI | Rebuild the zip with `uip ont files add` for every artifact |
| `InvalidAttachedFile`, `FileAttachNotSupported`, `ResourceNotFound` | CLI | The attach was refused; read `Instructions`, fix the solution state, then `files add` again |
| `PackageNotFound`, `OntologyNotInPackage` | CLI | Pass the `PACKAGE_PATH` pack reported; if the ontology is missing, validate and pack again |
| `OntologyManifestNotWritten` | CLI | Re-run `uip ont files add`; if it repeats, stop and report the CLI version |
| `Ambiguous match`, `No remote resource found with key` | connection import | Pass `--folder-path "<CONNECTION_FOLDER>"` to the `--kind Connection` import, or `--cloud-key` from the listed candidates |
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
| `InstallError` naming an operation, a line and a `COMPILE_*` code | deploy, via `uipath-solution` | The ontology service refused the source at install, as `operations update` would have. Fix the `.ts` as the [compile codes](#compile-codes) say, `operations update`, validate, pack, and redeploy through `uipath-solution` |
| Packed listing differs from the validated set | `files list --package` | `files add` again, validate, pack |
| `BLOCKED_AMBIGUITY` | skill | A class-to-entity, join or identifier has no unique answer: stop and ask |

## Compile codes

`OperationCompileFailed` and an install error name each refusal with one of these codes, the file and the line. Fix the line the problem names; a refusal that needs the schema or the mapping says which annotation, axiom or line to add (see [operations-guide.md](operations-guide.md#what-each-operation-needs-from-the-schema-and-mapping)).

| Code | Fix |
|---|---|
| `COMPILE_SYNTAX_ERROR` | The source does not parse. Fix the syntax at the line |
| `COMPILE_SYNTAX_REFUSED` | Valid TypeScript the platform does not take: a decorator, `with`, a top-level `await` (put it inside the handler), or syntax that writes code instead of only types (see `TS1294`). Rewrite it as plain syntax |
| `TS1294` | "This syntax is not allowed when 'erasableSyntaxOnly' is enabled", as a type-check reason or in a `COMPILE_SYNTAX_REFUSED` problem. The source uses an `enum`, a `namespace` with values, a class parameter property (`constructor(private a: string)`) or a `<T>x` cast. Use a plain object or `const` for an enum, plain `const`s for a namespace, a field set in the constructor body, and `x as T` for a cast |
| `COMPILE_TYPE_REFUSED` | Type-level programming: conditional, mapped, `infer`, template literal and intersection types, a generic type alias or interface, `declare`, or a union of more than 64 members. The types come from the ontology's declarations, so write plain annotations or none |
| `COMPILE_GLOBAL_REFUSED` | The sandbox has no such global. It has plain JavaScript values, `Math`, `JSON`, `Date`, `Promise` and the collection and typed-array classes, and no `console`, timers (`setTimeout`), network (`fetch`), `URL`, `Intl`, `TextEncoder`, `structuredClone`, `process` or `require`. `ontology`, `globalThis`, `eval`, `Function` and `arguments` are refused too: read and write through `ctx.objects`. Delete the use, or compute the value with what the sandbox has |
| `COMPILE_NAME_RESERVED` | A name starting with `__` belongs to the compiled code. Rename the variable or parameter |
| `COMPILE_TOO_LARGE` | A size limit: a source, or a source and the module compiled from it together, over 512 KiB; one query's SQL over 32,768 characters; one expression over 32,768 nodes once every `const` in it is written out. Split the operation, or the query, into operations of their own |
| `COMPILE_TOO_DEEP` | The source nests more than 200 levels deep (parentheses, arrays, calls, arrows, a long chain of `+`). Split deep expressions into `const`s, one step each |
| `COMPILE_IMPORT_REFUSED` | Delete every `import` (also `import type`, a dynamic `import()`, `import.meta` and `/// <reference>`) and every `export` except `export default defineOperation({ ... })`. `defineOperation` and the ontology types are globals |
| `COMPILE_OPERATION_REFUSED` | Make the file `export default defineOperation({ ... })` with `label`, `kind`, `description` and `parameters` written as literals in place: no variables, spreads or computed values, and `ctx` is never passed on as a whole |
| `COMPILE_OUTPUTS_REFUSED` | A READ declares `outputs`: columns typed `string`, `number`, `integer`, `boolean`, `date` or `datetime` (with `[]` and `?`), or `"passthrough"`. `outputs: {}` is refused, and a WRITE declares none |
| `COMPILE_NAME_REFUSED` | The operation name is a letter, then up to 99 letters, digits, `-` or `_`. Create the operation again under a valid name |
| `COMPILE_PARAMETER_REFUSED` | A parameter name is a letter, then up to 99 letters, digits or `_`, and not a name such as `constructor`; its type is `string`, `number`, `integer`, `boolean`, `date` or `datetime`, with `?` when optional |
| `COMPILE_CHAIN_REFUSED` | A query the platform cannot follow or run, which is about the query's shape, not a write (write rules are `COMPILE_WRITE_REFUSED`). A select of every column with no `where()`: `select()` the columns the operation uses, add a `where()`, or add a constant `limit(n)` of at most 999 (a `limit` of 1000 or more, or one from a parameter, is refused). A filter, sort, group or total the field does not allow: add the field's `ont:filter`, `ont:sort`, `ont:group` or `ont:aggregate` word in the `.ofn`, or use the methods it has. A read of an object whose mapping `operations` leaves out `select`: the user decides whether to add it. A contained object: filter the parent key with `where(<parentKey>.eq(...))` or `in`, or come through the parent's link. A join: give it its condition. `as()`: drop it. A sort: only by a column the query returns. A `limit` or `offset` that is not a whole number in range (`limit` 1 to 2147483646, `offset` 0 to 2147483646): change the constant (a value from a parameter fails the run instead) |
| `COMPILE_WRITE_REFUSED` | A write that breaks the ontology's rules for it, which are about the write, not the query's shape. A write the mapping's `operations` excludes: the user decides whether to add it to `operations`. A field the object does not have, or that is not `ont:writable` for this write: fix the name, or ask the user before adding `ont:writable` with the operation. An insert missing a required field: set it in the insert. A field that always has a value set to `null` or empty text, or an `update()` or `insert()` that sets nothing: set a value. A constant over `maxLength`, outside the field's `DataOneOf` values, outside its `minInclusive` to `maxInclusive` range or over its `totalDigits` or `fractionDigits`: change the value (a value from a parameter is checked in the handler, not here) |
| `COMPILE_SECOND_WRITE` | One write per run. Move the second change into an operation of its own |
| `COMPILE_READ_AFTER_WRITE` | Move every query before the write; the write is the last data call |
| `COMPILE_WRITE_IN_LOOP` | Take the write out of the loop or callback: one record per run |
| `COMPILE_WRITE_NOT_BY_KEY` | `update` and `delete` say `where(f.<key>.eq(value))` with the object's one identity field and nothing else (no other field, no `in`, no second condition). That field is the column in the mapping's `s`, or the field mapped to `Id`, and needs `ont:filter` with `eq`; add what is missing |
| `COMPILE_WRITE_COMPOSITE_KEY` | The object's identity is several columns, so it cannot be inserted into, updated or deleted. It is still read. Tell the user; change the mapping's `s` to one unique column only if they agree |
| `COMPILE_WRITE_NO_KEY` | No field of the object is stored in the column its `s` names (`s: ont:<Class>/$(Id)` with no field mapped to `Id`), so no insert, update or delete can name its records. Give the class a single identity column in the mapping's `s` (the one unique business column, with `ont:filter "eq"` on its field), or map `Id` to a field |
| `COMPILE_WRITE_MEMBER` | The object is a part of a composite entity and is read only. Read it, or tell the user the whole entity must be written |
| `COMPILE_WRITE_ONE_RECORD` | `insert` takes one object of field values, not a list. One record per operation |
| `COMPILE_WRITE_KEY_NULL` | The key's value is never `null` or `undefined`: take it as a required parameter (no `?`), and give an `insert` the key's value unless the key is Data Fabric's own `Id` |
| `COMPILE_WRITE_KEY_CHANGED` | Remove the identity field from `update({ ... })`: a write cannot change its key |
| `COMPILE_WRITE_NUMBER_NULL` | A number is never set to `null`: leave it out of the write |
| `COMPILE_WRITE_NATIVE_ID` | Data Fabric sets its own `Id`: remove it from the `insert` or `update` values. `update` and `delete` may still name a record by it |
| `COMPILE_SCHEMA_REFUSED` | The compiler cannot read the ontology's `.ofn`; the problem names the schema and, when it can, the line. Fix the schema in `WORKDIR` (see [owl-patterns-guide.md](owl-patterns-guide.md)), `artifacts check`, `files add`, then pack again |
| `COMPILE_MAPPING_REFUSED` | The compiler cannot read the ontology's mapping; the problem names the mapping. Fix it in `WORKDIR` (see [mapping-yarrrml-guide.md](mapping-yarrrml-guide.md)), `artifacts check`, `files add`, then pack again |
| `COMPILE_UNAWAITED_CALL` | `await` the query or write, or return it. A call stored in a name nothing reads (`const pending = q.run();`) is refused too: await it where it is stored, or return it |
| `COMPILE_BAD_REQUEST` | The compiler could not read what was sent: an operation name it does not accept (a letter, then up to 99 letters, digits, `_` or `-`), a name used twice, or a request that is not text. Rename the operation; if the name is fine, show the problem to the user, since the tool and the service disagree |
| `COMPILE_OUT_OF_MEMORY` | The compile used up its memory on this source. Make the source smaller and flatter: split it into operations, and drop long chains of nested expressions |
| `COMPILE_INTERNAL_ERROR` | The compiler itself failed on this operation, which is not a fault in the source. Run `operations update` once more; if it repeats, show the problem to the user and stop |
| any other `COMPILE_*` code | Read the problem's `reason`; it says what to change, and the code stays the same when the wording changes. If no change is clear from it, show the problem to the user and stop |

Deploy-stage rejections other than "Missing in the target folder" (`TypeIncompatible`, `EntityConflict`, an ontology rename onto a taken name) belong to `uipath-solution`.
