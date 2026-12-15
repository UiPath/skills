# Milestones

Author case and stage milestones, and wait on them with `milestones-recorded`. Links resolve against this file's folder.

<!-- RULE:case.milestones.semantics -->
- A milestone is a named stamp the plan records when its rules fire (the
  Designer shows it as progress). `casePlan().milestone(name, rules?)` makes a
  case milestone and `stage.milestone(name, rules?)` a stage milestone. A
  `rule('milestones-recorded', { milestones })` waits until every milestone it
  names is recorded. A milestone given no rules, or `[]`, is never recorded
  (`MILESTONE_NEVER_RECORDS` when a rule waits on it).

<!-- RULE:case.milestones.when-not -->
- Do not add a milestone per stage completion. Add one only when the SDD or
  the user names a business moment, or when something in the plan must wait on
  it.

<!-- RULE:case.milestones.rules -->
- A case milestone takes `case-entered`, `selected-stage-completed`,
  `selected-stage-exited`, `required-stages-completed` and `sla-status-change`.
  A new stage milestone takes `selected-tasks-completed`, `task-exited` and
  `sla-status-change`: the Designer offers only these. A saved stage milestone
  may also carry `selected-stage-completed` or `selected-stage-exited` from an
  older Designer; the SDK accepts them without a warning, so leave them as they
  are in a brownfield edit, and do not author them. Another kind still compiles,
  but the Designer does not offer it (`MILESTONE_RULE_NOT_ALLOWED`, a warning).
  `when(expression)` in a case milestone defaults to `case-entered`.

<!-- RULE:case.milestones.stage-trigger -->
- A stage milestone needs an explicit trigger: `when(expression)` there
  refuses at compile (`MILESTONE_WHEN_NEEDS_TRIGGER`), since it has no event
  to gate and would never record. Name the rule and pass the gate as its
  expression: `rule('selected-tasks-completed', { tasks: ['Collect Docs'],
  expression: '=js:...' })`.

<!-- RULE:case.milestones.placement -->
- Put `milestones-recorded` on a stage entry, a task entry, or
  `completeWhen`/case exit. Never put it on a stage exit
  (`MILESTONES_RECORDED_PLACEMENT`, a warning). A stage entry that waits on its
  own stage's milestone draws `MILESTONE_OWN_STAGE_ENTRY`.

<!-- RULE:case.milestones.refs -->
- `milestones` takes names, or `{ stage?, milestone }` objects (below). A
  string `'Stage/Name'` is matched first, as stage `Stage`'s milestone `Name`.
  Otherwise a bare `'Name'` is the case milestone of that name, and otherwise
  the only stage milestone of that name. An object matches exactly. An
  unknown name refuses at compile (`UNKNOWN_MILESTONE_REF`), and a bare name found in several stages with no
  case milestone refuses too (`MILESTONE_REFERENCE_AMBIGUOUS`): qualify it.
  A name is non-blank (`MILESTONE_NAME_MISSING`), has no `:` or `.`
  (`MILESTONE_NAME_INVALID`) and is unique within one list, the case's or one
  stage's (`MILESTONE_NAME_DUPLICATE`); two stages may share a name. A
  `milestones-recorded` rule with no `milestones` is `RULE_MILESTONES_REQUIRED`.
  The errors above fail `check`; the warnings do not.
<!-- RULE:case.milestones.slash -->
- Never put `/` in a milestone name you author. A name may contain it, but the
  reference `'Review/Approved'` resolves to stage `Review`'s milestone
  `Approved` before a case milestone named `Review/Approved`, so a gate on the
  case milestone silently waits on the stage one instead. A bare name a case
  milestone shares with a stage milestone resolves to the case milestone
  (`MILESTONE_REFERENCE_SHADOWED`): qualify the stage one. To name a milestone
  unambiguously, pass an object instead of a string: `{ stage: 'Review',
  milestone: 'Ready' }` names stage `Review`'s milestone `Ready`, and
  `{ milestone: 'Review/Ready' }` names the case milestone of exactly that
  name, whatever `/` it contains. When a saved plan already has a `/` in a
  name, keep the name and reference it with the object form.

  ```ts
  casePlan('claims')
    .milestone('Claim Approved', rule('selected-stage-completed', { stage: 'Review' }))
    .stage('Review', s => s
      /* ... */
      .milestone('Docs Collected', rule('selected-tasks-completed', { tasks: ['Collect Docs'] })))
    .stage('Payout', s => s
      /* ... */
      .entryWhen(rule('milestones-recorded', { milestones: ['Claim Approved'] })))
  ```

<!-- RULE:case.milestones.cli -->
- The SDK and `uip` must both know milestones. An older SDK answers
  `UNKNOWN_RULE` for `milestones-recorded` at `check`/`compile`, or rejects
  `.milestone`. A `uip` that knows milestones lists `milestones-recorded` in
  the `RuleTypes` of the `stage-entry` scope of `uip maestro case rule-types
  list --output json` (`Data.Scopes[]` whose `Scope` is `stage-entry`). An
  older `uip` lists it only under `Unscoped`, so finding the name elsewhere in
  the output does not count.
  Milestones need SDK 6.129.0 or later and `uip` 1.209.0 or later.
<!--skill-flavor:milestones-upgrade:start-->
  Upgrade the one that is behind (the SDK with `npm install -g
  "@uipath/maestro-builder-sdk@^6.101.0"`), then compile. If `uip` still does not
  list `milestones-recorded` after the upgrade, no `uip` on this machine
  supports it yet: stop and tell the user. Do not author a milestone or the
  rule, and never write a different rule in its place. Never remove a
  milestone or rule the plan already has to pass.
<!--skill-flavor:milestones-upgrade:end-->
