<!--skill-flavor:case-app-sdk-floor:start-->
- `aiSummary` needs SDK 6.74.10+. SDK here is built in and cannot be upgraded:
  on a type or compile error for `aiSummary`, omit `aiSummary` and report that
  this host's SDK lacks the AI summary setting.
- `caseAppVersion` and `caseRole` need an SDK later than 6.142.0. On a type or compile error
  for either, build the case without them and report that the modern Case App and its
  roles must be set in the Case App settings of the Case Designer.
<!--skill-flavor:case-app-sdk-floor:end-->
