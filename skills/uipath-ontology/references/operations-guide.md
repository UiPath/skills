# Operations guide

An operation is a named, typed query or update over the ontology's classes, written in TypeScript. The CLI checks it against types generated from the ontology's schema (`{name}.ofn`) and mapping only, so `operations create` and `update` work offline, and carries the `.ts` source in the ontology's zip as `operations/<name>.ts`, so `uip solution pack` and deploy ship it with the ontology. The ontology service compiles every source when the solution is deployed or the package installed, and refuses what the compile refuses. The CLI compiles locally only to give feedback and to run a mock run; it never ships compiled output. Every query and write runs on the platform as one SQL statement through the ontology service. The skill writes only the `.ts` source; the CLI owns everything else.

Write operations only when the user asks for named queries or updates over the ontology. Never add them unprompted.

## Layout

```text
<SOLUTION_DIR>/.ontology-operations/<ontology>/
  <name>.ts              the operation source (the only file you edit, with sample-records.json)
  sample-records.json    rows per class for mock runs
  tsconfig.json          so an editor sees the same types as the check
  .generated/            generated types and metadata; never edit
```

`uip solution pack` leaves `.ontology-operations/` out of the package; only the sources travel, inside the ontology zip. `uip ont files add` and `remove` keep the operations already attached, but the types come from the schema and mapping, so after changing either run `operations update <name>` for each operation.

## What each operation needs from the schema and mapping

