# How two versions of the BPMN skill are compared

TEST ONLY, not for main. Written before the first run of comparison 1.

## Test set 1

- 53 requests: `test-set-1.txt`. Requests and checks: `tests/tasks/uipath-maestro-bpmn/requests/`, as they are at the commit each run checks out.
- 6 tries per request and version: 318 processes per version.
- Plain words: the prompt is the request, and the agent finds the skill itself.
- Frozen: Claude Opus 5.5 at Claude Code's own default effort, Claude Code 2.1.358, coder-eval 0.12.20, `uip` 1.210.0-dev.11076, builder SDK 6.142.0, connectors library 2026.09.9.
- Both versions run in the same jobs, one try at a time.

A change to the set gets a new number and a written reason, is made between comparisons, and both versions are scored again.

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

- The set is run once per candidate. Nobody changes the skill because of a miss in it. Tuning happens on 23 other requests.
- A try that dies for a technical reason (`ERROR`, `BUILD_FAILED`, a job that dies) is repeated for both versions, and both new tries replace the old ones. `TIMEOUT` and running out of turns count as wrong.
- A check that turns out wrong is fixed for both versions, both are rescored, and the report says so.
- These requests helped to improve versions up to 74, so they aren't unseen. Before shipping, the final version runs once on new requests.

## Comparisons

1. Version 74 (`5b53bdc4`) against the latest version in the pull request (`20a3aa91`: low effort, check beside the compile, one sentence about a person's changes).

## Changes to this file

- 31 December 2026, 21:45 UTC, after comparison 1 had started and before any of its results existed or were read: the 10 seconds now count to the finished model. The first version counted to the first model. The new measure is the stricter one: on the 23 tuning requests the latest version's median was 9.0 s to the first model and 11.6 s to the finished one.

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
