# Tenant Library Search

Discover libraries already deployed to the tenant feed. Use whenever the user wants to "leverage", "reuse", "find", or "use existing" libraries — and as Step 5 of SDD generation for any scope containing an RPA project.

## Default search target: tenant feed, not local filesystem

**The tenant is the session's.** Results describe the tenant this session is signed in to; they stand for the customer's estate only under the condition [platform-availability-guide.md](platform-availability-guide.md) § Resolving the Delivery Model sets for the login. A customer's PDD on a developer tenant: record "tenant library search not run against the customer's tenant" as an `[SME REVIEW]` item instead of "no shared libraries".

The tenant feed is authoritative for org-published libraries. Do NOT search the local filesystem, project folder, NuGet.org, or `git grep` for "shared library" candidates — those surfaces do not represent what the org has deployed.

## CLI surface

One command, one global filter:

```bash
uip or libraries list --limit 1000 --output json
```

Returns `Data: [{ Key, Title, Version, Authors }]`. `Key` is `PackageId:Version` and is always populated. `Title` can be `null`.

| Flag | Purpose |
|------|---------|
| `--limit <N>` | Items per call (default 50, at most 1000). Use 1000 with `--output-filter`: the filter runs only over the rows this call fetched. |
| `--offset <N>` | Row offset. Use it while the envelope's `Pagination.HasMore` is `true`, raising it by the limit each call. With `--output-filter`, `Data` holds only the matches, so `Data.length` says nothing about more pages. |
| `--sort-by "<field> <asc\|desc>"` | Sort. Default `Id desc`. |
| `--output-filter "<JMESPath>"` | Client-side filter — the only way to OR multiple keywords in one call. |
| `-s, --search <term>` | Server-side contains match on name — single term only (CLI ≥1.196). |
| `-t, --tenant <name>` | Override default tenant. |

Flags drift across CLI versions (`--search` / `--feed-id` are absent on older CLIs). On `unknown option`, run `uip or libraries list --help` and use what the installed CLI supports — never guess. Multi-keyword OR always goes through `--output-filter`.

## JMESPath filter recipe

Filter on `Key` — always populated — and `Title` together: `Title` is often `null` or `""`, so a Title-only filter misses packages, and `contains(Title, 'X')` errors on `null` unless guarded:

```bash
# Single keyword
uip or libraries list --limit 1000 \
  --output-filter "[?contains(Key, 'Excel') || (Title != null && contains(Title, 'Excel'))]" \
  --output json

# Multi-keyword OR
uip or libraries list --limit 1000 \
  --output-filter "[?contains(Key, 'Common') || contains(Key, 'Shared') || (Title != null && (contains(Title, 'Common') || contains(Title, 'Shared')))]" \
  --output json
```

JMESPath has no lowercase function: for case-insensitive matching, run unfiltered and rank in-agent.

### Authors-field filter

For orgs that publish libraries with cryptic Titles but a stable `Authors` value, filter on `Authors` instead of `Title`:

```bash
uip or libraries list --limit 1000 \
  --output-filter '[?Authors != null && contains(Authors, `"<OrgName>"`)]' \
  --output json
```

Combine `Title` and `Authors` filters with `||` when the org uses both conventions inconsistently.

## Procedure

1. **Auth preflight (never blocks SDD output).** Run a benign call once: `uip or libraries list --limit 1 --output json`. If it errors or returns `Result == "Failure"` with an auth-related message: do NOT retry, and do NOT troubleshoot auth mid-generation. Then branch by mode:
   - **Autonomous mode** — skip tenant library discovery entirely: proceed with public NuGet only and record the reuse mandate as a forward note in §11 Reusable Components (equivalent to fallback option 1). Do not pause.
   - **Interactive mode** — surface the failure and switch to the manual fallback (below).
   - **`unknown command` / `unknown option`** — CLI version drift, not an auth failure. Discover the installed surface with `uip or --help`. If no library verb exists, fall back in order — never invent a verb, never extract a token for a direct call:
     1. `uip or packages list` against the libraries feed (`--feed-id`);
<!--skill-flavor:libraries-api-fallback:start-->
     2. the Orchestrator API through the CLI: `uip api "orchestrator_/odata/Libraries" --output json`;
<!--skill-flavor:libraries-api-fallback:end-->
     3. neither works → the auth-failure branch above.

   Also skip this step (autonomous: public NuGet only) when the user's prompt forbids running `uip` commands.
