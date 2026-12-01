---
name: fix-workflow
description: "End-to-end workflow for fixing UiPath skill quality problems with proof: coder-eval score drops or chronic task failures (Eval track) and Autopilot / Studio Web dogfooding findings or user bug reports (Field track). Evidence → classify → reproduce (red) → root-cause at the owning layer → minimal fix → verify (green) → review → ship → measure. Use when asked to raise or recover an eval score, explain a drop, or fix dogfooding issues. One bug with an obvious cause and owner→fix it directly."
---

# Fix Workflow

A failing eval task or a dogfooding finding is a symptom. The job is a fix that is proven at the layer that caused it and measured on the surface where it failed. Each step below ends in a **gate**. Do not start a step until the previous gate holds. If a gate can't be met, stop and report which one and why.

## Rules

1. **Cite or say "unproven".** Every claim cites a run id, `task.json` field, file:line at a fetched ref, or command output. Otherwise label it "unproven" and name the check that would settle it. Label projections "estimate".
2. **The product defines correct.** PO.Frontend `origin/develop`, `@uipath/maestro-validation` at latest, the Studio Web canvas, and PO.BpmnEngine are the oracles. The CLI, SDK and skill text are what's under test, never proof.
3. **No shortcuts to green.** Never do any of these to make a task pass: reword a task prompt, loosen a grader, lower a weight, drop a criterion, raise `max_turns` or a timeout, add a skip tag or a suppression. Never reclassify a failure as harness or environment unless a control on the same harness and time window passes. A grader changes only when an oracle shows the agent's output is correct, and it must still reject a known-bad artifact.
4. **Fix the class at the owning layer — boards, not nails.** Make the smallest change that removes the cause for inputs nobody reported. Add no special cases for the reported domain. A fix in the layer you happen to be working in, for a defect another layer produces, is a nail: it hides the hole for you and leaves it for everyone else. Run the [owner test](#owner-test) before writing any fix. Never patch a local copy of frontend logic; call the package, bump it, or fix it upstream.
5. **Must-follow lines go where the agent acts.** That is the file the agent is reading at the moment it acts: SKILL.md, or the reference for the step it is executing. A rule kept somewhere the agent isn't reading at that moment is missed.
6. **n=1 is noise.** One failure that passes on reruns gets a one-line verdict and nothing more.
7. **Approval does not travel.** Deleting, merging, posting, signing in and starting sessions need the user's own words in the session that acts.

## Step 1 — Gather evidence

- **Eval:** read the failing run and the previous 3–4 runs of the **same surface** from blobs ([recipe](references/validation-guide.md#read-an-eval-run)). Build one table: task × run scores, the failed criterion, and its `details`. `weighted_score` is the pass signal; `status: SUCCESS` is not. Diff the skills commits between the last good run and the failing one.
- **Field:** read the whole log, free-text notes included. For each finding capture the verbatim prompt, the answers the user gave, what they saw, surface, model, mode, bundle release, and solution id.

**Gate:** every item has its raw evidence attached. No cause has been written yet.

## Step 2 — Classify

Put each item in one class, with the evidence that places it there:

| Class | Typical evidence |
|---|---|
| environment | Preflight "no connection", connection `Failed`, 401/403, runner login sees no folders |
| harness | Grader "Not logged in", missing sandbox env, judge reading harness text, task the surface can't run |
| grader | The artifact is correct per the oracle, but the grader rejects it: an old or single accepted form, grading a scratch or snapshot copy, grading a command instead of the outcome |
| skill-text | The agent followed, or lacked, a skill line that teaches the wrong shape. Quote the line and the command it caused |
| upstream | The CLI, SDK, frontend package or engine emits the fault |
| release-drift | The fix is on main but not on the branch or bundle the surface runs |
| noise | n=1; passes on reruns |

Read history first. The same partial score every run means a deterministic cause, never noise. A step drop across many tasks on one night means a shared input changed. Diff each failing run against the **last run where the task passed on the same surface**, not against the latest merge. Diff every shared input: skills commit, coder-eval version, `@uipath/cli` version, model, tenant connections.

Before any fix PR is opened, get an **independent read**. Give a fresh subagent the evidence locations and the instruction "evidence only, say unproven otherwise", but not your conclusion. Resolve every disagreement with evidence.

Mark each item's proof status: **proven** (cause and fix), **cause proven, fix unproven**, or **unproven**. Give the user one list, ordered by expected gain, with the arithmetic to the target (`needed = ceil(target × supported_tasks) − passing`).

**Gate:** each item has one class, one evidence pointer and a proof status. An `unproven` item moves to Step 3 only as a reproduction task, never as a fix. Environment and harness items go to their owners and are excluded from the skill signal. The user has seen the list.

## Step 3 — Reproduce (red)

- **Eval:** the red already exists. Confirm it:
  - **Replay the grader.** Run it on the real artifact and get the same verdict.
  - **Check the artifact against the oracle.** If the artifact is correct, reclassify the item as `grader`.
  - **Rule out environment and harness.** Check them for that task on that run.
- **Field:** create the red on the **shipped** build, not local main:
  - **Prove the build.** Use Autopilot with the stock release proven inside the iframe ([recipe](references/autopilot-verification-guide.md)).
  - **Replay faithfully.** Use the verbatim prompt and the same answers to clarifying questions; never dismiss a question card.
  - **Measure a rate.** Run k/n per model, including models the reporter did not name.
  - **Show the symptom.** Open the result on the canvas.
- **Both:** encode the red in a test that fails on baseline: a grader unit test with the real artifact as fixture, a coder-eval task with a natural prompt, or a guard spec.

**Gate:** the red is reproduced on the baseline the surface runs, through the reported code path, and a test encodes it. Otherwise close the item as noise, or defer it with the missing context named.

## Step 4 — Root-cause

1. **Find the producer.** Grep the exact error text or code across skills, CLI, SDK, PO.Frontend and engine, on freshly fetched remote refs. Whoever emits it is where the decision lives.
2. **Is the emitter a copy?** If the CLI or SDK holds a list, rule or default that the frontend owns, diff it against the frontend and against `npm view <PACKAGE> version`. Drift is the cause.
3. **What did the agent have in front of it?** Use the composed skill tree (`npm run skills:build` → `build/skills/<FLAVOR>/`) and the commands it ran. Decide whether the rule was missing, contradictory, unreachable (only in an unopened reference) or outweighed by a stronger cue.
4. **Ask the canvas.** When "correct" is in doubt, build the construct by hand in Studio Web and diff the file ([recipe](references/validation-guide.md#ask-the-canvas)). This check overturned the most wrong conclusions.
5. **Rule hypotheses out.** Write 2–3 competing causes. Run single-variable experiments that rule one out: the same artifact with one construct changed, or unpatched vs patched on the same file. Run experiments alone on the tenant.

**Gate:** the owning layer is named by the file:line that produces the behavior. An oracle file:line defines correct. Every competing hypothesis has been ruled out by a named experiment.

## Step 5 — Fix

### Owner test

Answer all three, with evidence, before writing a fix:

1. **Who produces the defect?** Name the file:line, found by tracing the exact symptom (Step 4).
2. **Would a user hit it through the product without our skill?** For example, through the canvas, or the same CLI command run by hand.
3. **Who else calls that producer?** Other commands, skills, the canvas.

If the producer is not the layer you are in, or more than one consumer is hit, the fix belongs to the producer: open the upstream PR, or hand off with the repro. A local workaround is allowed only as a bridge, and only when all of these hold:

- users are hurt before the upstream fix ships;
- the upstream PR or handoff already exists;
- the change is minimal and labelled interim in the text itself;
- it names its removal trigger (e.g. "remove when `<PACKAGE>` ≥ `<VERSION>` reaches the CLI");
- it is not a copy of frontend logic, a suppression, or a grader change.

A bridge never replaces the upstream fix. Graders never encode it. It is removed by its trigger, not by a later cleanup.

### Then the fix

- Write the fix as one sentence at the owning layer, stated as the class of behavior it corrects.
- Check open PRs touching the same files or rule (`gh pr list --state open --search "<FILE_OR_RULE>"`). Each shared file has one owner.
- If the skill's output form changes, update every grader that reads that form **in the same PR**.
- Grep the changed phrase across SKILL.md, `references/` and every `skill-flavors/*` override that replaces the block. Fix every copy, then confirm the result in `build/skills/<FLAVOR>/`.
- Before running anything, write the pass criteria: which red becomes which green, at which [verification levels](references/validation-guide.md#required-levels), with which negative controls.

**Gate:** the owner test is answered. The diff touches only the cause. The regression test fails on baseline and passes on the branch. `npm run skills:validate` and the touched test suites pass.

## Step 6 — Verify (green)

Run every level the owning layer requires ([table](references/validation-guide.md#required-levels)). Each level gets a **negative control**: something that must still fail, or must not change, still behaves that way.

| Level | Proves | Recipe |
|---|---|---|
| Oracle | The product defines the fixed output as correct | [oracle](references/validation-guide.md#oracle) |
| Replay | The grader or tool is right on the real failed artifact | [replay](references/validation-guide.md#replay) |
| Product | The artifact opens clean on the canvas and runs | [product](references/validation-guide.md#product) |
| Behavior | The agent now does it right on the surface, beyond the reported input | [behavior](references/validation-guide.md#behavior) |
| Suite | Nothing else that reads the changed text broke | [suite](references/validation-guide.md#suite) |

Green counts only when:

- the running build is proven;
- the input, answers and code path match the red run;
- the outcome (file, canvas, debug instance) is graded, never the agent's claim;
- it holds on new natural prompts in other domains and on every model or mode the fix is sensitive to;
- the evidence covers the PR head.

**Gate:** every required level is green with its negative control, recorded in the PR ([template](assets/templates/pr-evidence-template.md)). A level that could not run is listed as "unverified" with the reason.

## Step 7 — Review

Run `/review-to-death` if it is available. Otherwise run fresh read-only reviewers on a strong model. Give them the diff, the evidence and a findings ledger, never your conclusion.

- Validate the PR's claims against the oracle first.
- Any diff that handles behavior another layer produces gets the finding "why not upstream?" until the owner test answers it.
- Verify each finding before fixing it.
- Loop until a full pass finds nothing.
- A section that draws findings 3+ rounds running gets cut or restructured, not patched again.
- After any review fix, re-run every level whose input changed. A grader change re-runs Replay and Suite; a change to text the agent reads re-runs Behavior and Suite. Update the evidence SHA.
- Run CI once, at the end.

**Gate:** zero findings on a fresh pass, no open threads, the description matches the head, CI is green. A CI failure counts as unrelated only when it also fails on main; then rerun it once.

## Step 8 — Ship and measure

1. **Merge in dependency order.** After each merge, re-check the other open PRs.
2. **Follow the ship chain to the failing surface.** Frontend package release → CLI pin bump → Autopilot plugin pins. Skills main → the release branch the nightly runs. Ask the release owner for the pick; never open your own. Where a link in the chain is manual, prefer automating it (a package-lag check, an auto-bump PR): a slow chain is what makes nails tempting.
3. **Keep evidence, then clean up.** Copy cited evidence somewhere durable. Delete the Studio Web solutions you created unless a PR cites them.
4. **Measure on the surface.**
   - **Eval:** read the next two nightlies whose skills commit contains the fix. A task counts as flipped only if it passes in both; otherwise it is partial.
   - **Field:** re-run the original prompt on the shipped bundle and tell the reporter.
5. **Report numbers labelled.** Always give measured raw first. The figure excluding environment/harness errors comes second, listing each excluded task and the control that proves it. Estimates are labelled as estimates. New reds re-enter at Step 2.

**Gate:** the surface that failed shows the fix. Merging alone is not done.

## Eval vs Field at a glance

| | Eval track | Field track |
|---|---|---|
| Red | Exists; **confirm** it is about the skill | **Create** it faithfully on the shipped build |
| Suspect first | Grader, harness, environment | The reporter's scope ("only on Haiku"): measure it |
| Regression test | Usually exists | Usually must be written |
| Main proof | Replay + branch suite run | Proven Autopilot before/after + canvas |
| Done | Next nightly flips | Original prompt passes on the shipped bundle |

## Running it as a lead

The lead is the quality gate. Follow [lead-guide.md](references/lead-guide.md) for delegation, model tiers and the acceptance protocol. The essentials:

- **Delegate by output.** A handful of calls is done inline. A fact or verdict needed this turn goes to a subagent. Anything that ends in a PR goes to a session: one per root cause, own worktree, briefed with [session-brief-template.md](assets/templates/session-brief-template.md). The lead does no leaf work: no fixes, no diff reviews.
- **Every user rule becomes a gate question plus the artifact that answers it.** An answer without its artifact counts as not done.
- **The lead's own behavior-changing rulings need oracle proof,** or a child is told to prove or refute them.
- **The lead owns what no single PR sees:** the blast radius, the ship chain, PR tracking and measured numbers.

## Safe to automate

A fix is eligible to merge on the user's approval, without anyone re-deriving it, only when its PR shows all of the following. The merge itself still needs the user's own words (Rule 7). Anything missing is listed under "Unverified" and a human decides.

1. A red on the baseline, with the run or artifact id.
2. The owner-test answers (producer file:line, product repro, other consumers) and the oracle file:line. For a bridge: the open upstream PR, the in-text interim label and the removal trigger.
3. Every required level green, each with its negative control.
4. Evidence that covers the head.
5. A suite run with no new reds.
6. Zero review findings, and no prompt, grader or weight change without oracle proof.
