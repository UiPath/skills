---
name: uipath-fix-converted-app
description: "UiPath converted-app fixer — finish a coded app (React/TypeScript) that was converted from a low-code UiPath Apps app (`.uiapp`, or a Solution app in a `.uis`). Works from `conversion-report.json`: implements what did not convert (`notConverted…` markers, TODO bindings, unconverted workflow activities in `src/workflows.ts`), records each item in `conversion-fixes.json`, and logs systemic defects in `conversion-fixes.md`. Also fixes bugs found by using the converted app, and look-and-feel differences from screenshots of the original and the converted app. Covers Custom HTML controls, Invoke Code, Validation Station, VB→TypeScript behaviour. For a new coded app, SDK usage, pack/publish/deploy→uipath-coded-apps. For `.xaml` workflow authoring→uipath-rpa."
when_to_use: "A project that holds `conversion-report.json`, or the user says 'fix the converted app', 'fix the items in the conversion report', 'Fix with Autopilot', 'finish the conversion', 'the converted app looks different from the original', 'this worked in the low-code app'. For a coded app that was not converted→uipath-coded-apps."
allowed-tools: Bash, Read, Write, Edit, Glob, Grep, AskUserQuestion
---

# Fix a Converted App

The UiPath converter turned a low-code Apps app into a React + TypeScript coded app project and
wrote a `conversion-report.json` in it. Your job is to make that app behave and look like the
Apps app it came from: what the report already knows about, what the developer found by using
the app, and what a screenshot of the two side by side shows.

<!--skill-flavor:host-scope:start-->
<!--skill-flavor:host-scope:end-->

## When to Use This Skill

Pick the path that matches what you were given; more than one can apply:

- The project holds a `conversion-report.json` and the request is to fix what it lists, with
  nothing else said → **Path A**, work the report.
- A description of something that misbehaves in the converted app → **Path B**.
- A screenshot of the original app, or "it does not look right" → **Path C**.

To build a new coded app, or to pack, publish or deploy one, use
[/uipath:uipath-coded-apps](/uipath:uipath-coded-apps) instead.

<!--skill-flavor:project-location:start-->
The project directory is the one the developer names, else the current directory: the folder that
`uip codedapp convert` wrote, which holds `conversion-report.json`.
<!--skill-flavor:project-location:end-->

## Which Kind of App This Is

The converter reads two formats, and the output tells you which one it came from:

- A **standalone app** (a `.uiapp`): the designer's rules became `src/pages/<Page>.bindings.ts`.
  The report's `generatedFrom` ends in `.uiapp`.
- A **Solution app** (a `.uis`, a Unified Build / Studio Web Solution): the event logic was
  XAML workflows, and each became an exported handler in `src/workflows.ts`, named
  `<Page>_<Control>_<event>` (`MainPage_Text_MainActionTrigger_change`) or `<Page>_<Page>_load`.
  The report has a `workflows` section — `total`, `converted`, `partial`, `blocked`, and
  `byWorkflow[]` with each workflow's path, its `handler` and its `gaps` — and
  `generatedFrom` ends in `.uis`. The pages, components and styles are the same as a
  standalone app's; only where the logic lives differs.

The report's `source.kind` says the same: `vb` for a standalone app, `ub` for a Solution app.

For a Solution app read the `workflows` section first. A page that sits on its spinner, a
button that answers nothing, a Custom HTML control waiting for a reply — these are nearly
always a handler that threw, and the console names it.

## Critical Rules

1. **Edit only files inside the project directory.** Never edit the converter itself, even when
   the real defect is there — you are almost certainly not in its repository anyway. Fix it in
   the generated code and write it up (rules 5 and 6).
<!--skill-flavor:report-rule:start-->
2. **Never modify `conversion-report.json` or `conversion-log.ndjson`.** They are the record
   handed back to the converter team. The report is read-only on disk; leave its permissions.
<!--skill-flavor:report-rule:end-->
<!--skill-flavor:local-files-rule:start-->
3. **Never edit `node_modules`, `dist` or `.env*`.** `uipath.json` is the developer's: they
   fill it in for a local run (see [first-run-guide.md](references/first-run-guide.md)) and it
   is never committed. Do not change its scopes or tenant for them unless they ask.
<!--skill-flavor:local-files-rule:end-->
4. **The original app is the specification.** Translate what it does; do not improve it, and
   do not invent behaviour you have not checked. If you cannot establish what Apps does, say
   so in the log rather than guessing.
