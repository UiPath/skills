<!--skill-flavor:cg-discover:start-->
Discovering what exists: run the `solution resources list` below without `--search`. If it lists no index, ask the user for the index name.
<!--skill-flavor:cg-discover:end-->

<!--skill-flavor:cg-bridge:start-->
Studio Web has no Python environment, so the `uip context-grounding` bridge
does not run here. Evidence that the index grounded the answer comes from a
real run ([operate.md](operate.md)).
<!--skill-flavor:cg-bridge:end-->

<!--skill-flavor:guardrail-sdk-version:start-->
**Needs an SDK whose `dist/api-index.md` lists `BuiltinGuardrailBuilders`.**
Check that `dist/api-index.md` of the SDK that Studio Web ships lists it. If
not, write each rail as a plain object (below) with an `id`, use no `escalate`,
and tell the user: older SDKs do not export `guardrails`, and Studio Web owns
the SDK copy.
<!--skill-flavor:guardrail-sdk-version:end-->
