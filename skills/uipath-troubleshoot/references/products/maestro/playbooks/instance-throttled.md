---
confidence: high
---

# Instance Throttled

## Context

What this looks like:
- A BPMN, Flow or Case instance is `Running` and takes much longer than usual, with no incident and no error
- `IsThrottled: true` on `instance get`, `instance list` or `instance element-executions`
- Many steps start and complete, each one slowly

What can cause it (`IsThrottled: true`):
- **The instance** runs more activities per minute than one instance may: a large batch, a tight loop, parallel branches, or frequent API calls in a loop
- **The tenant** runs more activities per minute than its limit, over all its processes together. Any instance that is active at that time is slowed, also one that does little itself

What to look for:
- Throttling is not an error. The instance keeps running at a reduced rate, and no work or data is lost
- It lifts by itself once the activity rate drops. It cannot be turned off for one process
- `IsThrottled` covers the current minute only, so it can go on and off while an instance is slow. One `false` does not mean that throttling is over, or that it did not happen earlier
- `ThrottledCount` on `processes list` counts the instances that were over their **own** limit in the last full minute. It is also `0` when the count is not available
- A tenant also has limits per activity type. Those slow an instance while `IsThrottled` stays `false`

Reference: [Instance throttling](https://docs.uipath.com/maestro/automation-cloud/latest/user-guide/instance-throttling)

## Investigation

Substitute `<type>` with `bpmn`, `flow` or `case`.

1. Read the flag and the status: `uip maestro <type> instance get <instance-id> --folder-key <folder-key> --output json`. If `IsThrottled` is `false`, read it a few more times over the next minutes
2. Confirm that there is no open incident: `uip maestro <type> instance incidents <instance-id> --folder-key <folder-key> --output json`. An open incident is a separate problem. Diagnose it with its own playbook first
3. See where the time went: `uip maestro <type> instance element-executions <instance-id> --folder-key <folder-key> --output json`
   - Many steps, each slower than usual: this fits throttling
   - One step holds most of the time, or waits for a job, a person or a message: throttling does not explain that wait, even with `IsThrottled: true`. Follow that step: check its job in Orchestrator, or see [bpmn-job-stuck.md](./bpmn-job-stuck.md)
4. Find which limit applies: `uip maestro <type> processes list --output json`. The count lags `IsThrottled` by up to a few minutes, so read it several times over that period
   - `ThrottledCount` above `0` for this process: at least one of its instances is over its own limit. It may not be this one, and the tenant can be over its limit at the same time
   - Stays `0` while the instance shows `IsThrottled: true`: the tenant total is the likelier cause. Look for other processes with many running instances
   - Loops, multi-instance markers and parallel branches in `uip maestro <type> instance asset <instance-id> --folder-key <folder-key> --output json` support that this instance is over its own limit. They do not prove it

Throttling is the reason when `IsThrottled` is `true`, no incident is open, and the time is spread over many steps. If only the flag is there, say that the instance is throttled and that something else holds it up.

If the instance has finished, or the flag stays `false`: the CLI does not show past throttling. Ask the user to open the instance in Maestro and look for `Throttled` entries on the **Action history** tab.

## Resolution

- **Now: let the instance run.** It continues by itself, only slower. Read `IsThrottled` several times over a few minutes to see whether it has lifted
- **Check the timeouts now.** Throttling does not extend a timer or a timeout that the process sets itself, so one can fire before the slow step finishes and change the result. If none does, the result is the same as without throttling
- **Do not retry, cancel, pause or restart it to speed it up.** Nothing is broken, and a new run repeats the finished work
- **If it happens often and the instance is over its own limit:** split large batches across several instances, do more work per activity, add short delays between loop iterations, or schedule batch runs off-peak
- **If it happens often and the tenant is over its limit:** spread the busiest processes over the day. UiPath manages the limits, so contact UiPath support if that is not enough. One slow run is not a reason to open a ticket
