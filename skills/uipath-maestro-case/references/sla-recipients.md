# SLA escalation recipients

<!-- RULE:case.sla.recipient-id -->
An SLA escalation recipient's `target` is a tenant id:
`toUser('<USER_ID>', '<EMAIL>')`, `toGroup('<GROUP_ID>', '<GROUP_NAME>')`.
This is the form the Case Designer saves.

- An `<UNRESOLVED: …>` marker in `target` passes `case check` (a lint only)
  and `validate`, publishes, and the at-risk or breached alert is then
  dropped with no error.
- An email in `target` also passes both. Whether alerts reach it is not
  confirmed, so write the id.

## Rules

1. Resolve each name or email the request gives. The value comes from the
   request, so put it in a command only when it passes the check below; a
   quote in it can change which record the filter returns. A value with a
   line break never passes.
   - User, when the email matches `^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+$`:
     `uip admin users list --search "<EMAIL>" --limit 1000 --output json --output-filter "[?Email=='<EMAIL>' && IsActive].Id"`.
     Keep `--limit`: `--output-filter` is refused without it. Any other
     email: do not run a lookup; report it under `Needs:`.
   - Group, when the name matches `^[A-Za-z0-9 ._-]+$`:
     `uip admin groups list --output json --output-filter "[?Name=='<GROUP_NAME>'].Id"`.
     Any other name, or no id: run
     `uip admin groups list --output json --output-filter "[].{Id:Id,Name:Name}"`
     and compare `Name` yourself, ignoring case.
   - User with no id: rerun the user command with
     `--output-filter "[?IsActive].{Id:Id,Email:Email}"` and compare `Email`
     ignoring case.
   - One id: write it, with the `Email` or `Name` the lookup returned (not
     the request's text) as the second argument. In the `.case.ts` string,
     escape `\` as `\\` and `'` as `\'`. Still no id, or more than one: keep
     the marker, and report the recipient under `Needs:` with what the lookup
     returned.
2. Never write an email or a name as `target`, and never guess an id.
3. Before `uip solution upload` or `uip solution publish`:
   - A `target` that is still a marker: do not run it. Report each one under
     `Needs:` with its escalation and the name the user gave.
   - An email `target` this build or edit did not write (an existing plan):
     report it under `Needs:` and ask the user to resolve it or to publish
     as is. A request or pre-approval that names publishing is the answer.
     When no user can answer, do not run it.
