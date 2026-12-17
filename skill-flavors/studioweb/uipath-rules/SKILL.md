<!--skill-flavor:scaffold:start-->
```bash
uip rules init '<RULE_NAME>'
```

Run `init` from `/solution`, the Studio Web solution the user has open; never create a solution while one is open. When none is open (Autopilot's homepage instructions say so), open or create one, then end your turn: `/uipath:uipath-solution` § When No Solution Is Open. Studio Web creates the project in the open solution at `/solution/<RULE_NAME>/`. The intercepted command prints plain text; `--output json` is ignored. The rule is the one `.dmn` file in the project folder. After `init` creates the project, the scaffolded table is a placeholder; step 3 replaces it. The **table** is the placeholder — not the root element, and not its `extensionElements`, which already carry the right authoring surface. When `init` fails with `a project named "<RULE_NAME>" already exists in the open solution`, that project's rule is the user's, whatever the message says to do next: Critical Rule 11 applies.
<!--skill-flavor:scaffold:end-->
<!--skill-flavor:verify:start-->
```bash
uip rules debug '<RULE_NAME>' --inputs '<INPUTS_JSON>'
```

`<RULE_NAME>` is a project name in the open solution, not a path. Debug runs the rule saved in the open solution, so there is no pack or upload step. Always pass `--inputs`: the input values as inline JSON, one object keyed by input-argument name; `@file` is not supported. The output is plain text, not JSON: the status, `Trace ID: <id>` when one was found, the run logs and the execution trace. Exit 1 means `Faulted` or `Failed`. Compare every decision's outputs with the expected values. On a mismatch, read the trace:

```bash
uip traces spans get <TRACE_ID> --output json
```

`<TRACE_ID>` is the `Trace ID` the output prints. The trace shows which rules fired. Without a `Trace ID`, compare the inputs against each row by hand.
<!--skill-flavor:verify:end-->
