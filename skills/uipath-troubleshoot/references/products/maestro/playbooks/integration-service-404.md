---
confidence: medium
---

# Integration Service Failure (404)

## Context

What this looks like:
- HTTP 404 from an Integration Service call
- Maestro incident code `102001`
- Error message: `Request to Integration Services failed with status code '404'`
- Sometimes seen with a related text like `Invalid Element Instance Id provided.` or `Missing instance` (Data Fabric writes, or a connection looked up in the wrong folder)

What can cause it:
- Connector or action was deleted/renamed since publish
- Integration Service connection expired or was removed
- Tenant doesn't have Integration Service enabled (**Admin > Tenant > Services**)
- Webhook config references a non-existent object on the external side
- Stale folder key baked into a cross-imported solution - discriminator: failure started right after a solution import AND the incident's `folderKey` does not exist in the destination tenant. Same root cause as [folder-not-accessible](folder-not-accessible.md) (`#1100`); that playbook owns the diagnosis and fix - continue there
- The connection is healthy, but the deployed process stores another folder for it - discriminator: `Missing instance <connection-id>` for a connection that exists, and the folder in the message is not the connection's folder. Seen on a process that a solution upgrade added over a linked connection
- For Data Fabric writes: missing instance, folder, or tenant permission on the target

What to look for:
- The connector name and action attempted — Variables API + element executions
- Whether the failure started right after a solution import or connector rename
- Connection state in the IS UI

## Investigation

> Substitute `<type>` with `bpmn`, `flow`, or `case` per the [Maestro investigation guide](../investigation_guide.md) § Determine the Maestro process type.


1. Get the incident: `uip maestro <type> instance incidents <instance-id> -f <folder-key> --output json`
2. Identify the failing connector activity: `uip maestro <type> instance element-executions <instance-id> -f <folder-key> --output json`
3. Check the IS connection: Orchestrator UI → **Integration Service > Connections** — verify exists, not expired
4. Find the process `Key`: `uip or processes list --folder-key <folder-key> --output json`. Run `uip or processes resources <process-key-guid> --output json`. On the `Connection` row with `IsOverwritten: true`, compare `OverwriteProperties.folderKey` with `FolderKey` for the same connection `Id` in `uip is connections list --all-folders --output json`. `ValidationResult: Success` does not rule out a difference
5. Confirm IS is enabled on the tenant
6. For Data Fabric writes, verify the target entity/instance exists in the destination folder and the robot has permission

## Resolution

- **If connection expired:** re-authenticate; re-publish, if needed, is a later decision
- **If connector deleted/renamed:** re-create the activity against the current connector; it takes effect on the next publish, which is a later decision
- **If IS not enabled on the tenant:** enable via **Admin > Tenant > Services**
- **If webhook config stale:** regenerate the webhook URL and update the external system
- **If stale folder key from cross-import:** fix per [folder-not-accessible](folder-not-accessible.md) - it owns the bindings update; deploy stays a later decision
- **If the process stores the wrong folder for the connection:** select the connection again on the process in Orchestrator, then repeat the comparison before the next run. A successful `solution deploy upgrade --config-file` that links the same connection can leave the folder as it was
- **If Data Fabric target missing:** create the entity/instance in the destination folder, or fix the binding

## Notes

- This error is **Not Troubleshootable** from PIMS API alone — incident lacks the connector name, connection ID, and action attempted. Expect to ask the user for the failing element name; planned enrichment in incident data would move this to "Full"

## References

- [Forum: IS resource not found in Community Cloud](https://forum.uipath.com/t/persistent-integration-services-resource-not-found-error-in-community-cloud/5712850)
- [Docs: Connections Troubleshooting](https://docs.uipath.com/integration-service/automation-cloud/latest/user-guide/connections-troubleshooting)
