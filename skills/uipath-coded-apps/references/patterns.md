# UI Patterns Reference

## Polling for Real-Time Updates

When a component needs to auto-refresh data (e.g., monitoring process instance status or variables), create `src/hooks/usePolling.ts`:

```typescript
import { useEffect, useRef, useCallback, useState } from 'react';

interface UsePollingOptions<T> { fetchFn: () => Promise<T>; interval?: number; enabled?: boolean; onSuccess?: (data: T) => void; onError?: (error: Error) => void; immediate?: boolean; deps?: unknown[]; }
interface UsePollingResult<T> { data: T | null; isLoading: boolean; error: Error | null; refetch: () => Promise<void>; start: () => void; stop: () => void; isActive: boolean; lastUpdated: Date | null; }

export function usePolling<T>({ fetchFn, interval = 5000, enabled = true, onSuccess, onError, immediate = true, deps = [] }: UsePollingOptions<T>): UsePollingResult<T> {
  const [data, setData] = useState<T | null>(null), [isLoading, setIsLoading] = useState(true), [error, setError] = useState<Error | null>(null), [isActive, setIsActive] = useState(enabled), [lastUpdated, setLastUpdated] = useState<Date | null>(null);
  const intervalRef = useRef<ReturnType<typeof setInterval> | null>(null), fetchFnRef = useRef(fetchFn), onSuccessRef = useRef(onSuccess), onErrorRef = useRef(onError), hasLoadedRef = useRef(false), prevJsonRef = useRef('');
  const depsKey = JSON.stringify(deps), prevDepsKeyRef = useRef(depsKey);
  useEffect(() => { setIsActive(enabled); }, [enabled]); useEffect(() => { fetchFnRef.current = fetchFn; }, [fetchFn]); useEffect(() => { onSuccessRef.current = onSuccess; }, [onSuccess]); useEffect(() => { onErrorRef.current = onError; }, [onError]);
  const executeFetch = useCallback(async () => { try { const result = await fetchFnRef.current(), json = JSON.stringify(result); if (json !== prevJsonRef.current) { prevJsonRef.current = json; setData(result); setLastUpdated(new Date()); } setError(prev => prev === null ? prev : null); onSuccessRef.current?.(result); } catch (err) { const e = err instanceof Error ? err : new Error(String(err)); setError(e); onErrorRef.current?.(e); } finally { if (!hasLoadedRef.current) { hasLoadedRef.current = true; setIsLoading(false); } } }, []);
  const start = useCallback(() => setIsActive(true), []), stop = useCallback(() => { setIsActive(false); if (intervalRef.current) { clearInterval(intervalRef.current); intervalRef.current = null; } }, []), refetch = useCallback(async () => { await executeFetch(); }, [executeFetch]);
  useEffect(() => { const depsChanged = depsKey !== prevDepsKeyRef.current; if (depsChanged) { prevDepsKeyRef.current = depsKey; hasLoadedRef.current = false; prevJsonRef.current = ''; setData(null); setIsLoading(true); setError(null); } if (!isActive || !enabled) { if (intervalRef.current) { clearInterval(intervalRef.current); intervalRef.current = null; } return; } if (intervalRef.current) clearInterval(intervalRef.current); if (immediate || depsChanged) executeFetch(); intervalRef.current = setInterval(executeFetch, interval); return () => { if (intervalRef.current) { clearInterval(intervalRef.current); intervalRef.current = null; } }; // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [isActive, enabled, interval, immediate, executeFetch, depsKey]);
  return { data, isLoading, error, refetch, start, stop, isActive, lastUpdated };
}
```

### Usage with SDK services

```typescript
import { useMemo, useCallback } from 'react';
import { useAuth } from '../hooks/useAuth';
import { usePolling } from '../hooks/usePolling';
import { ProcessInstances } from '@uipath/uipath-typescript/maestro-processes';

function InstanceMonitor({ instanceId, folderKey }: { instanceId: string; folderKey: string }) {
  const { sdk, isAuthenticated } = useAuth();
  const processInstances = useMemo(() => new ProcessInstances(sdk), [sdk]);
  const fetchVariables = useCallback(
    () => processInstances.getVariables(instanceId, folderKey),
    [processInstances, instanceId, folderKey]
  );
  const { data: variables, isLoading, isActive, error } = usePolling({
    fetchFn: fetchVariables,
    interval: 5000,
    enabled: isAuthenticated && !!instanceId,
    immediate: true,
    deps: [instanceId],
  });
  // ...render variables
}
```

