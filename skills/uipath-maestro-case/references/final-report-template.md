# Final report — the end of every build

Every build ends its turn with this report: a plain request to build or edit a case (`auto mode`), and *Build it* after a [draft gate](draft-skeleton.md#after-the-answer).
The skeleton's own gate reply is a different template ([gate reply](gate-reply-template.md)). A turn the [Stop rule](../SKILL.md#workflow) ends is not a build and sends no report.
Read this file in full once `validate --strict` passes, fails only because tenant resources are missing, or you stop on a finding you cannot fix, before any upload or other closing tool call.
When the request already named the next step (*publish it*, *debug it*), do it first and report its result here, but only when `validate --strict` passed and no resource is missing. Otherwise skip that step and say in the first line's one sentence what stopped it.

## Upload the built case

<!--skill-flavor:final-upload:start-->
Upload only when the request asks for it, or when the last draft gate reply said `, uploaded`, and only after `validate --strict` passed on the plan as it is now.
When it did not pass, keep the build local and skip the upload, so the Studio Web copy keeps what it had. Say so in the first line's one sentence.
Then run `uip solution resources refresh --solution-folder "<SolutionDir>" --output json` and `uip solution upload "<SolutionDir>" --output json`. The returned `Data.DesignerUrl` goes on the path line.
When this run did not create the solution, the upload first needs the user's consent: a request to upload or publish that solution counts. When that consent is missing, do not ask in this reply: skip the upload and say in the first line's one sentence that it waits for the user's go-ahead.
After a gate reply that said `, uploaded`, the cloud-copy check of [After the answer](draft-skeleton.md#after-the-answer) owns this upload: it uploads its second download, not `<SolutionDir>`.
When that check tells you not to upload, skip the upload and say why in the first line's one sentence.
<!--skill-flavor:final-upload:end-->

## The reply

Reply in this shape, dropping lines that do not apply:

```text
<!--skill-flavor:final-first-line:start-->
<Name>: built, validated<, uploaded><, run> (<draft|auto> mode). <One sentence when this file calls for it, or when you kept the user's Studio Web edits.>
<!--skill-flavor:final-first-line:end-->
<!--skill-flavor:final-path-line:start-->
<Data.DesignerUrl on its own line when the upload returned one, else the plain local <project>/<plan> path, never a link or in backticks>
<!--skill-flavor:final-path-line:end-->

- <what changed, one line each, at most 5 lines in all>

Needs: <...>
Assumed: <...>  Unverified: <...>
```

The first line names the mode as literal text, in place of `<draft|auto>`.
Write `(draft mode)` for any run that stopped at a draft gate, including after *Build it*. Write `(auto mode)` only in a run that never stopped at a gate.
<!--skill-flavor:final-status-rule:start-->
Write `, uploaded` only when this turn's upload succeeded. Write `, run` only when this turn ran the case with the user's consent and the run started.
When the upload failed, or a run failed or timed out, say so in the first line's one sentence.
<!--skill-flavor:final-status-rule:end-->

When `validate` has not passed since your last change (it failed, or you stopped before it ran), a tenant resource is missing (no connection, agent, process or app to bind), a task is still `unresolved`, or every trigger is still a placeholder, which cannot start the case (the last three even when `validate` passes), the first line writes `not runnable yet` in place of `validated`.
Drop `Needs:` when nothing is missing.

The three closing lines carry everything else this skill tells you to report:

- `Needs:` each missing tenant resource in the user's words (`a Slack connection`, `the claim triage agent`), each task still `unresolved` with the work it stands for, each placeholder trigger with what the user must set in the designer ([Triggers](case-runtime.md#triggers-and-live-payloads)), and each case input the user must fill before go-live.
- `Assumed:` each value you picked that the request left open, each resource or connection you chose among several, with its folder, and each assignee the user did not name as the production assignee, with what going live changes ([Action recipients](case-runtime.md#action-recipients-and-the-go-live-trap)). A solution you created because the request named none goes here too.
- `Unverified:` what no check proved ([Evidence boundary](../SKILL.md#evidence-boundary)): a run you did not make, and each `validate` finding you report as unfinished, with its code's meaning in the user's words.

Report each finding as one clause in the user's words that names its stage or task. No warning codes, and no word about warnings anywhere else in the reply.
A stop that [Brownfield editing](case-runtime.md#brownfield-editing) tells you to report with its code keeps the code, and the issues link when that section gives one, on `Unverified:`.
So does a refused row that [Stage routing](case-runtime.md#stage-routing) tells you to report with its code.

<!--skill-flavor:final-path-rule:start-->
The path line belongs to this final message.
A Studio Web link shown earlier in the turn, before a tool call, does not count: write it again here, on its own line.
When the path line is the local path, write the plain path, such as ClaimIntake/ClaimIntake/caseplan.case, not a Markdown link and not in backticks. Write it relative to the folder the session started in, solution folder included, never as an absolute path.
The path line, link or path, is flush-left: no space or indent before it.
<!--skill-flavor:final-path-rule:end-->

Write every line in the user's words: say what each stage or task now does.
A change line never reports validation, a check or a command you ran: the first line already says `validated`.
Write no task type ids, connector keys, object or operation names, binding or placeholder terms, and no file names other than the path line.

This reply is your whole final message. Its first characters are the case name: write no status sentence or introduction before the `<Name>:` line.
When a turn carries no new user instruction and only resumes after an interruption that came after you wrote this report, send that report again, unchanged and whole, as this turn's final message. Any new user message is a normal turn.
Send nothing beyond these lines: no extra sections, headings, tables, numbered lists, questions or suggested next steps.
When there are more than five change lines, merge related stages into one line each, and fold anything else the user must act on into `Needs:`, `Assumed:` or `Unverified:`.
Before sending, check the message against the template line by line and delete every line the template does not have.
