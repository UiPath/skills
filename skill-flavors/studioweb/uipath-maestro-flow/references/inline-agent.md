<!--skill-flavor:cg-discover:start-->
Discovering what exists: run the `solution resources list` below without `--search`. If it lists no index, ask the user for the index name.
<!--skill-flavor:cg-discover:end-->

<!--skill-flavor:cg-bridge:start-->
Studio Web has no Python environment, so the `uip context-grounding` bridge
does not run here. Evidence that the index grounded the answer comes from a
real run ([operate.md](operate.md)).
<!--skill-flavor:cg-bridge:end-->

<!--skill-flavor:advanced-harness-sdk-version:start-->
**`builtInTools` and the advanced-harness `check` codes need `@uipath/maestro-builder-sdk` 6.130.0 or later.** Studio Web ships its own SDK: check that `grep -rlw builtInTools` on that SDK's `dist` finds a file. If not, do not give `builtInTools`: an older SDK refuses it at compile (`FLOW_UNKNOWN_OPTION`) and does not report guardrails on an advanced agent.
<!--skill-flavor:advanced-harness-sdk-version:end-->
