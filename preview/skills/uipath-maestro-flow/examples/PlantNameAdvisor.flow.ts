/**
 * CAPABILITY: invoke a published agent resource.
 *
 * Published coded and low-code agents share the same node family. The release
 * key, name, folder, inputs, and declared returns close the deployed contract.
 * The key comes from `registry search` (the end of the node type
 * `uipath.core.agent.<key>`); the value below stands in for it.
 *
 * Generic scenario: ask a botany advisor for a plant's common name.
 */
import { flow, agent, script, input, out, types, type FlowVars } from '@uipath/maestro-builder-sdk';

export default flow('plant-name-advisor')
  .name('PlantNameAdvisor')
  .version('1.0.0')
  .input({ description: types.string })
  .output({ answer: types.string })
  .step('identifyPlant', agent({
    key: 'PLANT_ADVISOR_RELEASE_KEY',
    name: 'Plant Name Advisor',
    folderPath: 'Shared/botany',
    flavour: 'lowcode',
    inputs: { description: input('description') },
    returns: { commonName: 'string' },
  }))
  .step('recordName', script(recordName))
  .return({ answer: out('recordName') })
  .build();

function recordName($vars: FlowVars) {
  return "plant: " + String($vars.identifyPlant.output.commonName);
}
