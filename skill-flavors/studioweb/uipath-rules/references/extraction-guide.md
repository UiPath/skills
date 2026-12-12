<!--skill-flavor:extraction-digitize:start-->
A PDF or an image is digitized before anything else, and before you open it: do not read it with the file reader, not
even to look. The file reader returns text with no page numbers and no layout DOM, so a row cannot be cited, and it can
cut a long table short. A text, markdown or pasted policy is read as it is (the digitizer refuses it): skip this
section and Cite each row.

The first thing you do for a PDF or an image is ask which Orchestrator folder to digitize in, in a message of its own,
before any question about outcomes, the destination or a catalog: offer the user's Personal Workspace (find it with
`uip or folders list --all --type personal`), a folder they name, or skipping the digitize. When the request names a
folder, use it without asking. Use the same folder on every `uip documents` call. Skipping takes the fallback below.

Then hand the document to the `uipath-documents` skill: invoke it, or spawn a subagent that invokes it where the host
cannot. Ask for the document's text, with each page identifiable (counted from 1), and its layout DOM, each saved to a
file in the working directory, and for the file paths back, or the failure. Follow that skill's instructions for the
digitize, and never put `--output-filter` on `digitize start`: it drops the `RunId` the text and the DOM are read with.
The questions in Ask first come after the digitize, from the digitized text.
<!--skill-flavor:extraction-digitize:end-->

<!--skill-flavor:extraction-working-files:start-->
Working files (the digitized text and DOM, `cites.json`, `notes.md`) go in the
working directory: the directory that holds the solution folder. Never inside the project directory, which
`solution upload` and `pack` ship; only `documents/<DOC_NAME>.pdf` (Cite each row) belongs there.
<!--skill-flavor:extraction-working-files:end-->

<!--skill-flavor:extraction-test-level:start-->
No testing level applies: the cases are one per outcome the document defines, and the user's own (Test from
the document).
<!--skill-flavor:extraction-test-level:end-->

<!--skill-flavor:extraction-headless:start-->
**When the user cannot be asked** (a headless run): use the outcome profile, catalog and cases the request points to.
Where it gives none, propose the outcomes from the document and go on without confirming. Write every proposal, every
assumption and every catalog gap, each with its page, in the notes file the request names (else `notes.md` in the
working directory), and say in the summary which of the three the request did not supply.
<!--skill-flavor:extraction-headless:end-->

<!--skill-flavor:extraction-store-document:start-->
Project files are text, so wrap the PDF in the `BINARY_FILE` envelope the editor reads:

```bash
P="/solution/<PROJECT>"; PDF="<PDF_FILE>"; NAME="<DOC_NAME>"
mkdir -p "$P/documents"
B64=$(base64 -w 0 "$PDF"); PAD=${B64//[^=]/}
printf 'BINARY_FILE:application/pdf:%s\n---BASE64---\n%s' "$(( ${#B64} / 4 * 3 - ${#PAD} ))" "$B64" > "$P/documents/$NAME.pdf"
head -c 60 "$P/documents/$NAME.pdf"; echo
```

Give the PDF to `base64` as an argument, as above. The shell turns anything read through `<` or a pipe into UTF-8 text,
which destroys a PDF's binary bytes, and its `wc -c` counts characters, not bytes. The last line must print
`BINARY_FILE:application/pdf:<size>` and the start of the base64 text.
<!--skill-flavor:extraction-store-document:end-->

<!--skill-flavor:extraction-test-intro:start-->
Before authoring the table, work out one case per outcome the document defines, from the document alone: its
inputs and the outcome the document gives for them, never the outcome your own table gives. A case is an `inputData`
object (a request that meets every criterion, changed only where that outcome needs it; dates are ISO strings) and its
expected output value, or an object keyed by output name when the decision has several outputs. Write no case file.

Give each table row an id: the `id` attribute of its `<rule>` element, unique across the `.dmn` (e.g.
`<decision>_<row>`), using only letters, digits and `_`, starting with a letter. Cite each row uses it.
<!--skill-flavor:extraction-test-intro:end-->

<!--skill-flavor:extraction-criteria-data:start-->
**Keep the criteria as data.** For a new project, hold the criteria (id, page, fact, outcome) once as data in the script
that builds the first `.dmn` and `notes.md`; print each row's id from it, never retype them. The script only writes
files: it never runs `debug`. After the first build, fixes are hand edits to the `.dmn`; never regenerate an existing
`.dmn` from a script.
<!--skill-flavor:extraction-criteria-data:end-->

<!--skill-flavor:extraction-test-suite:start-->
Put the user's own cases first, exactly as given; never change their expected outcome to make them pass. Where one
disagrees with your reading, re-read the document, follow the case, and record the change. Fix the rule the case
exposes; never special-case a case's inputs. Once the table is authored, the cases are fixed: do not add cases after it
passes.
<!--skill-flavor:extraction-test-suite:end-->

<!--skill-flavor:extraction-run-cases:start-->
Run each case once with `debug`, one after another; do not start separate agents to run them:

```bash
uip rules debug "<RULE_NAME>" --inputs '<INPUTS_JSON>'
```

`<RULE_NAME>` is the project name in the open solution, not a path; `@file` is not supported. The output is plain text:
`actual` is the decision's output it prints (SKILL.md, Verify). Show the results in the summary as a table of case,
expected and actual; write no results file. A case that was not run is not a pass: with no login or tenant, say the
cases were not run. After each fix, re-run only the failing cases; after the last fix run every case once before you
report. After 3 rounds of fixes with failures left, stop and list the failing cases (SKILL.md rule 7). For an
evaluation set the user asks for, follow the [Evaluate Guide](evaluate-guide.md).
<!--skill-flavor:extraction-run-cases:end-->

<!--skill-flavor:extraction-report:start-->
Report how many cases ran, how many failed at first, how many still fail, and the ledger count.
<!--skill-flavor:extraction-report:end-->
