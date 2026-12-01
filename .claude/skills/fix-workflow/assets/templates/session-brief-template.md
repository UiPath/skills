<!-- Brief for one fixer session, one root cause. Sessions read their brief and little else: every
     must-follow line is here. Give proven facts and labelled hypotheses; never the proposed fix. -->

# <The behavior to fix, in plain words>

Track: <eval | field>. Start at fix-workflow Step <4 (cause still open) | 5 (cause verdict attached below)>.

## Evidence

- Signal: <task ids + last 3–4 scores | verbatim prompt + answers given>
- Failed criterion / symptom: <description + details | what the user saw>
- Baseline: <surface> @ <release branch commit | bundle release>
- Where: <run ids, blob paths, artifacts, transcripts, solution ids>

## Proven facts

- <fact> — <file:line @ ref | task.json field | run id>

## Hypotheses (rule out, don't confirm)

- <hypothesis> — settled by: <check>

## Rules

1. Cite or say "unproven"; label estimates.
2. Oracle = PO.Frontend `origin/develop`, `@uipath/maestro-validation` latest, the canvas, the engine. CLI/SDK are not proof. Fetch before reading.
3. No prompt rewording, grader loosening, weight change or suppression. Grader changes need oracle proof and a known-bad case.
4. Fix the class with the smallest change, at the owning layer. No special cases for the reported domain; never a local copy of frontend logic. Your scope is the cause, wherever it lives. Run the owner test first; if the producer is outside your repo, open the upstream PR or hand off with the repro. A local bridge needs an open upstream fix and a removal trigger. Must-follow lines go where the agent is reading when it acts.
5. `--profile <PROFILE>` on every `uip`; never sign in or switch tenant — ask the lead with org and tenant.
6. Autopilot: take the lock, prove the release inside the iframe before every run, restore after.
7. Log Studio Web solutions you create; delete at close unless the PR cites them.
8. Deleting, merging, posting, signing in need the user's own words in this session.

## Verification bar

Levels: <Oracle / Replay / Product / Behavior / Suite per the required-levels table>. Negative control per level. Suite globs: <GLOBS>.

## Done

One PR with the evidence section from `pr-evidence-template.md`, reviewed to zero findings, then one CI pass. Report: PR link, red → green per level, unverified items, anything owned by another layer or team. If a gate can't be met, stop and say which and why.
