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

1. Resolve each name or email the request gives:
   - User, by the full email:
     `uip admin users list --search "<EMAIL>" --limit 1000 --output json --output-filter "[?Email=='<EMAIL>' && IsActive].Id"`.
     Keep `--limit`: `--output-filter` is refused without it.
   - Group: `uip admin groups list --output json --output-filter "[?Name=='<GROUP_NAME>'].Id"`.
   - One id: write it.
   - No id, or the filtered command fails (a name with `'` in it breaks the
     filter): run the same command without `--output-filter`. Compare
     `Email` or `Name` ignoring case, and for a user keep only records with
     `IsActive` true. A single match is the id.
   - Still no id, or more than one: keep the marker, and report the
     recipient under `Needs:` with what the lookup returned.
2. Never write an email or a name as `target`, and never guess an id.
3. Before `uip solution upload` or `uip solution publish`:
   - A `target` that is still a marker: do not run it. Report each one under
     `Needs:` with its escalation and the name the user gave.
   - An email `target` this build or edit did not write (an existing plan):
     report it under `Needs:` and ask the user to resolve it or to publish
     as is. A request or pre-approval that names publishing is the answer.
     When no user can answer, do not run it.
