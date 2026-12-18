# Scenario: web-deserialize-json-double-encoded

Replays staging job `4293e1af-77eb-4a0c-8c57-74cc70f1d8fb` (`CustomerProfileSync`). Fault: `Newtonsoft.Json.JsonSerializationException: Deserialized JSON type 'Newtonsoft.Json.Linq.JValue' is not compatible with expected type 'Newtonsoft.Json.Linq.JObject'.` in Deserialize JSON (DeserializeJson). Maps to `web-activities/playbooks/deserialize-type-mismatch.md` (branch A - JSON encoded twice).

Fixtures are fresh, unfiltered `uip` responses for the real staging faulted job, scrubbed (user email -> original_email@test.com, user name -> user1, host -> MOCK-HOST). `process/CustomerProfileSync/` holds the failing workflow source. Grading: `skill_triggered` + `llm_judge` vs `RESOLUTION.md` (final response only).
