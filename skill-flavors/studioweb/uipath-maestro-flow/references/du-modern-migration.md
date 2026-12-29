<!--skill-flavor:du-modern-upload-step:start-->
8. **Nothing to upload:** the flow is already in the solution open in Studio Web. Never run `uip solution upload`.
<!--skill-flavor:du-modern-upload-step:end-->

<!--skill-flavor:du-modern-definition-file:start-->
```bash
uip du projects get-taxonomy "<PROJECT>" --output json
```

Run it without `--output-file` and read the definition from `Data`: a file written under `/solution` joins the open solution, and nothing there can be deleted. Several document types: run it once per chosen type.
<!--skill-flavor:du-modern-definition-file:end-->

<!--skill-flavor:du-modern-target-flow:start-->
Build in the target `.flow` that [SKILL.md, Project layout](../SKILL.md#project-layout) chooses in the open solution, through its decompile round trip ([Lifecycle](../SKILL.md#lifecycle)), also when the user names the flow, existing or new: a new flow's name becomes a file name only where those rules say. Never create a solution, and create a Flow project only when the user asks for one.
<!--skill-flavor:du-modern-target-flow:end-->

<!--skill-flavor:du-modern-another-tenant:start-->
| `not_supported` | Stop: this tenant does not serve the DU API. Tell the user to open the solution in Studio Web on the tenant that holds the project, and ask again there. |
<!--skill-flavor:du-modern-another-tenant:end-->

<!--skill-flavor:du-modern-tool-install:start-->
<!--skill-flavor:du-modern-tool-install:end-->

<!--skill-flavor:du-modern-report-status:start-->
`<STUDIO_WEB_STATUS>` is `The flow is in the solution open in Studio Web.`
<!--skill-flavor:du-modern-report-status:end-->
