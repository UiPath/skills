<!--skill-flavor:gate-first-line:start-->
<Name>: outline ready (draft mode). <One sentence if a lookup failed, the request forbids tenant calls so nothing was looked up, or an ending is not drawn yet.>
<!--skill-flavor:gate-first-line:end-->

<!--skill-flavor:gate-path-line:start-->
<"The outline is on the canvas." when the target is the open plan, else "Open <Project> from the Explorer to see the outline.">
<!--skill-flavor:gate-path-line:end-->

<!--skill-flavor:gate-path-rule:start-->
Write the sentence word for word: no path, no link.
<!--skill-flavor:gate-path-rule:end-->

<!--skill-flavor:gate-uploaded-rule:start-->
<!--skill-flavor:gate-uploaded-rule:end-->

<!--skill-flavor:gate-not-checked-rule:start-->
Write `not checked` only for a box whose lookup ran and failed, or when the request forbids tenant calls. Any other box you have not looked up is not a reply line yet: run its lookup first.
<!--skill-flavor:gate-not-checked-rule:end-->

<!--skill-flavor:gate-retry:start-->
When a box is missing, run steps 2 and 3 of the [Validation loop](../SKILL.md#validation-loop) once more and search again. When one is still missing, send no gate reply. Tell the user in one sentence that the outline did not reach the plan file.
<!--skill-flavor:gate-retry:end-->
