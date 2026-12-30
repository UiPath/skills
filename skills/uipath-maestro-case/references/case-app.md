# Case App

Case App settings, built with `.caseApp(...)` on the case builder. Settings come
from wherever they are stated: a request, an SDD in any layout, or a note on an
existing case. Exact signatures: `CaseAppConfig` in the SDK API index
([SKILL.md](../SKILL.md#api-index)).

## Build

<!-- RULE:case.app.build -->
1. A decompiled or `case init` seed already holds one `.caseApp(...)` call
   when its Case App is enabled (newer seeds start enabled). Replace that
   call; never add a second (last call wins, so a leftover one silently
   overrides).
2. Nothing stated about the Case App: leave the seed's call as is.
3. Case App stated off or disabled → `.caseApp(false)`, in place of the seed's
   call (`.caseApp(false)` after a configured call leaves its settings in the
   plan). Settings stated alongside it are not built: say so in the final report.
   "AI summary off" is not this rule: it is a rule 5 setting.
4. Case App stated on with no settings → `.caseApp()`. A seed call that already
   has settings is already on: leave it as is.
5. Settings stated → `.caseApp({ summary, sections, aiSummary })`.
   - Seed call already has settings: start from that object and change only
     what is stated. An unstated summary, AI summary or section stays as it
     is. A stated section whose title matches an existing one edits that
     section in its place, changing only the stated details; any other stated
     section is added after the existing ones. A stated removal, or AI summary stated
     off, drops exactly that item.
   - No settings in the seed and only removals or AI summary off stated:
     change nothing; there is nothing to drop.
   - No settings in the seed otherwise: build the call from the stated
     settings, as below.
   - The case summary → `summary`. None stated, and no seed settings →
     `summary: ''`.
   - Each named group of fields → one `{ title, details: { <Label>: <Value> } }`.
     Keep sections and details in the stated order and labels as written.
   - A value that names a case variable → `'=js:vars.<id>'`, with `<id>` the
     variable's `inputOutputs` id (as for [timers](case-timers.md)). Any other
     value is a literal: `true`, `false` and numbers unquoted, text quoted. An
     SDD cell's Markdown backticks are not part of the value.
   - AI summary stated on → `aiSummary: true`. Stated off, or not stated with
     no seed settings → omit it.
   ```ts
   .caseApp({
     summary: '=js:vars.claimRef',
     sections: [{ title: 'Overview', details: { Claim: '=js:vars.claimRef', Urgent: true } }],
     aiSummary: true,
   })
   ```
6. Never write `caseAppCreatedVersion`: platform-owned. Write
   `.caseAppVersion(...)` only as [Version and roles](#version-and-roles) says.

## Version and roles

A case with no version stated gets the V1 app. V2 ("Case app (Modern)") adds
roles: what each group of people may see and do in the case.

<!-- RULE:case.app.version -->
1. Write `.caseAppVersion('v2')` only when V2, the modern Case App or case roles
   are asked for, or an SDD `### Personas` table has `Scope` and `Permissions`
   columns and at least one row. Otherwise leave the version out, and never
   suggest V2 as a default: not every tenant has it, and neither the SDK nor
   `uip` can tell. When you write it, say in the final report that the target
   tenant needs the modern Case App.
2. Version calls go after `.caseApp()`, which must be on. A plan that already
   has `.caseAppVersion(...)` or `.caseRole(...)` calls: edit those, keep each
   role's `id`, `isDefault` and `solutionResourceKey` as decompiled.
3. V2 needs at least one role. One `.caseRole(name, options)` per stated role or
   Personas row, names as written:
   ```ts
   .caseApp()
   .caseAppVersion('v2')
   .caseRole('Claims Handler', {
     description: 'Works claims from intake to payment.',
     permissions: ['View', 'Edit', 'Close', 'RunAdhocTasks'],
   })
   .caseRole('Fraud Reviewer', { permissions: ['View'], stages: ['Investigation'] })
   ```
4. Grant what is stated and nothing more, by these names:

   | To let the role | Grant |
   |---|---|
   | see cases, the summary, the logs | `View`, `ViewSummary`, `LogsView` |
   | start, edit, close, reopen a case | `Create`, `Edit`, `Close`, `Reopen` |
   | change deadlines, start on-demand tasks, choose the next stage | `ManageSLA`, `RunAdhocTasks`, `SelectStage` |
   | assign the case (tenant-gated) | `Assign` |
   | work with tasks (tenant-gated) | `TasksView`, `TasksCreate`, `TasksEdit`, `TasksDelete` |
   | assign tasks to others, or to themselves (tenant-gated) | `TaskAssignment` + `View`, `Create`, `Edit`, `Delete`; `TaskSelfAssignment` + `Create`, `Edit`, `Delete` |
   | see insights (tenant-gated) | `ViewOperationsInsights`, `ViewActionsInsights`, `ViewCaseInsights` |

   Any other action also needs `View`. Never grant `Manage`: retired. Report each
   tenant-gated grant: it works only on a tenant that has the feature.
5. `stages: [<stage name>, ...]` limits a role to the time one of those stages
   is active. Only `View`, `Assign`, `ManageSLA` and `RunAdhocTasks` work there.
   A stage-limited role that needs more: split it into a stage role and a
   case-wide one, and report the split.
6. V2 asked for with no roles stated: add one `Case Owner` with `View`, `Create`,
   `Edit`, `Close`, `Reopen`, `ManageSLA`, `RunAdhocTasks`, `SelectStage`,
   `ViewSummary`, `LogsView`, and report it as assumed.
7. Roles deploy empty. People and groups are added to them in UiPath after
   deploy; no SDK call or `uip` command does it. Always say so in the final
   report, and never write member names into the plan.
8. V2 stated off, or V1 stated → `.caseAppVersion('v1')` if the plan has a
   version call, and remove its `.caseRole(...)` calls. Otherwise write nothing.

## Limits

- SDK `case check`: at most six details per section; each value a string,
  number, boolean or null (`CASE_APP_DETAILS_LIMIT`, `CASE_APP_DETAILS_TYPE`).
  `compile` alone does not stop on them.
- Sections: `case check` refuses more than four (`CASE_APP_SECTIONS_LIMIT`), the
  most a Designer author can add; `sections: []` is valid. An older SDK does not
  check the count, and the Designer still opens and saves a plan with more.
- Stated settings past either limit, on any SDK: stop and report the counts to
  the user. Never trim, merge or split sections to fit.
- Role names: unique ignoring case, at most 64 characters, none of `< > " % ; & '`.
  Descriptions: at most 500 characters. `case check` reports both.
- `CASE_APP_ROLES_IGNORED`: roles without `.caseAppVersion('v2')`. Add the
  version, or drop the roles when V2 was not asked for.
- `View...Insights` permissions need `uip` 1.209.0+: an older one deploys the role
  without them. Check `uip --version`; when older, report it.
<!--skill-flavor:case-app-sdk-floor:start-->
- `aiSummary` needs SDK 6.74.10+. Type or compile error on `aiSummary`: run
  `npm install -g @uipath/maestro-builder-sdk@latest`, then compile again.
- `caseAppVersion` and `caseRole` need SDK 6.142.0+; same fix.
<!--skill-flavor:case-app-sdk-floor:end-->
