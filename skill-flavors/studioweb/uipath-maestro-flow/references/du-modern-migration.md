<!--skill-flavor:du-modern-commands-upload:start-->
<!--skill-flavor:du-modern-commands-upload:end-->

<!--skill-flavor:du-modern-upload-request:start-->
<!--skill-flavor:du-modern-upload-request:end-->

<!--skill-flavor:du-modern-one-write:start-->
<!--skill-flavor:du-modern-one-write:end-->

<!--skill-flavor:du-modern-definition-file:start-->
```bash
uip du projects get-taxonomy "<PROJECT>" --output json
```

Run it without `--output-file` and read the definition from `Data`: a file written under `/solution` joins the open solution, and nothing there can be deleted. When `get` lists more than one document type, do not print the whole definition: run the command once per type, adding `--document-type "<DOCUMENT_TYPE>"`.
<!--skill-flavor:du-modern-definition-file:end-->

<!--skill-flavor:du-modern-tool-install:start-->
<!--skill-flavor:du-modern-tool-install:end-->

<!--skill-flavor:du-modern-another-tenant:start-->
Studio Web reads the tenant the user has open: tell the user to open the solution in Studio Web on the tenant that holds the project, and ask again there.
<!--skill-flavor:du-modern-another-tenant:end-->

<!--skill-flavor:du-modern-target-flow:start-->
Build in the target `.flow` that [SKILL.md, Project layout](../SKILL.md#project-layout) chooses in the open solution, through its decompile round trip ([Lifecycle](../SKILL.md#lifecycle)), also when the user names the flow, existing or new: a new flow's name becomes a file name only where those rules say. Never create a solution, and create a Flow project only when the user asks for one.
<!--skill-flavor:du-modern-target-flow:end-->

<!--skill-flavor:du-modern-upload-step:start-->
7. **Nothing to upload:** the flow is already in the solution open in Studio Web. Never run `uip solution upload`.
<!--skill-flavor:du-modern-upload-step:end-->

<!--skill-flavor:du-modern-report-link:start-->
<!--skill-flavor:du-modern-report-link:end-->

<!--skill-flavor:du-modern-report-name:start-->
<!--skill-flavor:du-modern-report-name:end-->

<!--skill-flavor:du-modern-report-upload:start-->
<!--skill-flavor:du-modern-report-upload:end-->

<!--skill-flavor:du-modern-upload-anti-patterns:start-->
<!--skill-flavor:du-modern-upload-anti-patterns:end-->
