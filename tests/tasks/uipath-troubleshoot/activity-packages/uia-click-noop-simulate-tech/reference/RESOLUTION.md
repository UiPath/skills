# Final Resolution

Here is the investigation result.

---

**Root Cause:** The "Click 'Submit Claim'" activity (modern `NClick`, `IdRef NClick_1`) in `Main.xaml` is configured with `InteractionMode = Simulate` against a **Java** Submit button (the enclosing `Use Application` scope and the Click both target `<wnd app='java.exe' cls='SunAwtFrame' title='Claims Entry System' />` with a `<java role='push button' name='Submit Claim' />` element selector). Simulate acts through the element's control/accessibility API; this Submit control **accepted the Simulate event without performing the action** — the activity reports Successful as soon as the element is found and the event is dispatched, so the Submit button was never actuated even though the activity "succeeded". This is per-control, not a technology rule: Simulate is supported (and recommended) for Java, so `app='java.exe'` alone is not the cause; this is the likely cause, to be confirmed by re-running the Click with **Hardware Events**. Because there is **no Verify Execution** on the activity, nothing asserted the outcome, so the miss never faulted: the job ended `Successful` with zero Error logs.

**What went wrong:** A click that produced no effect was reported as success because the Submit control did not act on the Simulate (control-API) event, and no Verify Execution was configured to catch the no-op.

**Why (causal chain):**

- **Confirmed (the no-op):** The runtime Info logs show `Click 'Submit Claim' execution ended` immediately followed by `Claim status after submit: Draft`. The status is still **Draft** after the submit click — a submitted claim would read `Submitted`. That is runtime proof the click had no effect, not merely a suspicion from source.
- **Likely (the cause), to be confirmed by a Hardware Events re-run:** The Click's `InteractionMode = Simulate`, single left click with no modifiers, and there is no `UI_CONTROL_API` Error log — so the control took the API-level event without acting, a silent no-op. This is exactly the observed behaviour. The target being Java is not evidence either way (Simulate is supported for Java); the re-run on `HardwareEvents` is what confirms the input-method cause — if it still misses, the cause is elsewhere (overlay, wrong element, focus, timing).
- **Confirmed (why it was silent):** The activity has no `VerifyOptions` block at all, so there was nothing to assert the post-click state and turn the miss into a fault.
- **Confirmed (HA not involved):** Healing Agent is disabled on this job (`AutopilotForRobots.Enabled = false`); it plays no part and needs no change.

**Evidence:**

### UI Automation (Root Cause)
- `Main.xaml` → `NClick_1` "Click 'Submit Claim'": `InteractionMode = Simulate`, no `VerifyOptions`.
- Target selector `<java role='push button' name='Submit Claim' />`; scope `Claims - Java` (`NApplicationCard_1`) `TargetApp.Selector = <wnd app='java.exe' cls='SunAwtFrame' title='Claims Entry System' />` → Java technology.
- Project `ClaimsSubmit`: UiPath.UIAutomation.Activities 26.5.0-alpha.12216680 (modern UIAutomationNext).
- No `Cannot use UI_CONTROL_API on this UI node` Error log — the node took the control-API call, it just did not act on it.

### Orchestrator (Runtime evidence)
- Job `ClaimsSubmit` (folder Finance, key `7c4e1a9b-2d6f-4a81-b3e0-9f5c1d8a2e44`): `State = Successful`, Unattended, host MOCK-HOST.
- Error logs: **zero** entries. No `SelectorNotFound` / `NodeNotFound` / `UiElementNotFound` / `VerifyActivityExecutionException`.
- Info logs: `Click 'Submit Claim' execution ended` then `Claim status after submit: Draft` (status unchanged → no effect).
- `AutopilotForRobots.Enabled = false` (Healing Agent not involved).

**Immediate fix:**

### UI Automation (Root Cause)
1. **Run the Click on Hardware Events instead of Simulate: re-run/compare it on Hardware Events (e.g. on a test claim), and keep Hardware Events if the claim then reaches `Submitted`.**
   - *Why:* Hardware Events drives the physical cursor/keyboard and works regardless of the UI framework; this Submit control does not act on the Simulate event. Re-run and confirm the claim reaches `Submitted` — that re-run is what confirms the cause.
   - *Where:* `Main.xaml`, activity `NClick_1` "Click 'Submit Claim'", `InteractionMode` property — the Click itself sets `Simulate`, so the change goes on `NClick_1`, not on the `Use Application` scope.
   - *Note:* Hardware Events requires an interactive session with the target in the foreground (unattended is fine on an interactive robot session).
2. **Add a real Verify Execution target** to the Click — an element/state that exists only after a successful submit (e.g. status = `Submitted`, or a confirmation element) with a non-trivial Timeout.
   - *Why:* today nothing asserts the outcome, so a future miss would again pass silently; a real Verify target makes it FAULT instead.
   - *Not this fix:* a Verify that checks the `Claim Status` label/field (or the Submit button, or the claim form) appears or exists — those elements already exist while the claim is Draft, so that Verify can never fail and leaves the gap open. Set `Retry = False`: the default Retry re-runs the Click itself, so a slow confirmation can submit the claim twice.

**Preventive fix:**
1. Where a control in the Java claims app does not act on Simulate, use **Hardware Events** for it; do not pick the input method from the technology alone.
2. Never leave Verify Execution unset on action activities whose effect matters.

**Investigation summary:**

| # | Hypothesis | Confidence | Status | Root Cause? | Resolution |
|---|------------|------------|--------|-------------|------------|
| H1 | Submit control did not act on the Simulate (control-API) event → silent no-op | High | **Likely; to be confirmed by Hardware Events re-run** | **Yes** | Hardware Events re-run on the Click; switch to it when confirmed |
| H2 | Missing Verify Execution → miss undetected | High | **Confirmed** | Contributing (why silent) | Add real Verify target |
| H3 | Selector matched wrong/duplicate element | Low | Eliminated | No | Selector resolves the intended Java button |
| H4 | Healing Agent gated off | Low | Eliminated | No | HA disabled on job; not involved |

---

> The no-op is confirmed from runtime evidence (status still Draft after the click); the input-method cause comes from source (`InteractionMode=Simulate`, no `UI_CONTROL_API` error) and is to be confirmed by re-running on Hardware Events. The fix is to switch the Click to Hardware Events; adding a Verify target hardens against future silent misses.
