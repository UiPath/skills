# Mock data for operations

Mock data is the rows a mock run (`uip ont operations run <name> --local`) reads, one table per object, in `<SOLUTION_DIR>/ontology/<ontology>/sample-records.json`. Write it so the operation's joins return rows and each branch of its code runs at least once.

## What `generate` does and does not do

`uip ont mock-records generate <ontology> --local` fills every object with rows from the field rules: unique keys, allowed values in turn, numbers and dates inside their ranges, placeholder text. A field that a mapping join reads against another object's key gets that object's keys in turn, so joins return rows. It does not choose combinations: every parent gets the same share of children, no record has none, and text is `name-001`. A relationship whose column no field reads is not in the records at all; `generate` warns about each.

Use `generate` alone only when the operation reads one object or the even spread is enough. Otherwise write the rows yourself as below.

## Writing linked rows

1. **Get the files and the links.** `uip ont mock-records generate <ontology> --local --empty --dir "<SOLUTION_DIR>/ontology/<ontology>/mock" --yes --output json` writes one `<Object>.csv` per object with its header row only. `Data.Links` lists each relationship: the `Object`'s `Column` holds keys of the `Target`'s `TargetColumn`. A link whose `Column` is `null` cannot appear in the records; do not invent a column for it.
2. **Read what the rows must satisfy.** The field types, which fields may be empty and the allowed values are in `<SOLUTION_DIR>/ontology/<ontology>/<ontology>.d.ts`. Read each operation the data is for: which objects it reads, what it filters, joins, groups and writes.
3. **Plan the rows before writing them.**
   - Order the objects parents first, from `Data.Links`: a target before every object that links to it.
   - Enough rows per object for the cases below, and no more. Keys are unique within an object.
   - Every value in a link's `Column` is a key that exists in the `Target`'s CSV.
   - Vary the links: one parent with several children, one with none, the rest with one or two. A left join and an "has none" branch need the parent with none.
   - Cover each filter: each allowed value the operation tests, values either side of a date or amount it compares, an empty value where the field may be empty and the operation treats empty apart.
   - For a WRITE, include the record it targets by key and a record it must leave alone.
4. **Write the CSV files.** Keep the header row as `generate` wrote it: no column renamed, added or dropped. A cell may be empty only for a field that may be empty. Quote a cell that holds a comma, a quote or a line break, doubling its quotes. Dates are `YYYY-MM-DD`, date-times `YYYY-MM-DDTHH:MM:SSZ`, booleans `true` or `false`, a choice field holds its value name.
5. **Import them.** `uip ont mock-records import <ontology> --local --dir "<SOLUTION_DIR>/ontology/<ontology>/mock" --yes --output json` checks every cell against its field and writes nothing unless every file passes. On `MockRecordsInvalid`, fix each `Data.problems` entry (`file`, `row`, `field`, `reason`) and import again. On `MockRecordsCsvMissing`, add rows for the named objects: every file needs at least one row, and a header-only file is refused.
6. **Check them.** `uip ont operations run <name> --local --input '<json>'` for each case you planned. A join that returns no rows means a link value has no matching key: fix the CSV, import again, run again.

CSV files copied from another system load the same way once each file is named `<Object>.csv` and its header row holds the field names. Keep the CSV files as the source of the mock data and import again after a change, rather than editing `sample-records.json`.
