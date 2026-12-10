# Business Rules Inputs Guide

A rule's document inputs are its `inputData` whose `uipath:inputHints` holds `uipath:fromDocument`. Check them on the user's sample documents before building the solution that extracts them. Read `--help` of each command before its first run: it gives the flags and the output; a refusal's `Instructions` say what to change.

1. `uip rules inputs list --dmn <DMN_FILE> --from document --format taxonomy` prints each source document's Extract document node schema and input bindings.
2. `uip rules inputs extract --dmn <DMN_FILE> --file <SAMPLE_FILE> --output-dir <OUTPUT_DIR>` reads the samples, one billed run per source document. It waits up to 30 minutes for a run by default (`--timeout`): run it in the background.
3. Review each `null` value against the citations and the sample, then run the rule on the values with `uip rules debug`.

<!--skill-flavor:unknown-inputs-command:start-->
On `error: unknown command 'inputs'`, the installed CLI predates `uip rules inputs`: update it as the `unknown command 'rules'` row of the [Failure Modes Guide](failure-modes-guide.md) says, then retry.
<!--skill-flavor:unknown-inputs-command:end-->
