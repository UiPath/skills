# Orchestrator — Traps & Server Behavior

Signatures/params/examples: `dist/assets/index.d.ts`, `dist/queues/index.d.ts`, `dist/buckets/index.d.ts`, `dist/processes/index.d.ts`, `dist/jobs/index.d.ts`, `dist/attachments/index.d.ts`. Per-method scopes: shipped `docs/oauth-scopes.md`. This file covers behavior neither can express.

> **Scope pairing warning:** `Jobs.getOutput()` resolves file-type output arguments through Attachments internally. The app needs `OR.Folders` (or `OR.Folders.Read`) **in addition to** its Jobs scope, or the call 403s. Check the shipped per-method table; do not assume one scope per service.

> **Solution app:** reach Assets, Buckets, Queues, and Processes only through declared handles—`getByName(ProjectResources.<FIELD>)`—never by id, literal folder, or `getAll()` + name match. Recipes below that do so are for standalone apps. See [../solution-resources-guide.md](../solution-resources-guide.md).

## Job classification — agent vs process vs app

Identify agent jobs with **`packageType === 'Agent'`** in responses and OData `filter` strings. The SDK rewrites SDK field names to API names in `filter`/`orderby`/`select`/`expand`.

> **Do NOT use `sourceType` to find agent jobs.** `sourceType` (raw `Source` / `JobSourceType`) is trigger origin: `Manual`, `Schedule`, `Queue`, `Agent`, `Apps`, `HttpTrigger`, … An agent may be manually triggered (`sourceType: "Manual"`); `sourceType: "Agent"` means started by an agent source, not an agent job. Filtering on it is wrong in both directions.

**Example response** (`Jobs.getAll()` `.items`) — an agent job next to a standard RPA job. The agent job is `packageType: "Agent"`. Note `sourceType` is the *trigger origin* (here both happen to differ) and does NOT identify an agent:

```json
{
  "items": [
    {
      "id": 4012, "key": "a1b2c3d4-0000-0000-0000-000000000001",
      "state": "Successful", "packageType": "Agent", "sourceType": "Manual",
      "processName": "InvoiceTriageAgent",
      "startTime": "2026-06-09T10:01:22Z", "endTime": "2026-06-09T10:01:48Z",
      "createdTime": "2026-06-09T10:01:20Z", "hostMachineName": "AGENT-RUNTIME-3"
    },
    {
      "id": 4011, "key": "a1b2c3d4-0000-0000-0000-000000000002",
      "state": "Faulted", "packageType": "Process", "sourceType": "Schedule",
      "processName": "DailyReconcile",
      "startTime": "2026-06-09T09:40:00Z", "endTime": "2026-06-09T09:41:12Z",
      "createdTime": "2026-06-09T09:39:58Z", "hostMachineName": "BOT-07"
    }
  ],
  "count": 2
}
```

Job latency is `endTime − startTime`; `endTime` is `string | null` and null while `Running`.

Server-side filters use SDK names, which the SDK rewrites to API names:

- Agent jobs: `getAll({ filter: "packageType eq 'Agent'", orderby: 'createdTime desc' })`
- Faulted agent jobs: `getAll({ filter: "State eq 'Faulted' and packageType eq 'Agent'" })`
- Results: `result.items.filter(j => j.packageType === 'Agent')`

### OData filter field names

The SDK rewrites names in `filter` / `orderby` / `select` / `expand`: `processName → releaseName`, `createdTime → creationTime`, `packageType → processType`. Raw API names pass through, so either spelling works. `folderId` is never a `$filter` field; folder scoping uses a header.

### Recipe — jobs for a named agent → its most-recent trace's spans

