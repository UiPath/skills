# Guardrail Recommendation and Validation

This reference covers two workflows:
- **Recommend**: The agent has no guardrails (or insufficient ones) → which guardrails should be added?
- **Validate**: The agent already has guardrails → are they correctly configured and appropriate?

Both workflows are driven by live CLI data — the catalog for recommendation reasoning and the guardrails list for parameter/scope constraints. Do not hardcode assumptions about which guardrail fits which agent type. The catalog's authored fields (`when_to_use`, `use_cases`, `security_risk_addressed`, `when_not_to_use`) drive recommendation decisions; the guardrails list's `Parameters`, `AllowedScopes`, and `GuardrailStages` drive correctness validation.

> **This file covers WHEN to add guardrails and WHY. For the exact JSON schema, discriminator fields, parameter types, and action shapes, always read [guardrails.md](guardrails.md) before writing any guardrail JSON.**

---

## Step 0 — Fetch Catalog and Available Validators (MANDATORY — do this before any analysis)

### Catalog (cacheable — 30-minute TTL)

The catalog is the same for all tenants (authored metadata, rarely changes). Cache it locally for 30 minutes to avoid redundant calls.

```bash
python3 -c "
import os, time
cache = '.guardrails-catalog-cache.json'
if os.path.exists(cache) and (time.time() - os.path.getmtime(cache)) < 1800:
    print('CACHE_HIT')
else:
    print('CACHE_MISS')
"
```

- **CACHE_HIT**: read `.guardrails-catalog-cache.json` directly.
- **CACHE_MISS**: fetch and save:
  ```bash
  uip agent guardrails catalog --output json > .guardrails-catalog-cache.json
  ```

Inspect the saved JSON. **Only stop for the specific, structured signal that the catalog endpoint itself is unavailable:** the output contains `"Code": "GuardrailCatalogUnavailable"`. In that exact case, surface the message to the user and **stop** — do not fall back to guessing. Note: the CLI writes all structured output (both success and error JSON) to stdout, so the redirect captures error responses correctly — do not add `2>&1`.

**A generic CLI parse error is a different signal — do not stop for it.** If the output is instead something like `"Message": "error: unknown command 'catalog'"` (a `ValidationError`/parse error, not `GuardrailCatalogUnavailable`), that means this CLI build predates the `catalog` subcommand — it is an older/local build, not a tenant-side unavailability. Do not halt the whole workflow on this. Fall back to `uip agent guardrails list` plus built-in reasoning about the request, note in the report that the catalog command wasn't available on this CLI build, and continue.

The cache file is `.guardrails-catalog-cache.json` in the current working directory. Add it to `.gitignore` if one exists.

> **Parsing the cached JSON:** entries are at `Data.Guardrails[]` — the CLI re-cases every key under `Data` to PascalCase, so the snake_case catalog fields named in this file appear re-cased in the output: `validator_id` → `ValidatorId`, `when_to_use` → `WhenToUse`, `when_not_to_use` → `WhenNotToUse`, `use_cases` → `UseCases`, `security_risk_addressed` → `SecurityRiskAddressed`, `security_category` → `SecurityCategory`, `status` → `Status`, `examples[].config` → `Examples[].Config` (with `ActionType`, `ValidatorParameters`). Values keep their authored form (`"adversarial_input"`, `"Available"`). Keys named `Data.guardrails` or `when_to_use` match nothing — if a parse returns empty, read the raw file (`head -40 .guardrails-catalog-cache.json`) instead of guessing key names.

### Guardrails List (NEVER cached — tenant-specific)

This returns only guardrails available to the current tenant (filtered by entitlements and feature flags). Run it fresh every time:

```bash
uip agent guardrails list --output json
```

Build a lookup of `{ validatorId: status }` from the `Data` array. You will use this in Steps 2 and 5 to filter recommendations.

