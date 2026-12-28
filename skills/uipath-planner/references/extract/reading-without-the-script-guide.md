# Reading a Source Without the Script

Read when `source-reading.mjs` does not run on this host ([extract-guide.md](extract-guide.md) Step 2, or [rebuild-extraction-guide.md](rebuild-extraction-guide.md) Step 1). What the script does is then the agent's work; the steps named below are the first guide's:

1. **Before reading,** list what the inventory would print: the projects, the entry points, the workflows none of them reaches, the calls whose workflow is missing or computed. **Order:** the project's activity defaults (`.settings/Release/`), then the workflows in call order from each entry point, then every other file. Each step's file and lines go into the Source Map.
2. **Left out:** what [uipath-source-guide.md § Reading the Project](uipath-source-guide.md) lists as no behaviour, and the folders `.local/`, `.storage/`, `.tmh/`, `.screenshots/`, `.project/`, `node_modules/`, `dist/`, `.venv/`, `__pycache__/`, `userProfile/`, `bin/`, `obj/` and `Exceptions_Screenshots/`. `.objects/` gives names only, each node's `.metadata`.
3. **Read a `.xaml` through this filter,** since designer data and a connector's cached schemas can fill most of it. It keeps every activity, property, annotation and expression:

   ```bash
   sed -E -e ':a;/<(TextExpression\.(Namespaces|References)ForImplementation|sap:WorkflowViewStateService\.ViewState|sap2010:WorkflowViewState\.ViewStateManager|[a-z]+:BusinessEntity\.(SearchableFields|EntityMetadata)|[a-z]+:OperationEntityField\.EnumValues)>/{/<\/(TextExpression\.(Namespaces|References)ForImplementation|sap:WorkflowViewStateService\.ViewState|sap2010:WorkflowViewState\.ViewStateManager|[a-z]+:BusinessEntity\.(SearchableFields|EntityMetadata)|[a-z]+:OperationEntityField\.EnumValues)>/d;N;ba' -e '}' -e '/^ *<[a-z]+:OperationEntityField [^>]*\/> *$/d' -e 's/ sap:VirtualizedContainerService\.HintSize="[^"]*"//g' "<XAML_FILE>"
   ```

4. **A connector activity's `Configuration="H4sI…"`** is base64 of gzipped JSON that names its connector, object, operation and path: decode it, or mark the step `*[Inferred]*`.
5. **No `{@…}` reference is written** (Step 8), since nothing removes them.
6. **In place of `trace`** (Step 11), a fresh agent, or this session without one, reads each object again beside the genome for every condition, value, default and text the genome lacks or misstates. A file search checks that every path of a step table exists and that every entry point, public library workflow and registered test case is named (Step 9).
7. **In place of `close`** (Step 12), [SKILL.md § Check](../../SKILL.md#check).
8. **The closing message** says that the script did not run.
