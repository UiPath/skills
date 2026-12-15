---
confidence: high
---

# Deserialize JSON — Malformed JSON Input

## Context

What this looks like:
- `DeserializeJson` (`DeserializeJson<T>`, `JsonConvert.DeserializeObject`) or `DeserializeJsonArray` (`JArray.Parse`) faults parsing its input string with `Newtonsoft.Json.JsonReaderException`. The message carries `Path`, `line`, `position` pointing at where parsing broke; the parser exception propagates raw.
- The message names the first character the parser could not use, which identifies what the input actually is:

  | Message | Input is |
  |---|---|
  | `Unexpected character encountered while parsing value: <. Path '', line 0, position 0.` | HTML — an error, login, or gateway page |
  | `Error parsing NaN value. Path '', line 1, position 1.` | Plain text starting with `N` — `None` (Python), `NULL`, `No records found`, `Not Found` |
  | `Error parsing Infinity value. Path '', line 1, position 2.` | Plain text starting with `I` — `Internal Server Error`, `Invalid ...` |
  | `Error parsing boolean value. Path '', line 1, position N.` | Plain text starting with lowercase `t` / `f` — `timeout`, `test`, `failed to fetch` |
  | `Error parsing undefined value. Path '', line 1, position 2.` | Plain text starting with lowercase `u` — `unknown error`, `unauthorized` |
  | `Unexpected character encountered while parsing value: <letter>. Path '', line 0, position 0.` (`T`, `e`, `n`, `U`, …) | Other plain text — `The request ...`, `error: ...`, `not found`, `none`, `Unauthorized` |
  | `` Unexpected character encountered while parsing value: `. Path '', line 0, position 0. `` | A Markdown code fence (```` ```json ````) around the JSON — LLM / agent output |
  | `Unexpected character encountered while parsing value: <U+FEFF>. Path '', line 0, position 0.` (the character is an invisible U+FEFF) | A leading byte-order mark |
  | `JsonToken EndObject is not valid for closing JsonType Array. Path '<member>', line N, position M.` | Generated / hand-built JSON with an unclosed `[` under `<member>` |
  | `After parsing a value an unexpected character was encountered: <c>. Path '<member>', ...` | An unescaped `"` inside a string value at `<member>`, or two values run together |
  | `Additional text encountered after finished reading JSON content: <c>. Path '', ...` | A complete JSON document followed by more text (a second document, trailing log text) |
  | `Bad JSON escape sequence: \<c>. Path '<member>', line N, position M.` | A raw backslash inside a string value at `<member>` — a Windows path (`C:\Temp` → `\T`), a regex (`\d`), or free text — in JSON built by string concatenation or a producer that does not escape `\` |
  | `Unterminated string. Expected delimiter: ". Path '<member>', ...` / `Unexpected end of content while loading JArray. ...` / `Unexpected end when reading JSON. ...` | Truncated input (`Unexpected end when reading JSON` also comes from a one-word reply such as `fail`) |

- NOT for valid JSON whose root does not fit `T` (`JsonSerializationException`, e.g. `Deserialized JSON type 'Newtonsoft.Json.Linq.JValue' is not compatible ...`) → [deserialize-type-mismatch.md](./deserialize-type-mismatch.md).
- NOT for `DeserializeXml` / `System.Xml.XmlException` → [deserialize-xml-malformed.md](./deserialize-xml-malformed.md).
- NOT for `Error reading JArray from JsonReader.` on `DeserializeJsonArray` (empty input, or valid JSON whose root is an object / string / `null` instead of an array) → [deserialize-jsonarray-not-array.md](./deserialize-jsonarray-not-array.md).

