# Numbered Document Guide — a genome checked against every line of a long document

An agreed SDD, or a document too long to compare with the genome from memory, is numbered before it is read, so that a script can say which of its lines the genome does not carry.

## Number and Read

```bash
node "<SKILL_DIR>/scripts/source-reading.mjs" read --document "<FILE>" ["<FILE>" …] --out "<WORK_DIR>"
```

`<WORK_DIR>` is a scratch folder outside the genome's folder. The numbered reading is what is read. A PDF's table can come out with a row's cells on several lines: settle such a row from what the rest of the document says of it, or from the page itself where the host shows it. Pictures the command counts, and a scan it finds no text in, are read in the document ([pdd-analysis-guide.md](../shared/pdd-analysis-guide.md) § Supported Input Formats and § Handling Screenshots). A document the command cannot read (it says why) is read as it is and compared with the genome by hand.

## Write

Every line of the genome that states something the document says ends with the lines it rests on, `{@12-18,40}`, table rows included; a line the genome adds or infers has none. Document lines the genome leaves out go to `<WORK_DIR>/left-out.txt` as `<LINES>: <reason>`: the document's own history and approvals, a rationale, an alternative rejected, a picture's labels and a table's headings its text repeats. That the document already says it is no reason, since the build reads the genome alone.

## Compare

From an agreed SDD the planner wrote, first write that SDD's Action Required section again from the genome ([sdd-from-genome-guide.md](../shared/sdd-from-genome-guide.md) item 6), since the strict check compares the two; again in each round below that changes an entry or a question. Then:

```bash
node "<SKILL_DIR>/scripts/source-reading.mjs" trace "<WORK_DIR>" "<GENOME_MD>"   # what the genome lacks of the document, and the strict check
node "<SKILL_DIR>/scripts/source-reading.mjs" close "<GENOME_MD>"                # after the last round: removes the references, runs the strict check
```

- `OPEN` names a document line no statement carries: write what it says where it belongs, or give the reason in `left-out.txt`. A name, value, target, setting or open point the document gives is carried also when the build could choose another.
- `WIDE` names lines that only one statement on many of them carries: confirm that it says what each of them says, else write the missing statements.
- `Table lines no statement names` lists a table's rows beside one that is named: confirm each belongs to it, else write its statement.
- `TEXT` names a text the document quotes that the genome does not hold as spelled: write it so, or leave it when it is no text of the automation.

Fix everything in one message and run `trace` again, three rounds at most; `close` then runs whatever is left. An `OPEN` left after the third round is named in the message that offers the genome.