### Key options

- `deps` — **CRITICAL for master-detail UIs.** Pass identity values such as `[instanceId]`; changing one clears stale `data`, sets `isLoading` true, and refetches immediately. Without it, switching items shows stale data without a loading indicator.
- `enabled` — tie to need (such as `!!selectedInstance`).
- `immediate: false` — skip the first fetch when another effect loaded initial data.
- `interval` — default 5000ms; increase it for less-critical data to reduce API load. For Data Fabric entities, use the interval and rules in [sdk/data-fabric.md](sdk/data-fabric.md) trap 10.

### Master-detail pattern — MANDATORY for list + detail layouts

Always do both:

1. Key the detail component by the selected item to unmount the old detail and reset hooks and local state:

```tsx
{selectedInstance && (
  <InstanceDetail
    key={selectedInstance.id}
    instanceId={selectedInstance.id}
    folderKey={selectedInstance.folderKey}
  />
)}
```

2. Pass identity `deps` inside it:

```typescript
const { data, isLoading, isActive } = usePolling({
  fetchFn: fetchInstanceData,
  interval: 5000,
  enabled: isAuthenticated && !!instanceId,
  deps: [instanceId],
});
```

`key` resets component state; `deps` resets polling refs (`hasLoadedRef`, `prevJsonRef`). Both are defense-in-depth: `key` can be lost during refactoring, while `deps` does not reset unrelated state such as tabs or expanded sections.

### Flicker-free updates — MANDATORY

Polling must NEVER cause visible UI flicker. Follow ALL three rules:

#### Rule 1: No per-cycle state changes in the hook

Never add `setIsPolling(true)`/`setIsPolling(false)` or `setIsLoading(true)`/`setIsLoading(false)` around each fetch: this creates two renders per cycle. `isLoading` only goes `true → false` after the first fetch and returns to `true` only on identity reset — NEVER set it back to `true` yourself; `isActive` changes only when polling starts/stops and drives the Live indicator. Use functional `setError` updates.

#### Rule 2: Accumulate variables and sort for stable rows

**THIS IS THE MOST IMPORTANT RULE.** Never render `getVariables()` arrays directly: `getVariables()` returns different subsets of variables across polls, in non-deterministic order. Accumulate observed variables in `Map<string, GlobalVariableMetaData>` by `v.id`, and elements in a map by `elementId`; latest values win. Store only elements with nonempty inputs or outputs, sort variables by `name` and elements by `elementId`, and reset maps when `instanceId` changes:

```typescript
import type { GlobalVariableMetaData, ElementMetaData } from '@uipath/uipath-typescript/maestro-processes';

const accumulatedVarsRef = useRef<Map<string, GlobalVariableMetaData>>(new Map());
const accumulatedElementsRef = useRef<Map<string, { elementId: string; isMarker: boolean; inputs: Record<string, unknown>; outputs: Record<string, unknown> }>>(new Map());
// Single shared reset block (lastInstanceIdRef/lastDataRef declared in Rule 3)
if (instanceId !== lastInstanceIdRef.current) { lastInstanceIdRef.current = instanceId; lastDataRef.current = null; accumulatedVarsRef.current = new Map(); accumulatedElementsRef.current = new Map(); }
if (displayData) { for (const v of displayData.variables.globalVariables) accumulatedVarsRef.current.set(v.id, v); for (const e of displayData.variables.elements) if (Object.keys(e.inputs).length > 0 || Object.keys(e.outputs).length > 0) accumulatedElementsRef.current.set(e.elementId, e); }
const displayVars = [...accumulatedVarsRef.current.values()].sort((a, b) => a.name.localeCompare(b.name));
const displayElements = [...accumulatedElementsRef.current.values()].sort((a, b) => a.elementId.localeCompare(b.elementId));
```

Old rows remain, repeated variables get the latest value, order is stable, and instance changes cannot show stale data.

#### Rule 3: Components must NEVER tear down the data UI

Preserve raw data in a ref, reset it on identity change, and show loading only without preserved data:

