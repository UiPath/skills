# Business Rules Inputs Guide

A rule's document inputs are its `inputData` whose `uipath:inputHints` holds `uipath:fromDocument`; `uip rules extensions get` prints the schema those elements follow. Check them on the user's sample documents before building the solution that extracts them. Read `--help` of each command before its first run: it gives the flags and the output; a refusal's `Instructions` say what to change.

1. `uip rules inputs list --dmn <DMN_FILE> --from document --format taxonomy` prints an Extract document node schema and input bindings per source.
2. `uip rules inputs extract --dmn <DMN_FILE> --file <SAMPLE_FILE> --output-dir <OUTPUT_DIR>` reads the samples, one billed run per source.
3. Review each `null` value against the citations and the sample, then run the rule on the values with `uip rules debug`.

<!--skill-flavor:extract-wait:start-->
`inputs extract` waits up to 30 minutes for a run by default (`--timeout`): run it in the background.
<!--skill-flavor:extract-wait:end-->

When it stops waiting, the run keeps going: run the command again with `--run-id <RunId>` (the message names it) in place of `--file`, `--strategy` and `--prompt` to read its values back. Running it again with `--file` starts and bills a second run.

On `error: unknown command 'inputs'`, the CLI predates `uip rules inputs`: do what the `unknown command 'rules'` row of the [Failure Modes Guide](failure-modes-guide.md) says.
