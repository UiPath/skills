# Conversational

*Exact signatures, fields, and defaults: `conversationTrigger()`, `waitForMessage()`, `sendMessage()`, `conversationContext()`, `conversationalAgent()`.*

A chat-driven flow. A person opens a conversation; the flow waits for their
message, answers it, and can post messages of its own. Every step is keyed by a
`conversationId`, which the conversation TRIGGER publishes as
`out('start', 'conversationId')`.

```ts
export default flow('support-chat')
  .trigger(conversationTrigger())
  .step('listen', waitForMessage({ conversationId: out('start', 'conversationId') }))
  .step('reply', conversationalAgent({
    model: 'gpt-5.4',
    systemPrompt: 'You are a support agent. Be brief.',
    settings: { context: out('listen', 'conversationContext') },
  }))
  .step('closing', sendMessage({
    conversationId: out('start', 'conversationId'),
    exchangeId: out('listen', 'conversationContext.latestExchangeId'),
    content: 'Anything else I can help with?',
  }))
  .build();
```

## At a glance

Work a live CHAT: wait for the person's message, answer it, post a reply. Every
step is keyed by a `conversationId` — the conversation trigger publishes it.

Signatures: `.trigger(conversationTrigger({ welcomeTitle?, welcomeDescription?, startingPrompts?, personalWorkspaceConnectionsOnly? }))`; `waitForMessage({ conversationId, numExchanges? })`; `conversationalAgent({ model, systemPrompt, settings, mode?, tools?, context?, escalation? })`; `sendMessage({ conversationId, exchangeId, content, endExchange? })`; `conversationContext({ conversationId, exchangeLimit? })`.

```ts
.trigger(conversationTrigger())
.step('listen', waitForMessage({ conversationId: out('start', 'conversationId') }))
.step('reply', conversationalAgent({ model: 'gpt-5.4', systemPrompt: 'Answer briefly.',
  settings: { context: out('listen', 'conversationContext') } }))
```

`waitForMessage` SUSPENDS the flow (a catch event), it does not poll. Use `sendMessage` when the flow decides what to say, an agent when the model does.

## The chat's appearance

Needs `@uipath/maestro-builder-sdk` 6.88.0 or later; an older SDK's `conversationTrigger()` takes no argument and writes the 1.0 trigger,
<!--skill-flavor:conversation-appearance-sdk-upgrade:start-->
so upgrade with `npm install -g @uipath/maestro-builder-sdk@latest`.
<!--skill-flavor:conversation-appearance-sdk-upgrade:end-->

What the chat shows before the user types is set on the trigger.
Every field is optional; `conversationTrigger()` with no argument is a chat with no welcome text or prompts, and the switch below is still on.

```ts
.trigger(conversationTrigger({
  welcomeTitle: 'Library desk',
  welcomeDescription: 'Ask about loans, renewals and holds.',
  startingPrompts: [
    'Renew my loans',
    { displayPrompt: 'Place a hold', actualPrompt: 'I want to place a hold on a book.' },
  ],
}))
```

A starting prompt is a chip: the user sees `displayPrompt`, and the agent receives `actualPrompt`.
A string sets both `displayPrompt` and `actualPrompt`.
Leave `id` out; compile mints a stable one, and decompile prints it back so a recompile keeps it.
`check` refuses a prompt with no display prompt (`CONVERSATION_TRIGGER_DISPLAY_PROMPT_REQUIRED`), because the chat drops it.
`personalWorkspaceConnectionsOnly` limits the chat's connection settings menu to personal workspace connections.
It defaults to `true`, as the designer sets on a new trigger; set `false` to show every connection.

The appearance is the trigger's 1.3 definition, which `conversationTrigger()` writes by default.
Decompiled source of an older flow pins `{ version: '1.0' }`, which has no appearance, and compile refuses one there (`CONVERSATION_TRIGGER_APPEARANCE_VERSION`); drop the pin to add one, and set `personalWorkspaceConnectionsOnly: false` to keep the chat's full connection menu as it was.

Rebuilding a low-code conversational agent as a Flow: carry its chat's appearance over, or the Flow's chat loses it.
Copy `agent.json` → `appearance` onto `conversationTrigger({...})`: `welcomeTitle`, `welcomeDescription`, `personalWorkspaceConnectionsOnly` when set, and each starting prompt's `displayPrompt` and `actualPrompt`.

## Conversations, exchanges, and messages

Three nested things, and the field names follow them:

- a **conversation** is the whole thread (`conversationId`);
- an **exchange** is one user turn plus the answers to it (`exchangeId`);
- a **message** is one utterance inside an exchange.

`waitForMessage` returns the conversation CONTEXT, so the exchange to answer is
a path inside it: `out('<waitStep>', 'conversationContext.latestExchangeId')`,
and the transcript is `…conversationContext.messages`. (`out(step, path)`
already inserts `.output` — do not write it again.)