> **`Validator` is not unique — key the lookup on `(Validator, IsByo)`, not `Validator` alone.** A tenant with a bring-your-own (BYOG) configuration for a validator sees two entries sharing the same `Validator` name — one built-in (`IsByo` absent/false), one BYO (`IsByo: true`, carrying `ByoValidatorName`/`ByoConfigurationId`/etc.). Collapsing them into a single `{ validatorId: status }` key silently picks whichever entry happens to win the collision and can validate against the wrong `Parameters`/`AllowedScopes`. See [byo-guide.md](byo-guide.md).

> **Catalog vs. list — the key distinction:** The catalog lists all guardrails that exist on the platform (with rich metadata for reasoning). The guardrails list returns only those accessible to this tenant. Only recommend validators where `Status == "Available"` in the list.

---

## Recommend Mode

Use when the agent has no guardrails or when the user asks which guardrails to add.

### Step 1 — Read Agent Context

From `agent.json`, extract:
- **System prompt text** — what does the agent do? What domains and behaviors are described?
- **Input schema** — property names and types — what data does the agent receive?
- **Output schema** — property names and types — what data does the agent produce?
- **Tool resource names and descriptions** — from `resources/` — what external systems or operations does the agent invoke?
- **Existing guardrails array** — what is already configured? (to avoid duplicating)
- **File surfaces** — `inputSchema` / `outputSchema` properties declared as `$ref: "#/definitions/job-attachment"` (or carrying `x-uipath-resource-kind: "JobAttachment"`), and file tools under `resources/` (`properties.toolType: "analyze-attachments"` or `"create-file"`). Record which inputs are attached files, which outputs are produced files, and which tools read or write files — they drive the `detectionScope` decision in Step 6.

Also read `resources/` to list all tool names (needed for Tool-scope recommendations).

### Exact Named-Tool Deterministic Rules — before catalog ranking

When the request identifies a Tool and gives an exact mechanical predicate on
its input or output (literal word/phrase, regex, number, boolean, or always),
use the custom deterministic recipe below. This decision happens before
built-in catalog candidate ranking.

The request identifies a Tool when it gives the Tool's name, or when it names
the external system or operation that the Tool performs. Match that system or
operation against each Tool's `resource.json` `name` and `description`. For
example, "posts research briefings to Slack" identifies the Tool whose
description is "Send a message to a Slack channel." Do not skip this recipe
because the request names the system instead of the Tool.

0. **Run the Step 0 catalog and guardrails-list fetches now, even though this
   branch does not use their content to pick a validator.** They are still
   mandatory discovery/audit steps before writing any guardrail — this branch
   only skips catalog-driven *ranking* (step 2 below), not the Step 0 calls
   themselves.
1. Treat quoted text and a distinct all-caps token such as `CONFIDENTIAL` as
   an exact literal predicate, even when the surrounding request is phrased
   semantically (for example, "worried it might publish CONFIDENTIAL content"
   or "what guardrails should I add?"). Do not broaden that literal into a
   semantic confidentiality classification.
2. Read the `resource.json.name` of each identified Tool. Write one custom
   guardrail per identified Tool, and put only that Tool's exact name in its
   `selector.matchNames`. Include only the Tools that perform the operation
   the request names.
3. Set `$guardrailType: "custom"` and `selector.scopes: ["Tool"]`. This branch
   does not use a `builtInValidator` or `validatorParameters`.
4. For a literal word or phrase, use `$ruleType: "word"`,
   `operator: "contains"`, and preserve the exact requested literal as `value`.
   Use the matching custom rule type when the user explicitly requests a
   regex, number, boolean, or always condition.
5. Use a blocking action when the request says to prevent the Tool operation,
   then build the complete object from [guardrails.md](guardrails.md).

Broad semantic threats without an exact mechanical predicate continue through
the built-in catalog ranking in Step 2.

Once this deterministic branch matches, the Step 0 catalog/list calls (already
run per step 0 above) cannot replace or override the custom rule with
`llm_as_judge`, PII detection, or any other built-in validator.