What can cause it:
- **Upstream HTTP activity returned a non-payload body** — the single most common cause: an `HttpClient` / `NetHttpRequest` whose `Result` / body is wired into this activity returned an HTML error page (the classic `Unexpected character ... <`), a plain-text error or "no data" message (`NaN` / `Infinity` / letter rows), an empty body, or a non-JSON error envelope. The deserialize fault is a **symptom** of the HTTP call, not the parser.
- **A text producer that is not a JSON API** — a file, script (Python `print(None)` → `None`), database column, or lookup that returns a message instead of JSON when there is no data.
- **LLM / agent output** — the model wrapped the JSON in a code fence, added prose before it, or emitted structurally broken JSON (unclosed arrays, unescaped quotes).
- **JSON built by string concatenation** — missing brackets, unescaped quotes, two documents concatenated.
- **Encoding / truncation** — a leading BOM, or a payload cut by a size limit or partial read.
- **Wrong deserializer for the data** — XML fed to a JSON activity. (A JSON object fed to `DeserializeJsonArray` parses and fails `Current JsonReader item is not an array: StartObject` → [deserialize-jsonarray-not-array.md](./deserialize-jsonarray-not-array.md).)

What to look for:
- **The verbatim message** — use the table above to name what the input actually is.
- **The source of the input string** — literal, variable, file, script / LLM output, or an upstream `HttpClient` / `NetHttpRequest`. Decisive: if it's an HTTP output, investigate that call.
- **The upstream HTTP `StatusCode` and `Content-Type`** — a non-2xx status that the workflow ignored (e.g. `ContinueOnError = True`) or a `text/html` / `text/plain` body explains a non-payload body.

## Investigation

1. **Confirm the signature + activity.** `uip or jobs get <job-key> --output json` → `Info` shows `JsonReaderException` (Deserialize JSON / JSON Array); `JobError.ActivityName` names the activity. Map the verbatim message to the input kind with the table above.
2. **Trace the input string to its source** in the workflow. Is `JsonString` a literal, a variable, a file read, a script / LLM output, or an upstream HTTP activity's `Result` / body?
3. **If the input is an HTTP output:** inspect that HTTP activity's `StatusCode` and body (job logs / trace spans). A non-2xx status or an HTML / plain-text / empty body means the HTTP call is the real fault — pivot to the HTTP playbooks ([http-request-connection-failure.md](./http-request-connection-failure.md), [net-http-request-aggregate-failure.md](./net-http-request-aggregate-failure.md)).
4. **If the input is a file, script, or text lookup:** find what it returns when there is no data (`None`, `No records found`, an empty file) — that message is what was parsed.
5. **If the input is LLM / agent output or hand-built JSON:** compare the text against the `Path` / `position` in the message — a code fence, leading prose, an unclosed `[`, or an unescaped `"`.

## Resolution

- **Upstream HTTP returned a non-payload body (most common):** fix the HTTP call so it returns the expected payload — check the endpoint/status, and do not deserialize a response without first confirming a success status and a JSON `Content-Type`. Guard the deserialize with a `StatusCode` check and log the body on non-2xx.
- **Plain-text "no data" / error message from a non-HTTP producer:** make the producer return JSON in every case (e.g. `{"records": []}` or `null`; in Python `json.dumps(...)`, not `print(None)`), or check for the known message before deserializing and handle the no-data path explicitly.
- **LLM / agent output:** request JSON-only output (structured output / response schema where the model supports it); strip a code fence and surrounding prose before parsing; validate the text and retry or fail with a clear message instead of parsing it blindly.
- **Hand-built / concatenated JSON:** build the object (`JObject`, a dictionary, or a class) and serialize it once, so brackets and escaping are generated (a backslash in a value must be written `\\`).
- **BOM / encoding / truncation:** strip a leading BOM (C#: `<JSON_STRING>.TrimStart('\uFEFF')`; VB: `<JSON_STRING>.TrimStart(ChrW(&HFEFF))`); read the whole payload (raise the size/timeout limit, read the full stream).
- **Wrong deserializer:** use the activity that matches the data — `DeserializeXml` for XML, `DeserializeJson` for a JSON object, `DeserializeJsonArray` only for a JSON array (`[...]`).
