<!--skill-flavor:solution-verb-probe:start-->
- **Never create a solution while one is open.** Studio Web works on one open solution, already scaffolded as the workspace root (`/solution`); never create another. When none is open (Autopilot's homepage instructions say so), open or create one first: `/uipath:uipath-solution` § When No Solution Is Open. `uip agent init "<AgentName>"` creates the agent project inside it at `/solution/<AgentName>/`. The CLI is post-rename: `uip solution deploy run` takes `--parent-folder-path` / `--parent-folder-key`.
<!--skill-flavor:solution-verb-probe:end-->
<!--skill-flavor:runtime-evaluators-route:start-->

<!--skill-flavor:runtime-evaluators-route:end-->
