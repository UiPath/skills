# Web Activities

Activities from the `UiPath.Web.Activities` package for HTTP calls and payload deserialization. Two families:

- **HTTP request** — `HttpClient` (legacy, RestSharp-based) and `NetHttpRequest` (modern, `System.Net.Http.HttpClient` + retry/connection pipeline). Issue an outbound HTTP request and return status, headers, and body.
- **Deserialize** — `DeserializeJson<T>` (Newtonsoft `JsonConvert.DeserializeObject`), `DeserializeJsonArray` (Newtonsoft `JArray.Parse`), `DeserializeXml` (`System.Xml.Linq.XDocument.Parse`). Parse a string into a typed object / `JArray` / `XDocument`.

## Exceptions propagate raw

Unlike connection-based packages (O365's `Office365Exception`, Integration Service's `GeneralException`), these activities do **NOT** wrap failures in a package-specific exception type. After tracking telemetry, the original `catch`/`rethrow` lets the raw .NET / Newtonsoft / RestSharp exception propagate to the job. So the **faulted activity class plus the exception class** — not a unique message string — is the primary discriminator. Two activities throwing `System.NullReferenceException` are different investigations.

## Key activity types

### HTTP request

- **HTTP Client** (`HttpClient`) — legacy REST activity. `EndPoint` is `[RequiredArgument]`. Default `TimeoutMS = 6000`. On a request-build error it rethrows unless `ContinueOnError = true` (then returns an empty response). A RestSharp timeout surfaces as an explicit `System.TimeoutException`; transport/HTTP errors surface as the raw `System.Net.WebException` unwrapped from the faulted task.
- **HTTP Request** (`NetHttpRequest`) — modern activity over `HttpClient.SendAsync` with a retry policy. Default `TimeoutInMiliseconds = 10000`, `ContinueOnError = true` (so it returns a response summary for HTTP error statuses rather than faulting). `ContinueOnError` also turns transport failures (DNS, refused connection, TLS) into a `StatusCode` 503 summary whose body is the exception message. It faults in only two ways:
  - **The timeout elapsed.** The error is `System.AggregateException: One or more errors occurred. (A task was canceled.)` with inner `TaskCanceledException`, and the inner exception carries nothing more. `TimeoutInMiliseconds` is a single budget that covers the connect, the upload, the server's time, and every retry and `Retry-After` wait.
  - **An input is invalid.** The error is unwrapped, before any request is sent: `ArgumentOutOfRangeException: Request URL cannot be null or white space.` or `ArgumentException: OAuthToken must be provided ...` / `Username and Password must be provided ...`.
  
  With `ContinueOnError = False`, transport errors fault as an unwrapped `HttpRequestException`.

### Deserialize

- **Deserialize JSON** (`DeserializeJson<T>`) — guards null/empty input with an explicit `ArgumentNullException`, then `JsonConvert.DeserializeObject<T>`. Malformed text → `JsonReaderException`; well-formed JSON whose shape does not fit `T` → `JsonSerializationException`.
- **Deserialize JSON Array** (`DeserializeJsonArray`) — `JArray.Parse`. **No null guard** (contrast with `DeserializeJson`): null/unset input → `ArgumentNullException (Parameter 's')` from `StringReader..ctor`. Empty input, or valid JSON whose root is not an array (an object envelope such as `{"value": [...]}`) → `JsonReaderException: Error reading JArray from JsonReader.`; malformed text → `JsonReaderException`.
- **Deserialize XML** (`DeserializeXml`) — `XDocument.Parse`. **No null guard**: null input → `ArgumentNullException (Parameter 's')`. Empty input → `XmlException: Root element is missing.`; malformed, fragment (undeclared namespace prefix), or HTML input → `System.Xml.XmlException`.

## Common failure patterns

