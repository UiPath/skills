# Case App

Case App settings an SDD states, built with `.caseApp(...)` on the case builder.
Exact signatures: `CaseAppConfig` in the SDK API index ([SKILL.md](../SKILL.md#api-index)).

## From the SDD

<!-- RULE:case.app.from-sdd -->
1. Case Metadata `Case App: Disabled` → `.caseApp(false)`, replacing a
   decompiled seed's `.caseApp()` (newer `case init` seeds start enabled);
   ignore any `### Case App` subsection.
2. `Case App: Enabled` with no `### Case App` subsection → `.caseApp()`.
3. `### Case App` subsection → `.caseApp({ summary, sections, aiSummary })`:
   - `Summary` cell → `summary`; no row → `summary: ''`.
   - Each run of rows with one `Section` title → one
     `{ title, details: { <Label>: <Value> } }`, in table order.
   - `AI Summary: On` → `aiSummary: true`; Off or no row → omit `aiSummary`.
4. Copy cells without their Markdown backticks: `` `=js:vars.claimRef` `` is
   `'=js:vars.claimRef'`. `true`, `false` and numbers stay unquoted.
5. Never write `caseAppVersion` or `caseAppCreatedVersion`: platform-owned.

## Limits

- SDK checks: at most six details per section, primitive values only
  (`CASE_APP_DETAILS_LIMIT`, `CASE_APP_DETAILS_TYPE`).
- Case Designer dialog: one to four sections, at most six fields each. The SDK
  does not check the section count; the planner's SDD check enforces both.
- SDD table past either limit: stop and report the row count to the user.
  Never trim, merge or split sections to fit.
- `aiSummary` needs SDK 6.74.10+. Type or compile error on `aiSummary`: SDK is
  older; upgrade as [SKILL.md](../SKILL.md) step 2 says, then compile again.
