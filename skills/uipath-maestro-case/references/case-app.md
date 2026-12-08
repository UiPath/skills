# Case App

Case App settings an SDD states, built with `.caseApp(...)` on the case builder.
Exact signatures: `CaseAppConfig` in the SDK API index ([SKILL.md](../SKILL.md#api-index)).

## From the SDD

<!-- RULE:case.app.from-sdd -->
1. Decompiled seed already holds one `.caseApp(...)` call when its Case App is
   enabled (newer `case init` seeds start enabled). Replace that call; never
   add a second (last call wins, so a leftover one silently overrides).
2. Case Metadata `Case App: Disabled` → `.caseApp(false)`. A `### Case App`
   subsection under it is not built: say so in the final report.
3. `Case App: Enabled` with no `### Case App` subsection → `.caseApp()`.
4. `### Case App` subsection → `.caseApp({ summary, sections, aiSummary })`:
   - `Summary` cell → `summary`; no row → `summary: ''`.
   - Each run of rows with one `Section` title → one
     `{ title, details: { <Label>: <Value> } }`, sections and details in table
     order.
   - `AI Summary: On` → `aiSummary: true`; Off or no row → omit `aiSummary`.
   ```ts
   .caseApp({
     summary: '=js:vars.claimRef',
     sections: [{ title: 'Overview', details: { Claim: '=js:vars.claimRef', Urgent: true } }],
     aiSummary: true,
   })
   ```
5. Copy cells without their Markdown backticks: `` `=js:vars.claimRef` `` is
   `'=js:vars.claimRef'`. `true`, `false` and numbers stay unquoted.
6. Never write `caseAppVersion` or `caseAppCreatedVersion`: platform-owned.

## Limits

- SDK `case check`: at most six details per section; each value a string,
  number, boolean or null (`CASE_APP_DETAILS_LIMIT`, `CASE_APP_DETAILS_TYPE`).
  `compile` alone does not stop on them.
- Case Designer dialog: one to four sections, at most six fields each. The SDK
  does not check the section count.
- SDD table past either limit: stop and report the row count to the user.
  Never trim, merge or split sections to fit.
<!--skill-flavor:case-app-sdk-floor:start-->
- `aiSummary` needs SDK 6.74.10+. Type or compile error on `aiSummary`: run
  `npm install -g @uipath/maestro-builder-sdk@latest`, then compile again.
<!--skill-flavor:case-app-sdk-floor:end-->
