/**
 * CAPABILITY: fill a connector input from a LOOKUP.
 *
 * `project` and `issuetype` are picker fields: the connector sends a key or an
 * id, and the author knows only the name. Write the name with
 * `lookup('<connector>', '<operation>', '<field>').by('<matches on>', '<value>')`
 * and let `registry prepare ... --resolve` record the value the connector sends,
 * once, in the resolution ledger. The page `registry describe <node type>`
 * prints says which fields are lookups and what each matches on.
 *
 * A plain input (`issueId`, a path parameter) is written as a value or an
 * `input()` reference. Until the ledger answers the lookups and the connection,
 * `check` prints each command to run (`LOOKUP_UNRESOLVED`, `LEDGER_ROW_MISSING`);
 * run them, then run `check` again.
 *
 * Generic scenario: look an issue up by id in the support desk's Jira project.
 */
import { flow, connector, lookup, input, out, script, tmpl, types, type FlowVars } from '@uipath/maestro-builder-sdk';

const SUPPORT = { connection: 'Support Jira', folder: 'Shared' } as const;

export default flow('issue-lookup')
  .name('IssueLookup')
  .version('1.0.0')
  .input({ issueId: types.string })
  .output({ outcome: types.string })
  .step('getIssue', connector('uipath-atlassian-jira', 'get-issue', {
    project: lookup('uipath-atlassian-jira', 'get-issue', 'project').by('name', 'Support Desk'),
    issuetype: lookup('uipath-atlassian-jira', 'get-issue', 'issuetype').by('name', 'Task'),
    issueId: input('issueId'),
  }, SUPPORT))
  // A 404, or any connector failure, lands here instead of faulting the run.
  .onError((h) => h.return({ outcome: tmpl`notfound:${input('issueId')}` }))
  .step('report', script(report))
  .return({ outcome: out('report') })
  .build();

function report($vars: FlowVars) {
  const issue = $vars.getIssue.output;
  return 'found:' + issue.key + ' for:' + $vars.start.output.issueId;
}
