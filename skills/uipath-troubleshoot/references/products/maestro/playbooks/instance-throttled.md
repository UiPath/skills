---
confidence: high
---

# Instance Throttled

## Context

What this looks like:
- A BPMN, Flow or Case instance is `Running` and takes much longer than usual, with no incident and no error
- `IsThrottled: true` on `instance get`, `instance list` or `instance element-executions`
- Steps still start and complete, each one slowly

What can cause it:
- The instance ran a high number of activities in a short time: a large batch, a tight loop, parallel branches, or frequent API calls in a loop
- The tenant went over a limit on how often an activity type can run, so the instance's next activities wait in a lower-priority queue

What to look for:
- Throttling is not an error. The instance keeps running at a reduced rate, and no work or data is lost
- It lifts by itself once the activity rate drops. It cannot be turned off for one process
- `IsThrottled` is the state at the time of the read. `false` now does not mean that the instance was not throttled earlier
- `ThrottledCount` on `processes list` can be `0` while an instance shows `IsThrottled: true`. Trust the instance

Reference: [Instance throttling](https://docs.uipath.com/maestro/automation-cloud/latest/user-guide/instance-throttling)

## Investigation

Substitute `<type>` with `bpmn`, `flow` or `case`.

1. Read the flag and the status: `uip maestro <type> instance get <instance-id> --folder-key <folder-key> --output json`
2. Confirm that there is no open incident: `uip maestro <type> instance incidents <instance-id> --folder-key <folder-key> --output json`. An open incident is a separate problem. Diagnose it with its own playbook first
3. Confirm that steps still complete: `uip maestro <type> instance element-executions <instance-id> --folder-key <folder-key> --output json`
4. Look for the source of the activity in the deployed definition: `uip maestro <type> instance asset <instance-id> --folder-key <folder-key> --output json`. Loops, multi-instance markers and parallel branches point to the first cause. If there are none, say that the instance's own definition does not explain it and that the tenant limit is the likelier cause

`IsThrottled: true` with status `Running` and no open incident confirms throttling as the reason the instance is slow. Which of the two causes applies does not change what to do now.

## Resolution

- **Now: no action is needed.** Let the instance run. It finishes with the same result, only later. Read `IsThrottled` again to see when it lifts
- **Do not retry, cancel, pause or restart it to speed it up.** Nothing is broken, and a new run repeats the finished work
- **If it happens often and the instance is the cause:** split large batches across several instances, do more work per activity, add short delays between loop iterations, or schedule batch runs off-peak
- **If the process sets its own timeouts:** check that they are longer than a throttled run. Throttling does not extend them
- **If a tenant limit keeps affecting the process:** UiPath manages those limits, so contact UiPath support. One slow run is not a reason to open a ticket
