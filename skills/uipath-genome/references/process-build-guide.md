# Process Build Guide — a process genome's solution, projects and handoffs

Read before the first project is created, when the genome is a process genome ([execution-guide.md § 1.4](execution-guide.md)); whole or by the sections [rebuild-guide.md](rebuild-guide.md) and [new-automation-build-guide.md](new-automation-build-guide.md) name, when it is read from there; and § Retired and folded components in any genome whose Components Notes open `Retired:` or `Folded into`. Bare section numbers below are that guide's.

## Solution and projects

<!--skill-flavor:process-genome-solution:start-->
1. Create or reuse each solution the Deployment's packaging names, or one named after the process when it names none, without a dot in the name (`uip solution init` reads the text after a dot as an extension): `uip solution init "<NAME>" --output json` when none exists. Record each `SOLUTION_DIR`.
2. Each non-test component becomes one project inside the folder of the solution the packaging puts it in: create it through its owning skill with that component's scaffolding answers. A **process** created inside the solution folder is registered by its creation; a project created elsewhere is added to the solution per `uipath-solution`.
<!--skill-flavor:process-genome-solution:end-->
   A library component is placed as [library-build-guide.md § Placing a library](library-build-guide.md) states.
<!--skill-flavor:process-genome-test-project:start-->
3. **All test components share one test project** ([genome-reading-guide.md § Two Levels](genome-reading-guide.md) rule 1). Create `<ProcessName>.Tests` once through `uipath-rpa`'s test-project creation step, with the Test project template answer, register it once, and give every test component the same `PROJECT_DIR`: its test cases and data files in a folder named after it (`<ComponentSlug>/`), or at their source objects' paths when the run keeps the source's shape ([source-migration-guide.md § Source steps that are not UI actions](source-migration-guide.md)), plus, without the template, a shared `Config/` folder for the configuration workflow.
<!--skill-flavor:process-genome-test-project:end-->
4. Verify each solution with `uip solution projects list --output json` after all its components exist (libraries do not appear in it).
5. **A library is packed into a feed folder of the build,** one for all of its libraries and outside every project, before the projects that use it: publishing it to the tenant would be a deploy nobody has allowed. Its consumers install it from there by id and version: `uip rpa packages install` takes the folder from a JSON file (`[{"Url": "<FEED_DIR>"}]`), `uip rpa build` and `uip rpa pack` from a `NuGet.config`, each through `--nuget-sources-config-path`, and the solution's pack as `uipath-solution` says.

If the genome's Deployment section says "independent packages", skip the solution and treat each component as a standalone project.

A process genome is one solution, or the solutions its Deployment names, with one project per non-test component — a library the Library layout answer folds or one delivered without a feed, and a retired or folded component, excepted — and exactly one test project holding every test component, never one test project per business area.

## Retired and folded components

Every build, refactor, migration or plain build. A component whose Components row's Notes open `Retired:` gets no project. One whose Notes open `Folded into <writer>:` gets no project either: its steps are built in the writer's groups, after the writer's steps whose data they use (§ 2.1), the handoff between the two is not built (§ Wiring handoffs), and every output the folded component left is still written, by the writer. A component retired after its project was built is removed from the solution through `uipath-solution`, its folder moved out of the solution folder into the build's working folder, and the hand-off brought in line with the solution.

## Wiring handoffs

Implement every Handoffs row with the named mechanism: queue item (queue declared as a solution resource), library workflow call (the library consumed as a package, or its modules imported), Invoke Process of a sibling process, start job (waited for with its outputs read, or left, as the row says), Flow or BPMN invoke of a sibling component, Action Center task, file drop. Confirm each component's Interface matches the data the Handoffs row passes. A start job not waited for, called from a flow built with `uipath-maestro-flow`, cannot be built as the row says: that skill's RPA-workflow node waits for the job. It is put to the user when the groups are planned (§ 2.1), never found while wiring, as two stand-ins, each named with what it changes: the flow waits for the job, so its run lasts as long as the job and a job fault faults it (Recommended); or the flow adds a queue item without waiting and a queue trigger starts the job. Without an answer, and in an unattended run, neither is built: the design stays an open item, as § 2.2 states for what a skill cannot build as designed.

<!--skill-flavor:process-genome-pack:start-->
Then refresh each solution's resources and pack it per the `uipath-solution` skill; on failure follow that skill's diagnosis. Without a tenant login, resource refresh, publish and deploy are out of reach; that skill's pack dry run, resolving packages from the local feed when libraries come from it, still proves the solution packs and is the last local gate, and a failure there takes the same diagnosis as pack.
<!--skill-flavor:process-genome-pack:end-->

A build binds a queue, asset or bucket only where an activity names it literally, so one whose name a workflow reads from configuration or an argument, as the REFramework template reads its queue's, can be missing from the solution's resources once they are synced: compare the solution's resource list with Platform Dependencies and the store answers, and declare each missing resource a project reads under the configuration answers (§ 1.6) through the `uipath-solution` skill. A binding never carries the source tenant's id for a resource, such as a connection's in an event start or a connector call: it names the resource the solution declares for that Platform Dependencies row, which the deploy creates in the target tenant or links to one there. A bound connection is declared when the solution's resource list lacks it, whatever refresh reports for it.