```typescript
const lastDataRef = useRef<InstanceData | null>(null), lastInstanceIdRef = useRef(instanceId);
if (instanceId !== lastInstanceIdRef.current) { lastInstanceIdRef.current = instanceId; lastDataRef.current = null; }
if (data) lastDataRef.current = data;
const displayData = lastDataRef.current;
if (!displayData) { if (error) return <div>Error: {error.message}</div>; return <LoadingSpinner />; }
```

Render only accumulated/sorted arrays, never `displayData.variables` directly. Show errors inside preserved UI after data exists; when `displayData` is absent and `error` is set, show the error rather than loading; otherwise show initial/loading state only when `displayData` is absent. Use `isActive` for a pure CSS Live indicator, not a state toggle.

#### Complete flicker-free component pattern

Combines Rules 1–3 with one shared reset block:

```typescript
import { useCallback, useMemo, useRef } from 'react';
import type {
  ProcessInstanceGetVariablesResponse,
  GlobalVariableMetaData,
} from '@uipath/uipath-typescript/maestro-processes';

function InstanceDataPanel({ instanceId, folderKey }: Props) {
  const { sdk, isAuthenticated } = useAuth();
  const svc = useMemo(() => new ProcessInstances(sdk), [sdk]);

  const fetchFn = useCallback(
    () => svc.getVariables(instanceId, folderKey),
    [svc, instanceId, folderKey]
  );

  const { data, isLoading, isActive, error } = usePolling({
    fetchFn,
    interval: 5000,
    enabled: isAuthenticated && !!instanceId,
    deps: [instanceId],  // Reset and refetch when instance changes
  });

  // --- Flicker prevention refs ---
  const lastDataRef = useRef<ProcessInstanceGetVariablesResponse | null>(null);
  const lastInstanceIdRef = useRef(instanceId);
  const accumulatedVarsRef = useRef<Map<string, GlobalVariableMetaData>>(new Map());
  const accumulatedElementsRef = useRef<
    Map<string, { elementId: string; isMarker: boolean; inputs: Record<string, unknown>; outputs: Record<string, unknown> }>
  >(new Map());

  // Reset everything when switching instances
  if (instanceId !== lastInstanceIdRef.current) {
    lastInstanceIdRef.current = instanceId;
    lastDataRef.current = null;
    accumulatedVarsRef.current = new Map();
    accumulatedElementsRef.current = new Map();
  }
  if (data) lastDataRef.current = data;
  const displayData = lastDataRef.current;

  // data here is the raw getVariables() response, so no `.variables` level
  if (displayData) {
    for (const v of displayData.globalVariables) {
      accumulatedVarsRef.current.set(v.id, v);
    }
    for (const e of displayData.elements) {
      if (Object.keys(e.inputs).length > 0 || Object.keys(e.outputs).length > 0) {
        accumulatedElementsRef.current.set(e.elementId, e);
      }
    }
  }

  const displayVars = [...accumulatedVarsRef.current.values()].sort((a, b) =>
    a.name.localeCompare(b.name)
  );
  const displayElements = [...accumulatedElementsRef.current.values()].sort((a, b) =>
    a.elementId.localeCompare(b.elementId)
  );

  // Loading — only on initial load or instance switch
  if (!displayData) {
    if (error) return <div>Error: {error.message}</div>;
    return <div>Loading...</div>;
  }

  return (
    <div>
      {error && (
        <div className="text-sm text-red-600 p-2 bg-red-50 rounded mb-2">
          {error.message}
        </div>
      )}
      <div className="flex items-center gap-2 mb-2">
        <h3 className="text-sm font-semibold">Process Data</h3>
        {isActive && (
          <span className="flex items-center gap-1 text-xs text-gray-400">
            <span className="w-1.5 h-1.5 bg-green-400 rounded-full animate-pulse" />
            Live
          </span>
        )}
      </div>

      {/* Render from accumulated + sorted arrays — NOT raw displayData */}
      {displayVars.length > 0 && (
        <ProcessDataTable globalVariables={displayVars} />
      )}

      {displayElements.length > 0 && (
        <div className="mt-4 space-y-2">
          {displayElements.map(element => (
            <ElementCard key={element.elementId} element={element} />
          ))}
        </div>
      )}
    </div>
  );
}
```

## BPMN Diagram Rendering

Visualize Maestro diagrams with `bpmn-js` and XML from `ProcessInstances.getBpmn()`.

### Setup

