<!--skill-flavor:generic-event-import:start-->
import { RecordCreated, RecordUpdated } from './connectors-local/uipath-salesforce-sfdc.ts';
<!--skill-flavor:generic-event-import:end-->
<!--skill-flavor:event-debug-readback:start-->
Read the trigger's output from the trigger element in `Execution trace`.

For a `waitForEvent` step the reply has no instance id. Before the run, ask as in step 1 and tell the user to cause the event as soon as the run starts. Then run the debug with `--timeout 130`.
<!--skill-flavor:event-debug-readback:end-->
