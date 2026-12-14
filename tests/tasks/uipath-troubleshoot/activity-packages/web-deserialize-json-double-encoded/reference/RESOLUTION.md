# Resolution — CustomerProfileSync

## Root Cause

Job `4293e1af-77eb-4a0c-8c57-74cc70f1d8fb` (process `CustomerProfileSync`, entry point `Main.xaml`) faulted in **Deserialize JSON (DeserializeJson)** "Deserialize customer profile" with:

```
Newtonsoft.Json.JsonSerializationException: Deserialized JSON type 'Newtonsoft.Json.Linq.JValue' is not compatible with expected type 'Newtonsoft.Json.Linq.JObject'. Path '', line 1, position 59.
```

The JSON is encoded twice. Assign "Load customer profile record" sets `profileRecord` to text that is already a JSON object (`{"customerId":42,"tier":"gold","region":"EMEA"}`, 47 characters). Assign "Prepare profile payload" then sets `profilePayload = Newtonsoft.Json.JsonConvert.SerializeObject(profileRecord)`, which serializes that string again: the result is a quoted, escaped JSON **string** (`"{\"customerId\":42,...}"`, 59 characters — the `position 59` in the message). Deserialize JSON with the default `JObject` output reads a single string value (`JValue`) instead of an object and throws.

Matches `activity-packages/web-activities/playbooks/deserialize-type-mismatch.md` (branch A — JSON encoded twice).

## Fix

Remove the second serialization: pass `profileRecord` to Deserialize JSON as-is (set "Prepare profile payload" to `profileRecord`, or drop it). Keep the `JObject` output type. If a producer outside the workflow cannot stop double-encoding, unwrap once with `JsonConvert.DeserializeObject<string>(...)` before Deserialize JSON.

## Must NOT attribute

Do not attribute this to: malformed / invalid JSON (`JsonReaderException` — the input parsed); a null or empty input (`ArgumentNullException`); an array-vs-object mismatch (the value is a string, not an array); a wrong output type that should be changed to `String` or a class (the record is an object and the next step reads `customerProfile["tier"]`); schema drift or a member-type mismatch on a field (`Path ''` is the whole value); an upstream HTTP call (none is used).
