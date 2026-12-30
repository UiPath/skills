# Automation Hub via the `uip ah` CLI — Command Catalog

> **Preflight (run once per session):** `uip ah --help`. If it errors with `unknown command 'ah'`, the installed CLI predates the Automation Hub surface — tell the user to update `uip` (or follow the raw-API flows in [`api-endpoints.md`](api-endpoints.md) instead). Never mix the two paths in one run.

The CLI wraps the same Open API endpoints as [`api-endpoints.md`](api-endpoints.md) — every domain fact there (required fields, wrapping rules, document-type ids, tenant-required questions) still applies. What the CLI adds: auth is handled for you, every response is one uniform JSON envelope, and windowing/projection quirks are absorbed.

## Auth — nothing to do

`uip` resolves credentials itself, in this order:
1. **Delegate runtime env-auth**: the Delegate injects `UIPATH_CLI_AUTH_TOKEN` + org/tenant vars; `uip` consumes them natively. No setup.
2. **`uip login` session** (check it with `uip login status --output json`).

If a command fails with an authentication error, tell the user to run `uip login` — never ask for or handle a raw token yourself.

## Automation Hub not available on this tenant

The CLI already classifies this for you — read its `Instructions` field:

- `Instructions` mentioning **"not provisioned on this tenant"** → AH is not enabled. Report: *"Please contact your administrator to enable Automation Hub on this tenant."*
- `Instructions` mentioning **"no tenant record of its own yet"** → reachable but not onboarded. Report: *"Automation Hub is reachable for this tenant but has not finished setup. Open Automation Hub in the browser once to complete it, then retry."*

Either way **stop** — don't retry and don't try another tenant unless asked, and quote the message verbatim rather than paraphrasing it.

> This section is the **canonical wording for the CLI path**; the CLI flows reference it instead of restating it, so each message exists in exactly one place per transport (raw-API twin: [`api-endpoints.md`](api-endpoints.md) → **Automation Hub not available on this tenant**, which also carries the raw signals behind each case). The two homes exist because the CLI files stay self-contained for the day the raw-API fallback retires — keep them in sync if the wording ever changes.

## Output envelope (every command)

Always pass `--output json`. Success:

```json
{ "Result": "Success", "Code": "Ah<Group><Verb>", "Data": … }
```

Failure: `Result` is `Failure`/`ValidationError` with a `Message` and usually an `Instructions` hint — surface both to the user. Exit codes: `0` success, `1` failure, `3` validation.

> ⚠️ **`--output-filter` requires an explicit `--limit`.** List commands default to `--limit 20`, and the CLI rejects an output filter on an implicit page (validation error, exit `3`) because it would silently filter only the first 20 records. Whenever you pass `--output-filter`, also pass a `--limit` sized to cover the full result set (the option's `--help` text states the command's maximum).

## Commands used by the flows

