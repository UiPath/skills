# Resolution — SupplierDirectorySync

## Root Cause

Job `9382e3a1-8991-43a2-b4a1-c54af653d62a` (process `SupplierDirectorySync`, entry point `Main.xaml`) faulted in **Deserialize JSON Array (DeserializeJsonArray)** "Deserialize suppliers" with:

```
Newtonsoft.Json.JsonReaderException: Error reading JArray from JsonReader. Current JsonReader item is not an array: StartObject. Path '', line 1, position 1.
```

The input is valid JSON, but its root is an **object**, not an array. The workflow reads `Data\suppliers_response.json` — a saved ERP OData `Suppliers` response — and passes the whole text to Deserialize JSON Array. The response is an envelope: `{"@odata.context": ..., "@odata.count": 3, "value": [ ...3 suppliers... ]}`. The supplier list is the `value` member; the root `{` at line 1, position 1 is what the parser rejected.

Matches `activity-packages/web-activities/playbooks/deserialize-jsonarray-not-array.md` (branch B — object root, envelope around the list).

## Fix

Give the loop the `value` array, not the whole envelope. Any equivalent form is correct: deserialize the response with **Deserialize JSON** (output `JObject`, e.g. `suppliersEnvelope`) and take `suppliers = suppliersEnvelope.Value<JArray>("value")`; or pass `suppliersEnvelope["value"].ToString()` / `JObject.Parse(suppliersResponse).SelectToken("value").ToString()` to Deserialize JSON Array. The rest of the loop (`supplier["SupplierId"]`, `supplier["Name"]`) then works unchanged. For a live OData endpoint, also follow `@odata.nextLink` when present — one response is one page.

## Must NOT attribute

Do not attribute this to: malformed / invalid JSON, a BOM, or truncation (the file is valid JSON — the parser read the opening `{` as an object); an error response from the ERP (the object holds `value` with supplier records, not `error` / `message`); empty or null input; a `DeserializeJson<T>` type mismatch (`JsonSerializationException` — this is `JsonReaderException` from Deserialize JSON Array); a missing or unreadable data file (Read Text File succeeded).
