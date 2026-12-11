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
Run the cases as an evaluation set ([Evaluate Guide](evaluate-guide.md)) when there are about 8 or more and the open
solution's id is known, one `runs start` per round; otherwise run them one by one with `debug` and skip the set. The set
run replaces SKILL.md Verify's single `debug`. The id is the one the request or host states or, when none is given, the
one printed in the log of a `debug` run of a case (`Rewrote SolutionId ... -> <SOLUTION_ID>`; the log of an earlier
`debug` may carry an older id, so use the latest). With no id in any log, run the cases with `debug` and say so in the
summary. With no login or tenant, write `test-results.json` with the cases marked not run, and skip the set run. Right
after the table validates, run one case with `debug` for the id; then create an exact-match evaluator narrowed to the
decision `tests.json` checks (several decisions: one evaluator each, and `--evaluators <A> <B>` on the set), a set and
its first case, and run it once, so a failure shows before any bulk work:

```bash
uip rules eval evaluators create <EVALUATOR_NAME> --type exact-match --target-key <DECISION_NAME> --path <PROJECT_DIR> --output json
uip rules eval sets create <SET_NAME> --evaluators <EVALUATOR_NAME> --path <PROJECT_DIR> --output json
uip rules eval create <CASE_NAME> --set <SET_NAME> --inputs '<INPUTS_JSON>' --expected '<EXPECTED_JSON>' --path <PROJECT_DIR> --output json
```

`<INPUTS_JSON>` is `base` with the case's `inputs` laid over it and its `omit` names removed; `<EXPECTED_JSON>` is
`{"<DECISION_NAME>":{"<OUTPUT_NAME>":<VALUE>}}` (Evaluate Guide, Critical Rule 2).

```bash
uip rules eval runs start --set <SET_NAME> --solution-id <SOLUTION_ID> --wait --path <PROJECT_DIR> --output json
uip rules eval runs results <RUN_ID> --only-failed --verbose --solution-id <SOLUTION_ID> --path <PROJECT_DIR> --output json
```

`runs start` uploads nothing: it runs the rule as Studio Web holds it, so after a fix run one `debug` and use the id from
its latest log. Never use another id (a project or entry-point id, one read from a file), and never run `runs start`
without `--solution-id`. For these cases only, any `runs start` failure (a Failures row that says to stop included), an
`eval` or `--solution-id` unknown to the CLI, and `Cannot find a personal robot configured` mean: keep the set already
written, run the cases one by one with `debug`, and say so in the summary:

```bash
uip rules debug "<RULE_NAME>" --inputs '<INPUTS_JSON>'
```

`<RULE_NAME>` is the project name in the open solution, not a path; `@file` is not supported. The output is plain text:
`actual` is the decision's output it prints (SKILL.md, Verify).

Once that run works, add the other cases: with up to about 15, `eval create` each; with more, in one script. Append to
the set's file under `evals/rule/eval-sets/` one data point per case, copying the fields of the first (new id, name,
inputs, expected output, also under each evaluator's id in `evaluationCriterias`, timestamps). `eval list --set
<SET_NAME>` only lists them: the run is the first check against the `.dmn`. A point whose result is `workloadFailed` or
an input-type error is a problem with the set, not the rule: make that point again with `eval create`. The set stays in
the project; later edits treat it like any other set (delete and create through the CLI).

`runs results` gives each case's `Score` and `Error`, no actual output. A case passes at `Score` 1. Build
`test-results.json` next to `tests.json`, in code that reads the run: a JSON list, one object per case, with `name`,
`expected`, `actual` and `pass`. `pass` comes from `Score`. For a case with `Score` 1 the code records `actual` as the
case's `expected` (the run returns no actual output, so this records the match, not an observation); for a failing case
read `actual` from one `debug` of it, then its trace (`traces spans get <TRACE_ID>`) rather than a second run. A case
that was not run is not a pass. A case run with `debug` gets the `actual` it printed, read by code and never typed. After each fix, re-run only the failing cases with `debug` (more than 5 failing: the
set instead); after the last fix run every case once before you report. After 3 rounds of fixes with failures left,
stop and list the failing cases (SKILL.md rule 7).
Run the cases yourself, one after another; do not start separate agents to run them.
<!--skill-flavor:extraction-run-cases:end-->
