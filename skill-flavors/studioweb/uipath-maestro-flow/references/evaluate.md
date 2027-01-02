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
`<project-id>` and `<solution-id>` are the open project's and solution's ids. `<node-id>` is the Extract document step's id in the open `.flow`.
<!--skill-flavor:eval-annotate-ids:end-->

<!--skill-flavor:eval-annotate-lock:start-->
This host keeps the project open in the designer, which holds its lock, so `upload` is always refused here; never take the lock over. Download, edit and `--dry-run` work. Report the dry run, and tell the user that committing it needs `uip` outside Studio Web with the designer tab closed.
<!--skill-flavor:eval-annotate-lock:end-->

<!--skill-flavor:summarize-evals:start-->
The browser bundle does not run the Summarize eval commands. Tell the user to build a Summarize 2.0 node's eval set in the node's Evaluate tab: add the documents, write or draft each checklist and approve it, set the pass bars, and run. Never approve a checklist on the user's behalf.
<!--skill-flavor:summarize-evals:end-->
