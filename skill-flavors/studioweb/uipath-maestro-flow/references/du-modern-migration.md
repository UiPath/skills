<!--skill-flavor:du-modern-definition-file:start-->
```bash
uip ixp modern-projects get-taxonomy "<PROJECT>" --output json
```

Run it without `--output-file` and read the definition from `Data`: a file written under `/solution` joins the open solution, and nothing there can be deleted.
<!--skill-flavor:du-modern-definition-file:end-->

<!--skill-flavor:du-modern-another-tenant:start-->
Studio Web reads the tenant the user has open: tell the user to open the solution in Studio Web on the tenant that holds the project, and ask again there.
<!--skill-flavor:du-modern-another-tenant:end-->

<!--skill-flavor:du-modern-target-flow:start-->
Build in the target `.flow` that [SKILL.md, Project layout](../SKILL.md#project-layout) chooses in the open solution, through its decompile round trip ([Lifecycle](../SKILL.md#lifecycle)). Never create a solution, and create a Flow project only when the user asks for one.
<!--skill-flavor:du-modern-target-flow:end-->
