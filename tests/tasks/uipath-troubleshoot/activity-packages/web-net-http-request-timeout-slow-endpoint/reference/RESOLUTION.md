# Resolution — SupportTicketRouting

## Root Cause

Job `80b936e8-b4a1-4f9a-9c75-fd0980881e20` (process `SupportTicketRouting`, entry point `Main.xaml`) faulted in **HTTP Request (NetHttpRequest)** "Classify ticket" with:

```
System.AggregateException: One or more errors occurred. (A task was canceled.)
 ---> System.Threading.Tasks.TaskCanceledException: A task was canceled.
   at ... UiPath.Sdk.Activities.SdkActivityImplementation.EndExecute(...)
```

The request **timed out**.
- "Classify ticket" POSTs ticket INC-20418 to the classification API `https://ticket-ai.contoso.com/v1/classify`.
- `TimeoutInMiliseconds` (**Request timeout (ms)**) is not set on the activity, so it uses the default of **10000 ms**.
- The log "Classifying ticket INC-20418" is at 10:15:22.052 and the error is at 10:15:32.292: a wait of about **10.2 s**, which is the timeout.
- The API did not send response headers within 10 s. `HttpClient.Timeout` cancelled the request, and the activity reported it as `AggregateException` / `TaskCanceledException`.

For `NetHttpRequest` this message always means the timeout elapsed:
- The inner exception carries no further detail.
- `ContinueOnError = True` does not apply, because no response ever came back.

Matches `activity-packages/web-activities/playbooks/net-http-request-aggregate-failure.md`, branch A: the endpoint is slower than the timeout.

## Fix

Raise **Request timeout (ms)** (`TimeoutInMiliseconds`) on "Classify ticket" above the classification API's real response time, for example 60000 ms (any explicit value well above 10 s is correct). Then republish and re-run.

Optional extras, not required:
- Check `classification.StatusCode` before using the result.
- Use the API's asynchronous pattern if classification can take minutes.

## Must NOT attribute

Do not attribute this to:
- **A DNS, connection, TLS or proxy failure.** With `ContinueOnError = True` those return a 503 summary and do not fault.
- **An HTTP error status from the API** (4xx/5xx). Those return a response summary.
- **A job stop or cancellation by a user or trigger.** The job state is Faulted, not Stopped.
- **A malformed body or wrong content type.**
- **Retries.** No `RetryStatusCodes` are set.
- **An unspecified "inner exception" to be found by unwrapping.**

A fix that only adds `Retry Scope` or more retries with the same 10-second timeout is wrong.
