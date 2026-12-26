# Pattern: `ai-decision-review`

AI makes a decision; one confidence check auto-actions clear cases and sends the rest to human review. Use this when some items are clear-cut, others require judgment, and someone must stay accountable for the non-trivial ones.

## Why it works

These four carry the shape.
Change one and you are building something else.

- One tunable confidence threshold owns the auto-action/review split.
- Validation comes before that check: malformed output is not low confidence, it is invalid, and it must reach a reviewer carrying the reason; one check handles both "unsure" and "broken" without a second branch.
- Auto and approved-review routes converge at one join, then one outgoing flow reaches one action node. Do not send both directly to the action (for example, `.goto('performAction')` from the review arm): that fake join produces `FAKE_JOIN` from `check`, while `validate` does not.
- Every item exits through a named outcome: auto-actioned or reviewer-rejected.

## Shape

```ts
import { bpmn } from '@uipath/maestro-builder-sdk/bpmn';

export default bpmn('claims-review')
  .name('ClaimsReview')
  .flowMode('sequence')
  .var('aiDecision', 'string', { elementId: 'analyze' })
  .var('aiConfidenceLevel', 'number', { default: 0, elementId: 'analyze' })
  .var('reviewOutcome', 'string', { elementId: 'humanReview' })
  .startEvent('start', { name: 'Claim received', message: 'ClaimReceived' })
  .startAgent('analyze', { name: 'Score claim', process: 'ClaimScorer', folder: 'Shared', outputs: { aiDecision: '=Decision', aiConfidenceLevel: '=Confidence' } })
  .businessRule('validate', { name: 'Validate decision', process: 'ClaimDecisionRules', folder: 'Shared' })
  // Empty confident and approved arms fall through to the emitted merge join.
  .choose('confidenceGate', [
    { when: '=js:vars.aiConfidenceLevel >= 0.85 && vars.validate_businessRuleResponse && vars.validate_businessRuleResponse.decision1 && vars.validate_businessRuleResponse.decision1.passed === true', label: 'High confidence', body: (b) => b },
    {
      otherwise: true,
      label: 'Low confidence',
      body: (b) =>
        b.humanTask('humanReview', { name: 'Review claim', form: { fields: [], outcomes: ['Approve', 'Reject'] }, outputs: { reviewOutcome: '=Action' } })
          .choose('postReviewGate', [
            { when: '=js:vars.reviewOutcome == "Approve"', label: 'Approved', body: (a) => a },
            { otherwise: true, label: 'Rejected', body: (a) => a.endEvent('endRejected', { name: 'Rejected by reviewer' }) },
          ]),
    },
  ])
  .scriptTask('performAction', { name: 'Settle claim', script: 'return { settled: true };' })
  .endEvent('endActioned', { name: 'Claim settled' })
  .build();
```

The empty confident and approved arms emit `confidenceGate_join` before `performAction`, joining auto and approved-review routes; the rejected arm ends and cannot reach it.

| Node | Builder | Role |
| --- | --- | --- |
| `start` | `.startEvent()` with `message` | Entry |
| `analyze` | `.startAgent()` | Placeholder · insertion point |
| `validate` | `.businessRule()` | Mechanism |
| `confidenceGate` | `.choose()` | Mechanism |
| `confidenceGate_join` | implied by the two arms that fall through | Mechanism, joins the auto and approved routes |
| `performAction` | the statement after the choose | Placeholder · Mechanism: bind the target, but keep it one node after the choose |
| `humanReview` | `.humanTask()` | Mechanism |
| `postReviewGate` | `.choose()` inside the review arm | Mechanism |
| `endActioned` | `.endEvent()`, named | Mechanism |
| `endRejected` | `.endEvent()`, named | Mechanism |

`0.85` is illustrative: tune it from wrong auto-action cost versus needless review; it is the tuning knob, not the definition.

| Variable | Type | Default | Holds |
| --- | --- | --- | --- |
| `aiDecision` | string | | Categorical decision |
| `aiRationale` | string | | Analyzer reasoning, where produced |
| `aiConfidenceLevel` | number | `0` | Confidence, 0–1 |
| `validationFailures` | jsonSchema | | Why validation failed |
| `reviewOutcome` | string | | `Approve` or `Reject` |
| `reviewerRationale` | string | | Reviewer's free-text reasoning |

