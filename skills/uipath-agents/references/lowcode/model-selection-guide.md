# Model Selection Guide

How to pick the LLM for a low-code agent's `settings.model`. The tenant is the source of truth — discover at runtime, then select; never ship the scaffold default.

> `uip agent init` for an autonomous agent scaffolds `settings.model: "gpt-5.4"` with a 128000 output cap. **Always override it** with a discovered current model before validating.

> `uip agent init --conversational` for a conversational agent scaffolds `settings.model: "anthropic.claude-sonnet-4-5-20250929-v1:0"` with a 64000 output cap. It serves as a solid default but can be overwritten with a discovered current model before validating. 

## 1. Discover (primary path)

List the models the authenticated tenant actually offers:

```bash
uip agent model list --output json
```

`Data` is a **flat array of PascalCase objects** — not nested, not lowercase:

| Field | Meaning |
|-------|---------|
| `Provider` | `OpenAi` \| `AwsBedrock` \| `VertexAi` |
| `Name` | The exact string for `settings.model` (e.g. `anthropic.claude-sonnet-4-6`, `gpt-5.4`) |
| `IsByo` | `true` = bring-your-own key registered for this tenant |
| `IsPreview` | `true` = preview/non-GA — avoid by default |
| `MaxTokens` | Output-token ceiling for this model — caps `settings.maxTokens` |

Filter to selectable GA models with `--output-filter` (a global flag applied to `Data` — write the JMESPath starting at `Data`, no `Data.` prefix):

```bash
uip agent model list --output json \
  --output-filter "[?IsByo==\`false\` && IsPreview==\`false\`].{Name:Name,Provider:Provider,MaxTokens:MaxTokens}"
```

Run discovery **before** choosing a model. Do not pick from this doc's examples without confirming the name appears in the live list — model availability differs per tenant and changes over time.

## 2. Select

1. Start from the GA-filtered list above (`IsByo=false`, `IsPreview=false`).
2. **Preview models are opt-in only.** Use an `IsPreview: true` model (e.g. `gpt-5.5-2026-04-23`, `gemini-3.1-pro-preview`, `anthropic.claude-opus-4-7`) **only when the user explicitly asks** for the bleeding edge — preview models can change behavior or availability without notice.
3. Pick the **newest GA model matching the task class** (§3).
4. Set `settings.maxTokens` from the chosen model's `MaxTokens` — never exceed the cap. Example: `gpt-4o-2024-11-20` caps at 16384, so `maxTokens: 32768` is invalid for it; `anthropic.claude-sonnet-4-6` caps at 64000; `gpt-5.4` at 128000.

## 3. Task → model mapping

Express the choice as **selection criteria over the discovered list**, not a fixed ID:

| Task class | Selection criterion | Why |
|------------|---------------------|-----|
| Reasoning / judgment / multi-step tool use | Newest GA Anthropic Sonnet or Opus, or newest GA flagship OpenAI | Strongest instruction-following + tool-call discipline |
| Fast / cheap / high-volume classification or extraction | Newest GA `*-mini` (e.g. an OpenAI `*-mini`) or GA Haiku | Lower latency + cost; sufficient for narrow deterministic tasks |
| Long-context (large documents, big tool outputs) | GA model with the highest `MaxTokens` | Avoids truncated output |
| Conversational | Newest GA Anthropic Sonnet or user preference | Strongest conversational responses and instruction-following |

Concrete GA examples observed on a live tenant — **illustrative only; verify against `uip agent model list`**:

- Reasoning: `anthropic.claude-sonnet-4-6`, `anthropic.claude-opus-4-6-v1`, `gpt-5.4`, `gpt-4.1-2025-04-14`
- Fast/cheap: `gpt-5.4-mini-2026-03-17`, `gpt-4.1-mini-2025-04-14`, `anthropic.claude-haiku-4-5-20251001-v1:0`

## 4. Fallback (discovery unavailable)

If `uip agent model list` fails (not logged in, offline, command unavailable), pick a curated GA default — currently `anthropic.claude-sonnet-4-6` for reasoning tasks — and **tell the user it was not tenant-verified** and may not exist on their tenant. This is the only situation where a hardcoded name is the operative choice; everywhere else, discover first.

## 5. Apply the choice

**For an inline agent, check [which file is the source](capabilities/inline-in-flow/inline-in-flow.md#which-file-is-the-source) first.** If the `.flow` node carries prompts, skip the steps below. For a current SDK compile, set `model` to the discovered `Name` on the `inlineAgent({...})` step in `.flow.ts` and recompile. For a Studio Web canvas save, decompile first, make the same edit, then merge. Both `refresh` and `validate` refuse agents whose nodes carry prompts.

For a standalone agent or an inline agent with a shell node, edit `agent.json`. For a shell node, add `--inline-in-flow` to both commands.

1. Set `settings.model` to the discovered `Name`.
2. Set `settings.maxTokens` ≤ the model's `MaxTokens`.
3. `uip agent refresh --output json`
4. `uip agent validate --output json`

Full field reference: [agent-definition.md](agent-definition.md#change-model-settings).
