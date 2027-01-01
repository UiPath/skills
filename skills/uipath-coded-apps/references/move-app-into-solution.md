# Move a Standalone App into a Solution

Use this when a build that started as a standalone coded app gets another UiPath project (a function backend, a flow, an agent) and the user wants all of them in one solution.

`uip solution projects add` and `import` refuse a standalone app: `No project file found`. Create an app project in the solution and move the sources into it.

1. **Solution.** Use the user's solution, or create one with [/uipath:uipath-solution](/uipath:uipath-solution). Create it beside the app folder, not inside it.
2. **App project.** From the solution folder, run `uip codedapp init './<app-name>' --output json`. Action App: add `--type Action`. `<app-name>` must not exist there yet. `Data.SolutionRegistration.Status` must be `Registered`.
3. **Sources.** Empty `<app-name>/source/`, then copy the standalone app into it without `node_modules/`, `dist/`, `.uipath/` and `.git/`. Empty it first: a starter file left in `source/src/` breaks the build. Change nothing beside `source/`; those are the project files. Action App: also copy its `action-schema.json` to `<app-name>/`, over the starter's.
4. **Vite base.** `source/vite.config.ts` must set `base: './'`.
5. **Build.** In `<app-name>/source/`, run `npm install`, then `npm run build`. It must write `source/dist/index.html`.
6. **Resources.** In a solution, reach platform resources by handle, not by literal ID: [solution-resources-guide.md](solution-resources-guide.md). Set the routing name and External Application on the app resource: [create-web-app.md § 4.3](create-web-app.md#43--solution-app-routing-name-and-external-application). Pick a new routing name; the standalone app holds the old one.
7. **Other projects.** Copy and register each existing function, flow or agent with `uip solution projects import '<PROJECT_PATH>' --output json`. For a JS/TS function without a `project.uiproj`, first run `uip function init` in its folder.
8. **Check.** `uip solution projects list --output json` must list every project once. Then pack, publish and deploy with [/uipath:uipath-solution](/uipath:uipath-solution).

The copy leaves the standalone app, its folder and its deployment as they are. The solution deploys a second app with its own URL. Remove the old deployments only when the user asks, after the solution's own are confirmed to work.
