# Action App folder

<!-- RULE:case.action.app-folder -->
`app: { name, folder }` names the Action App an action task opens. `folder`
depends on where the app is deployed.

- **An app built in the same solution as the case:** write
  `folder: 'solution_folder'`. Do not write a tenant folder such as
  `'Shared'`: that binding names a tenant app, not the app in the solution.

  ```ts
  .action({ title: 'Approve', recipient: 'approver@corp.com', app: { name: 'ApprovalApp', folder: 'solution_folder' } })
  ```

- **An app deployed outside the solution, or a standalone case project:**
  write the app's tenant folder, e.g. `folder: 'Shared'`.

- **A decompiled plan:** the Case Designer binds an in-solution app by its
  bare name with no folder. Leave the app binding as decompile writes it. Do
  not change its `folder` to `'solution_folder'` or to a tenant folder.

`case validate --strict` accepts every one of these shapes, so it does not
catch a wrong folder. Check the folder before `upload`.