- **HTTP call failed** — `HttpClient` throws `System.Net.WebException` (non-success status, DNS failure, connection refused, SSL/TLS). `NetHttpRequest` does not fault for these by default. It returns a summary instead: the HTTP status, or 503 with the exception text for DNS, connection or TLS errors. A later activity then fails on that body.
- **HTTP timeout** — `HttpClient` throws `System.TimeoutException` when the request exceeds `TimeoutMS`. `NetHttpRequest` timeouts arrive as `AggregateException: One or more errors occurred. (A task was canceled.)` → inner `TaskCanceledException`. This is the most frequent `NetHttpRequest` fault. The cause is a slow endpoint, a host that never answers, or retries that use up the time.
- **HTTP Request input invalid** — `NetHttpRequest` throws `ArgumentOutOfRangeException: Request URL cannot be null or white space. (Parameter 'Request URL')` or `ArgumentException: OAuthToken must be provided for OAuthToken authentication.` when the URL, token or credentials are empty at run time. Common reasons: a variable set only on some branches, blank config or asset data, or a login call that failed silently.
- **HTTP null reference** — `HttpClient` throws `System.NullReferenceException` when a request input (endpoint, header, cookie, parameter) resolves to null and is dereferenced during request building.
- **Malformed payload** — `DeserializeJson` / `DeserializeJsonArray` throw `JsonReaderException`, `DeserializeXml` throws `XmlException`, when the input string is not valid JSON/XML. Frequently a **symptom of an upstream HTTP activity** that returned an HTML error page, an empty body, or a non-JSON error envelope.
- **XML fragment without namespace** — `DeserializeXml` throws `XmlException: '<prefix>' is an undeclared prefix` when a SOAP element was cut out of its envelope (or XML was concatenated) and lost its `xmlns:<prefix>` declaration. Most frequent `DeserializeXml` fault in telemetry.
- **Type mismatch** — `DeserializeJson` throws `JsonSerializationException` when well-formed JSON does not match the target type `T`. With the default `JObject` output the most frequent form is `Deserialized JSON type 'Newtonsoft.Json.Linq.JValue' is not compatible with expected type 'Newtonsoft.Json.Linq.JObject'` — JSON encoded twice (a JSON string holding JSON). Most frequent `DeserializeJson` fault in telemetry.
- **Input is not a JSON array** — `DeserializeJsonArray` throws `JsonReaderException: Error reading JArray from JsonReader.` for empty input (`Path '', line 0, position 0.`, the most frequent `DeserializeJsonArray` fault in telemetry) or for a root that is not an array (`Current JsonReader item is not an array: StartObject` — an envelope `{"value": [...]}`, an error object, or a single record).
- **Null/empty payload** — `DeserializeJson` throws `ArgumentNullException` (param `JSON string`, localized); `DeserializeJsonArray` and `DeserializeXml` throw `ArgumentNullException` (param `s`, from `StringReader..ctor`) for the same null input. A `NullReferenceException` from the expression getter (`__Expr<N>Get()` / `lambda_method`) means the input expression itself dereferenced null before the activity ran.
- **Payload rejected (400/415)** — a `POST`/`PUT` body or attachment is refused on media type: `Content-Type` vs body mismatch (`BodyFormat` defaults to `application/xml`) or a file sent with the wrong shape (`multipart/form-data` vs JSON). Reached the server; not auth/path/transport.
- **Proxy-blocked egress** — `StatusCode 0` / `NULL` / `(407)` / timeout, robot-only, when the environment's corporate proxy is not in the request path (the activities expose no proxy property).
- **Design-time package/Studio mismatch** — `MissingMethodException` "Method not found: 'Void UiPath.Web.Activities...'" on open/validate/wizard when `UiPath.WebAPI.Activities` is incompatible with the installed Studio or skewed against `UiPath.System.Activities`. Not a runtime fault.
- **Design-time ST-SEC-009** — Workflow Analyzer flags a `SecureString`→`String` conversion into an HTTP header (or over-wide `SecureString` scope). A secure-coding lint, not an activity fault.

## Package

NuGet package id: `UiPath.WebAPI.Activities` (ships the `UiPath.Web.Activities` assemblies/namespace). Studio displays it as the **Web Activities** package; the Diagnose-Agent telemetry labels it `UiPath.Web.Activities` after the namespace.
