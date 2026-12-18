---
confidence: high
---

# Deserialize JSON Array — Input Is Not a JSON Array

## Context

What this looks like:
- `UiPath.Web.Activities.DeserializeJsonArray` (`JArray.Parse`) faults with `Newtonsoft.Json.JsonReaderException` whose message starts with `Error reading JArray from JsonReader.` The input was empty, or it parsed as JSON whose root is not an array `[...]`. The message selects the branch:
  - `Error reading JArray from JsonReader. Path '', line 0, position 0.` → **A** (empty input). Whitespace-only input gives the same message with another `line` / `position` and no `Current JsonReader item` part. Most frequent `DeserializeJsonArray` fault in telemetry.
  - `Error reading JArray from JsonReader. Current JsonReader item is not an array: StartObject. Path '', line 1, position 1.` → **B** (object root).
  - `Error reading JArray from JsonReader. Current JsonReader item is not an array: String. Path '', line 1, position N.` → **C** (a quoted string — usually the array encoded twice).
  - `Error reading JArray from JsonReader. Current JsonReader item is not an array: Null.` (also `Integer` / `Float` / `Boolean`) → **D** (the literal `null` or a scalar).
- The activity has no null guard and no "array expected" check; the Newtonsoft exception propagates raw. Stack: `at Newtonsoft.Json.Linq.JArray.Load(JsonReader reader, JsonLoadSettings settings)` → `at Newtonsoft.Json.Linq.JArray.Parse(String json, JsonLoadSettings settings)` → `at UiPath.Web.Activities.DeserializeJsonArray.Execute(CodeActivityContext context)`.
- NOT for null input (`System.ArgumentNullException: Value cannot be null. (Parameter 's')` at `System.IO.StringReader..ctor`) → [deserialize-null-input.md](./deserialize-null-input.md).
- NOT for text that is not JSON (`Unexpected character encountered while parsing value: <c>`, `Bad JSON escape sequence`, `Unexpected end of content while loading JArray`) → [deserialize-malformed-input.md](./deserialize-malformed-input.md).
- NOT for `DeserializeJson<T>` (`JsonSerializationException: Deserialized JSON type ... is not compatible ...`) → [deserialize-type-mismatch.md](./deserialize-type-mismatch.md).

What can cause it:
- **A. Empty input** — `JsonString` is `""`, or only whitespace / line breaks. Typical producers: a field of an earlier JSON record that holds a list as text and is `""` when there are no items (`record("lines").ToString` on `"lines": ""`); a `DataRow` cell read with `.ToString` (`DBNull` → `""`); an HTTP call that returned an empty body (`204 No Content`, an error status with no body, `ContinueOnError` hiding a failed call); an empty file. Contrast: `DeserializeJson` rejects the same empty string with `ArgumentNullException (Parameter 'JSON string')`, and `DeserializeXml` with `Root element is missing.`
- **B. Object root** — the input is a JSON object `{...}`:
  - **an envelope around the list** — `{"value": [...]}` (OData: Microsoft Graph, SharePoint, Dynamics), `{"data": [...]}`, `{"items": [...], "total": N}`, `{"results": [...]}`. The API or file returns the array as a member, not as the root;
  - **an error object** from the upstream call — `{"error": ...}`, `{"message": "...", "status": 404}`. The call failed and the workflow deserialized the error body;
  - **a single record** where a list was expected — the "get by id" route instead of "list", or an API that returns a lone object when there is exactly one match.
- **C. String root** — the input is a quoted JSON string. When the text inside the quotes starts with `[` (with escaped `\"` inside), the array was **encoded twice**: `JsonConvert.SerializeObject(<text that already was JSON>)`, **Serialize JSON** on a `String`, or `JToken.ToString(Formatting.None)` of a field that holds the list as text.
- **D. `null` / scalar** — the producer wrote the literal `null` for an absent list (serializing a null collection), or a count / flag instead of the list.

What to look for:
- **The verbatim message** — selects the branch above.
- **The input text** — a data file in the project, a logged payload, the upstream HTTP body. First non-blank character: nothing = A, `{` = B, `"` = C, `n` / a digit / `t` / `f` = D.
- **For B, the object's keys** — one array-valued member (`value`, `data`, `items`, `results`) = envelope; `error` / `message` / `status` / `code` = an error response; the fields of one record = single item.
- **Where `JsonString` comes from** — a field of an earlier record, a `DataRow` cell, an HTTP `Result` / `TextContent`, a file read, a serializer call.

## Investigation

1. **Confirm the signature + activity.** `uip or jobs get <job-key> --output json` → `Info` shows `JsonReaderException: Error reading JArray from JsonReader.` with the `DeserializeJsonArray.Execute` frame; the workflow stack names the activity. Pick the branch from the message.
2. **Trace `JsonString` to its producer** in the workflow source: a variable or expression, a field of a deserialized record (`item("x").ToString`), a `DataRow` cell, an HTTP `Result` / `TextContent`, a file read, a serializer call.
3. **Read the actual input** where it is available — a data file shipped with the project, a Log Message of the payload (`uip or jobs logs <job-key> --output json`), the upstream HTTP span (`uip traces spans get --job-key <job-key> --output json`). Check the first character and, for B, the object's keys.
4. **A:** find why the producer yields `""` — which record or row was being processed when the job faulted (the last logs before the fault, the loop item), the upstream HTTP status and body, the file size.
5. **B:** decide envelope vs error vs single record from the keys. An error object means the upstream call failed — diagnose that call ([net-http-request-aggregate-failure.md](./net-http-request-aggregate-failure.md), [http-request-connection-failure.md](./http-request-connection-failure.md), [http-request-auth-401-403.md](./http-request-auth-401-403.md)), not the deserializer.

## Resolution

- **A. Empty input:** handle "no items" before the activity — an If that skips Deserialize JSON Array when the string is blank, or an Assign: C# `string.IsNullOrWhiteSpace(<JSON_STRING>) ? new JArray() : JArray.Parse(<JSON_STRING>)`; VB `If(String.IsNullOrWhiteSpace(<JSON_STRING>), New JArray(), JArray.Parse(<JSON_STRING>))`. Better, make the producer write `[]` for an empty list. For an empty HTTP body, check `StatusCode` and the body before deserializing.
- **B. Envelope:** deserialize the body with **Deserialize JSON** (`JObject`) and take the member — C# `<OBJ>.Value<JArray>("value")`, VB `<OBJ>.Value(Of JArray)("value")` — or pass `<OBJ>("value").ToString` (VB) / `<OBJ>["value"].ToString()` (C#) to Deserialize JSON Array. Paged envelopes (`@odata.nextLink`, `next`, `total`) hold one page; follow the next link to get the whole list.
- **B. Error object:** fix the upstream call; check the status before deserializing and log the body on non-2xx.
- **B. Single record:** call the list endpoint, or parse with `JToken.Parse` and wrap a lone object: `new JArray(<TOKEN>)` when `<TOKEN>.Type` is `JTokenType.Object`.
- **C. Encoded twice:** remove the extra serialization and pass the original JSON text; or unwrap once with `JsonConvert.DeserializeObject<string>(<JSON_STRING>)` before Deserialize JSON Array.
- **D. `null` / scalar:** have the producer write `[]` for an empty list, and treat `null` as "no items" before deserializing.
