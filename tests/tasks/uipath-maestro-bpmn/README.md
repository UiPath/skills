# Maestro BPMN Skill Eval Tasks

Evals for `skills/uipath-maestro-bpmn`: four steps, from pseudocode to a model, to connected steps, to a process that runs.
They grade what the user gets. A correct process passes however it was built; one that looks right and computes the wrong thing fails.

- `smoke/` — short evals, run on every PR: model a process, keep it local when asked, ask which solution, list the element types.
- `author/`, `authoring/`, `structural/`, `parallel/`, `nodes/`, `single_node/`, `multi_node/`, `expressions/`, `e2e/` — build a process from a user's request.
- `patterns/` — longer requests with several shapes in one process.
- `requests/` — 68 full requests in a user's own words, eight of them not in English. `_checks/` reads the finished process as a graph and scores the elements, what the process does and the details apart; it also counts the elements.
- `changes/` — 8 changes to three processes of 17 to 25 steps, `_processes/`: one saved by Studio Web, one with steps the skill has no word for, one the skill built. `_change_checks/` runs the changed process on paper for what was asked, compares everything else with the original, and checks the picture.
- `hitl/` — a person decides: what they see, what they fill in, what follows each answer.
- `connector/`, `connector_features/`, `connector_trigger/` — Integration Service steps and starts, some on the eval tenant.
- `interactive/` — a simulated user who answers questions and says what to use for each open step.
- `get_running/` — step 4: open steps get their robot, agent, queue or connection, on a tenant that only exists in the sandbox.
- `edit/` — change an existing `.bpmn`; everything not asked for stays as it was.
- `diagnose/`, `operate-diagnose/`, `debug/`, `evaluate/`, `publish/`, `safety/` — look at runs, test, publish. Runs are mocked unless the task says otherwise.
- `operate/` — act on a deployed process. `filter_runs_by_variable/` tags a variable so runs can be found by its value, and grades the saved tags and the runs named in the answer.
- `_shared/` — graders and their helpers, reached through `$REFERENCE_DIR`, never copied into the agent's folder.

## Rules for prompts

1. Write what a user would write: what goes in, what comes out, who decides what. No element types, wrapper names, XML or commands, unless the user would name them.
2. Never name a file of the skill, and never tell the agent which method to follow or which command to run first.
3. Say it when nothing may be uploaded ("Keep it on my machine"), and grade it: `command_not_executed` for a typed upload, `_shared/check_not_uploaded.py` for one a script of the skill makes.
4. State an exact name only when a grader needs it: the process, its inputs and its outputs.
5. Never stage a skill folder through `sandbox.template_sources` (`scripts/check-task-driver.py` enforces this).

## Rules for graders

1. Run the process. `_shared/process_run.py` runs a finished `.bpmn` on paper with the inputs you give, answers the steps that leave it, and returns where it ended, what it did, what each step was given and what it returned. Try both sides of every limit.
2. Check the file only for what a run can't show: a loop that must be sequential, work that must be parallel, an error code, a diagram that opens.
3. Never grade a typed command where the result shows the same thing: the skill's scripts compile, check and upload from inside.
4. Find the file with `_shared/check_bpmn_present.py <Name>` or `parse_bpmn("<Name>")`, wherever the project sits.
5. An open step is fine when nothing on the tenant fits or the user will choose later. It is not fine once the user has answered (`_shared/check_connected.py`). Either way the process takes the inputs and returns the outputs the user named.
6. Every new grader gets a correct process and a broken one in `_shared/test_graders_on_built_processes.py`; the processes are in `tests/fixtures/uipath-maestro-bpmn/built/`. A request in `requests/` has its two in `tests/fixtures/uipath-maestro-bpmn/requests/<request>/`, and every need must be missed by at least one process there. A change in `changes/` has its right and wrong ways in `_change_checks/test_check_change.py`.
7. A task about what the tenant holds uses `_shared/tenant_template`: a `uip` that answers searches, new queues, uploads and downloads from the task's `mocks/tenant.json`, hands a short list of reads and local commands to the real CLI, and refuses everything else. A command an eval newly needs goes on that list only if it changes nothing on a tenant. Grade it with `_shared/check_resources.py` (what each step uses) and `_shared/check_tenant_calls.py` (what was made or replaced).
8. Never loosen a grader that found a real fault. A task that fails for a reason outside the skill says so in its description.

`_porting/` is the record of how these tasks came over from the Flow suite. It is history, not guidance.

## Contributor Commands

Run the Maestro BPMN smoke eval:

```bash
cd tests
make tags TAGS="uipath-maestro-bpmn smoke" EXPERIMENT=experiments/smoke.yaml
```

Run all tests for this skill:

```bash
cd tests
make test-uipath-maestro-bpmn
```
