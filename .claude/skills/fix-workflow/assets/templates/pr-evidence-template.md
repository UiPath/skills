<!-- Evidence section for a fix PR. Keep every row; write "not run: <reason>" or "not required" instead of deleting.
     Current with the head; no per-round history. -->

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

Behavior prompts, answers, models: <…>. Evidence validated at `<SHA>`; later commits: <none | why they don't change what the agent reads>.

## Unverified

- <level or claim, reason>

## Ship chain

<Release pick / package release / pin bumps needed before the surface runs it.>
