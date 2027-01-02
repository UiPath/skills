# UiPath Data Fabric (`uip df`)

Data Fabric stores typed entities, records, and FILE attachments. Run operations as `uip df <subject> <verb> --output json`. Read Critical Rules, then load only the needed topic reference. For Data Fabric nodes in a `.flow`, use `uipath-maestro-flow`; use this reference for CLI operations.

<!--skill-flavor:df-one-flag:start-->
**One flag picks the target.** Without `--local`, `uip df entities …` operates on live Data Fabric entities, at tenant level or in a folder; with `--local`, verbs author an entity into a solution on disk, becoming real only at deployment and requiring no login or tenant. Solution-entity `get` / `update` / `delete` use the entity **name**, not an id. This document covers the Data Fabric path unless stated otherwise; see [`solution-entities.md`](solution-entities.md).
<!--skill-flavor:df-one-flag:end-->

<!--skill-flavor:df-local-default:start-->
**Data Fabric is the default; use `--local` only on an explicit ask** that the entity live in, or ship with, a solution (a solution entity lives in the solution's files and ships with it). An open `.uipx` or a flow needing data is insufficient on its own; ask which path is wanted when ambiguous.
<!--skill-flavor:df-local-default:end-->

## Not Supported

Do not change field types, write federated records, or work around rejected names. FILE values require `files upload`; record writes silently ignore them. (**Creating** a federated entity from a connector or another entity **is** supported → [`federated-entity-creation.md`](federated-entity-creation.md); only record *writes* are unsupported.) Use the rules and topic references for alternatives.

**Immediate refusal:** for categorical unsupported requests (federated *write*, type-change, reserved-keyword name, cross-scope binding, etc.) **and** the user's prompt already establishes the fact that makes it unsupported (e.g. *"write to that list we pull from Salesforce"* → federated write; *"Amount is currently stored as text, change it to a decimal"* → type-change), refuse immediately, cite the rule, and offer the supported alternative. Do not re-verify with `entities list`, `entities get`, or other discovery — the user has already told you what you need to know. Creating an entity from a connector is supported → [`federated-entity-creation.md`](federated-entity-creation.md).

## Critical Rules

> ### ⛔ Destructive Operations — STOP and Confirm
>
> Never invoke a listed operation without explicit approval in the current turn. Approval is *yes / approved / proceed / delete / confirm* in response to a previewed plan; implied consent, prior-turn approval, or "clean up" is not approval.
>
> | Operation | CLI shape | Detail |
> |---|---|---|
> | Delete entity | `entities delete <id> --yes --reason "<why>"` | Rule 10 — list dependents first; never cascade silently |
> | Delete field | `entities update <id> --body '{"removeFields":[…]}' --yes --reason "<why>"` | Rule 11 — for `CHOICE_SET_*` / `RELATIONSHIP`, ask whether to delete the reference target |
> | Delete record(s) | `records delete <entity-id> <id1> <id2> --yes --reason "<why>"` | Per-record `--yes --reason` required |
> | Delete file attachment | `files delete <entity-id> <record-id> <field-name> --yes --reason "<why>"` | Irreversible |
> | Delete choice set | `choice-sets delete <id> --yes --reason "<why>"` | Verify no entity binds this shared resource |
> | Delete choice-set value | `choice-set-values delete <id> --yes --reason "<why>"` | Shifts later NumberIds; see [`choice-sets.md`](choice-sets.md) |
> | Create / schema-alter | `entities create`, `entities update` with `addFields`/`updateFields`/`removeFields`, `choice-sets create`, `choice-set-values create` | Rule 14 — preview schema and wait for approval |
>
> **Mandatory sequence for every row above:**
> 1. **Resolve folder scope first** (Rule 19). Never guess; never default to personal workspace.
> 2. Surface the exact target (entity name + ID, field name, record IDs) and what will be lost.
> 3. For deletes — list dependents (Rule 10/11).
> 4. Wait for the user's explicit *yes / proceed / delete*. Silence ≠ approval. *"Do not ask"* / *"no confirmation needed"* ≠ approval either (Rule 0).
> 5. Then run the CLI with `--folder-key <key>` (if folder-scoped) and `--yes --reason "<user-supplied reason>"`.
>
> For `CHOICE_SET_*` / `RELATIONSHIP` field deletion, raise the Rule 11 dropdown: `Delete only the field` / `Also delete the referenced choice set / target entity` / `Stop`. Give each downstream delete its own confirmation cycle.

0. **Ask liberally — never assume at decision points.** When the request leaves any choice unresolved — scope, which folder, which entity, which field, whether to cascade, which of several name-matches — stop and raise an `AskUserQuestion` dropdown. Bias: *ask, then act*, not *act, then explain*. Render every multi-option pick as a dropdown, not a markdown list.

    **Destructive ops are non-bypassable.** For any row in the Destructive Operations block you MUST raise the AskUserQuestion confirmation **even if the user said "do not ask" / "no confirmation needed" / "proceed without confirmation"**. The Rule 19 bypass clauses apply only to *scope resolution*. Silence or "do not ask" alone does not clear the gate.

    **Pre-approval that satisfies the gate.** Do not re-ask when the user explicitly confirms a specific operation and resource, for example *"I approve creating CE_X and adding fields A, B, C"*, *"yes, delete X"*, or equivalent `--yes` authorization. A general request or *"do not ask"* is not confirmation. Preview → apply per Rule 14 still holds.

    **Never self-resolve a scope question.** Phrases like *"Assumption I will proceed with:"*, *"defaulting to tenant"*, *"I'll assume …"* mean you're violating this rule. Halt the mutation, list the open question, STOP. *"No reachable user"* / *"single-turn"* / *"offline test"* is NOT permission to default.

<!--skill-flavor:df-tool-install:start-->
1. **The tool installs itself.** `uip df` installs `@uipath/data-fabric-tool` on first use. If it fails:
   - For `unknown command 'df'`, the CLI is older than 0.1.23, the first CLI that knows `df`, and has no `uip update`. Install a current CLI, then retry. If the nearest `.uipath/config.json` (this folder or a parent, else `~/.uipath/config.json`) has `versions.cli` (`<CLI_PIN>`), run `npm i -g @uipath/cli@<CLI_PIN>`, then `uip update --output json`, only when `<CLI_PIN>` is an exact `major.minor.patch[-prerelease]`; otherwise show the value and stop because a committed `npm:` alias, git URL, or path would install another package. Without `versions.cli`, use [CLI Bootstrap for Fresh Machines](../../SKILL.md#cli-bootstrap-for-fresh-machines).
   - For `automatic tool installation is disabled`, show the message and ask before running `uip tools install @uipath/data-fabric-tool --output json` (`UIPATH_CLI_DISABLE_AUTOINSTALL`). If `Message` mentions a pin, ask before running the `uip update` named by its `Instructions` instead; see [`cli-freeze-guide.md`](../cli-freeze-guide.md).
   - For a refusal mentioning a freeze, frozen config, or pin, follow [`cli-freeze-guide.md`](../cli-freeze-guide.md).
<!--skill-flavor:df-tool-install:end-->

2. **Verify login and tenant first.** Run `uip login status --output json`; switch with `uip login tenant set <tenant>` when needed. Full setup is in the parent `uipath-platform` skill.

3. **Always resolve entity ID first.** Run `entities list` before any operation; never assume an ID.

4. **Schema name rules — creating is stricter than reading.** A name being **created** — entity, field, choice set, or choice value — starts with a letter, holds letters and digits only, and is **3–64 characters**. **No underscore in a new name**, entity and choice-set names included. A name **already stored** keeps the older rule (underscores, up to 100), so an existing `Order_Items` still reads, packs, and deploys: never rename one to satisfy the create rule, never refuse to work with one. Reserved system field names, case-insensitive: `Id`, `CreatedBy`, `CreateTime`, `UpdatedBy`, `UpdateTime`, `RecordOwner`, `Version`. C#/VB keywords rejected case-insensitively for every kind except a choice **value**, whose check is case-sensitive (`new` refused, `New` taken); entity and field names also rejected against the 103 Apache Calcite SQL words, which **choice sets are exempt from** (`Order` is a legal choice-set name, illegal as an entity). Which word falls where is not guessable — look it up in [`entity-schema.md` → Name Validation](entity-schema.md#name-validation) rather than reasoning about it, and surface the server's actual error instead of pre-judging. **Choice-set value `Name` uses a different validator** — [`choice-sets.md` → Value Name validation](choice-sets.md#value-name-validation).

5. **`records update` requires `"Id"` in every element**, single or batch. Validation precedes row resolution; missing it fails with `Record must include 'Id'` even offline. See [`records-query.md` → Update Records](records-query.md#update-records).

5b. **`isUnique` is immutable after field creation.** `updateFields` returns `Result: Success` but silently no-ops the value. Change it only with `removeFields` then `addFields` with `isUnique: true` (**drops every existing value in the column**). Verify every `updateFields` by re-reading `entities get` and comparing. See [`entity-schema.md` → Not Supported](entity-schema.md#not-supported) and [Verify-after-update](entity-schema.md#verify-after-update--never-trust-the-success-response-alone).

6. **Never put a FILE-typed key in `records insert` / `records update` / `records import` payloads.** Paths, base64, UUIDs, and `null` are silently stripped and the CLI returns `Result: Success`. Insert without the FILE column, then run `files upload <entity-id> <record-id> <field-name> --file <path>` (also for replace); use `files delete` to clear and `files download` to retrieve. See [`file-attachments.md`](file-attachments.md).

7. **CSV headers must match `Fields[].DisplayName` case-sensitively**, not internal `Name`; discover them with `entities get`. See [`bulk-import.md`](bulk-import.md).

8. **Never create duplicate entities.** Run `entities list` and `choice-sets list` first (add `--folder-key <key>` for a folder) and reuse an existing entity. **`Name` and `displayName` are each unique within one folder, or within the tenant level, not across the tenant.** Case is ignored, and entities and choice sets count together. The same names can be used again in another folder or at tenant level. With `--local`, entity names are unique across the solution. If `displayName` is absent, derive a collision-resistant one from requested `Name`, not a generic label. On `409` / `RetryWillNotFix`, do not repeat the create or treat an environment ID from the error as a resource ID; surface the conflict and ask for another name or display name.

9. **Record writes are native-only.** Run `entities list --native-only` before any record write. Federated entities are read-only for records because data lives in the source, but creating and reading them (`records list` / `records query`) is supported → [`federated-entity-creation.md`](federated-entity-creation.md).

10. **Entity delete—dependent discovery.** The Destructive Operations gate applies. Scan inbound references with `entities list --output json` → `Fields[].ReferenceEntity.Id == <id>` and choice sets used by fields via `Fields[].ChoiceSetId`. Ask per dependent: delete, leave, or stop. See [`entity-schema.md` → Deleting an Entity](entity-schema.md#deleting-an-entity).

11. **Field delete:** `removeFields` uses `{"name":"…"}` (not `id`, unlike `updateFields`). For `CHOICE_SET_*` / `RELATIONSHIP`, raise the cascade dropdown before invoking (`Delete only the field` / `Also delete the referenced choice set / target entity` / `Stop`) and echo other bindings. Deleting a `FILE` field drops only the column; never offer to delete its platform-managed storage entity. See [`entity-schema.md` → Deleting a Field](entity-schema.md#deleting-a-field).

12. **Complex fields:** `CHOICE_SET_*` needs `choiceSetId`; `RELATIONSHIP` needs `referenceEntityId` + `referenceFieldId`; `FILE` needs neither because the server auto-wires. A link such as "each order has a Customer" is `RELATIONSHIP`, never `STRING` or `UUID`; its target must exist first. See [`entity-schema.md` → Supported Field Types](entity-schema.md#supported-field-types).

12b. **Never emit UI-broken types:** `INTEGER`, `BIG_INTEGER`, `FLOAT`, `DOUBLE`, `UUID`, `DATETIME` are API-accepted but render broken in the Data Fabric UI. Substitute per [`entity-schema.md` → UI-broken types](entity-schema.md#ui-broken-types--do-not-use). Rule 14 proposals must not name any of the six anywhere.

13. **Pick-or-create flow applies** to entities, choice sets, and relationship targets. If unnamed or ambiguous, run the list command, show matches in a dropdown, and ask *pick from these or create new?*; never auto-create or silently take the first match. Create only with explicit approval:
    - Primary entity: `entities list --native-only` plus `--folder-key` or `--include-folders` per scope → dropdown → pick or confirm create-new.
    - Choice set (CHOICE_SET_* field, choice-set-value writes): `choice-sets list` → dropdown.
    - Relationship target: `entities list --native-only` → dropdown; never fall back to `STRING`/`UUID`. `FILE` skips this flow because its storage entity is auto-wired (Rules 6/12).

    **Bounded discovery:** make one focused discovery pass per unresolved choice before asking or skipping; do not repeatedly re-list unchanged resources or search the filesystem for documentation. Never inspect installed CLI package source or create temporary probe entities; use this reference and `--help`. Pagination needed to complete that pass and post-mutation verification reads are allowed. For an optional resource requested "if available," inspect once; if no clear match exists, skip without creating probes. Do not run extra mutation experiments beyond the scenarios the user requested.

14. **Schema preview—compose, render, wait.** Before every `entities create` / `entities update` with `addFields`/`updateFields`/`removeFields` / `choice-sets create` / `choice-set-values create`: (1) compose the full proposal—entity name, `displayName`, `description`, and every field with UPPERCASE `type` plus `isRequired`, `isUnique`, `lengthLimit`, `maxValue`/`minValue`, `decimalPrecision`, `defaultValue`, `choiceSetId`, `referenceEntityId`/`referenceFieldId`; (2) render a table or formatted JSON block, not a raw CLI command; (3) apply revisions exactly—never silently add, drop, rename, or retype unapproved content.

    For `RELATIONSHIP`, `referenceFieldId` is a user-facing display choice: run `entities get <target-id>`, list display candidates, and raise a dropdown; never default silently to `Id`. This does not apply to FILE.

    **CSV / sample-data inference — confirm every inferred type.** Run Rule 13 probes first. Label every chosen type **inferred** and name plausible alternatives; parseable timestamps, decimals, `0`/`1`, and UUID-shaped text are not self-confirming. Dropdown-confirm before `entities create`; Rule 12b covers the whole proposal. Silence during CSV import is not approval.

15. **Choice/relationship values use lookup tokens, not labels.** Choice values use integer `NumberId` (single) or an array of `NumberId`s (multi), from `choice-sets list-values`; relationship values use the target record UUID `Id`. Filters and `groupBy` use the same tokens. `CHOICE_SET_MULTIPLE` filtering has special operator semantics: [`records-query.md` → Filtering on Choice-Set Fields](records-query.md#filtering-on-choice-set-fields).

16. **Answer with `records query`, not memory.** For counts, sums, filters, or lookups, issue a fresh `records query` and use its response; do not reuse cached values from prior turns or tools. Exception: the `Id` returned by the same `records insert` just run.

17. **`records query` filters:** see [`filter-platform-contract.md`](filter-platform-contract.md) for body shape, per-type support, and unsupported operators. Whitelist: `=` `!=` `>` `<` `>=` `<=` `contains` `not contains` `startswith` `endswith` `in` `not in`; `equals` / `==` / `like` are rejected. `value` is a JSON string except `null` for empty checks. Aggregate aliases return PascalCased: `alias: "total"` returns key `"Total"` on each row. Return all fields by default; omit `selectedFields` unless a subset is requested.

18. **Never hide or silently substitute after an error.** Surface the upstream message verbatim and state what failed. For a read-only request with one unambiguous correction (such as the server naming the required body property), apply and report it; otherwise ask. Ask before alternative mutations. For an intentional negative probe, run only the requested variant and stop after capturing its result. Independent requested operations may continue when not dependent on the failure; run multi-probe error checks as separate shell calls so every response remains. See topic-specific error shapes.

19. **Resolve folder scope up front; pass `--folder-key` on folder-scoped targets.** Every `uip df` command touching a row accepts `--folder-key <GUID>`; `entities list` and `choice-sets list` also accept `--include-folders`, mutually exclusive with `--folder-key`. See [Folder Scope](#folder-scope). It is required for folder-scoped writes and recommended on folder-scoped reads; lists default to **tenant-only**.

    **Mandatory scope-prompt flow.** If scope is not pinned, stop and use `AskUserQuestion`: (1) `Tenant level (no --folder-key)` or `Folder-scoped`; (2) for folder scope without an inline GUID, `Provide folder GUID` or `List accessible folders` (pre-fetch `uip or folders list --output json`, label dropdown choices `<Name> — <Path>`, narrow first if >4). Resolve this before Rule 13 discovery, cache the folder list within the turn, echo the selected scope in the next message, and persist it across follow-up turns unless switched.

    **Bypass clauses — skip the AskUserQuestion when ANY of these hold** (still announce the chosen scope in one line):
    - Prompt says *"do not ask"* / *"no confirmation needed"* / *"proceed without confirmation"* — proceed at **tenant level** unless folder context is mentioned inline. Scope only; destructive-op gates still fire (Rule 0).
    - Prompt names a folder inline or supplies a folder GUID / `folder_a_id`-style variable — proceed with that folder.
    - Prompt explicitly states tenant scope (*"tenant level"*, *"no folder"*, *"at the root"*).
    - Pure tenant-wide discovery read — default to `--include-folders` and announce.
    - Target is solution-local (`--local`), or the field's entity is. Folder scope does not exist on that path — `--folder-key` is **refused** with `--local` — so both answers are wrong. Author into the solution and announce that. See [`solution-entities.md`](solution-entities.md).

20. **`records import` supports Basic types only.** `CHOICE_SET_*`, `RELATIONSHIP`, `FILE`, and `AUTO_NUMBER` columns are ignored on import; optional columns become `null`, while `isRequired` columns without a `defaultValue` fail the whole row (`ErrorFileLink` per row). Sequence: (1) run `entities get` and list unsupported columns; (2) tell the user which are skipped and which rows fail for required unsupported columns without defaults; (3) offer `records insert --file <json>` plus `files upload` for FILE; (4) invoke only after explicit confirmation. See [`bulk-import.md` → Complex Field Types Not Supported](bulk-import.md#complex-field-types-not-supported).

21. **`MULTILINE_MAX`—preview reads, no filter/sort.** `records list` / `records query` return either content truncated to 10,000 characters with `...[Truncated]` or a tenant-dependent marker (`HasValue=true Length=N`); only `records get` returns the full value. Never echo a preview through `records update`: the server accepts it and destroys real content; omit the key. Filter/sort returns 400. `lengthLimit` is a UTF-16 byte budget, max 131072 ≈ 65,536 chars. See [`entity-schema.md` → MULTILINE_MAX](entity-schema.md#multiline_max-fields) and [`records-query.md` → MULTILINE_MAX](records-query.md#multiline_max-fields--preview-vs-full-content).

## Folder Scope

Entities and choice sets are tenant-level or folder-scoped; records and files inherit entity scope.

- `--folder-key <GUID>` scopes the call to that folder; pass the Orchestrator folder `Key` from `uip or folders list --output json`.
- `--include-folders` is valid only on `entities list` / `choice-sets list`, returns tenant plus every visible folder, and is mutually exclusive with `--folder-key`.

| Command(s) | `--folder-key` effect |
|---|---|
| `entities list`, `choice-sets list` | Filter mode: omit both → tenant only; `--folder-key <key>` → that folder only; `--include-folders` → tenant + all visible folders. |
| `entities create`, `choice-sets create` | **Scope-bound**—required for folder placement; omit → tenant. |
| `entities get / update / delete`, `records *`, `files *`, `choice-sets list-values / update / delete`, `choice-set-values *` | Required on folder-scoped targets. |

Cross-folder `RELATIONSHIP` / `CHOICE_SET_*` references must use the same scope class. A folder-scoped `RELATIONSHIP` requires `referenceFolderKey`, including same-folder bindings; choice sets resolve scope from `choiceSetId`; FILE is auto-wired and takes no reference fields. Full matrix: [`entity-schema.md` → Cross-folder references](entity-schema.md#cross-folder-references).

## Task Navigation

| Task | Where |
|---|---|
| Explore entities | `entities list` (`--folder-key`, `--include-folders`, or `--native-only` as needed) → `entities get <id>` |
| Choice sets—full CRUD | [`choice-sets.md`](choice-sets.md) |
| Create/update/delete entity; add/remove/update fields | [`entity-schema.md`](entity-schema.md) |
| Create/update a **federated** entity | [`federated-entity-creation.md`](federated-entity-creation.md) |
| Author an entity **into a solution** | [`solution-entities.md`](solution-entities.md) |
| Create an approved **entity set** from one `entities.json` | [`entities-from-schema-guide.md`](entities-from-schema-guide.md) |
| Read/filter/paginate/sort records | [`records-query.md`](records-query.md) + [`filter-platform-contract.md`](filter-platform-contract.md) |
| Insert/update/delete records | [`records-query.md`](records-query.md) |
| Aggregates/group-by | [`records-query.md` → Aggregates](records-query.md#aggregates-server-side) |
| Bulk CSV import | [`bulk-import.md`](bulk-import.md) |
| File attachments | [`file-attachments.md`](file-attachments.md) |

## Troubleshooting (cross-cutting only)

Use the relevant topic reference for topic-specific errors. Apply Rule 18 to anything not listed.

| Error | Cause | Fix |
|---|---|---|
<!--skill-flavor:df-cli-install-rows:start-->
| `unknown command 'df'` | CLI older than the tool | Install a current CLI (Rule 1) |
| A refusal that mentions a freeze, a frozen config or a pin | Config is frozen | Follow [`cli-freeze-guide.md`](../cli-freeze-guide.md) |
<!--skill-flavor:df-cli-install-rows:end-->
| `Not logged in` / `HTTP 401` | Auth expired or invalid token | Run `uip login`; ensure `DataServiceApiUserAccess` scope is present |
| `HTTP 403` | Permission denied | Ensure account has Data Fabric permissions |
<!--skill-flavor:df-outdated-tool-row:start-->
| `unknown option '--folder-key'` / `unknown option '--include-folders'` | Installed tool is outdated | Run `uip update --output json`, then retry. If refusal mentions a freeze, follow [`cli-freeze-guide.md`](../cli-freeze-guide.md). If still missing, tell the user the installed or pinned version lacks it |
<!--skill-flavor:df-outdated-tool-row:end-->
| `--folder-key and --include-folders are mutually exclusive` | Both passed on `entities list` / `choice-sets list` | Pick one |
| Entity / choice set created via `--folder-key <X>` absent from list | Lists default tenant-only | Re-run with `--folder-key <X>` or `--include-folders` |
| Federated record write fails | Federated entities are read-only; data lives in source | Write at source; `--native-only` filters writable entities. Creating a federated entity **is** supported → [`federated-entity-creation.md`](federated-entity-creation.md) |

## Packaging into a Solution

To ship a folder-scoped entity or choice set in a deployable solution, use [`uipath-solution`](/uipath:uipath-solution). After creating the resource here, import with `uip solution resources add --source remote`; **never hand-write `configuration.json` from `uip df entities get`**, because the SDK read shape breaks upgrade with per-field `EntityConflict`. The `uipath-solution` skill covers the full flow, `--source local` caveats, and drift recovery for Data Fabric kinds.

<!--skill-flavor:df-local-packaging:start-->
For a **solution entity**—only when the user explicitly asked it to be authored inside the solution—skip import and author with `uip df entities <verb> --local` per [`solution-entities.md`](solution-entities.md). It does not touch the tenant until solution deployment.
<!--skill-flavor:df-local-packaging:end-->
