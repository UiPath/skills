# Operations guide

An operation is a named query or update over the ontology's objects, written as one TypeScript function. Its kind (`READ` or `WRITE`), label and description are registered in the ontology's `ontology.json` by `uip ont operations create` and changed by `uip ont operations update`; the file holds only the function. The source lives in the solution at `<SOLUTION_DIR>/ontology/<ontology>/operations/<name>.ts`. Its types are the zip's `<ontology>.d.ts`, which `uip ont files add` generates from the schema and `create` copies beside the operations for the editor. `uip ont files add` carries the edited source in the zip as `operations/<name>.ts`, so `uip solution pack` and deploy ship it with the ontology, and the ontology service compiles it at install with the registered kind. Only the mock run compiles locally, with the compiler the service uses. Every command here works offline and needs no login. The skill writes only the `.ts` sources and the mock records; the CLI owns everything else.

Write operations only when the user asks for named queries or updates over the ontology. Never add them unprompted.

## Layout

```text
<SOLUTION_DIR>/ontology/<ontology>/
  operations/<name>.ts          the operation sources (edit them)
  <ontology>.d.ts               the zip's declarations, copied by create; never edit
  tsconfig.json, package.json   for the editor; written once by create, then kept
  sample-records.json           rows per object for mock runs (made by mock-records; edit it)
  mock/<Object>.csv             optional: rows per object to import (edit them)
```

`uip solution pack` takes only projects, `resources/` and `userProfile/`, so `ontology/` never ships; only the sources added to the zip travel. The ontology needs its schema in the zip before the first operation: `create` fails `OntologyFilesMissing` until `files add` has attached the `.ofn`. A zip with a schema but no `<name>.d.ts` fails `OntologyTypesMissing`: add the `.ofn` again with `files add`. After a schema change, `files add` regenerates the declarations in the zip and rewrites the copy beside the operations; then mock-run each operation again. A `.d.ts` is never attached by hand (`ArtifactGenerated`), and `ontology.json` is never edited by hand.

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
- **Everything in the schema is a change to the schema.** After adding annotations or axioms: `uip ont artifacts check "<WORKDIR>/<name>.ofn"`, `uip ont files add <name> "<WORKDIR>/<name>.ofn" --local ...` (it reports `Replaced` and `Data.Generated`), validate again (`uip ont validate --local`), then mock-run the operations again. A schema the reader refuses fails `OntologySchemaInvalid` with the line, column and field, and attaches nothing.
- **A refusal names its fix.** A type error says which method or field the schema does not grant. Add the annotation and add the schema again; do not work around it in the `.ts`.

## Commands

All take `--ontology <name>` (the `mock-records` commands take the ontology as their argument), `--solution-folder "<SOLUTION_DIR>"`, `--output json` and `--local`. A command that acts only on the solution fails `LocalFlagRequired` without `--local`. No login is needed.

| Command | What it does |
|---|---|
| `uip ont operations create <name> --local --kind READ\|WRITE [--label '<LABEL>'] [--description '<DESCRIPTION>']` | Registers the operation in the zip's `ontology.json` with its kind, label and description, and writes its starting file `ontology/<ontology>/operations/<name>.ts` into the solution and the zip. Copies `<ontology>.d.ts` beside the operations and writes `tsconfig.json` and `package.json` when absent. `--kind` is required. A file already there is registered as it is |
| `uip ont operations update <name> --local [--kind READ\|WRITE] [--label '<LABEL>'] [--description '<DESCRIPTION>']` | Changes the registered kind, label or description; an empty value removes a label or description. The file is left alone |
| `uip ont files add <name> "<SOLUTION_DIR>/ontology/<name>/operations/<op>.ts" ... --local` | Replaces each registered operation's source in the zip with the file, keeping its kind, label and description. A file with no entry fails `OperationNotRegistered`; one outside `ontology/<name>/operations/` fails `OperationSourceOutside`; one refusal attaches nothing |
| `uip ont operations list --local` | The operations with kind, state (below), label and description. Takes `--limit` and `--offset`. `--folder-path` lists the deployed operations instead |
| `uip ont operations get <name> --local` | Kind, state, label, description, source path and zip entry. Remote: the deployed declaration |
| `uip ont operations run <name> --local --input '<json>'` | Type-checks and compiles the source with its registered kind, then mock-runs it over `sample-records.json`, printing each statement and the result, and saves what a write changed to that file. The first run installs the operations compiler into `~/.uipath`; later runs reuse it. `--input` is the JSON object itself, at most 1 MiB |
| `uip ont operations delete <name> --local --yes` | Rebuilds the zip without the operation, then removes the source; without `--yes` it fails `ConfirmationRequired` |
| `uip ont files remove <name> operations/<op>.ts --local` | Removes the operation from the zip and keeps its source |
| `uip ont mock-records generate <name> --local [--count <n>] [--object <Object>] [--dir <folder> [--empty]] [--yes]` | Makes rows for every object, keys lined up across objects, into `sample-records.json`; with `--dir`, writes one `<Object>.csv` per object instead, and with `--empty` the header row only |
| `uip ont mock-records import <name> --local (--file <Object>.csv\|--dir <folder>) [--yes]` | Loads rows from CSV files, one object per file. With `--dir` the folder needs a CSV for every object, or it fails `MockRecordsCsvMissing` |
| `uip ont mock-records list <name> --local [--object <Object>]` | Row counts per object, or one object's rows |

