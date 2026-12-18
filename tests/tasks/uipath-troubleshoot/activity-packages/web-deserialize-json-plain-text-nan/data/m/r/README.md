# Scenario: web-deserialize-json-plain-text-nan

Replays staging job `1f624cf3-5b0c-4a1e-943a-079dc1c766ec` (`InvoiceStatusCheck`). Fault: `Newtonsoft.Json.JsonReaderException: Error parsing NaN value. Path '', line 1, position 1.` in Deserialize JSON (DeserializeJson). Maps to `web-activities/playbooks/deserialize-malformed-input.md` (plain text starting with `N`).

Fixtures are fresh, unfiltered `uip` responses for the real staging faulted job, scrubbed (user email -> original_email@test.com, user name -> user1, host -> MOCK-HOST). `process/InvoiceStatusCheck/` holds the failing workflow source. Grading: `skill_triggered` + `llm_judge` vs `RESOLUTION.md` (final response only).
