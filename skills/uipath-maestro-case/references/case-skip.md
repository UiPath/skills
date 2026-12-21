# Skipping a task

A task skip (an SDD Skip Condition, or "skip X when …" in a request) is a gate on
the task's entry rules: the task starts only while the gate holds.

<!-- RULE:case.skip.entry-gate -->
1. Never write `.skipWhen()`, even where an SDK doc comment shows it. It writes
   `skipCondition`, which compiles to no rule (UiPath/cli#7288, read from the
   compiled output): the task is not skipped. A current `validate` refuses it
   (`CASE_MGMT_TASK_SKIP_CONDITION_IGNORED`); an older one passes it silently.
   Decompiled source that has `.skipWhen('<x>')`: delete the call and gate on
   `<x>` as below. A task `conditions` entry (Case Designer, legacy) is the
   same no-op, but a decompile keeps it inside `preserveCaseJson(...)`, which is
   never hand-edited: leave it, build the gate below with the typed API, and
   report the leftover entry under `Needs:` for the user to clear in the
   Designer.
   - `actionType: "skip"`: gate on its condition as below.
   - `actionType: "run"`: the task runs when `<x>` holds, so add `(<x>)` with no
     negation, the same way: `'=js:(<existing>) && (<x>)'`, or `'=js:<x>'` on a
     rule with no expression, on every rule in every call. `<existing>` and
     `<x>` lose their leading `=` or `=js:`, as in step 3.
   - Rules with no expression form (a stage-complete or timer rule): report
     them under `Needs:`; do not rebuild them.
2. Take the condition without its leading `=` or `=js:`
   (`=vars.skipReview` → `vars.skipReview`). Call it `<skip>`.
3. Put the negated condition on every rule of the task's `entryWhen`, in every
   call (each call is another OR condition, and an ungated one still starts
   the task). Write the gate exactly as below: `validate --strict --sdd` matches
   this shape and reports a missing one as `STRICT_SDD_SKIP_GATE_MISSING`, with
   the gate to write. A rule that already has `!(<skip>)`, as `sdd convert`
   writes it, stays as it is:
   - a rule with no `expression` gets `expression: '=js:!(<skip>)'`;
   - a rule with an `expression` gets `'=js:(<existing>) && !(<skip>)'`, with
     the leading `=` or `=js:` of `<existing>` dropped. Keep the parentheses:
     without them `a || b && !(skip)` gates only `b`;
   - a `when('=js:<existing>')` gate becomes `when('=js:(<existing>) && !(<skip>)')`;
   - an `adhoc` rule's `expression` is gated the same way.
4. A task with no `entryWhen` gets `.entryWhen(when('=js:!(<skip>)'))`
   (`when` takes the task-entry default, `current-stage-entered`).

```ts
.task('Hold For 1 Hour', (t) => t.waitForTimer({ duration: 'PT1H' })
  .entryWhen(rule('current-stage-entered', { expression: '=js:!(vars.skipReview)' })))
```

<!-- RULE:case.skip.never-starts -->
- A gated-out task never starts. A later task that waits for it with
  `selected-tasks-completed` never starts either; on a `runs-sequentially`
  rule the next task in the lane still starts (UiPath/cli#7288). Do not add a
  `selected-tasks-completed` waiter on a task that can be skipped.
- Whether a gated-out required task lets `required-tasks-completed` hold is
  unproven (`RULE:case.skip.live` in
  [case-runtime.md](case-runtime.md#sla-and-runtime-semantics)). When the SDD
  marks the task Required, keep it required, build the gate, and report under
  `Unverified:` that the stage may not complete while `<skip>` is true. Where
  the stage must still finish on that path, report it under `Needs:` as well:
  `RULE:case.skip.live` asks for a separate expression-gated exit or a live
  proof.
