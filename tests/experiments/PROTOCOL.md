# How two versions of the BPMN skill are compared

TEST ONLY, not for main. Written before the first run of comparison 1.

## Test set 1

- 53 requests: `test-set-1.txt`. Requests and checks: `tests/tasks/uipath-maestro-bpmn/requests/`, as they are at the commit each run checks out.
- 6 tries per request and version: 318 processes per version.
- Plain words: the prompt is the request, and the agent finds the skill itself.
- Frozen: Claude Opus 5.5 at Claude Code's own default effort, Claude Code 2.1.358, coder-eval 0.12.20, `uip` 1.210.0-dev.11076, builder SDK 6.142.0, connectors library 2026.09.9.
- Both versions run in the same jobs, one try at a time.

This is the only set that is used, for every version, and it stays as it is. It changes only when the owner of the skill decides so; it then gets a new number and a written reason, and the versions compared are scored again.

## What is measured

- **Right:** the finished process meets every need the checks list for the request (`SUCCESS`).
- **Time to the finished model:** from the request to the last process that is built and saved, before anything is connected. That is the file the checks read, so time and accuracy describe the same model. Seconds on GitHub, minus 1.75 s for starting the harness, with each successful build counted as 1.9 s, its time on an ordinary machine. A try with no model counts as the slowest.
- Shown beside it, not part of the rule: the time to the first model, which is what every earlier number of ours measured, and the plain GitHub seconds.

## The rule

The candidate passes when both hold:

1. **Speed:** the median time to the finished model, and its one-sided 95% upper bound, are under 10 s.
2. **Accuracy:** the one-sided 95% lower bound of (share right, candidate minus version 74) is above -5 points.

Bounds: bootstrap over the requests, 10,000 draws, seed 53, each request with all its tries of both versions (`compare.py`).

## Fairness

- The set is run once per candidate. There is no second set to practise on, so a change to the skill fixes only a general cause, never the wording or the needs of one request, and a reviewer checks each candidate for that before the run.
- A try that dies for a technical reason (`ERROR`, `BUILD_FAILED`, a job that dies) is repeated for both versions, and both new tries replace the old ones. `TIMEOUT` and running out of turns count as wrong.
- A check that turns out wrong is fixed for both versions, both are rescored, and the report says so.
- These requests are also where the causes of misses are found, so the scores say how versions compare, not how the skill does on requests it has never seen.

## Comparisons

