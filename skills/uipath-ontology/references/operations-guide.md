# Operations guide

An operation is a named, typed query or update over the ontology's classes, written in TypeScript. The CLI checks it against types generated from the ontology's schema, mapping and entities, compiles it to one JavaScript module and carries that module in the ontology's zip as `operations/<name>.js`, so `uip solution pack` and deploy ship it with the ontology. Every query and write runs on the platform as one SQL statement through the ontology service. The skill writes only the `.ts` source; the CLI owns everything else.

Write operations only when the user asks for named queries or updates over the ontology. Never add them unprompted.

## Layout

```text
<SOLUTION_DIR>/.ontology-operations/<ontology>/
  <name>.ts              the operation source (the only file you edit, with sample-records.json)
  sample-records.json    rows per class for mock runs
  tsconfig.json          so an editor sees the same types as the check
  .generated/            generated types and metadata; never edit
```

`uip solution pack` leaves `.ontology-operations/` out of the package; only the compiled modules travel, inside the ontology zip. `uip ont files add` and `remove` keep the operations already attached, but the types come from the schema, mapping and entities, so after changing any of them run `operations update <name>` for each operation.

## Before the first operation: every class needs a key

The types are generated for the whole schema and need one key field per declared class, the field that identifies a record, including a class no operation uses. A schema with a class that has none stops `operations create` with `OperationTypesFailed` and a message like `SalesOrder has no key` (the first such class). `Id` is a system field and is never in the schema, so the key is a domain field: the business number or code, one the entity marks required and unique.

Declare the key in the schema in `WORKDIR`, once per class, next to the other annotations:

```text
Declaration(AnnotationProperty(:datatype))
AnnotationAssertion(:datatype :SalesOrder.orderNumber "key")
AnnotationAssertion(:datatype :Customer.customerName "key")
```

Then `uip ont artifacts check "<WORKDIR>/<name>.ofn"`, `uip ont files add <name> "<WORKDIR>/<name>.ofn" --local ...` (it reports `Replaced`) and retry the operation. The schema has changed, so validate it again (`uip ont validate --local`) before packing. A field named `id` or `<class>Id` is taken as the key without an annotation. Ask the user which field identifies a record when the choice is not obvious.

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
        status: { type: "number?", description: "Keep only orders with this status value." },
    },
    async handler(ctx) {
        const { status } = ctx.params;
        const { SalesOrder } = ctx.objects;
        const f = SalesOrder.fields;

        return SalesOrder
            .where(status === undefined ? undefined : f.status.eq(status))
            .select(f.orderNumber, f.status)
            .orderBy(f.orderNumber.asc())
            .limit(100)
            .run();
    },
});
```

- `kind` is `"READ"` (queries only) or `"WRITE"` (may also change records). Choose `WRITE` only when the operation changes data.
- `parameters` declare the inputs. Types are `string`, `number`, `boolean`, `date` and `datetime`; a `?` suffix makes one optional. A choice-set field takes a `number`: the choice's `NumberId` in Data Fabric. The generated `.d.ts` shows only that the field is a choice and its value names in the comment, not the numbers. Data Fabric assigns the numbers when the solution deploys, never the local file. In a choice set this build creates, the values get 0, 1, 2… in the declared order. In a choice set already deployed (including one edited locally after earlier deploys), a deployed value keeps its number and a value with no `NumberId` locally gets the next free number at deploy, so the declared order says nothing. For such a choice set, after login, read the numbers from the tenant with `uip df choice-sets list-values <choice-set-id> --output json` (add `--folder-key <key>` for a folder-scoped one), and ask the user when they cannot be read. `list-values <name> --local` shows a `NumberId` only for values that already have one. Sample records use the same numbers. A choice field compares with `eq`, `ne`, `in`, `notIn`, `isNull` and `isNotNull`, and a multi-choice field (`choiceSet`) supports only `isNull` and `isNotNull`. `ctx.params` is typed from them, and the runtime refuses a missing or mistyped input with `ONTOLOGY.OPERATIONS.INPUT.INVALID`.
- `ctx.objects` holds one entry per class, named as in the schema; `Class.fields` holds its typed fields.
- The generated `.generated/<Ontology>.d.ts` comments say what each field allows (filters, sorting, aggregates, write limits). Read it before guessing a method.

## Reading

A query is one SELECT built from steps, in any order: `where`, `select`, `orderBy`, `groupBy`, `having`, `join`, `leftJoin`, `limit`, `offset`, then `run()` (all rows), `first()` or `one()`.

- Conditions combine with `a.and(b)`, `a.or(b)` and `a.not()`. `where()` skips `undefined` conditions, which suits optional inputs.
- Field methods depend on the field: `eq`, `ne`, `gt`, `gte`, `lt`, `lte`, `between`, `in`, `notIn`, `isNull`, `isNotNull`, `contains`, `startsWith`, `endsWith`, `asc`, `desc`, and the aggregates `count`, `sum`, `avg`, `min`, `max`.
- A query with no `select()` returns every field, which the query service accepts only with a `where()` or a `limit()`. Use `limit()` of at most 200.
- A field the generated comment marks `required in every query` needs an `eq()` in `where()` on every query that touches its class.
- Group and count (a handler body over the orders example):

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
        status: { type: "number", description: "The new status value." },
    },
    async handler(ctx) {
        const { orderNumber, status } = ctx.params;
        const { SalesOrder } = ctx.objects;
        const f = SalesOrder.fields;

        return SalesOrder
            .update({ status })
            .where(f.orderNumber.eq(orderNumber))
            .run();
    },
});
```

