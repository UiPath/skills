# Mock data for operations

Mock data is the rows a mock run (`uip ont operations run <name> --local`) reads, one table per object, in `<SOLUTION_DIR>/ontology/<ontology>/sample-records.json`. Write it so the operation's joins return rows and each branch of its code runs at least once, the refusals included: beside the records the operation accepts, one record each of its checks refuses, such as a closed record or one whose limit an input can pass.

## What `generate` does and does not do

`uip ont mock-records generate <ontology> --local` fills every object with rows from the field rules: unique keys, allowed values in turn, numbers and dates inside their ranges, placeholder text. It does not follow relationships: a field gets another object's keys only when it has the name of that object's key, so a join through a field with any other name returns no rows. It does not choose combinations either: every parent gets the same share of children, no record has none, and text is `name-001`.

Use `generate` alone only when the operation reads one object, or its joins are on fields named after the other object's key and the even spread is enough. Otherwise write the rows yourself as below.

## Writing linked rows

1. **Get the files.** `uip ont mock-records generate <ontology> --local --empty --dir "<SOLUTION_DIR>/ontology/<ontology>/mock" --yes --output json` writes one `<Object>.csv` per object with its header row only: the fields, as the CSV columns.
2. **Find the links in the mapping.** In `<SOLUTION_DIR>/ontology/<ontology>/<ontology>-mapping.yarrrml.yml` (or the mapping file you added), a relationship is a `po` entry of one object's mapping whose `o` names another mapping and a join condition:
   ```yaml
   Invoice:
     po:
       - [ont:Invoice.vendor, $(SupplierRef)]
       - p: ont:billedBy
         o:
           mapping: Supplier
           condition:
             function: equal
             parameters:
               - [str1, $(SupplierRef)]
               - [str2, $(Id)]
   Supplier:
     s: ont:Supplier/$(Id)
     po:
       - [ont:Supplier.supplierId, $(Id)]
   ```
   `str1` is a column of the object that joins, `str2` a column of the one it joins to. The field that reads each column, `[ont:Invoice.vendor, $(SupplierRef)]` and `[ont:Supplier.supplierId, $(Id)]`, is the CSV column: here every `vendor` value in `Invoice.csv` is a `supplierId` in `Supplier.csv`. When no field of the joining object reads its `str1` column, the relationship cannot appear in the records; do not invent a column for it.
3. **Read what the rows must satisfy.** The field types, which fields may be empty and the allowed values are in `<SOLUTION_DIR>/ontology/<ontology>/<ontology>.d.ts`. Read each operation the data is for: which objects it reads, what it filters, joins, groups and writes.
4. **Plan the rows before writing them.**
   - Order the objects parents first: an object before every object that joins to it.
   - Enough rows per object for the cases below, and no more. Keys are unique within an object.
   - Every value in a joining field is a value that exists in the joined field of the other CSV.
   - Vary the links: one parent with several children, one with none, the rest with one or two. A left join and a "has none" branch need the parent with none.
   - Cover each filter: each allowed value the operation tests, values either side of a date or amount it compares, an empty value where the field may be empty and the operation treats empty apart.
   - For a WRITE, include the record it targets by key and a record it must leave alone.
5. **Write the CSV files.** Keep the header row as `generate` wrote it: no column renamed, added or dropped. A cell may be empty only for a field that may be empty. Quote a cell that holds a comma, a quote or a line break, doubling its quotes. Dates are `YYYY-MM-DD`, date-times `YYYY-MM-DDTHH:MM:SSZ`, booleans `true` or `false`, a choice field holds its value name.
6. **Import them.** `uip ont mock-records import <ontology> --local --dir "<SOLUTION_DIR>/ontology/<ontology>/mock" --yes --output json` checks every cell against its field and writes nothing unless every file passes. On `MockRecordsInvalid`, fix each `Data.problems` entry (`file`, `row`, `field`, `reason`) and import again. On `MockRecordsCsvMissing`, add rows for the named objects: every file needs at least one row, and a header-only file is refused.
7. **Check them.** `uip ont operations run <name> --local --input '<json>'` for each case you planned. A join that returns no rows means a joining value has no match in the other file: fix the CSV, import again, run again.

CSV files copied from another system load the same way once each file is named `<Object>.csv` and its header row holds the field names. Keep the CSV files as the source of the mock data and import again after a change, rather than editing `sample-records.json`.
