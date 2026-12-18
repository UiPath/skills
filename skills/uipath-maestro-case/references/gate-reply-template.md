# Draft Gate Reply

The reply that ends a draft-mode turn at the approval gate. Read this file in full before you write that reply. The skeleton and its loop are in [draft-skeleton.md](draft-skeleton.md); the resource lookup is in its [Find the resources](draft-skeleton.md#find-the-resources).

Reply in this shape and keep every line. Only the first line's second sentence is optional. The question and its three options are fixed:

```text
<!--skill-flavor:gate-first-line:start-->
<Name>: outline ready<, uploaded> (draft mode). <One sentence if the upload or a lookup failed, the request forbids tenant calls so nothing was looked up, the Studio Web copy could not be checked, the upload to an existing solution waits for the user's go-ahead, you kept the user's Studio Web edits, the Studio Web copy changed during the turn, the new solution took another name, or an ending is not drawn yet.>
<!--skill-flavor:gate-first-line:end-->
<!--skill-flavor:gate-path-line:start-->
<Data.DesignerUrl on its own line when it uploaded, else the plain local <project>/<plan> path, never a link or in backticks>
<!--skill-flavor:gate-path-line:end-->

- <stage name> / <box label exactly as its .task() name spells it>: <status>

Is this the case you want?
1. **Build it**: make every task work.
2. **Change it**: tell me what to add, remove, or move.
3. **Keep it**: stop here with this outline.
```

<!--skill-flavor:gate-uploaded-rule:start-->
Write `, uploaded` only when this turn's upload succeeded.
<!--skill-flavor:gate-uploaded-rule:end-->

## Nothing before the first line

This reply is your whole final message. Its first characters are the case name.
When your last tool call returns, do not comment on its result: your next words are the `<Name>:` line.
Write nothing before that line: not a status or validation sentence (`Valid`, `zero errors`, `Uploaded`), not an introduction ("Here is the outline:"), and not a `---` separator.
What a lookup found goes on the box lines. Why a lookup failed goes in the first line's one sentence. Steps you ran or skipped are not reported, except what that sentence carries.
When the request forbids upload, the one sentence never mentions the upload: no sentence that it was skipped, deferred or not performed.
A progress note belongs in a message before your last tool call. The message after it holds the gate reply and nothing else.

## The path line

<!--skill-flavor:gate-path-rule:start-->
When the path line is the local path, write the plain path, such as ClaimIntake/ClaimIntake/caseplan.case. Never write a Markdown link, whatever its text, and never use backticks.
Write the path relative to the folder the session started in, solution folder included: never an absolute path, and not relative to the folder you ran the loop in.
<!--skill-flavor:gate-path-rule:end-->

## The box lines

List every blank box, stage by stage in plan order, and nothing else: not the trigger, a stage on its own, a rule or the case's completion.
A box line is the box's stage name, ` / `, and the box's label exactly as its `.task()` name spells it, `→ variable` suffix included. Never add an entry condition, an outcome name or a route: `- Review / Adjuster review [Human task]`, not `- Review / Adjuster review [Human task] (when the amount is 1000 or more)`.
After the label, write `: ` and exactly one status:

- `<resource> in <folder>`: the resource's name with its folder. Leave out ` in <folder>` for a row with no folder name.
  A connection's name is its `Connector`, then its `Connection`: `Slack finance-alerts in Finance`.
- `<A> in <folder> or <B> in <folder>, which one? Build it takes the first`: the two candidates and the default *Build it* takes.
- `none yet, create it or name one`
- `not checked`
- `no resource needed`

Write the fixed phrases word for word.
Give each box one short clause. Write no task type ids, no build-time plans and no alternatives for the kind.
<!--skill-flavor:gate-not-checked-rule:start-->
Write `not checked` only for a box whose lookup ran and failed, when the request forbids tenant calls, or when this run found no `uip login`. Any other box you have not looked up is not a reply line yet: run its lookup first.
<!--skill-flavor:gate-not-checked-rule:end-->
A reply with a `not checked` line carries the first line's one sentence: say what you could not check and why.
When the request forbids tenant calls, start that sentence word for word with `The request forbids tenant calls, so the tenant was not read`. Put any other first-line topic, such as an ending not drawn yet, after a semicolon in the same sentence.

## Nothing else

Do not describe the shape in any other form.
Send no `Case:` or `The shape:` line, no drawn diagram or code block, no line about a stage's entry or exit rule or the variable it reads, no table, no heading and no step log.
The canvas, or the box lines when there is no upload, already shows the shape. The chat panel is narrow: anything extra pushes the question out of view.
That also rules out an explanation of a validation warning, a note about a default you chose (beyond the first line's one sentence), and a question of your own (a deadline, which app). Anything the user should settle waits for *Change it*.
A which-of-two resource question, with the default *Build it* takes, is the exception: it goes on its box line, in this same message.

Before you send it, compare the message with the template line by line and delete every line the template does not have.

## End the turn

Send this reply only when, in this turn or the interrupted turn it resumes, `validate` reported `Data.Status: "Valid"` on the target plan and the target contains `"displayName": "<label>"` for every box's label.
Search the target for each label. `compile`'s counts cannot show this.
On a *Change it* round, also check that each changed box's label in the target equals its new `.task()` name.
<!--skill-flavor:gate-retry:start-->
When a box is missing, run the [Steps](draft-skeleton.md#steps) loop into the target once more (upload again when this turn uploaded) and search again. When one is still missing, send no gate reply. Tell the user in one sentence that the outline did not reach the plan file.
<!--skill-flavor:gate-retry:end-->
Send this reply as your final message and end the turn.
When a turn carries no new user instruction and only resumes after an interruption that came after you wrote this reply, send that reply again, unchanged and whole, as this turn's final message. Any new user message is a normal turn.
Ask the gate question in the message, not with a pick-list or question tool: a pending question keeps the turn open, and Studio Web locks the canvas while a turn runs, so the user could not review the shape they are asked to approve.
The user answers in their next message, with a number, an option name, or the change they want. Then read [After the answer](draft-skeleton.md#after-the-answer).
Never leave the outline only in your reasoning: a user who sees only the question cannot judge the shape.
