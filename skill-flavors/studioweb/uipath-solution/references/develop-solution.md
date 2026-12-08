<!--skill-flavor:step-create-solution:start-->
## Step 1: The Open Solution

Studio Web works on one open solution, scaffolded as the workspace root (`/solution`). While it is open, do not create another: all projects live inside it.

When no solution is open, create one with `uip solution init`, or find an existing one with `uip solution list --search` and open it with `uip solution open` ([SKILL.md § When No Solution Is Open](../SKILL.md#when-no-solution-is-open)).
<!--skill-flavor:step-create-solution:end-->

<!--skill-flavor:create-project-from-root:start-->
<!--skill-flavor:create-project-from-root:end-->

<!--skill-flavor:coded-project-declarations:start-->
In Studio Web, write the declaration by hand, then add the resource with `uip solution resources add` as above; here it writes the open solution's Resources panel. Do both: an undeclared resource leaves the code without a binding, and a resource missing from the solution stays unresolved at deploy.
<!--skill-flavor:coded-project-declarations:end-->

<!--skill-flavor:tenant-df-rpa:start-->
RPA (XAML) workflows use strongly-typed DataService activities. `uip rpa` has no entity commands in Studio Web: choosing the entity in the activity's Entity property in the designer, with Entity Scope `Tenant`, installs it into the project, and Data manager → Entities lists it. Studio Web builds the generated types into the package when it publishes the solution; the deployed process reads the tenant entity.
<!--skill-flavor:tenant-df-rpa:end-->

<!--skill-flavor:e2e-lead-in:start-->
Add two projects to the open solution, sync resources, and verify:
<!--skill-flavor:e2e-lead-in:end-->

<!--skill-flavor:e2e-create-and-add:start-->
```bash
# Projects are created with `uip <family> init <Name>` and registered
# automatically; resources stay in sync in the host (`resources refresh`
# is Node-CLI-only). Verify from /solution:
<!--skill-flavor:e2e-create-and-add:end-->

<!--skill-flavor:upload-as-new:start-->
<!--skill-flavor:upload-as-new:end-->

<!--skill-flavor:cheat-create-row:start-->
<!--skill-flavor:cheat-create-row:end-->

<!--skill-flavor:bundle-version-discovery:start-->
2. Use a selector supplied by the user. Bundle version history is unavailable in the browser CLI; ask the user for a selector if an explicit version is needed and unknown.
<!--skill-flavor:bundle-version-discovery:end-->

<!--skill-flavor:bundle-local-content:start-->
Studio Web receives a snapshot. To author a new knowledge bundle from files, use the full CLI with the local solution, keep the editable directory there and deploy the package with the bundle unlinked. The browser has no copy of that directory.
<!--skill-flavor:bundle-local-content:end-->
