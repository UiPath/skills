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

<!--skill-flavor:extraction-run-cases:start-->
Run every case, one call each, with the case's input object (`base` with its `inputs` laid over it and its `omit`
names removed) as inline JSON:

```bash
uip rules debug "<RULE_NAME>" --inputs '<INPUTS_JSON>'
```

`<RULE_NAME>` is the project name in the open solution, not a path; `@file` is not supported. The output is plain text:
`actual` is the decision's output it prints (SKILL.md, Verify). Build `test-results.json` next to `tests.json` from the
printed outputs, never writing `actual` yourself: a JSON list with one object per case, each with `name`, `expected`,
`actual` and `pass`. A case that was not run is not a pass. Run the cases yourself, one after another; do not start separate agents to run them. Between fixes, re-run
the cases you need; run every case once before you report. After 3 rounds of fixes with failures left, stop and list
the failing cases (SKILL.md rule 7).
<!--skill-flavor:extraction-run-cases:end-->