The confidence default `0` sends an unmapped score to review (for example, a wrong output path or a skipped node); `0.95` would auto-action every unmapped item. The check takes the automatic route only when `vars.validate_businessRuleResponse` and its `decision1` are both present and `passed === true`. A missing `decision1` must not throw, and the string `"false"` is not a pass. A separate process variable follows the update in [Work dispatch](../bpmn-runtime.md#http-and-orchestrator-work). The example omits `aiRationale`, `validationFailures`, and `reviewerRationale`; map them from the analyzer and rule, and from the form field, each scoped to its writer (`elementId: 'analyze'`, `'validate'`, and `'humanReview'` for `reviewerRationale`) when needed for review or audit. Names are recommended, not required; when inserting into a process that already holds one under another name, bind to the existing one; when another node or the process already owns it, write it with `updates` ([Variable owners](../bpmn-runtime.md#variables-and-the-process-contract)).

## Variants

| Variant | Question | Delta |
| --- | --- | --- |
| Single reviewer | — | Shape above |
| Tiered reviewer | Do reviewers differ in authority? | A check on the stakes, and two reviewer paths |
| Verification chain | Is a wrong auto-action costlier than a second AI call? | Second analyzer before validation |

**Tiered reviewer.** Declare both gateways because each has multiple incoming routes: `seniorGate` before `seniorReview` (high stakes or junior `Escalate`) and `mergeGate` before `performAction` (confident, junior approve, or senior approve). Fall-through cannot express these: declare each with `.exclusiveGateway(id)`, route every path with `.goto(id)`, and give its one output with `.sequenceFlow(id, next)` because a bare gateway's outgoing flow is never implied.

```ts
  .choose('stakesGate', [
    { when: '=js:vars.stakesValue >= 5000', label: 'High stakes', body: (b) => b.goto('seniorGate') },
    { otherwise: true, label: 'Low stakes', body: (b) => b.choose('confidenceGate', [ /* arms end in .goto('mergeGate'), .goto('seniorGate') or an end event */ ]) },
  ])
  .exclusiveGateway('seniorGate', { name: 'Senior review' })
  .humanTask('seniorReview', { form: { fields: [], outcomes: ['Approve', 'Reject'] }, outputs: { seniorOutcome: '=Action' } })
  .choose('seniorVerdict', [
    { when: '=js:vars.seniorOutcome == "Approve"', label: 'Approved', body: (c) => c.goto('mergeGate') },
    { otherwise: true, label: 'Rejected', body: (c) => c.endEvent('endSeniorRejected', { name: 'Rejected by senior' }) },
  ])
  .exclusiveGateway('mergeGate', { name: 'Approved' })
  .task('performAction')
  .endEvent('endActioned', { name: 'Actioned' })
  .sequenceFlow('seniorGate', 'seniorReview')
  .sequenceFlow('mergeGate', 'performAction')
```

Senior review intentionally has no `Escalate` outcome: another escalation would loop. Add `stakesValue` (number, owned by the node that writes it), a domain signal such as loan amount or claim value, and `seniorOutcome` (string, `elementId: 'seniorReview'`); `5000` is illustrative.

**Verification chain.** Insert `.startAgent('verifier', …)` between `analyze` and `validate`, and require agreement in the check:
`'=js:vars.aiConfidenceLevel >= 0.85 && vars.verifierConfidence >= 0.85 && vars.verifierDecision == vars.aiDecision && vars.validate_businessRuleResponse && vars.validate_businessRuleResponse.decision1 && vars.validate_businessRuleResponse.decision1.passed === true'`.
Add `verifierDecision` (string) and `verifierConfidence` (number), both with `elementId: 'verifier'`. Bind the verifier to a **different model**: the same model shares blind spots and verifies nothing.

## What to bind

- **`analyze`**: Bind the runtime decision producer: UiPath agent (`.startAgent()`), Document Understanding, or both. Never choose categories or hardcode a result while authoring. Its `outputs` keys are the variables it owns (`aiDecision`, `aiConfidenceLevel`); values read the agent result (`'=Decision'`, `'=Confidence'`: the agent's output arguments). A key matching the agent argument but not the variable name leaves the check's inputs at their defaults.
- **`performAction`**: Bind the downstream ERP, CRM, case system, or outbound message with `.connector()`, `.http()`, or `.startProcess()`.
- **`validate`**: Use `.businessRule()` for the deployed BusinessRules package addressed by name. Its result is keyed by the decision's `OutputArguments` property name (such as `decision1`), not display name.
- **`humanReview`**: Use `.humanTask()` and route `postReviewGate` on the exact variable its `outputs` maps `=Action` into, not a copy.
- **Review SLA**: the Task timer, a Studio Web task-panel setting `.humanTask()` cannot write; the user sets it there. See [Human tasks](../bpmn-runtime.md#human-task-outcomes).

## Adapting it

If the process already scores items, insert only `validate` onward, check its existing score, and do not add an analyzer.

If the action already exists, decompile an imported process with `--style nested` ([Brownfield](../bpmn-runtime.md#brownfield-editing)), place `confidenceGate` directly before that action, and make the action the statement after it. Keep its id: `merge` keys on it, and renaming it is a delete plus an add. Do not route both new paths into the action; that creates the fake join described above.

`validate` is the only load-bearing step you can remove, and only when its mechanism is vacuous rather than unwanted: if schema-constrained analyzer output cannot be malformed, route on confidence alone. If malformed output is merely unlikely, keep validation. Keep both named end events regardless, for the audit trail.

## Composing

Nested inside `high-volume-batch`, this becomes the per-item sub-process. Pair it with `failure-escalation` so failures in `analyze` or `performAction` do not vanish. See [composing-guide.md](composing-guide.md).
