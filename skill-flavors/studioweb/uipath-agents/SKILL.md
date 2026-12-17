<!--skill-flavor:solution-verb-probe:start-->
- **Never create a solution while one is open.** The open solution is already scaffolded as the workspace root (`/solution`). When none is open (Autopilot's homepage instructions say so), open or create one, then end your turn: `/uipath:uipath-solution` § When No Solution Is Open. `uip agent init "<AgentName>"` creates the agent project inside the open solution at `/solution/<AgentName>/`. The CLI is post-rename: `uip solution deploy run` takes `--parent-folder-path` / `--parent-folder-key`.
<!--skill-flavor:solution-verb-probe:end-->
<!--skill-flavor:runtime-evaluators-route:start-->

<!--skill-flavor:runtime-evaluators-route:end-->
