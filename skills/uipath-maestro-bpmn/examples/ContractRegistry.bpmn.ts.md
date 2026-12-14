# ContractRegistry.bpmn.ts

The code block is the exact content of `ContractRegistry.bpmn.ts`. To copy `ContractRegistry.bpmn.ts`, write only the block's contents; never copy this Markdown file.

```ts
/**
 * ContractRegistry — the Data Fabric (Data Service) record lifecycle, written with
 * `.dataService()`.
 *
 * One entity, five operations: create a record, query it two ways, replace it, read
 * it back by id, and map the results onto process outputs. Every node is an
 * Integration Service connector activity on `uipath-uipath-dataservice`, emitted as
 * the V2 node Studio Web's connector panel saves — the connector's curated operation
 * (`CreateEntityRecordCurated`, …), the entity in the json `pathParameters` row, the
 * parameters in the json `queryParameters` row, the record in the `body` row — so it
 * needs no connector library to compile.
 *
 * The connection and its folder are two bindings the process declares once. The
 * folder binding is the connection's COMPANION: the serializer keys it by the
 * connection it is read beside, which is what the platform resolves it through.
 *
 * Every `.dataService()` writes its response to `<id>_response` and the error payload
 * to `<id>_Error`, both declared for you, so the next node reads
 * `=js:vars.create_response.Id` with nothing more written.
 */
import { bpmn } from '@uipath/maestro-builder-sdk/bpmn';

// The keys the tenant gave you — `uip is connections list --output json` for the
// connection, the folder it lives in for the folder.
const CONNECTION = '00000000-0000-4000-8000-00000000c0de';
const FOLDER = '00000000-0000-4000-8000-0000000f01de';

const df = { entity: 'ContractRegistry', connection: 'dataFabric', folder: 'dataFabricFolder' } as const;

export default bpmn('ContractRegistry')
  .name('Contract Registry lifecycle')
  .flowMode('sequence')
  .binding('dataFabric', { name: 'Data Fabric connection', resource: 'Connection', propertyAttribute: 'ConnectionId', value: CONNECTION })
  .binding('dataFabricFolder', { name: 'Data Fabric folder', resource: 'Connection', propertyAttribute: 'folderKey', value: FOLDER })
  .var('contractTitle', 'string')
  .output('createdRecord', 'object')
  .output('dueSoon', 'object')
  .output('untitled', 'object')
  .output('retrievedRecord', 'object')
  .startEvent('start', { name: 'Start' })
  .scriptTask('generateTitle', {
    name: 'Generate a contract title',
    script: 'return "Contract-" + Math.random().toString(36).slice(2, 10);',
    outputs: { contractTitle: '=result.response' },
  })
  // The record is the one json body row.
  .dataService('create', {
    ...df,
    op: 'create',
    record: { contractTitle: '=js:vars.contractTitle', status: 'Open', priority: 2, dueDate: '2026-08-01', value: 12500.5, isUrgent: true },
  })
  // The filter is a query parameter; `start`/`limit` default to 0/100.
  // `sortBy` becomes the body's `_sortFieldName` (the connector's own RequestField) and
  // `ascending` the `isAscending` query parameter — set both, or the records come back in
  // default order.
  .dataService('queryDue', { ...df, op: 'query', where: "dueDate < '2026-08-04'", limit: 100, sortBy: 'dueDate', ascending: true })
  .dataService('queryUntitled', { ...df, op: 'query', where: 'contractTitle IS NULL', limit: 100 })
  .dataService('update', {
    ...df,
    op: 'update',
    id: '=js:vars.create_response.Id',
    record: { contractTitle: '=js:vars.contractTitle', status: 'Open', priority: 1, dueDate: '2026-08-01', value: 12500.5, isUrgent: true },
  })
  .dataService('get', { ...df, op: 'get', recordId: '=js:vars.update_response.Id', expansionLevel: 3 })
  .endEvent('done', {
    name: 'Done',
    payload: {
      type: 'BPMN.Variables',
      outputRows: [
        { name: 'createdRecord', type: 'json', var: 'createdRecord', source: '=js:vars.create_response' },
        { name: 'dueSoon', type: 'json', var: 'dueSoon', source: '=js:vars.queryDue_response' },
        { name: 'untitled', type: 'json', var: 'untitled', source: '=js:vars.queryUntitled_response' },
        { name: 'retrievedRecord', type: 'json', var: 'retrievedRecord', source: '=js:vars.get_response' },
      ],
    },
  })
  .build();
```
