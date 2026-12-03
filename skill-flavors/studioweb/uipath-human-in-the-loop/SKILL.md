<!--skill-flavor:flow-sdk-hitl-stop:start-->
**Flow surface (a `.flow.ts`, a `.flow`, or a new flow) — the default: stop here.** Load the `uipath-maestro-flow` skill now and make the whole edit with it, starting at its [authoring workflow](../uipath-maestro-flow/references/author.md): its pattern table picks a guide before `hitl(...)` is written. It authors `<Name>.flow.ts` — decompiling an existing `.flow` first, even one with no `.flow.ts` — and compiles. Read no further in this skill for a Flow request, except Step 5's Action App setup (scaffold the app, write solution resources) when the request names a new or deployed app; the node itself always comes from that skill. If `uipath-maestro-flow` is not available, tell the user it is needed to add a human task to a Flow, and stop. Never read or hand-edit the compiled `.flow`; the next `compile` overwrites it. Steps 2–6 below cover the Low-Code Agent surface; Case and Maestro have their own stops below.

<!--skill-flavor:flow-sdk-hitl-stop:end-->
<!--skill-flavor:flow-project-creation:start-->
**If no `.flow` file exists and the surface is Flow**, create the Flow project with the `CreateProjects` tool.
<!--skill-flavor:flow-project-creation:end-->
