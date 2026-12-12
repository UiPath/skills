<!--skill-flavor:connection-create:start-->
When no row has `State: Enabled`, ask the user to create the connection through Studio Web. After they confirm it is created, hand back to the flow project to bind the connection with `uip maestro registry prepare <CONNECTOR_KEY> --action <ACTION>`, using the action the flow uses. If no flow project is available, report that binding is still needed.

If the user does not create it, no reply arrives, or the run is non-interactive, stop connection setup and report the flow as `not runnable yet` with `Needs: a <CONNECTOR> connection`. Keep the connector node; a missing connection is never a reason to replace it with `http()`.
<!--skill-flavor:connection-create:end-->
