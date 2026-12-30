<!--skill-flavor:scaffolding-gate:start-->
**Scaffolding gate (MANDATORY):** when the request includes creating an agent,
run `uip agent init` before app discovery (the open Studio Web solution already
exists — never create one). An incompatible or missing escalation app rejects
only the guardrail; it does not cancel the requested agent scaffolding.

**Studio Web — add the app to the solution before `resources get`:** in Studio
Web, `uip solution resources get` reads only the resources that the open
solution holds. An app that `resources list --source remote` finds in the
tenant is not in the solution yet, so `get` fails with `GET_ERROR`. In Step 1,
when you find the exact app row, first run:

```bash
uip solution resources add --source remote --kind App --name '<Name from the row>' --folder-path '<Folder from the row>' --output json
```

Then run the Step 1 `resources get` command with the row's `Key`. This `add`
is the only step that is permitted between `resources list` and
`resources get`. If the `add` fails, treat the failure as `GET_ERROR`. When no
exact app row is found, do not run `add`.
<!--skill-flavor:scaffolding-gate:end-->

<!--skill-flavor:escalation-guide-refresh-command:start-->
# Studio Web: no solution resource refresh; declare each tenant resource with
# `uip solution resources add` (Critical Rules, rule 7).
<!--skill-flavor:escalation-guide-refresh-command:end-->
