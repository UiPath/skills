# Validation Recipes

Each level has a procedure, a pass criterion, a negative control, and what **does not count**.

Placeholders:

- `<PROFILE>`: the `uip` login profile for the test org and tenant. Confirm it with `uip login status --profile <PROFILE> --output json` before any upload or delete.
- `<PO_FRONTEND>`, `<PO_BPMN_ENGINE>`: local checkouts. Fetch them first and read them at `origin/develop` / `origin/main`.

The user names the org and tenant. Agents never sign in or switch tenant themselves.

## Read an eval run

Results are in Azure Blob Storage, account `coderevaltests`, container `runs`. Save downloads to a scratch folder and parse them with `python3 -I`.

```bash
az storage blob list --account-name coderevaltests --container-name runs --prefix "<YYYY-MM-DD>" --auth-mode login --query "[].name" -o tsv | grep '/run.json$'
az storage blob download --account-name coderevaltests --container-name runs --name "<RUN_ID>/run.json" --file "<DIR>/<RUN_ID>.json" --auth-mode login -o none
az storage blob download --account-name coderevaltests --container-name runs --name "<RUN_ID>/<VARIANT>/<TASK_ID>/<REP>/task.json" --file "<DIR>/<TASK_ID>.json" --auth-mode login -o none
az storage blob list --account-name coderevaltests --container-name runs --prefix "<RUN_ID>/<VARIANT>/<TASK_ID>/<REP>/artifacts/" --auth-mode login --query "[].name" -o tsv
```

What to read:

- **`run.json`:** `task_results[]`, where `weighted_score` 1.0 means pass, plus the skills commit the run used.
- **`task.json`:**
  - `success_criteria_results[]` (`score`, `description`, `details`): the failed criterion;
  - `iterations[].commands[]`: what the agent ran;
  - `iterations[].agent_output`: the agent's final reply;
  - the harness and tool versions the run used.
- **`artifacts/`:** the files the agent produced.

## Oracle

- **Contract.** `git -C <PO_FRONTEND> grep -n '<SYMBOL_OR_STRING>' origin/develop`, then read how the frontend serializes and reads the construct.
- **Runtime.** Take the incident code from a debug run, `git -C <PO_BPMN_ENGINE> grep -n '<CODE>' origin/main`, and read how the engine parses the element.
- **Canvas validator.** Run it from a scratch folder that has the latest version installed (`npm view @uipath/maestro-validation version`):
  ```bash
  node -e 'const {validateBpmnXml}=require("@uipath/maestro-validation/xml");console.log(JSON.stringify(validateBpmnXml(require("fs").readFileSync(process.argv[1],"utf8")),null,2))' <BPMN_FILE>
  ```

**Validator limits.**

- Its XML path can resolve fewer reference sites than the canvas UI, so a finding count from it can be far below what the UI flags.
- It migrates the document before validating, so it can't tell whether the canvas would rewrite the file on import.
- A clean result is therefore necessary but not sufficient for any claim about what the user sees; back such claims with the Product level.
- Read the frontend's writer (its serializer and form controls), not only a design schema: the two disagree.

**Pass:** a file:line at a named SHA defines the fixed output as correct, and the validator reports no errors or warnings introduced by the agent.
**Negative control:** the validator flags the baseline artifact, or a known-bad mutation of it.
**Does not count:**

- `uip … validate` output: it must equal the package, and if it differs the CLI is the bug;
- the skill's own examples;
- SDK behavior;
- an unfetched checkout;
- an older validator version.

## Replay

1. Download the real artifact from the failed run, or the user's solution.
2. Run the old grader or tool on it. It must reproduce the wrong verdict.
3. Run the new one. It must give the correct verdict.
4. Change only the disputed construct to known-bad forms, covering every way the new pattern could over-match (other directories, scratch or snapshot copies, variable paths). The new one must fail each of them. Also re-grade this task's artifacts from the last 5 runs with both graders; every verdict that flips must be correct per the oracle.
5. Commit the real artifact as a test fixture, with both the pass case and the fail case.
6. If the grader discovers files, also run it on a tree that holds scratch copies and hidden snapshot folders.
7. For upstream tools: run the unpatched and patched builds on the same input file and diff the outputs.
8. Graders fail closed: an unreadable or unrecognized report is a failure. Each check needs a case that makes it fail. Review findings include: assertions that can't fail, regexes that match a superset (`\bBPMNDiagram` also matches `BPMNDiagram-Ext`), and tests that reuse the code's own pattern.
9. Run the real task once before calling a grader correct. A grader tested only against fixtures you wrote can demand a shape the skill never teaches.

**Pass:** steps 2–4 hold.
**Negative control:** step 4.
**Does not count:**

- a synthetic fixture written to fit the new grader;
- an artifact from a different run than the one cited.

## Product

1. **Open on the canvas.** Run `uip solution upload <SOLUTION_DIR> --profile <PROFILE> --output json`.
   - Read `Data.Action` (imported or overwritten). Never upload over a reference solution.
   - Open `Data.DesignerUrl` in the built-in browser pane, or in a debug Chrome over CDP: `PUT /json/new?<URL>` opens your own tab; use `Runtime.evaluate`, `Input.dispatchMouseEvent` for real clicks, and `Page.captureScreenshot`.
   - Look for validation markers, unresolved-variable banners, and which editor each expression opens in.
