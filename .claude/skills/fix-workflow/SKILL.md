---
name: fix-workflow
description: "End-to-end workflow for fixing UiPath skill quality problems with proof: coder-eval score drops or chronic task failures (Eval track) and Autopilot / Studio Web dogfooding findings or user bug reports (Field track). Evidence → classify → reproduce (red) → root-cause at the owning layer → minimal fix → verify (green) → review → ship → measure, plus how the lead delegates and accepts work. Use when asked to raise or recover an eval score, explain a drop, or fix dogfooding issues. One bug with an obvious cause and owner→fix it directly."
---

# Fix Workflow

A failing eval task or a dogfooding finding is a symptom. The job is a fix that is proven at the layer that caused it and measured on the surface where it failed. Each step ends in a **gate**. Do not start a step until the previous gate holds. If a gate can't be met, stop and report which one and why.

Placeholders used below:

- `<PROFILE>`: the `uip` login profile for the test org and tenant. Confirm it with `uip login status --profile <PROFILE> --output json` before any upload or delete.
- `<PO_FRONTEND>`, `<PO_BPMN_ENGINE>`: local checkouts. Fetch them first and read them at `origin/develop` / `origin/main`.

The user names the org and tenant. Agents never sign in or switch tenant themselves.

## Rules

1. **Cite or say "unproven".** Every claim cites a run id, `task.json` field, file:line at a fetched ref, or command output. Otherwise label it "unproven" and name the check that would settle it. Label projections "estimate".
2. **The product defines correct.** PO.Frontend `origin/develop`, `@uipath/maestro-validation` at latest, the Studio Web canvas, and PO.BpmnEngine are the oracles. The CLI, SDK and skill text are what's under test, never proof.
3. **No shortcuts to green.** Never do any of these to make a task pass: reword a task prompt, loosen a grader, lower a weight, drop a criterion, raise `max_turns` or a timeout, add a skip tag or a suppression. Never reclassify a failure as harness or environment unless a control on the same harness and time window passes. A grader changes only when an oracle shows the agent's output is correct, and it must still reject a known-bad artifact.
4. **Boards, not nails.** Fix the class at the layer that produces the defect, with the smallest change that removes the cause for inputs nobody reported. Add no special cases for the reported domain. A fix in the layer you happen to be in, for a defect another layer produces, is a nail: it hides the hole for you and leaves it for everyone else. Run the [owner test](#owner-test) before writing any fix. Never patch a local copy of frontend logic; call the package, bump it, or fix it upstream.
5. **Must-follow lines go where the agent acts.** That is the file the agent is reading at the moment it acts. A rule kept somewhere else is missed.
6. **n=1 is noise.** One failure that passes on reruns gets a one-line verdict and nothing more.
7. **Approval does not travel.** Deleting, merging, posting, signing in and starting sessions need the user's own words in the session that acts.

## Step 1 — Gather evidence

- **Eval:** read the failing run and the previous 3–4 runs of the **same surface** ([recipe](#read-an-eval-run)). Build one table: task × run scores, the failed criterion, and its `details`. `weighted_score` is the pass signal; `status: SUCCESS` is not.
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

Reading the history:

- The same partial score every run means a deterministic cause, never noise.
- A step drop across many tasks on one night means a shared input changed.
- Diff each failing run against the **last run where the task passed on the same surface**, not against the latest merge. Diff every shared input: skills commit, coder-eval version, `@uipath/cli` version, model, tenant connections.

Before any fix PR is opened, get an **independent read**: a fresh subagent gets the evidence locations and "evidence only, say unproven otherwise", but not your conclusion. Resolve every disagreement with evidence.

Mark each item's proof status: **proven** (cause and fix), **cause proven, fix unproven**, or **unproven**. Give the user one list, ordered by expected gain, with the arithmetic to the target: `needed = ceil(target × supported_tasks) − passing`.

**Gate:** each item has one class, one evidence pointer and a proof status. An `unproven` item moves to Step 3 only as a reproduction task, never as a fix. Environment and harness items go to their owners and are excluded from the skill signal. The user has seen the list.

## Step 3 — Reproduce (red)

- **Eval:** the red already exists. Confirm it:
  - **Replay the grader.** Run it on the real artifact and get the same verdict.
  - **Check the artifact against the oracle.** If the artifact is correct, reclassify the item as `grader`.
  - **Rule out environment and harness.** Check them for that task on that run.
- **Field:** create the red on the **shipped** build, not local main:
  - **Prove the build.** Use Autopilot with the stock release proven inside the iframe ([protocol](#autopilot-protocol)).
  - **Replay faithfully.** Use the verbatim prompt and the same answers to clarifying questions; never dismiss a question card.
  - **Measure a rate.** Run k/n per model, including models the reporter did not name.
  - **Show the symptom.** Open the result on the canvas.
- **Both:** encode the red in a test that fails on baseline: a grader unit test with the real artifact as fixture, a coder-eval task with a natural prompt, or a guard spec.

**Gate:** the red is reproduced on the baseline the surface runs, through the reported code path, and a test encodes it. Otherwise close the item as noise, or defer it with the missing context named.

## Step 4 — Root-cause

1. **Find the producer.** Grep the exact error text or code across skills, CLI, SDK, PO.Frontend and engine, on freshly fetched remote refs. Whoever emits it is where the decision lives.
2. **Is the emitter a copy?** If the CLI or SDK holds a list, rule or default that the frontend owns, diff it against the frontend and against `npm view <PACKAGE> version`. Drift is the cause.
3. **What did the agent have in front of it?** Use the composed skill tree (`npm run skills:build` → `build/skills/<FLAVOR>/`) and the commands it ran. Decide whether the rule was missing, contradictory, unreachable (in a file the agent wasn't reading) or outweighed by a stronger cue.
4. **Ask the canvas.** When "correct" is in doubt, build the construct by hand in Studio Web and diff the file ([recipe](#ask-the-canvas)). This check overturned the most wrong conclusions.
5. **Rule hypotheses out.** Write 2–3 competing causes. Run single-variable experiments that rule one out: the same artifact with one construct changed, or unpatched vs patched on the same file. Run experiments alone on the tenant, repeat any result that could be transient, and include a control that changes an unrelated property.

**Gate:** the owning layer is named by the file:line that produces the behavior. An oracle file:line defines correct. Every competing hypothesis has been ruled out by a named experiment.

## Step 5 — Fix

### Owner test

Answer all three, with evidence, before writing a fix:

1. **Who produces the defect?** The file:line from Step 4.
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
- Before running anything, write the pass criteria: which red becomes which green, at which [levels](#required-levels), with which negative controls.

**Gate:** the owner test is answered. The diff touches only the cause. The regression test fails on baseline and passes on the branch. `npm run skills:validate` and the touched test suites pass.

## Step 6 — Verify (green)

Run every level the owning layer requires ([table](#required-levels)). Each level has a pass criterion, a **negative control** (something that must still fail or must not change), and evidence that **does not count**.

Green counts only when:

- the running build is proven;
- the input, answers and code path match the red run;
- the outcome (file, canvas, debug instance) is graded, never the agent's claim;
- it holds on new natural prompts in other domains and on every model or mode the fix is sensitive to;
- the evidence covers the PR head.

### Oracle — the product defines the fixed output as correct

- **Contract.** `git -C <PO_FRONTEND> grep -n '<SYMBOL_OR_STRING>' origin/develop`. Read the frontend's writer (serializer, form controls), not only a design schema: the two disagree.
- **Runtime.** Take the incident code from a debug run, `git -C <PO_BPMN_ENGINE> grep -n '<CODE>' origin/main`, and read how the engine parses the element.
- **Canvas validator**, from a scratch folder with the latest version installed (`npm view @uipath/maestro-validation version`):
  ```bash
  node -e 'const {validateBpmnXml}=require("@uipath/maestro-validation/xml");console.log(JSON.stringify(validateBpmnXml(require("fs").readFileSync(process.argv[1],"utf8")),null,2))' <BPMN_FILE>
  ```
  Its limits:
  - It can resolve fewer reference sites than the canvas UI.
  - It migrates the file before validating.
  - So a clean result is necessary but not sufficient for any claim about what the user sees. Back that claim with Product.

**Pass:** a file:line at a named SHA defines the fixed output as correct, and the validator reports nothing the agent introduced.
**Negative control:** the validator flags the baseline artifact, or a known-bad mutation of it.
**Does not count:**

- `uip … validate` output (it must equal the package; if it differs, the CLI is the bug);
- the skill's own examples;
- SDK behavior;
- an unfetched checkout;
- an older validator version.

### Replay — the grader or tool is right on the real failed artifact

1. Download the real artifact from the failed run, or the user's solution.
2. The old grader or tool reproduces the wrong verdict.
3. The new one gives the correct verdict.
4. Change only the disputed construct to known-bad forms, covering every way the new pattern could over-match: other directories, scratch or snapshot copies, variable paths. The new one fails each.
5. Re-grade this task's artifacts from the last 5 runs with both graders. Every verdict that flips must be correct per the oracle.
6. Commit the real artifact as a fixture with both cases. File-discovering graders also run on a tree holding scratch copies and hidden snapshot folders.
7. Graders fail closed: an unreadable report is a failure. Assertions that can't fail, regexes that match a superset, and tests that reuse the code's own pattern are findings.
8. Run the real task once before calling a grader correct. A grader tested only against fixtures you wrote can demand a shape the skill never teaches.
9. Upstream tools: run the unpatched and patched builds on the same input file and diff the outputs.

**Pass:** steps 2–5 hold.
**Negative control:** step 4.
**Does not count:**

- a synthetic fixture written to fit the new grader;
- an artifact from a different run than the one cited.

### Product — the artifact opens clean on the canvas and runs

1. **Open.** `uip solution upload <SOLUTION_DIR> --profile <PROFILE> --output json`.
   - Read `Data.Action`, imported or overwritten. Never upload over a reference solution.
   - Open `Data.DesignerUrl` in the built-in browser pane, or a debug Chrome over CDP: `PUT /json/new?<URL>` for your own tab, `Runtime.evaluate`, `Input.dispatchMouseEvent` for real clicks, `Page.captureScreenshot`.
   - Check validation markers, unresolved-variable banners, and which editor each expression opens in.
2. **Read what the canvas would write.** Use the Properties panel's XML tab on the element and compare it with the agent's output.
3. **Run.** Studio Web debug, or `uip maestro bpmn debug <PROJECT_DIR> --profile <PROFILE> --output json`. Then `uip maestro bpmn instances …` / `uip maestro bpmn incidents …` (see `--help`) for status, incident codes and variables. Use the org and tenant the failing runs used.
4. **Round-trip.** Save the agent's file from the canvas and diff it. Whatever the canvas rewrites is the contract.
5. Strip side effects (messages, posts) out of probe processes. Log every solution you create and delete it at close unless a PR cites it.

**Pass:** no markers or banners; expressions open in the intended editor; debug completes with the expected outputs, or the PR states that the task is not runnable.
**Negative control:** the baseline artifact shows the symptom or faults.
**Does not count:**

- screenshots from anything other than the Studio Web designer;
- a successful build with a runtime fault;
- a debug run done concurrently with another on the same tenant.

#### Ask the canvas

When what correct looks like is in doubt:

1. Create a new BPMN project in Studio Web.
2. Build the smallest piece by hand: pick the variable in the expression picker, add the process input, add the connector step.
3. Save, and copy `solutionId` from the designer URL.
4. `uip solution download <SOLUTION_ID> -d <DIR> --extract --profile <PROFILE> --output json`.
5. `diff -r` against the agent's output, then settle each difference with Oracle.

### Behavior — the agent now does it right on the surface, beyond the reported input

Pick the surface by the signal:

- a nightly-red task is re-run through the eval harness on the branch (Suite, with the surface's agent);
- a field finding is reproduced in Autopilot ([protocol](#autopilot-protocol)).

1. **Before and after.** Run on the proven stock build and on the proven branch build. Use the same verbatim prompt and the same answers, select the model explicitly, and start a new chat each run.
2. **New prompts.** At least two natural prompts in other domains, phrased like real users (a one-liner, a rambling story, a pasted list). Never a spec that pre-designs the answer.
3. **Variants.** Every model and mode the fix is sensitive to, weak and strong tiers both. Equal repeats per cell, at least three where results vary.
4. **Control.** One prompt whose behavior must not change.
5. **Rule probes**, to spend Autopilot time well:
   - a cheap-model agent gets only the rule text and a scenario, plus "don't read other files";
   - run 3 times on the old rule and 3 on the new;
   - a probe counts only if the old rule fails under it.
6. **Terminal parity.** Run the same turns in fresh terminal agents with the built skill installed unprefixed. Confirm the skill's base-directory line in each transcript.
7. Put every produced artifact through Product.
8. **Independent reproduction.** A delegate that did not write the fix reruns one before/after pair from the recorded steps.

**Pass:** the after-arm k/n meets the pre-written criterion on the verbatim and the new prompts; the path is the intended one; the control is unchanged.
**Negative control:** the before-arm fails, and the control prompt holds.
**Does not count:**

- runs without the in-iframe release proof;
- a file hash on the dev server;
- different answers between arms;
- probes when the old rule doesn't fail under them;
- the agent saying it validated.

### Suite — nothing else that reads the changed text broke

1. **Blast radius.** Grep the changed rule's id, heading or phrase across `tests/tasks/<SKILL>/` prompts and graders. Add the target tasks and every task whose agent path passes through the changed step.
2. **Dispatch on the branch:**
   ```bash
   gh workflow run run-coder-eval.yml --repo UiPath/skills --ref <BRANCH> -f task_globs="<GLOBS>" -f agent=<SURFACE_AGENT>
   ```
   - Supported tasks only; check the surface's skip tag.
   - Keep `parallelism` at its default.
   - Run batches one after another, never concurrently on one tenant, each short enough to finish inside the harness login lifetime.
   - Live-tenant tasks run only in CI.
   - Set `cli_version`, `coder_eval_version` and `agent_model` to the failing nightly's values from its `task.json`.
   - If the nightly runs a release branch, dispatch from a branch cut from that release.
   - Confirm the run's skills commit equals your branch head.
3. **Compare** each task only with itself in recent nightlies, and name how the branch run differs from the nightly.

**Pass:** the targets flip as predicted, and there are no new reds, or each new red is classified with evidence.
**Negative control:** an unaffected task keeps its score.
**Does not count:**

- target tasks only;
- a batch mixed with unsupported tasks.

### Required levels

| Owning layer | Oracle | Replay | Product | Behavior | Suite |
|---|---|---|---|---|---|
| grader | ✔ the construct it newly accepts | ✔ | if the construct is new to it | — | target tasks |
| skill-text | ✔ | — | ✔ on produced artifacts | ✔ | ✔ blast radius |
| cli / sdk | ✔ frontend contract | ✔ unpatched vs patched | ✔ | if agent-facing | after the bump reaches the surface |
| frontend package | it is the oracle; cite its own tests | ✔ | ✔ hand-built canvas + demo screenshot | — | after the CLI and plugin bumps |
| harness | — | ✔ re-grade a known pass and a known fail | — | — | ✔ one run |
| environment | — | — | preflight passes | — | rerun the affected tasks |

Every layer also needs its regression test (fails on baseline), `npm run skills:validate`, and the touched test suites.

**Gate:** every required level is green with its negative control, recorded in the PR ([evidence block](#pr-evidence-block)). A level that could not run is listed as "unverified" with the reason.

## Step 7 — Review

Run `/review-to-death` if it is available. Otherwise run fresh read-only reviewers on a strong model, with the diff, the evidence and a findings ledger, never your conclusion.

- Validate the PR's claims against the oracle first.
- Any diff that handles behavior another layer produces gets the finding "why not upstream?" until the owner test answers it.
- Verify each finding before fixing it. Loop until a full pass finds nothing.
- A section that draws findings 3+ rounds running gets cut or restructured, not patched again.
- After any review fix, re-run every level whose input changed: a grader change re-runs Replay and Suite; a change to text the agent reads re-runs Behavior and Suite. Update the evidence SHA.
- Run CI once, at the end.

**Gate:** zero findings on a fresh pass, no open threads, the description matches the head, CI is green. A CI failure counts as unrelated only when it also fails on main; then rerun it once.

## Step 8 — Ship and measure

1. **Merge in dependency order.** After each merge, re-check the other open PRs.
2. **Follow the ship chain to the failing surface.**
   - Frontend package release → CLI pin bump → Autopilot plugin pins.
   - Skills main → the release branch the nightly runs. Ask the release owner for the pick; never open your own.
   - Where a link in the chain is manual, prefer automating it (a package-lag check, an auto-bump PR): a slow chain is what makes nails tempting.
3. **Keep evidence, then clean up.** Copy cited evidence somewhere durable. Delete the Studio Web solutions you created unless a PR cites them.
4. **Measure on the surface.**
   - **Eval:** read the next two nightlies whose skills commit contains the fix. A task counts as flipped only if it passes in both; otherwise it is partial.
   - **Field:** re-run the original prompt on the shipped bundle and tell the reporter.
5. **Report numbers labelled.** Measured raw comes first. The figure excluding environment/harness errors comes second, with each excluded task and the control that proves it. Estimates are labelled. New reds re-enter at Step 2.

**Gate:** the surface that failed shows the fix. Merging alone is not done.

## Eval vs Field

| | Eval track | Field track |
|---|---|---|
| Red | Exists; **confirm** it is about the skill | **Create** it faithfully on the shipped build |
| Suspect first | Grader, harness, environment | The reporter's scope ("only on Haiku"): measure it |
| Regression test | Usually exists | Usually must be written |
| Main proof | Replay + branch suite run | Proven Autopilot before/after + canvas |
| Done | Two nightlies pass | Original prompt passes on the shipped bundle |

## Leading the work

The lead (parent thread) is the quality gate. It turns the user's rules into gates, delegates, accepts or rejects what comes back, and owns everything that spans PRs. Typical lead failures: accepting a stale-build run, ordering a wrong fix, reporting state from memory, and merging without a blast-radius run.

### Delegation

| Output needed | Unit | Model tier | Context | Graded by |
|---|---|---|---|---|
| A handful of calls, known target | Inline | — | — | — |
| Root cause, independent read, review of a risky diff | Read-only subagent | Strongest | Fresh: evidence locations, never the lead's conclusion | Lead verifies each claim |
| A fix ending in a PR | Session, own worktree, one per root cause | Mid (e.g. Sonnet) | Fresh, self-contained brief | Verification levels + review |
| Later review rounds, gap checks | Read-only subagent | Mid | Fresh + findings ledger + diff since last round | Lead verifies each finding |
| Behavior probe | Subagent | Cheapest (e.g. Haiku) | Rule text and scenario only | Produced files, graded mechanically |
| Status collection | Subagent | Cheapest | One structured line per PR | `gh` re-read before reporting |

1. **Tier by the cost of a wrong answer.** Judgement nobody downstream re-checks runs on the strongest model. A cheap model produces artifacts or facts; it never judges.
2. **Move a judging role to a cheaper model only with evidence** that it still catches seeded faults. Under budget pressure, cut tier or breadth, never the bar, and say which was cut.
3. **Settle the cause before the fixer starts.** The strongest-tier subagent returns the verdict on the cause. The brief starts the fixer at Step 5 with that verdict attached, or at Step 4 if the cause is still open.
4. **Engineer independence.**
   - A new reviewer every round.
   - Two differently framed analyses for a cause that drives several PRs.
   - A second delegate reproduces any claimed fix.
   - A blind re-derivation of anything that gets codified, checking what the blind agent could see.
5. **Hand-backs are claims.** Reconcile each one with evidence before it enters the list.

### Acceptance protocol

1. **Every user rule becomes a gate:** a question plus the artifact that answers it. An answer without its artifact counts as not done.

   | Rule | Question | Artifact |
   |---|---|---|
   | Reproduce first | Where is the baseline failure, on the user's surface? | Run id, or prompt + answers + designer screenshot / engine output |
   | Verified in the product | Which build ran? | In-app signature pair |
   | No shortcuts | Any prompt, grader, weight, threshold or skip change? | `git diff tests/` + oracle proof |
   | Owning layer | Who produces the defect? | Owner-test answers with file:line |
   | General and minimal | What other inputs hit this cause? | New-prompt and variant runs |
   | Review to zero | Which head had the clean pass? | Ledger + head SHA |
   | Honest report | What is unverified? | List in the PR body |

2. **Verify the verifier.** Before trusting a check (the build-swap proof, the lock, the eval harness, a grader), show it failing on a known-bad case.
3. **Accept item by item.** Keep the PR in draft and name each missing item. Rule on every review finding (accepted, rejected with evidence, or exact replacement text) before routing it. When one spot draws findings two rounds running, replace it.
4. **Check the lead's own rulings.** Any instruction the lead gives that changes behavior (adding a gate, accepting a construct, naming a cause) needs oracle proof first, or a child is told to prove or refute it.
5. **Before saying "ready", ask the user's questions yourself.**
   - Is it reviewed to zero on this head?
   - Does it overlap anyone's work?
   - Will it move the number, by how much, and depending on whom?
   - What would I see if this were false?
6. **Re-read before any "ready", "merged" or "green":** `gh`, `task.json`, the head SHA.
7. **Own the cross-PR concerns:** the blast-radius run before merge, the ship chain, tracking every open PR, measured numbers kept apart from estimates.

### Coordination

- **Corrections.** A user correction goes into the notes file and every brief, is broadcast to running sessions, and receipt is confirmed. Then fix the whole class: search the other PRs and briefs where it applies.
- **Interrupt, don't queue.** Messages land only at a session's turn end.
- **Ask early.** At launch, list what sessions will need from the user (logins, trust, approvals, tenant) and ask once.
- **Authority.** Sessions refuse relayed approvals. Starts and deletes run from the user's own turn, or are proposed for the user to start.
- **Limits.**
  - Check the host's limit on concurrent sessions and queue the rest.
  - Lock shared stacks and the tenant, with an owner and an expiry.
  - Never two writers on one file.
- **Context.**
  - Act on notifications, with a slow fallback cron.
  - Get status from a cheap collector.
  - Keep round state (items, PRs, locks, picks, created solutions) in a file.
  - Never read full transcripts.
- **Quiet sessions.** A quiet session may be blocked on a login, a lock or a permission. Check it.
- **Measure the delegation.** Per role, track whether output held up (findings that verified, probes that discriminated). Retire or re-tier what doesn't.

### Session brief

Sessions read their brief and little else, so every must-follow line goes in it. Give the proven facts and the labelled hypotheses, never the proposed fix. Put shared material in one notes file the briefs point to.

```markdown
# <The behavior to fix, in plain words>

Track: <eval | field>. Start at fix-workflow Step <4 (cause open) | 5 (cause verdict attached)>.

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
2. Oracle = PO.Frontend origin/develop, @uipath/maestro-validation latest, the canvas, the engine. CLI and SDK are not proof. Fetch before reading.
3. No prompt rewording, grader loosening, weight change, timeout raise, skip tag or suppression.
4. Your scope is the cause, wherever it lives. Run the owner test; if the producer is outside your repo, open the upstream PR or hand off. No special cases for the reported domain; never a local copy of frontend logic.
5. --profile <PROFILE> on every uip; never sign in or switch tenant.
6. Autopilot: take the lock, prove the release inside the iframe before every run, restore after.
7. Log Studio Web solutions you create; delete at close unless the PR cites them.
8. Deleting, merging, posting, signing in need the user's own words in this session.

## Verification bar
Levels: <per the required-levels table>. Negative control per level. Suite globs: <GLOBS>.

## Done
One PR with the evidence block, reviewed to zero, then one CI pass. Report: PR link, red → green per level, unverified items, anything owned by another layer. If a gate can't be met, stop and say which and why.
```

## Recipes

### Read an eval run

Results are in Azure Blob Storage, account `coderevaltests`, container `runs`. Save downloads to a scratch folder and parse them with `python3 -I`.

```bash
az storage blob list --account-name coderevaltests --container-name runs --prefix "<YYYY-MM-DD>" --auth-mode login --query "[].name" -o tsv | grep '/run.json$'
az storage blob download --account-name coderevaltests --container-name runs --name "<RUN_ID>/run.json" --file "<DIR>/<RUN_ID>.json" --auth-mode login -o none
az storage blob download --account-name coderevaltests --container-name runs --name "<RUN_ID>/<VARIANT>/<TASK_ID>/<REP>/task.json" --file "<DIR>/<TASK_ID>.json" --auth-mode login -o none
az storage blob list --account-name coderevaltests --container-name runs --prefix "<RUN_ID>/<VARIANT>/<TASK_ID>/<REP>/artifacts/" --auth-mode login --query "[].name" -o tsv
```

What to read:

- **`run.json`:** `task_results[]` (`weighted_score` 1.0 = pass) and the skills commit the run used.
- **`task.json`:**
  - `success_criteria_results[]` (`score`, `description`, `details`) — the failed criterion;
  - `iterations[].commands[]` — what the agent ran;
  - `iterations[].agent_output` — its final reply;
  - the harness and tool versions.
- **`artifacts/`:** the produced files.

### Autopilot protocol

Local Studio Web Autopilot runs the composed `studioweb` flavor with the bundled CLI and SDK, on the canvas the user sees. It is also the easiest place to produce invalid evidence: a whole night of "after" runs once ran the stock build because the iframe had baked the old plugin release.

Placeholders: `<STACK>` is the Autopilot checkout that actually serves the dev server. Find it from the process listening on the dev port (`lsof -iTCP:<PORT> -sTCP:LISTEN`, then its cwd). `<PLUGIN>` is `<STACK>/src/packages/autopilot-plugin-studioweb`.

1. **Lock.** Take the lock file (owner, start time, expiry). Never swap during another session's run.
2. **Record stock.** Note the bundled release; you restore it at the end.
3. **Swap.**
   ```bash
   npm run skills:build
   rm -rf <PLUGIN>/node_modules/@uipath/skills-studioweb/skills
   cp -R build/skills/studioweb <PLUGIN>/node_modules/@uipath/skills-studioweb/skills
   (cd <PLUGIN> && npm run build)
   ```
   For a CLI or SDK fix, swap that package's build the same way and record its version.
4. **Restart the watchers.** The iframe bakes the release at start. The stack's start script (`up.sh`) restarts without relaunching Chrome via `--no-chrome`.
5. **Prove inside the iframe, before every run.** `getBundledPluginReleases()` in the Autopilot iframe must equal `sha256(<PLUGIN>/dist/index.json)`. A served-file hash is supporting evidence only. Put both values in the PR.
6. **Run.** New chat, verbatim prompt, model selected explicitly. Answer every question as a real user would, identically in both arms. Save the transcript.
7. **Judge.** Read the commands the agent ran (the path), then run the result through Product.
8. **Restore.** Swap stock back, restart, prove the stock release, release the lock, and tell the next session in the queue.

### PR evidence block

Keep every row. Write "not run: <reason>" or "not required" instead of deleting one.

```markdown
## Why
<Behavior, who saw it (task ids / finding), impact.>

## Root cause
<FILE:LINE> at <owning layer> produced <WHAT>. Correct per <oracle FILE:LINE @ SHA | validator VERSION | hand-built solution>. Ruled out: <hypothesis → experiment>. Owner test: product repro <yes/no + how>; other consumers <list>. Bridge: <none | upstream PR URL + removal trigger>.

## Change
<One or two lines. Graders updated for a changed output form: <list | none>.>

## Evidence
| Level | Red (baseline `<BASELINE>`) | Green (head `<SHA>`) | Negative control |
|---|---|---|---|
| Regression test | fails on base | passes | — |
| Oracle | | | |
| Replay | | | |
| Product | | | |
| Behavior | k/n, release `<HASH>` proven | k/n, release `<HASH>` proven | control prompt unchanged |
| Suite | nightly scores | `<RUN_URL>` scores | unaffected task unchanged |

Behavior prompts, answers, models: <…>. Validated at `<SHA>`; later commits: <none | why they don't change what the agent reads>.

## Unverified
- <level or claim, reason>

## Ship chain
<Release pick / package release / pin bumps needed before the surface runs it.>
```

## Safe to automate

A fix is eligible to merge on the user's approval, without anyone re-deriving it, only when its PR shows all of the following. The merge itself still needs the user's own words (Rule 7). Anything missing is listed under "Unverified" and a human decides.

1. A red on the baseline, with the run or artifact id.
2. The owner-test answers (producer file:line, product repro, other consumers) and the oracle file:line. For a bridge: the open upstream PR, the in-text interim label and the removal trigger.
3. Every required level green, each with its negative control.
4. Evidence that covers the head.
5. A suite run with no new reds.
6. Zero review findings, and no prompt, grader or weight change without oracle proof.
