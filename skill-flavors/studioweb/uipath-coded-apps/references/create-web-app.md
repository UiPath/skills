<!--skill-flavor:host-scope:start-->
> **Studio Web:** the `uip codedapp` CLI tool is not available here, and there is no npm or full Node.js runtime — the shell's `node` is a QuickJS sandbox that cannot install, build or run the app (see SKILL.md § Studio Web Command Scope). This file's authoring guidance still applies to files you edit directly. Step 3.2 scaffolds by writing files; skip every install, build and run command. Step 4.2 creates or verifies the External Application here with `uip admin external-apps`; the host signs you in, so skip its login and org check: the client is created in the org the host signed you in to.

<!--skill-flavor:host-scope:end-->

<!--skill-flavor:preflight-session:start-->
**Environment, org and tenant** — use what the request names. The host signs you in and reports no session here (Critical Rule 2 in [SKILL.md](../SKILL.md)). For an app that calls UiPath services, ask for whatever is missing before you start building:

- **Environment** — `cloud` (`cloud.uipath.com`), or the portal URL of another host (Automation Suite, dedicated). Store it as `<environment>`.
- **Org name** — the slug in `cloud.uipath.com/<orgName>`. It must be the org this Studio Web session is in, because Step 4.2 creates the OAuth client there; say so when you ask.
- **Tenant name** — for example `DefaultTenant`.

For an app that calls none, ask nothing and leave them blank in `uipath.json`. Never write a guessed org, tenant or host: the examples are not defaults.
<!--skill-flavor:preflight-session:end-->

<!--skill-flavor:scaffold-commands:start-->
### 3.2 — Write the base project files

Studio Web has no `create-vite` or npm, so write the files `create-vite` would generate, with the dependencies the CLI flow installs. The project root in every later step is `/solution/<ProjectName>/source/`.

1. Copy `package.json` — Coded Web App, `tsconfig.json`, `tsconfig.app.json`, `tsconfig.node.json` and `index.html` from [../assets/templates/web-app-template.md](../assets/templates/web-app-template.md) § Studio Web base files. Replace `{{APP_NAME}}` with `<app-name>`.
2. On `default styling = yes`, add the Q6 = yes dependencies that section lists to `package.json`.
3. On `default styling = no`, also copy `src/main.tsx` (Q6 = no) from that section. Step 5.1 writes every other source file.
4. Skip Step 5.2: there is no `.gitignore` here.

No `node_modules` exists here, so Step 4.1 has no per-method scope table: compose `<scopes>` from the Common Scope Bundles in [oauth-scopes.md](oauth-scopes.md).
<!--skill-flavor:scaffold-commands:end-->

<!--skill-flavor:scaffold-verify:start-->
### 5.3 — Verify the scaffold

Verify by reading the files, not by running `npm run build`.

1. Confirm every expected file exists under `source/`.
   - **`default styling = yes`:** `package.json`, `tsconfig.json`, `tsconfig.app.json`, `tsconfig.node.json`, `index.html`, `vite.config.ts`, `uipath.json`, `postcss.config.js`, `src/index.css`, `src/hooks/useAuth.tsx`, `src/components/Theme.tsx`, `src/main.tsx`, `src/App.tsx`
   - **`default styling = no`:** the same list without `src/components/Theme.tsx`
2. Run the [Build checklist](../assets/templates/web-app-template.md) in § Studio Web base files over every file.

Fix every gap before telling the user the scaffold is ready.
<!--skill-flavor:scaffold-verify:end-->

<!--skill-flavor:solution-app-resource:start-->
<!--skill-flavor:solution-app-resource:end-->

<!--skill-flavor:open-preview-step:start-->
<!--skill-flavor:open-preview-step:end-->

<!--skill-flavor:editor-preview:start-->
<!--skill-flavor:editor-preview:end-->
