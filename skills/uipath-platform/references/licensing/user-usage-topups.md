# User Usage & Top-ups

Read user license consumption and grant, track, or request consumable top-ups through `uip platform users`.

> For full option details, run `uip platform users usage --help` or `uip platform users top-ups --help`.

---

## When to Use

- Find organization users' allowance or top-up-wallet consumption: `users usage list`.
- Show one user's consumption: `users usage get`.
- Grant/check an admin top-up: `users top-ups create`, `users top-ups get`.
- Request a self-service top-up: `users top-ups request`.

## Prerequisites

<!--skill-flavor:host-availability-extra:start-->

<!--skill-flavor:host-availability-extra:end-->

1. Run `uip login status`; if unauthenticated, ask the user to run `uip login` (interactive browser flow).
2. `usage list`, `usage get <user>`, `top-ups create`, and `top-ups get` are admin-scoped (View/Manage on licensing data). Argumentless `usage get` and `top-ups request` work for any logged-in user and use that user.
3. For `usage get <user>` and `top-ups create <user>`, directory name or email-prefix resolution must match exactly one user.
4. `top-ups create` requires an active organization `PLTU` or `AGU` pool and recipient entitlement `Platform.EligibleForTopUp`; the grant job enforces eligibility and the CLI does not precheck it.
5. `top-ups request` is server-gated by `EnableUserTopUp`; when disabled, it fails with not-found.

## Commands

| Command | Purpose |
|---|---|
| `uip platform users usage list` | Paginated organization table: monthly and top-up-wallet percent consumed per user |
| `uip platform users usage get <user>` | Admin view of one user's consumables, service breakdown, and top-up wallet |
| `uip platform users usage get` | Same view for the logged-in user |
| `uip platform users top-ups create <user> [--wait] [--count <n>]` | Grants a top-up; source pool is automatic |
| `uip platform users top-ups get <job-id>` | Gets grant-job status |
| `uip platform users top-ups request` | Requests a self top-up; governance decides notification versus immediate grant |

## Consumption Model

Consumption is **percent-of-pool consumed**, never price or absolute count. `monthlyPercentConsumed` is the monthly allowance pool; `topUpWalletPercentConsumed` (table) and `topUpWallet.monthlyPercentConsumed` (detail) are the top-up wallet. `null` means **N/A** (no allowance); `0` means unused.

### Service names in the per-service breakdown

Each `services[]` item has raw `service` and English `serviceName`; unknown services use their raw value as `serviceName`.

| `service` | `serviceName` | Roughly covers |
|---|---|---|
| `Delegate` | Delegate | Delegate task execution |
| `AgentDevelopment` | Agent Development | Agent Playground runs, agent evals, coded-agent playground |
| `ConversationalAgents` | Conversational Agents | Conversational agent execution and playground |
| `AutopilotForEveryone` | Autopilot for Everyone | Autopilot semantic copy-paste and natural-language prompt/response actions |
| `Autopilot` | Autopilot | Autopilot execution |
| `Screenplay` | ScreenPlay Development | Agent design in ScreenPlay / UI automation |

"Roughly covers" is a reading hint, not a stable contract; do not build logic on it.

## Step 1: The Organization's User-Usage Table

Run:

```bash
uip platform users usage list --output json
uip platform users usage list --limit 50 --offset 50 --sort-by email --sort-order asc --license-codes RPADEVPRONU ATTUNU --output json
```

The response is `Result: "Success"`, `Code: "UserUsageList"`, and `Data` rows containing `userId`, `email`, `displayName`, `licenses`, `strongestLicense`, `monthlyPercentConsumed`, `topUpWalletPercentConsumed`, `topups`, and `status`; `Pagination` contains `Returned`, `Limit`, `Offset`, and `HasMore`.

`status` is `MonthlyLimit` (monthly allowance), `TopUp` (top-up wallet), or `PaidUnits` (paid organization units); `topups` is the current-period grant count; `strongestLicense` decides allowance when several are held. `--limit`/`--offset` paginate; `--sort-by <field>` sorts any row field such as `email` or `displayName`; `--sort-order asc|desc` is case-insensitive here (unlike `groups rules`, which requires `Asc`/`Desc`); `--license-codes <codes...>` is space-separated.

## Step 2: One User's Consumption

Run:

```bash
uip platform users usage get --output json
uip platform users usage get "jane.doe@example.com" --output json
```

The response is `Result: "Success"`, `Code: "UserUsage"`, and `Data` containing `userId` and `consumables`. Each consumable may contain `entitlement` (e.g. `"AgenticPool"`), `monthlyPercentConsumed`, `resetsOn`, `services`, and `topUpWallet`; service entries contain `service`, `serviceName`, and `percentOfPool`. `topUpWallet` contains `monthlyPercentConsumed`, `topups`, `firstGrantedOn`, `services`, and `topupCountPerMonth`; the latter contains `month` and `topupCount`. `topUpWallet` is present only when the user received a top-up in the period.

## Step 3: Grant a Top-up (Admin)

Run one of:

