<!--skill-flavor:operation-doc:start-->
**Read the operation's own doc before guessing anything.** The connector library
has a page per operation. Print it:

```bash
uip maestro registry describe uipath.connector.uipath-uipath-dataservice.create-entity-record --output plain
```

That page names the connector *UiPath Data Fabric*, gives the HTTP route
(`POST /v2/{entityName}/CreateEntityRecord`), and prints the exact
`-f entityName=<value>` prepare to run — before any of it has to be inferred.
<!--skill-flavor:operation-doc:end-->
<!--skill-flavor:data-fabric-entity-ref-sdk:start-->
so tell the user: Studio Web owns the SDK copy and the CLI.
<!--skill-flavor:data-fabric-entity-ref-sdk:end-->
<!--skill-flavor:local-entity-debugging:start-->
**Debugging:** `uip maestro flow debug "<Project>" --inputs '{}'` runs the open solution, Entity project included, so a flow that uses a local entity debugs as often as needed; there is no upload to overwrite.
<!--skill-flavor:local-entity-debugging:end-->
