/**
 * CAPABILITY: invoke a deployed RPA workflow and declare its returned fields.
 *
 * The release key selects the node type (from `registry search`; the value
 * below stands in for it); name and folder locate the deployed automation. `returns` makes the robot's output readable downstream.
 *
 * Generic scenario: ask a robot to count missing tools in a shared workshop.
 */
import { flow, rpaWorkflow, script, input, out, types, type FlowVars } from '@uipath/maestro-builder-sdk';

export default flow('workshop-inventory')
  .name('WorkshopInventory')
  .version('1.0.0')
  .input({ zone: types.string })
  .output({ report: types.string })
  .step('countTools', rpaWorkflow({
    key: 'WORKSHOP_COUNT_RELEASE_KEY',
    name: 'Workshop Tool Count',
    folderPath: 'Shared/community-workshop',
    inputs: { zone: input('zone') },
    returns: { missingTools: 'integer' },
  }))
  .step('formatCount', script(formatCount))
  .return({ report: out('formatCount') })
  .build();

function formatCount($vars: FlowVars) {
  return "missing tools: " + String($vars.countTools.output.missingTools);
}