- Target the record key. An `update` or `delete` names its records with `where()`, filtering the key field with `eq()` (and other fields only to narrow it), so one call changes one record. Never widen a write to every record.
- A write's `where()` takes only conditions that compare a field of the class with a value, joined by AND: `eq`, `ne`, `gt`, `gte`, `lt`, `lte`, `in`, `notIn`, `isNull` and `isNotNull`. It takes no `undefined` condition (so no optional input), no `or`, no `not`, no `between`, `contains`, `startsWith` or `endsWith`, and no comparison between two fields.
- The key is never updated, and a field the system fills itself is never written. `insert` needs every field that always has a value, unless it has a default.
- Values are checked before sending: the longest text, the range of numbers, no empty text where a value is required.

## What the platform refuses

`create` and `update` stop with `OperationCompileFailed` and the file and line when an operation uses a construct the platform cannot run:

- `label`, `kind`, `description` or `parameters` (each parameter's type and its `description`) that are not literals in place (no variables, spreads or computed values);
- an import other than `defineOperation`, so no npm packages and no helper files;
- using `ctx` as a whole (passing it on or spreading it); read `ctx.params` and `ctx.objects` by name;
- an `update` or `delete` without `where()`, or with `allRecords()` (it type-checks, so `check` passes, but the platform refuses it), or a `where()` that is not AND-ed field-versus-value conditions (the forms listed under Writing);
- a `limit()` above 200, or a join with no condition;
- a query read as a table with `as()`, or a sort by a computed value the query does not return.

A type error, such as a field the class does not have or a write in a READ, stops with `OperationCheckFailed`. Both are `ValidationError` (exit 3) and attach nothing.

## Mock run

`run --local` runs the operation in memory against `.ontology-operations/<ontology>/sample-records.json`: rows by class name, written once with one row per class. Edit it to hold rows that exercise the filters (a choice field holds its choice set's numeric value, e.g. `0`). The run needs no login, writes nothing, and prints `Statements` (the SQL, its parameters, rows read or `RowsAffected`) and `Result`. It proves the operation's logic and the SQL it produces, not the tenant's data. Row keys in the output are capitalised by the envelope (`OrderNumber`).

## After deploy

`uip ont operations list` and `get <name>` with `--ontology <Name> --folder-path "<FOLDER_PATH>"` read a deployed ontology's operations (logged in, read-only). `run` with the same flags invokes the deployed operation as the logged-in user: a `WRITE` changes real records, so run one only when the user asks and confirms the input. A deployed ontology's operations change only by changing the solution locally and upgrading through `uipath-solution`.

## Do not

- Write or edit `operations/<name>.js`, the zip, or `.generated/`.
- Import npm packages or other files.
- Use a `WRITE` operation for a query, or a write whose `where()` can match every record.
- Add operations the user did not ask for.
