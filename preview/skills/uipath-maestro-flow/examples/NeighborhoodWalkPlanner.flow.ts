/**
 * CAPABILITY: call a published agentic process and wait for its output.
 *
 * An agentic process is a deployed orchestration rather than an inline model.
 * Its declared output fields become readable after the synchronous step. The
 * release key comes from `registry search`; the value below stands in for it.
 *
 * Generic scenario: ask a community-planning process for a neighborhood walk.
 */
import { flow, agenticProcess, script, input, out, types, type FlowVars } from '@uipath/maestro-builder-sdk';

export default flow('neighborhood-walk-planner')
  .name('NeighborhoodWalkPlanner')
  .version('1.0.0')
  .input({ district: types.string })
  .output({ route: types.string })
  .step('planWalk', agenticProcess({
    key: 'WALK_PLANNER_RELEASE_KEY',
    name: 'Neighborhood Walk Planner',
    folderPath: 'Shared/community-planning',
    inputs: { District: input('district') },
    returns: { RouteName: 'string' },
  }))
  .step('recordRoute', script(recordRoute))
  .return({ route: out('recordRoute') })
  .build();

function recordRoute($vars: FlowVars) {
  return "route: " + String($vars.planWalk.output.RouteName);
}
