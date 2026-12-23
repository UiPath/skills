# Not built in this preview

The package behind `uip maestro case` does not write the features below yet.
`check` and `compile` refuse most of them by name (`... is not a method of the plan builder`, `needs its node family (not implemented in this round)`), and a few are missing from the typed builder altogether.
Do not write them, and do not work around the refusal with `raw`, a hand edit of the plan, or a different task kind.
Say in the final report's `Needs:` what the user finishes in the designer.

| Feature | What the source can do instead |
|---|---|
| Document extraction tasks (`documentExtraction`, `savedDocumentExtraction`) | Keep a blank box: `.task('<Action> [Document extraction]', t => t.unresolved('process'))`. In an existing plan, do not edit a saved extraction task: a merge keeps what the source does not express from the original plan. |
| A file input of a connector operation (a required file upload, a multipart part such as `file`) | `check` says a file part is not implemented. Keep the connector task blank with `.unresolved('connector')` and tell the user to attach the file in the designer. |
| External agent and external workflow tasks (`externalAgent`, `externalWorkflow`) | Keep a blank box with `.unresolved('connector')`. |
| An event trigger with a `subscription`; `where`, `filters`, `object` on a wait or wait rule; `object`, `carriedFields` on a connector task | The placeholder and the four-member wait of [Connector events](connector-event-guide.md). |
| Orchestrator assets (`asset`, `assetRef`) | Leave the input unset and tell the user to bind the asset in the designer. Never write a secret or credential into the source. |
| The case's own Data Fabric entity (`caseEntity`, `entityWrite`) | Author it in the designer. |
| The sequential Case Manager (`engineVersion`, `caseManagerMode`) | Author it in the designer. |
| `preserveCaseJson(...)` content | `decompile` no longer prints it. A call already in a source is accepted and does nothing; a merge takes that content from the original plan. |

Everything else of the typed builder (stages, rules, triggers, SLAs, milestones, task exit rules, human tasks, script, HTTP request, business rule, function, connector tasks and plain connector waits, timers, case app, layout) is built.
