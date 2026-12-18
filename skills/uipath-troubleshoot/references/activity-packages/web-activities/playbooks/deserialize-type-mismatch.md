---
confidence: medium
---

# Deserialize JSON — Type Mismatch (JsonSerializationException)

## Context

What this looks like:
- A `UiPath.Web.Activities.DeserializeJson<T>` activity faults with `Newtonsoft.Json.JsonSerializationException`. The input is **well-formed JSON** (it parsed), but its root or a member does not fit the target type `T`. Message selects branch:
  - `Deserialized JSON type 'Newtonsoft.Json.Linq.JValue' is not compatible with expected type 'Newtonsoft.Json.Linq.JObject'. Path '', line 1, position N.` → branch **A** or **B** (root is a single value). Also `... expected type 'Newtonsoft.Json.Linq.JArray'` when `T` is `JArray`.
  - `Deserialized JSON type 'Newtonsoft.Json.Linq.JArray' is not compatible with expected type 'Newtonsoft.Json.Linq.JObject'.` → branch **C** (root is an array). Reverse (`'JObject' ... 'JArray'`) = object where `T` is `JArray`.
  - `Unexpected JSON token when reading DataTable. Expected StartArray, got StartObject.` (also `got String` / `Integer` / `Boolean`, or `Unexpected JSON token when reading DataTable: StartObject.`) → branch **D** (`T` is `DataTable`).
  - `Cannot deserialize the current JSON object (e.g. {"name":"value"}) into type '<T>' because the type requires a JSON array (e.g. [1,2,3]) to deserialize correctly.` (or the `JSON array ... requires a JSON object` reverse), `Error converting value "<x>" to type '<member type>'. Path '<member>', line N, position M.`, `Could not cast or convert from System.String to <type>.` → branch **E** (typed `T`).
- The `JObject` / `JArray` / `JToken` forms come from the default output type (`JObject`); `Cannot deserialize the current JSON ...` comes from a typed `T` (class, `List<...>`, `Dictionary<...>`).
- `position N` on the `JValue` message is where the single value ends — for a quoted string, its length including the quotes.
- NOT for invalid JSON text (`Newtonsoft.Json.JsonReaderException`) → [deserialize-malformed-input.md](./deserialize-malformed-input.md). NOT for null/empty input (`ArgumentNullException (Parameter 'JSON string')`) → [deserialize-null-input.md](./deserialize-null-input.md).

What can cause it:
- **A. JSON encoded twice** (`JValue`, large `position`) — the input is a JSON **string** whose content is JSON: `"{\"customerId\":42,...}"`. Valid JSON, but its root is a string, not an object. Produced by serializing text that already was JSON: `JsonConvert.SerializeObject(<json text>)` or **Serialize JSON** on a `String`, `JToken.ToString(Formatting.None)` / `JsonConvert.SerializeObject(obj["field"])` on a field that holds stringified JSON (both re-quote it), or an API / Orchestrator / agent output that serialized its payload twice. Most frequent `DeserializeJson` fault in telemetry.
- **B. Bare scalar** (`JValue`, small `position`) — the producer returned a number, `true`/`false`, or a short quoted string (an ID, a status word) instead of an object. Plain text that happens to begin with a JSON literal (`true ...`, `false ...`, `undefined`, `Infinity`) also lands here, because the parser reads the literal as the value: treat it as plain text and fix the producer ([deserialize-malformed-input.md](./deserialize-malformed-input.md)).
- **C. Array root** (`JArray` → `JObject`) — the response is a list `[ {...}, {...} ]` but `T` is `JObject` (the default).
- **D. DataTable from a non-array** — `T = DataTable` needs a top-level array of row objects; the input is an object wrapper such as `{"items":[...]}`, or a scalar/double-encoded string (`got String`).
- **E. Typed `T` mismatch** — object/array shape, member type (string vs number/bool/date, null into a non-nullable), schema drift (the API changed while `T`, often generated from a `JsonSample`, did not), or the wrong `T`.

What to look for:
- **The verbatim message** — selects the branch above.
- **The first character of the input** — `"` = a string (A/B); `[` = an array (C; for D an array root is valid); `{` = an object (D, E).
- **A vs B** — the input starts with `"` and the text inside the quotes starts with `{` or `[` (with escaped `\"` inside) → A. Anything else (a number, `true`/`false`, a quoted word or ID) → B.
- **Every transform between the producer and `JsonString`** — `SerializeObject` / Serialize JSON / `ToString(Formatting...)` on text that is already JSON is the branch A fingerprint.
- **`T` and its `JsonSample`** (branch E) — compare against a current sample of the real input at the `Path` in the message.

## Investigation

1. **Confirm signature + activity.** `uip or jobs get <job-key> --output json` → `Info` shows `JsonSerializationException`; `JobError.ActivityName` / the workflow stack names the `DeserializeJson` activity. Read the verbatim message → branch. Confirm it is not a `JsonReaderException` (malformed text).
2. **Open the faulted workflow; read `T`** (the output type) **and trace `JsonString` to its producer** — literal, Assign, HTTP body, queue item / asset, Invoke Workflow output, agent / Integration Service output. Record every transform in between.
3. **Branch A / B (`JValue`):** decide whether the input is a quoted string or a bare value. Look for a serialize step applied to JSON text (`JsonConvert.SerializeObject(<string>)`, Serialize JSON, `ToString(Formatting.None)` on a field). If the input is an HTTP / external output, a `position` close to the body length and a body starting with `"` mean the producer double-encodes.
4. **Branch C / D:** confirm the root token of a real sample (`[` vs `{`), and for D whether the rows sit under a property.
5. **Branch E:** compare `T` (and its `JsonSample`) to a current sample of the real input at the `Path` named in the message; earlier successful runs with the same `T` point to schema drift.

## Resolution

- **A. JSON encoded twice:** remove the extra serialization — pass JSON text through as-is (`String`, not `SerializeObject(<string>)`). Read a field holding stringified JSON with `obj["data"].ToString()` (C#) / `obj("data").ToString` (VB), which return the raw text, not `ToString(Formatting.None)` / `JsonConvert.SerializeObject(obj["data"])`, which re-quote it. If the producer cannot change, unwrap once before parsing: `Newtonsoft.Json.JsonConvert.DeserializeObject<string>(<JSON_STRING>)` (C#) / `Newtonsoft.Json.JsonConvert.DeserializeObject(Of String)(<JSON_STRING>)` (VB), then deserialize the result.
- **B. Bare scalar:** fix the producer to return an object, or set `T` to the scalar type (`String`, `Int32`, `Boolean`) or `JToken` and handle the value.
- **C. Array root:** use **Deserialize JSON Array**, or set `T` to `JArray` / `List<...>`.
- **D. DataTable:** deserialize to `JObject` and convert the array property — `obj["items"].ToObject<DataTable>()` (C#) / `obj("items").ToObject(Of DataTable)()` (VB) — or feed only the array text. For a `got String` input, fix the double encoding first (branch A).
- **E. Typed `T`:** change `T` to match the JSON shape (`List<...>` for an array, a single type for an object); align member types (make a member nullable if the field can be null); regenerate `T` from a current `JsonSample` after schema drift; point `JsonObject` at the type that matches the actual contract.