States of `list --local`:

| State | Meaning |
|---|---|
| `current` | The zip holds this source, byte for byte |
| `stale` | The zip holds something else under this name (the starting file or an older source, or a `.js` entry); `files add` of the source replaces it |
| `unregistered` | A file with no entry in `ontology.json`; `create` registers it as it is |
| `invalid` | Its name collides with another source or a `.ttl` entry |
| `no-source` | The zip holds an entry the solution has no source for |
| `external` | A `.ttl` operation the CLI does not author; leave it alone |

A name is a letter, then up to 99 letters, digits, `-` or `_`, unique ignoring case. `delete` removes that one entry and works even when another source is broken. A `.js` entry in a zip is opaque: the CLI never writes one. To replace it, `files remove` it (the source stays), then `create` the operation.

## The loop

1. The schema is in the zip (`files add` of the `.ofn` and the mapping has run).
2. `uip ont operations create <name> --kind READ|WRITE [--label '<LABEL>'] [--description '<DESCRIPTION>'] --local` for each operation the user wants. Pick `WRITE` only when the operation changes data; the label and description are what the user calls it and what it does.
3. Edit `<SOLUTION_DIR>/ontology/<ontology>/operations/<name>.ts` to do what was asked.
4. Make the rows the operation runs over, as [mock-data-guide.md](mock-data-guide.md) says: `uip ont mock-records generate <ontology> --local` when its even spread is enough, otherwise linked rows written as `mock/<Object>.csv` files and loaded with `mock-records import <ontology> --local --dir ... --yes`.
5. `uip ont operations run <name> --local --input '<json>'`. On `OperationCheckFailed` or `OperationCompileFailed`, read `Data.problems` (`file`, `line`, `code`, `reason`), fix those lines and run again. Check the statement's SQL and the result against what the user asked for.
6. `uip ont files add <ontology> "<SOLUTION_DIR>/ontology/<ontology>/operations/<name>.ts" ... --local` with every operation.
7. `uip ont operations list --local` shows every operation `current`, except an `external` one; then pack.

## Anatomy

An operation file has no import and no export besides the default function, always named `defineOperation`. `Context` and the value types `Integer`, `Decimal`, `LocalDate` and `Timestamp` are globals of the operations API. `create` writes `export default async function defineOperation(ctx: Context): Promise<{}[]> { return []; }` for a READ and `…: Promise<void> {}` for a WRITE. A READ, once written:

```ts
/**
 * @param status Only orders with this status. One of Open, Shipped, Cancelled.
 */
export default async function defineOperation(
  ctx: Context,
  status?: string,
): Promise<{ orderNumber: string | null; status: string | null }[]> {
  const { SalesOrder } = ctx.objects;
  const f = SalesOrder.fields;

  return SalesOrder
    .where(status === undefined ? undefined : f.status.eq(status))
    .select(f.orderNumber, f.status)
    .limit(100)
    .run();
}
```

- **Inputs** are the operation's parameters after `ctx`. A type is `string`, `number`, `boolean`, `Integer`, `Decimal`, `LocalDate` or `Timestamp`, or `T[]` for a list. An optional input is written `name?: T` and comes last. A field with allowed values (`DataOneOf`) is a `string` input whose `@param` line lists them.
- **Descriptions** of inputs are `@param` lines in the comment above the function, and of columns a `/** … */` on the row's property. The operation's own description is the registered one (`create` or `update`), not the comment.
- **The return type is the output:** `Promise<{ … }[]>` for a READ that answers rows, `Promise<{ … }>` for a READ that answers exactly one row (none is a 404, more than one a 422), and `Promise<void>` for a WRITE. A column takes the input types; a column that may be empty is written `name: T | null` (`name?:` is refused). A selected field may be empty unless the schema makes it required (`DataMinCardinality`), so its column is `T | null`; the type check says so when it is missing. `Promise<{ … } | undefined>` is refused: return `run()` (an empty list when nothing matches), or `one()` with a one-row type.
- **The return type must fit the registered kind.** A READ registered as `WRITE`, or the reverse, fails `COMPILE_OUTPUTS_REFUSED`; change the kind with `update`, or the return type.
- `ctx.objects` holds one entry per object, named as in the schema; `Object.fields` holds its typed fields. `ctx.params` and the `defineOperation({ … })` object form are refused.
- The declarations say what each field allows. Read `<ontology>.d.ts` before guessing a method; a method the field lacks means its annotation is missing.

