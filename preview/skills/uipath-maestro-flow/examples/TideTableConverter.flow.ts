/**
 * CAPABILITY: run a deployed Orchestrator FUNCTION as one step.
 *
 * A function is a small unit of code published as its own resource. `key`
 * becomes part of the node type (`uipath.core.function.<key>`); `name` and
 * `folderPath` locate the deployment. `returns` declares the fields the
 * function hands back so downstream steps can read them.
 *
 * A function is usually deployed into a folder of its OWN name, and the
 * binding's `resourceKey` is `<folderPath>.<name>` — read the folder from the
 * tenant rather than assuming `'Shared'`. The key comes from `registry
 * search`; the value below stands in for it.
 *
 * Generic scenario: convert a tide height between measurement systems.
 */
import { flow, publishedFunction, script, input, out, types, type FlowVars } from '@uipath/maestro-builder-sdk';

export default flow('tide-table-converter')
  .name('TideTableConverter')
  .version('1.0.0')
  .input({ heightFeet: types.number })
  .output({ reading: types.string })
  .step('toMetres', publishedFunction({
    key: 'TIDE_CONVERT_RELEASE_KEY',
    name: 'tide-convert',
    folderPath: 'Shared/tide-convert',
    inputs: { feet: input('heightFeet') },
    returns: { metres: 'number' },
  }))
  .step('formatReading', script(formatReading))
  .return({ reading: out('formatReading') })
  .build();

function formatReading($vars: FlowVars) {
  return String($vars.start.output.heightFeet) + " ft = " + String($vars.toMetres.output.metres) + " m";
}
