/**
 * CAPABILITY: pause mid-flow until a filtered connector event arrives.
 *
 * `waitForEvent` is an action, not a start trigger. The injected event resumes
 * the existing run, and its payload is readable from the wait step's output.
 *
 * `connection` and `folder` are the tenant's own names for the connection and
 * its folder; until `registry prepare` has answered them, `check` prints the
 * command to run (`LEDGER_ROW_MISSING`). The mail-folder id in
 * `where` stands in for the id of the folder the mailbox holds.
 *
 * Generic scenario: wait for the email confirming a planetarium reservation.
 */
import { flow, waitForEvent, script, out, types, type FlowVars } from '@uipath/maestro-builder-sdk';

const CONFIRMATIONS_FOLDER = 'CONFIRMATIONS_MAIL_FOLDER_ID';

export default flow('planetarium-confirmation')
  .name('PlanetariumConfirmation')
  .version('1.0.0')
  .input({ reservationCode: types.string })
  .output({ confirmation: types.string })
  .step('awaitConfirmation', waitForEvent({
    connector: 'uipath-microsoft-outlook365',
    event: 'email-received',
    where: { parentFolderId: CONFIRMATIONS_FOLDER },
    filters: [{ field: 'subject', contains: 'PLANETARIUM' }],
    connection: 'Planetarium Mailbox',
    folder: 'Shared',
  }))
  .step('recordConfirmation', script(recordConfirmation))
  .return({ confirmation: out('recordConfirmation') })
  .build();

function recordConfirmation($vars: FlowVars) {
  return "confirmed " + $vars.start.output.reservationCode + ": " + $vars.awaitConfirmation.output.subject;
}
