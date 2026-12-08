<!--skill-flavor:scaffold-step:start-->
1. **Scaffold** — `uip agent init "<AgentName>"` from the solution root (the intercepted command prints plain text; `--output json` is ignored) (`/solution`); Studio Web creates the project in the open solution at `/solution/<AgentName>/`. Never create a solution while one is open. When none is open (Autopilot's homepage instructions say so), open or create one first: `/uipath:uipath-solution` § When No Solution Is Open. Full walkthrough in [project-lifecycle.md](project-lifecycle.md) § End-to-End Example.
<!--skill-flavor:scaffold-step:end-->

<!--skill-flavor:quickstart-refresh-step:start-->
6. **Declare solution resources** — Studio Web has no resource refresh: add each tenant resource the agent uses (IS connections, memory spaces, indexes, processes, apps) with `uip solution resources add` ([Critical Rules](critical-rules/critical-rules.md), rule 7).
<!--skill-flavor:quickstart-refresh-step:end-->
