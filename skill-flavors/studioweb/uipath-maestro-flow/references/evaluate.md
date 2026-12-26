<!--skill-flavor:eval-login:start-->
**Local `add` / `list` / `remove` edit project files.** Starting a run uses the
solution that Studio Web has open, and you are already signed in.
<!--skill-flavor:eval-login:end-->

<!--skill-flavor:eval-no-upload:start-->
Studio Web owns the solution, so `eval run start` finds it. Never upload the
solution here. If a run reports `solution-id could not be resolved`, read the
solution and project ids from the open project, and pass them with
`--solution-id` and `--project-id`.
<!--skill-flavor:eval-no-upload:end-->

<!--skill-flavor:eval-annotate-ids:start-->
`<project-id>` and `<solution-id>` are the open project's and solution's ids. When download lists several Extract document nodes, prefer the one in the open `.flow`, and ask when that flow has more than one.
<!--skill-flavor:eval-annotate-ids:end-->

<!--skill-flavor:eval-annotate-lock:start-->
This host keeps the project open in the designer, which holds its lock, so `upload` is always refused here; never take the lock over. Download, edit and `--dry-run` work. Report the dry run, and tell the user that committing it needs `uip` outside Studio Web with the designer tab closed.
<!--skill-flavor:eval-annotate-lock:end-->
