# Compliance replies — what the admin sees

The admin portal is the dashboard; this skill is the analyst who reads it for the admin. A reply in the terminal gives the verdict, what needs the admin, and the one decision to make next. The full views ([posture-view.md](./coverage/posture-view.md), [views.md](./coverage/views.md), [enable-view.md](./coverage/enable-view.md), [apply-and-conflicts.md](./coverage/apply-and-conflicts.md)) are printed one section at a time when the admin picks `Show details`, or as asked when the admin names one ("show everything", "show the conflicts table", "show the policy cards"); see [§ Show details](#show-details). Their parsing, counting and status rules still decide every number and word below.

## The reply

Every compliance-standard reply is these parts, in this order:

1. **Verdict** — one bold line, then at most one plain line: the standard, its state on the tenant, one headline number and what it means. States: `not applied`, `in Observe`, `enforced`, `applied` (modes off), `applied, mode not chosen`.
2. **Needs your attention** — one bullet per kind of action, in the order of the table below, each with its count and the products it touches. Leave the heading out when nothing applies, and write `Nothing needs your attention.` instead.
3. **Decision detail** — only what the next decision can't be made without: the conflicts before the admin chooses keep or update, what an apply or disable changes before its confirmation. Nothing else.
4. **The question** — one selectable prompt ([SKILL.md Critical Rule 13](../../SKILL.md#critical-rules)): 2–4 options, the most likely first, `Show details` (while a section is left to show) and `Done for now` last. Each attention bullet is one option, worded as its action.
5. **Preview disclaimer** — one line, from [preview-gate.md](./preview-gate.md).

Format: Markdown — bold, bullets, and tables of at most 6 rows. No box-drawing characters, no `━━━` rules, no fenced code block around the reply. Before the question, the reply fits in about 20 lines.

A list in parts 2–3 shows its items when it has 5 or fewer; with more, give the count and the products; the list is then a section of `Show details` (`The 16 manual settings`). The one list that is always shown in full is the conflicts before keep-or-update (step 2 of [full-apply § Modes on](./full-apply/impl.md#modes-on)), one row each, because the admin decides each one.

Words and numbers are the admin portal's (requirements, settings, Enforce, Observe, Fully enforced, Needs manual setup), so the admin can check them against the portal. No ids, raw keys, product identifiers or API status strings.

## Needs your attention — the bullets

| Kind | Bullet | Its option |
|---|---|---|
| Not applied | none: the verdict already says it | `Enforce <packName>` / `Observe <packName>` (modes on) · `Apply <packName>` (modes off) |
| Not enforced (modes on, active, Observe or mode not chosen) | `<packName> only reports; it doesn't block anything yet` | `Enforce <packName>` |
| Conflicts before an apply | `<N> settings in your policy "<live PolicyName>" (<product>) differ from the standard: when you enforce, you keep or update each` (modes off: `…: applying replaces them with the standard's values`) | — (asked after the mode) |
| Changed since applied (conflicts on an enforced pack, or ⟳ drift) | `<n> settings were changed in AOps and no longer match the standard (<products>)` | `Correct the <n> changed settings` |
| Missing policy (Unverifiable / Cannot Be Checked) | `The <catalog PolicyName> policy for <product> is missing, so its <n> settings can't be checked` | `Turn <packName> off and apply it again` |
| Manual settings (⚙ / Needs configuration) | `<M> settings need a value only you can set` | `Configure the <M> manual settings` |

The counts come from the full view of the same case (its definitions, not new ones): conflicts = `Summary.ConflictCount`; changed = the ⟳ / Drifted settings; manual = the view's Needs-configuration count (the Enforced view's `M`); missing = the products whose coverage status is `unverifiable`.

## By case

The case is chosen as in [coverage/impl.md § Posture plan presentation](./coverage/impl.md#posture-plan-presentation). Headline numbers come from the full view of that case.

**Posture, not applied** (case 1) — headline: requirements the tenant's own policies already meet (`ClauseSummary.FullyDeployedCount` of the total). Then what applying does, in one line per mode (modes on) or one line (modes off), with the ✓ / ⚙ counts from [If you apply / If you enforce](./coverage/apply-and-conflicts.md#if-you-apply--if-you-enforce).

> **UiPath ISO 42001 isn't applied on appsdevDefault.** Your own policies already meet 4 of 23 requirements.
>
> - **Enforce** blocks violations, all 23 requirements: 48 settings set, 17 then need a value from you.
> - **Observe** only reports, 9 of 23 requirements, and changes nothing in your AOps policies.
>
> **Needs your attention**
> - 9 settings in your policy "aitl-22-nov-2026" (AI Trust Layer) differ from the standard: when you enforce, you keep or update each

Question `What would you like to do next?`: `Enforce UiPath ISO 42001` · `Observe UiPath ISO 42001` · `Show details` · `Done for now`.

**Asked to apply, enable or enforce** (the Enable view's case) — the same reply as posture-not-applied, with the question `How should <packName> run on <tenantName>?` from [full-apply § Step 1](./full-apply/impl.md#step-1--ask-how-the-standard-should-run). For a pack already active in Observe, the verdict says so and the Observe line is marked `(current)`.

**Posture, in Observe** (case 0) — headline: Fully observed `F` of `T` (the Observe view's counts). Bullets: not enforced, then the rest.

**Posture, enforced** (case 0, modes on) — headline: Fully enforced `F` of `T` requirements (`pct`%), from the Enforced view.

> **UiPath ISO 42001 is enforced on DefaultTenant.** 18 of 23 requirements are fully covered (78%).
>
> **Needs your attention**
> - 3 settings were changed in AOps and no longer match the standard (Studio, Robot)
> - The AI Capabilities And Safety Governance policy for AI Trust Layer is missing, so its 4 settings can't be checked
> - 16 settings need a value only you can set

Question: `Correct the 3 changed settings` · `Turn UiPath ISO 42001 off and apply it again` · `Show details` · `Done for now` (the manual-settings option comes back once the first two are done, or replaces the second when there's no missing policy — at most 4 options).

**Posture, applied with gaps** (modes off, case 3) — headline: `ClauseSummary.FullyDeployedCount` of the total requirements fully covered. Bullets as the table.

**All settings applied** (case 2) — `**All <packName> recommended settings are applied on <tenantName>.**` and `Nothing needs your attention.` Question: `Remove <packName>` · `Done for now`.

**Choosing keep or update** (full-apply step 2–3, Enforce with conflicts) — one line on what enforce does to the admin's policy (`P1 "aitl-22-nov-2026" (AI Trust Layer) is replaced by "AI Capabilities And Safety Governance", which starts from its values; P1 itself isn't edited.`), then `Keep: your value stays, but <packName> reports that setting as not met. Update: the setting takes the value the standard recommends.`, then the conflicts, one row each, grouped by policy:

> | # | Setting | Yours today | Standard |
> |---|---|---|---|
> | C1 | Agent Guardrail — Sensitive Data Exposure (7 settings) | Disabled / Not set | Enabled |
> | C4 | Trace Management — Trace Data TTL · TTL enforcement | 30d · Disabled | 7d · Enabled |

A conflict that another active standard also holds gets ` (also required by <other standard>)` after its setting; one whose current value already meets the standard gets ` (meets the standard either way)`. Then the question of step 3.

**Confirming an apply** (full-apply step 4, and the modes-off confirmation) — verdict line `**Enforce <packName> on <tenantName>?**` (or `Apply in Observe` / `Apply`), then at most 4 bullets: what happens to the admin's policies (counts by product, and each of the admin's own policies that is replaced, by name), the conflict choices (`7 updated to the standard; 2 kept: C4 Trace Data TTL (30d), C7 Enable Coded Agents (Not set)` — kept and per-license-type conflicts by name, updated ones as a count), the settings that will still need a value (count), and for modes off that conflicting values are replaced. Then the confirmation question.

**After an apply** (full-apply § Report) — verdict `**<packName> is now enforced on <tenantName>.**` (or `applied` / `in Observe`), then the posture reply of the new state (bullets and question), then `Applied by <Identity> · <date>. Your auditor determines compliance status.`

**Disable** — see [disable/impl.md](./disable/impl.md): the what-turns-off line, where the policies go (one line per product, by count when more than 5), then the confirmation.

## Show details

A full view is too long to read at once, so `Show details` prints no view. It asks a second selectable question ([SKILL.md Critical Rule 13](../../SKILL.md#critical-rules)): question `Which details do you want to see?`, header `Details`, options the sections of the case's full view from the table below, in its order, at most 4, each with a few words on what it shows. Leave out a section that is empty (its count is 0) or already on screen in this flow.

Picking a section prints only that section, filled in as its view file defines it, in one fenced code block, then asks the first question again. That question keeps `Show details` while a section is left to show. Without a selectable prompt: print the sections as a numbered list under `Details:` and END YOUR REPLY.

| Case | Sections, in this order |
|---|---|
| Posture not applied, or asked to apply (modes on: the [Enable view](./coverage/enable-view.md#enable-view)) | `The <N> conflicts`: the conflict banner and CONFLICTS TO RESOLVE, by requirement · `What happens to your AOps policies`: YOUR DEPLOYED POLICIES and WHAT HAPPENS TO YOUR AOPS POLICIES · `Requirements by status`: the [posture view](./coverage/posture-view.md#coverage--posture-view)'s REQUIREMENTS box and its per-status lists, Outside platform scope included · `Every setting`: the posture view's DETAILS |
| Posture not applied, modes off | The same four, the conflicts from [If you apply](./coverage/apply-and-conflicts.md#if-you-apply--if-you-enforce) (CONFLICTS — REPLACED ON APPLY) |
| Posture, applied with gaps (modes off) | `The <n> changed settings`: the ⟳ rows of DETAILS with their sub-lines · `The <M> manual settings`: the ⚙ rows of DETAILS with their sub-lines · `Requirements and policy status`: REQUIREMENTS, POLICY STATUS, IMPACT OF WHAT'S NOT APPLIED and the per-status lists · `Every setting`: DETAILS |
| In Observe ([Observe view](./coverage/views.md#observe-view)) | `What Observe watches`: COVERAGE and the POLICIES card · `The <N> conflicts`: the ones the admin keeps or updates on Enforce (CONFLICTS — RESOLVE THEM TO ENFORCE) · `What enforcing changes`: the Enforce part of WHAT HAPPENS TO YOUR AOPS POLICIES |
| Enforced ([Enforced view](./coverage/views.md#enforced-view)) | `The <n> changed settings`: every card's DRIFTED FROM THE STANDARD panel · `The <M> manual settings`: the Needs configuration rows with their `ConfigLocation` · `Policies by state`: COVERAGE and POLICIES, every card · `Evidence checks`: ALSO RECORDED AS EVIDENCE |
| After an apply | Enforce: the Enforced sections above. Observe or modes off: the [full report](./full-apply/impl.md#report) is short, so `Show details` prints it whole |

Choosing keep or update and confirming an apply have no `Show details` option, because their question is the decision itself. Print the longer form of the conflicts ([full-apply § Step 3](./full-apply/impl.md#step-3--ask-for-every-conflict-keep-the-current-value-or-update-to-the-standards-recommendation)) or the full confirmation ([§ Step 4](./full-apply/impl.md#step-4--confirm)) only when the admin asks for it ("show each conflict in full", "show every choice").

A request that names a section ("show the conflicts", "show all requirements") prints that section as if it had been picked. The whole view is printed only when the admin asks for it in their own words ("show everything", "show the full view", or typed through the tool's Other): print it as its file defines it, then ask the first question again.
