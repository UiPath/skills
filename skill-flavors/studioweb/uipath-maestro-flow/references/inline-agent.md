<!--skill-flavor:cg-discover:start-->
Discovering what exists: run the `solution resources list` below without `--search`. If it lists no index, ask the user for the index name.
<!--skill-flavor:cg-discover:end-->

<!--skill-flavor:cg-bridge:start-->
Studio Web has no Python environment, so the `uip context-grounding` bridge
does not run here. Evidence that the index grounded the answer comes from a
real run ([operate.md](operate.md)).
<!--skill-flavor:cg-bridge:end-->

<!--skill-flavor:advanced-harness-sdk-version:start-->
**`mode` on `conversationalAgent` needs an `@uipath/maestro-builder-sdk` that has it;** `mode` on `inlineAgent` needs no upgrade. Studio Web ships its own SDK: check that `grep -rlw FLOW_AGENT_MODE_UNKNOWN` on that SDK's `dist` finds a file. If not, leave `mode` off `conversationalAgent`, because that SDK refuses it at compile (`FLOW_UNKNOWN_OPTION`), and tell the user advanced mode on a conversational agent cannot be set with Studio Web's SDK yet.

**Guardrails on an advanced `inlineAgent` need an SDK whose `check` allows them.** If `grep -rlw FLOW_AGENT_ADVANCED_GUARDRAILS` on that `dist` finds a file, leave `guardrails` off and tell the user Studio Web's SDK cannot author guardrails on an advanced agent yet.
<!--skill-flavor:advanced-harness-sdk-version:end-->