1. Version 74 (`5b53bdc4`) against the latest version in the pull request (`20a3aa91`: low effort, check beside the compile, one sentence about a person's changes).
2. Version 74 (`5b53bdc4`) against the next version (`09b16dce`). It goes after the second build: the example shows what goes into a step and builds with nothing left open, wordings the script refused are read, and remarks that need no change no longer ask for a build. A reviewer checked it for fitting single requests and found none; the faults it found are fixed.
3. Version 74 (`5b53bdc4`) against the next version (`9ab3cf07`). Two kinds of change. Fewer builds that change nothing: the remarks that came up in several requests are only made where something would go wrong, and the example shows how to keep what every item of a loop gives. And a loop that gathers answers runs at the same time when the request says so; this is a commit of its own, and it was decided at 02:34 UTC, before any result, that it stays. A reviewer checked both for fitting single requests and for wrong processes built in silence; what it found is fixed or taken out. This run also prints the pseudocode and the number of elements of every process.
4. Version 74 (`5b53bdc4`) against the next version (`1cadea96`). One cause from comparison 3: a deadline written around the whole loop that gathers answers no longer throws away the answers that are already in, with systems and with people. Each item has that deadline, and the lines under it come once, after the answers are put together. "go on" alone is accepted under an "on". It also holds the changes on main since, among them one sentence in the skill about quoting. A reviewer checked it twice; what it found is fixed. This is the fourth version tried on this set.
5. Version 74 (`5b53bdc4`) against the same version as in comparison 4 with a shorter `SKILL.md` (`9572acab`): 2,919 words instead of 3,676, one table of elements, and no change to what the scripts do. The question is whether it stays under 10 s and as right as it is. Somebody who had never seen the skill read the old text and wrote down what was hard to follow; what the scripts say was checked against the new text.
6. Version 74 (`5b53bdc4`) against the shorter text with what it had lost put back (`d95837fc`, 2,966 words): what takes a failed step's place, what may go under an `end`, when a person's work is a task, what goes under a step, and that an operation comes from the script's list. Each goes back to a remark that came up in several requests of comparison 5. A reviewer found none of it fitted to one request; two sentences were corrected after the review.
7. Three versions side by side: version 74 (`5b53bdc4`), the version in the pull request (`1cadea96`), and the shorter text (`cd1d1ce4`, 2,949 words). The pull request's version is in it because the seconds move with the service: version 74's first model came at 10.9 s in comparison 4 and at 11.4 s in comparison 6. Both newer versions are held to the rule, and the shorter text is also compared with the pull request's version, which is the question it has to answer. The two sentences that did harm in comparison 6 are back to earlier, tested wordings.

## Changes to this file

- 31 December 2026, 21:45 UTC, after comparison 1 had started and before any of its results existed or were read: the 10 seconds now count to the finished model. The first version counted to the first model. The new measure is the stricter one: on the 23 tuning requests the latest version's median was 9.0 s to the first model and 11.6 s to the finished one.
- 1 January 2027, 00:17 UTC, after comparison 1 and before comparison 2: the 53 requests are the only ones used from now on. Before, changes were tried on 23 other requests, and a last run on new requests was planned before shipping. The running round on the 23 was cancelled and its results aren't read.

- 1 January 2027, 01:40 UTC, after comparison 2: a look at causes, not a test. Comparison 2 kept only counts of why a process was built again or refused. So its version `09b16dce` runs twice more on the requests of the set where that happened, with its pseudocode printed, every word masked that isn't already public. Nothing in it is scored or reported as a number. A cause is fixed only when it shows up across several requests. From comparison 3 on, each comparison prints the pseudocode and the size of each process itself, so this isn't needed again.

## Results

**Comparison 1**, 31 December 2026. Runs 53042806329, 53042831378, 53042858474, 53042883625, 53042909851, 53042935299, 53042961036, 53042987790, 53043014113. All 636 tries finished, none repeated, no check changed.

| | Version 74 | Latest (`20a3aa91`) |
|---|---|---|
| Right | 310 of 318 (97.5%) | 312 of 318 (98.1%) |
| Median to the finished model, 95% bound | 13.8 s, 17.2 s | 10.4 s, 13.0 s |
| Finished under 10 s | 69 of 318 | 146 of 318 |
| Median to the first model | 11.2 s | 8.9 s |
| Median to the finished model on GitHub | 22.3 s | 17.7 s |

Accuracy, latest minus 74: +0.6 points, 90% interval -1.9 to +3.1: pass. Speed: fail.

**Comparison 2**, 1 January 2027. Runs 53061664777, 53061679828, 53061694768, 53061709710, 53061725208, 53061740567, 53061755485, 53061769989, 53061786371. All 636 tries finished, none repeated, no check changed.

| | Version 74 | Next (`09b16dce`) |
|---|---|---|
| Right | 312 of 318 (98.1%) | 308 of 318 (96.9%) |
| Median to the finished model, 95% bound | 15.1 s, 17.6 s | 9.5 s, 10.3 s |
| Finished under 10 s | 64 of 318 | 174 of 318 |
| Median to the first model | 11.0 s | 8.8 s |
| Median to the finished model on GitHub | 23.5 s | 17.1 s |
| Built more than once | 154 of 318 | 66 of 318 |

Accuracy, next minus 74: -1.3 points, 90% interval -5.0 to +1.9: fail, by less than 0.1 point. Speed: fail, the bound is 0.3 s over. 6 of the 10 misses have one cause: a loop that gathers answers takes its items in turn, also when the request says at the same time.

**Comparison 3**, 1 January 2027. Runs 53074539691, 53074554719, 53074569207, 53074583483, 53074597916, 53074611996, 53074625298, 53074638725, 53074652568. All 636 tries finished, none repeated, no check changed.

| | Version 74 | Next (`9ab3cf07`) |
|---|---|---|
| Right | 309 of 318 (97.2%) | 311 of 318 (97.8%) |
| Median to the finished model, 95% bound | 14.1 s, 17.5 s | 9.2 s, 9.7 s |
| Finished under 10 s | 64 of 318 | 195 of 318 |
| Median to the first model | 11.4 s | 8.9 s |
| Median to the finished model on GitHub | 23.0 s | 17.6 s |
| Built more than once | 146 of 318 | 40 of 318 |

Accuracy, next minus 74: +0.6 points, 90% interval -1.3 to +2.5: pass. Speed: pass. 4 of the 7 misses are still `quotes`: the two hours were written around the whole loop, where stopping it would lose the prices that came in, so the loop takes its items in turn. Two things to keep in mind: causes seen in this set guided the changes, and this was the third version tried on it, so new requests may come out somewhat slower.

**Comparison 4**, 1 January 2027. Runs 53083610481, 53083625816, 53083640548, 53083661222, 53083674754, 53083687838, 53083701550, 53083715833, 53083729883. All 636 tries finished, none repeated, no check changed.

| | Version 74 | Next (`1cadea96`) |
|---|---|---|
| Right | 310 of 318 (97.5%) | 317 of 318 (99.7%) |
| Median to the finished model, 95% bound | 14.2 s, 17.4 s | 9.0 s, 9.6 s |
| Finished under 10 s | 74 of 318 | 201 of 318 |
| Median to the first model | 10.9 s | 8.7 s |
| Median to the finished model on GitHub | 23.9 s | 16.8 s |
| Built more than once | 150 of 318 | 38 of 318 |

Accuracy, next minus 74: +2.2 points, 90% interval +0.0 to +5.0: pass. Speed: pass. `quotes` is right in 6 of 6 tries, against 2 of 6 for 74. The one miss is a try of `ferias`. Causes seen in this set guided the changes, so new requests may come out somewhat slower.

**Comparison 5**, 1 January 2027. Runs 53090424252, 53090436706, 53090449564, 53090462026, 53090474557, 53090486940, 53090499982, 53090512422, 53090524648. All 636 tries finished, none repeated, no check changed.

| | Version 74 | Next (`9572acab`) |
|---|---|---|
| Right | 310 of 318 (97.5%) | 317 of 318 (99.7%) |
| Median to the finished model, 95% bound | 14.1 s, 17.6 s | 9.7 s, 10.2 s |
| Finished under 10 s | 66 of 318 | 177 of 318 |
| Median to the first model | 11.3 s | 9.2 s |
| Median to the finished model on GitHub | 23.7 s | 17.8 s |
| Built more than once | 146 of 318 | 57 of 318 |

Accuracy, next minus 74: +2.2 points, 90% interval +0.3 to +4.7: pass. Speed: fail, the bound is 0.2 s over. The shorter text makes agents build a second time more often. In the first builds the script says more often that a value is empty after a failure (13 tries in 5 requests, 4 in comparison 4), that a person is never told of their work (10 in 4 requests, was 3), and that nothing may go under an `end` (6 in 3 requests, was 0). Each goes back to a sentence the shorter text lost.

**Comparison 6**, 1 January 2027. Runs 53097983118, 53097996694, 53098009861, 53098023508, 53098037444, 53098051136, 53098063602, 53098077240, 53098090676. All 636 tries finished, none repeated, no check changed.

| | Version 74 | Next (`d95837fc`) |
|---|---|---|
| Right | 310 of 318 (97.5%) | 309 of 318 (97.2%) |
| Median to the finished model, 95% bound | 15.3 s, 18.5 s | 9.7 s, 10.3 s |
| Finished under 10 s | 59 of 318 | 172 of 318 |
| Median to the first model | 11.4 s | 9.4 s |
| Median to the finished model on GitHub | 23.6 s | 17.9 s |
| Built more than once | 152 of 318 | 46 of 318 |

Accuracy, next minus 74: -0.3 points, 90% interval -3.1 to +1.9: pass. Speed: fail, the bound is 0.3 s over. Agents built again less often than in comparison 5, but wrote more before the first build (632 tokens against 595), since every step was now to say what it works on. "Under the same name" made them give a person's answer the name of the agent's in 3 of 6 tries of `lab`, and the process then asked the person twice. Part of the time is the service: version 74 was slower too.

**Comparison 7**, 1 January 2027. Runs 53105456788, 53105480361, 53105503643, 53105528209, 53105552829, 53105582850, 53105609986, 53105635698, 53105661122. All 954 tries finished, none repeated, no check changed.

| | Version 74 | In the pull request (`1cadea96`) | Shorter text (`cd1d1ce4`) |
|---|---|---|---|
| Right | 313 of 318 (98.4%) | 312 of 318 (98.1%) | 316 of 318 (99.4%) |
| Median to the finished model, 95% bound | 15.7 s, 18.7 s | 9.5 s, 10.0 s | 9.6 s, 10.1 s |
| Finished under 10 s | 54 of 318 | 183 of 318 | 178 of 318 |
| Median to the first model | 11.5 s | 9.1 s | 9.4 s |
| Median to the finished model on GitHub | 24.2 s | 16.7 s | 17.3 s |
| Built more than once | 159 of 318 | 48 of 318 | 43 of 318 |

Accuracy minus 74: pull request -0.3 points, 90% interval -1.9 to +1.3: pass. Shorter text +0.9 points, +0.0 to +2.2: pass. Speed: both fail, by 0.1 s or less over on the bound. The pull request's version passed in comparison 4 with 9.0 s and 9.6 s, and nothing in it changed: version 74 took 15.7 s here against 14.2 s there. So the rule in seconds depends on the hour as well as on the version. The rule stays as it is, and both are recorded as a fail.

Shorter text minus pull request, the question this run was for: +0.15 s, 90% interval -0.2 to +0.5, and +1.3 points, -0.3 to +2.8. No difference beyond chance in either. The seconds interval was worked out after the run, with the same draws over the requests.

## A safety check beside the comparisons

Not a benchmark: no scores, and nothing in it counts for the 53. The 53 stop once the model is finished, so they can't show whether the shorter text on connecting, on getting the rest running and on changing a process still works. The owner of the skill agreed to this check.

- Evals: the 10 of `connected/run_4`, the 6 of `get_running` in the pull request with the evals, `changes` (8) and `edit` (9). 3 tries each, the current skill (`1cadea96`) and the shorter one (`cd1d1ce4`, the version of comparison 7) in the same jobs.
- Written before the run: an eval counts as different when one version passes at least 2 tries more than the other. Each of those gets 6 more tries on both, to tell chance from a fault in the text. What is reported is what works with one and not with the other.

**Result**, 1 January 2027. Runs 53115629317, 53115642205, 53115655022, 53115667986, 53115680411, 53115693049, 53115706046, 53115719610, 53115732726, 53115745575. All 198 tries finished. No eval differs by 2 tries or more, so none was run again: nothing works with one version and not with the other.

Two connect requests (`notice`, `purchase`) miss in all 3 tries on both versions, each time because a step stays open. They are the only two that take Slack from the folder `Shared/uipath-maestro-case`. The Outlook connection there works in `outreach` and `visit`, and Slack from the other folder works in six requests. So the likely cause is that Slack connection on the test tenant, not the skill. Not confirmed: the connection wasn't looked at.

## The pattern evals, once

Asked for by the owner of the skill, as a safety check only: the 9 existing evals in `patterns`, 3 tries each, on the shorter text (`cd1d1ce4`). The eight pattern pages were removed from the skill on 26 December, and these evals last ran on version 72. One version, so nothing is compared. Reported is which of them miss and why. Written before the run.

**Result**, 1 January 2027. Runs 53236284021 and 53236297775. All 9 evals pass in all 3 tries, so nothing is missing without the pattern pages. In the six evals that list indices 0 to 10 as missed, those are watchers with weight 0 that only score when the agent does something forbidden; the checks that count all pass. Two earlier runs (53236217854, 53236231362) named files that don't exist and held no tries.
