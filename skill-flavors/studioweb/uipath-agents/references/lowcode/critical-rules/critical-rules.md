<!--skill-flavor:solution-must-exist:start-->
10. **While a Studio Web solution is open, it is the only solution** — never create another. When none is open (Autopilot's homepage instructions say so), open or create one first: `/uipath:uipath-solution` § When No Solution Is Open. Scaffold agents into it with `uip agent init "<AgentName>"` from `/solution`.
<!--skill-flavor:solution-must-exist:end-->

<!--skill-flavor:flow-sdk-inline-agent-refresh-rule:start-->
21. **Inline-in-flow agents are authored by the `uipath-maestro-flow` skill.** It writes one `inlineAgent({...})` step, and `compile` emits the node, its edges and the `agent.json` sidecar — see [inline-agent.md](../../../../uipath-maestro-flow/references/inline-agent.md). Never hand-edit `bindings_v2.json`.
<!--skill-flavor:flow-sdk-inline-agent-refresh-rule:end-->

<!--skill-flavor:solution-resources-refresh:start-->
7. **Never run `uip solution resources refresh` in Studio Web; declare each tenant resource with `uip solution resources add`.** Studio Web keeps no `.uipx` on disk, so refresh always fails with `no .uipx manifest` and imports nothing. After `uip agent refresh` and `uip agent validate`, add every Orchestrator resource the agent uses (its Integration Service connections, memory spaces, indexes, external processes) that `uip solution resources list --source local --output json` does not list yet:
   - a connection: `uip solution resources add --source remote --kind Connection --cloud-key <ConnectionId> --output json`
   - any other kind: `uip solution resources add --source remote --kind <Kind> --name "<Name>" --folder-path "<Folder>" --output json` (for example `--kind MemorySpace`)

   Then list the local resources again and confirm each one is there. A resource the solution does not declare stays unresolved when the solution is deployed.
<!--skill-flavor:solution-resources-refresh:end-->

<!--skill-flavor:process-tool-solution-files-rule:start-->
13. **Process tools require solution-level resource files and `debug_overwrites.json`.** Whether local or external, you need the agent-level `resources/{ToolName}/resource.json`, solution-level files under `resources/solution_folder/`, AND a `userProfile/<userId>/debug_overwrites.json` for folder resolution. In Studio Web the host registers the agent project in the open solution when `uip agent init` creates it, and there is no resource refresh: declare each tenant resource the tool uses with `uip solution resources add` (see "Never run `uip solution resources refresh` in Studio Web" below). Without these, Studio Web will show "resource is missing in this environment". See [capabilities/process/solution-files.md](../capabilities/process/solution-files.md).
<!--skill-flavor:process-tool-solution-files-rule:end-->
