# UiPath Source Guide

How a UiPath project or solution is read, and what its parts become. Signals per artifact type: [uipath-rpa-signals-guide.md](uipath-rpa-signals-guide.md) (XAML, coded C#, project settings, test projects) and [uipath-non-rpa-signals-guide.md](uipath-non-rpa-signals-guide.md) (Flow, BPMN, case, agents, API workflow, function, coded app).

## Reading the Project

- **Order:** the manifest and README, the project's activity defaults (`.settings/Release/`), the workflows in call order from each entry point, those no entry point reaches (some may run through a call computed at run time), then every other file.
- **A `.xaml` and a `.flow` are read in the copy a command writes into `<WORK_DIR>`**, under the file's own path. For a source of one file, `<SOURCE_ROOT>` is its folder. Where `node` does not run, read the files as they stand. A finding cites the line of the source file, not of its copy.
- **A `.xaml`'s copy** keeps every activity, property, annotation and expression, nested by indentation. It drops designer data, cached connector schemas, closing tags and the wrappers around bodies and arguments, and shows a connector activity's `Configuration` decoded: its connector, object, operation, path and page size.

  ```bash
  node -e 'const fs=require(`fs`),p=require(`path`),z=require(`zlib`),[,s,o]=process.argv,call=(m,c)=>{try{const d=JSON.parse(z.gunzipSync(Buffer.from(c,`base64`)));delete d.FieldsContainer;return ` Configuration=`+JSON.stringify(d)}catch{return ` Configuration=(not readable)`}};for(const f of fs.readdirSync(s,{recursive:true}))if(/\.xaml$/i.test(f)&&!/(^|[\\/])\.local[\\/]/.test(f)){const t=p.join(o,f);fs.mkdirSync(p.dirname(t),{recursive:true});fs.writeFileSync(t,(fs.readFileSync(p.join(s,f),`utf8`)+`\n`).replace(/^[ \t]*<(TextExpression\.(?:Namespaces|References)ForImplementation|sap:WorkflowViewStateService\.ViewState|sap2010:WorkflowViewState\.ViewStateManager|[a-z]+:BusinessEntity\.(?:SearchableFields|EntityMetadata)|[a-z]+:OperationEntityField\.EnumValues)>[^]*?<\/\1>[ \t]*\r?\n/gm,``).replace(/^ *<(?:\/[^>]*|[a-z]+:OperationEntityField [^>]*\/|\/?(?:[a-z0-9]+:)?(?:ActivityAction|ActivityFunc|x:Members)(?: [^>]*)?|(?:[a-z0-9]+:)?(?:[A-Za-z]+\.(?:Variables|Activities)|Assign(?:Operation)?\.(?:To|Value)|Activity(?:Action|Func)\.(?:Argument|Handler)|InvokeWorkflowFile\.Arguments|[A-Za-z]+\.Body(?=> *\r?\n *<(?:[a-z0-9]+:)?ActivityAction)))> *\r?\n/gm,``).replace(/ (?:sap:VirtualizedContainerService\.HintSize|sap2010:WorkflowViewState\.IdRef)=\x22[^\x22]*\x22| [\w.:]+=\x22\{x:Null\}\x22| xmlns(?::\w+)?=\x22(?:http|clr-namespace:(?:System|Microsoft))[^\x22]*\x22|<\/(?:In|Out|InOut)Argument>/g,``).replace(/ Configuration=\x22(H4sI[^\x22]*)\x22/g,call).replace(/<((?:In|Out|InOut)Argument) x:TypeArguments=\x22[^\x22]*\x22(?! x:Key)/g,`<$1`).replace(/^( +)\1(?= ?<)/gm,`$1`))}' "<SOURCE_ROOT>" "<WORK_DIR>"
  ```

- **A `.flow`'s copy**, `<NAME>.flow.txt`, has one line per node, edge, variable and binding, a subflow's under its id, without the node-type manifests and the layout. `unset, so default` holds the inputs a node leaves out, with the defaults of its type, which run; `model` is what a node type of this solution or a connector calls.

  ```bash
  node -e 'const fs=require(`fs`),p=require(`path`),[,s,o]=process.argv;for(const n of fs.readdirSync(s,{recursive:true}))if(/\.flow$/i.test(n)&&fs.statSync(p.join(s,n)).isFile()&&!/(^|[\\/])(\.local|node_modules)[\\/]/.test(n)){const f=JSON.parse(fs.readFileSync(p.join(s,n),`utf8`)),out=[],put=(k,v)=>out.push(k+` `+JSON.stringify(v)),all=[f,...Object.values(f.subflows||{})].flatMap(x=>x.nodes||[]),own=new Set(all.filter(x=>x.model).map(x=>x.type)),types=new Map((f.definitions||[]).map(x=>[x.nodeType,x])),walk=(x,at)=>{for(const {ui,...a} of x.nodes||[]){const t=types.get(a.type)||{},u=Object.entries(t.inputDefaults||{}).filter(([k])=>a.inputs?.[k]===undefined);put(at+`node`,a);if(u.length)put(at+`  unset, so default`,Object.fromEntries(u));if(t.model&&!own.has(a.type))put(at+`  model`,t.model)}for(const k in x)if(![`nodes`,`definitions`,`layout`,`subflows`].includes(k))for(const v of [x[k]].flat())put(at+k,v);for(const [k,v] of Object.entries(x.subflows||{})){out.push(at+`subflow `+k);walk(v,at+`  `)}};walk(f,``);const t=p.join(o,n+`.txt`);fs.mkdirSync(p.dirname(t),{recursive:true});fs.writeFileSync(t,out.join(`\n`))}' "<SOURCE_ROOT>" "<WORK_DIR>"
  ```

- **A workbook** goes into `<WORK_DIR>` as text by a short script of your own: each sheet's name, then one line per row. A sheet or a data file too long to scan is read by its header, its first rows and its row count, and by the rows a rule or a table of the genome rests on.

- **No behaviour:** view state, namespace lists, cached connector schemas, images, designer ids, generated code (`.codedworkflows/`, `.app/`, `CodedWorkflow.cs`, `ConnectionsManager.cs`, `caseplan.case.bpmn` and their like), a flow's node-type manifests but for those defaults, and each node's standard result and error outputs, a builder file (`*.flow.ts`) beside the file it compiles to, lock files, packages (`.nupkg`), a `LICENSE`, `placeholder.txt`, the framework template's `Documentation/`, the `package` and `app` records of a solution, what a `process` record repeats of its project, unit tests beside a project's code, and the folders `.agent/`, `.agent-builder/`, `.claude/` (but for `rules/project-context.md`), `.flow-sdk/`, `.local/`, `.storage/`, `.tmh/`, `.screenshots/`, `.project/`, `node_modules/`, `dist/`, `.venv/`, `__pycache__/`, `userProfile/`, `bin/`, `obj/` and `Exceptions_Screenshots/`. `.objects/` gives names only, in each node's `.metadata`.
- **A secret's value** is never copied into a genome or a message, from a comment, an annotation or typed text neither.
- **A property the file does not set** takes the project's default in `.settings/Release/`, else the activity's own. Where the run's course turns on the activity's own default (whether a failed check stops the run, how often and how long a step tries, what a missing file does), read it in the package documentation `uipath-rpa` provides, on the page for the form the source uses: a coded call and the activity of the same name can have different defaults.

The Object Repository's names give Target Applications and the Source Map's counts, never a descriptor. `AGENTS.md`, `README.md` and `.claude/rules/project-context.md` are the author's intent: verify each claim against the code before use, and write one the code contradicts as a `Resource discrepancies` row.

## Detection

| Signal | Meaning |
|---|---|
| `<Name>.uipx` in the root | UiPath **solution**: process genome, components from its projects, a folder with a manifest of its own that the solution does not list included; a listed project outside the root is not read: ask for it as for a missing callee |
| Several sibling folders each with `project.json` / `project.uiproj` and no `.uipx` | Loose multi-project bundle: treat as a solution, flagged `*[Inferred]*` in Deployment |
| A single `project.json` (RPA) or `project.uiproj` (Flow, BPMN, Case, Api, Agent, AppV2) | One **component**, except a test project holding several test-case groups (§ Component Detection) |
| Only `.xaml` / `.cs` files, or one such file, no manifest | RPA project with missing metadata: extract, name and settings `*[Inferred]*` |

A coded app project that holds only its project files (`project.uiproj`, `webAppManifest.json`) is built from source elsewhere in the repository and copied at build into its bundle path (`webAppManifest.json` `config.bundlePath`, default `source/dist`): read the folder the repository's build script or readme names.

## Component Detection

| Marker | Component Type | Skill |
|---|---|---|
| `project.json` with `.xaml` and/or `[Workflow]` `.cs` (`.uipx` Type `Process`, `Library`, `Test`) | RPA process / library | `uipath-rpa`, which owns both XAML and coded workflows |
| `project.uiproj` + `.flow` (`.uipx` Type `Flow`) | Flow | `uipath-maestro-flow` |
| `project.uiproj` + `.bpmn` (`.uipx` Type `ProcessOrchestration`) | BPMN process | `uipath-maestro-bpmn` |
| `caseplan.case` / `caseplan.json` | Case plan | `uipath-maestro-case` |
| `agent.json` `"type": "lowCode"` with `resources/*/resource.json` (`.uipx` Type `Agent`) | Low-code agent | `uipath-agents` |
| `pyproject.toml` with `langgraph.json` / `llama_index.json` / `openai_agents.json` | Coded agent | `uipath-agents` |
| `Workflow.json` with `document.dsl` (`.uipx` Type `Api`) | API workflow | `uipath-api-workflow` |
| `uipath.json` with a `functions` map (Python with `pyproject.toml`, JS/TS with `package.json`) | Coded Function | `uipath-functions` |
| `project.uiproj` `ProjectType: "AppV2"`, or `package.json` depending on `@uipath/uipath-typescript` or `@uipath/coded-action-app` with `webAppManifest.json` or `.uipath/app.config.json` | Coded app (Web or Action per `webAppManifest.json` `config.isActionApp`) | `uipath-coded-apps` |
| `element.json` + `element-metadata.json` | Custom connector | `uipath-connector-builder` |
| A taxonomy file the repository builds an IXP model from, with its `resources/solution_folder/ixpDeployment/<name>.json` record or with the script or steps that create the project from it | IXP model (extraction or classification) | `uipath-ixp` |

**IXP model.** The taxonomy is the model's source: its fields, groups and instructions, read whole; a creation script's calls (project, data types, fields, groups, model settings) are its build, read with it. A field whose data type has a pre-trained model returns that type's fixed normalized format, which no instruction changes, so the genome states that format as the field's output, never the page's printed form (`uipath-ixp` names those types and their formats). A deployment record without a taxonomy is the deployed model's Platform Dependencies row.

**Shared code its consumers take without a package feed** is one library component that the rebuild delivers the same way ([genome-format-guide.md § Two Levels](../shared/genome-format-guide.md) rule 6), read once from its source folder: a folder of modules a script copies into each consumer project before it packs, or into the package each one packs (the copies ignored by the repository, so the export holds the source folder only), or a folder a consumer imports by a path its own build resolves (a path dependency, a relative import). Then:

- each consumer's import of it is a call to it;
- an import inside it resolves where the route delivers its modules: a relative path counted from the copied layout, never from the source folder;
- a copy the export does hold is never read as the consumer's own code;
- the Source Map names the script or the path that delivers it.

**A test project** (`.uipx` Type `Test`, `[TestCase]`-only `.cs`, `designOptions.outputType: Tests`) beside the projects it tests is evidence, not a component: record "test coverage present" in the Source Map and use its assertions for acceptance criteria. When the source holds only test projects, the suite is what the genome documents: its test-case groups are test components, and its execution template with the helpers the cases share is one shared component of the same project ([genome-component-kinds-guide.md § Test Suites](../shared/genome-component-kinds-guide.md#test-suites); signals: [uipath-rpa-signals-guide.md § Signals — Test projects](uipath-rpa-signals-guide.md)).

## Target Resolution

1. **Activity → application**, by its package: `UiPath.MicrosoftOffice365.Activities.Mail` → Outlook / Office 365; `UiPath.GSuite.Activities` → Gmail / Google Workspace; `UiPath.Excel.Activities` → Excel; `UiPath.Database.Activities` → the database named in the connection string; `UiPath.UIAutomation.Activities` → the application the target's name, window selector or Object Repository screen names; `UiPath.PDF.Activities`, `UiPath.IntelligentOCR.Activities`, `UiPath.DocumentUnderstanding.*` → Document Understanding; `UiPath.Persistence.Activities` → Action Center; `UiPath.Web.Activities` → the REST endpoint's host.
2. **Connector key → service:** strip the `uipath-` prefix and use the vendor's name (`uipath-salesforce-sfdc` → Salesforce, `uipath-microsoft-outlook365` → Outlook).
3. **A `ConnectionId` alone** → `bindings_v2.json` `resources[resource=connection].metadata.connector`; absent there, the activity's package decides; still unknown, "Integration Service connector *[Inferred]*" in the Source Map's notes and the best-guess service in the body.
4. **Process references** (`releaseKey`, `processName`, `resourceKey`, `referenceKey`) → the component whose project has that name in the same solution; otherwise an external dependency, `Deployed process: <name>` in Platform Dependencies.
5. **Orchestrator folders** → the Source Map's deployed-state row, and beside the name of a resource that lives in another folder than the process's own; never a Target Application.

## Call Graph Rules

1. Entry point: `project.json` `main` and `entryPoints[]`; the `.flow` trigger node with `isDefaultEntryPoint`; BPMN `startEvent`; the case trigger node; the `langgraph.json` graph; `Workflow.json` root `do[]`; `uipath.json` `functions`.
2. Edges inside a component: `InvokeWorkflowFile`, `workflows.<Name>()` (the workflow's file name without extension, whatever its class is called), a call of an installed library's workflow, `core.subflow`, BPMN `callActivity`, case sub-stages. Order siblings top to bottom (Sequence), left to right (Flowchart), by `edges[]` order (Flow), by `sequenceFlow` order (BPMN).
3. Edges across components (handoffs): flow resource nodes; BPMN `uipath:type` values that start a job or agent; case task types `process` / `rpa` / `agent` / `api-workflow` / `action`; agent tools with `type` `process` / `api` / `agent`; `sdk.processes.invoke`; `InvokeProcess` / `StartJob` / `RunJob` activities and their `system.` calls; queue producers and consumers sharing a queue name; an Action Center task and the coded app that renders it. The call names the mechanism: `InvokeProcess` an Invoke Process; `StartJob` a start job not waited for; `RunJob` a start job waited for, unless its `ExecutionMode` is `None` (`doNotWait: true` in code).
4. No entry point declared: a `Library`'s public workflows are independent capabilities, listed as separate steps; a `Process` without `main` starts at `Main.xaml` / `Main.cs` by convention, else alphabetically with `*[Inferred]*`.
5. Workflows no entry point reaches are unused parts, but for one a call computed at run time may run ([extract-guide.md](extract-guide.md) Step 3) and the one `runtimeOptions.exceptionHandlerWorkflow` of `project.json` names, which the runtime calls on a fault, with what it calls.
6. Test project: the execution template invokes every registered case through its placeholder, so its steps are shared steps of every case. A workflow belongs to the component whose folder holds it; a call from another component's case is a cross-component edge, never a copy of the callee.
7. REFramework: the Workflow starts at the per-item process workflow and adds the once-per-run and at-the-end workflows as steps of their own ([uipath-rpa-signals-guide.md § REFramework projects](uipath-rpa-signals-guide.md)).

## Expression Translation

`project.json`'s `expressionLanguage` decides the operators: VisualBasic `AndAlso`, `OrElse`, `&`, `=`, `<>`, `Not`; CSharp `&&`, `||`, `+`, `==`, `!=`, `!`. Flow, BPMN and API workflow expressions are JavaScript; BPMN predicates are `=`-prefixed, case conditions `=js:`-prefixed. Translate with the table in [genome-format-guide.md § Business Rules](../shared/genome-format-guide.md). `DateTime.Now.AddDays(-30)` style arithmetic → "more than 30 days old". String concatenation → describe the resulting text. The text is what sits inside the quotes: in `"exists for "  + name` the second space stands between the closing quote and the operator, so it is code, and the logged text has one space.

## Platform Resources

| Where | Resource rows |
|---|---|
| `bindings_v2.json` `resources[]` (`resource`: `process`, `queue`, `asset`, `bucket`, `connection`, `app`, `index`, `mcpServer`, `Entity`; `key`; `value.*.defaultValue`; `metadata.connector`); a coded agent's `bindings.json`, a different file with a different reader, both present in some projects | One Platform Dependencies row each, under its default name; its default folder in the Source Map's deployed-state row |
| `.flow` top-level `bindings[]` | Processes, agents, API workflows invoked; folders |
| Queue, asset, credential, bucket and process activities; `.cs` `system.` calls | Queues, assets, credentials, buckets, processes |
| `project.json` `dependencies` published from another automation project; feeds in the project's `NuGet.config` | One row per library: package, version, feed. Steps describe the library workflows they call by behaviour, from their arguments; a library's bodies are read only when its project is given as a related resource |
| Assets a REFramework configuration lists | One row per asset name; Credential when the configuration's description or the consuming activity says so, otherwise Text |
| BPMN `<uipath:context>` inputs (`folderPath`, `releaseKey`, `appId`, `connection`) | Processes, HITL apps, connections |
| `entry-points.json` | Interface inputs and outputs per component |
| `resources/solution_folder/`: the solution's resource records, provisioned at deploy | One row per `connection`, `bucket`, `asset`, `queue` or `entity` record, its settings as source values (a connection's connector and its deploy-time sign-in mode, `authenticationType`; a bucket's description). A record no binding names, and a setting no binding holds, is the solution's own |
| `.flow` scheduled and connector trigger nodes, BPMN start event types, case trigger `serviceType`, `bindings_v2.json` `HttpTrigger` | Platform Dependencies → Triggers; Deployment → Entry points |

A package runs as Orchestrator processes, whose settings override the package's: [uipath-deployed-state-guide.md](uipath-deployed-state-guide.md). When it is not read, Platform Dependencies and Deployment come from the package, a trigger the package does not hold is `*[Inferred]*`, and the Source Map's deployed-state row says it was not read.

## Provenance

What the Source Map rows of [extracted-genome-guide.md § Source Map](../shared/extracted-genome-guide.md) carry for a UiPath source:

| Identity of | Carried as |
|---|---|
| The source | Project path, `projectId`, version; a solution's `.uipx` `SolutionId` with each project's `projectId`; the repository commit when the project sits in one |
| A workflow step | The workflow's project-relative path — unique in a project, and the workflow's path in the rebuild; a solution prefixes the project folder: `` `Folder/Workflow.xaml` `` in the step table's Source objects cell |
| A test case | Its path plus `testCaseId`, `` `Tests/Case.xaml` (<testCaseId>) ``; a checkpoint inside it by its activity `IdRef`, read from the source file |
| A step's data set | The data variation file's project-relative path, `` `.variations/<Case>.json` ``, in the step table's Data sets cell |
| Inventory | Workflows per artifact type, test cases, data files and rows, Object Repository applications, screens and elements, accounts |
| Deployed state | The folder and the date read; per process its package version, runtime and triggers, and each binding override with the package value it replaces; the other processes read, and each name another package builds from an expression; or "not read" |
| Runtime | The job-history window: per process the runs, the faults grouped by message and step, the durations; an entry point with no run named |

## Framework Pitfalls

1. A flow resource node carries no `model`; the resource is in `definitions[]` and `bindings[]`. BPMN `uipath:type` decides what a task does; the element name (`serviceTask`) is a hint. A low-code agent's tools are files under `resources/`, not in `agent.json`. An API workflow HTTP task's real verb and URL are in `with.bodyParameters`.
2. A `DisplayName` is a hint the author may have copied with the activity: a branch named after a sibling's test ("check if vendor form" on a test of another field) describes the sibling. The condition decides what the step does, and a container with no name (an `If` around a whole file) can hold its structure.
3. The connection and folder names a connector activity shows are the ones it was designed with; the deployed process's overrides decide what runs.
4. A value a deploy file asks for — an external application's client id and scope in a deploy manifest, a variable a pipeline sets — configures the deployment, not the automation. When no code reads it, the genome states what the code does, a sign-in the code never makes written as none, and the value is a setting each deployment makes ([process-genome-sections-guide.md § Deployment (process)](../shared/process-genome-sections-guide.md)): never a Configuration Question, Platform Dependency or Interface entry.
