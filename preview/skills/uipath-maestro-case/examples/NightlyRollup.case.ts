/**
 * NightlyRollup — a Case plan started by MULTIPLE triggers: a manual entry point
 * plus two schedules. All three fire the single Run stage via its `case-entered`
 * entry (there are no edges — the trigger nodes just subscribe the start signal).
 *
 *   manual                              — someone kicks it off on demand.
 *   timer R/PT1H                        — every hour, unbounded.
 *   timer R5/PT24H                      — 5 times, every 24 hours.
 *
 * A manual trigger emits a `case-management:Trigger` node with no `data.uipath`; a
 * timer adds `data.uipath = { serviceType:'Intsvc.TimerTrigger', timerType:
 * 'timeCycle', timeCycle }`.
 * No registry entry is needed — check with `uip maestro case check`, compile with
 * `uip maestro case compile`, then run `uip maestro case validate`.
 */
import { casePlan, rule, manualTrigger, timerTrigger } from '@uipath/maestro-builder-sdk/case';

export default casePlan('nightly-rollup')
  .name('NightlyRollup')
  .identifier('NR')
  .trigger(manualTrigger({ name: 'Manual start' }))
  .trigger(timerTrigger({ every: 'R/PT1H', name: 'Hourly' }))
  .trigger(timerTrigger({ every: 'R5/PT24H', name: 'Daily (5×)' }))
  .stage('Run', (s) =>
    s
      .required()
      .entryWhen(rule('case-entered'))
      .exitWhen(rule('required-tasks-completed'), { marksStageComplete: true })
      .task('Roll up', (t) =>
        t.rpa('RollupWorker', { folder: 'Shared' }).required().entryWhen(rule('current-stage-entered')),
      ),
  )
  .completeWhen(rule('required-stages-completed'))
  .build();
