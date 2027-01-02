<!--skill-flavor:host-scope:start-->
## Studio Web Command Scope

**The `uip extension` tool is not available in Studio Web.** The browser bundle does not ship it and the host intercepts none of its verbs, so `init`, `validate`, `upload` and `submit` all fail here. The tool also needs a local function project, `uip function new`, a login on a developer machine, and the `gh` CLI for `submit`, and none of those exist in the browser.

Use a developer machine with `uip` installed for extension authoring, validation, upload and job execution. In Studio Web, you can read project files or explain a gate report. For a release check in Studio Web, use only the folder-scoped `uip or processes list` or `uip or processes get` reads.

<!--skill-flavor:host-scope:end-->