5. **Fix everything you can in this project, whoever is at fault.** A defect the converter
   would repeat on every app is still fixed HERE, in the generated code, because that is what
   unblocks the developer today. The difference the blame makes is only what you write down.
6. **Write `conversion-fixes.md`** in the project directory, with three parts: what you changed
   and why; what you could not fix; and a section headed `## For the converter team` listing
   every defect that is systemic, each with the file and symbol you patched, the VB or the
   Apps behaviour it should match, and a minimal example. That section is what the developer
   sends back to us, and it is also what they will need when a future conversion overwrites
   your patch — so write it even when the fix here was easy.
7. **Record what happened to each report issue in `conversion-fixes.json`**, in the project
   directory beside the report. It is how a page that shows the report knows what is left;
   see [The fix record](#the-fix-record).

## Anti-patterns

- Do not change the report, the log, or the converter.
- Do not rename generated symbols, reorder files, or reformat code you did not need to touch.
- Do not remove a `notConverted…` marker without replacing it with a real implementation.
- Do not fix `source-app` or `by-design` issues — two exceptions: the optional rewrite of a
  `custom-html-verbatim` control, under [custom-html-guide.md](references/custom-html-guide.md), and an
  `InvokeCode`, which you port by hand under [invoke-code-guide.md](references/invoke-code-guide.md).
- Do not claim a fix works because it should. Say what you ran and what you saw.

## Workflow

### Path A — the Report

Before fixing the first issue, read [report-issues-guide.md](references/report-issues-guide.md):
it says, for every issue code, what you will find in the code and what to do.

1. Read `conversion-report.json` and work through `issues` where `blame` is
   `"converter"`. `blame: "source-app"` is the only kind you do NOT fix — not out of
   deference, but because the app itself is broken (an expression naming a control that does
   not exist) and only its author knows what it was meant to say; report those and move on.
   `by-design` needs nothing — with two exceptions: `custom-html-verbatim`, which names a
   Custom HTML control that already works and MAY be rewritten as React (follow
   [custom-html-guide.md](references/custom-html-guide.md) to decide), and an `InvokeCode` — a
   `workflow-activity-unconverted` whose `activity` is `InvokeCode` — which you PORT by hand;
   see [invoke-code-guide.md](references/invoke-code-guide.md). `expressionRows` lists
   deliberate, measured approximations — read them for context, act on them only if asked.
2. Some reports also carry `runtime`-scoped issues and a `runtime` block: those come from the
   converter team driving both apps through the same steps, and they are the most concrete
   issues in the file because each one states what Apps did and what this app did. Treat them
   like any other converter issue. Neither you nor the developer can re-run that comparison —
   it is internal tooling — so note in the log that the fix is unconfirmed by it.
<!--skill-flavor:verify-build:start-->
3. Fix, then `npm run build` in the project directory (it typechecks and bundles). A freshly
   converted project has no `node_modules` — the converter does not install anything — so run
   `npm install` there first if the directory is absent. If installing is not possible
   (offline), skip the build and say in the log that the fix is unverified. A generated app is
   expected to compile with zero errors; if it does not, that is a defect worth writing up
   even when it is not what you were asked to fix.
<!--skill-flavor:verify-build:end-->
4. Write the log, update `conversion-fixes.json`, and report back.

#### The fix record

`conversion-fixes.json` says which of the report's issues are dealt with. The report itself
never changes (rule 2), so this is the only place that is recorded.

```json
{
  "runId": "sample-m4x2k1",
  "fixed": [
    { "id": "3fa9c21d07be", "note": "implemented Save_click in src/pages/Home.bindings.ts" }
  ],
  "notFixed": [
    { "id": "9b0e4412aa57", "reason": "needs the document's content from Apps Studio" }
  ]
}
```

- `runId` is the report's `runId`, copied. If the file exists with a different `runId`, it is
  from an earlier conversion whose code is gone: start a new one.
- `id` is an issue's `id` in the report's `issues`. Use only ids that are there.
<!--skill-flavor:fixed-means:start-->
- An issue goes in `fixed` only when the code is changed AND the build passes with it. One
  line in `note`: what you did and where.
<!--skill-flavor:fixed-means:end-->
- An issue you tried and could not fix goes in `notFixed`, with the reason in one line.
- An issue you did not touch goes in neither list. That means it is still open.
- Keep what is already in the file when the `runId` matches: add to it, and move an issue
  from `notFixed` to `fixed` when a later attempt succeeds. An id is in one list at most.
- A bug found by hand or from a screenshot (paths B and C) has no id. It goes in
  `conversion-fixes.md` only.
- If the report's issues have no `id` (an older conversion), do not write this file.

### Path B — a Bug the Developer Found by Hand

This is the common case once the app runs, and the report will not mention it. Work in this
order; skipping step 2 is how a wrong "fix" gets written.

<!--skill-flavor:browser-evidence:start-->
1. **Get the evidence, from the developer's browser.** You can start the app
   (`npm run dev` in the project directory, `npm install` first if there is no
   `node_modules`) but you cannot see it; they can. Ask for the three things that decide
   most of these: the browser console output while the problem happens, the control's name
   from the inspector — every control carries `data-uiapp-name="<authored name>"`, which is
   exactly the name to search for in `src/pages/` — and a screenshot. A control that threw
   while rendering leaves a marked placeholder instead of disappearing, and names itself in
   the console, so that alone often identifies it. If the app says it is not configured, the
   dev server was started BEFORE the project was written or re-written: restart it, because
   the platform settings are injected into the page at startup.
<!--skill-flavor:browser-evidence:end-->
2. **Establish what the original does** before changing anything. In order of authority: the
   low-code app itself, if the developer can open it or screenshot it; the `.uiapp` export
   (the report's `generatedFrom` names the file) — its `models[].controls` hold each control's
   authored properties and expressions under the same names; the report's `expressionRows`.
   A difference is not automatically a converter bug: Apps has its own quirks, and a converted
   app that is *more* correct than Apps is still a difference worth recording rather than
   "fixing".
3. **Locate the code.** The map is [symptoms-guide.md](references/symptoms-guide.md) § Symptom → where to look;
   [generated-project-guide.md](references/generated-project-guide.md) says what each generated file is.
4. **Fix it here either way, and say which kind it is.** Wrong for THIS app only — a value, a
   binding, a missing wire — is a local fix and a line in the log. Wrong for EVERY app — a
   helper in `src/lib/`, a component that never accepts a property, a rule that mistranslates
   — is fixed in this project exactly the same way, and additionally written under
   `## For the converter team` so it can be fixed at the source. Never leave the developer
   with a broken app because the real defect is upstream.
5. **Fix the smallest thing that makes it behave like the original.**
<!--skill-flavor:verify-behaviour:start-->
6. **Verify what you can, and be honest about the rest.** `npm run build` is yours to run and
   proves the code compiles; it proves nothing about behaviour. For that, ask the developer
   to repeat their steps and send the console output or a screenshot. Never report a
   behavioural fix as confirmed on the strength of having written it.
<!--skill-flavor:verify-behaviour:end-->
7. **Log it**, including what you verified, how, and what is still unconfirmed.

### Path C — Two Screenshots, Side by Side

The developer gives you a picture of the low-code app and a picture of the converted one, and
you find the differences by LOOKING at them. Use this whenever the complaint is about how a page
looks, and whenever you are about to tell someone a page "looks right".

Read [screenshot-comparison-guide.md](references/screenshot-comparison-guide.md) completely
before you start. It gives the order to read the two pictures in, what each kind of difference
usually means, and the one-line measurement to ask for when the eye cannot decide. A visual fix
is not finished until a second pair of screenshots agrees.

## Reference Navigation

| Read this | When |
|---|---|
| [report-issues-guide.md](references/report-issues-guide.md) | Before fixing a report issue: issue code → where it is in the code → what to do; what an unconverted expression refers to; how to read the original app |
| [symptoms-guide.md](references/symptoms-guide.md) | A bug found by hand: symptom → where to look; differences that are not bugs; defects already fixed at least once |
| [screenshot-comparison-guide.md](references/screenshot-comparison-guide.md) | Path C, and before saying a page looks right |
| [generated-project-guide.md](references/generated-project-guide.md) | What each generated file is; VB → TypeScript; workflow activity → TypeScript; what an activity does |
| [custom-html-guide.md](references/custom-html-guide.md) | A Custom HTML control: how it runs, its `App` object, when and how to rewrite one as React |
| [invoke-code-guide.md](references/invoke-code-guide.md) | An `InvokeCode` activity: porting its VB.NET or C# by hand |
| [solution-controls-guide.md](references/solution-controls-guide.md) | A Validation Station or a Multi File Uploader |
| [first-run-guide.md](references/first-run-guide.md) | A Solution app's backend calls fail on a first run: folder, scopes, start page, station documents |