2. **Run it.** Use Studio Web debug, or `uip maestro bpmn debug <PROJECT_DIR> --profile <PROFILE> --output json`. Then use `uip maestro bpmn instances …` and `uip maestro bpmn incidents …` (see `--help`) for status, incident codes and variables.
3. **Read what the canvas would write.** Select the element and open the Properties panel's XML tab. It shows the element as the canvas would serialize it (CDATA wrapping, rewritten types, migration bumps). Compare it with the agent's output.
4. **Round-trip.** Save the agent's file from the canvas and diff it. Whatever the canvas rewrites is the contract.
5. **Experiments.**
   - Reproduce nightly failures on the same org and tenant the nightly used.
   - Change one variable per run, and include a control that changes an unrelated property.
   - Repeat any result that could be transient.
   - Strip side effects (sending a message, posting) out of probes.

**Pass:** no markers or banners; expressions open in the intended editor; debug completes with the expected outputs, or the PR states that the task is not runnable.
**Negative control:** the baseline artifact shows the symptom or faults.
**Does not count:**

- screenshots from anything other than the Studio Web designer;
- a successful build with a runtime fault;
- a debug run done concurrently with another on the same tenant.

### Ask the canvas

Use this when what correct looks like is in doubt.

1. Create a new BPMN project in Studio Web.
2. Build the smallest piece by hand: pick the variable in the expression picker, add the process input, add the connector step.
3. Save, then copy `solutionId` from the designer URL.
4. Run `uip solution download <SOLUTION_ID> -d <DIR> --extract --profile <PROFILE> --output json`.
5. Run `diff -r` against the agent's output. Settle each difference with the Oracle level.

Log the solution id and delete it at close unless a PR cites it.

## Behavior

**Choose the surface.**

- A nightly-red task: re-run it through the eval harness on the branch (see Suite) with the surface's agent.
- A field finding: Autopilot, using the [verification protocol](autopilot-verification-guide.md).

**Run these arms.**

1. **Before and after.** Run on the proven stock build and on the proven branch build. Use the same verbatim prompt and the same answers, select the model explicitly, and start a new chat each run.
2. **New prompts.** Add at least two natural prompts in other domains, phrased like real users: a one-liner, a rambling story, a pasted list. Never write a spec that pre-designs the answer.
3. **Variants.** Cover every model and mode the fix is sensitive to, with equal repeats per cell and at least three runs where results vary.
4. **Control.** Add one prompt whose behavior must not change.
5. **Rule probes before Autopilot time.** Give a cheap-model agent only the rule text and a scenario, with "don't read other files": 3 runs on the old rule, 3 on the new. A probe counts only if the old rule fails under it.
6. **Terminal parity.** Run the same turns in fresh terminal agents with the built skill installed unprefixed. Confirm the skill's base-directory line in each transcript.
7. **Product check.** Put every produced artifact through the Product level.
8. **Independent reproduction.** A delegate that did not write the fix reruns one before/after pair from the recorded steps.

**Pass:** the after-arm k/n meets the criterion you wrote down beforehand, on both the verbatim and the new prompts; the path is the intended one; the control is unchanged.
**Negative control:** the before-arm fails, and the control prompt holds.
**Does not count:**

- runs without the in-iframe release proof;
- a file hash on the dev server;
- different answers between the before and after arms;
- cheap behavior-agent probes when the old text does not fail under them;
- the agent saying it validated.

## Suite

1. **Find the blast radius.** Grep the changed rule's id, heading or phrase across `tests/tasks/<SKILL>/` prompts and graders. Add the target tasks and every task whose agent path passes through the changed step.
2. **Dispatch on the branch:**
   ```bash
   gh workflow run run-coder-eval.yml --repo UiPath/skills --ref <BRANCH> -f task_globs="<GLOBS>" -f agent=<SURFACE_AGENT>
   ```
   - Include only tasks the surface supports (check its skip tag).
   - Leave `parallelism` at its default.
   - Run batches one after another, never concurrently on one tenant, and keep each batch short enough to finish inside the harness login lifetime.
   - Run live-tenant tasks only in CI.
   - Match the failing nightly: set `cli_version`, `coder_eval_version` and `agent_model` to the values in its `task.json`.
   - If the nightly runs a release branch, dispatch from a branch cut from that release.
   - Confirm the run's skills commit equals your branch head.
3. **Compare.** Compare each task only with itself in recent nightlies, and name how the branch run differs from the nightly.

**Pass:** the targets flip as predicted, and there are no new reds, or each new red is classified with evidence.
**Negative control:** an unaffected task keeps its score.
**Does not count:** a run of the target tasks only, or a batch that mixes in unsupported tasks.

## Required levels

| Owning layer | Oracle | Replay | Product | Behavior | Suite |
|---|---|---|---|---|---|
| grader | ✔ the construct it newly accepts | ✔ | if the construct is new to it | — | target tasks |
| skill-text | ✔ | — | ✔ on produced artifacts | ✔ | ✔ blast radius |
| cli / sdk | ✔ frontend contract | ✔ unpatched vs patched | ✔ | if agent-facing | after the bump reaches the surface |
| frontend package | it is the oracle; cite its own tests | ✔ | ✔ hand-built canvas + demo screenshot | — | after the CLI and plugin bumps |
| harness | — | ✔ re-grade a known pass and a known fail | — | — | ✔ one run |
| environment | — | — | preflight passes | — | rerun the affected tasks |

Every owning layer also needs its regression test, which must fail on baseline, plus `npm run skills:validate` and the touched test suites.
