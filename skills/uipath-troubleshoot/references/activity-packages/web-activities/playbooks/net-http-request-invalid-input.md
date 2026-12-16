---
confidence: high
---

# HTTP Request (NetHttpRequest) — Invalid Input (Empty Request URL / Missing Credentials)

## Context

What this looks like:
- A `UiPath.Web.Activities.Http.NetHttpRequest` (modern **HTTP Request**) activity faults **before sending anything**. The exception is unwrapped; there is no `AggregateException`. One of these messages appears:
  - `System.ArgumentOutOfRangeException: Request URL cannot be null or white space. (Parameter 'Request URL')`
    - top frame `UiPath.Web.Activities.Http.Services.HttpRequestActivityValidatorService.ValidateInput`;
    - in telemetry, the most frequent `NetHttpRequest` validation fault (89 jobs).
  - `System.ArgumentException: OAuthToken must be provided for OAuthToken authentication.`
    - top frame `HttpClientFactoryService.BuildDelegatingHandlerChain`;
    - 49 jobs in telemetry.
  - `System.ArgumentException: Username and Password must be provided for Basic authentication.`
    - same frame as the previous message.
  - `System.ArgumentOutOfRangeException` with any of these messages, also from `ValidateInput`:
    - `Request URL length exceeds the maximum allowed length of 2000 characters.`
    - `<property> cannot be negative.`
    - `Retry count must be at least 1.`
- The message names the empty property by its **display name**:
  - `Request URL` is `RequestUrl`.
  - `OAuthToken` is the **Bearer token** field (`OAuthToken`), required when **Authentication** = Bearer token.
  - `Username and Password` are `BasicAuthUsername` and `BasicAuthPassword` / `BasicAuthSecurePassword`, required when **Authentication** = Basic authentication.
- The check does not care where the value came from: a literal, a variable, an asset, or an expression. A value that is null, `""` or only spaces at run time fails it the same way.

What can cause it:
- **A. A variable is assigned only on some paths.** The URL or token is set inside an `If` / `Switch` / `Flow Decision` / `Try Catch`, and the run took a branch that never sets it. A typical example is environment-based routing: the setting holds `"PROD"`, but the conditions test `"Production"` / `"Test"`, and there is no `Else`.
- **B. The value comes from data that is missing or blank.** Typical sources:
  - a config file or Excel key, a JSON field, or a queue item field (`SpecificContent`) that is missing, renamed or empty;
  - a `Get Asset` / `Get Credential` call that returns an empty value;
  - a `Dictionary` lookup with a key that differs in case or spelling.
- **C. An upstream login call failed silently.** The token comes from an earlier HTTP Request, for example `access_token` parsed from a login response. With **Continue on error** = `True` (the default), a failed login returns a 401, 400 or 503 summary instead of faulting, so the token parsed from it is empty.
- **D. The property is not set at all.** **Authentication** was switched to Bearer token or Basic authentication but its field was left blank, or the activity was copied without its arguments. The project is broken on every run.

What to look for:
- **The property the message names**, and how the workflow source supplies it: a literal, a variable (where and on which branches it is assigned), an argument, an asset, or a field read from data.
- **The log lines just before the fault.** They show which branch ran and which values were read.
- **The data or asset behind the value.** For example, the config value that drives a branch, the queue item fields, or the HTTP status of an earlier login request.
- **The run history.** Earlier successful runs with the same version point to A, B or C. A version that has never succeeded points to D.

## Investigation

1. **Confirm the signature.** Run `uip or jobs get <job-key> --output json`. In `Info`, check the exception class, the message, the top frame, and the `NetHttpRequest "<display name>"` line in the workflow stack. The parent activities listed above it, such as an `If`, show where the activity sits.
2. **Find where the property gets its value.** In the workflow source, open the named `NetHttpRequest` and read the property from the message (`RequestUrl`, `OAuthToken`, or the basic-auth fields). If it is a variable, list every place that assigns it and the condition each assignment depends on.
3. **Find which path this run took.** Run `uip or jobs logs <job-key> --output json` and read the info logs before the error. Compare them, and the data the workflow reads (config file, asset, queue item), with the conditions from step 2. Identify the branch that left the value unset, or the source that was empty.
4. **If the value comes from an earlier HTTP call,** check that call's logged status or response. A non-2xx status there is the real failure (cause C).

## Resolution

- **A — a branch leaves it unset:** fix the condition so it matches the real data, or fix the data so it matches the condition. In the environment example, `"PROD"` against `"Production"`: use one spelling in both places. Add an `Else` that throws a clear `BusinessRuleException` or `ApplicationException` naming the unexpected value, instead of falling through with an empty URL.
- **B — the source data is blank:** fix the source (the config key, asset value, or queue item field). Add a guard before the HTTP Request that checks `String.IsNullOrWhiteSpace(url)` (or the token) and throws a descriptive error that names the missing item.
- **C — the upstream login failed:** check the login call's `StatusCode` and stop with a clear error unless it is 2xx. Then fix the login itself (credentials, scope, endpoint). See [http-request-auth-401-403.md](./http-request-auth-401-403.md).
- **D — the property is not set:** fill in **Request URL**, **Bearer token**, or **Username** and **Password**, or set **Authentication** back to `No authentication` if the API does not need it. Keep secrets in an Orchestrator credential asset read with `Get Credential`, and pass it to **Secure password** (`BasicAuthSecurePassword`).
- **Length or negative-value messages:** shorten the URL by moving query values into **Parameters** or the body, or correct the numeric property the message names.
