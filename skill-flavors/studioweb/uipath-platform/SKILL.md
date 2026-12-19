<!--skill-flavor:headless-sign-in-1:start-->
<!--skill-flavor:headless-sign-in-1:end-->

<!--skill-flavor:freeze-critical-rule:start-->
<!--skill-flavor:freeze-critical-rule:end-->

<!--skill-flavor:freeze-bootstrap:start-->
<!--skill-flavor:freeze-bootstrap:end-->

<!--skill-flavor:df-local-entities-surface:start-->
  - **Solution entities** — `uip df entities <verb> --local` authors an entity into the open solution instead of in Data Fabric; it becomes a real entity at deploy. In Studio Web it is the default for entity work in a solution that has an Entity project, or one the user is building; Data Fabric (tenant level or a folder) stays right for an entity the user explicitly wants there. Same field types as Data Fabric entities; `RELATIONSHIP` and `CHOICE_SET_*` fields name their target (`referenceEntityName`, `choiceSetName`) rather than its id, and only `--local` accepts those keys. See [`solution-entities.md`](references/data-fabric/solution-entities.md).
<!--skill-flavor:df-local-entities-surface:end-->

<!--skill-flavor:freeze-step0-install:start-->
If the command is missing, do not install one: in Studio Web the host bundles the CLI. Report the error to the user and stop.
<!--skill-flavor:freeze-step0-install:end-->

<!--skill-flavor:freeze-nav-row:start-->
<!--skill-flavor:freeze-nav-row:end-->

<!--skill-flavor:solutions-index-row:start-->
- **[Solutions](/uipath:uipath-solution)** — Solution lifecycle (`uip solution publish`; in Studio Web the solution is the open one — `pack`/`upload`/`deploy` run in the Node CLI only)
<!--skill-flavor:solutions-index-row:end-->
