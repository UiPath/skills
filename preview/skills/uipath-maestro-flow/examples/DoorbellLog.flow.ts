/**
 * CAPABILITY: a flow that STARTS on a connector event (`onEvent` trigger).
 *
 *     .trigger(onEvent({
 *       connector: 'uipath-http-webhook',
 *       event: 'http-webhook',
 *       connection: 'Doorbell Webhook', folder: 'Shared',   // the tenant's names
 *     }))
 *
 * There is no manual start: the event IS the start, and its payload arrives on
 * `$vars.start.output`. For the HTTP Webhook connector the CONNECTION is the
 * subscription's scope (each connection has its own URL), so there are no event
 * parameters and no `where` — naming the connection is what points the flow at
 * a URL at all. `connection` is the connection's name and `folder` its folder,
 * as the tenant spells them. Until `registry prepare uipath-http-webhook
 * --connection 'Doorbell Webhook' --folder Shared` has answered them, `check`
 * prints that command as `LEDGER_ROW_MISSING` and `compile` writes a
 * placeholder connection. A local run subscribes to nothing; a start trigger's payload is
 * supplied AS FLOW INPUT for the dry run.
 *
 * Generic scenario: a smart doorbell posts to a webhook; the flow logs who rang.
 */
import { flow, script, onEvent, out, types, type FlowVars } from '@uipath/maestro-builder-sdk';

export default flow('doorbell-log')
  .name('DoorbellLog')
  .version('1.0.0')
  .output({ entry: types.string })

  .trigger(onEvent({
    connector: 'uipath-http-webhook',
    event: 'http-webhook',
    connection: 'Doorbell Webhook',
    folder: 'Shared',
  }))

  // `request_body` is TEXT — parse it, and handle a body that is not JSON, since
  // a webhook's body is whatever the caller sent.
  .step('readPing', script(readPing))
  .return({ entry: out('readPing', 'entry') })

  .build();

function readPing($vars: FlowVars) {
  var raw = $vars.start.output.request_body;
  var who = "unknown";
  try { who = JSON.parse(raw).visitor || "unknown"; } catch (e) { who = "unparseable"; }
  return { entry: "doorbell: " + who + " rang" };
}
