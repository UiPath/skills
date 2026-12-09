# Coverage — Observe and Enforced views

Part of the posture check: read [impl.md](./impl.md) first (commands, parsing, which view to render). This file: the views for a standard that is applied, in Observe (case 0) or in Enforce.

**Output:** this file holds full views. By default the admin gets the short reply in [output.md](../output.md); print one section of a view from this file when the admin picks it under `Show details`, or a whole view only when the admin picks `Show full details` or asks for it by name ([output.md § Show details](../output.md#show-details)); either way filled in, in one fenced code block, with every box line and table row that part defines ([SKILL.md Critical Rule 11](../../../SKILL.md#critical-rules)).

## Observe view

Rendered for case 0 (modes on, pack active, `Mode == "audit"`). It is the admin portal's Compliance Standards page for a standard in Observe: four coverage counts, then one policy card listing what Observe watches, requirement by requirement. Observe watches the standard's runtime checker rules, so the view is built from `catalog-checker.json` (the checker view of the catalog, read in [impl.md § Command](./impl.md#command): the rules and each requirement's `Source`) and coverage (what existing policies already enforce). `catalog.json` has neither.

**Which requirements Observe covers** — `catalog-checker.json` `Data.Clauses[]` with `Source` `"CHECKER"` or `"BOTH"`, in catalog order (call them the Observe requirements). `"AOPS"` requirements take effect only on Enforce.

**A requirement's settings**, in this order:
1. Each `EditorialPolicies[].Controls[]` entry whose `ControlId` equals the `ControlId` of one of the clause's own `Rules[]` — shown by its `DisplayName`. A rule that names a `ControlId` is that setting: show it once, as the setting, never again as a rule.
2. Each `Rules[]` entry with no `ControlId` — shown by its `Name`.

**A setting's status** — **Enforced** when an existing policy already sets it, else **Observed**:
- Enforced: the coverage clause with the same `ClauseId` has a `Controls[]` entry for the same `ProductIdentifier` and setting (match on `ControlId` when both carry one, else `ControlDisplayName` = the setting's `DisplayName`) with a non-empty `EnforcedBy[]`; or any coverage `Clauses[].Conflicts[]` entry matches the same product and setting the same way.
- A rule from step 2 is always Observed: no policy can enforce a checker rule.

**Counts** — `T` = `catalog-checker.json` `CheckerSummary.ClauseCount` (every requirement UiPath settings or checker rules cover, the same `T` as the [Enable view](./enable-view.md#enable-view); Outside platform scope is not counted). `O` = the number of Observe requirements. `P` (**Partly observable**) = Observe requirements with at least one Enforced setting. `F` (**Fully observed**) = `O − P`. `N` (**Not covered**) = `max(0, T − O)`. **Requirements coverage** = `round(F / T × 100)`%, `0%` when `T == 0`. Worked example: 23 requirements, 9 of them Observe, none with an Enforced setting → `F` 9, `P` 0, `N` 14, `39%`.

**Fallback (older catalog):** when `catalog-checker.json` has no `CheckerSummary` or no `Data.Clauses[]` entry carries `Source` (a server or bundle without checker data returns the default view), or no requirement has a setting from the steps above, Observe has nothing to show from the catalog. Skip this view and continue with case 2 / 3.

Print it as one fenced code block, filled in:

```
<PackLongName>   ● Observing
Monitoring enforcement coverage and policy health for this tenant.
<tenantName>  ·  <date>
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

COVERAGE
┌────────────────────────────────┬────────────────────────────────┐
│ Fully observed                 │ Partly observable              │
│ <F>                            │ <P>                            │
│ of <T> requirements            │ Some settings not observable   │
├────────────────────────────────┼────────────────────────────────┤
│ Not covered                    │ Requirements coverage          │
│ <N>                            │ <pct>%                         │
│ Take effect on Enforce         │ <F> of <T> fully covered       │
└────────────────────────────────┴────────────────────────────────┘

POLICIES
┌─────────────────────────────────────────────────────────────────┐
│ <PackName> policy                                               │
│ Covers  [<ClauseId>] [<ClauseId>] [<ClauseId>] …                │
├─────────────────────────────────────────────────────────────────┤
│ SETTINGS                                                        │
│ <ClauseId> <ClauseName>                                         │
│   <setting name>                                   ● Observed   │
│   <setting name>                                   ● Enforced   │
│ <ClauseId> <ClauseName>                                         │
│   <setting name>                                   ● Observed   │
│ … every listed requirement                                      │
└─────────────────────────────────────────────────────────────────┘
```

Rules:
- The card lists every Observe requirement that has at least one setting, in catalog order, each followed by all its settings; never merge or truncate. A requirement with no setting is left out of the card but still counted in `O`. `Covers` lists exactly the `ClauseId`s the card shows, in the same order, wrapping onto the next line inside the box when long.
- The title is `<PackName> policy` (e.g. `UiPath ISO 27001 policy`). The heading line is `PackLongName`, else `PackName`.
- Status words are only **Observed** and **Enforced**, right-aligned in one column. No Impact, no ✓/✗/⟳/⚙ markers, no recommendation column: the view shows what Observe watches, not gaps.
- The four counts must satisfy `F + P + N == T`; check before printing.
- After the block, continue with the next actions of case 3, asked as in [Next action](./posture-view.md#next-action): the [If you enforce](./apply-and-conflicts.md#if-you-apply--if-you-enforce) block, then the pick list with `Enforce <packName>` first, any drift or manual-setting offer that applies, then `Show details` and `Done for now` last.

## Enforced view

The admin portal's Compliance Standards page for a standard in Enforce: four coverage counts, the standard's policies grouped by state, then the checks recorded as evidence. [full-apply § Report](../full-apply/impl.md#report) prints it after an Enforce apply, and the posture check ([impl.md case 0](./impl.md#posture-plan-presentation)) prints it for a standard already in Enforce, from `catalog-checker.json` (the checker view of the catalog, which has the evidence rules `catalog.json` lacks) and the coverage read again in Verify.

**Requirements** — every `catalog-checker.json` `Data.Clauses[]` entry; `T` = its `CheckerSummary.ClauseCount`, else (older server, default view) the number of `Data.Clauses[]`. A requirement's settings are its `EditorialPolicies[].Controls[]`, each under its `ProductIdentifier`.

**A setting's status**, first match wins:
1. **Not applied** — its product is `unverifiable` in coverage `Data.DeploymentPolicies[]` (the standard's policy was deleted).
2. **Drifted** — a coverage `Clauses[].Conflicts[]` entry (any clause) has the same `ProductIdentifier` and setting (match on `ControlId` when both carry one, else `ControlDisplayName` = the setting's `DisplayName`).
3. **Needs configuration** — the coverage clause with the same `ClauseId` has a `Controls[]` entry for it (same match) whose `StatusAfterApply`, else `Status`, is `"manual"`.
4. **Enforced** — otherwise.

**Counts.** `F` and `D` count requirements, from their settings' statuses: **Drifted** (`D`) when any setting is Drifted; else **Fully enforced** (`F`) when none is Needs configuration or Not applied. A requirement with no product setting (checker rules only) counts as Fully enforced. **Needs manual setup** (`M`) counts **settings**, not requirements, as the admin portal does: the number of distinct settings (by `ProductIdentifier` + `ControlId`, else `ControlDisplayName`) whose status is Needs configuration, each counted once however many requirements list it and however many license-type policies its product has. A requirement with Needs configuration settings (and none Drifted) counts in neither `F` nor `D`, so `F + D` can be less than `T`; never check `F + D + M` against `T`. **Requirements coverage** = `round(F / T × 100)`%, `0%` when `T == 0`.

**Policies** — as in the portal, one card per deployed policy: each coverage `Data.DeploymentPolicies[].Policies[]` entry (one per license-type group), title its live `PolicyName` (with any suffix such as "(28)") then ` · <LicenseTypes[].DisplayName joined by ", ">` (`No License` when it has none). A product with no live policy (Unverifiable) gets one card titled with the `catalog-checker.json` `Data.DeploymentPolicies[]` `PolicyName` (join by `ProductIdentifier`) and no license type. Each card's settings, counts and group come from its product. Subtitle `<ProductDisplayName> policy`, plus `· <n> setting needs setup` / `· <n> settings need setup` when it has Needs configuration settings and `· <n> setting differs from the standard` / `· <n> settings differ from the standard` when it has Drifted ones. The card lists every requirement with a setting of that product, in catalog order, with `Covers` naming exactly those `ClauseId`s. Each card's group: **Unverifiable** when its product is `unverifiable`; else **Drifted** when it has a Drifted setting; else **Needs configuration** when it has one; else **Stable**. Print the groups in that order, each with its heading, and leave out an empty group.

**Evidence** — every `catalog-checker.json` `Rules[]` entry with no `ControlId`, across all requirements (none in the default view an older server returns). They are recorded in Observe and Enforce alike; nothing blocks on them.

**Fallback:** a coverage response without `Conflicts[]` (older server) has no Drifted settings; read every other status as above.

```
<PackLongName>   ● Enforced
Monitoring enforcement coverage and policy health for this tenant.
<tenantName>  ·  <date>
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

COVERAGE
┌──────────────────────────────────────┬──────────────────────────────────────┐
│ Fully enforced                       │ Drifted                              │
│ <F>                                  │ <D>                                  │
│ of <T> requirements                  │ Policy edited elsewhere              │
├──────────────────────────────────────┼──────────────────────────────────────┤
│ Needs manual setup                   │ Requirements coverage                │
│ <M>                                  │ <pct>%                               │
│ Settings awaiting setup              │ <F> of <T> fully covered             │
└──────────────────────────────────────┴──────────────────────────────────────┘

POLICIES

<group heading: ⟳ Drifted | ? Unverifiable | 🔧 Needs configuration | ✓ Stable>
┌─────────────────────────────────────────────────────────────────────────────┐
│ <PolicyName>[ · <license types>]                                            │
│ <ProductDisplayName> policy[ · <n> settings need setup][ · <n> settings     │
│ differ from the standard]                                                   │
│ Covers  [<ClauseId>] [<ClauseId>] …                                         │
├─────────────────────────────────────────────────────────────────────────────┤
│ SETTINGS                                                                    │
│ <ClauseId> <ClauseName>                                                     │
│   <setting DisplayName>                              ● Enforced             │
│   <setting DisplayName>                              ● Needs configuration  │
│     <ConfigLocation>                                                        │
│   <setting DisplayName>                              ● Not applied          │
│ … every requirement of this policy                                          │
├─────────────────────────────────────────────────────────────────────────────┤
│ DRIFTED FROM THE STANDARD                    (only when it has Drifted ones)│
│   <ControlDisplayName>                                                      │
│     <Setting>: <Current> → <Recommended>                                    │
└─────────────────────────────────────────────────────────────────────────────┘
… one card per policy of the group, then the next group

ALSO RECORDED AS EVIDENCE
<n> checks are recorded as evidence, not as policies. Recorded in both Observe and Enforce. Nothing is blocked.
  <ClauseId>  <rule Name>
  … every evidence check
```

Rules:
- When this view is asked for, print every card in full: the portal collapses cards, a terminal can't. A card with one setting says `SETTING`.
- Drifted settings are not setting rows: they go in the card's DRIFTED FROM THE STANDARD panel, with their conflict's `Lines[]` per the [line rules](./impl.md#line-rules). After the block, offer `'Correct the changed <packName> settings'` (case 3a′).
- A Needs configuration row carries its `ConfigLocation` from `catalog-checker.json` on the next line. After the block, offer `'Configure the manual <packName> settings'` for them; an Unverifiable card gets the disable-and-apply-again offer (case 3a).
- Status words are only **Enforced**, **Needs configuration** and **Not applied** on rows. No Impact column and no ✗/⟳/⚙ markers inside the cards.
- The offers above are asked after the block as one pick list, as in [Next action](./posture-view.md#next-action), with `Show details` and `Done for now` last.
- Leave out ALSO RECORDED AS EVIDENCE when there are no evidence checks; write `1 check is recorded as evidence, not as a policy.` for one.
