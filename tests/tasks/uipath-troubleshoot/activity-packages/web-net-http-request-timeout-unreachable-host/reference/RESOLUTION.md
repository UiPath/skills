# Resolution — WarehouseStockSync

## Root Cause

Job `e6534b79-1e99-44a1-bf7c-e04bd8d5f60e` (process `WarehouseStockSync`, entry point `Main.xaml`) faulted in **HTTP Request (NetHttpRequest)** "Get stock levels" with:

```
System.AggregateException: One or more errors occurred. (A task was canceled.)
 ---> System.Threading.Tasks.TaskCanceledException: A task was canceled.
   at ... UiPath.Sdk.Activities.SdkActivityImplementation.EndExecute(...)
```

**What happened.** The request timed out because the stock API host **never answered**.
- "Get stock levels" GETs `http://10.40.12.25:8080/api/v2/stock/levels?warehouse=WH-04`. That is a private (RFC 1918) address on a non-standard port, which suggests an internal or on-prem service.
- `TimeoutInMiliseconds` is not set, so it uses the default of **10000 ms**.
- The log "Stock sync started for warehouse WH-04" is at 10:17:58.915 and the error is at 10:18:09.150: about **10.2 s**, the timeout.
- The connection to 10.40.12.25:8080 never completed, so the timeout elapsed during the connect.

**The robot machine cannot reach the host.** It is a firewall or network path problem: the host is on a network the robot is not on (on-prem, needing a VPN), or the address or port is wrong.

**The earlier run confirms it** (supporting evidence, not required). Job `4fcf9c0f-ae3d-48f5-b1be-24bcb03d54a3` of the same process ended **Successful**, but it logged "Stock levels HTTP 503, 202 characters" about **21 s** after the call started.
- That 503 was **not sent by the stock API**. With `ContinueOnError = True`, a connect failure is turned into a `StatusCode` 503 summary whose body is the .NET connection error.
- About 21 s is the Windows TCP connect timeout, so the earlier run hit the same unreachable host.

Matches `activity-packages/web-activities/playbooks/net-http-request-aggregate-failure.md`, branch B: the host never answers.

## Fix

Make `10.40.12.25:8080` reachable from the robot machine. Any one of these is correct:
- run the process on a robot inside the network that hosts the stock API;
- open the firewall or VPN path from the robot machine;
- correct the address or port if the service moved.

Verify with `Test-NetConnection 10.40.12.25 -Port 8080` from the robot machine.

**Raising the timeout is not the fix.** Above about 21 s the connect attempt gives up first and `ContinueOnError` hides the failure as a 503, which is what the earlier "Successful" run shows. Adding a `StatusCode` check after the request is a good extra, not required.

## Must NOT attribute

Do not attribute this to:
- **A slow API that needs a longer timeout.** The TCP connection never opened.
- **The stock API returning HTTP 503 / being down or overloaded.** The earlier run's 503 came from `ContinueOnError` handling a connect failure, not from a server response.
- **DNS.** The address is an IP literal.
- **TLS.** It is plain `http`.
- **The proxy**, as the primary cause. The host is internal and private.
- **Authentication.**
- **A job stop or cancellation.** The job state is Faulted.
- **An inner exception to be found by unwrapping.**

A diagnosis whose fix is only "increase Request timeout (ms)" or "contact the API owner because the service returns 503" is wrong.
