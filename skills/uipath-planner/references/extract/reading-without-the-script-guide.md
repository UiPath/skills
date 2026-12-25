# Reading a Source Without the Script

Read when `source-reading.mjs` does not run on this host ([extract-guide.md](extract-guide.md) Step 2). What the script does is then the agent's work:

1. **Before reading,** list what the inventory would print: the projects, the entry points, the workflows none of them reaches, the calls whose workflow is missing or computed. **Order:** the project's activity defaults (`.settings/Release/`), then the workflows in call order from each entry point, then every other file. Each step's file and lines go into the Source Map.
2. **Left out:** what [uipath-source-guide.md § Reading the Project](uipath-source-guide.md) lists as no behaviour. `.objects/` gives names only, each node's `.metadata`.
3. **A connector activity's `Configuration="H4sI…"`** is base64 of gzipped JSON that names its connector, object, operation and path: decode it, or mark the step `*[Inferred]*`.
4. **No `{@…}` reference is written** (Step 8), since nothing removes them.
5. **In place of `trace`** (Step 11), a fresh agent, or this session without one, reads each object again beside the genome for every condition, value, default and text the genome lacks or misstates. A file search checks that every path of a step table exists and that every entry point, public library workflow and registered test case is named (Step 9).
6. **In place of `close`** (Step 12), [SKILL.md § Check](../../SKILL.md#check).
7. **The closing message** says that the script did not run.
