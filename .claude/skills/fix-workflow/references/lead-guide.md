# Lead Guide

The lead (the parent thread) is where quality is enforced. It turns the user's rules into gates, delegates the work, accepts or rejects what comes back, and owns everything that spans PRs. Typical lead failures: accepting a stale-build run, ordering a wrong fix, reporting state from memory, and merging without a blast-radius run.

## Delegation

| Output needed | Unit | Model tier | Context | Graded by |
|---|---|---|---|---|
| A handful of tool calls, known target | Inline | — | — | — |
| Root cause, independent read, adversarial review of a risky diff | Subagent, read-only | Strongest | Fresh: evidence locations, never the lead's conclusion | Lead verifies each claim against evidence |
| A fix ending in a PR | Session, own worktree, one per root cause | Mid (e.g. Sonnet) | Fresh, self-contained brief | Verification bar + review loop |
| Later review rounds, gap checks | Subagent, read-only | Mid | Fresh + findings ledger + diff since last round | Lead verifies each finding |
| Behavior probe | Subagent | Cheapest (e.g. Haiku) | Only the rule text and a scenario; "don't read other files" | Produced files, graded mechanically |
| Status collection | Subagent | Cheapest | One structured line per PR, read-only | `gh` re-read before reporting |

1. **Tier by the cost of a wrong answer.** Judgement that nobody downstream re-checks runs on the strongest model. A cheap model produces artifacts or facts; it never judges.
2. **Move a judging role to a cheaper model only with evidence.** It must still catch seeded faults. Under budget pressure, reduce tier or breadth, never the bar, and say which was cut.
3. **Test behavior on weak and strong models.** This is a validation requirement, not a cost choice. A bug can show on one tier and not the other.
4. **Probe design.** See [Behavior, step 5](validation-guide.md#behavior).
5. **Root cause is settled before the fixer starts.** The strongest-tier subagent returns the verdict on the cause. Briefs then start the fixer at Step 5 with that verdict attached, or at Step 4 when the cause is still open.
6. **Engineer independence:**
   - a new reviewer every round;
   - two differently framed analyses for a cause that drives several PRs;
   - a second delegate reproduces any claimed fix — the author saying "it works" is the weakest evidence;
   - a blind re-derivation of anything that gets codified, checking what the blind agent could see.
7. **Hand-backs are claims.** Reconcile each one with evidence before it enters the list.

## Briefs

A brief is the contract, because the delegate sees nothing else. Use [session-brief-template.md](../assets/templates/session-brief-template.md). It contains:

- the problem and the proven facts, with hypotheses labelled as claims to refute;
- scope stated as **the cause, wherever it lives**, not a repo: outside the session's repo means an upstream PR or a handoff;
- the sources of truth and how to query them;
- the verification bar as named checks per fix — never "validate it";
- the output format and stop conditions ("if gate X fails, stop and report").

Shared material goes in one notes file the briefs point to.

## Acceptance protocol

1. **Every user rule becomes a gate.** Write it as a question, plus the artifact that answers it. An answer without its artifact counts as not done.

   | Rule | Question | Artifact |
   |---|---|---|
   | Reproduce first | Where is the baseline failure, on the user's surface? | Run id or prompt + answers + designer screenshot / engine output |
   | Verified in the product | Which build ran? | In-app signature pair |
   | No shortcuts | Any prompt, grader, weight, threshold or skip change? | `git diff tests/` + oracle proof |
   | Owning layer | Who produces the defect? | Owner test answers with file:line |
   | General and minimal | What other inputs hit this cause? | New-prompt and variant runs |
   | Review to zero | Which head had the clean pass? | Ledger + head SHA |
   | Honest report | What is unverified? | List in the PR body |

2. **Verify the verifier.** Before trusting a check (the build-swap proof, the lock, the eval harness, a grader), show it failing on a known-bad case. A protocol nobody has seen fail is a claim.
3. **Accept item by item.** Keep the PR in draft and name each missing item ("keep it draft until …"). Rule on every review finding — accepted, rejected with evidence, or exact replacement text — before routing it. When one spot draws findings two rounds running, replace it rather than patch it again.
4. **Check the lead's own rulings.** Any instruction the lead gives that changes behavior (adding a gate, accepting a construct, naming a cause) needs oracle proof first, or a child is told to prove or refute it.
5. **Ask the user's questions yourself before saying "ready":**
   - Is it reviewed to zero on this head?
   - Does it overlap anyone's work?
   - Will it move the number, by how much, and does that depend on someone else?
   - What would I see if this were false?
6. **Re-read before any "ready", "merged" or "green".** Use `gh`, `task.json` and the head SHA. A watcher's last line or a session's report is a claim.
7. **Own the cross-PR concerns:** the blast-radius run before merge, the ship chain to the surface, tracking every open PR, and measured numbers kept apart from estimates.

## Coordination

- **Corrections stick.** A user correction goes into the notes file and the brief file, is broadcast to every running session, and receipt is confirmed. Then fix the whole class: search the other PRs and briefs where it applies.
- **Interrupt, don't queue.** Messages land only at a session's turn end; if the plan changes, interrupt.
- **Ask early for what needs the user.** At launch, list what sessions will need from the user (logins, trust, approvals, tenant) and ask once.
- **Approval does not travel.** Sessions refuse relayed approvals. Starts and deletes run from the user's own turn, or are proposed for the user to start.
- **Respect the limits.** Check the host's limit on concurrent sessions at launch, and queue the rest. Shared stacks and the tenant are locked with owner and expiry. Never two writers on one file.
- **Protect the lead's context.**
  - Act on notifications, with a slow fallback cron.
  - Get status from a cheap collector.
  - Keep round state (items, PRs, locks, picks, created solutions) in a file.
  - Never read full transcripts.
- **Check quiet sessions.** A quiet session may be blocked on a login, a lock or a permission.
- **Measure the delegation.** Per role, track whether output held up: findings that verified, probes that discriminated. Retire or re-tier what doesn't.
