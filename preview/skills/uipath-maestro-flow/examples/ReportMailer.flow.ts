/**
 * CAPABILITY: pass a FILE into a connector operation.
 *
 * An operation input of type `file` (the page `registry describe` prints says
 * `file`, `multipart`) takes a text or an expression, and a `types.file` flow
 * input is the usual source: the value is the Flow Attachment the run was
 * started with, and the connector reads it from there. Write the input flat,
 * by its own name (`file`), beside the other inputs.
 *
 * `connection` and `folder` are the tenant's names for the connection and its
 * folder. Until `registry prepare uipath-microsoft-outlook365 --connection
 * 'Reports Mailbox' --folder Shared` has answered them, `check` prints that
 * command (`LEDGER_ROW_MISSING`) and `compile` writes a placeholder connection.
 *
 * Generic scenario: mail a weekly report file to a recipient.
 */
import { flow, connector, input, types } from '@uipath/maestro-builder-sdk';

export default flow('report-mailer')
  .name('ReportMailer')
  .version('1.0.0')
  .input({ reportFile: types.file, recipient: types.string })
  .output({ sent: types.boolean })
  .step('sendReport', connector(
    'uipath-microsoft-outlook365', 'send-email',
    {
      message: {
        toRecipients: input('recipient'),
        subject: 'Weekly report',
      },
      file: input('reportFile'),
    },
    { connection: 'Reports Mailbox', folder: 'Shared' },
  ))
  .return({ sent: true })
  .build();
