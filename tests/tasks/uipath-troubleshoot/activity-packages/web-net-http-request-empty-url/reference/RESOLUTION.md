# Resolution — CurrencyRatesRefresh

## Root Cause

Job `b2715470-1735-4a05-89c1-16f7cb5aae18` (process `CurrencyRatesRefresh`, entry point `Main.xaml`) faulted in **HTTP Request (NetHttpRequest)** "Download daily rates" before any request was sent:

```
System.ArgumentOutOfRangeException: Request URL cannot be null or white space. (Parameter 'Request URL')
   at UiPath.Web.Activities.Http.Services.HttpRequestActivityValidatorService.ValidateInput(HttpRequestActivityInput input)
```

The activity's **Request URL** is the variable `ratesUrl`, and it was still null when the activity ran.
- The workflow reads `Data\settings.json` and takes `environment` from it.
- The If "Select rates endpoint" sets `ratesUrl` only when `environment == "Production"`, or in its nested If, when `environment == "Test"`. Neither If has an Else.
- `settings.json` has `"environment": "PROD"`, and the job logged "Refreshing exchange rates for environment PROD". `"PROD"` matches neither condition, so no branch assigned `ratesUrl`.
- The `ratesEndpoints` keys in `settings.json` are `"Production"` and `"Test"`, so the value `"PROD"` is the inconsistent one.

Matches `activity-packages/web-activities/playbooks/net-http-request-invalid-input.md`, cause A: a variable assigned only on some branches.

## Fix

Make the environment value and the conditions agree. Either change is correct:
- set `"environment": "Production"` in `Data\settings.json`;
- make the If accept `"PROD"`, for example by comparing case-insensitively against both forms, or by looking up `settings["ratesEndpoints"]` with a normalized key.

Good extras, not required:
- an Else, or a check before "Download daily rates", that throws a clear error naming the unexpected environment instead of continuing with an empty URL;
- a `String.IsNullOrWhiteSpace(ratesUrl)` check.

## Must NOT attribute

Do not attribute this to:
- **A network, DNS, timeout or HTTP status problem.** No request was sent.
- **The ECB or test endpoint URLs themselves.** Both are valid strings in `settings.json`.
- **A malformed `settings.json`.** It parsed, and `environment` was read and logged.
- **A missing `environment` key.** The value was present but wrong.
- **Authentication.** It is `None`.
- **Request timeout (ms).**
- **A Studio or package version problem.**
