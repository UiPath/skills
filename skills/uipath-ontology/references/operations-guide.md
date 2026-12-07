# Operations guide

An operation is a named, typed query or update over the ontology's classes, written in TypeScript. The CLI checks it against types generated from the ontology's schema (`{name}.ofn`) and mapping only, so `operations create` and `update` work offline, compiles it to one JavaScript module and carries that module in the ontology's zip as `operations/<name>.js`, so `uip solution pack` and deploy ship it with the ontology. Every query and write runs on the platform as one SQL statement through the ontology service. The skill writes only the `.ts` source; the CLI owns everything else.

Write operations only when the user asks for named queries or updates over the ontology. Never add them unprompted.

## Layout

```text
<SOLUTION_DIR>/.ontology-operations/<ontology>/
  <name>.ts              the operation source (the only file you edit, with sample-records.json)
  sample-records.json    rows per class for mock runs
  tsconfig.json          so an editor sees the same types as the check
  .generated/            generated types and metadata; never edit
```

`uip solution pack` leaves `.ontology-operations/` out of the package; only the compiled modules travel, inside the ontology zip. `uip ont files add` and `remove` keep the operations already attached, but the types come from the schema and mapping, so after changing either run `operations update <name>` for each operation.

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
| Updates or deletes a record of a class | a way to find one record by a field the write can filter: put the business column that identifies it in `s` (`s: ont:SalesOrder/$(orderNumber)`, unique per row) and give that field `ont:filter "eq"` in the schema; or map `Id` to a field. Reads need neither, and `s: ont:<Class>/$(Id)` with no field mapped to `Id` is valid |
| Writes to a class the user wants limited | `operations: [select, ...]` on its source: only the listed operations may be compiled. Write it when the user says an object is read only (`[select]`) or cannot be deleted |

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
| `uip ont operations create <name> [--kind read\|write] [--description "<text>"]` | Scaffolds `<name>.ts` (`read` by default) against the first usable class, checks and compiles every source, attaches the result to the zip |
| `uip ont operations update <name>` | After an edit or an artifact change: regenerates the types, rechecks, recompiles and replaces the zip's operations |
| `uip ont operations list` | The operations with kind and state: `current` (compiled and up to date), `stale`, `not-compiled`, `invalid`, `no-source`, `unchecked`, `external` (a `.ttl` operation in the zip that the CLI does not author; leave it alone). Takes `--limit` and `--offset` |
| `uip ont operations get <name>` | Declaration, parameters, source path, compiled entry, state and problems |
| `uip ont operations run <name> --input '<json>'` | A mock run in memory over `sample-records.json`; prints each statement and the result |
| `uip ont operations delete <name> --yes` | Removes the source and the compiled entry; without `--yes` it fails `ConfirmationRequired` |

A name is a letter, then up to 99 letters, digits, `-` or `_`, unique ignoring case. `create`, `update` and `delete` rebuild the zip from all the sources and attach it only when every source checks and compiles: one problem attaches nothing.

## The loop

1. `uip ont operations create <name> --kind read|write` for each operation the user wants.
2. Edit `<SOLUTION_DIR>/.ontology-operations/<ontology>/<name>.ts` to do what was asked.
3. `uip ont operations update <name>`.
4. `uip ont operations run <name> --local --input '<json>'`. Check the statement's SQL and the result against what the user asked for.
5. On `OperationCheckFailed` or `OperationCompileFailed`, read `Data.problems` (`file`, `line`, `reason`), fix those lines, and go back to step 3.
6. `uip ont operations list` shows every operation `current`, except an `external` one, which is left as it is; then pack.

## Anatomy

The scaffold for a READ, filled in. The handler returns the query's `run()`.

```ts
import { defineOperation } from "@uipath/ontology-operations";

export default defineOperation({
    kind: "READ",
    label: "ordersByStatus",
    description: "Lists sales orders, optionally only those with one status.",
    parameters: {
        status: { type: "string?", description: "Keep only orders with this status value." },
    },
    async handler(ctx) {
        const { status } = ctx.params;
        const { SalesOrder } = ctx.objects;
        const f = SalesOrder.fields;

        return SalesOrder
            .where(status === undefined ? undefined : f.status.eq(status))
            .select(f.orderNumber, f.status)
            .limit(100)
            .run();
    },
});
```

- `kind` is `"READ"` (queries only) or `"WRITE"` (may also change records). Choose `WRITE` only when the operation changes data.
- `parameters` declare the inputs. Types are `string`, `number`, `boolean`, `date` and `datetime`; a `?` suffix makes one optional. A choice-set field is text: its value name, as the mapping carries it (`'Open'`), never a number; list the names in `DataOneOf` on the field. `ctx.params` is typed from them, and the runtime refuses a missing or mistyped input with `ONTOLOGY.OPERATIONS.INPUT.INVALID`.
- `ctx.objects` holds one entry per class, named as in the schema; `Class.fields` holds its typed fields.
- The generated `.generated/<Ontology>.d.ts` comments say what each field allows (the operators, sorting, grouping, totals and write limits its annotations grant). Read it before guessing a method; a method the field lacks means its annotation is missing.

## Reading

