/**
 * CAPABILITY: a human task whose form is supplied by a deployed Action App.
 *
 * The flow identifies the app and binds values to the app's own input names.
 * Outcomes still belong to the flow and are read through `Action`.
 *
 * Generic scenario: let a studio coordinator approve a pottery kiln firing.
 */
import { flow, hitl, script, input, out, types, type FlowVars } from '@uipath/maestro-builder-sdk';

export default flow('kiln-review')
  .name('KilnReview')
  .version('1.0.0')
  .input({ pieceName: types.string, targetCelsius: types.number })
  .output({ decision: types.string })
  .step('reviewFiring', hitl({
    variant: 'action-app',
    title: 'Kiln firing review',
    priority: 'Medium',
    app: {
      name: 'Kiln Firing Review',
      key: 'KILN_REVIEW_APP_KEY',
      folderPath: 'Shared',
      inputs: {
        'Piece Name': input('pieceName'),
        'Target Celsius': input('targetCelsius'),
      },
    },
    outcomes: ['Fire', 'Hold'],
  }))
  .step('recordDecision', script(recordDecision))
  .return({ decision: out('recordDecision') })
  .build();

function recordDecision($vars: FlowVars) {
  const action = $vars.reviewFiring.output.Action;
  return action === 'Fire'
    ? 'scheduled:' + $vars.start.output.pieceName
    : 'held:' + $vars.start.output.pieceName;
}
