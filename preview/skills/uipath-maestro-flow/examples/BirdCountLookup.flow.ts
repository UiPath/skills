/**
 * CAPABILITY: run a deployed API workflow as one flow step.
 *
 * The release key selects the published node (read it from `registry search`;
 * the value below stands in for it); name and folder locate the deployment.
 * Declared returns make its response readable and typed. `registry prepare
 * uipath.core.api-workflow.<key>` puts the node's definition in the lock, so
 * `check` judges `inputs` against it.
 *
 * Generic scenario: look up the latest bird count for a nature reserve.
 */
import { flow, apiWorkflow, input, out, types } from '@uipath/maestro-builder-sdk';

export default flow('bird-count-lookup')
  .name('BirdCountLookup')
  .version('1.0.0')
  .input({ reserve: types.string })
  .output({ count: types.number })
  .step('lookupCount', apiWorkflow({
    key: 'BIRD_COUNT_RELEASE_KEY',
    name: 'Reserve Bird Count',
    folderPath: 'Shared/nature-observations',
    inputs: { reserve: input('reserve') },
    returns: { ObservedBirds: 'integer' },
  }))
  .return({ count: out('lookupCount', 'ObservedBirds') })
  .build();
