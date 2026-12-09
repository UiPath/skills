<!--skill-flavor:escalation-sdk-version:start-->
**Needs an SDK whose `dist/api-index.md` lists `EscalationMemory`.** Check that
`dist/api-index.md` of the SDK that Studio Web ships lists it. If not, give only
`name`, `description`, `app: { key, name, folderPath, inputs, outputs }` or a
quick form's `fields`, email-string `recipients`, string `outcomes`,
`taskTitle`, `priority` and `labels`: an older SDK accepts the other options
with no finding but compiles them wrong (the action app at 1.1, `memory`
dropped, typed recipients written wrong, a `{ name, then }` outcome as
`[object Object]`). Tell the user: Studio Web owns the SDK copy.
<!--skill-flavor:escalation-sdk-version:end-->

<!--skill-flavor:voice-conversational-resources-sdk-version:start-->
**Needs `@uipath/maestro-builder-sdk` 6.88.2 or later.** Studio Web ships its
own SDK: check that `grep -rlw AgentResources` on that SDK's `dist` finds a file.
If not, do not give these options: an older SDK accepts them with no finding and
compiles the agent with no tool, context or escalation nodes.
<!--skill-flavor:voice-conversational-resources-sdk-version:end-->
