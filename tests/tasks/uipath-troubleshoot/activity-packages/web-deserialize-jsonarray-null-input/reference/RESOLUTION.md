# Resolution — VendorAllowlistCheck

## Root Cause

Job `399fdab3-8603-4b65-a5f4-020d2cf232be` (process `VendorAllowlistCheck`, entry point `Main.xaml`) faulted in **Deserialize JSON Array (DeserializeJsonArray)** "Deserialize approved vendors" with:

```
System.ArgumentNullException: Value cannot be null. (Parameter 's')
   at System.IO.StringReader..ctor(String s)
   at Newtonsoft.Json.Linq.JArray.Parse(String json, JsonLoadSettings settings)
   at UiPath.Web.Activities.DeserializeJsonArray.Execute(CodeActivityContext context)
```

The input string was **null**. Assign "Get approved vendors" sets `approvedVendorsJson = settings.Value<string>("approvedVendors")`, but `Data\process_settings.json` has no `approvedVendors` key — the list is stored under **`approvedVendorList`**. `JObject.Value<string>` returns null for a missing key instead of throwing, so the null travels to Deserialize JSON Array, which has no null guard: `JArray.Parse(null)` hands it to `new StringReader(null)`, which throws `ArgumentNullException` with parameter name `s`.

Matches `activity-packages/web-activities/playbooks/deserialize-null-input.md` (DeserializeJsonArray null input).

## Fix

Read the key that exists: `settings.Value<string>("approvedVendorList")` (or rename the key in the settings file back to `approvedVendors` — keep the two in sync). Guard the read so a missing key fails with a clear message, e.g. an If on `approvedVendorsJson == null` that throws "Setting 'approvedVendors' is missing from process_settings.json" before Deserialize JSON Array.

## Must NOT attribute

Do not attribute this to: a `NullReferenceException` or a null object in the input expression (the exception is `ArgumentNullException` from `StringReader..ctor`, and the activity ran); an empty string (that fails `Error reading JArray from JsonReader`, not `ArgumentNullException`); malformed JSON in `process_settings.json` (it parsed — the region `EMEA` was logged); the `DeserializeJson` `(Parameter 'JSON string')` guard (that is Deserialize JSON, not Deserialize JSON Array); `DeserializeXml` (same `(Parameter 's')` signature, different activity); the vendor `Initech` not being approved (the check never ran).
