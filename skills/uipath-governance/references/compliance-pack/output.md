# Compliance replies — what the admin sees

The admin portal is the dashboard; this skill is the analyst who reads it for the admin. A reply in the terminal is a **scorecard**: fixed sections, always in the same order, so the admin learns where to look. Each line names the thing, its number and what the number means — never a bare count, never a full view. The full views ([posture-view.md](./coverage/posture-view.md), [views.md](./coverage/views.md), [enable-view.md](./coverage/enable-view.md), [apply-and-conflicts.md](./coverage/apply-and-conflicts.md)) are printed one section at a time when the admin picks `Show details`, or as asked when the admin names one ("show everything", "show the conflicts table", "show the policy cards"); see [§ Show details](#show-details). Their parsing, counting and status rules still decide every number and word below.

## The scorecard

Every posture, apply and enable reply is these sections, in this order. Status, Coverage and Next always appear; leave out any other section that has nothing to say.

1. **Status** — one bold line `**<packName> · <tenantName> · <state>**`, then one plain line on what the state means for the admin's agents and automations. States: `Not applied` (nothing configured yet), `Observe mode` (reports violations; blocks nothing yet), `Enforced` (blocks violations), `Applied` (modes off), `Applied, mode not chosen`.
2. **Coverage** — line 1: the case's headline, `<F> of <T> requirements <fully covered | fully observed | already met by your own policies> (<pct>%)`. Line 2: the rest of the breakdown, joined with ` · ` (e.g. `3 partly observable · 11 covered only on Enforce`). Counts from the case's full view.
3. **In place** — at most 3 bullets on what already works: the standard's policy settings by status (`3 guardrails enforced, 30 checks observed`), the admin's own policies and what happens to them (`Your 8 AOps policies: unchanged`). Name policies when 3 or fewer; otherwise count them by product.
4. **Missing** — one bullet per kind of gap, in the order of [§ Missing — the bullets](#missing--the-bullets), each saying what is missing and where (policy name, product). A newer standard version in the catalog is the last bullet (`Installed <x>; <y> available`). When nothing is missing: `Nothing is missing.`
5. **If you <next action>** — one line with what the most likely next action changes, joined with ` · `: settings applied (✓), settings that will need the admin's value (⚙), conflicts to decide, policies replaced or updated. Counts from [If you apply / If you enforce](./coverage/apply-and-conflicts.md#if-you-apply--if-you-enforce). For a pack not applied with modes on, write two lines, `If you enforce` and `If you observe`. Leave the section out when no action is left.
6. **Next** — one selectable prompt ([SKILL.md Critical Rule 13](../../SKILL.md#critical-rules)): 2–4 options, the most likely first, `Show details` (while a section is left to show) and `Done for now` last. Each Missing bullet that has an action is one option, worded as its action.
7. **Preview disclaimer** — one line, from [preview-gate.md](./preview-gate.md).

Format: Markdown. Section labels in bold on their own line; their content as short bullets or `·`-joined lines. No box-drawing characters, no `━━━` rules, no tables in the scorecard, no fenced code block around the reply. Before the question, the reply fits in about 25 lines.

A list in a section shows its items when it has 5 or fewer; with more, give the count and the products, and the list becomes a section of `Show details` (`The 16 manual settings`). The one list always shown in full is the conflicts before keep-or-update (step 2 of [full-apply § Modes on](./full-apply/impl.md#modes-on)), one row each, because the admin decides each one.

Words and numbers are the admin portal's (requirements, settings, Enforce, Observe, Fully enforced, Needs manual setup), so the admin can check them against the portal. No ids, raw keys, product identifiers or API status strings.

## Missing — the bullets

| Kind | Bullet | Its option |
|---|---|---|
| Not applied | none: Status already says it | `Enforce <packName>` / `Observe <packName>` (modes on) · `Apply <packName>` (modes off) |
| Not enforced (modes on, active, Observe or mode not chosen) | `Enforce is off: <n> requirements are covered only once you enforce` | `Enforce <packName>` |
| Conflicts before an apply | `<N> conflicts: <setting> is <their value> in "<live PolicyName>" (<product>); the standard wants <value>` (one conflict) or `<N> settings in "<live PolicyName>" (<product>) differ from the standard` (more); modes off: add `; applying replaces them` | — (asked after the mode) |
| Changed since applied (conflicts on an enforced pack, or ⟳ drift) | `<n> settings were changed in AOps and no longer match the standard (<products>)` | `Correct the <n> changed settings` |
| Missing policy (Unverifiable / Cannot Be Checked) | `The <catalog PolicyName> policy for <product> is missing, so its <n> settings can't be checked` | the recreate option ([§ Recreating a missing policy](#recreating-a-missing-policy)) |
| Manual settings (⚙ / Needs configuration) | `<M> settings need a value only you can set` | `Configure the <M> manual settings` |

The counts come from the full view of the same case (its definitions, not new ones): conflicts = `Summary.ConflictCount`; changed = the ⟳ / Drifted settings; manual = the view's Needs-configuration count (the Enforced view's `M`); missing = the products whose coverage status is `unverifiable`.

## By case

The case is chosen as in [coverage/impl.md § Posture plan presentation](./coverage/impl.md#posture-plan-presentation). Headline numbers come from the full view of that case.

**Posture, not applied** (case 1) — Coverage: requirements the tenant's own policies already meet (`ClauseSummary.FullyDeployedCount` of the total). In place: the admin's policies that already meet requirements. If you enforce / If you observe: one line each (modes on), or If you apply (modes off).

> **UiPath ISO 42001 · appsdevDefault · Not applied**
> Nothing is configured for this standard yet.
>
> **Coverage**
> - 4 of 23 requirements already met by your own policies (17%)
>
> **Missing**
> - 1 conflict: Sensitive Data Exposure is Disabled in "aitl-22-nov-2026" (AI Trust Layer); the standard wants Enabled
>
> **If you enforce**: blocks violations, all 23 requirements · 48 settings applied · 17 need your value · 1 conflict to decide
> **If you observe**: reports only, 9 of 23 requirements · your AOps policies unchanged

Next `What would you like to do next?`: `Enforce UiPath ISO 42001` · `Observe UiPath ISO 42001` · `Show details` · `Done for now`.

**Asked to apply, enable or enforce** (the Enable view's case) — the same scorecard as posture-not-applied, with the question `How should <packName> run on <tenantName>?` from [full-apply § Step 1](./full-apply/impl.md#step-1--ask-how-the-standard-should-run). For a pack already active in Observe, Status says so and the If you observe line is marked `(current)`.

**Posture, in Observe** (case 0) — Coverage: Fully observed `F` of `T`, then partly observable · covered only on Enforce (the Observe view's counts). In place: the POLICIES card's settings by status, and the admin's deployed policies (unchanged in Observe). Missing: not enforced first, then the rest.

> **UiPath ISO 42001 · Engineering · Observe mode**
> Reports violations; blocks nothing yet.
>
> **Coverage**
> - 9 of 23 requirements fully observed (39%)
> - 3 partly observable · 11 covered only on Enforce
>
> **In place**
> - ISO 42001 policy: 3 guardrails enforced, 30 checks observed
> - Your 8 AOps policies: unchanged
>
> **Missing**
> - Enforce is off: 11 requirements are covered only once you enforce
> - 1 conflict: Sentiment Detection is Disabled in "AI Capabilities And Safety Governance" (AI Trust Layer); the standard wants Enabled
> - Installed 4.0.0; 5.0.9 available
>
> **If you enforce**: 51 settings applied · 14 need your value · 1 conflict to decide

Next: `Enforce UiPath ISO 42001` · `Disable UiPath ISO 42001` · `Show details` · `Done for now` (`Disable all <N> compliance standards` instead when modes are on and other standards are active too).

**Posture, enforced** (case 0, modes on) — Coverage: Fully enforced `F` of `T` requirements (`pct`%), from the Enforced view. In place: settings enforced, by product. No If-you line unless a Missing bullet has an action.

> **UiPath ISO 42001 · DefaultTenant · Enforced**
> Blocks violations.
>
> **Coverage**
> - 18 of 23 requirements fully covered (78%)
> - 2 partly covered · 3 can't be checked
>
> **Missing**
> - 3 settings were changed in AOps and no longer match the standard (Studio, Robot)
> - The AI Capabilities And Safety Governance policy for AI Trust Layer is missing, so its 4 settings can't be checked
> - 16 settings need a value only you can set

Next: `Correct the 3 changed settings` · `Disable UiPath ISO 42001 and apply it again` · `Show details` · `Done for now` (the manual-settings option comes back once the first two are done, or replaces the second when there's no missing policy — at most 4 options). The disable option is dropped here, so the line under the question says `To disable it, say "disable UiPath ISO 42001".`

**Posture, applied with gaps** (modes off, case 3) — Coverage: `ClauseSummary.FullyDeployedCount` of the total requirements fully covered. Missing: bullets as the table.

**All settings applied** (case 2) — Status `**<packName> · <tenantName> · Applied**`, Coverage as the view, Missing `Nothing is missing.` Next: `<Disable option>` · `Done for now`.

**Choosing keep or update** (full-apply step 2–3, Enforce with conflicts) — one line on what enforce does to the admin's policy (`P1 "aitl-22-nov-2026" (AI Trust Layer) is replaced by "AI Capabilities And Safety Governance", which starts from its values; P1 itself isn't edited.`), then `Keep: your value stays, but <packName> reports that setting as not met. Update: the setting takes the value the standard recommends.`, then the conflicts, one row each, grouped by policy:

> | # | Setting | Yours today | Standard |
> |---|---|---|---|
> | C1 | Agent Guardrail — Sensitive Data Exposure (7 settings) | Disabled / Not set | Enabled |
> | C4 | Trace Management — Trace Data TTL · TTL enforcement | 30d · Disabled | 7d · Enabled |

A conflict that another active standard also holds gets ` (also required by <other standard>)` after its setting; one whose current value already meets the standard gets ` (meets the standard either way)`. Then the question of step 3.

**Confirming an apply** (full-apply step 4, and the modes-off confirmation) — verdict line `**Enforce <packName> on <tenantName>?**` (or `Apply in Observe` / `Apply`), then at most 4 bullets: what happens to the admin's policies (counts by product, and each of the admin's own policies that is replaced, by name), the conflict choices (`7 updated to the standard; 2 kept: C4 Trace Data TTL (30d), C7 Enable Coded Agents (Not set)` — kept and per-license-type conflicts by name, updated ones as a count), the settings that will still need a value (count), and for modes off that conflicting values are replaced. Then the confirmation question.

**After an apply, a fix, a turn-off, a cancel or a failure** — see [§ After every action](#after-every-action--the-guided-loop).

**Disabling** — see [disable/impl.md](./disable/impl.md): the what-turns-off line, where the policies go (one line per product, by count when more than 5), then the confirmation. After it: [§ After every action](#after-every-action--the-guided-loop).

## After every action — the guided loop

The admin is never left at a dead end. Every compliance reply ends with the Next question, unless the admin picked `Done for now`. After anything that changes the tenant, read the tenant again (`state get` and the pack's coverage, as in [coverage/impl.md](./coverage/impl.md)) and show the scorecard of the **new** state with its own Next, never the options from before the change.

| What just happened | Reply | Next, typically (`<Disable option>`: [§ The disable option](#the-disable-option)) |
|---|---|---|
| Enforced | `**<packName> is now enforced on <tenantName>.**`, the Enforced scorecard, `Applied by <Identity> · <date>. Your auditor determines compliance status.` | `Correct the changed settings` · `Configure the manual settings` · `<Disable option>` · `Show details` · `Done for now` |
| Applied in Observe | `**<packName> is now in Observe on <tenantName>.**`, the Observe scorecard, the same line | `Enforce <packName>` · `<Disable option>` · `Show details` · `Done for now` |
| Applied (modes off) | `**<packName> is now applied on <tenantName>.**`, its scorecard, the same line | `Configure the manual settings` · `<Disable option>` · `Done for now` |
| Changed or manual settings fixed (AOps handoff) | `**<n> settings updated on <tenantName>.**`, then the scorecard of the new state | whatever is still Missing · `<Disable option>` · `Done for now` |
| Disabled | `**<packName> is disabled on <tenantName>.**` (or `**All <N> compliance standards are disabled on <tenantName>.**`), where its policies went (from the disable response), then the not-applied scorecard | `Enforce <packName>` · `Observe <packName>` (or `Apply <packName>`) · `Done for now` |
| Disabled and applied again ([§ Recreating a missing policy](#recreating-a-missing-policy)) | the report of the apply, as the matching row above; when other standards were turned off with it, one line `<name 1>, <name 2> were turned off too and are still off.` | first, one option per standard still off, in the mode it had (`Enforce <name>` / `Observe <name>`); then as the matching row |
| Cancelled at a confirmation, or keep-or-update abandoned | `Nothing changed on <tenantName>.` | the Next question asked just before, again |
| A command failed after its retries | one line on what failed and what did or didn't change (read the tenant again to know), no raw error text | `Try again` · `Show details` · `Done for now` |
| `Done for now` | `Nothing changed. <packName> stays as it is on <tenantName>.` | none: the flow ends here |

### The disable option

Every applied state offers disabling, as the last action before `Show details`. Its wording depends on which standards are enabled on the tenant, because with modes on, disabling turns off every active standard together ([disable/impl.md § Modes on](./disable/impl.md#modes-on-disable-all)). Read both before offering it: whether modes are on (`Data.ModeSelectionEnabled` in the `settings.json` written in [coverage § Command](./coverage/impl.md#command)), and which standards are active (the `Data[]` entries with `active == true` from [catalog § List currently configured standards](./catalog/impl.md#list-currently-configured-standards)).

| Modes | Active standards | Option (description) |
|---|---|---|
| off | any | `Disable <packName>` (`Remove <packName>'s settings from <tenantName>; the other standards stay`) |
| on | only this one | `Disable <packName>` (`Remove its settings from <tenantName>; you confirm first`) |
| on | `<N>` > 1 | `Disable all <N> compliance standards` (`Turns off <name 1>, <name 2>, …: with modes on they turn off together`) |

Names come from joining `packId` to `catalog list` ([catalog/impl.md](./catalog/impl.md#list-currently-configured-standards)). If either read fails, offer `Disable <packName>` and let the disable flow's dry-run preview say what turns off. Picking it runs [disable/impl.md](./disable/impl.md), with its own preview and confirmation. When the 4-option cap drops it, add one line under the question: `To disable it, say "disable <packName>".`

### Recreating a missing policy

A Cannot Be Checked product means the standard's policy for it was deleted in Automation Ops, outside the standard. The only way to recreate it is to disable the standard and apply it again ([coverage/impl.md](./coverage/impl.md#posture-plan-presentation) case 3a). With modes on, disabling turns off every active standard, so the option says what it does, from the same two reads as [§ The disable option](#the-disable-option):

| Modes | Active standards | Option (description) |
|---|---|---|
| off, or on with only this one | — | `Disable <packName> and apply it again` (`Recreates the missing <product> policy; <packName>'s settings are off between the two steps`) |
| on | `<N>` > 1 | `Disable all <N> compliance standards and apply <packName> again` (`Recreates the missing policy; <name 1>, <name 2> are turned off too and stay off until you apply them again`) |

Before disabling, record each active standard's mode (`state get tenant $TENANT_ID <packId>` → `Data.Mode`). Then run [disable/impl.md](./disable/impl.md) and [full-apply/impl.md](./full-apply/impl.md), each behind its own confirmation. In the report, offer to apply every other standard that was turned off, in the mode it had ([§ After every action](#after-every-action--the-guided-loop), row "Disabled and applied again"), so none stays off unnoticed.

### Done for now

Every pick list ends with `Done for now` (`Leave <packName> as it is; nothing changes`): the Next question, the `Show details` section picker, and the question after a failure. Picking it runs no command and ends the flow with `Nothing changed. <packName> stays as it is on <tenantName>.` Two kinds of question don't take it, because they are already a yes/no on one step: a confirmation (its `Cancel` / `Do nothing` returns to the question asked before it) and the keep-or-update choice for a conflict.

## Show details

A full view is too long to read at once, so `Show details` prints no view. It asks a second selectable question ([SKILL.md Critical Rule 13](../../SKILL.md#critical-rules)): question `Which details do you want to see?`, header `Details`, options the sections of the case's full view from the table below, in its order, at most 2, each with a few words on what it shows, then `Show full details` (`The whole <view> view, every section at once`, naming the view: posture, Enable, Observe or Enforced), then `Done for now`. Leave out a section that is empty (its count is 0) or already on screen in this flow; a section that didn't fit is offered the next time the question is asked.

Picking a section prints only that section: its rows and numbers as its view file defines them, in the scorecard's plain style (bold label, bullets, Markdown tables of at most 6 rows; no box-drawing characters, no fenced code block). Then ask the first question again. That question keeps `Show details` while a section is left to show. Picking `Show full details` prints the case's whole view as its file defines it, then asks the first question again without `Show details`, because everything is on screen. Without a selectable prompt: print the sections as a numbered list under `Details:`, `Show full details` last, and END YOUR REPLY.

| Case | Sections, in this order |
|---|---|
| Posture not applied, or asked to apply (modes on: the [Enable view](./coverage/enable-view.md#enable-view)) | `The <N> conflicts`: the conflict banner and CONFLICTS TO RESOLVE, by requirement · `What happens to your AOps policies`: YOUR DEPLOYED POLICIES and WHAT HAPPENS TO YOUR AOPS POLICIES · `Requirements by status`: the [posture view](./coverage/posture-view.md#coverage--posture-view)'s REQUIREMENTS box and its per-status lists, Outside platform scope included · `Every setting`: the posture view's DETAILS |
| Posture not applied, modes off | The same four, the conflicts from [If you apply](./coverage/apply-and-conflicts.md#if-you-apply--if-you-enforce) (CONFLICTS — REPLACED ON APPLY) |
| Posture, applied with gaps (modes off) | `The <n> changed settings`: the ⟳ rows of DETAILS with their sub-lines · `The <M> manual settings`: the ⚙ rows of DETAILS with their sub-lines · `Requirements and policy status`: REQUIREMENTS, POLICY STATUS, IMPACT OF WHAT'S NOT APPLIED and the per-status lists · `Every setting`: DETAILS |
| In Observe ([Observe view](./coverage/views.md#observe-view)) | `What Observe watches`: COVERAGE and the POLICIES card · `The <N> conflicts`: the ones the admin keeps or updates on Enforce (CONFLICTS — RESOLVE THEM TO ENFORCE) · `What enforcing changes`: the Enforce part of WHAT HAPPENS TO YOUR AOPS POLICIES |
| Enforced ([Enforced view](./coverage/views.md#enforced-view)) | `The <n> changed settings`: every card's DRIFTED FROM THE STANDARD panel · `The <M> manual settings`: the Needs configuration rows with their `ConfigLocation` · `Policies by state`: COVERAGE and POLICIES, every card · `Evidence checks`: ALSO RECORDED AS EVIDENCE |
| After an apply | Enforce: the Enforced sections above. Observe or modes off: the [full report](./full-apply/impl.md#report) is short, so `Show details` prints it whole |

Choosing keep or update and confirming an apply have no `Show details` or `Done for now` option, because their question is the decision itself. Print the longer form of the conflicts ([full-apply § Step 3](./full-apply/impl.md#step-3--ask-for-every-conflict-keep-the-current-value-or-update-to-the-standards-recommendation)) or the full confirmation ([§ Step 4](./full-apply/impl.md#step-4--confirm)) only when the admin asks for it ("show each conflict in full", "show every choice").

A request that names a section ("show the conflicts", "show all requirements") prints that section as if it had been picked. The whole view is printed only when the admin picks `Show full details` or asks for it in their own words ("show everything", "show the full view", or typed through the tool's Other): print it as its file defines it, then ask the first question again.
