# Voice

*Exact signatures, fields, and defaults: `voiceTrigger()`, `createOutgoingCall()`, `endCall()`, `voiceAgent()`.*

A voice call is a conversation with an audio front end. It is identified by a
`callContext` OBJECT — not a bare conversation id — and that object is what
every voice step is keyed by.

```ts
// Inbound: the platform hands you the call.
export default flow('support-line')
  .trigger(voiceTrigger())
  .step('greet', voiceAgent({
    systemPrompt: 'Greet {{input.customerName}} and find out why they called.',
    inputs: { customerName: input('customerName') },
    callContext: out('start', 'callContext'),
    voice: { model: 'gemini-3.1-flash-live-preview', persona: 'Kore' },
  }))
  .step('hangUp', endCall({ callContext: out('start', 'callContext') }))
  .build();

// Outbound: the flow places the call.
.step('dial', createOutgoingCall({ from: input('callerNumber'), to: input('customerPhone') }))
.step('talk', voiceAgent({
  systemPrompt: 'Remind {{input.customerName}} about {{input.amount}}.',
  inputs: { customerName: input('customerName'), amount: input('amount') },
  callContext: out('dial', 'callContext'),
}))
```

## At a glance

Talk to someone on a phone call. The call is identified by a `callContext`
OBJECT — pass the whole thing, never a field inside it.

Signatures: `.trigger(voiceTrigger())`; `createOutgoingCall({ from, to })`; `endCall({ callContext })`; `voiceAgent({ systemPrompt, inputs?, callContext, voice?, maxIterations?, source?, context? })`.
`voiceAgent` takes no `returns`, `tools`, `escalation` or `entities` in this preview ([below](#tools-context-and-escalations)).

```ts
.step('dial', createOutgoingCall({ from: input('callerNumber'), to: input('phone') }))
.step('talk', voiceAgent({ systemPrompt: 'Confirm {{input.customerName}}\'s delivery window.',
  inputs: { customerName: input('customerName') },
  callContext: out('dial', 'callContext'),
  voice: { model: 'gemini-3.1-flash-live-preview', persona: 'Kore' } }))
.step('bye', endCall({ callContext: out('dial', 'callContext') }))
```

The incoming-call trigger publishes `out('start', 'callContext')`. A persona belongs to its voice model; `maxIterations` is capped at 8.

## The call context

`out('start', 'callContext')` (inbound) or `out('<dialStep>', 'callContext')`
(outbound) is the whole object — `{ type, id, conversationId, … }` — and that is
what to pass. **Reaching inside it is the mistake this family invites**:
`out('dial', 'callContext.conversationId')` is a string, the node's schema types
the field as `object`, and a scalar there passes the file's schema and then
fails at dispatch.
This build's `check` does not catch it (a passing `check` proves nothing here), so the rule is yours to keep: read the compiled node and see that `callContext` is `$vars.<step>.output.callContext`.

Both numbers on `createOutgoingCall` are E.164 — a leading `+`, then country
code and subscriber number, 7–15 digits in all. `check` does not test the shape, so keep it yourself. `from` must be a number provisioned on the tenant's
telephony provider; anything else is rejected when the call is placed, not when
the flow is validated. `endCall` reads `out('<step>', 'ended')`.

When the request asks for placeholder numbers or an offline build, pass a
placeholder E.164 string literal for each: a `+`, then 7–15 digits. Otherwise
bind `to` to the recipient's data, and set `from` to the provisioned caller
number; ask for it when you do not know it.

## How the agent sounds

`voice` takes a VOICE model (a live/realtime one — not the text models
`inlineAgent` takes) and one of THAT model's personas; the two travel together, and `check` does not test the pairing, so use only the pairs below:

| Model | Personas |
| --- | --- |
| `gemini-3.1-flash-live-preview` (default) | Aoede, Charon, Fenrir, Kore, Leda, Orus, Puck, Zephyr |
| `gpt-realtime-2` | alloy, ash, ballad, coral, echo, sage, shimmer, verse |

Omit `voice` entirely for the platform default. `maxIterations` is a whole number from 1 to 8 (`check` refuses anything else), tighter than a text agent's 100, because a caller is waiting on the turn.
The caller's turn arrives as audio, but the system prompt can use flow context.
Declare each value under `inputs` and reference it as `{{input.<name>}}`; an input is bound to `input()`, `out()`, `v()` or an expression, never a plain text or number (compile refuses that: "is not a value of the flow").
There are no declared `returns`: the definition declares what comes back.

## The agent file

A voice agent keeps its prompt and voice settings in a file of its own beside the flow, as the product requires: `compile` writes `<folder id>/agent.json` next to the `.flow` (`<folder id>` is the node's `source`, minted when the source gives none; set `source: '<name>'` to choose the folder), and one `<folder id>/resources/<id>/resource.json` for each context node.
`merge` writes them again when they are missing, and replaces only the paths the SDK owns in a file that exists; an unedited merge of a project that has them writes nothing.
The validator and `flow pack` refuse a voice agent without its file, so keep the folder with the flow, and commit it.
This is the one agent kind with a file of its own: an inline or conversational agent keeps everything in the node.

## Tools, context and escalations

`voiceAgent` takes `context` only: each row is a context index with the index GUID as `id` ([agent-resources.md](agent-resources.md#voice-and-conversational-agents)).
`tools`, `escalation` and `entities` are not built in this preview: `check` refuses them ("the option tools of voiceAgent(...) is not written yet").
A tool the agent needs is a step the flow runs before the call (read the record, pass it in through `inputs`), or after `endCall`.

## Evidence boundary

`uipath.agent.voice` is served on this tenant; the trigger and the two call
actions are `AvailableOnTenant: false` and ship bundled from the workbench
manifests. Nothing local dials a phone: a green ladder proves the node types,
the call-context threading and the voice settings. A real call, real audio, and
what the caller heard are platform evidence.

`uip maestro flow debug` rejects a flow that starts from `voiceTrigger()`: only
a real call raises that trigger, so do not run it. Tell the user the test loop
instead: pack and publish ([operate.md](operate.md#publish)), deploy with
`uip solution deploy run` (uipath-solution skill), route an inbound-enabled
number to the release, then call that number:

```bash
uip conversational trunks list --direction inbound --output json
uip conversational trunks assign <PHONE_NUMBER> --process-key <PROCESS_KEY> --folder-key <FOLDER_KEY> --output json
```

`<PROCESS_KEY>` is `Key` from `uip or processes list`, not `ProcessKey`;
`<FOLDER_KEY>` is its `FolderKey`. A number is added or inbound-enabled in
Instance Management under Phone numbers, never from the CLI. Run `assign` only
when the user asks: it routes live callers to the release. A bound number needs
`--yes` and loses whatever it served, so get the user's OK for that number first.
