# Operations guide

An operation is a named query or update over the ontology's objects, written in TypeScript. The CLI checks it against `<name>.d.ts`, the declarations that `uip ont files add` generates from the schema (`{name}.ofn`) and keeps in the ontology's zip, and carries the source in the same zip as `operations/<name>.ts`, so `uip solution pack` and deploy ship it with the ontology. The ontology service compiles the source when the ontology is installed. The CLI checks and compiles with the same compiler, for the feedback `create` and `update` print and for the mock run, so a source that passes them is not refused at install for a compile reason. What ships is the TypeScript. `create` and `update` work offline: they need no login. The skill writes only the `.ts` source and `sample-records.json`; the CLI owns everything else.

Write operations only when the user asks for named queries or updates over the ontology. Never add them unprompted.

## Layout

```text
<SOLUTION_DIR>/.ontology-operations/<ontology>/
  <name>.ts                     the operation source (edit it)
  sample-records.json           rows per object for mock runs (edit it)
  .generated/<ontology>.d.ts    the zip's declarations, rewritten on every create and update; never edit
  tsconfig.json, package.json   for the editor; written once, then kept
```

`uip solution pack` leaves `.ontology-operations/` out of the package; only the sources travel, inside the ontology zip. `files add` and `files remove` keep the operations already attached. After a schema change, `files add` regenerates the declarations in the zip; run `operations update <name>` for each operation to recheck it. A zip with no schema fails `OntologyFilesMissing`. A zip with a schema but no `<name>.d.ts` fails `OntologyTypesMissing`: add the `.ofn` again with `files add`. The `operations` commands never generate or change the declarations in the zip, and a `.d.ts` is never attached by hand (`ArtifactGenerated`).

## What the types come from