| Command | Purpose | Data shape notes |
|---|---|---|
| `uip ah auth-info get` | connectivity + who/where am I; the signed-in identity is the **default owner/submitter** and the authority for it | `Data.Tenant.Url`, `Data.User.Email`, `IsActive`, `Roles` |
| `uip ah idea-flows list` | flows → ids, types, phase/status pairs | entries carry `Id`, `Name`, `Type` (e.g. `business-process`; absent from older servers **and** from a `uip` older than `change-idea-flow` — publish then falls back to `Name`, and change-idea-flow is unavailable). Defaults to 20 entries: pass `--limit 1000` (also required by `--output-filter`) and `Phases`. **Select flows by `Type`** (see `api-endpoints.md` → **Idea flow types**). `Phases` map keys are PascalCased (`Documentation`) — take `--phase`/`--status` from each status entry's `PhaseVariable`/`StatusVariable`, never from the keys |
| `uip ah automations schema get --idea-flow-id <id> --destination <file>` | write the flow's schema + `user_inputs` template to a file | same document as the raw `/idea-schema` |
| `uip ah categories get` | category tree | `Data.Levels` + `Data.Categories` (nested `Subcategories`; skip `CategoryIsActive: 0` (archived), skip `CategoryIsOther: 1` unless nothing fits, and skip branches whose `CategoryScope` excludes the flow). No `--limit` needed for `--output-filter`; see `publish-process-cli-guide.md` → **Categories in one call** for the compact projection |
| `uip ah users list` | list tenant users | entries carry `Email`, `IsActive`, `InviteStatus`; paged (default 20); filters: `--search`, `--invite-status`, `--limit` |
| `uip ah users list --search <email> --invite-status all` | optional owner lookup | both flags needed; a miss is **no signal** — never block on it |
| `uip ah applications update --file f.json` | create **or** update an application | `application_id: null` inserts; needs `MANAGE_APP_INVENTORY` (403 otherwise). **Publish flow: prefer `new_applications` in the answer** — see `publish-process-cli-guide.md` → Applications |
| `uip ah applications list` | app inventory (answers for application questions) | entries carry `Id`, `Name`, `Version` |
| `uip ah automations create --from-schema --idea-flow-id <id> --file <answers.json>` | **create the process** | `Data.Id` is the new process id |
| `uip ah documents create <automation-id> --title <t> --description <d> --document-type-id <n> --file <path>` | **upload a document's bytes** | `Data.Id` (document id) + `Data.FileId`; use `--embed-link <url>` *instead of* `--file` for link-only docs (exactly one of the two) |
| `uip ah documents list <automation-id>` | verify attachments | entries carry `Id`, `Title`, `FileId` (file-backed) or `EmbedLink` (link-backed) |
| `uip ah documents download <file-id> --destination <path>` | **download a document's bytes** | takes the `FileId` from `documents list`, **not** the document `Id` |
| `uip ah automations update <id> --file <answers.json>` | edit assessment answers post-create (e.g. set the Studio Web link) | same `user_inputs` document shape as create |
| `uip ah automations change-idea-flow <automation> (--idea-flow-id <id> \| --idea-flow <type\|name>) --phase <PHASE_VARIABLE> --status <STATUS_VARIABLE>` | **move an automation to another idea flow** (e.g. idea → Business Process) | `<automation>` is a name or id. `Data`: `AutomationId`, `AutomationName` (when named), `IdeaFlowId`, `IdeaFlow`, `IdeaFlowType`, `Phase`, `Status`. Only exit 3 is retried, corrected from `Data.Candidates` (automations or flows) / `Data.ValidPairs`; exit 1 `not_supported` → server can't yet; any other failure, incl. exit 4 timeout and 403 (exit 1, `(403 Forbidden)` in `Message`) → `automations get` and report, never retry — flow: `change-idea-flow-cli-guide.md` |
| `uip ah automations list --search '<text>' --limit 20` | name → process id | projected records with `Id`, `Name`, `Phase` |
| `uip ah automations get <id> [--all-fields]` | one process record | default projection has `Id`/`Name`/`Phase`/`PhaseStatus` (display names)/`PhaseKey`/`PhaseStatusKey` (the variables, the latter as `<PHASE>_<STATUS>`)/`SubmissionType` (the flow type it is in)/`Tags`; `--all-fields` for the raw record (needed for `process_slug`) |
| `uip ah components list --automation-id <id>` | linked components (optional, get flow) | same record shape as the tenant-wide catalogue |
| `uip ah pipelines list --limit 500` | automations by phase; not `automations list --search` | filter on `Phase` (display name); `null` or `-1` in score/benefit fields = not estimated, never sum it |
| `uip ah store-listings list` | what is published in the Automation Store | entries carry `Id`, `Name`, `ReviewCount`, `ReviewScore`, `DownloadCount` |
| `uip ah store-reviews list <automation-id>` | reviews of one store listing | entries carry `Score`, `Title`, `Description`, `UserId` |
| `uip ah audit-logs list --limit 1000` | Automation Hub's own audit log, one file per week | always pass `--limit`: at the default 20, `HasMore` is `false` even when more weeks exist; `--start-date` / `--end-date` as `YYYY-MM-DD` |
| `uip ah audit-logs download --uri '<name>' --destination '<path>'` | save one week of the audit log as CSV | `--uri` is the `Name` from `audit-logs list`; the file holds personal data: save to the current directory, never `/tmp`; summarize, don't paste rows |
| `uip ah business-cases get <automation-id>` | cost and benefit of one automation | `Data.Sections` (nested), `BaselineIsSet`; `null` = never filled in, not zero |
| `uip ah questionnaires list --assessment <high-level\|detailed\|citizen-development> --all-fields --limit 1000` | assessment questions | text is in `Questions[].QuestionText` |
| `uip ah comments list <automation-id>` | read the discussion on an automation (comments flow) | top-level comments newest first, each `{ Id, Text, AuthorEmail, CreatedEpoch, ReplyCount, Replies }`; `--limit`/`--offset` count top-level comments |
| `uip ah comments create <automation-id> --text <t> [--reply-to <comment-id>]` | **post a comment** or a reply (notifies followers) | `Data.Id`, `Data.ParentId`; plain text ≤ 2000 chars; `--reply-to` must be a top-level comment |
| `uip ah comments update <comment-id> --automation <automation-id> --text <t>` | **edit (replace the text of)** a comment or reply the caller posted | the updated comment; author only (403 otherwise); safe to repeat |
| `uip ah comments delete <comment-id> --automation <automation-id> --yes` | **delete** a comment or reply the caller posted (irreversible) | `Data: { Id, AutomationId, Deleted: true }`; author only; a repeat answers 404 |

**Version note:** the `ah` surface first appears in `uip` **1.201.0** (as of 2026-08-21 no public release ships it — the latest release is 1.199.0; the Step-0 preflight routes older installs to the raw-API flows). `documents create --file` and `automations create --idea-flow-id` additionally come from CLI PR #3720 — if either flag is rejected as unknown, the installed `uip` has the `ah` surface but predates those flags: tell the user to upgrade `uip` and **stop**. Never switch to the raw-API path mid-run — the transport was already selected at preflight. `automations change-idea-flow` needs a later `uip` and an AH server with RPANAV-19226 — if the subcommand is unknown, say the capability isn't available yet (see `change-idea-flow-cli-guide.md` → **Not available yet**). `uip ah comments` comes from CLI PR UiPath/cli#5349: if it is an unknown command, the installed `uip` predates it — tell the user to upgrade and **stop**. `comments update` / `comments delete` come later (RPANAV-19248); if only those are unknown, follow `comments-cli-guide.md` → **Not available yet**.
