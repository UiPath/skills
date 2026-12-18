# Scenario: web-deserialize-jsonarray-empty-input

Replays staging job `b7d9a353-2649-4ced-ae3f-9748ca26fee9` (`OrderLinesImport`). Fault: `Newtonsoft.Json.JsonReaderException: Error reading JArray from JsonReader. Path '', line 0, position 0.` in Deserialize JSON Array (DeserializeJsonArray). Maps to `web-activities/playbooks/deserialize-jsonarray-not-array.md`, branch A (empty input: order SO-10483 has `"lines": ""`).

Fixtures are fresh, unfiltered `uip` responses for the real staging faulted job, scrubbed (user email -> original_email@test.com, user name -> user1, host -> MOCK-HOST). `process/OrderLinesImport/` holds the failing workflow source. Grading: `skill_triggered` + `llm_judge` vs `RESOLUTION.md` (final response only).
