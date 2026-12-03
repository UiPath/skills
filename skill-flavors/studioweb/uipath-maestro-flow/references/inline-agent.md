<!--skill-flavor:cg-discover:start-->
Discovering what exists: run the `solution resources list` below without `--search`. If it lists no index, ask the user for the index name.
<!--skill-flavor:cg-discover:end-->

<!--skill-flavor:cg-bridge:start-->
Studio Web has no Python environment, so the `uip context-grounding` bridge
does not run here. Evidence that the index grounded the answer comes from a
real run ([operate.md](operate.md)).
<!--skill-flavor:cg-bridge:end-->

<!--skill-flavor:advanced-harness-sdk-version:start-->
**`builtInTools`, `mode` on `conversationalAgent`, and the advanced-harness `check` codes need an `@uipath/maestro-builder-sdk` release later than 6.129.0.** Studio Web ships its own SDK: check that `grep -rlw builtInTools` on that SDK's `dist` finds a file. If not, do not give `builtInTools`, or `mode` on `conversationalAgent`: an older SDK refuses both at compile (`FLOW_UNKNOWN_OPTION`) and does not report guardrails on an advanced agent.
<!--skill-flavor:advanced-harness-sdk-version:end-->
