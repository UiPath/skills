<!--skill-flavor:process-genome-solution:start-->
1. While a solution is open, it is the workspace root (`/solution`); never create a solution while one is open. When none is open (Autopilot's homepage instructions say so), open or create one, then end your turn: `/uipath:uipath-solution` § When No Solution Is Open. Record `/solution` as `SOLUTION_DIR`. When the Deployment names several solutions, `/solution` takes the first, and the report lists each other solution with its projects for the user to create as a solution of its own.
2. Each non-test component of that solution becomes one project inside it: create it through its owning skill with that component's scaffolding answers, from `/solution`, using the creation step that skill gives. The host registers every project it creates, so no registration command applies — `uip solution projects add` is Node-CLI-only. Studio Web cannot create function projects; a component owned by `uipath-functions` is listed in the report for the user to create with the local CLI.
<!--skill-flavor:process-genome-solution:end-->

<!--skill-flavor:process-genome-test-project:start-->
3. **All test components share one test project** ([genome-reading-guide.md § Two Levels](genome-reading-guide.md) rule 1). Create `<ProcessName>.Tests` once through `uipath-rpa`'s test-project creation step inside `/solution`, where the host registers it and seeds its own scaffold — no template applies here — and give every test component the same `PROJECT_DIR`: its test cases and data files in a folder named after it (`<ComponentSlug>/`), or at their source objects' paths when the run keeps the source's shape ([source-migration-guide.md § Source steps that are not UI actions](source-migration-guide.md)). The test cases, their failure capture and cleanup, and the shared configuration are authored where the owning skill's Studio Web scope sends RPA authoring.
<!--skill-flavor:process-genome-test-project:end-->

<!--skill-flavor:process-genome-pack:start-->
The host keeps the open solution's resources in sync and packages it only when it is published (`uip solution publish`, the user's call): resource refresh and pack, the dry run included, are Node-CLI-only. Validate and build per project are the last local gate.
<!--skill-flavor:process-genome-pack:end-->
