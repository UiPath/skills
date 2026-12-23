# UiPath Deployed State Guide

A package runs as Orchestrator processes, and what runs is the process: each binds one package version, can override any binding of the package, and owns its triggers. Read it when the user names the folder that runs it or gives an export of it, or when the package's bindings name it and this session is signed in to that tenant (a refactor or migration needs it: what runs decides the split):

1. **With** `uipath-platform`'s read commands, or without that skill the read-only `uip or processes list|get`, `uip or triggers list`, `uip or queues list|get` and `uip or assets list` with `--output json`.
2. **What:** each process record with all its fields (its binding overrides are among them), the triggers, the assets and queues the workflows name, the job history, and the other processes sharing them.
3. **Write nothing.** An export of those records the user gives is read the same way.

| Read | Tells you | Genome |
|---|---|---|
| Processes per package: entry point, package version, runtime, job priority | which entry points run, and where. Two processes of one package bound to different versions run different code | Deployment; a version difference is a Source Map row naming the files that differ, and each process's steps are described from the version it runs |
| Binding overrides of each process | the connection, folder, file, queue or asset each binding resolves to at run time. One package binding can resolve differently in two processes | the override is the value that runs: an environment-bound value's default is the override, the package's value goes to the Source Map |
| The connection behind each binding: connector, the account it signs in as, its folder | the identity every read and write runs as. A connection's name in the XAML is its name at design time | Platform Dependencies → Connections, the identity in Signs in as; a person's account is a Source Map finding |
| Triggers: type, schedule and time zone, queue and its job limits, event (connector, object, event, filter) | how each entry point starts | Workflow step 1; Platform Dependencies → Triggers. An event trigger is read here and never inferred from the entry point's event arguments, which show only that an event starts it |
| Assets the workflows read, the queues' settings | values (never a credential's secret); unique reference, retries, retention | Configuration Question defaults; the Transactional Shape's As-is; a queue's retention, its Queues row |
| Job history of a window: runs, faults grouped by message and step, durations, items per run | whether an entry point is used, its volumes, what a fault does on real data | the Source Map's runtime row; a consequence the history shows is a fact, not `*[Inferred]*` |
| The other processes of the folder and of each folder a binding resolves to. Their declared resources and their triggers. Their packages' workflows, when the declared resources leave a name blank or the package declares none | who else adds items to each queue the component uses or reads them, starts it or is started by it, and uses its assets, buckets and connections. A name another package builds from an expression is unresolved, never matched to one | each Platform Dependencies row names the processes sharing it and how. The processes read and the unresolved names go to the Source Map's deployed-state row |
