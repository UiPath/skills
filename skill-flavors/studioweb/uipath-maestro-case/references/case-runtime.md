<!--skill-flavor:bindings-refresh:start-->
  `bindings_v2.json`. Studio Web has no `uip solution resources refresh`: add
  each connection the solution does not list with `uip solution resources add`
  (the [Validation loop](../SKILL.md#validation-loop)).
<!--skill-flavor:bindings-refresh:end-->

<!--skill-flavor:orphan-cleanup:start-->
- Compiling does not remove solution resources. After removing or repointing a
  resource-bound task, list local solution resources with `uip solution
  resources list --source local --output json`. Studio Web has no `uip solution
  resources remove`: name each orphaned process or app the list still shows,
  with its listed key, and ask the user to remove it from the solution in
  Studio Web. Never name the Case project's own process/package pair, or a
  package entry.
<!--skill-flavor:orphan-cleanup:end-->

<!--skill-flavor:docextraction-refresh:start-->
<!--skill-flavor:docextraction-refresh:end-->

<!--skill-flavor:task-exit-upgrade:start-->
  Studio Web owns both copies. When either is behind, this Studio Web build
  does not support task exit rules yet: tell the user. Do not author the rule
  there, and never write a different rule in its place. Keep a `task-exited`
  rule that the plan already has.
<!--skill-flavor:task-exit-upgrade:end-->

<!--skill-flavor:df-entity-sdk:start-->
  - **Version:** needs `@uipath/maestro-builder-sdk` 6.127.0 or later. Studio
    Web owns the SDK copy. Write the resource form and compile: when the picker
    field reads `=bindings.<id>` and the root bindings hold its `entity` name
    and folder pair, this build writes the picker. When the field holds the
    object itself, the build predates 6.127.0: tell the user that it cannot
    write a folder entity's picker and to pick the entity in the designer, and
    never switch a folder entity to a tenant one. Tenant fields need no
    upgrade.
<!--skill-flavor:df-entity-sdk:end-->

<!--skill-flavor:docextraction-declare:start-->
  After discovery, add the deployment to the solution:
  `uip solution resources add --source remote --kind IxpDeployment
  --name "<DeploymentTitle>" --folder-path "<Folder>" --output json`
<!--skill-flavor:docextraction-declare:end-->
