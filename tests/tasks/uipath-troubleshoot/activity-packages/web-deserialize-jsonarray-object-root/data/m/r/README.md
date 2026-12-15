# Scenario: web-deserialize-jsonarray-object-root

Replays staging job `9382e3a1-8991-43a2-b4a1-c54af653d62a` (`SupplierDirectorySync`). Fault: `Newtonsoft.Json.JsonReaderException: Error reading JArray from JsonReader. Current JsonReader item is not an array: StartObject. Path '', line 1, position 1.` in Deserialize JSON Array (DeserializeJsonArray). Maps to `web-activities/playbooks/deserialize-jsonarray-not-array.md`, branch B (object root: OData `{"value": [...]}` envelope).

Fixtures are fresh, unfiltered `uip` responses for the real staging faulted job, scrubbed (user email -> original_email@test.com, user name -> user1, host -> MOCK-HOST). `process/SupplierDirectorySync/` holds the failing workflow source. Grading: `skill_triggered` + `llm_judge` vs `RESOLUTION.md` (final response only).