### Step 2 — Catalog-Driven Recommendation Analysis

For **each entry** in the catalog (`guardrails[]` array from the cached JSON):

1. Read the entry's `when_to_use`, `use_cases`, `description`, and `security_risk_addressed`.
2. Compare against agent context (system prompt, schemas, tool descriptions) using semantic reasoning:
   - Does the agent's purpose align with the `when_to_use` scenario?
   - Do any `use_cases` items describe what this agent does or the data it handles?
   - Does the agent face the threat described in `security_risk_addressed`?
3. Also read `when_not_to_use`. If the agent matches a disqualifying condition, exclude this validator from recommendations (or mention it with an explanation).
4. Cross-reference with the guardrails list status lookup from Step 0:
   - `Available` → candidate for recommendation
   - `Unauthorised` → mention to the user ("this guardrail is not licensed for your tenant") but do NOT add it
   - Not in the list at all → skip silently (not available on this platform version)
5. If the validator is a candidate: use the catalog entry's `examples[].config` to determine the appropriate scope, stage, action, and parameters. The example config is the authoritative template for parameter shape.

Do **not** apply predetermined knowledge about which guardrail maps to which schema field. Let the catalog entry's authored fields drive every recommendation decision.

> **Built-in vs. BYO — default to built-in.** When a matched validator has both a built-in entry and one or more `Available` BYO (`IsByo: true`) entries in the guardrails list, recommend the built-in implementation (omit `byoValidatorName`) by default, and mention that a BYO alternative exists. Only recommend a specific BYO configuration when the user names it or asks for BYO explicitly.

### Step 3 — De-duplicate Overlapping Validators

Several catalog validators address the same threat. Recommending more than one of them at the same scope and stage is redundant — it doubles latency and cost on every call for marginal benefit (the canonical case is `prompt_injection` and `user_prompt_attacks`: both have `security_category: "adversarial_input"` and both run at Llm · PRE).

After Step 2 produces the candidate list, group candidates by **(`security_category`, scope, stage)**. For any group with more than one candidate:

1. **Drop deprecated or unavailable entries first.** If the catalog marks an entry deprecated (via its `status`, or a deprecation note in `notes` / `when_not_to_use`), remove it from the group. Never recommend a validator the catalog signals is being retired when an active alternative covers the same category.
2. **Keep the single best fit** for the agent's context — the one whose `when_to_use` / `use_cases` most closely match. Recommend only that one.
3. **Mention the alternative(s)** you dropped and why (e.g. "also recommending only User Prompt Attacks, not Prompt Injection — both cover adversarial input at Llm PRE and the catalog marks Prompt Injection deprecated").

Do **not** hardcode validator names or a fixed "prefer X over Y" rule in your reasoning — derive the grouping from each entry's `security_category`, scope, and stage, and derive deprecation from the catalog's own fields. This keeps the behavior correct as the catalog evolves.

### Step 4 — Scoped or Tool-Specific Filtering (only when user requests)

If the user asks for recommendations for a **specific scope** (e.g., "only for Llm"):
- After Step 2, keep only candidates where the scope name appears in `AllowedScopes` (from the guardrails list output).
- Discard candidates that do not support that scope.

If the user asks for recommendations for a **specific tool** (e.g., "for the SendEmail tool"):
- Tool scope only. Confirm the tool exists in `resources/` before writing.
- Set `selector.matchNames: ["<name>"]` where `<name>` is the `name` field from the tool's `resource.json` — **not** the folder name under `resources/`.
- Note: custom guardrails (type `"Custom"` in catalog) also only support Tool scope.

#### Block as early as possible — default scope selection

When a validator supports **more than one scope** (e.g. `pii_detection` allows Agent / Llm / Tool per its `AllowedScopes`), pick the scope that stops a violation at the **outermost boundary the validator allows**, so a bad run is halted with the least wasted work:

| Guardrail intent | Prefer | Why |
|---|---|---|
| **Input protection** (block bad/sensitive input: PII, jailbreak, injection) | broadest **PRE** scope allowed → **Agent** > Llm > Tool | Agent · PRE fires once, before the agent reaches the LLM or any tool. Catching PII or an attack at Agent · PRE blocks the whole run immediately instead of after the model has already been called. |
| **Output protection** (block bad output the caller sees: harmful content, IP) | **Agent · POST** when allowed | Agent · POST inspects the agent's final answer — the thing the user actually receives. |
| **Tool I/O protection** (a specific tool's input/output) | **Tool** scope on that tool | Only narrow to Tool when the concern is genuinely that one tool, or the user scoped it there. |
| **File protection** (contents of attached input files / produced output files) | **Agent** scope with `detectionScope: "Files"` — PRE covers attached inputs, POST covers produced files | Agent · PRE sees every job attachment before the model runs; Agent · POST sees the files the result references. Narrow to Tool scope on Analyze Files only when the concern is that tool's `attachments[]`. See [files-guide.md](files-guide.md). |

Concretely: **PII detection meant to stop the agent handling personal data goes at `selector.scopes: ["Agent"]`, not `["Llm"]`** — both are listed in `AllowedScopes` for `pii_detection`, but Agent · PRE blocks the run earlier (before the LLM call) and covers the whole agent, not just one model invocation. Only drop to a narrower scope when the validator does not support the broader one (`prompt_injection` and `user_prompt_attacks` are Llm-only, so Llm · PRE is the earliest available for them) or when the user explicitly asks for a narrower scope.

> **Conversational agents: this entire table is autonomous-only.** Built-in validators (any `$guardrailType: "builtInValidator"` — the validators returned by `uip agent guardrails list`) are **not usable on conversational agents** (`agent.json` → `metadata.isConversational: true` / `settings.engine: "conversational-v1"`). Do NOT recommend or author any `builtInValidator` for a conversational agent. The only guardrails that run are `$guardrailType: "custom"` deterministic rules (word/number/boolean/always) scoped to a `Tool`. If the user asks for built-in-style detection (PII, harmful content, injection) on a conversational agent, explain it is autonomous-only and offer a Custom deterministic Tool guardrail or an autonomous agent. Detect `isConversational` before applying the preference table. See [../../critical-rules/conversational-critical-rules.md](../../critical-rules/conversational-critical-rules.md) Critical Rule 1.

Always confirm the chosen scope is in the validator's `AllowedScopes` from the guardrails list — never assume a scope the catalog/SDK does not permit.

### Step 5 — Choose the Action

The action (`{"$actionType": "block"}` vs `{"$actionType": "log"}` vs `escalate` / `filter`) is **not** a free choice — default to the `action_type` in the catalog entry's representative `examples[].config`. For security-critical guardrails (`adversarial_input` — prompt injection / user prompt attacks; `content_safety` — harmful content / IP) the catalog examples use **block**, because a logged-but-allowed violation provides no actual protection.

Rules:

1. **Default to the catalog example's `action_type`.** If it is `block`, generate `{"$actionType": "block", "reason": "..."}`. Do not substitute `log` for a security-critical guardrail on your own initiative.
2. **Never silently downgrade block → log.** A guardrail set to log-only when the user expected blocking is the dangerous failure mode — the agent looks protected but isn't. If you use `{"$actionType": "log"}` for any guardrail whose catalog default is `block`, you **must** state it explicitly in the report and give the reason.
3. **Legitimate reasons to use `log` instead of `block`** (state which applies):
   - The user explicitly asked for observe-only / audit / "log first, block later" rollout.
   - A high false-positive risk where blocking would break normal operation (e.g. PII `Person` entity flagging ordinary words) — log so the user can tune thresholds before enforcing.
4. **When ambiguous, ask once.** If the user gave no action preference and the guardrail is security-critical, you may apply the `block` default and report it, or ask "block on violation, or log-only to start?" — but do not quietly pick `log`.

### Step 6 — Generate Config Blocks

For each recommended guardrail, use the catalog `examples[].config` as the template. Map it to `agent.json` format using `guardrails.md` for the exact JSON shape (discriminators, UUID, PascalCase scopes, `$`-prefixed fields).

> Read [guardrails.md](guardrails.md) before writing any guardrail JSON. The `$guardrailType`, `$parameterType`, `$actionType`, `$ruleType`, and `$selectorType` discriminators cannot be guessed — they are specified there.

For parameters, use the `Parameters` array from the matching guardrails list entry to confirm correctness — see the [Correctness Check](#correctness-check) table in Validate Mode for the exact rules. Apply the same checks when generating config to avoid writing invalid parameters from the start.

Use the action chosen in Step 5.

Generate a fresh UUID for each guardrail `id`.

**`detectionScope` decision** (only when the matched list entry's `Parameters` contains `Id: "detectionScope"`; BYO entries never do):
1. The agent has a file surface (Step 1) and the threat lives in file contents (PII in uploaded documents, licensed code in a generated file, an injection inside a PDF) → add `{"$parameterType": "enum", "id": "detectionScope", "value": "Files"}`; use `"Both"` only when the text payload is also a threat surface the same guardrail must cover.
2. No file surface → omit the parameter (the default is `Text`).
3. The list entry lacks `detectionScope` → omit it and tell the user file inspection is not enabled for that validator on this tenant.

Semantics and recipes: [guardrails.md § Files and attachments](guardrails.md#files-and-attachments-detectionscope) → [files-guide.md](files-guide.md).

### Step 7 — Apply and Validate

Write the new guardrail blocks to `agent.json`'s `guardrails[]` array. Then run:

```bash
uip agent refresh "<AgentName>" --output json
uip agent validate "<AgentName>" --output json
```

`refresh` regenerates `entry-points.json` and `bindings_v2.json` so Studio Web sees the updated guardrails — always run it before `validate`, matching [guardrails.md](guardrails.md)'s base walkthrough.

**Deterministic completion gate:** when the request matched the exact
named-Tool branch, re-read `agent.json` before validation and confirm the
written entry has `$guardrailType: "custom"`, Tool scope, the exact Tool name,
and the requested custom rule type/value. If a built-in validator was written,
replace it with the required custom rule before running validation or
reporting completion.

Report to the user:
- What was added (by name)
- Why it was recommended (cite the catalog's `when_to_use` or a specific `use_cases` item that matched the agent's context)
- What scope and action were chosen and why. If you dropped an overlapping validator in Step 3, name it and the reason. If you used `{"$actionType": "log"}` for a guardrail whose catalog default is `block` (Step 5), call it out explicitly with the reason.
- What parameters were set and their meaning

---

## Validate Mode

Use when the agent already has guardrails and the user asks whether they are correctly configured or appropriate.

**Before any validation, run both CLI commands from Step 0** (catalog with cache, guardrails list without cache). The guardrails list output is the primary source of truth for correctness validation — it contains each validator's parameter definitions including valid types, options, and key sources.

For each existing guardrail in `agent.json`'s `guardrails[]`:

### Correctness Check

Run `uip agent guardrails list --output json` (from Step 0) and find the matching validator by `Validator` name. **If more than one entry shares that `Validator` name** (a built-in plus one or more BYOG entries), disambiguate before reading `Parameters`: the guardrail JSON carries `byoValidatorName` when it targets a specific BYO configuration — match on that against the list entries' `ByoValidatorName`; if the guardrail JSON has no `byoValidatorName`, it targets the built-in entry (`IsByo` absent/false). Validating against the wrong entry's `Parameters` produces false correctness findings. The `Parameters` array (of the correctly matched entry) is the authoritative source for all validation rules:

| CLI field | What to check |
|-----------|---------------|
| `Required: true` | Parameter must be present in `validatorParameters` |
| `Type` | Must match `$parameterType` — `"enum-list"`, `"map-enum"`, `"number"`, `"enum"`, `"text"`, or `"text-list"` |
| `Options` | For `enum-list`: every value must be in this list; array must be non-empty. For a scalar `enum` (e.g. `model` on `llm_as_judge`) whose `Options` is **empty**, the values come from LLM Gateway, not the catalog — run `uip agent guardrails llm-as-judge-models --output json` and use a `ModelId`; do **not** treat empty `Options` as invalid in that case |
| `KeySource` | For `map-enum`: keys must **exactly** match the values of the `Options`-sourced parameter named by `KeySource` — no extra, no missing keys |
| `Min` / `Max` | For `number` and `map-enum`: values must fall within this range |
| `Step` | For `number` and `map-enum`: values must be multiples of Step (e.g. Step=2, Min=0, Max=6 → valid values are 0, 2, 4, 6) |
| `Id: "detectionScope"` presence | If the guardrail JSON carries `detectionScope` but the matched entry's `Parameters` has no such `Id` (custom guardrails, BYO entries, and non-file validators never carry it) → remove it. If present, `value` must be one of `Options` (`Text`, `Files`, `Both` — exact case). |

Check that every parameter object has a `$parameterType` discriminator. Missing discriminators cause schema validation failures.

### Actionability Check

1. From the guardrails list output, read `AllowedScopes` for the validator.
2. Check that `selector.scopes` values are all in `AllowedScopes`. If any scope is not allowed, flag it.
3. From the catalog entry's `when_not_to_use` (if present), check whether the guardrail may be misapplied given the agent's actual context.
4. For Tool-scoped guardrails: does `selector.matchNames` list the intended tools? Do those tools exist in `resources/`?

### Relevance Check

1. Read the catalog entry's `when_not_to_use` (from the catalog cache).
2. Compare against the agent's current context (system prompt, schemas, tools).
3. If the agent matches a `when_not_to_use` condition, flag the guardrail as potentially misapplied and explain why.
4. **File coverage gap** — the agent has a `job-attachment` input or output the guardrail is meant to protect, the matched list entry offers `detectionScope`, and the guardrail omits it or sets `"Text"` → flag it: the file contents are never inspected; fix with `detectionScope: "Files"` (or `"Both"` when the text must stay covered).
5. **Misapplied file scope** — `detectionScope: "Files"` on an agent with no `job-attachment` field and no file tool → nothing to evaluate; fix: remove the parameter or add the file input.

### Report and Fix

Report per guardrail:
- **OK** — no issues found
- **Correctness issue** — describe the problem (e.g., "entityThresholds has key 'Sexual' but 'Sexual' is not in entities list — KeySource says keys must match the entities parameter's values") and the fix
- **Actionability issue** — describe the problem (e.g., "'Agent' is in selector.scopes but AllowedScopes for this validator is ['Llm', 'Tool'] — 'Agent' is not allowed; change scope to 'Llm' or 'Tool'") and the fix
- **Relevance issue** — describe why the guardrail may not be appropriate and what to consider instead (e.g., "`inputSchema.properties.contract` is a job-attachment but `pii_detection` has no `detectionScope` — the uploaded contract is never inspected; set `detectionScope: "Files"`")

If the user asks to fix identified issues: apply corrections to `agent.json`, run `uip agent refresh` to regenerate `entry-points.json` and `bindings_v2.json`, then `uip agent validate` to confirm the fix passes checks.

---

## Critical Rules

1. **Always fetch catalog first** (use cache if fresh); **always fetch guardrails list second** (no cache). Both are required before any analysis.
2. **If the catalog call returns `"Code": "GuardrailCatalogUnavailable"`** → surface the message and stop. Do not fall back to guessing or hardcoded recommendations. **A generic CLI error (e.g. `"unknown command 'catalog'"`) is not this signal** — that means an older CLI build, not tenant unavailability; fall back to `guardrails list` + built-in reasoning and note the limitation in the report instead of halting.
3. **Only recommend `Available` validators**. Mention `Unauthorised` ones to the user so they can contact their administrator.
4. **Every recommendation must cite** the catalog entry's `when_to_use` or a specific `use_cases` item that matched the agent's context. Do not recommend a guardrail without explaining why it applies.
5. **Never recommend two validators with the same `security_category` at the same scope and stage** (e.g. `prompt_injection` + `user_prompt_attacks` at Llm PRE). De-duplicate per Step 3: drop catalog-deprecated entries, keep the best fit, mention the alternative. Derive the grouping and deprecation from the catalog's own fields — do not hardcode validator names.
6. **Default the action to the catalog example's `action_type`; never silently downgrade `block` → `log`.** Security-critical guardrails (`adversarial_input`, `content_safety`) default to `{"$actionType": "block"}`. If you use `{"$actionType": "log"}` for a guardrail whose catalog default is `block`, state it and the reason in the report (Step 5).
7. **Block as early as possible — pick the outermost scope the validator allows.** For input protection (PII, jailbreak, injection) prefer `selector.scopes: ["Agent"]` over `["Llm"]` over `["Tool"]`, so the run halts before the LLM call. PII meant to stop the agent handling personal data goes at **Agent**, not Llm. Only narrow when the validator is scope-restricted (e.g. `prompt_injection` / `user_prompt_attacks` are Llm-only) or the user asks for a narrower scope. See Step 4. **Exception — conversational agents: built-in validators are NOT usable at all** (Critical Rule 1); this whole preference is autonomous-only. Detect `isConversational` first — if true, do not author any `builtInValidator`; conversational agents run only Custom deterministic `Tool` guardrails.
8. **For Tool scope**: verify the tool exists in `resources/` before writing `matchNames`. If the agent has no tool resources, do not add a Tool-scoped guardrail.
9. **Correctness validation uses `uip agent guardrails list` output** — `Parameters[].Type`, `Options`, `KeySource`, `Min`, `Max`, `Step` are the authoritative source for all parameter rules. Do not hardcode validator-specific knowledge.
10. **The cache file is `.guardrails-catalog-cache.json`** in the working directory. Add it to `.gitignore` if one exists.
11. **Do not create separate guardrails per scope** — combine multiple scopes into a single guardrail's `scopes` array.
12. **All map-enum keys must exactly match the corresponding enum-list values** — no extra or missing keys. This is the most common correctness error.
13. **Read [guardrails.md](guardrails.md) before writing any JSON** — discriminator fields, PascalCase constraints, and parameter shapes are specified there and cannot be safely inferred.
14. **Do NOT use TaskCreate, TaskUpdate, or other task-tracking tools for guardrail edits.** Edit `agent.json` directly — task management tools add bookkeeping turns without benefit and push runs over their turn budget.
15. **`Validator` is not unique — disambiguate built-in vs. BYO by `IsByo` before matching on name.** A tenant can have both a built-in and one or more BYOG entries sharing the same `Validator` name. Key any lookup on `(Validator, IsByo)`, and when an existing guardrail carries `byoValidatorName`, match it against `ByoValidatorName` — not `Validator` alone — before reading `Parameters`/`AllowedScopes` for correctness or recommendation. Default recommendations to the built-in entry unless the user asks for BYO. See [byo-guide.md](byo-guide.md).
16. **`detectionScope` is list-driven.** Set it only when the matched list entry's `Parameters` contains `Id: "detectionScope"`; never on custom guardrails or BYO-pinned guardrails (BYO has no file support). Attached input files → Agent scope + `"Files"`; produced output files → a Post validator at Agent scope + `"Files"`. A `Text` (or omitted) `detectionScope` on a guardrail meant to protect a `job-attachment` field is a coverage gap — report it. See [files-guide.md](files-guide.md).