Run `npm install bpmn-js`. Import this CSS in `src/index.css` or the component and hide the watermark:

```css
@import 'bpmn-js/dist/assets/diagram-js.css';
@import 'bpmn-js/dist/assets/bpmn-font/css/bpmn-embedded.css';
.bjs-powered-by { display: none !important; }
```

### BPMN Viewer component

Import XML in an effect, fit the canvas, and destroy the viewer on cleanup:

```typescript
import { useEffect, useRef } from 'react';
import BpmnViewer from 'bpmn-js/lib/Viewer';
export const BpmnDiagram = ({ bpmnXml }: { bpmnXml: string }) => { const containerRef = useRef<HTMLDivElement>(null); useEffect(() => { if (!containerRef.current || !bpmnXml) return; const viewer = new BpmnViewer({ container: containerRef.current }); (async () => { try { await viewer.importXML(bpmnXml); viewer.get('canvas').zoom('fit-viewport'); } catch (err) { console.error('Error rendering BPMN:', err); } })(); return () => viewer.destroy(); }, [bpmnXml]); return <div ref={containerRef} style={{ width: '100%', height: '500px' }} />; };
```

### Fetching BPMN XML

```typescript
// Via service method
const bpmnXml = await processInstances.getBpmn(instanceId, folderKey);

// Or via bound method on an instance object
const instance = await processInstances.getById(instanceId, folderKey);
const bpmnXml = await instance.getBpmn();
```

Then render: `<BpmnDiagram bpmnXml={bpmnXml} />`

## Rendering Process Instance Data (Variables & Elements)