A query is one SELECT built from steps, in any order: `where`, `select`, `orderBy`, `groupBy`, `having`, `join`, `leftJoin`, `limit`, `offset`, then `run()` (all rows), `first()` or `one()`.

- Conditions combine with `a.and(b)`, `a.or(b)` and `a.not()`. `where()` skips `undefined` conditions, which suits optional inputs.
- Field methods follow the field's annotations: the operators of `ont:filter` (`eq`, `ne`, `gt`, `gte`, `lt`, `lte`, `in`, `notIn`, `isNull`, `contains`, `startsWith`, `endsWith`), `asc` and `desc` for `ont:sort`, `groupBy` for `ont:group`, and the totals of `ont:aggregate` (`count`, `sum`, `avg`, `min`, `max`).
- A query with no `select()` returns every field, which the query service accepts only with a `where()` or a `limit()`. Use `limit()` of at most 200.
- A field the generated comment marks `required in every query` needs an `eq()` in `where()` on every query that touches its class.
- A contained object (a mapping source with `subObject`, reached through a link declared `ont:contains`) is read for its parent: filter the parent key with `eq` or `in`, or come through the parent's link. A read that does neither is refused, with the parent key to add. That parent key field needs `ont:filter` with `eq` or `in`.
- Group and count (a handler body over the orders example; it needs `ont:group` and `ont:sort` on `status` and `ont:aggregate` with `count` on `orderNumber`):

```ts
const { SalesOrder } = ctx.objects;
const f = SalesOrder.fields;

return SalesOrder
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

return Invoice
    .leftJoin(Supplier, s.supplierId.eq(i.supplierId))
    .select({ invoice: i.invoiceId, supplier: s.name })
    .run();
```

## Writing

Only a `WRITE` operation has `insert`, `update` and `delete`. Each is one statement on one class, and `run()` returns `{ rowsAffected }`.

```ts
import { defineOperation } from "@uipath/ontology-operations";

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

        return SalesOrder
            .update({ status })
            .where(f.orderNumber.eq(orderNumber))
            .run();
    },
});
```

- Filter by what identifies the record, so one call changes one record (an `eq()` on the order number). The field needs `ont:filter` with `eq`. Never widen a write to every record.
- A write's `where()` takes only conditions that compare a field of the class with a value, joined by AND: `eq`, `ne`, `gt`, `gte`, `lt`, `lte`, `in`, `notIn`, `isNull` and `isNotNull`. It takes no `undefined` condition (so no optional input), no `or`, no `not`, no `between`, `contains`, `startsWith` or `endsWith`, and no comparison between two fields.
- Only a field with `ont:writable` is written, and only by the operation it lists (`insert`, `update`). The field that identifies the record is never updated, and a field the system fills itself is never written. `insert` sets every required field.
- Compile refuses a write the mapping's `operations` leaves out, an `insert` that misses a required field, and a constant that breaks the field's `maxLength` or value list. A value from a parameter is not checked there: check it in the handler, as `closeOrder` checks the status against the list the field's `DataOneOf` holds.

## What the platform refuses

`create` and `update` stop with `OperationCompileFailed` and the file and line when an operation uses a construct the platform cannot run:

- `label`, `kind`, `description` or `parameters` (each parameter's type and its `description`) that are not literals in place (no variables, spreads or computed values);
- an import other than `defineOperation`, so no npm packages and no helper files;
- using `ctx` as a whole (passing it on or spreading it); read `ctx.params` and `ctx.objects` by name;
- an `update` or `delete` without `where()`, or with `allRecords()` (it type-checks, so `check` passes, but the platform refuses it), or a `where()` that is not AND-ed field-versus-value conditions (the forms listed under Writing);
- a write that the mapping's `operations` excludes, an `insert` without every required field, or a constant outside the field's `maxLength` or `DataOneOf` values;
- a read of a contained object that neither filters its parent key (`=` or `IN`) nor comes through the parent's link;
- a `limit()` above 200, or a join with no condition;
- a query read as a table with `as()`, or a sort by a computed value the query does not return.

A type error, such as a field the class does not have, a method its annotations do not grant, or a write in a READ, stops with `OperationCheckFailed`. Both are `ValidationError` (exit 3) and attach nothing.

## Mock run

`run --local` runs the operation in memory against `.ontology-operations/<ontology>/sample-records.json`: rows by class name, written once with one row per class. Edit it to hold rows that exercise the filters (a choice field holds its value name, e.g. `"Open"`). The run needs no login, writes nothing, and prints `Statements` (the SQL, its parameters, rows read or `RowsAffected`) and `Result`. It proves the operation's logic and the SQL it produces, not the tenant's data. Row keys in the output are capitalised by the envelope (`OrderNumber`).

## After deploy

`uip ont operations list` and `get <name>` with `--ontology <Name> --folder-path "<FOLDER_PATH>"` read a deployed ontology's operations (logged in, read-only). `run` with the same flags invokes the deployed operation as the logged-in user: a `WRITE` changes real records, so run one only when the user asks and confirms the input. A deployed ontology's operations change only by changing the solution locally and upgrading through `uipath-solution`.

## Do not

- Write or edit `operations/<name>.js`, the zip, or `.generated/`.
- Import npm packages or other files.
- Use a `WRITE` operation for a query, or a write whose `where()` can match every record.
- Add operations the user did not ask for.
