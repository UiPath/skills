# UIA Starter Guide

Read this file in full before any UI-automation work (Rule 7). Then:

1. **Verify prerequisites** — [§ UIA Prerequisites](#uia-prerequisites) below.
2. **Read the UIA package's core guide in full** — `{PROJECT_DIR}/.local/docs/packages/UiPath.UIAutomation.Activities/ui-automation-guide.md`, its § Mandatory: Generate Targets Before Writing Any UI Code included. It owns the shared UIA law — window baseline, the target-generation gate, the prohibited-tool list and the `InvokeJS`/`InjectJsScript` exception, UIA-only exploration, common pitfalls, control-specific interaction, reading values — and its § Documentation routes to everything else, including the per-mode authoring guides. Before authoring UIA activities, also read your mode's authoring guide as the core guide's § Documentation says; capture-only phases need neither mode guide. Verify the core guide by exact-path `ls` or a direct Read, never `Glob`/`Grep`. The core guide ships with the package: if the package is installed but the file is absent, the installed version predates it — treat as below the minimum version (§ UIA Prerequisites).
3. **Run UIA CLI commands for one project one at a time.** Each project keeps only its latest window capture. Capturing another window, or the window list, makes the earlier `eN` refs stale, so `target-anchorable resolve-defaults` fails with `Target eN is stale` or `Target eN not found in snapshot`. For each window: capture it, resolve all its elements, then capture the next. A command that waits more than 10 seconds for another one fails with `Unable to connect to the UiPath UIAutomation process`; run it again alone before you restore the project.

The package docs are co-versioned with the activities: where they differ from this skill, they win. This skill owns prerequisites and version gating; the package owns authoring, capture, CLI syntax, activity properties, the coded API, runtime recovery and the procedures that create and edit targets. The skill's other UIA policies — running and debugging UIA workflows, the deliverable when live capture is unavailable, publishing Object Repository descriptors as a shared UI Library — are entries of [uia-policies-catalog.md](uia-policies-catalog.md), each read when its condition holds.

## Targets

Every target is captured through the package's create target procedure and changed through its edit target procedure; selectors are never hand-written. Use XAML `NApplicationCard` with UIA activities, or coded `uiAutomation.Open`/`Attach` with Object Repository descriptors (`Descriptors.<App>.<Screen>.<Element>`). Workflows acting on one application share the window the run opened: the workflow that opens it keeps it open and passes it on, each later one acts on the passed window instead of finding it again by selector, which can pick a window an earlier failed run left open, and the workflow that ends the application's work closes it. Coded work may use CLI-captured selectors through `TargetAppModel`/`Target.FromSelector` only where the package's coded authoring guide § Selector-Only Targets allows it; that path skips Object Repository registration, not capture. When target configuration is unavailable, use the package's indication path, never an external shortcut.

A migration is the exception: it registers the targets its source recorded, as translated for the build, through the OR CLI, and neither capture nor the Placeholder-Selector Stub Pattern applies to it.

## Capture-First Fast Path

For dialog or form automation, or UI tests from manual steps, defer authoring prerequisites until capture:

1. Read this guide and the package core guide in full, the target-capture orchestration reference as the core guide's § Configuring Targets says, and, when a step reads a value from the screen, what its § Reading Values from the UI requires before capture.
2. Coded only: once project context is settled (SKILL.md § Precondition), install every needed activity package and write an empty `[Workflow] public void Execute() { }` class (namespace per Rule 17) before the first `uip rpa` call, window baseline included. The first host load snapshots `.local/.codedworkflows/` (Rule 19a); without packages and stub, authoring hits `CS0246 'CodedWorkflow'`.
3. Run the package guide's Window Baseline: list top-level windows once and decide whether to launch.
4. Inventory the manual steps (Test Manager, PDD or script). Map each Click/Enter/Select/Verify to one OR element, group them by screen (package guide § Capturing from Manual Test Steps), and decide every element and screen name now; apply them verbatim during capture.
5. Capture screen by screen with the create target procedure and screen advancement (package guide § Multi-Step UI Flows); author only at screen boundaries, never between calls within a screen.
6. Integrate the already-dispatched context discovery (never a second spawn), read the mode authoring guide as the core guide's § Documentation says, author and validate. Coded: validate once to regenerate `ObjectRepository.cs`, read it, and reference every target as `Descriptors.<App>.<Screen>.<Element>` with the member names that file holds, never capture OR names, and never author against string target names while it is absent.

Skip this path when the task has no UI surface (data transforms, IS connector calls, headless file or email automation), and when it has one but no live app to capture against (app not installed, no GUI, capture deferred to a developer): use the Placeholder-Selector Stub Pattern then, or, in a migration, the source's recorded targets. Window Baseline does not prove an app or GUI exists; verify separately or ask.

---

## UIA Prerequisites

**Required package:** `UiPath.UIAutomation.Activities` — minimum version (`<MIN_VERSION>`): **`26.10.4`**, a stable release on the official UiPath NuGet feed. The `uip rpa uia` CLI, the package docs, and the UIA skills require `<MIN_VERSION>` or newer — before any UIA work, check the installed version in `project.json` under `dependencies`. Do not hardcode the version from memory; this section is the only source of truth.

Install or upgrade the package through the version question in SKILL.md § Resolving Packages & Activity Docs, Step 1, offering only versions at or above `<MIN_VERSION>`.

Below the minimum, or with the core guide absent, `uip rpa uia` is unavailable, and capture and indication depend on it. Ask for the installation or upgrade; if the user declines or it is impossible, write real placeholder activities with `TODO Indicate` ([uia-policies-catalog.md § Placeholder-Selector Stub Pattern](uia-policies-catalog.md#placeholder-selector-stub-pattern)), not another path.

**A process with UI activities, its own or a library's, needs `runtimeOptions.requiresUserInteraction: true` in its `project.json`.** `init` writes `false`, which makes it a background process, and neither `validate` nor `build` reports it.

Indication-only is allowed only when a compatible package exists but capture cannot see the element; record `UI capture: indication-only` in the plan header. On persistent scan failures, rule out a locked or non-interactive Windows session first (`LogonUI` means unlock first); use placeholders only after failure on an unlocked interactive session.