2. **Extract keywords** from the source (PDD Application Inventory, user prompt, project intent):
   - Org-prefix terms: `Common`, `Shared`, `Utils`, `Helpers`, `<Company>` if known
   - Capability terms: `Excel`, `SAP`, `ServiceNow`, `Salesforce`, `Email`, `PDF`, `SharePoint`, `Outlook`, `Citrix`, etc. — drawn from the in-scope applications
   - Domain terms: `Invoice`, `Vendor`, `Banking`, `Order` — drawn from the process name

   Up to 6 keywords → one OR-filtered call (step 3). More than 6 → **skip the OR-filter** and run unfiltered (`--limit 1000`, paginate via `--offset` while `Pagination.HasMore` is `true`); rank in-agent. Splitting a long keyword set across multiple OR-filtered calls is an anti-pattern (#7 below).
3. **Run one filtered call covering all keywords** with the OR pattern above. Single call, not one per keyword — but if `Pagination.HasMore` is `true`, repeat that same call with `--offset 1000`, `--offset 2000`, … until it is `false`, and merge the matches. Branch on the merged result: ≥1 candidate after ranking → step 5a. 0 candidates → step 5b. Do not loop back to step 2 with new keyword permutations.
4. **Rank candidates in-agent.**
   - Org-prefix match in `Title` or `Key` (starts with `Common`, `Shared`, `<Company>`) → rank highest
   - Capability/domain match in `Title` → rank next
   - Authors equal to the user's org → boost
   - De-duplicate by `Title` keeping the latest `Version`
5a. **If ≥1 candidate — present the top 4 candidates in one multi-select structured question** ([SKILL.md § Prompt Budget](../../SKILL.md#prompt-budget)). Each option label: `<PackageId> <Version> — <Title>`. No selection means skip — say so in the question text.
5b. **If 0 candidates — present a single-select structured question** (autonomous mode takes option 1 without asking). Do not run more filtered calls with new keywords:

   > No org-published libraries matched the search. How would you like to proceed?
   >
   > 1. **Proceed without shared libraries** *(recommended)* — §11 Packages will list only public NuGet dependencies; the reuse mandate becomes a forward note in §11 Reusable Components
   > 2. **Search a specific name or prefix** — re-run with the team's actual library naming convention
   > 3. **Provide names manually** — name libraries to include even if not yet deployed; each gets an `[SME REVIEW]` item to verify the deployment
   > 4. **Pause and re-authenticate to a different tenant** — if libraries live elsewhere

6. **Record the user's selection.** Write each selected library into every sub-project's §11 Packages table and into §11 Reusable Components (reused rows). Implementation skills handle the install step downstream.

## Manual fallback (auth preflight failed)

If `uip` is unauthenticated, ask:

> Tenant library search is unavailable (not authenticated to a UiPath tenant). Provide shared libraries manually?
>
> 1. **Skip — no shared libraries** *(recommended)*
> 2. **Yes — `CommonLibrary`** (the conventional default)
> 3. **Yes — other** (you name them)
> 4. **Authenticate first** — run `uip login`, then re-invoke the skill

## Anti-patterns

1. **Searching the local filesystem first.** Tenant is authoritative; local matches do not indicate org adoption.
<!--skill-flavor:fallback-chain-anti-pattern:start-->
2. **Inventing a verb or flag after a CLI rejection.** The surface drifts across versions (`--search` / `--feed-id` exist only on newer CLIs; older CLIs may lack `or libraries` entirely). On `unknown command` / `unknown option`, discover with `--help` and use the preflight's fallback chain (packages feed / `uip api`) — never guess.
<!--skill-flavor:fallback-chain-anti-pattern:end-->
3. **Using `--search` for multi-keyword scans.** `--search` takes one term; one call per keyword violates anti-pattern 7. Multi-keyword OR goes through `--output-filter`.
4. **Calling `contains(Title, ...)` without `Title != null` guard.** Tenants commonly hold packages with null Title — the call fails fast with `Invalid type: contains() expected ... received type null`.
5. **Listing all libraries with no `--limit` bump, or paginating past the end.** Default 50 truncates large tenants and silently misses candidates. Use `--limit 1000` for a filtered scan; paginate via `--offset` while `Pagination.HasMore` is `true` (with `--output-filter`, `Data.length` counts matches, not rows fetched). Once `HasMore` is `false`, you have seen the entire feed — stop searching, do not run more filtered queries hoping for hidden matches.
6. **Auto-selecting a candidate in interactive mode.** Library selection drives §11 Packages and project compilability — confirm via a structured question; autonomous mode records the pick in Decisions Made.
7. **One CLI call per keyword, or running more keyword permutations after a zero-result filtered call.** Combine keywords into one OR-filtered call. On zero results, escalate to step 5b — do not loop back with new keyword sets hoping for hidden matches.
8. **Repeating the search per sub-project in a Solution.** Run once per SDD generation; reuse the result across all sub-projects.
