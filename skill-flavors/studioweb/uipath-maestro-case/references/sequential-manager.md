<!--skill-flavor:sequential-sdk:start-->
The SDK is built into this host; there is no `npm`. An SDK that lacks these
calls fails to type-check them: report the SDK version under `Needs:`, and do
not try to install one.
<!--skill-flavor:sequential-sdk:end-->
<!--skill-flavor:sequential-queue:start-->
This host has no queue command: `uip maestro case instances` commands answer
400 or 404 for a debug run here. Tell the user to read the queue in the
Designer's Case Manager queue tab, and to clear it there. Never clear a queue
on the user's behalf. The mode stays under `Unverified:` in the final report
until the user confirms `Mode` and `EffectiveMode` read `sequential` in that
tab.
<!--skill-flavor:sequential-queue:end-->
