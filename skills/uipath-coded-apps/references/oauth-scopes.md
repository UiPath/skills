# OAuth Scopes Reference

Which OAuth scopes a Coded App needs, and where to look them up.

Use this reference to:
1. Determine which scopes to include in the `scope` field of `uipath.json`
2. Determine which scopes to add to the UiPath External Application

**Note:** Broader scopes cover granular ones (e.g., `OR.Assets` covers `OR.Assets.Read`). Use the most specific scope that satisfies the operations the app performs.

> **Update scopes WHEN you add the feature.** A new service call—a write or action method (`Jobs.stop`/`resume`/`restart`, `Tasks.complete`/`assign`, `ProcessInstances.cancel`, `Exchanges.createFeedback`, etc.), or a call to a previously unused service—may require a broader `uipath.json` `scope`. Before shipping, look up the method's scope below. The External Application must allow it too, or the token request is rejected entirely (see [oauth-client-setup.md](oauth-client-setup.md)).

## Per-method scope lookup

Read the installed, version-exact table at:

`node_modules/@uipath/uipath-typescript/docs/oauth-scopes.md`

Scopes vary by SDK version: read the installed copy, not CDN `@latest`; if the SDK predates the file, upgrade it. This skill does not duplicate the table. The table excludes widget scopes and the task-level bundles below.

## Common Scope Bundles

Task-level bundles for `uipath.json` `scope`; use the per-method table for other methods.

| App uses... | Minimum scopes needed |
|---|---|
| Orchestrator Assets (read) | `OR.Assets.Read` (`OR.Assets` also writes asset values) |
| Orchestrator Queues (read) | `OR.Queues.Read` |
| Orchestrator Buckets (read + upload) | `OR.Buckets` (read-only browsing: `OR.Buckets.Read`) |
| Orchestrator Attachments (read) | `OR.Folders.Read` |
| Orchestrator Tasks (read + complete) | `OR.Tasks` |
| Orchestrator Processes (list + start) | `OR.Execution OR.Jobs` |
| Orchestrator Jobs (list + read output) | `OR.Jobs.Read OR.Folders.Read` (add `OR.Folders.Read` so `Jobs.getOutput()` can resolve file-type output arguments via Attachments) |
| Data Fabric (read-only) | `DataFabric.Schema.Read DataFabric.Data.Read` |
| Data Fabric (read + write) | `DataFabric.Schema.Read DataFabric.Data.Read DataFabric.Data.Write` |
| Maestro full access | `PIMS OR.Execution.Read` |
| Maestro analytics / insights dashboards (top run/fault/duration counts, status timelines, SLA) | add `Insights.RealTimeData Insights OR.Folders.Read` (SLA summaries also need `PIMS`) |
| Conversational Agent | `OR.Execution OR.Folders OR.Jobs ConversationalAgents Traces.Api` (add `OR.Users` for user-settings read/write) |
| Agent Feedback | `Traces.Api` (every method) |
| Insights RTM (Agents, Agent Traces, Agent Memory, Governance, Maestro Insights) | `Insights Insights.RealTimeData OR.Folders.Read` |
| Maestro SLA (CaseInstances SLA summary) | `Insights Insights.RealTimeData OR.Folders.Read PIMS` |
| Generic trace spans (`Traces.getById` / `getSpansByIds`) | `Traces.Api` (+ `Insights Insights.RealTimeData`) |

## Widgets

Scopes required by `@uipath/ui-widgets-*` React components for runtime calls. Add scopes for additional SDK calls made by the host app.

### Validation Station (`@uipath/ui-widgets-validation-station`)

| Required Scope | Why |
|---|---|
| `OR.Buckets` | Reads document and extraction artifacts from a storage bucket and uploads the validated payload during save; `OR.Buckets.Read` is insufficient because upload requires write. |
| `OR.Tasks` or `OR.Tasks.Write` | Required when the host calls `task.complete()` in `onSaveComplete` (action apps and web apps that complete the task on save). |

See [widgets/validation-station.md](widgets/validation-station.md) for the full integration guide.

### Conversational Agent Chat (`@uipath/ui-widgets-conversational-agent-chat`)

| Required Scope | Why |
|---|---|
| `OR.Execution OR.Folders OR.Jobs ConversationalAgents` | Agent resolution, conversation create/list, WebSocket session, and attachment upload—the Conversational Agent bundle above. |
| `Traces.Api` | Widget feedback flow (`createFeedback` on thumbs up/down); omitting it breaks feedback silently. |

See [widgets/conversational-agent-chat.md](widgets/conversational-agent-chat.md) for the full integration guide.

### DataTable (`@uipath/ui-widgets-datatable`)

| Required Scope | Why |
|---|---|
| `DataFabric.Schema.Read` | Reads the entity schema to build columns. |
| `DataFabric.Data.Read` | Record listing, choice-set/foreign-key resolution, and file download. |
| `DataFabric.Data.Write` | Commit/insert/delete flows and file upload/remove; editing is enabled by default. Omit only if every column is `editable: false`. |

See [widgets/datatable.md](widgets/datatable.md) for the full integration guide.

### Multi-File Upload (`@uipath/ui-widgets-multi-file-upload`)

| Required Scope | Why |
|---|---|
| `OR.Buckets` | Uploads files to a storage bucket; `OR.Buckets.Read` is insufficient. |

See [widgets/multi-file-upload.md](widgets/multi-file-upload.md) for the full integration guide.

### PDF Viewer (`@uipath/ui-widgets-pdf-viewer`)

| Required Scope | Why |
|---|---|
| `OR.Buckets.Read` (or `OR.Buckets`) | Bucket sources: resolves a read URI and fetches the document. |
| `DataFabric.Data.Read` | Entity sources: downloads the record's file attachment. |

Use only scopes for the source shape(s) used; `url`/`data` sources need no scopes. See [widgets/pdf-viewer.md](widgets/pdf-viewer.md) for the full integration guide.

### External Auth (`@uipath/ui-widgets-external-auth`)

No UiPath scopes: the widget makes no UiPath API calls and starts logins at external IdPs. See [widgets/external-auth.md](widgets/external-auth.md).
