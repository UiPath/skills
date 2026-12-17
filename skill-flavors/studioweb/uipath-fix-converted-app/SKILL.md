<!--skill-flavor:host-scope:start-->
## Studio Web Command Scope

**You cannot build, run or see the app in Studio Web.** There is no npm, no dev server and no full Node.js runtime: the shell's `node` / `js-exec` is a QuickJS sandbox for small scripts over files in `/solution` and `/tmp`. You have no browser of your own either, so no console and no screenshots unless the user gives them to you.

Everything else in this skill applies. Read and edit the project's files directly. Where this skill or one of its references names `npm install`, `npm run build` or `npm run dev`, that is the developer-machine form of a step: do the Studio Web step written in its place, and never report the app as built or run.

**What the user can see.** When the project's Preview is available, Studio Web builds the app in the browser and builds it again after each file change. Build errors, type errors and the app's console output go to the Output panel, which you cannot read. Ask the user to paste what it shows, and to paste screenshots into the chat.

**Build check by reading.** Nothing compiles the app for you, and its build is `tsc --noEmit && vite build` under a strict `tsconfig.json`. After every edit, check each file you changed:

1. Each relative import resolves to a file in the project, and each package import is listed in `package.json`.
2. Type-only imports use `import type` (`verbatimModuleSyntax`).
3. No local, parameter or import goes unused (`noUnusedLocals`, `noUnusedParameters`).
4. An indexed read (`rows[0]`, `map[key]`) is possibly `undefined`: handle it (`noUncheckedIndexedAccess`).
5. Every prop passed to a component is declared by that component, and every name used is imported or declared.
<!--skill-flavor:host-scope:end-->

<!--skill-flavor:project-location:start-->
The project is the open coded app project: its files are under `/solution/<ProjectName>/source/`, and `conversion-report.json` is there. That folder is "the project directory" everywhere in this skill. The app was converted with **Convert to coded app** in Studio Web, or with the UiPath CLI on a developer machine; the files are the same.
<!--skill-flavor:project-location:end-->

<!--skill-flavor:report-rule:start-->
2. **Never modify `conversion-report.json` or `conversion-log.ndjson`.** They are the record
   handed back to the converter team, and the project's conversion summary reads the report.
<!--skill-flavor:report-rule:end-->

<!--skill-flavor:local-files-rule:start-->
3. **Do not change `uipath.json` unless the user asks.** It holds what the app signs in with:
   the client ID, the organisation and tenant, and the scopes. There is no `node_modules` here;
   never write a `.env` file or a `dist` folder.
<!--skill-flavor:local-files-rule:end-->

<!--skill-flavor:verify-build:start-->
3. Fix, then run the build check by reading (§ Studio Web Command Scope) over every file you
   changed. You cannot build here: say in the log that the fix was checked by reading and not by
   a build, unless the user pasted a clean build from the Output panel. A generated app is
   expected to compile with zero errors; a build error the user reports that you did not cause
   is a defect worth writing up even when it is not what you were asked to fix.
<!--skill-flavor:verify-build:end-->

<!--skill-flavor:fixed-means:start-->
- An issue goes in `fixed` only when the code is changed AND the changed files pass the build
  check by reading. One line in `note`: what you did and where.
- Write the file after each issue, not once at the end: the project's conversion summary counts
  what is left from it while you work.
<!--skill-flavor:fixed-means:end-->

<!--skill-flavor:browser-evidence:start-->
1. **Get the evidence from the user.** You cannot start the app or see it; they can, in the
   project's Preview. Ask for the three things that decide most of these: what the Output panel
   shows while the problem happens (the app's console output is there); the control's name —
   every control carries `data-uiapp-name="<authored name>"`, which is exactly the name to
   search for in `src/pages/`, and the user reads it by inspecting the control in the browser's
   developer tools — and a screenshot. A control that threw while rendering leaves a marked
   placeholder instead of disappearing, and names itself in the console, so that alone often
   identifies it. If the app says sign-in is not set up, it has no client ID: that is a setting,
   not a bug (see [first-run-guide.md](references/first-run-guide.md)).
<!--skill-flavor:browser-evidence:end-->

<!--skill-flavor:verify-behaviour:start-->
6. **Verify what you can, and be honest about the rest.** The build check by reading is yours
   to do, and it says only that the code should compile; it proves nothing about behaviour. For
   that, ask the user to repeat their steps in the Preview and send what the Output panel shows
   or a screenshot. Never report a behavioural fix as confirmed on the strength of having
   written it.
<!--skill-flavor:verify-behaviour:end-->