Never dump `getVariables()` as raw JSON. Render global variables as a `GlobalVariableMetaData` key-value table and elements as collapsible `ElementMetaData` cards with inputs and outputs. See [Rules for rendering process data](#rules-for-rendering-process-data).

### Naming convention

- **Single specific process:** use a domain label such as **"Loan Details"**, **"Application Data"**, or **"Extraction Results"**.
- **Generic multi-process monitor:** use **"Process Data"**, not "Variables" (a developer term meaningless to end users); use **"Activity Details"** for element data when appropriate.

### Rendering `globalVariables`

Display as a clean key-value table. Format values by type.

```typescript
import type { GlobalVariableMetaData } from '@uipath/uipath-typescript/maestro-processes';

interface ProcessDataTableProps {
  globalVariables: GlobalVariableMetaData[];
}

function ProcessDataTable({ globalVariables }: ProcessDataTableProps) {
  if (globalVariables.length === 0) {
    return <p className="text-sm text-gray-500 p-4">No data available</p>;
  }

  return (
    <div className="overflow-x-auto">
      <table className="min-w-full divide-y divide-gray-200">
        <thead className="bg-gray-50">
          <tr>
            <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Name</th>
            <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Value</th>
            <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Type</th>
            <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Source</th>
          </tr>
        </thead>
        <tbody className="bg-white divide-y divide-gray-200">
          {globalVariables.map((v) => (
            <tr key={v.id}>
              <td className="px-4 py-3 text-sm font-medium text-gray-900 whitespace-nowrap">{v.name}</td>
              <td className="px-4 py-3 text-sm text-gray-700 max-w-md">
                <FormattedValue value={v.value} type={v.type} />
              </td>
              <td className="px-4 py-3 text-sm text-gray-500 whitespace-nowrap">
                <span className="inline-flex items-center px-2 py-0.5 rounded text-xs font-medium bg-gray-100 text-gray-600">{v.type}</span>
              </td>
              <td className="px-4 py-3 text-sm text-gray-500 whitespace-nowrap">{v.source}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
```

### Rendering `elements` (activity step data)

Each element represents an executed activity with inputs and outputs. Render as collapsible cards — show the element name (derived from `elementId`) as the header, then inputs and outputs as structured sections inside. Make element cards collapsible — elements can have very large nested input/output structures; don't expand all by default.

```typescript
import { useState } from 'react';
import type { ElementMetaData } from '@uipath/uipath-typescript/maestro-processes';

interface ElementCardProps {
  element: ElementMetaData;
}

function ElementCard({ element }: ElementCardProps) {
  const [expanded, setExpanded] = useState(false);

  const hasInputs = Object.keys(element.inputs).length > 0;
  const hasOutputs = Object.keys(element.outputs).length > 0;

  if (!hasInputs && !hasOutputs) return null; // Skip empty elements

  return (
    <div className="border rounded-lg overflow-hidden">
      <button
        onClick={() => setExpanded(!expanded)}
        className="w-full flex items-center justify-between px-4 py-3 bg-gray-50 hover:bg-gray-100 text-left"
      >
        <div className="flex items-center gap-2">
          <span className="text-sm font-medium text-gray-900">{element.elementId}</span>
          {element.isMarker && (
            <span className="text-xs px-1.5 py-0.5 bg-yellow-100 text-yellow-700 rounded">Marker</span>
          )}
        </div>
        <span className="text-gray-400 text-sm">{expanded ? '−' : '+'}</span>
      </button>
      {expanded && (
        <div className="p-4 space-y-4">
          {hasInputs && (
            <div>
              <h4 className="text-xs font-semibold text-gray-500 uppercase mb-2">Inputs</h4>
              <KeyValueRenderer data={element.inputs} />
            </div>
          )}
          {hasOutputs && (
            <div>
              <h4 className="text-xs font-semibold text-gray-500 uppercase mb-2">Outputs</h4>
              <KeyValueRenderer data={element.outputs} />
            </div>
          )}
        </div>
      )}
    </div>
  );
}
```

### Value formatting helpers

Use these behaviors for `FormattedValue` and recursive `KeyValueRenderer`:

```typescript
function FormattedValue({ value, type }: { value: unknown; type: string }) { if (value === null || value === undefined) return <span className="text-gray-400 italic">—</span>; if (typeof value === 'boolean') return <span className={`inline-flex items-center px-2 py-0.5 rounded text-xs font-medium ${value ? 'bg-green-100 text-green-700' : 'bg-red-100 text-red-700'}`}>{value ? 'True' : 'False'}</span>; if (typeof value === 'number') return <span className="font-mono text-sm">{value.toLocaleString()}</span>; if (typeof value === 'string') { if (value.startsWith('{') || value.startsWith('[')) try { return <KeyValueRenderer data={JSON.parse(value)} />; } catch {} return <span className="text-sm">{value}</span>; } if (typeof value === 'object') return <KeyValueRenderer data={value as Record<string, any>} />; return <span className="text-sm">{String(value)}</span>; }
function KeyValueRenderer({ data }: { data: Record<string, any> | any[] }) { if (Array.isArray(data)) return data.length === 0 ? <span className="text-gray-400 text-sm italic">Empty list</span> : <div className="space-y-2">{data.map((item, i) => <div key={i} className="pl-3 border-l-2 border-gray-200"><span className="text-xs text-gray-400 mb-1 block">#{i + 1}</span>{typeof item === 'object' && item !== null ? <KeyValueRenderer data={item} /> : <span className="text-sm text-gray-700">{String(item)}</span>}</div>)}</div>; const entries = Object.entries(data); if (entries.length === 0) return <span className="text-gray-400 text-sm italic">Empty</span>; return <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-1">{entries.map(([key, val]) => <div key={key} className="contents"><dt className="text-xs text-gray-500 py-1 whitespace-nowrap">{formatKey(key)}</dt><dd className="text-sm text-gray-700 py-1 min-w-0 break-words">{val === null || val === undefined ? <span className="text-gray-400 italic">—</span> : typeof val === 'object' ? <KeyValueRenderer data={val} /> : typeof val === 'boolean' ? <span className={val ? 'text-green-600' : 'text-red-600'}>{String(val)}</span> : String(val)}</dd></div>)}</dl>; }
function formatKey(key: string): string { return key.replace(/([a-z])([A-Z])/g, '$1 $2').replace(/_/g, ' ').replace(/\b\w/g, c => c.toUpperCase()); }
```

Arrays use `#1`, `#2`, etc. and a left border; objects use a key/value `<dl>`; recurse and use readable labels. Global tables include Name, Value, Type, and Source. Element cards are keyed by `element.elementId`, show the Marker badge, collapse by default, and skip empty elements.

### Complete usage — Process Instance detail panel

Use the [Complete flicker-free component pattern](#complete-flicker-free-component-pattern): `usePolling`, `lastDataRef` preservation, `Map` accumulation, stable sort, and instance-switch reset. Apply the same pattern to HITL panels.

### Rules for rendering process data

1. **NEVER render raw JSON.** Parse objects into tables, key-value grids, or collapsible cards.
2. **Handle double-serialized JSON strings.** For strings beginning with `{` or `[`, always try `JSON.parse()`.
3. **Format keys for readability.** Convert `camelCase` and `snake_case` to title-cased words.
4. **Skip empty data.** Hide empty elements and zero-item sections.
5. **Use appropriate labels.** See [Naming convention](#naming-convention).
6. **Show type badges** on global variables.
7. **Make element cards collapsible** and collapsed by default.
8. **Poll for updates** while the process is running.
9. **NEVER render raw `getVariables()` arrays directly in polled components.** Accumulate into `Map` refs, sort, reset on instance switch, and preserve raw data in `lastDataRef`. See Flicker-free updates [Rule 2](#rule-2-accumulate-variables-and-sort-for-stable-rows) and [Rule 3](#rule-3-components-must-never-tear-down-the-data-ui).

## HITL Detection (Human-in-the-Loop)

Detect whether a running instance waits on a human task with `getVariables()` + `getBpmn()`, not `getExecutionHistory()`.

### How it works

1. **`getVariables()`** returns an `elements` array — the last element is the currently active BPMN element.
2. **`getBpmn()`** returns the BPMN XML. Parse it to find the element type for that `elementId`.
3. If the BPMN element is `<bpmn:userTask>`, the instance is pending on a human task.

**IMPORTANT:** `latestRunStatus` on the instance is NOT useful for HITL detection — a process waiting on a human task still shows as `"Running"`.

### HITL detection helper

```typescript
import { ProcessInstances } from '@uipath/uipath-typescript/maestro-processes';
import type { BpmnXmlString, ProcessInstanceGetVariablesResponse } from '@uipath/uipath-typescript/maestro-processes';
interface HitlStatus { isUserTask: boolean; activityType: string; elementId: string | null; }
export async function detectHitlStatus(processInstances: ProcessInstances, instanceId: string, folderKey: string, prefetchedVariables?: ProcessInstanceGetVariablesResponse, prefetchedBpmn?: BpmnXmlString): Promise<HitlStatus> { const variables = prefetchedVariables ?? await processInstances.getVariables(instanceId, folderKey), lastElement = variables.elements[variables.elements.length - 1], elementId = lastElement?.elementId ?? null; if (!elementId) return { isUserTask: false, activityType: 'Unknown', elementId: null }; const bpmnXml = prefetchedBpmn ?? await processInstances.getBpmn(instanceId, folderKey), match = bpmnXml.match(new RegExp(`<bpmn:(\\w+)\\s+id="${elementId}"`)); if (!match?.[1]) return { isUserTask: false, activityType: 'Unknown', elementId }; const activityType = match[1].replace(/([A-Z])/g, ' $1').trim().toLowerCase(); return { isUserTask: activityType === 'user task', activityType, elementId }; }
```

### Usage in a component

```typescript
import { useMemo, useCallback, useRef } from 'react';
import { useAuth } from '../hooks/useAuth';
import { usePolling } from '../hooks/usePolling';
import { ProcessInstances } from '@uipath/uipath-typescript/maestro-processes';
import type { GlobalVariableMetaData } from '@uipath/uipath-typescript/maestro-processes';
import { detectHitlStatus } from '../utils/hitl';

interface InstanceData {
  variables: ProcessInstanceGetVariablesResponse;
  bpmnXml: BpmnXmlString;
  hitl: HitlStatus;
}

function InstancePanel({ instanceId, folderKey }: { instanceId: string; folderKey: string }) {
  const { sdk, isAuthenticated } = useAuth();
  const processInstances = useMemo(() => new ProcessInstances(sdk), [sdk]);

  const fetchInstanceData = useCallback(async () => {
    const [variables, bpmnXml] = await Promise.all([
      processInstances.getVariables(instanceId, folderKey),
      processInstances.getBpmn(instanceId, folderKey),
    ]);
    const hitl = await detectHitlStatus(processInstances, instanceId, folderKey, variables, bpmnXml);
    return { variables, bpmnXml, hitl };
  }, [processInstances, instanceId, folderKey]);

  const { data, isLoading, isActive } = usePolling<InstanceData>({
    fetchFn: fetchInstanceData,
    interval: 5000,
    enabled: isAuthenticated && !!instanceId,
    deps: [instanceId],  // Reset and refetch when instance changes
  });

  // Flicker prevention — see "Flicker-free updates" for full explanation
  const lastDataRef = useRef<InstanceData | null>(null);
  const lastInstanceIdRef = useRef(instanceId);
  const accumulatedVarsRef = useRef<Map<string, GlobalVariableMetaData>>(new Map());

  if (instanceId !== lastInstanceIdRef.current) {
    lastInstanceIdRef.current = instanceId;
    lastDataRef.current = null;
    accumulatedVarsRef.current = new Map();
  }
  if (data) lastDataRef.current = data;
  const displayData = lastDataRef.current;

  if (displayData) {
    for (const v of displayData.variables.globalVariables) {
      accumulatedVarsRef.current.set(v.id, v);
    }
  }
  const displayVars = [...accumulatedVarsRef.current.values()].sort((a, b) =>
    a.name.localeCompare(b.name)
  );

  if (!displayData) return <div>Loading...</div>;

  // Render using displayVars (accumulated + sorted) and displayData.hitl
}
```

### Getting the task for the instance

When HITL is detected, you may also want to open the task in Action Center; find it with the `CreatorJobKey` OData filter; `instanceId` **is** the `CreatorJobKey`:

```typescript
import { buildTaskUrl, getEmbedTaskUrl } from '../utils/formatters';
const result = await tasks.getAll({ filter: `CreatorJobKey eq ${instanceId}`, pageSize: 10 });
const pendingTask = result.items.find(t => !t.isCompleted) ?? null;
if (pendingTask) { const taskLink = buildTaskUrl(pendingTask.id); const embedUrl = getEmbedTaskUrl(taskLink); }
```

### Rendering HITL status in the UI

Render `displayData.hitl.isUserTask` as **"Waiting on Human Review"** / **"This instance requires human input to continue"**; otherwise render **"Automated Process"** and `displayData.hitl.activityType`. Render `displayData.bpmnXml` in `BpmnDiagram` and stable `displayVars` in the process-data table. When `displayData` is absent, render loading.

```tsx
{displayData.hitl.isUserTask ? (
  <div className="flex items-center gap-3 p-4 bg-amber-50 border border-amber-200 rounded-lg">
    <div className="p-2 bg-amber-100 rounded-lg">
      <svg className="w-5 h-5 text-amber-600" fill="none" stroke="currentColor" viewBox="0 0 24 24">
        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M16 7a4 4 0 11-8 0 4 4 0 018 0zM12 14a7 7 0 00-7 7h14a7 7 0 00-7-7z" />
      </svg>
    </div>
    <div>
      <h4 className="font-semibold text-amber-900">Waiting on Human Review</h4>
      <p className="text-sm text-amber-700">This instance requires human input to continue</p>
    </div>
    {/* Add "Open Task" button if task link is available */}
  </div>
) : (
  <div className="flex items-center gap-3 p-4 bg-gray-50 border border-gray-200 rounded-lg">
    <div className="p-2 bg-gray-100 rounded-lg">
      <svg className="w-5 h-5 text-gray-600" fill="none" stroke="currentColor" viewBox="0 0 24 24">
        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z" />
      </svg>
    </div>
    <div>
      <h4 className="font-semibold text-gray-900">Automated Process</h4>
      <p className="text-sm text-gray-600">Current step: {displayData.hitl.activityType}</p>
    </div>
  </div>
)}
```

## Embedding Action Center Tasks (HITL)

Embed a human-in-the-loop task, action app, or escalation in a closeable modal iframe.

### Embed URL format

Standard URL:

```text
https://cloud.uipath.com/{orgName}/{tenantName}/actions_/current-task/tasks/{taskId}
```

The embed URL inserts `embed_/` after the origin:

```text
https://cloud.uipath.com/embed_/{orgName}/{tenantName}/actions_/current-task/tasks/{taskId}
```

### API-to-Cloud URL mapping

**CRITICAL:** Read the API base URL from `<meta name="uipath:base-url">`; API and cloud UI hostnames differ. You must map them using this table:

| API URL | Cloud UI URL |
|---|---|
| `https://api.uipath.com` | `https://cloud.uipath.com` |
| `https://<PREFIX>.api.uipath.com` | `https://<PREFIX>.uipath.com` |
| Any other host (Automation Suite, custom) | Same host, unchanged |

**Never use naive replacement** such as `baseUrl.replace('api.', 'cloud.')`; it breaks prefixed hosts. Add to `src/utils/formatters.ts`:

```typescript
export function apiToCloudUrl(apiBaseUrl: string): string { try { const url = new URL(apiBaseUrl); let cloudHost = url.hostname.replace('api.uipath.com', 'uipath.com'); if (cloudHost === 'uipath.com') cloudHost = 'cloud.uipath.com'; return `${url.protocol}//${cloudHost}`; } catch { return apiBaseUrl; } }
```

### URL helper functions

Create or extend `src/utils/formatters.ts`:

```typescript
export const getEmbedTaskUrl = (taskUrl: string): string => { try { const url = new URL(taskUrl), parts = url.pathname.split('/'), orgId = parts[1], tenantId = parts[2], taskId = parts[parts.length - 1]; return `${url.origin}/embed_/${orgId}/${tenantId}/actions_/current-task/tasks/${taskId}`; } catch (e) { console.error('Error parsing task URL:', e); return taskUrl; } };
function readUipathMeta(key: string): string { return document.querySelector(`meta[name="uipath:${key}"]`)?.getAttribute('content') ?? ''; }
export function buildTaskUrl(taskId: number | string): string { const baseUrl = readUipathMeta('base-url'), org = readUipathMeta('org-name'), tenant = readUipathMeta('tenant-name'); return `${apiToCloudUrl(baseUrl)}/${org}/${tenant}/actions_/current-task/tasks/${taskId}`; }
```

### Getting the task link

Find the task as in [Getting the task for the instance](#getting-the-task-for-the-instance), then call `buildTaskUrl(pendingTask.id)` and `getEmbedTaskUrl(taskLink)`. **Do NOT construct URLs manually.** Use `apiToCloudUrl()` and `buildTaskUrl()` for all environments.

### iframe component

```tsx
import { getEmbedTaskUrl } from '../utils/formatters';
export const TaskEmbed = ({ taskLink, onClose }: { taskLink: string; onClose: () => void }) => (<div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50"><div className="bg-white rounded-lg shadow-xl w-[90vw] h-[90vh] flex flex-col"><div className="flex justify-between items-center p-4 border-b"><h3 className="text-lg font-medium text-gray-900">Task Details</h3><button onClick={onClose} className="text-gray-400 hover:text-gray-600">✕</button></div><div className="flex-1 p-1"><iframe src={getEmbedTaskUrl(taskLink)} className="w-full h-full rounded border-0" title="Action Center Task" /></div></div></div>);
```

### Key points

- **No extra auth needed:** the iframe shares the user's UiPath browser session.
- **`embed_/` prefix is required:** without it the page renders full navigation chrome.
- **HITL detection:** use `getVariables()` + `getBpmn()` (see [HITL Detection](#hitl-detection-human-in-the-loop)); never rely on `latestRunStatus`.
- **Use `apiToCloudUrl()`:** never convert API URLs to cloud URLs with string replacement.
- **Use a modal overlay** so the user can close it and return to the app.

## Tabular Data: Don't Dump Every Row in One Scroll

Operational tables may contain 100–10,000+ rows. Do not render all rows in one scroll:

- Use paginated rows by default for >50 rows: page size 25–50, next/previous/page-number controls, and `Showing X–Y of Z`.
- For genuinely needed 5k+ lists, use virtualization with `react-window` or `@tanstack/react-virtual`.
- For informational tables such as Top 10 oldest open, use Top-N + "see all".
- Prefer pagination for mixed KPI/chart/table screens. A scroll-everything layout is acceptable for CSV export, never for a dashboard.

## Preventing Text Overflow

For dynamic strings:

- Give flex/grid text parents `min-w-0`; use `truncate` or `line-clamp-N`. `truncate` alone does nothing without `min-w-0`.
- Pair every truncation with `title={fullValue}`.
- SVG chart axes ignore CSS truncation: shorten with the library's `tickFormatter`, keep the full value in the tooltip, prefer `displayName` over `name` for long choice values, or use a horizontal bar chart.
- Tables need `table-fixed`, explicit column widths, `max-w-0` on `<td>`, and a truncated inner element.
- Fixed-height cards need `overflow-hidden` and `line-clamp-N`.