<!--skill-flavor:field-reference:start-->
Studio Web has no `markdownPath` file to read. Get the operation's field reference with `uip maestro registry describe <nodeType> --output plain` (add `--object <OBJECT>` for a generic operation such as `get-record`) rather than guessing input names.
<!--skill-flavor:field-reference:end-->

<!--skill-flavor:library-pull:start-->
In Studio Web on cloud the library of the session is always loaded: `uip maestro registry pull` has no effect.
With no session library (Automation Suite), `check` and `compile` fetch a missing operation through `uip` themselves, so re-run `check`.
<!--skill-flavor:library-pull:end-->

<!--skill-flavor:package-metadata-row:start-->
| package metadata | `entry-points.json`, `operate.json`, `package-descriptor.json` | the same `refresh`. Studio Web has no `uip solution resources refresh`: add each connection and called process with `uip solution resources add` ([Validation loop](../SKILL.md#validation-loop)) |
<!--skill-flavor:package-metadata-row:end-->

<!--skill-flavor:prepare-live:start-->
**`prepare` is a live call.** It reads through a real connection, so it needs a connection on the tenant (you are already signed in). Run it when `check` asks for it, not speculatively.
<!--skill-flavor:prepare-live:end-->

<!--skill-flavor:sdk-event-entity:start-->
  Studio Web ships its own SDK. Write the `parameters` form above and compile: when the event's `folderEntityName` reads `=bindings.<id>`, this build writes the picker. When it holds the object itself, the build predates 6.127.0: write the folder entity as `entity: { name, folder: '<FOLDER_PATH>' }` (6.123.0 to 6.126.x) and compile again. When `check` then reports `TS2353` on `entity`, the build predates 6.123.0: run `uip maestro bpmn registry get <SERVICE_TYPE> --object-name EntityTriggers_V3 --operation <OPERATION> --connection-id <CONNECTION_ID> --input-details '{"queryParameters":{"entityScope":"folder","folderEntityName":"<ENTITY_NAME>"}}' --solution-folder <SOLUTION_DIR> --output json`, where `<SERVICE_TYPE>` is `Intsvc.EventTrigger` for `.eventTrigger()` (a start event) and `Intsvc.WaitForEvent` for `.waitForEvent()` (a receive task, which resumes the waiting instance; never author it as a start event). Then author `.activity(<ID>, '<SERVICE_TYPE>', { contextRows, inputs, outputRows, contextVerbatim: true })` from the `<uipath:context>`, input and output rows of `Data.V2.ElementXml`, and one `.binding(<BINDING_ID>, { resource, propertyAttribute, resourceKey, value })` per `Data.V2.RootBindings` row. Follow `Data.V2.Instructions` for the `{{VAR_ID}}` tokens. `examples/InvoiceApproval.bpmn.ts` (`Event_CiykXe`) shows only the `.activity()` wrapper; the rows come from `Data.V2`. `<OPERATION>` is `UPDATED_V3` or `CREATED_V3`. If `registry get` fails too, tell the user that this build cannot write the picker. Never the literal `filter`.
<!--skill-flavor:sdk-event-entity:end-->
