# UIA Policies Catalog

This skill's conditional UIA policies, one entry each. Read by entry, never end-to-end: Grep `^## `, then Read the entry whose condition holds, through the next `## ` heading.

| Entry | Read when |
|---|---|
| § Running UI Automation Workflows (with its profiling and selector-recovery subsections) | before the first run or debug of a UIA workflow, and at a runtime selector failure |
| § Headless Browser Window Size | a browser card runs headless (`WebDriverMode` `DevToolsHeadless` or `Headless`), or a page looks compact or misses elements only in a headless run |
| § Placeholder-Selector Stub Pattern | a workflow must ship WITHOUT live app access: app not installed, no GUI, capture deferred, or the UIA package cannot be installed (Rule 7a fallback); a migration's recorded targets are not stubs (Rule 7) |
| § Object Repository as a Published UI Library | the task publishes or consumes shared Object Repository descriptors |

## Running UI Automation Workflows

**Always use `uip rpa debug start`** (not `uip rpa run`) when running workflows with UI automation. A debug session pauses on error instead of tearing down the application, leaving the UI state available for inspection. The command returns as soon as that happens — `DebugState: "Suspended"` with the exception and locals in `DebugDetails` — so act on the response instead of waiting for the run to end (see [debugging.md § The stable-state debug loop](debugging.md#the-stable-state-debug-loop-headless)).

**Every debug run** must follow this procedure to prevent stale windows from accumulating or being reused in a dirty state:

1. **Record the window baseline** — list top-level windows via the UIA snapshot CLI and note which w-refs and titles are already present. Procedure: the package guide's § Window Baseline (`{PROJECT_DIR}/.local/docs/packages/UiPath.UIAutomation.Activities/ui-automation-guide.md`).
2. **Run the workflow** — no `--output-filter`; the envelope is the verdict, and the workflow's own `Log Message` output streams above it (Helm) or sits in `Data.logEntries` (Studio Desktop) — shapes and verdict rules in [cli-reference.md § Capturing the verdict](cli-reference.md#capturing-the-verdict):
   ```bash
   uip rpa debug start --file-path "<FILE>" --project-dir "<PROJECT_DIR>" --skip-build --output json
   ```
   A `Suspended` on a fault that a Try Catch or Retry Scope of the workflow handles is not a failure: continue it ([debugging.md § The stable-state debug loop](debugging.md#the-stable-state-debug-loop-headless)). If the run fails, follow [Runtime Selector Failure Recovery](#runtime-selector-failure-recovery) — this is the **only** correct recovery path. Do not hand-edit selectors in the XAML file.
3. **When done** (success or failure) — **cancel the debug session:**
   ```bash
   uip rpa execution cancel --project-dir "<PROJECT_DIR>" --output json
   ```
<!--skill-flavor:window-cleanup:start-->
4. **List windows again** via the UIA snapshot CLI.
5. **Diff before vs after**, in this order:
   1. **Reset apps the run drove.** A faulted or cancelled run can leave any app it drove — leaked or in the baseline — mid-task: unsaved edits, an open dialog, menu or prompt, a half-filled form, a screen other than the one the workflow starts from. Inspect each such window via the UIA snapshot CLI and return it to its pre-run state via the `uip rpa uia interact` CLI. Choose the action that discards the run's changes (cancel, close without saving, navigate back) — never one that commits them (save, submit, confirm). A dismiss or close can raise a prompt the run never captured: capture it before answering. Reset before closing any window: closing a window does not discard its state, and session-restoring apps reopen unsaved content at the next launch. Leave state already present in the baseline — it is the user's.
   2. **Close leaked windows.** Any window present now that was NOT in the baseline was opened by the workflow. Close each such window via the `uip rpa uia interact` CLI (diff and close procedure: the package guide's § Window Baseline).

Skipping steps 4-5 causes the next run's open-if-not-open behavior to reuse a stale window in whatever state it was left in, or -- if the selector doesn't match -- to spawn a duplicate instance.
<!--skill-flavor:window-cleanup:end-->

### Advanced Debugging — Profiling

For advanced debugging, add `--profiling` to collect insightful per-activity execution data, timings, and before- and after-execution screenshots:

```bash
uip rpa debug start --file-path "<FILE>" --project-dir "<PROJECT_DIR>" --skip-build --output json --profiling
```

Use the before-execution screenshot to confirm the application/element started in the correct state, and the after-execution one to validate the expected outcome. Each screenshot's filename is recorded in the run's `.uistat` file; the image sits in the `Screenshots` folder in the same directory as that `.uistat` file. See [debugging.md § Profiling Workflow Performance](debugging.md#profiling-workflow-performance) for details.

### Runtime Selector Failure Recovery

"UI element not found", "UI element is invalid", element not on screen -- these surface at runtime, not during static validation. They occur when a selector was captured against one app state but the DOM changed by the time the activity executes.

When a workflow fails at runtime with a selector error:

1. **The app is already in the right state.** The debug session paused at the failing activity, so the app's current DOM reflects the state that activity needs to target.
2. **Identify the failing element** -- read the error to find which descriptor/element failed.
3. **Read the window selector** -- from the Object Repository files, find the screen's selector that scopes the failing element.
4. **Follow the package's recover selector guide** -- routed from `ui-automation-guide.md` § Documentation.
5. **Clean up and re-run** -- follow the procedure above (stop, diff, reset app state, close leaked windows, re-run).

Repeat until the workflow completes successfully. Each failure advances the app to the next problematic state, making recovery self-correcting.

**Recovery circuit breaker — two attempts per element.** When the SAME element fails at runtime after two recovery cycles, do not run a third: elements that keep failing recovery typically remount (dialogs, popups, re-rendered panes), and selector hardening cannot converge on them. Re-route that one element instead: re-run the capture flow for it with the CV/semantic fallback enabled (the capture flow's fallback chain owns the mechanics), re-link, and continue the run loop. Count attempts per element, not per run — three failures of one element across runs is the same signal.

## Headless Browser Window Size

A headless Chrome or Edge starts with an 800x600 screen and a page area of about 764x485. Responsive sites then render their compact layout: tiles, table rows or columns are missing, with no error from the browser. Size the browser before changing selectors or adding workarounds.

**Fix:** give the browser both launch arguments, in the `Arguments` of the screen's `TargetApp`:

```text
--window-size=1920,1080 --screen-info={1920x1080}
```

- Pass both. `--window-size` alone leaves the page reporting an 800x600 screen; `--screen-info` alone gives a window only half as wide as the screen.
- Write `--screen-info` without spaces. `--screen-info={0,0 1920x1080}` makes the browser fail to launch.
- Leave `WindowResize` at `None`. In headless mode `Maximize` fails the card with "does not support this kind of operation".
- The arguments apply only when the card opens a new browser. With `OpenMode` `IfNotOpen`, a browser left open by an earlier run keeps its old size.

Set them on the Object Repository screen; activities linked to it need no relink. `--arguments` needs `UiPath.UIAutomation.Activities` `26.10.11` or newer:

```bash
uip rpa uia object-repository get-screen-definition --reference-id "<SCREEN_REFERENCE_ID>" --definition-file-path "<DEFINITION_FILE>" --project-dir "<PROJECT_DIR>" --output json
uip rpa uia target-app update-definition --definition-file-path "<DEFINITION_FILE>" --arguments "--window-size=1920,1080 --screen-info={1920x1080}" --project-dir "<PROJECT_DIR>" --output json
uip rpa uia object-repository replace-screens --screens "[{'referenceId':'<SCREEN_REFERENCE_ID>','definitionFilePath':'<DEFINITION_FILE>'}]" --project-dir "<PROJECT_DIR>" --output json
```

`--arguments` replaces the stored value, so include any argument the screen already has. Capture and verify targets at the size the workflow runs with: a responsive page can have different elements at another size.

## Placeholder-Selector Stub Pattern

Sometimes you must generate a UI automation workflow without live app access — the app is not installed on the build machine, the agent has no GUI, the user has explicitly deferred target capture to a developer who will run Indicate later, or the UIA package cannot be installed (Rule 7a). In that case, the workflow ships with placeholder selectors. The pattern below is the **only** acceptable shape, except in a migration (§ When the rule does NOT apply). It requires no UIA package or CLI — that is the point.

### Rule

When live capture is unavailable, write the **real** UIA activity (XAML `<NApplicationCard>` / `<NTypeInto>` / `<NClick>` / `<NGetText>` / etc., or coded `uiAutomation.Open` / `Attach` / `TypeInto` / `Click`) with the target descriptor's selector left as a placeholder and a `TODO Indicate` marker embedded in the activity's `DisplayName` (XAML) or in a `// TODO[Indicate]` comment immediately adjacent to the call (coded).

Do **NOT** replace the activity itself with a `Log` call.

### Why this matters

A `Log("LoginWorkflow: type username")` stub:

- Passes `uip rpa validate` (no UIA activity, no selectors to validate).
- Passes `uip rpa build` (just a string in a Log activity).
- Runs cleanly via `uip rpa run` (the Log activity emits a message).
- **Does nothing.** The workflow looks complete to the validator, looks complete to a CI smoke test, and silently fails to perform the actual automation.

A real `<uix:NTypeInto>` activity with placeholder selector + `TODO Indicate` marker:

- Build/validate surface the unconfigured targets ("Target or Input UI Element must be set" — hard errors in current packages) — useful, since they tell the developer what is left to do. A stub-mode deliverable therefore does NOT reach a clean `build`; its acceptance bar is that the ONLY remaining validate/build errors are the expected unconfigured-target ones.
- The activity is wired into the workflow's control flow, package dependencies, scope, and Object Repository registration plumbing. The developer's only remaining work is **Indicate**.
- The TODO marker is visible in Studio's designer pane and grep-able in the file.
- The cost of "what does this stub actually need from the developer?" drops from "read this carefully and infer" to "click Indicate on the marked activities."

### XAML example

```xml
<uix:NApplicationCard ApplicationWindow="{x:Null}"
                      DisplayName="TODO Indicate — Use Application/Browser (ACME WI app)"
                      sap2010:WorkflowViewState.IdRef="NApplicationCard_1">
    <uix:NApplicationCard.Body>
        <Sequence sap2010:WorkflowViewState.IdRef="Sequence_1">
            <Sequence.Variables>
                <Variable x:TypeArguments="x:String" Name="username" />
                <Variable x:TypeArguments="ss:SecureString" Name="password" />
            </Sequence.Variables>
            <ui:GetRobotCredential DisplayName="Get ACME WI credential"
                                   AssetName="[in_CredentialAssetName]"
                                   Username="[username]"
                                   Password="[password]"
                                   sap2010:WorkflowViewState.IdRef="GetRobotCredential_1" />
            <uix:NTypeInto DisplayName="TODO Indicate — Type Username"
                           Text="[username]"
                           sap2010:WorkflowViewState.IdRef="NTypeInto_1" />
            <uix:NTypeInto DisplayName="TODO Indicate — Type Password"
                           SecureText="[password]"
                           sap2010:WorkflowViewState.IdRef="NTypeInto_2" />
            <uix:NClick DisplayName="TODO Indicate — Click Login"
                        sap2010:WorkflowViewState.IdRef="NClick_1" />
            <uix:NGetText DisplayName="TODO Indicate — Read WIID field"
                          Text="[out_WIID]"
                          sap2010:WorkflowViewState.IdRef="NGetText_1" />
        </Sequence>
    </uix:NApplicationCard.Body>
</uix:NApplicationCard>
```

What this gives the developer:
- `NApplicationCard` is in the right place (entry point of the screen).
- Three `NTypeInto` / `NClick` / `NGetText` are wired into the Sequence in the right order.
- The credential is read inside the card from the asset name the workflow receives (SKILL.md Common Rule 5a); `Text`, `SecureText` and the `NGetText` output are bound to the right variables.
- Each activity's `DisplayName` is `TODO Indicate — <human description>`. Studio shows this on the canvas; the developer clicks each and runs Indicate.
- Once Indicate is run, `DisplayName` is updated, `Target` becomes a real descriptor, and the workflow is shippable.

What you must NOT do:

```xml
<!-- WRONG: replaces the actual activity with a log stub -->
<ui:LogMessage Message="LoginWorkflow: type username" Level="Info" />
<!-- TODO[selectors]: replace this with an actual TypeInto activity once capture is done -->
```

That XAML compiles, validates, runs — and does nothing. A re-run of the build pipeline at a later date silently ships the same broken automation.

### Coded example

```csharp
[Workflow]
public string Execute(string credentialAssetName)
{
    // TODO[Indicate]: attach to the ACME WI app — replace placeholder with Descriptors.<App>.<Screen>
    using var app = uiAutomation.Open(/* TODO[Indicate]: Descriptors.AcmeWi.Login */);
    var (username, password) = system.GetCredential(credentialAssetName);

    // TODO[Indicate]: target the Username field
    app.TypeInto(/* TODO[Indicate]: Descriptors.AcmeWi.Login.Username */ "username-placeholder", username);

    // TODO[Indicate]: target the Password field
    app.TypeInto(/* TODO[Indicate]: Descriptors.AcmeWi.Login.Password */ "password-placeholder", password);

    // TODO[Indicate]: target the Login button
    app.Click(/* TODO[Indicate]: Descriptors.AcmeWi.Login.LoginButton */ "login-button-placeholder");

    // TODO[Indicate]: target the WIID readout field on the next screen
    using var home = uiAutomation.Attach(/* TODO[Indicate]: Descriptors.AcmeWi.Home */);
    return home.GetText(/* TODO[Indicate]: Descriptors.AcmeWi.Home.WIIDField */ "wiid-field-placeholder");
}
```

What this gives the developer:
- The actual `uiAutomation.Open` / `Attach` / `TypeInto` / `Click` / `GetText` calls are in the right order with the right argument bindings.
- Every `TODO[Indicate]` marker tells the developer the exact descriptor to wire up.
- The placeholder string argument lets the project build and `uip rpa packages inspect` succeed; once Indicate runs and `Descriptors.<App>.<Screen>.<Element>` exists, replace the placeholder string with the descriptor reference.

What you must NOT do:

```csharp
[Workflow]
public string Execute(string credentialAssetName)
{
    // TODO[selectors]: replace these with real uiAutomation calls once Object Repository is populated
    Log("LoginWorkflow: type username");
    Log("LoginWorkflow: type password");
    Log("LoginWorkflow: click Login");
    Log("LoginWorkflow: read WIID");
    return "";
}
```

This compiles, validates, runs, and does nothing. It is the most expensive kind of stub.

### When the rule does NOT apply

- **Live capture is available.** Run `uia-configure-target` / Indicate first; the workflow ships with real descriptors. No stub pattern needed.
- **A migration translates the source's recorded targets.**
- **The activity is not UI.** Logging is fine for actual logging steps (e.g., "Log the transaction ID before processing"). The rule applies only to UI-interaction steps that, in a finished workflow, would be `NTypeInto` / `NClick` / `NGetText` / etc.

### Acceptance check

Before declaring a stub-mode workflow done, re-read every UI-interaction step in the PDD / SDD and confirm that the workflow contains a **real UIA activity** (XAML element or coded `uiAutomation.*` call) for each one — not a Log call. Grep for `Log\(` and `LogMessage` inside the workflow body; for every match, verify it represents an actual logging step, not a substitute for a UI action.

---

## Object Repository as a Published UI Library

Selector breakage is the #1 maintenance cost in UI automation. A **UI Library** is a published library project whose Object Repository ships inside the `.nupkg` — descriptors defined once, consumed by every automation against the same application. Fix a descriptor once, bump the version, and all consumers inherit the fix.

### Hierarchy and naming

```
Application (InvoicePortal)
  └── Screen (LoginPage)
      └── Element (UsernameField)
```

- Reference form: `App.Screen.Element` — `InvoicePortal.LoginPage.UsernameField`
- Business-meaningful PascalCase element names: `SubmitOrderButton`, not `Button32`
- One descriptor per distinct UI element; screens mirror the application's logical screens

### Extract-and-publish pattern

Precondition: the source project has captured descriptors (`.objects/` content). If it has none, capture targets first (the package guide's § Configuring Targets) — there is nothing to promote, and hand-writing descriptors is forbidden.

1. Develop the first process against its **local** Object Repository, configuring targets as usual (§ Configuring Targets in the package guide).
2. Promote the reusable descriptors into a dedicated UI Library project — a library project ([library-authoring-guide.md](library-authoring-guide.md)) holding the shared Object Repository; pack and publish per [library-authoring-guide.md § Pack & Publish](library-authoring-guide.md). Concrete Object Repository manipulation steps: the package's Object Repository reference (routed from the package guide § Documentation).
3. **One UI Library per corporate application** (SAP, Salesforce, Workday) — an update to one app's selectors must not force re-deployment of another's.
4. New automations against that application consume the UI Library from the start. Process-specific one-off descriptors stay in the local Object Repository.

### Consumption

Install the UI Library as a package dependency; its descriptors appear under **UI Libraries** in the Object Repository and are targetable like local descriptors. Coded workflows resolve them via the package guide's § Finding Descriptors Step 2 (UILibrary NuGet packages). Selector updates propagate by bumping the dependency version — no per-workflow changes.

### Update rules — MANDATORY

1. **Update descriptors in place — NEVER delete-and-re-add an element.** The element-to-activity link is identity-based; deleting the element severs it and every consumer activity bound to it breaks, even if a same-named element is re-created.
2. **Version by SemVer** ([library-authoring-guide.md § Versioning](library-authoring-guide.md)): selector fix without renaming = patch; element/screen rename or restructure = breaking = major.
3. **Promote accepted healing fixes.** When a selector recovery ([§ Runtime Selector Failure Recovery](#runtime-selector-failure-recovery)) is accepted in a workflow that consumes a shared UI Library, apply the fix in the UI Library and bump the version — do not re-fix the same selector consumer by consumer.