## Waiting versus reading

`waitForMessage` **suspends** the flow — it is a `bpmn:IntermediateCatchEvent`
on `Maestro.ReceiveMessageEvent`, the same mechanism as `waitForEvent`, so the
run parks until the person speaks. `conversationContext` does NOT wait: it reads
the transcript so far and continues. Reach for the first when the flow's next
step depends on what the person says next, the second when it only needs
history. Both cap how much history they return (`numExchanges` /
`exchangeLimit`, 1–40, platform default 20).

## Saying something: agent or flow

`sendMessage` posts a message the FLOW composed — the role is always
`assistant` and the content is Markdown (the node's only supported type), so
neither is authored. `conversationalAgent` posts what a MODEL composed, reading
the turn from `settings`:

- `'simple'` mode (the default) takes ONE binding, `context`, and the platform
  derives the conversation id, exchange id, transcript and user settings from
  it. This is what you want almost always.
- `'custom'` mode binds each field yourself, for a turn assembled from more
  than one source; `conversationId` is then required.

Either way the four derived fields are what the runtime reads — the platform's
own editor calls them the source of truth and its validator rejects a node
without `conversationId`, so the SDK emits them from your `context` binding
rather than leaving them out. The agent's reply is
`out('<step>', 'uipath__agent_response_messages')`, and compile writes a stable
`<source>/agent.json` sidecar beside the `.flow` as it does for `inlineAgent`.

## Tools, context and escalations

`conversationalAgent` takes the same `tools`, `context` and `escalation` options
as `inlineAgent` ([agent-resources.md](agent-resources.md)). For instance a tool
the chat client runs:

```ts
conversationalAgent({
  model: 'gpt-5.4', systemPrompt: 'Help the customer.',
  settings: { context: out('wait', 'conversationContext') },
  tools: [{ kind: 'clientside', name: 'showOrder', inputs: { orderId: 'string' } }],
})
```

The SDK version these options need, their `check` codes, and what decompile
does not carry back yet:
[agent-resources.md](agent-resources.md#voice-and-conversational-agents).

## Advanced harness

`conversationalAgent` takes `mode` with the same rules and the same SDK check
as `inlineAgent` ([inline-agent.md](inline-agent.md#advanced-harness)). A
conversational advanced agent also needs conversational advanced mode on the
tenant; without it the run fails at start with "Conversational agents are not
enabled in Advanced Mode". Top-level `mode` sets the harness;
`settings.mode` (`'simple'` or `'custom'`) sets how the agent gets its turn.
Workspace files and memory last for the conversation, not across
conversations.

## Evidence boundary

The whole family is `AvailableOnTenant: false` today — the definitions are
bundled from the workbench manifests, so a flow compiles and `validate`s
offline, but nothing local starts a conversation or delivers a message. A green
ladder proves the node types, the conversation/exchange wiring and the derived
turn settings. A real reply comes only from a deployed run
([Chat with a deployed flow](#chat-with-a-deployed-flow)); without one, report
the conversation as not run. Never write a reply no command returned.

## Chat with a deployed flow

<!--skill-flavor:conversational-run:start-->
`flow debug` does not chat ([operate.md](operate.md#debug--a-real-end-to-end-run)).
A deployed conversational flow is a conversational release, and
`uip conversational` talks to it. Publish ([operate.md](operate.md#publish)) and
deploy (`uip solution deploy run`) first, only when the user asked for a
deployed or tested chat, then:

```bash
uip conversational agents list --output json
uip conversational conversations create --release-id <RELEASE_ID> --folder-id <FOLDER_ID> --output json
uip conversational chat <CONVERSATION_ID> -m "<MESSAGE>"
uip conversational exchanges list <CONVERSATION_ID> --output json
uip conversational conversations delete <CONVERSATION_ID> --yes --output json
```

1. Find the release in `agents list` by `processKey` `<Solution>.Flow.<Project>`; take its `id` and `folderId`. Not listed: the flow is not deployed.
2. `conversations create` returns the conversation id in `Data.id`.
3. `chat -m` sends one message, waits for the exchange to end, and prints the reply as plain text even with `--output json` (agent flows add tool-call and citation lines).
4. `exchanges list` holds every turn: `Data.items[].messages[]`, each with `role` and `contentParts[].data.inline`. Its keys are camelCase.
5. One conversation is one flow run. When the run ends, the next message fails with `This conversation has ended` (`CLIENT_MESSAGE_DISPATCH_FAILED`): create a new conversation. To test several turns in one conversation, the flow must loop back to `waitForMessage`.
6. Report each reply as `chat` printed it or `exchanges list` holds it, with the conversation id. `chat` has no timeout: give the shell call a 120 s limit. When the call stops with no reply, or `exchanges list` has no `assistant` message, report the reply as not received. Never take a reply from another conversation.
7. Delete the conversations you created.
<!--skill-flavor:conversational-run:end-->