### What the sandbox runs

The function runs in a script sandbox with the language's built-ins (`Array`, `Date`, `JSON`, `Map`, `Math`, `Promise`, `RegExp` and the like) and nothing of a browser or Node: no `console`, `setTimeout`, `fetch`, `URL`, `TextEncoder`, `structuredClone`, `crypto`, `Intl`, `Temporal` or `Atomics`. The type check reports most of these (`TS2584` for `console`, `TS2304` for the others); ignore `TS2584`'s advice to add `dom`. `ontology`, `globalThis`, `eval`, `Function` and `arguments` are refused as `COMPILE_GLOBAL_REFUSED`. Syntax that is more than types (an `enum`, a `namespace` with code, a parameter property), a decorator, `with` and a top-level `await` are `COMPILE_SYNTAX_REFUSED`; type-level programming is `COMPILE_TYPE_REFUSED`; a name starting `__` is `COMPILE_NAME_RESERVED`. Write plain types, plain objects and functions.

## Reading

A query is one SELECT built from steps, in any order: `where`, `select`, `orderBy`, `groupBy`, `having`, `join`, `leftJoin`, `limit`, `offset`, then `run()`.

- Await every query or return it: `return SalesOrder.select(...).run()`, or `await` it. A call whose answer is thrown away is refused, and so is one kept in a name that nothing reads, because the platform fails a run whose operation returns with a call still open.
- Conditions combine with `a.and(b)`, `a.or(b)` and `a.not()`. `where()` skips `undefined` conditions, which suits optional inputs.
- Field methods follow the field's annotations: the operators of `ont:filter`, `asc` and `desc` for `ont:sort`, `groupBy` for `ont:group`, and the totals of `ont:aggregate`.
- **A read with no `limit()` asks for 200 rows and fails when more match.** Write `limit(n)` for as many rows as the operation needs (a whole number from 1 to 2147483646), page with `offset(n)` (0 to 2147483646), or narrow the query with `where()`.
- A query that selects every field of the object, with no `where()`, needs a constant `limit(n)` with `n` from 1 to 999: the platform reads one row more than `limit()` asks for, and the query service refuses such a query above 1000 rows. A `limit()` of 1000 or more, one given as the operation runs, or none is refused (`COMPILE_CHAIN_REFUSED`). `select()` the fields the operation uses, or add a `where()`, to lift the bound.
- A field with `ont:required` needs an `eq()` or `in()` in `where()` on every read of its object.
- Group and count (an operation body; it needs `ont:group` and `ont:sort` on `status` and `ont:aggregate` with `count` on `orderNumber`, and the return type `Promise<{ status: string | null; orders: Integer }[]>`):

```ts
const { SalesOrder } = ctx.objects;
const f = SalesOrder.fields;

return SalesOrder
  .groupBy(f.status)
  .select({ status: f.status, orders: f.orderNumber.count() })
  .orderBy(f.status.asc())
  .run();
```

- Join two objects on their matching fields, as in SQL (a query never follows a relationship on its own). An operation body over `Invoice` and `Supplier`:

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

Only an operation registered `WRITE` has `insert`, `update` and `delete`, and it returns `Promise<void>`. Each write is one statement on one object. A run answers `{ rowsAffected }`.

```ts
/**
 * @param orderNumber The order's order number.
 * @param status The new status. One of Open, Shipped, Cancelled.
 */
export default async function defineOperation(
  ctx: Context,
  orderNumber: string,
  status: string,
): Promise<void> {
  const { SalesOrder } = ctx.objects;
  const f = SalesOrder.fields;

  const allowed = ["Open", "Shipped", "Cancelled"];
  if (!allowed.includes(status)) throw new Error(`status must be one of ${allowed.join(", ")}`);

  await SalesOrder
    .update({ status })
    .where(f.orderNumber.eq(orderNumber))
    .run();
}
```

