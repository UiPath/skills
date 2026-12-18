# Scenario: web-deserialize-json-expression-null

Replays staging job `9c79523f-15c8-4336-b6e4-6b4f14828420` (`ShipmentTracking`). Fault: `System.NullReferenceException: Object reference not set to an instance of an object.` in the Deserialize JSON input expression. Maps to `web-activities/playbooks/deserialize-null-input.md` (null object in the input expression).

Fixtures are fresh, unfiltered `uip` responses for the real staging faulted job, scrubbed (user email -> original_email@test.com, user name -> user1, host -> MOCK-HOST). `process/ShipmentTracking/` holds the failing workflow source. Grading: `skill_triggered` + `llm_judge` vs `RESOLUTION.md` (final response only).
