<!--skill-flavor:extraction-working-dir:start-->
Working files (the digitized text and DOM, `quotes.json`, `notes.md`) go in `/tmp/rules-extraction`: run
`mkdir -p /tmp/rules-extraction` first, and use it as `<WORK_DIR>`. Not beside the project: `/solution` takes only project
folders at its root, so a file there is rejected. A page reload clears `/tmp`; if it was cleared, fetch the text and DOM again with `digitize get "<RUN_ID>"` on the run ID from the `digitize start` result, and start no new run. Digitize again only when the run ID is no longer in the conversation.
Never inside the project directory, which `solution upload` and `pack` ship; only `documents/<DOC_NAME>.pdf`
(Cite each row) belongs there.
<!--skill-flavor:extraction-working-dir:end-->

<!--skill-flavor:extraction-store-document:start-->
Project files are text, so wrap the PDF in the `BINARY_FILE` envelope the editor reads. The shell's `base64` fails on
many PDFs (`base64: invalid input`), and `node` reads only under `/solution` and `/tmp`, so not `/attachments`: copy the
PDF to `/tmp` first, then let `node` write the envelope. `<DOC_NAME>` must match `^[a-z0-9][a-z0-9-]*$` (rename it first if not), and `<PROJECT>` must be an existing project
folder name. Names go only in the shell arguments, never inside the `node` script text. Do not chain the commands
with others.

```bash
mkdir -p /tmp/rules-extraction "/solution/<PROJECT>/documents"
cp -- "<PDF_FILE>" "/tmp/rules-extraction/<DOC_NAME>.pdf"
node -e 'const fs=require("fs");const [src,dst]=process.argv.slice(-2);const b=fs.readFileSync(src);fs.writeFileSync(dst,"BINARY_FILE:application/pdf:"+b.length+"\n---BASE64---\n"+b.toString("base64"));console.log("BINARY_FILE:application/pdf:"+b.length)' "/tmp/rules-extraction/<DOC_NAME>.pdf" "/solution/<PROJECT>/documents/<DOC_NAME>.pdf"
```

The last line must print `BINARY_FILE:application/pdf:<size>`, the file's size in bytes. Never take the size from `wc -c`,
which counts characters, or write the envelope with `base64`.
<!--skill-flavor:extraction-store-document:end-->

<!--skill-flavor:extraction-run-cases:start-->
Run the cases as an evaluation set ([Evaluate Guide](evaluate-guide.md)) when there are about 5 or more (the user accepted the offer of more tests) and the open
solution's id is known, one `runs start` per round; otherwise run them one by one with `debug` and skip the set. The set
run replaces SKILL.md Verify's single `debug`. The id is the one the request or host states or, when none is given, the
one printed in the log of a `debug` run of a case (`Rewrote SolutionId ... -> <SOLUTION_ID>`; the log of an earlier
`debug` may carry an older id, so use the latest). With no id in any log, run the cases with `debug` and say so in the
summary. With no login or tenant, say the cases were not run, and skip the set run. Right
after the table validates, run one case with `debug` for the id; then create an exact-match evaluator narrowed to the
decision the cases check (several decisions: one evaluator each, and `--evaluators <A> <B>` on the set), a set and
its first case, and run it once, so a failure shows before any bulk work:

```bash
uip rules eval evaluators create '<EVALUATOR_NAME>' --type exact-match --target-key '<DECISION_NAME>' --path <PROJECT_DIR> --output json
uip rules eval sets create '<SET_NAME>' --evaluators '<EVALUATOR_NAME>' --path <PROJECT_DIR> --output json
uip rules eval create '<CASE_NAME>' --set '<SET_NAME>' --inputs '<INPUTS_JSON>' --expected '<EXPECTED_JSON>' --path <PROJECT_DIR> --output json
```

`<INPUTS_JSON>` is the case's input object; `<EXPECTED_JSON>` is
`{"<DECISION_NAME>":{"<OUTPUT_NAME>":<VALUE>}}` (Evaluate Guide, Critical Rule 2).

```bash
uip rules eval runs start --set '<SET_NAME>' --solution-id <SOLUTION_ID> --wait --path <PROJECT_DIR> --output json
uip rules eval runs results <RUN_ID> --only-failed --verbose --solution-id <SOLUTION_ID> --path <PROJECT_DIR> --output json
```

`runs start` uploads nothing: it runs the rule as Studio Web holds it, so after a fix run one `debug` and use the id from
its latest log. Never use another id (a project or entry-point id, one read from a file), and never run `runs start`
without `--solution-id`. For these cases only, any `runs start` failure (a Failures row that says to stop included), an
`eval` or `--solution-id` unknown to the CLI, and `Cannot find a personal robot configured` mean: keep the set already
written, run the cases one by one with `debug`, and say so in the summary:

```bash
uip rules debug '<RULE_NAME>' --inputs '<INPUTS_JSON>'
```

`<RULE_NAME>` is the project name in the open solution, not a path; `@file` is not supported. The output is plain text:
`actual` is the decision's output it prints (SKILL.md, Verify).

Once that run works, add the other cases: with up to about 10, `eval create` each; with more, in one script. Append to
the set's file under `evals/rule/eval-sets/` one data point per case, copying the fields of the first (new id, name,
inputs, expected output, also under each evaluator's id in `evaluationCriterias`, timestamps). `eval list --set
<SET_NAME>` only lists them: the run is the first check against the `.dmn`. A point whose result is `workloadFailed` or
an input-type error is a problem with the set, not the rule: make that point again with `eval create`. The set stays in
the project; later edits treat it like any other set (delete and create through the CLI).

`runs results` gives each case's `Score` and `Error`, no actual output. A case passes at `Score` 1. For a failing
case read `actual` from one `debug` of it, then its trace (`traces spans get <TRACE_ID>`) rather than a second run. Show
the results in the summary as a table of case, expected and actual (a passing case's `actual` is its `expected`: the run
returns no actual output, so this records the match, not an observation); write no results file. A case that was not
run is not a pass. After each fix, re-run only the failing cases with `debug` (more than 3 failing: the set instead);
after the last fix run every case once before you report. After 3 rounds of fixes with failures left, stop and list
the failing cases (SKILL.md rule 7).
Run the cases yourself, one after another; do not start separate agents to run them.
<!--skill-flavor:extraction-run-cases:end-->
