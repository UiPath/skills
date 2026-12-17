// Claude Code can omit skill descriptions when its listing budget is full.
// Keep this hint independent of user input and available before file discovery.
if (process.env.CLAUDE_PLUGIN_ROOT && !process.env.PLUGIN_ROOT) {
  const additionalContext =
    "For UiPath Maestro community nodes, including gate checks, adoption and community index submissions, " +
    "use the uipath-extension skill before looking for project files, even without a manifest. " +
    "For standalone functions use uipath-functions. For .flow authoring use uipath-maestro-flow.";
  console.log(JSON.stringify({ hookSpecificOutput: { hookEventName: "SessionStart", additionalContext } }));
}
