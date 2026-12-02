---
confidence: medium
---

# IS Connection Disabled (403)

## Context

What this looks like:
- A deployed agent job or `uip agent debug` run faults during an IS tool call
- `uip traces spans get <trace-id> --output json` contains a `toolCall` span whose `ATTRIBUTES.error` contains:
  ```
  Your connection has been temporarily disabled due to multiple unsuccessful attempts. To restore access, please reauthenticate
  ```
  or `Failed to execute IS Event call: HTTP Status: 403 - Forbidden`
- Error appears on first IS call in the run; no successful IS calls precede it
- Applies to OAuth2 authorization code connections only — client credentials flows are not affected by this lockout mechanism

What can cause it:
- IS disabled the connection after failing consecutively to refresh the token (protective lockout)
- Repeated IS health-check failures cascaded into a lockout independently of credential validity
- Connected app credentials (OAuth client secret, API key) were rotated on the external system after the connection was created
- An IS administrator manually disabled the connection

What to look for:
- Whether the error says "temporarily disabled due to multiple unsuccessful attempts" (lockout) vs. a generic 403 (external system permissions changed)
- Whether other automations using the same IS connection started failing at the same time — shared lockout vs. single-agent issue
- The connection name or ID in the span — needed to target the re-authentication command
- The IS connection list may show the connection as "Connected" even when it is locked out — `uip is connections ping` is required to confirm the actual state

## Investigation

1. Get the spans for the failing run. If you already have a trace ID, use it directly. If you only have an Orchestrator job key, resolve it through traces:

   ```bash
   uip traces spans get <trace-id> --output json

   # or
   uip traces spans get --job-key <job-key> --folder-path "<folder-path>" --output json
   ```

2. Find the faulting `toolCall` span and extract IS connection details:

   ```bash
   uip traces spans get <trace-id> --output json \
     | jq '[.Data[] | (.Attributes | fromjson? // {}) as $a | select($a.error != null) | {name: .Name, spanType: .SpanType, error: $a.error}]'
   ```

   Note the connection name or ID from the error text or span name.

3. List IS connections to identify the connection:

   ```bash
   uip is connections list --output json \
     --output-filter "[?Name == '<connection-name>'].{id: Id, name: Name, connector: ConnectorName, state: State}"
   ```

4. Ping the connection to confirm lockout:

   ```bash
   uip is connections ping <connection-id> --force-refresh --output json
   ```

   A failed ping or authentication error confirms the lockout.

## Resolution

**If locked out — re-authenticate:**

  ```bash
  uip is connections edit <connection-id>
  ```

<!--skill-flavor:headless-sign-in-1:start-->
  Completes OAuth re-authentication in the browser, lifting the lockout. For basic, API key, personal access token or custom auth, the uipath-platform skill describes how to create and sign in a connection with no browser. Check `uip is connections create --help` for `--field` first.
<!--skill-flavor:headless-sign-in-1:end-->

**If credentials were rotated on the external system — update credentials and re-authenticate:**

  On the external system (e.g., Salesforce > Connected Apps), regenerate the client secret. Then:

  ```bash
  uip is connections edit <connection-id>
  ```

  Complete the OAuth flow with the new credentials.

**If manually disabled by an administrator:**
- Coordinate with the admin — re-authenticate only after root cause of repeated failures is resolved
- Once approved: `uip is connections edit <connection-id>`

**If lockout recurs within hours after re-authentication — escalate:**

  Recurring lockouts indicate an underlying connector-level issue (misconfigured OAuth scopes, provider-side rate restriction, or external system instability) that re-auth temporarily masks. Capture the connection ID and the recurrence pattern, then escalate to the Integration Service team — `uip is connections edit` alone will not resolve this.
