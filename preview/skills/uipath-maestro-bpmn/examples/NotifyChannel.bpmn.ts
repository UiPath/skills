/**
 * NotifyChannel — a Maestro BPMN process with an Integration Service **connector**
 * service task: post a Slack message to a channel, between a start and end event.
 *
 * `.connector(...)` emits a `bpmn:sendTask` carrying a `uipath:activity` of type
 * `Intsvc.ActivityExecution` — the connector wiring (connectorKey + connection +
 * method/path/objectName) in a `uipath:context`, the inputs split into
 * path/query/body, output rows, and a process-level `uipath:bindings` block for
 * the connection/folder. The operation's shape comes from the registry lock
 * (`.flow-sdk/registry/`), which `registry prepare` fills; read its page with
 * `registry describe` first.
 *
 * `connection` and `folder` are the REAL names of a connection and of the folder it lives in
 * (here `slack` in `shared`), never invented labels. Until the resolution ledger holds a
 * row for them, `check` warns `LEDGER_ROW_MISSING` and `compile` writes the empty connection
 * id as a placeholder; run the `registry prepare` command `check` prints in its `fix:` line,
 * then `check` and `compile` again from the same directory.
 */
import { bpmn } from '@uipath/maestro-builder-sdk/bpmn';

export default bpmn('notify-channel')
  .name('NotifyChannel')
  .startEvent('start', { name: 'Start' })
  .connector(
    'post',
    'uipath-salesforce-slack',
    'send-message-to-channel',
    { channel: '#general', messageToSend: 'BPMN says hi', send_as: 'bot' },
    { connection: 'slack', folder: 'shared', name: 'Post to Slack' },
  )
  .endEvent('done', { name: 'Done' })
  .sequenceFlow('start', 'post')
  .sequenceFlow('post', 'done')
  .build();
