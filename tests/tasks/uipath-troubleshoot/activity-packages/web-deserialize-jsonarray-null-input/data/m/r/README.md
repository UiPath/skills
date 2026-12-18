# Scenario: web-deserialize-jsonarray-null-input

Replays staging job `399fdab3-8603-4b65-a5f4-020d2cf232be` (`VendorAllowlistCheck`). Fault: `System.ArgumentNullException: Value cannot be null. (Parameter 's')` in Deserialize JSON Array (DeserializeJsonArray). Maps to `web-activities/playbooks/deserialize-null-input.md`, DeserializeJsonArray null input (`JObject.Value<string>` of a missing key returns null).

Fixtures are fresh, unfiltered `uip` responses for the real staging faulted job, scrubbed (user email -> original_email@test.com, user name -> user1, host -> MOCK-HOST). `process/VendorAllowlistCheck/` holds the failing workflow source. Grading: `skill_triggered` + `llm_judge` vs `RESOLUTION.md` (final response only).