```bash
uip platform users top-ups create "jane.doe@example.com" --output json
uip platform users top-ups create "jane.doe@example.com" --wait --output json
uip platform users top-ups create "jane.doe@example.com" --count 5 --output json
```

The default is 1 unit. The CLI resolves the pool automatically from active organization consumables: `PLTU` first, otherwise `AGU`; there is no `--pool` or amount flag. `--count` accepts 1-100 units per call. The amount per unit is server-derived from pool and operation.

The job always starts with HTTP 202, then enforces `Platform.EligibleForTopUp`; use `--wait` to observe rejection. Without waiting, the response is `Result: "Success"`, `Code: "TopUpStarted"`, with `Data.jobId`, `status: "started"`, `pool`, and `poolPercentConsumed`. `poolPercentConsumed` is the chosen pool's existing consumption; it may exceed 100 — a pool over its allocation is still a valid source, since a top-up exists to let a user go past quota — and is `null` for an unlimited pool. With `--wait`, the CLI polls the job until it leaves `started` (2 s interval, 2 min budget); success returns `Code: TopUpCompleted` and `granted: true`, while rejection exits 1 with its reason in `Instructions`.

## Step 4: Check a Grant Job

Run:

```bash
uip platform users top-ups get <JOB_ID> --output json
```

The response is `Result: "Success"`, `Code: "TopUpStatus"`, and `Data` with `jobId`, `status`, `granted`, and `rejectionReason`. `status` is `started`, `completed`, or `failed`; `granted` is true only when the service granted the top-up.

## Step 5: Request a Top-up for Yourself (Self-Service)

`request` takes no user argument and concerns **the logged-in user**. Run:

```bash
uip platform users top-ups request --output json
```

The License Resource Manager applies governance policy:

| Outcome | HTTP | CLI result |
|---|---:|---|
| `NotificationSent` | 200 | Exit 0, `Code: TopUpRequested`, `Data: { userId, outcome, message }`; admins notified, nothing granted, no job |
| `AutoGranted` | 200 | Exit 0, `Code: TopUpAutoGranted`, `Data: { userId, outcome, message, jobId }`; poll `jobId` with Step 4 |
| `NotEligible` | 422 | Exit 1, `Message: "Top-up request was not sent (NotEligible)."`, server reason in `Instructions` |
| `NoActiveDistribution` | 422 | Same refusal; no active `PLTU`/`AGU` distribution |
| `AlreadyGranted` | 422 | Same refusal; existing top-up is not used up |
| `AllowanceAvailable` | 422 | Same refusal; monthly allowance is not used up |

Refusals have `ErrorCode: invalid_argument`, `Retry: RetryWillNotFix`, and the outcome in `Context.errorCode`. **Do not retry in a loop**; usage or entitlement changes are required. When out of units and refused, use an admin grant (Step 3), not another request.

## Error Conditions

| Error | Cause | Resolution |
|---|---|---|
| `No directory user found matching '<input>'.` | No matching name/email prefix | Use a more specific or correct prefix |
| `Multiple directory users matched '<input>'.` | Prefix matches multiple users | Use a more specific prefix or full email |
| `The organization has no active top-up source pool.` | No active `PLTU` or `AGU` | Nothing to grant; check `uip platform tenants licenses get` / organization licenses |
| `Invalid --count '<value>'.` | Outside 1-100 or not an integer | Rejected before lookup/grant; pass an integer in 1-100 |
| `Top-up <jobId> was not granted.` | Job ended without grant, e.g. ineligible recipient | Read `Instructions` or terminal status |
| `Top-up <jobId> did not finish (<outcome>).` | `--wait` exceeded 2 min | Run `uip platform users top-ups get <job-id>` |
| `Top-up request was not sent (<outcome>).` | Self-service request refused (422) | Use the outcome table; an admin can run `top-ups create` |
| `Error requesting a top-up.` | Other failure: gate off → not-found, network, or 5xx | Read `Instructions`; rerun `uip login` for auth errors |
| `Error connecting to the License Resource Manager.` | Expired auth or network | Rerun `uip login` |
| `Not logged in.` | Own `usage get` or `top-ups request` without session | Run `uip login` first |

## Gotchas

- All consumption values are percent-of-pool; `null` is N/A and `0` unused. Do not sum percentages across users.
- `create` mutates real token balances; confirm the recipient before production use.
- `request` is not `create`: it normally notifies, auto-grants only under policy, and a refusal signals use of `create`.
- Own-user commands follow the token: argumentless `usage get` and `top-ups request` use the token subject; `--organization` changes organization, not user.
- `users usage list` accepts case-insensitive `asc`/`desc`; `groups rules` requires exact `Asc`/`Desc`.
- Before UiPath/cli#4911, refusals showed generic `Error requesting a top-up.` with raw HTTP 422 and `AutoGranted` appeared as failure; update the CLI if encountered.

## Related

- [Licensing hub](licensing.md) — concepts, product code table, REST fallback
- [User & Group Licenses](user-licenses-allocations.md) — bundles that give a user an allowance
- [Consumables Report](consumables-report.md) — organization-level consumption reporting
- [Full CLI command reference](../uip-commands.md)