The types come from the `.ofn` alone; the mapping plays no part. A field offers a method only where the schema says so: it filters, sorts, groups or totals only where its annotation says, and without `ont:writable` it is read only. Write what the requested operations use, and nothing more: every extra annotation widens what any consumer may do with the field. Exact forms are in [owl-patterns-guide.md](owl-patterns-guide.md#field-metadata-for-operations).

| The operation does | Write in `{name}.ofn` |
|---|---|
| Writes a record | `AnnotationAssertion(ont:key :Class.field "true")` on the one field that identifies a record, with `ont:filter` including `eq`. An object with no `ont:key` field, or with several, cannot be written |
| Filters on a field | `AnnotationAssertion(ont:filter :Class.field "eq,in")`: the operators it needs (`eq ne gt gte lt lte in nin contains startsWith endsWith isNull`) |
| Reads an object whose queries must always filter on a field | `AnnotationAssertion(ont:required :Class.field "true")`, with `ont:filter` including `eq`: every read then gives the field a value with `eq()` or `in()` |
| Sorts by a field | `AnnotationAssertion(ont:sort :Class.field "true")` |
| Groups by a field | `AnnotationAssertion(ont:group :Class.field "true")` |
| Totals a field | `AnnotationAssertion(ont:aggregate :Class.field "sum,min,max")`: the totals it needs (`count sum avg min max`) |
| Sets a field | `AnnotationAssertion(ont:writable :Class.field "update")`: `insert`, `update` or `insert,update` |
| Inserts a record | `SubClassOf(:Class DataMinCardinality(1 :Class.field))` on each required field: the insert sets it |
| Writes a constant to a field | the field's limits when the business has them: `DatatypeRestriction` (`maxLength`, `totalDigits`, `fractionDigits`, `minInclusive`, `maxInclusive`) or `DataOneOf` for a value list |

A key field that is not `ont:writable` with `insert` is set by the data source, so an insert need not give it and no write sets it. A write names its record by the key: `where(f.<key>.eq(value))`.

Methods follow the annotation words: `nin` is `notIn()`, `isNull` also allows `isNotNull()`, and `gte` with `lte` allow `between()`.

Rules:

- **Ask before marking a field writable.** Writable fields are a decision about the user's data. A field the user's own request sets (`closeOrder` sets the status) is already asked for; any other field needs a yes. Without a yes, leave it read only.
- **Ask which field identifies a record before adding `ont:key`.** The key is a statement about the user's data; never pick one to make a write fit.
- **Add nothing else unprompted.** A field no operation filters, sorts, groups or totals gets none of those annotations. Required, length and value-list axioms follow the user's data rules, or the writes the operations make.
- **Everything in the schema is a change to the schema.** After adding annotations or axioms: `uip ont artifacts check "<WORKDIR>/<name>.ofn"`, `uip ont files add <name> "<WORKDIR>/<name>.ofn" --local ...` (it reports `Replaced` and `Data.Generated`), validate again (`uip ont validate --local`), then `operations update`. A schema the reader refuses fails `OntologySchemaInvalid` with the line, column and field, and attaches nothing.
- **A refusal names its fix.** A type error says which method or field the schema does not grant. Add the annotation and update; do not work around it in the `.ts`.

## Commands

All take `--ontology <name>`, `--solution-folder "<SOLUTION_DIR>"` and `--output json`, and `--local` unless noted. No login is needed locally.

| Command | What it does |
|---|---|
| `uip ont operations create <name> [--kind read\|write] [--description "<text>"]` | Scaffolds `<name>.ts` (`read` by default) against the first object it fits, writes `.generated/`, checks and compiles every source, and puts the sources in the zip. A READ scaffold selects some fields and declares them as `outputs`; a WRITE scaffold updates one `ont:writable` field of an object with one `ont:key` field, with the parameters `key` and `value`. If no object fits, `create` fails `OperationTypesFailed` and names the annotations to add |
| `uip ont operations update <name>` | After an edit or a schema change: refreshes the declarations, rechecks, recompiles and replaces the zip's operations with the sources |
| `uip ont operations list` | The operations with kind and state (below). Takes `--limit` and `--offset`. `--folder-path` lists the deployed operations instead |
| `uip ont operations get <name>` | Declaration, source path, zip entry, state, problems and warnings. Remote: the deployed declaration |
| `uip ont operations run <name> --input '<json>'` | Compiles the source, then mock-runs it in memory over `sample-records.json`, printing each statement and the result. `--input` is the JSON object itself, at most 1 MiB |
| `uip ont operations delete <name> --yes` | Rebuilds the zip without the operation, then removes the source; without `--yes` it fails `ConfirmationRequired` |

States of `list --local`:

| State | Meaning |
|---|---|
| `current` | The zip holds this source, byte for byte |
| `stale` | The zip holds something else under this name (an older source, or a `.js` entry); `update` replaces it |
| `not-packaged` | The source has no entry in the zip |
| `invalid` | The source does not type-check or compile, or its name collides |
| `no-source` | The zip holds an entry the solution has no source for |
| `unchecked` | The types are unavailable (`OntologyFilesMissing`, `OntologyTypesMissing` or `OntologySchemaInvalid`, named by `list` and `get`) |
| `external` | A `.ttl` operation the CLI does not author; leave it alone |

A name is a letter, then up to 99 letters, digits, `-` or `_`, unique ignoring case. `create` and `update` rebuild the zip from all the sources and attach it only when every source checks and compiles: one problem attaches nothing. `delete` removes that one entry and works even when another source is broken. A `.js` entry in a zip is opaque: the CLI never writes one, so replace it by `update`.

## The loop

1. `uip ont operations create <name> --kind read|write` for each operation the user wants.
2. Edit `<SOLUTION_DIR>/.ontology-operations/<ontology>/<name>.ts` to do what was asked, and `sample-records.json` to hold rows that exercise it.
3. `uip ont operations update <name>`.
4. `uip ont operations run <name> --local --input '<json>'`. Check the statement's SQL and the result against what the user asked for.
5. On `OperationCheckFailed` or `OperationCompileFailed`, read `Data.problems` (`file`, `line`, `code`, `reason`), fix those lines, and go back to step 3.
6. `uip ont operations list` shows every operation `current`, except an `external` one; then pack.

## Anatomy

An operation file has no import and no export besides the default. `defineOperation` and the ontology's types are globals that the `.d.ts` provides. The scaffold for a READ:

```ts
export default defineOperation({
    kind: "READ",
    label: "listSuppliers",
    description: "Reads Supplier records.",
    parameters: {},
    outputs: {
        supplierId: "string",
        name: "string",
        taxId: "string?",
    },
    async handler(ctx) {
        const { Supplier } = ctx.objects;
        const f = Supplier.fields;

        return Supplier
            .select(f.supplierId, f.name, f.taxId)
            .limit(100)
            .run();
    },
});
```

- `kind` is `"READ"` (queries only) or `"WRITE"` (may also change records). Choose `WRITE` only when the operation changes data.
- `parameters` declare the inputs. Types are `string`, `number`, `integer`, `boolean`, `date` and `datetime`; a `?` suffix makes one optional. A field with allowed values (`DataOneOf`) is a `string` parameter whose description lists them. `ctx.params` is typed from them.
- `ctx.objects` holds one entry per object, named as in the schema; `Object.fields` holds its typed fields.
- The declarations say what each field allows. Read `.generated/<ontology>.d.ts` before guessing a method; a method the field lacks means its annotation is missing.

### Outputs

A READ declares `outputs`, the columns it answers. One entry per column, written as the type alone or as `{ type, description }`. A type is `string`, `number`, `integer`, `boolean`, `date` or `datetime`, then `[]` for a list and `?` for a value that may be empty. A READ may also say `returns: "ONE"` for a row or `returns: "MANY"` for a list of rows.

- `outputs: "passthrough"` and `outputs: {}` are refused: declare each column.
- A WRITE declares no `outputs`.
- A READ whose `outputs` and the fields its handler returns differ is attached all the same, with one warning per difference in `Data.warnings`: `OUTPUT_NOT_DECLARED` (the handler returns a field `outputs` does not name, which the platform drops), `OUTPUT_TYPE_MISMATCH` or `OUTPUT_NOT_RETURNED`. Fix each.

### What the sandbox runs

The handler runs in a script sandbox with the language's built-ins (`Array`, `Date`, `JSON`, `Map`, `Math`, `Promise`, `RegExp` and the like) and nothing of a browser or Node: no `console`, `setTimeout`, `fetch`, `URL`, `TextEncoder`, `structuredClone`, `crypto`, `Intl`, `Temporal` or `Atomics`. The type check reports most of these (`TS2584` for `console`, `TS2304` for the others); ignore `TS2584`'s advice to add `dom`. `ontology`, `globalThis`, `eval`, `Function` and `arguments` are refused as `COMPILE_GLOBAL_REFUSED`. Syntax that is more than types (an `enum`, a `namespace` with code, a parameter property), a decorator, `with` and a top-level `await` are `COMPILE_SYNTAX_REFUSED`; type-level programming is `COMPILE_TYPE_REFUSED`; a name starting `__` is `COMPILE_NAME_RESERVED`. Write plain types, plain objects and functions.

## Reading

A query is one SELECT built from steps, in any order: `where`, `select`, `orderBy`, `groupBy`, `having`, `join`, `leftJoin`, `limit`, `offset`, then `run()`.

- Await every query or return it: `return Supplier.select(...).run()`, or `await` it. A call whose answer is thrown away is refused, and so is one kept in a name that nothing reads, because the platform fails a run whose handler returns with a call still open.
- Conditions combine with `a.and(b)`, `a.or(b)` and `a.not()`. `where()` skips `undefined` conditions, which suits optional inputs.
- Field methods follow the field's annotations: the operators of `ont:filter`, `asc` and `desc` for `ont:sort`, `groupBy` for `ont:group`, and the totals of `ont:aggregate`.
- **A read with no `limit()` asks for 200 rows and fails when more match.** Write `limit(n)` for as many rows as the operation needs (a whole number from 1 to 2147483646), page with `offset(n)` (0 to 2147483646), or narrow the query with `where()`.
- A query that selects every field of the object, with no `where()`, needs a constant `limit(n)` with `n` from 1 to 999: the platform reads one row more than `limit()` asks for, and the query service refuses such a query above 1000 rows. A `limit()` of 1000 or more, one given as the operation runs, or none is refused (`COMPILE_CHAIN_REFUSED`). `select()` the fields the operation uses, or add a `where()`, to lift the bound.
- A field with `ont:required` needs an `eq()` or `in()` in `where()` on every read of its object.
- Group and count (a handler body; it needs `ont:group` and `ont:sort` on `status` and `ont:aggregate` with `count` on `orderNumber`):

```ts
const { SalesOrder } = ctx.objects;
const f = SalesOrder.fields;

return SalesOrder
    .groupBy(f.status)
    .select({ status: f.status, orders: f.orderNumber.count() })
    .orderBy(f.status.asc())
    .run();
```

- Join two objects on their matching fields, as in SQL (a query never follows a relationship on its own). A handler body over `Invoice` and `Supplier`:

```ts
const { Invoice, Supplier } = ctx.objects;
const i = Invoice.fields;
const s = Supplier.fields;

return Invoice
    .leftJoin(Supplier, s.supplierId.eq(i.supplierId))
    .select({ invoice: i.invoiceId, supplier: s.name })
    .limit(100)
    .run();
```

## Writing

Only a `WRITE` operation has `insert`, `update` and `delete`. Each is one statement on one object. A run answers `{ rowsAffected }`.

```ts
export default defineOperation({
    kind: "WRITE",
    label: "closeOrder",
    description: "Sets the status of one sales order, found by its order number.",
    parameters: {
        orderNumber: { type: "string", description: "The order's order number." },
        status: { type: "string", description: "The new status. One of Open, Shipped, Cancelled." },
    },
    async handler(ctx) {
        const { orderNumber, status } = ctx.params;
        const { SalesOrder } = ctx.objects;
        const f = SalesOrder.fields;

        const allowed = ["Open", "Shipped", "Cancelled"];
        if (!allowed.includes(status)) throw new Error(`status must be one of ${allowed.join(", ")}`);

        return SalesOrder
            .update({ status })
            .where(f.orderNumber.eq(orderNumber))
            .run();
    },
});
```

- **One write per run.** An operation makes at most one `insert`, `update` or `delete`, as the last data call, and not in a loop or a callback. Read first if the write needs it; a read after the write is refused. A second change is an operation of its own.
- **`update` and `delete` name the record by its key.** `where(f.<key>.eq(value))`, where `<key>` is the object's one `ont:key` field, and an `update` cannot change that field. Give the key as a required parameter.
- **`insert` writes one record,** field by field, and lists only the fields the operation sets, including every required field.
- **Only a field with `ont:writable` is written,** and only by the write it lists (`insert`, `update`). A write cannot set a number field to `null`: leave it out.
- **An object with no `ont:key` field, or with several, cannot be written:** `insert`, `update` and `delete` are all refused, as a type error whose reason says why. Tell the user and ask which field identifies a record.
- **Await the write or return it,** as for a query.
- The compile checks constants against the field's `maxLength`, value list (`DataOneOf`), range and digits. A value from a parameter is not checked there, so the handler checks it, as `closeOrder` checks the status.

## What the platform refuses

The type check runs first, and a source with type errors reports only those, as `OperationCheckFailed` with `TSnnnn` codes: a field or object the ontology lacks (`TS2551`, `TS2552`, with a "Did you mean" suggestion), a method the field's annotations do not grant, a write in a READ, `toSql()` (`TS2339`), a write to an object with no key or several keys. A source that type-checks is then held to what the compiler can tell from the file alone (an import or another export, a declaration or `outputs` off the grammar, a parameter or file name the platform does not accept, syntax or a global the sandbox lacks, a reserved name, the nesting depth), refused as `OperationCheckFailed` with a `COMPILE_*` code. What needs the ontology, the queries and the writes, and the size of the compiled module, is refused by the compile as `OperationCompileFailed`. Both exit 3 and attach nothing. The ontology service refuses the same sources with the same codes at install. The fix for each code is in [errors-guide.md](errors-guide.md#compile-codes).

## Mock run

`run --local` compiles the source, then runs it in memory against `.ontology-operations/<ontology>/sample-records.json`: an object of arrays, rows by object name. Edit it to hold rows that exercise the filters (a choice field holds its value name, such as `"Open"`). The run needs no login and stores nothing. It prints `Statements` (the SQL, its parameters, rows read or `rowsAffected`) and `Result`, and `Data.Changed`, the number of records a write changed (0 for a read, a failed run, or an operation that writes nothing). A write is planned while the handler runs and applied to the sample records only after the handler returns without error, so a handler that throws after its write changes nothing. It fails `OperationRunFailed` on what only running shows: a read with no `limit()` over more than 200 sample rows, a call the handler leaves un-awaited, or a value outside its field's rules. The message says how to fix it. It proves the operation's logic and the SQL it produces, not the tenant's data.

## After deploy

Pass the deployment folder as exactly one of `--folder-path "<FOLDER_PATH>"` or `--folder-key <guid>`, never with `--local`. `list` and `get <name>` with `--ontology <Name>` and that flag read a deployed ontology's operations (logged in, read only). `run` with the same flags invokes the deployed operation as the logged-in user and prints the service's answer. A WRITE changes real records and needs `--yes` and answers `{ rowsAffected, traceId }`; a READ answers `{ columns, rows, rowCount, traceId }` and needs no `--yes`. Run one only when the user asks and confirms the input. A deployed ontology's operations change only by changing the solution locally and upgrading through `uipath-solution`.

## Do not

- Write or edit `operations/<name>.ts` inside the zip, the zip itself, `<name>.d.ts` or `.generated/`; edit the source under `.ontology-operations/` and run `update`.
- Write an `import`, an `export` besides the default, or any helper file.
- Use a `WRITE` operation for a query, or a write that names its record by anything but the `ont:key` field.
- Add operations the user did not ask for.
