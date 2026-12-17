# Skipping a task

A task skip (an SDD Skip Condition, or "skip X when …" in a request) is a gate on
the task's entry rules: the task starts only while the gate holds.

<!-- RULE:case.skip.entry-gate -->
1. Never `.skipWhen()`, even where an SDK doc comment shows it. It writes
   `skipCondition`, which the runtime never reads: the task runs anyway. A
   current `validate` refuses it (`CASE_MGMT_TASK_SKIP_CONDITION_IGNORED`).
2. Take the condition without its leading `=` or `=js:`
   (`=vars.skipReview` → `vars.skipReview`). Call it `<skip>`.
3. Put the negated condition on every rule of the task's `entryWhen`, in every
   call (each call is another OR condition, and an ungated one still starts
   the task):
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
- A gated-out task never starts, so it never completes. Do not make a later
  task wait on it with `selected-tasks-completed`, and do not leave it in a
  stage's required set: either one waits forever. On a `runs-sequentially`
  rule the next task in the lane still starts (UiPath/cli#7288, read from the
  compiled rules, not from a live run).
