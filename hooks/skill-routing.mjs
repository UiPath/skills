// Claude Code may omit descriptions when the full plugin exceeds its listing budget.
// Keep this directory static so startup never reads a prompt or scans a workspace.
if (process.env.CLAUDE_PLUGIN_ROOT && !process.env.PLUGIN_ROOT) {
  const additionalContext = `For UiPath tasks only, invoke the available skill that best matches the user's goal before searching for project files, even in an empty workspace. Skip unrelated requests.
uipath-a2a-agents: register external A2A agents in Agent Gateway
uipath-activity-migrator: migrate Windows-Legacy RPA to modern activities
uipath-admin: identities, groups, roles, OAuth apps and tenant settings
uipath-agents: build coded or low-code agents, Agent Builder, agent.json
uipath-aops: StudioAdmin source control and CI/CD pipelines
uipath-api-workflow: author and run JSON API workflows, Workflow.json
uipath-automationhub: read or publish business processes in Automation Hub
uipath-bundles: Orchestrator knowledge and skill bundles
uipath-coded-apps: React web apps and Action Apps
uipath-connector-builder: author Integration Service connectors, element.json
uipath-documents: digitize files, OCR and schema-based extraction
uipath-extension: Maestro community node gates, adoption of functions as nodes, publishing and index submissions, even without a node manifest
uipath-feedback: file UiPath bugs and suggestions
uipath-functions: standalone coded functions in Python, TypeScript or JavaScript
uipath-genome: build or migrate from an existing automation genome
uipath-governance: author and enforce policies
uipath-human-in-the-loop: author approval gates, escalations and HITL nodes
uipath-insights: historical job metrics, queue SLAs and performance
uipath-ixp: Document Understanding projects, taxonomies and model training
uipath-maestro-bpmn: orchestrate BPMN processes, .bpmn and .bpmn.ts
uipath-maestro-case: case management plans, .case.ts and caseplan.json
uipath-maestro-flow: author .flow and .flow.ts workflows and wire nodes
uipath-mcp-servers: manage Agent Gateway MCP servers and tools
uipath-mobile: Android and iOS automation via Appium
uipath-ontology: Data Fabric ontology models, OWL and SHACL
uipath-planner: design solutions, PDD to SDD, write or edit genomes
uipath-platform: uip CLI setup, Cloud APIs, auth, Orchestrator jobs, queues, Data Fabric and Integration Service connections
uipath-process-mining: turn event logs into process apps
uipath-review: read-only quality audits of UiPath projects
uipath-rpa: build and debug Studio workflows, .xaml and coded .cs
uipath-rules: DMN business rules and FEEL expressions
uipath-solution: package and deploy solutions, .uipx
uipath-tasks: list, assign and complete Action Center tasks
uipath-test: Test Manager cases, sets, executions and defects
uipath-troubleshoot: diagnose root causes of unexpected runtime behavior
uipath-vertical-solutions: deploy industry packages with uip vss`;
  console.log(JSON.stringify({ hookSpecificOutput: { hookEventName: "SessionStart", additionalContext } }));
}