The types come from `{name}.ofn` and the mapping alone. A field offers a method only where the schema says so: it filters, sorts, groups or totals only where its annotation says, and without `ont:writable` it is read only. Write what the requested operations use and what the user asked for, nothing more: every extra annotation widens what any consumer may do with the field. Exact forms are in [owl-patterns-guide.md](owl-patterns-guide.md#field-metadata-for-operations).

| The operation does | Write in `{name}.ofn` |
|---|---|
| Filters on a field | `AnnotationAssertion(ont:filter :Class.field "eq,in")`: the operators it needs (`eq ne gt gte lt lte in nin contains startsWith endsWith isNull`) |
| Sorts by a field | `AnnotationAssertion(ont:sort :Class.field "true")` |
| Groups by a field | `AnnotationAssertion(ont:group :Class.field "true")` |
| Totals a field | `AnnotationAssertion(ont:aggregate :Class.field "sum,min,max")`: the totals it needs (`count sum avg min max`) |
| Sets a field | `AnnotationAssertion(ont:writable :Class.field "update")`: `insert`, `update` or `insert,update` |
| Inserts a record | every required field is written in the insert; mark it `SubClassOf(:Class DataMinCardinality(1 :Class.field))` |
| Writes a constant to a field | the field's limits when the business has them: `DatatypeRestriction` (`maxLength`, `totalDigits`, `fractionDigits`, `minInclusive`, `maxInclusive`) or `DataOneOf` for a value list |

And in `{name}-mapping.yarrrml.yml`:

| The operation does | Write in the mapping |
|---|---|
| Inserts, updates or deletes a record of a class | one identity field that names the record: put the one business column that identifies it in `s` (`s: ont:SalesOrder/$(orderNumber)`, unique per row) and give that field `ont:filter "eq"` in the schema; or map `Id` to a field. `update` and `delete` find their record by that field alone, and an `insert` states it too unless it is Data Fabric's own `Id`. Reads need neither, and `s: ont:<Class>/$(Id)` with no field mapped to `Id` is valid for reads only |
| Writes to a class the user wants limited | `operations: [select, ...]` on its source: only the listed operations may be compiled. Write it when the user says an object is read only (`[select]`) or cannot be deleted |

An object identified by several columns (`s: ont:Enrollment/$(schoolId)/$(year)`) cannot be written at all, `insert` included (`COMPILE_WRITE_COMPOSITE_KEY`), and an object that is only a part of a composite entity is read only. If the user wants a write to such an object, say so and stop; do not change the identity to make it fit. An object whose `s` column no field is stored in (`s: ont:<Class>/$(Id)` with no field mapped to `Id`) cannot be written either (`COMPILE_WRITE_NO_KEY`); give it a single identity column in `s`, as the table above says. Both are still read.

Methods follow the annotation words: `nin` is `notIn()`, `isNull` also allows `isNotNull()`, and `gte` with `lte` allow `between()` in a query.

A field with allowed values (`DataOneOf`), such as a choice-set field, takes a `string` parameter in `update`, `insert`, `eq` and `in`. A constant outside the list, or over a length, is refused when the operation compiles, and the mock run refuses a bad value with `CHECK constraint failed: <field>`. On the platform nothing refuses a bad value that comes from a parameter: the SDK binds parameter values unchecked and the ontology service does not read `DataOneOf` or `DatatypeRestriction` limits yet (it reads a range as text). So when a write takes a value from a parameter for a field with allowed values, the handler checks it against the list before writing.

Rules:

- **Ask before marking a field writable.** Writable fields are a decision about the user's data. A field the user's own request sets (`closeOrder` sets the status) is already asked for; any other field needs a yes. Without a yes, leave it read only.
- **Add nothing else unprompted.** A field no operation filters, sorts, groups or totals gets none of those annotations. Required, length and value-list axioms follow the user's data rules, or the writes the operations make.
- **Everything in the schema is a change to the schema.** After adding annotations or axioms: `uip ont artifacts check "<WORKDIR>/<name>.ofn"`, `uip ont files add <name> "<WORKDIR>/<name>.ofn" --local ...` (it reports `Replaced`), validate again (`uip ont validate --local`), then retry or `operations update`. The same for a mapping change.
- **A refusal names its fix.** `OperationCheckFailed` or `OperationCompileFailed` reports the construct and the annotation, axiom or mapping line that is missing (see [errors-guide.md](errors-guide.md)). Add that and update; do not work around it in the `.ts`.

## Commands

All take `--ontology <name> --local --solution-folder "<SOLUTION_DIR>" --output json`. No login is needed.

| Command | What it does |
|---|---|
| `uip ont operations create <name> [--kind read\|write] [--description "<text>"]` | Scaffolds `<name>.ts` (`read` by default; it has no import, and a READ declares its `outputs`) against the first usable class, checks and compiles every source for feedback, attaches the `.ts` sources to the zip. A write scaffold has the parameters `key` and `value` and updates one `ont:writable` field of an object that has one identity field; if no object fits, `create` fails `OperationTypesFailed` and names the annotation to add |
| `uip ont operations update <name>` | After an edit or an artifact change: regenerates the types, rechecks, recompiles and replaces the zip's operations |
| `uip ont operations list` | The operations with kind and state: `current` (the zip's `.ts` entry matches the source and the source checks), `stale` (the entry differs from the source, or is a `.js` entry), `not-packaged` (checked, but not in the zip yet), `invalid`, `no-source`, `unchecked`, `external` (a `.ttl` operation in the zip that the CLI does not author; leave it alone). Takes `--limit` and `--offset` |
| `uip ont operations get <name>` | Declaration, parameters, source path, packaged entry, state and problems |
| `uip ont operations run <name> --input '<json>'` | A mock run in memory over `sample-records.json`; prints each statement and the result |
| `uip ont operations delete <name> --yes` | Rebuilds the zip without the operation, then removes the source (an operation that has only a zip entry is removed too); without `--yes` it fails `ConfirmationRequired` |

A name is a letter, then up to 99 letters, digits, `-` or `_`, unique ignoring case. A source is at most 512 KiB. A `.js` entry in a zip is opaque: the CLI never writes or edits one, so an operation that has one stays `stale` until `update` replaces it with the `.ts`. `create`, `update` and `delete` rebuild the zip from all the sources and attach it only when every source checks and compiles: one problem attaches nothing.

## The loop

1. `uip ont operations create <name> --kind read|write` for each operation the user wants.
2. Edit `<SOLUTION_DIR>/.ontology-operations/<ontology>/<name>.ts` to do what was asked.
3. `uip ont operations update <name>`.
4. `uip ont operations run <name> --local --input '<json>'`. Check the statement's SQL and the result against what the user asked for.
5. On `OperationCheckFailed` (a TypeScript error, `TSnnnn`) or `OperationCompileFailed` (a `COMPILE_*` code), read `Data.problems` (`file`, `line`, `reason`, and `code` for a compile refusal), fix those lines, and go back to step 3.
6. `uip ont operations list` shows every operation `current`, except an `external` one, which is left as it is; then pack.

## Anatomy

An operation file has no import and no export besides the default. `defineOperation` and the ontology's types are globals, declared by `.generated/<Ontology>.d.ts`. An `import` (including `import type`) or any other `export` is refused (`COMPILE_IMPORT_REFUSED`).

The scaffold for a READ, filled in:

```ts
export default defineOperation({
    kind: "READ",
    label: "ordersByStatus",
    description: "Lists sales orders, optionally only those with one status.",
    parameters: {
        status: { type: "string?", description: "Keep only orders with this status value." },
    },
    outputs: {
        orderNumber: "string",
        status: { type: "string", description: "The order's status value." },
    },
    async handler(ctx) {
        const { status } = ctx.params;
        const { SalesOrder } = ctx.objects;
        const f = SalesOrder.fields;

        return await SalesOrder
            .where(status === undefined ? undefined : f.status.eq(status))
            .select(f.orderNumber, f.status)
            .limit(100)
            .run();
    },
});
```

- `kind` is `"READ"` (queries only) or `"WRITE"` (may also change records). Choose `WRITE` only when the operation changes data.
- `parameters` declare the inputs. Types are `string`, `number`, `integer`, `boolean`, `date` and `datetime`; a `?` suffix makes one optional. A choice-set field is text: its value name, as the mapping carries it (`'Open'`), never a number; list the names in `DataOneOf` on the field. `ctx.params` is typed from them, and the runtime refuses a missing or mistyped input with `ONTOLOGY.OPERATIONS.INPUT.INVALID`. A parameter name is a letter, then up to 99 letters, digits or `_`, and not a name such as `constructor` (`COMPILE_PARAMETER_REFUSED`).
- `ctx.objects` holds one entry per class, named as in the schema; `Class.fields` holds its typed fields.
- The generated `.generated/<Ontology>.d.ts` comments say what each field allows (the operators, sorting, grouping, totals and write limits its annotations grant). Read it before guessing a method; a method the field lacks means its annotation is missing.

### Outputs

A READ declares `outputs`, the columns it answers, so whoever runs the operation knows what comes back. One entry per column, written as the type alone or as `{ type, description }`. A type is `string`, `number`, `integer`, `boolean`, `date` or `datetime`, then `[]` when the column holds a list and `?` when it may be empty. Name each column as the handler returns it.

- A column name is a letter, then up to 99 letters, digits or `_`, and no two names differ only by case.
- `outputs: "passthrough"` returns whatever the handler returns, unchecked. Use it only when the columns are not known in advance.
- `outputs: {}` is refused: declare a column, or write `"passthrough"`.
- A WRITE declares no `outputs`; it answers `{ rowsAffected }` (`COMPILE_OUTPUTS_REFUSED` otherwise).
- Only the declared columns of the result are kept.

### What the sandbox runs

The handler runs in a script sandbox, so write plain TypeScript that only strips types.

- Available: plain JavaScript values (`Array`, `Object`, `Map`, `Set`, `RegExp`, `Number`, `String`, `Promise`...), `Math`, `JSON`, `Date`, `ctx.params` and `ctx.objects`.
- Not there: `console`, timers (`setTimeout`), network (`fetch`), `URL`, `Intl`, `TextEncoder`, `structuredClone`, `process`, `require` and every import. Using one is `COMPILE_GLOBAL_REFUSED`; so are `globalThis`, `eval`, `Function`, `arguments` and `ontology`, which step around the query rules. Build the value with what is there, and reach data only through `ctx.objects`.
- Syntax: no `enum`, no `namespace` with values, no class parameter property (each refused as `COMPILE_SYNTAX_REFUSED`, with `TS1294` in its reason), no decorator, no `with`, and no `await` outside the handler. A name you declare does not start with `__` (`COMPILE_NAME_RESERVED`).
- Types: write plain annotations or none, since the ontology's declarations supply the types. Conditional, mapped, `infer`, template literal and intersection types, generic type aliases and `declare` are refused (`COMPILE_TYPE_REFUSED`).
- Size: a source stays under 512 KiB and about 200 levels of nesting (`COMPILE_TOO_LARGE`, `COMPILE_TOO_DEEP`).

## Reading

A query is one SELECT built from steps, in any order: `where`, `select`, `orderBy`, `groupBy`, `having`, `join`, `leftJoin`, `limit`, `offset`, then `run()` (all rows), `first()` or `one()`.

- Await every query or return it: `return await q.run()`, or `const rows = await q.run()`. A call whose answer is dropped is refused (`COMPILE_UNAWAITED_CALL`), and so is a call stored in a name that nothing reads (`const pending = q.run();` with `pending` never awaited or returned).
- Conditions combine with `a.and(b)`, `a.or(b)` and `a.not()`. `where()` skips `undefined` conditions, which suits optional inputs.
- Field methods follow the field's annotations: the operators of `ont:filter` (`eq`, `ne`, `gt`, `gte`, `lt`, `lte`, `in`, `notIn`, `isNull`, `contains`, `startsWith`, `endsWith`), `asc` and `desc` for `ont:sort`, `groupBy` for `ont:group`, and the totals of `ont:aggregate` (`count`, `sum`, `avg`, `min`, `max`).
- **A page is 50 rows.** A query with no `limit()` reads one page of 50 rows, and the run fails when more rows match. Say how many rows the operation needs with `limit(n)` (a whole number from 1 to 2147483646), page with `offset(n)` (a whole number from 0 to 2147483646) after an `orderBy()`, or narrow the query with `where()`. `first()` reads one row, and `one()` reads two to check there is exactly one.
- A query with no `select()` returns every field, and with no `where()` it needs a constant `limit(n)` of at most 999 (`COMPILE_CHAIN_REFUSED`). The query service refuses an all-columns select with no `where()` above 1000 rows, and the run asks for one row more than `limit(n)` to know whether more remain. A `limit` of 1000 or more, or one that comes from a parameter, is refused for such a query. `select()` the fields the operation uses or add a `where()` to lift the bound.
- A field the generated comment marks `required in every query` needs an `eq()` in `where()` on every query that touches its class.
- A contained object (a mapping source with `subObject`, reached through a link declared `ont:contains`) is read for its parent: filter the parent key with `eq` or `in`, or come through the parent's link. A read that does neither is refused, with the parent key to add. That parent key field needs `ont:filter` with `eq` or `in`.
- Group and count (a handler body over the orders example; it needs `ont:group` and `ont:sort` on `status` and `ont:aggregate` with `count` on `orderNumber`):

```ts
const { SalesOrder } = ctx.objects;
const f = SalesOrder.fields;

return await SalesOrder
    .groupBy(f.status)
    .select({ status: f.status, orders: f.orderNumber.count() })
    .orderBy(f.status.asc())
    .run();
```

- Join two classes on their matching fields, as in SQL (a query never follows a relationship on its own). A handler body over a schema with `Invoice` and `Supplier` classes:

```ts
const { Invoice, Supplier } = ctx.objects;
const i = Invoice.fields;
const s = Supplier.fields;

return await Invoice
    .leftJoin(Supplier, s.supplierId.eq(i.supplierId))
    .select({ invoice: i.invoiceId, supplier: s.name })
    .limit(100)
    .run();
```

## Writing

Only a `WRITE` operation has `insert`, `update` and `delete`. Each is one statement on one class, and `run()` returns `{ rowsAffected }`.

```ts
export default defineOperation({
    kind: "WRITE",
    label: "closeOrder",
    description: "Sets the status of one sales order, found by its order number.",
    parameters: {
        orderNumber: { type: "string", description: "The order's order number." },
        status: { type: "string", description: "The new status value." },
    },
    async handler(ctx) {
        const { orderNumber, status } = ctx.params;
        const { SalesOrder } = ctx.objects;
        const f = SalesOrder.fields;

        const allowed = ["Open", "Shipped", "Cancelled"];
        if (!allowed.includes(status)) throw new Error(`status must be one of ${allowed.join(", ")}`);

        return await SalesOrder
            .update({ status })
            .where(f.orderNumber.eq(orderNumber))
            .run();
    },
});
```

- **One write per run.** An operation makes at most one `insert`, `update` or `delete`, and it is the last data call. Read first if the write needs it; no query after the write, and no write in a loop or a callback. A second change is an operation of its own.
- **`update` and `delete` name the record by its key.** `where(f.<key>.eq(value))`, where `<key>` is the object's one identity field (the column in the mapping's `s`, or the field mapped to `Id`) and nothing else: no other field, no `in`, no second condition, no `and`. The field needs `ont:filter` with `eq`. Give the key as a required parameter: a null or missing key names no record and fails the run.
- **`insert` writes one record.** It takes one object of field values and lists only the fields the operation sets. It sets every required field, and the key too unless the key is Data Fabric's own `Id`. An object with a composite key, or with no field in its key column, takes no `insert`, `update` or `delete` (`COMPILE_WRITE_COMPOSITE_KEY`, `COMPILE_WRITE_NO_KEY`).
- **Only a field with `ont:writable` is written**, and only by the operation it lists (`insert`, `update`). `update` never sets the key (`COMPILE_WRITE_KEY_CHANGED`). A native `Id` is never set by `insert` or `update`, though `update` and `delete` may name a record by it (`COMPILE_WRITE_NATIVE_ID`). A number is never set to `null` (`COMPILE_WRITE_NUMBER_NULL`): leave it out of the write.
- **Await the write or return it**, as for a query (`COMPILE_UNAWAITED_CALL`).
- A write that breaks the ontology's rules is `COMPILE_WRITE_REFUSED`: the mapping's `operations` leaves it out, a field is unknown or not `ont:writable`, an `insert` misses a required field, or a constant breaks the field's `maxLength`, value list (`DataOneOf`), minimum and maximum, or digits. A problem of the query's shape is `COMPILE_CHAIN_REFUSED`. Compile checks constants only. A value from a parameter is not checked there: check it in the handler, as `closeOrder` checks the status against the list the field's `DataOneOf` holds.

## What the platform refuses

`create` and `update` stop with `OperationCompileFailed`, with the file, line and a `COMPILE_*` code, when an operation uses a construct the platform cannot run. The ontology service refuses the same constructs, with the same codes, when the solution is deployed or the package installed, and the install error names the operation and line. The fix for each code is in [errors-guide.md](errors-guide.md#compile-codes).

- a file that is not `export default defineOperation({ ... })` with `label`, `kind`, `description` and `parameters` written out in place: no variables, spreads or computed values (`COMPILE_OPERATION_REFUSED`); a parameter whose name or type the platform cannot run (`COMPILE_PARAMETER_REFUSED`); an operation name that is not allowed (`COMPILE_NAME_REFUSED`);
- an `import` of any kind, or an `export` besides the default one (`COMPILE_IMPORT_REFUSED`), so no npm packages and no helper files;
- `outputs` that are empty, or declared on a WRITE (`COMPILE_OUTPUTS_REFUSED`);
- using `ctx` as a whole (passing it on or spreading it); read `ctx.params` and `ctx.objects` by name;
- a query or write whose answer is dropped, or stored in a name nothing reads (`COMPILE_UNAWAITED_CALL`);
- an `update` or `delete` that does not name its record by the object's one identity field, or that uses `allRecords()` (`COMPILE_WRITE_NOT_BY_KEY`, `COMPILE_WRITE_KEY_NULL`, `COMPILE_WRITE_KEY_CHANGED`);
- any write, `insert` included, to an object identified by several columns or by a column no field is stored in (`COMPILE_WRITE_COMPOSITE_KEY`, `COMPILE_WRITE_NO_KEY`);
- a second write, a query after the write, or a write in a loop (`COMPILE_SECOND_WRITE`, `COMPILE_READ_AFTER_WRITE`, `COMPILE_WRITE_IN_LOOP`);
- an `insert` of several records, a write to a part of a composite entity, a write that sets a native `Id`, or a number set to `null` (`COMPILE_WRITE_ONE_RECORD`, `COMPILE_WRITE_MEMBER`, `COMPILE_WRITE_NATIVE_ID`, `COMPILE_WRITE_NUMBER_NULL`);
- a write that the mapping's `operations` excludes, a field the object lacks or that is not `ont:writable`, an `insert` without every required field, or a constant outside the field's `maxLength`, `DataOneOf` values, range or digits (`COMPILE_WRITE_REFUSED`);
- a read of a contained object that neither filters its parent key (`=` or `IN`) nor comes through the parent's link, a select of every column with no `where()` and no constant `limit(n)` of at most 999, a filter, sort, group or total the field does not allow, a read the mapping's `operations` leaves out, a join with no condition, a query read as a table with `as()`, a sort by a computed value the query does not return, or a `limit` or `offset` outside its range (`COMPILE_CHAIN_REFUSED`);
- a global the sandbox lacks, or `globalThis`, `eval`, `Function` (`COMPILE_GLOBAL_REFUSED`); a name starting `__` (`COMPILE_NAME_RESERVED`);
- syntax that writes code instead of only types, a decorator, `with` or a top-level `await` (`COMPILE_SYNTAX_REFUSED`); type-level programming (`COMPILE_TYPE_REFUSED`);
- a source that is too large or too deeply nested (`COMPILE_TOO_LARGE`, `COMPILE_TOO_DEEP`);
- source that does not parse (`COMPILE_SYNTAX_ERROR`).

At install, the service can also refuse the ontology's `.ofn` or mapping (`COMPILE_SCHEMA_REFUSED`, `COMPILE_MAPPING_REFUSED`). Any other `COMPILE_*` code is explained by its `reason`.

The editor's type check runs first. A type error, such as a field the class does not have, a method its annotations do not grant, or a write in a READ, stops with `OperationCheckFailed` and a `TSnnnn` reason. Both are `ValidationError` (exit 3) and attach nothing.

## Mock run

`run --local` runs the operation in memory against `.ontology-operations/<ontology>/sample-records.json`: rows by class name, written once with one row per class. Edit it to hold rows that exercise the filters (a choice field holds its value name, e.g. `"Open"`). The run needs no login, writes nothing, and prints `Statements` (the SQL, its parameters, rows read or `RowsAffected`) and `Result`. It proves the operation's logic and the SQL it produces, not the tenant's data. Row keys in the output are capitalised by the envelope (`OrderNumber`). A mock read with no `limit()` over more than 50 sample rows fails `OperationRunFailed`, as on the platform: write the `limit(n)` or keep the samples under 50.

## After deploy

`uip ont operations list` and `get <name>` with `--ontology <Name> --folder-path "<FOLDER_PATH>"` read a deployed ontology's operations (logged in, read-only). `run` with the same flags invokes the deployed operation as the logged-in user: a `WRITE` changes real records and needs `--yes`, so run one only when the user asks and confirms the input. A deployed ontology's operations change only by changing the solution locally and upgrading through `uipath-solution`.

## Do not

- Write or edit `operations/<name>.ts` inside the zip, the zip itself, or `.generated/`; edit the source under `.ontology-operations/` and run `update`.
- Write an `import`, an `export` besides the default, or any helper file.
- Use a `WRITE` operation for a query, or a write that names its record by anything but the one identity field.
- Add operations the user did not ask for.
