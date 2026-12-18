---
confidence: high
---

# HTTP Request (NetHttpRequest) — Timed Out (`AggregateException: A task was canceled.`)

## Context

What this looks like:
- A `UiPath.Web.Activities.Http.NetHttpRequest` (modern **HTTP Request**) activity faults with `System.AggregateException: One or more errors occurred. (A task was canceled.)` and inner `System.Threading.Tasks.TaskCanceledException: A task was canceled.`. The stack runs `Task.GetExceptions` → `Task.ThrowIfExceptional` → `UiPath.Sdk.Activities.SdkActivityImplementation.EndExecute`.
- In telemetry this is the most common `NetHttpRequest` fault: 1,511 of 1,698 faulted jobs. 262 of those jobs report the `AggregateException` with an empty message.
- **The inner exception never says more.** When the request's own timeout fires, the activity's SDK wrapper drops the original exception and raises a fresh `TaskCanceledException`. The .NET text `The request was canceled due to the configured HttpClient.Timeout of N seconds elapsing` never reaches the job, and there is no deeper inner exception to unwrap.
- **It is always the request timeout.** A job stop or a parent activity's cancellation marks the activity Canceled; it does not fault it. A faulted job with this message means the activity's **Request timeout (ms)** (`TimeoutInMiliseconds`) elapsed.
- **How the timeout works.** The activity sets `HttpClient.Timeout = TimeoutInMiliseconds`. The default is **10000 ms**, also used when the property is empty. It is **one budget** for everything until the response headers arrive:
  - the connect and the TLS handshake;
  - uploading the request body;
  - the server's processing time;
  - **every retry attempt and every retry delay**, including a server `Retry-After` wait. That wait is capped by **Delay limit (ms)** (`MaxRetryAfterDelay`), which defaults to 30000 ms, longer than the default timeout.

  Reading the response body after the headers is not counted.

What this is NOT:
- **An HTTP error status (4xx/5xx), a DNS failure, a refused connection or a TLS error.** With **Continue on error** = `True` (the default) these do not fault. The activity returns a response summary instead.
  - For transport errors, the summary has `StatusCode` 503 and the exception message as the body. A later activity then fails on that body; see [deserialize-malformed-input.md](./deserialize-malformed-input.md).
  - With **Continue on error** = `False`, these fault as an unwrapped `System.Net.Http.HttpRequestException`, not as `AggregateException`; see [http-request-connection-failure.md](./http-request-connection-failure.md).
- **Input validation errors** such as `Request URL cannot be null or white space.` or `OAuthToken must be provided for OAuthToken authentication.`. They are thrown unwrapped before any request is sent; see [net-http-request-invalid-input.md](./net-http-request-invalid-input.md).
- **The legacy `HttpClient` activity timing out** (`The operation has timed out.`); see [http-request-timeout.md](./http-request-timeout.md).

What can cause it:
- **A. The endpoint is slower than the timeout.** The server needs longer than `TimeoutInMiliseconds` before it sends response headers. Typical cases:
  - LLM and AI APIs (classify, summarize, extract);
  - report or export generation;
  - data-warehouse queries (Databricks, Snowflake, SQL endpoints);
  - large uploads, because sending the body counts against the budget.

  It is often intermittent: the same call succeeds with smaller input or at quieter hours. This is the most common cause, because the property is usually left at the 10-second default.
- **B. The host never answers.** Packets are dropped silently, so the connect attempt hangs until the timeout. Typical cases:
  - a firewall drops the traffic;
  - the host is on a network the robot machine cannot reach, such as a private or on-prem address called from a cloud or remote robot;
  - the IP or port is wrong after a migration;
  - the host is behind a VPN that the robot's session does not have.

  It fails on every run, after almost exactly the timeout, whatever the payload.

  If the timeout is set **above the operating system's TCP connect timeout**, the connect attempt gives up first. That limit is about 21 s on a Windows robot and about 2 minutes on a Linux robot (cross-platform or serverless) with default settings. The resulting `HttpRequestException` comes back as a 503 summary, the job **does not fault**, and the workflow continues with an error body.

  A host that is up but has the port closed refuses quickly; that is also a 503 summary, not this fault. If a public endpoint fails only from the robot, consider [http-request-proxy-blocked.md](./http-request-proxy-blocked.md).
- **C. Retries spend the budget.** With **Retry policy type** `Basic` or `ExponentialBackoff` and **Retry status codes** set (for example 429 or 503), the activity retries inside the same timeout. Every attempt and every delay counts: the **Initial delay (ms)** times its **Multiplier**, or the server's `Retry-After` up to **Delay limit (ms)**. An API that answers 429 with `Retry-After: 20` always ends in this fault under a 10-second timeout.

