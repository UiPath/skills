# Minimal shape

```ts
import { bpmn } from '@uipath/maestro-builder-sdk/bpmn';

export default bpmn('notify')
  .name('Notify')
  .flowMode('sequence')
  .var('status', 'string')
  .startEvent('start')
  .task('record', { set: { status: 'ready' } })
  .endEvent('done')
  .build();
```

In sequence mode each element continues to the next, so a process written top to bottom has no `.sequenceFlow()`; branch with `.choose()`, attach handlers in an activity's body, and read `bpmn check --graph` to see the paths that resulted.
The explicit form — `.sequenceFlow('start', 'record')` after the elements, in the default mode — is what `bpmn decompile` writes for an import unless `--style nested` lifts it, and both forms mix freely.

## Nested shape

```ts
export default bpmn('approval')
  .var('action', 'string', { elementId: 'approve' })
  .var('outcome', 'string', { default: 'RUNNING' })
  .startEvent('start')
  .humanTask('approve', { form: { fields: [], outcomes: ['Approved', 'Rejected'] }, outputs: { action: '=Action' } }, (t) => {
    t.onTimer('PT1H', { interrupting: false }, (b) => b.task('remind').endEvent('reminded'));
    t.onError(true, { errorVar: 'failure' }, (b) => b.endEvent('failed', { name: 'Approval failed' }));
  })
  .choose('approved', [
    { when: '=js:vars.action == "Approved"', label: 'Yes', body: (b) => b.task('post') },
    { otherwise: true, label: 'No', body: (b) => b.task('reject') },
  ])
  .endEvent('done')
  .sequenceFlow('start', 'approve')
  .sequenceFlow('approve', 'approved')
  .eventSubProcess('failures', { error: true }, (h) =>
    h.task('record', { set: { outcome: '=js:"FAILED: " + JSON.parse(vars.failures_Error).message' } }).endEvent('recorded', { name: 'Failure recorded' }))
  .build();
```

## Loop over items

One item at a time, keeping one result per item, also for an item that fails.

```ts
import { bpmn } from '@uipath/maestro-builder-sdk/bpmn';

export default bpmn('invoice-batch')
  .name('InvoiceBatch')
  .flowMode('sequence')
  .input('invoices', 'array')
  .var('items', 'array', { elementId: 'start' })
  .var('results', 'array', { default: [] })
  .startEvent('start', { payload: { type: 'BPMN.Variables', outputRows: [{ name: 'Items', type: 'array', source: '=vars.invoices', var: 'items' }] } })
  .subProcess(
    'eachInvoice',
    (sp) =>
      sp
        .flowMode('sequence')
        .startEvent('itemStart')
        .scriptTask('checkInvoice', { name: 'Check invoice', script: 'return { ok: true };' })
        .task('keepResult', { name: 'Keep result', set: { results: '=js:vars.results.concat([{ item: iterator[0].item, ok: true }])' } })
        .endEvent('itemDone')
        .eventSubProcess('itemFailures', { error: true, name: 'Invoice failure' }, (h) =>
          h.task('keepFailure', { name: 'Keep failure', set: { results: '=js:vars.results.concat([{ item: iterator[0].item, ok: false }])' } })
            .endEvent('itemFailed', { name: 'Invoice failed' })),
    { name: 'Check each invoice', loop: { collection: '=js:vars.items', itemVar: 'iterator[0]', sequential: true } },
  )
  .endEvent('done')
  .build();
```

## Wait with a reminder and a deadline

The reminder goes back to the wait; the deadline is a date, so going back doesn't move it.

```ts
import { bpmn } from '@uipath/maestro-builder-sdk/bpmn';

export default bpmn('vendor-document')
  .name('VendorDocument')
  .flowMode('sequence')
  .var('requestKey', 'string')
  .var('dueAt', 'string')
  .startEvent('start')
  .task('prepare', { name: 'Set key and deadline', set: { requestKey: '=js:"DOC-" + Date.now()', dueAt: '=js:new Date(Date.now() + 10 * 24 * 60 * 60 * 1000).toISOString()' } })
  .race('wait', [
    (b) => b.receiveMessage('reply', { name: 'Vendor replied', message: 'VendorReply', reference: '=js:vars.requestKey' }),
    (b) => b.intermediateCatchEvent('reminderDue', { name: 'Reminder due', timer: 'P2D' }).task('remind', { name: 'Remind vendor' }).goto('wait'),
    (b) => b.intermediateCatchEvent('deadline', { name: 'Deadline passed', timer: { date: '=js:vars.dueAt' } }).endEvent('overdue', { name: 'No reply in time' }),
  ])
  .endEvent('received', { name: 'Document received' })
  .build();
```