Use this bridge from a clicked agent (for example, a `rowLink` table's `fetchDetailByKey`):

```ts
import type { MetricDetailByKeyFn } from '@/lib/metric-contract'

export const fetchDetailByKey: MetricDetailByKeyFn = async (sdk, agentName) => {
  const { Jobs } = await import('@uipath/uipath-typescript/jobs')
  const { AgentTraces } = await import('@uipath/uipath-typescript/traces')
  const jobs = (await new Jobs(sdk).getAll({ filter: "packageType eq 'Agent'", orderby: 'createdTime desc' }))?.items ?? []
  const job = jobs.find(j => j.processName === agentName) // client-side; no server-side name filter
  if (!job?.traceId) return []
  return await new AgentTraces(sdk).getSpansByTraceId(job.traceId) // Job carries traceId (see traces.md)
}
```

## Bucket file listing — which method

Prefer **`getFiles`** for directory-style browsing: it returns folder-aware `BucketFile` items and supports regex filtering. `getFileMetaData` returns a flat `BlobItem` list by `prefix`; neither method's JSDoc mentions the other. `JobGetResponse.process` is populated only via `expand` (its JSDoc, unlike `machine`/`robot`, does not say so).

Bucket UI shortcuts: upload with the Multi-File Upload widget ([../widgets/multi-file-upload.md](../widgets/multi-file-upload.md)); display a bucket PDF with the PDF Viewer widget ([../widgets/pdf-viewer.md](../widgets/pdf-viewer.md)).

## Attachments Service

Coded Action Apps resolve a `type: "file"` input—the automation's file reference (Maestro / Agent / RPA)—into bytes through `Attachments.getById()` → `blobFileAccess` (signed URL + headers). `Jobs.getOutput()` uses the same service internally. If `blobFileAccess.requiresAuth` is `true`, pass `blobFileAccess.headers` on the download request.

```typescript
import { Attachments } from '@uipath/uipath-typescript/attachments';

const attachment = await new Attachments(sdk).getById('<attachmentId>');
const blob = await fetch(attachment.blobFileAccess.uri).then(r => r.blob());
```

## Folder scoping — deploy folder is auto-injected; don't enumerate

There is **no `Folders` service** and no folder-listing/enumeration API; only the internal `FolderScopedService` base exists.

A deployed coded app is auto-scoped to its deployment folder: deploy injects `<meta name="uipath:folder-key">`, SDK initialization loads it with `loadFromMetaTags()`, and folder-scoped calls without a folder use the `X-UIPATH-FolderKey` header. **Default: pass no folder to target the app's own folder.** An explicit `folderId` / `folderKey` / `folderPath` takes precedence; bridge a bare `folderKey` to `folderId` via [Bridging folderKey ↔ folderId](#bridging-folderkey--folderid). Without an injected meta tag (some local dev setups), there is no fallback, so pass an explicit folder.

> **Invisible in the type surface.** `folderKey` is deliberately absent from public `UiPathConfig`; `.d.ts` files do not reveal this fallback.

> **A required positional folder has no fallback—check the signature first.** If the folder is required positionally, omitting it is a compile error; there is no hidden no-folder overload. `jobs.stop(jobKeys, folderId)` is the usual shape—mutating operations tend to require it, list/get calls tend not to—so read the method's signature in `dist/<service>/index.d.ts` and take it at face value. When required, fetch the entity and use its attached method (`job.stop()`, `task.complete()`, `instance.cancel()` take no folder, though the fetch may still need one), or hold the folder in module config and pass it.

## Bridging folderKey ↔ folderId

Maestro returns `folderKey` (GUID string); Orchestrator methods such as `Processes.start()` require numeric `folderId`. They are completely different identifiers—`parseInt(folderKey)` returns `NaN`.

**NEVER do this:**

```typescript
// WRONG — folderKey is a GUID like "a1b2c3d4-e5f6-...", parseInt returns NaN
const folderId = parseInt(process.folderKey, 10);
await processes.start(request, folderId);
```

**Correct pattern—resolve folderId from Orchestrator:**

```typescript
import { Processes } from '@uipath/uipath-typescript/processes';
import { MaestroProcesses } from '@uipath/uipath-typescript/maestro-processes';

// 1. Get the Maestro process (folderKey and processKey, but no folderId)
const maestro = new MaestroProcesses(sdk);
const maestroProcesses = await maestro.getAll();
const target = maestroProcesses.find(p => p.name === 'My Process');
// target.folderKey = GUID; target.processKey = Orchestrator release key;
// target.packageId = NuGet package identifier, NOT the processKey

// 2. Match it to an Orchestrator process for folderId
const processes = new Processes(sdk);
const orchResult = await processes.getAll();
// ProcessGetResponse has BOTH folderKey and folderId
const orchProcess = orchResult.items.find(p => p.folderKey === target.folderKey);
const folderId = orchProcess?.folderId;

// 3. Start with Maestro's processKey and the bridged folderId
if (folderId) await processes.start({ processKey: target.processKey }, folderId);
```

**Cache the mapping:** If your app frequently bridges between Maestro and Orchestrator, resolve `folderKey → folderId` once on load and cache it in a `Map<string, number>` or React state; do not re-query for every operation.

```typescript
// Build once
const orchProcesses = await processes.getAll();
const folderMap = new Map<string, number>();
for (const p of orchProcesses.items) {
  if (p.folderKey && p.folderId) folderMap.set(p.folderKey, p.folderId);
}
// folderMap.get(maestroProcess.folderKey) → folderId
```
