# Chat with a Deployed Conversational Agent

Smoke-test or use a conversational agent that is already deployed to Orchestrator: open a conversation, send messages, read the replies, rate them. `uip agent debug` does not support conversational agents, so this is the way to run one from the terminal.

<!--skill-flavor:conversational-agent-run:start-->
**Before you start:** each message runs the deployed agent for real, with its tools and its model cost. Do it when the user asked to test, run or chat with the agent. Not deployed yet: deploy the solution first ([project-lifecycle.md](project-lifecycle.md)), with the user's consent.

## Run a conversation

```bash
uip conversational agents list --output json
uip conversational conversations create --release-id <RELEASE_ID> --folder-id <FOLDER_ID> --label "<LABEL>" --output json
uip conversational chat <CONVERSATION_ID> -m "<MESSAGE>"
uip conversational exchanges list <CONVERSATION_ID> --output json
```

1. **Find the agent** in `agents list` by `processKey`, which is `<SOLUTION_NAME>.Agent.<AGENT_NAME>`. Take its `id` (the release ID) and its numeric `folderId`. Not listed: it is not deployed, or the user has no access to its folder.
2. **Create one conversation**; its ID is `Data.id`. For an agent with an `inputSchema`, pass the values with `--agent-input '<JSON>'`.
3. **Send each message with `chat -m`**, always to the same conversation ID: the agent remembers the earlier turns. Without `-m` the command needs an interactive terminal.
4. **Read the reply** that `chat` prints. It is plain text even with `--output json`, with a `[Tool call: <NAME>]` line per tool. For JSON, use `exchanges list`: each item of `Data.items[]` is one turn, newest first, with an `exchangeId` and `messages[]`. The reply is the message with `role: "assistant"`, in `contentParts[].data.inline`; its `toolCalls[]` shows the tools it ran.

`Data` keys of `uip conversational` are camelCase. `chat` has no timeout, so give the shell call a limit, such as 120 seconds. Report only replies a command returned: when `exchanges list` has no `assistant` message for a turn, the agent did not reply.

`chat` sends text only. It cannot send a file, not even one stored with `conversations attachments upload`. Test file input in Studio Web.

## Rate a reply

```bash
uip conversational exchanges feedback <CONVERSATION_ID> <EXCHANGE_ID> --rating <positive|negative> --comment "<COMMENT>" --output json
```

Take the `exchangeId` of the turn from `exchanges list`. Do not use `uip traces feedback` for a conversation turn.

## Find and delete conversations

```bash
uip conversational conversations list --agent-id <RELEASE_ID> --limit 10 --output json
uip conversational conversations delete <CONVERSATION_ID> --yes --output json
```

Delete only the conversations you created for the test. Deleting cannot be undone, so confirm any other conversation with the user first.

## When it fails

`chat` fails with `CLIENT_MESSAGE_DISPATCH_FAILED` when the agent's job cannot start. The message is the same for every cause, so check each one and tell the user which is missing:

| Prerequisite | Check |
|---|---|
| The agent's folder has a serverless runtime | `uip or folders runtimes --folder-path "<FOLDER_PATH>" --output json`, with the folder the solution was deployed to: `Serverless` has a `Total` above 0 |
| Personal automations are enabled for the user | `uip or users current --output json` for the `Key`, then `uip or users get <KEY> --all-fields --output json`: `MayHaveUserSession` is true and `RobotProvision` is set |
| Agents are allowed in the AI Trust Layer policies | No check in these commands. Ask the user's admin |

`conversations create` can fail with HTTP 409 and still save the conversation. Before you retry, look for it with `conversations list --agent-id <RELEASE_ID>`.
<!--skill-flavor:conversational-agent-run:end-->
