---
confidence: high
---

# Deserialize — Null / Empty Input

## Context

What this looks like:
- A deserialize activity faults because its input string is null or empty. The exception type depends on the activity:
  - **`DeserializeJson`** (`DeserializeJson<T>`) guards the input and throws `System.ArgumentNullException` with the parameter name `JSON string` — message `Value cannot be null. (Parameter 'JSON string')` (on .NET Framework: `... Parameter name: JSON string`). The guard fires on null **or** empty input. The parameter name is the localized property name, so it follows the robot's language (e.g. `(Parameter 'JSON 문자열')`); match on `ArgumentNullException` + the Deserialize JSON activity, not on the English text.
  - **`DeserializeJsonArray`** has **no guard**; `JArray.Parse` passes the null to `StringReader` → `System.ArgumentNullException: Value cannot be null. (Parameter 's')` (on .NET Framework: `... Parameter name: s`), stack `at System.IO.StringReader..ctor(String s)` → `at Newtonsoft.Json.Linq.JArray.Parse(String json, JsonLoadSettings settings)` → `at UiPath.Web.Activities.DeserializeJsonArray.Execute`. Empty / whitespace `JsonString` is NOT this branch — it fails `Newtonsoft.Json.JsonReaderException: Error reading JArray from JsonReader. Path '', line 0, position 0.` → [deserialize-jsonarray-not-array.md](./deserialize-jsonarray-not-array.md).
  - **`DeserializeXml`** has **no guard**; `XDocument.Parse` passes the null to `StringReader` → `System.ArgumentNullException: Value cannot be null. (Parameter 's')`, stack frame `at System.IO.StringReader..ctor(String s)`. Empty / whitespace `XMLString` is NOT this branch — it parses and fails `System.Xml.XmlException: Root element is missing.` → [deserialize-xml-malformed.md](./deserialize-xml-malformed.md).
- **Null dereference inside the input expression** (any deserialize activity) — `System.NullReferenceException: Object reference not set to an instance of an object.` whose top frame is the **expression getter**, not a `UiPath.Web.Activities` / `Newtonsoft.Json` frame: `at <Namespace>.<Workflow>_Expressions.<...>_TypedDataContext<N>_ForReadOnly.__Expr<N>Get()` (C# expressions) or `at lambda_method(Closure , ActivityContext )` (VB expressions). The fault is reported on the deserialize activity, but the activity never ran: evaluating its `JsonString` / `XMLString` expression (e.g. `envelope["data"].ToString()`, `config("Payload").ToString`, `response.Content.ToString()`) dereferenced a null object. Contrast with `ArgumentNullException (Parameter 'JSON string')`, where the expression evaluated to null and the activity's guard rejected it.
- The parameter name (`JSON string` vs `s`), the top stack frame, and the activity identity (`DeserializeJson` / `DeserializeJsonArray` / `DeserializeXml`) together confirm this playbook (vs a malformed-payload `JsonReaderException`, where a non-null but invalid string parsed and failed).

What can cause it:
- **Unassigned / null input variable** — the `JsonString` / `XMLString` argument is wired to a variable that is `Nothing` (never assigned, or assigned only on a path not taken) at runtime.
- **Empty input** (`DeserializeJson` only) — the variable is `""`; the guard treats empty the same as null.
- **Null upstream value** — the input came from a prior activity that returned nothing: an HTTP call whose body was empty / never set, an asset/config read that returned null, or a no-match lookup.
- **A lookup that returns null instead of throwing** — `<OBJ>.Value<string>("key")` (VB `.Value(Of String)("key")`) or a `(string)` / `CStr` cast of `<OBJ>["key"]` returns null when the key is absent (renamed, misspelled, or missing from this record); no exception until the deserialize activity.
- **Null object in the input expression** — the expression reads a member of an object that is null at runtime: a `JObject` / response / dictionary variable assigned only on a branch that was not taken (an If / Switch / Try-Catch path), an output of a step that was skipped, or a lookup that returned no match (`obj["missing"]` → null, then `.ToString()`).

What to look for:
- **The parameter name `JSON string`** in an `ArgumentNullException` → confirms `DeserializeJson` received null/empty.
- **A `NullReferenceException` whose top frame is `__Expr<N>Get()` or `lambda_method`** → the input expression threw before the activity ran; find which object in the expression is null.
- **Parameter name `s` + `StringReader..ctor` frame** → `DeserializeJsonArray` (`JArray.Parse` frame) or `DeserializeXml` (`XDocument.Parse` frame) received null; the next frame and the faulted activity say which.
- **The source of `JsonString` / `XMLString`** — which variable, and where it is assigned; the upstream activity that should have produced it.

## Investigation

1. **Confirm the signature + activity.** `uip or jobs get <job-key> --output json` → `Info`. `ArgumentNullException (Parameter 'JSON string')` on `DeserializeJson`, `ArgumentNullException (Parameter 's')` on `DeserializeJsonArray` or `DeserializeXml`; `JobError.ActivityName` names the activity. A `NullReferenceException` whose top frame is `__Expr<N>Get()` / `lambda_method` on any deserialize activity means the input expression threw → step 3.
2. **Trace `JsonString` / `XMLString` to its assignment** in the workflow source. Identify the variable and every place it is (or is not) set on the failing path.
3. **For an expression-getter `NullReferenceException`:** read the activity's input expression and list every object it dereferences (`a.b`, `a["key"]`, `a("key")`, `.ToString()`). For each, find where it is assigned and whether that assignment runs on the failing path (If / Switch conditions, skipped branches, Try-Catch handlers, upstream steps that can return nothing). The one left unassigned or null is the root cause.
4. **Check the upstream producer.** If the input comes from an HTTP activity or a lookup/asset read, confirm whether that step returned an empty/null value — that is the real fault to fix.

## Resolution

- **Null/unset variable:** ensure `JsonString` / `XMLString` is assigned a non-null, non-empty value before the deserialize activity on every path that reaches it; add a guard/default if a branch can legitimately leave it unset.
- **Null object in the input expression:** assign the object on every path that reaches the deserialize activity (e.g. set it in both branches of the If, or initialize it before the branch), or make the expression null-safe — C#: `envelope != null && envelope["data"] != null ? envelope["data"].ToString() : null` (not `?.`: C# activity expressions compile as expression trees, which reject it with `CS8072: An expression tree lambda may not contain a null propagating operator`); VB: `If(envelope IsNot Nothing AndAlso envelope("data") IsNot Nothing, envelope("data").ToString, Nothing)` — and handle the resulting empty input explicitly before deserializing. Do not move the dereference into an Assign without a check; that only moves the `NullReferenceException`.
- **Null from upstream:** fix the producing activity so it returns the expected payload (e.g., an HTTP call that returned an empty body — see [deserialize-malformed-input.md](./deserialize-malformed-input.md) and the HTTP playbooks), or handle the empty result explicitly before deserializing.
- **`DeserializeJsonArray` / `DeserializeXml` null-input hardening:** neither guards null input (unlike `DeserializeJson`); validate the string is non-empty before the activity so the failure is an explicit check rather than a bare `ArgumentNullException (Parameter 's')`. For `DeserializeJsonArray`, treat blank input as "no items" too (see [deserialize-jsonarray-not-array.md](./deserialize-jsonarray-not-array.md)).