What to look for:
- **The wait.** Compare the timestamp of the last log line before the HTTP Request with the timestamp of the error log. A gap of about `TimeoutInMiliseconds` (10 s by default) means one attempt timed out.
- **The request configuration** in the workflow source:
  - `TimeoutInMiliseconds`; a missing element or `{x:Null}` means 10000;
  - `Method`, the body, `RetryPolicyType`, `RetryCount`, `RetryStatusCodes`, `MaxRetryAfterDelay` and `ContinueOnError`.
- **The host in `RequestUrl`.**
  - A public SaaS or AI API points to A or C.
  - A private address points to B: 10.x, 172.16–31.x, 192.168.x, an internal host name, or an unusual port.
  - Compare the host with the robot machine (`HostMachineName` on the job): is that machine on the host's network?
- **The run history of the same process.** Earlier successes against the same URL point to A or C. A call that never succeeded from this machine points to B.
  - **A Successful job does not prove the call worked.** With **Continue on error** = `True`, a failed connect returns `StatusCode` **503** with the .NET error text as the body, and the job goes on. No server sent that 503.
  - An earlier run that logged a 503 at the TCP connect timeout after the call started (about **21 s** on Windows, about 2 minutes on Linux) means the host never answered. That is branch B, not a server outage.
  - Such a run must have had a timeout above that limit. Compare its `ReleaseVersionId` with the faulted job's: an earlier process version may have set a different `TimeoutInMiliseconds` than the current source shows.

## Investigation

1. **Confirm the signature.** Run `uip or jobs get <job-key> --output json` and check that:
   - `Info` shows `One or more errors occurred. (A task was canceled.)` with the `SdkActivityImplementation.EndExecute` frame;
   - the workflow stack in `Info` names a `NetHttpRequest` activity;
   - the job State is `Faulted`, not `Stopped`.

   Do not try to unwrap a deeper inner exception; there is none.
2. **Measure the wait.** Run `uip or jobs logs <job-key> --output json` and compare the last log line before the HTTP Request with the Error line.
   - A wait of about the timeout means one attempt timed out.
   - A wait much longer than the timeout means retries (branch C).
3. **Read the activity in the workflow source:** `RequestUrl`, `Method`, the body, `TimeoutInMiliseconds`, the retry properties and `ContinueOnError`.
4. **Check the context.**
   - `HostMachineName` from step 1 is the robot machine.
   - `uip or jobs list --folder-key <folder-key> --process-name <process-name> --output json` lists earlier runs of the same process: has this call ever succeeded from this machine? For a Successful run, read its logs (`uip or jobs logs <earlier-job-key> --output json`) to see the status the call actually got, and compare its `ReleaseVersionId` with the faulted job's.
5. **Pick the branch.**
   - A private or internal host, a call that never succeeded from this machine, or an earlier run that logged a 503 at the TCP connect timeout after the call → **B**.
   - Retry status codes set and a wait longer than the timeout, or an API known to answer 429/503 → **C**.
   - Otherwise → **A**.

## Resolution

- **A — slow endpoint:**
  - Raise **Request timeout (ms)** (`TimeoutInMiliseconds`) to the endpoint's real worst case plus a margin. 60000–120000 ms is typical for LLM, report and query APIs.
  - For server work that can take minutes, use the API's asynchronous pattern instead of one long call: submit the job, then poll a status URL.
  - A Retry Scope around the activity helps with transient slowness only if each attempt has a large enough timeout.
- **B — host never answers:**
  - **Do not just raise the timeout.** Above the TCP connect timeout (about 21 s on Windows, about 2 minutes on Linux) the call stops faulting and quietly returns 503 to the workflow.
  - Make the host reachable from the robot machine: run the process on a robot inside that network, open the firewall path, or call the API through a reachable gateway or public URL.
  - Correct the IP or port if the service moved.
  - Verify from the robot machine: `Test-NetConnection <host> -Port <port>` on Windows, `nc -vz -w 10 <host> <port>` on Linux.
- **C — retries spend the budget:**
  - Set the timeout above the total retry time: the sum of the attempts and the delays between them. Also set it above **Delay limit (ms)** if the API sends `Retry-After`.
  - Or lower **Delay limit (ms)** or **Retry count** until the retries fit inside the timeout.
- **In every branch, check `StatusCode` before using the response.** With **Continue on error** = `True`, transport errors come back as a 503 summary instead of a fault, and a downstream activity would otherwise fail on the error body.
