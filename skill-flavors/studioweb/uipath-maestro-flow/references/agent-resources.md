<!--skill-flavor:voice-conversational-resources-sdk-version:start-->
**Needs `@uipath/maestro-builder-sdk` 6.88.2 or later.** Studio Web ships its
own SDK: check that `grep -rlw AgentResources` on that SDK's `dist` finds a file.
If not, do not give these options: an older SDK accepts them with no finding and
compiles the agent with no tool, context or escalation nodes.
<!--skill-flavor:voice-conversational-resources-sdk-version:end-->

<!--skill-flavor:memory-space-declare:start-->
uip solution resources add --source remote --kind MemorySpace --name "<MEMORY_SPACE_NAME>" \
  --folder-path "<MEMORY_SPACE_FOLDER>" --solution-folder "<Solution>" --output json
<!--skill-flavor:memory-space-declare:end-->