- **One write per run.** An operation makes at most one `insert`, `update` or `delete`, as the last data call, and not in a loop or a callback. Read first if the write needs it; a read after the write is refused. A second change is an operation of its own.
- **`update` and `delete` name the record by its key.** `where(f.<key>.eq(value))`, where `<key>` is the object's one `ont:key` field, and an `update` cannot change that field. Give the key as a required input.
- **`insert` writes one record,** field by field, and lists only the fields the operation sets, including every required field.
- **Only a field with `ont:writable` is written,** and only by the write it lists (`insert`, `update`). A write cannot set a number field to `null`: leave it out.
- **An object with no `ont:key` field, or with several, cannot be written:** `insert`, `update` and `delete` are all refused, as a type error whose reason says why. Tell the user and ask which field identifies a record.
- **Await the write.**
- The compile checks constants against the field's `maxLength`, value list (`DataOneOf`), range and digits. A value from an input is not checked there, so the function checks it, as `closeOrder` checks the status.

## What the platform refuses

The mock run type-checks first, and a source with type errors reports only those, as `OperationCheckFailed` with `TSnnnn` codes: a field or object the ontology lacks (`TS2551`, `TS2552`, with a "Did you mean" suggestion), a method the field's annotations do not grant, a returned row that does not match the return type, `toSql()` (`TS2339`), a write to an object with no key or several keys. A source that type-checks is then held to what the compiler can tell from the file alone (an import or another export, a signature or return type off the grammar or the registered kind, a parameter or file name the platform does not accept, syntax or a global the sandbox lacks, a reserved name, the nesting depth), refused as `OperationCheckFailed` with a `COMPILE_*` code. What needs the ontology, the queries and the writes, and the size of the compiled module, is refused by the compile as `OperationCompileFailed`. Both exit 3. `files add` does not compile: the ontology service refuses the same sources with the same codes at install, so mock-run every operation before adding it. The fix for each code is in [errors-guide.md](errors-guide.md#compile-codes).

## Mock run

`run --local` type-checks and compiles the source with its registered kind, then runs it against `ontology/<ontology>/sample-records.json`: an object of arrays, rows by object name. Fill it with `mock-records generate`, then edit it, or import your own rows with `mock-records import`, so the rows exercise the filters (a choice field holds its value name, such as `"Open"`). The run needs no login. A successful write is saved to `sample-records.json` for the objects it changed, so the next run reads it, and `Data.Saved` lists each with its number of records; reset the rows with `mock-records generate --yes` or `import --yes`. It prints `Statements` (the SQL, its parameters as `:p1`, `:p2`, …, rows read or `rowsAffected`) and `Result` (the rows for a READ, `{ "rowsAffected": n }` for a WRITE, as on the tenant), and `Data.Changed`, the number of records a write changed (0 for a read, a failed run, or an operation that writes nothing). A write is planned while the function runs and applied to the sample records only after the function returns without error, so a function that throws after its write changes nothing. It fails `OperationRunFailed` on what only running shows, with the platform's code in `Data.error.code`: `MISSING_REQUIRED_PARAM` (a required input left out), `MALFORMED_REQUEST` (an input of another type, or an empty list), `SCRIPT_FAILED` (a thrown error, a read with no `limit()` over more than 200 sample rows, or a call left un-awaited), `RECORD_NOT_FOUND` / `MORE_THAN_ONE_RESULT` (a one-row read matching no record or several), `WRITE_KEY_NOT_UNIQUE` (a write by a key several sample records share). Returned rows are checked as on the tenant (a required column missing, empty or of another type fails), and a run that reads more than 2 MB of records fails. The message says how to fix it. A file with no entry fails `OperationNotRegistered` before anything compiles. The first run installs the operations compiler; when that fails it reports `OperationsSdkInstallFailed` with npm's error, and the next run tries again. It proves the operation's logic and the SQL it produces, not the tenant's data.

## After deploy

Pass the deployment folder as exactly one of `--folder-path '<FOLDER_PATH>'` or `--folder-key <guid>`, never with `--local`. `list` and `get <name>` with `--ontology <Name>` and that flag read a deployed ontology's operations (logged in, read only), with the kind, label and description the service registered. `run` with the same flags invokes the deployed operation as the logged-in user and prints the service's answer. A WRITE changes real records and needs `--yes` and answers `{ rowsAffected, traceId }`; a READ answers `{ columns, rows, rowCount, traceId }` and needs no `--yes`. Run one only when the user asks and confirms the input. A deployed ontology's operations change only by changing the solution locally and upgrading through `uipath-solution`.

## Do not

- Write or edit `operations/<name>.ts` inside the zip, the zip itself, `ontology.json`, `<name>.d.ts` or its copy beside the operations; edit the source under `ontology/<ontology>/operations/` and `files add` it, and change kind, label or description with `update`.
- Write the kind, label or description into the `.ts`, an `import`, an `export` besides the default, or any helper file.
- Register a query as `WRITE`, or write a write that names its record by anything but the `ont:key` field.
- Add operations the user did not ask for.
