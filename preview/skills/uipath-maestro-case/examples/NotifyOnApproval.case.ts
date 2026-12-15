/**
 * NotifyOnApproval — a Case plan that posts a Slack message via an Integration
 * Service connector once a human approval completes.
 *
 * Two required stages:
 *   Approve  — a human `action` task (Action Center approval).
 *   Notify   — a `connector` task that runs Slack `send-message-to-user` after
 *              Approve completes.
 *
 * The connector task names a real connection and folder of the tenant
 * (`Team Slack`, `Shared` here: write the user's own names). It needs two rows
 * in the project's `.flow-sdk/registry` before it checks clean: the operation's
 * definition (`registry prepare uipath.connector.uipath-salesforce-slack.send-message-to-user`)
 * and the answer for the connection (the `registry prepare` command `case check`
 * prints). Until the second is run, `check` warns and `compile` writes a
 * placeholder connection.
 */
import { casePlan, rule } from '@uipath/maestro-builder-sdk/case';

export default casePlan('notify-on-approval')
  .name('NotifyOnApproval')
  .identifier('NOA')
  .stage('Approve', (s) =>
    s
      .required()
      .entryWhen(rule('case-entered'))
      .exitWhen(rule('required-tasks-completed'), { marksStageComplete: true })
      .task('Manager approval', (t) =>
        t
          .action({
            title: 'Approve the request',
            priority: 'High',
            recipient: 'approver@example.test',
            app: { name: 'RequestApproval', folder: 'Shared' },
          })
          .required()
          .entryWhen(rule('current-stage-entered')),
      ),
  )
  .stage('Notify', (s) =>
    s
      .required()
      .entryWhen(rule('selected-stage-completed', { stage: 'Approve' }))
      .exitWhen(rule('required-tasks-completed'), { marksStageComplete: true })
      .task('Post to Slack', (t) =>
        t
          .connector(
            'uipath-salesforce-slack',
            'send-message-to-user',
            // Connector inputs are the op's fields by name (discover them with
            // `uip maestro registry describe uipath.connector.uipath-salesforce-slack.send-message-to-user`).
            // `send_as` is a query parameter; `channel` / `messageToSend` are body fields.
            { channel: '@requester', messageToSend: 'Your request was approved.', send_as: 'bot' },
            { connection: 'Team Slack', folder: 'Shared' },
          )
          .required()
          .entryWhen(rule('current-stage-entered')),
      ),
  )
  .completeWhen(rule('required-stages-completed'))
  .build();
