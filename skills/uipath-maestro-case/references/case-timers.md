# Case timers

Wait-for-timer task values read from a case input. Exact signatures: `TimerSpecData` in the SDK API index ([SKILL.md](../SKILL.md#api-index)).

## Duration from a case input

<!-- RULE:case.timer.variable-value -->
1. New timer whose duration comes from case input: write `=js:vars.<id>`, form
   Case Designer saves when variable picked.
   ```ts
   import { casePlan, manualTrigger, rule } from '@uipath/maestro-builder-sdk/case';

   const manual = manualTrigger();
   export default casePlan('timer-hold')
     .trigger(manual)
     .input({ holdFor: { type: 'string', default: 'PT10S' } }, { from: manual })
     .stage('Wait', (s) =>
       s.required().entryWhen(rule('case-entered'))
         .exitWhen(rule('required-tasks-completed'), { marksStageComplete: true })
         .task('Hold', (t) =>
           t.waitForTimer({ duration: '=js:vars.holdFor' }).required().entryWhen(rule('current-stage-entered'))))
     .completeWhen(rule('required-stages-completed'))
     .build();
   ```
   Seeded source (SKILL.md step 5): splice the `.input(...)`, `.stage(...)`
   and `.completeWhen(...)` calls into the decompiled chain, binding the input
   to the seeded trigger (`{ from: trigger1 }`; its plan id is `trigger_1`).
   A seeded stage with no tasks (newer `case init`) is replaced by the
   example's stage, never kept beside it: an empty required stage fails
   `validate --strict` and never completes. Keep a seeded `.completeWhen`
   instead of adding a second, and keep the `casePlan` id, `.name`,
   `.identifier` and `preserveCaseJson(...)`.
2. `<id>` is input's `inputOutputs` id (trigger output's `var`), not display
   name. New `.case.ts` with unique input names: id equals name. Two inputs
   sharing a name get distinct ids (`producer`, `producer2`): give inputs
   unique names, or compile and read id from `variables.inputOutputs[]`. Never
   use random id of `inputs` row (trigger argument slot).
3. Existing timer that already reads variable directly (`=vars.<id>`,
   `=js:(vars.<id>)` from Designer expression editor): keep as is. All three
   forms run.
4. Input holds ISO-8601 duration string (`PT10S`).
5. Give input a default so manual start or `case debug` has value. Never copy
   default into timer as literal: literal timer ignores value case starts with.
6. Needs `uip` 1.207.0+. When `case validate` rejects timer, run
   `uip --version` first. Below 1.207.0: report CLI is older. At 1.207.0+:
   report actual error (e.g. `--strict --sdd` gives
   `STRICT_SDD_TIMER_VALUE_MISMATCH` when expression differs from SDD's value).
   Never fall back to literal.
7. Timer parser rejecting resolved value at runtime faults timer with
   `TimerExpressionArgumentError`. Failed variable lookup can fault with its
   own error first.
