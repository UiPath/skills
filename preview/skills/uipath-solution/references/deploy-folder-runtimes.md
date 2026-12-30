<<<<<<< preview
# Folder Runtime Check

What `uip solution deploy run` and `deploy upgrade` report when the deployment's folder has no runtime for a process's unattended jobs, and how to fix the folder (newer CLI builds only). It also covers [who the jobs run as](#who-the-jobs-run-as), which the CLI does not check.

> For full option details, use `--help` (e.g., `uip or folders runtimes --help`).

## What is checked

On newer CLI builds, once the package is installed, `deploy run` (and `deploy upgrade`) checks that the deployment's folder has a runtime its processes' **unattended** jobs can start on. The check counts machines the folder inherits from its parents. Only the processes whose unattended jobs need a machine in the folder are checked:

| Process type | Starts unattended on (any one, with slots in the folder) |
|---|---|
| RPA process | Serverless, Unattended, NonProduction, TestAutomation, AutomationCloud, AutomationCloudTestAutomation, AppTest, PerformanceTest (plus Development in a Personal Workspace) |
| Test case | Serverless, ServerlessTestAutomation, TestAutomation, AutomationCloud, AutomationCloudTestAutomation, AppTest, Unattended |
| MCP server | Serverless |

Apps, agents, flows, API workflows, functions, cases, business rules and BPMN processes are not checked: Orchestrator gives their jobs a machine without one in the folder. One exception the check cannot see: a **coded** agent needs a serverless machine in the folder, so give its folder one yourself. A coded agent packaged as an RPA `Process` is checked as one, and the serverless half of the fix is the one that applies. Neither is a process the deployment links to an existing one (`deploy config link`): its jobs run in the linked process's folder. Attended runs are licensed per user, not per folder, so the check says nothing about running the process attended from Assistant.

Each process the folder cannot run unattended is one line in `Data.Warnings`. Read the warnings there: that is the source of truth. The same line is also logged as a warning on stderr at the default log level, but `--log-level error` hides it and `--log-file` sends it to the file instead:

```text
Folder 'Shared/MySolutionFolder' has no runtime for unattended jobs of the Process process 'InvoiceBot' (none of ... has slots there): its triggers and the jobs Orchestrator starts will not run until one is assigned. Running it attended from Assistant is not affected. ... Check with: uip or folders runtimes --folder-path 'Shared/MySolutionFolder'
```

The run is still `Result: Success` with its usual exit code. The deployment exists, so do **not** deploy again; fix the folder instead:

```bash
uip or machines list --output json                                   # pick a machine with slots of a type from the table row for the warned process
uip or machines assign "<MACHINE_KEY>" --folder-path '<FOLDER_PATH>' --output json
uip or folders runtimes --folder-path '<FOLDER_PATH>' --output json   # a row of a type from that table row now has Total > 0
```

`<FOLDER_PATH>` is the `Data.FolderPath` the deploy returned. Pick the machine by the table row for the process type the warning names: Unattended or serverless slots for an RPA process, test slots (TestAutomation, ServerlessTestAutomation, AppTest) or Unattended for a test case, the serverless machine for an MCP server. A **Windows** (non-portable) RPA process cannot run on serverless, yet the check counts a serverless machine as enough. For one, assign a machine with Unattended slots even when the folder already has the serverless machine. A brand-new top-level folder often already has the tenant's serverless machine, and some tenants also assign it to the solution folder the install creates, so a deploy there may correctly report nothing for a portable process.

When the check itself cannot run, the single `Data.Warnings` line starts `Could not check that folder ...` and gives the reason. That happens when the login cannot read the folder's runtimes (an external app without the `OR.Machines` scope, say), a lookup fails, or the check does not finish within 10 seconds. Run `uip or folders runtimes` yourself before you rely on the folder. When a user session's read of the deployment's links fails, the warning ends by saying the process may be linked. Then check the linked folder instead. `Data.Warnings` is absent when there is nothing to report.

## Who the jobs run as

A runtime is not enough. An unattended job also needs an identity in the folder: a robot account, or a user with unattended rights. The deploy does not check this, so `Data.Warnings` stays empty. A new top-level folder usually holds only the person who deployed, as Folder Administrator. Unless that person has unattended rights, starting a job there fails with `HTTP 409: Couldn't find any user with unattended robot permissions in the current folder.` (`1671`), and a trigger fires without starting a job.

After a deploy whose processes start from triggers or `jobs start`, check the folder. Skip this for a Personal Workspace and its subfolders: jobs there can run as the workspace owner although the list is empty.

```bash
uip or users list-in-folder --folder-path '<FOLDER_PATH>' --include-inherited --all-fields --limit 1000 --output-filter "[].{Name: UserEntity.UserName, Type: UserEntity.Type, Unattended: UserEntity.MayHaveUnattended, Active: UserEntity.IsActive}" --output json
```

Always pass `--include-inherited`: a subfolder often gets its robot account from the parent, and the list hides it without the flag.

- **An active row has `Unattended: true`:** an identity is there.
- **No such row, but there is a `DirectoryGroup`:** unknown. A group can show `false` although a member has the rights. Say so, and do not report the folder as broken.
- **No such row and no group:** expect jobs to be refused. Tell the user that the deploy succeeded but its unattended jobs cannot run yet. Offer to assign a robot account the tenant already has, or to create one. Do either only after they agree, because both change who can act in the folder.

To assign an existing one, take its key from `uip or users list --output json` (`Type: DirectoryRobot`) and the key of the `Automation User` role from `uip or roles list --output json`:

```bash
uip or users assign --user-key "<ROBOT_USER_KEY>" --folder-path '<FOLDER_PATH>' --role-keys "<ROLE_KEY>" --output json
```

`users assign` replaces the roles the account already has in that folder, so pass those role keys too. To create and import a robot account, load `uipath-platform`; if it is not available, tell the user to add one in Orchestrator under Tenant > Manage Access. Do not deploy again: the folder is what needs the fix.
=======
# Folder Runtime Check

What `uip solution deploy run` and `deploy upgrade` report when the deployment's folder has no runtime for a process's unattended jobs, and how to fix the folder (newer CLI builds only). It also covers [who the jobs run as](#who-the-jobs-run-as), which the CLI does not check.

> For full option details, use `--help` (e.g., `uip or folders runtimes --help`).

## What is checked

On newer CLI builds, once the package is installed, `deploy run` (and `deploy upgrade`) checks that the deployment's folder has a runtime its processes' **unattended** jobs can start on. The check counts machines the folder inherits from its parents. Only the processes whose unattended jobs need a machine in the folder are checked:

| Process type | Starts unattended on (any one, with slots in the folder) |
|---|---|
| RPA process | Serverless, Unattended, NonProduction, TestAutomation, AutomationCloud, AutomationCloudTestAutomation, AppTest, PerformanceTest (plus Development in a Personal Workspace) |
| Test case | Serverless, ServerlessTestAutomation, TestAutomation, AutomationCloud, AutomationCloudTestAutomation, AppTest, Unattended |
| MCP server | Serverless |

Apps, agents, flows, API workflows, functions, cases, business rules and BPMN processes are not checked: Orchestrator gives their jobs a machine without one in the folder. One exception the check cannot see: a **coded** agent needs a serverless machine in the folder, so give its folder one yourself. A coded agent packaged as an RPA `Process` is checked as one, and the serverless half of the fix is the one that applies. Neither is a process the deployment links to an existing one (`deploy config link`): its jobs run in the linked process's folder. Attended runs are licensed per user, not per folder, so the check says nothing about running the process attended from Assistant.

Each process the folder cannot run unattended is one line in `Data.Warnings`. Read the warnings there: that is the source of truth. The same line is also logged as a warning on stderr at the default log level, but `--log-level error` hides it and `--log-file` sends it to the file instead:

```text
Folder 'Shared/MySolutionFolder' has no runtime for unattended jobs of the Process process 'InvoiceBot' (none of ... has slots there): its triggers and the jobs Orchestrator starts will not run until one is assigned. Running it attended from Assistant is not affected. ... Check with: uip or folders runtimes --folder-path 'Shared/MySolutionFolder'
```

The run is still `Result: Success` with its usual exit code. The deployment exists, so do **not** deploy again; fix the folder instead:

```bash
uip or machines list --output json                                   # pick a machine with slots of a type from the table row for the warned process
uip or machines assign "<MACHINE_KEY>" --folder-path '<FOLDER_PATH>' --output json
uip or folders runtimes --folder-path '<FOLDER_PATH>' --output json   # a row of a type from that table row now has Total > 0
```

`<FOLDER_PATH>` is the `Data.FolderPath` the deploy returned. Pick the machine by the table row for the process type the warning names: Unattended or serverless slots for an RPA process, test slots (TestAutomation, ServerlessTestAutomation, AppTest) or Unattended for a test case, the serverless machine for an MCP server. A **Windows** (non-portable) RPA process cannot run on serverless, yet the check counts a serverless machine as enough. For one, assign a machine with Unattended slots even when the folder already has the serverless machine. A brand-new top-level folder often already has the tenant's serverless machine, and some tenants also assign it to the solution folder the install creates, so a deploy there may correctly report nothing for a portable process.

When the check itself cannot run, the single `Data.Warnings` line starts `Could not check that folder ...` and gives the reason. That happens when the login cannot read the folder's runtimes (an external app without the `OR.Machines` scope, say), a lookup fails, or the check does not finish within 10 seconds. Run `uip or folders runtimes` yourself before you rely on the folder. When a user session's read of the deployment's links fails, the warning ends by saying the process may be linked. Then check the linked folder instead. `Data.Warnings` is absent when there is nothing to report.

## Who the jobs run as

A runtime is not enough. An unattended job also needs an identity in the folder: a robot account, or a user with unattended rights. The deploy does not check this, so `Data.Warnings` stays empty. A new top-level folder usually holds only the person who deployed, as Folder Administrator. Unless that person has unattended rights, starting a job there fails with `HTTP 409: Couldn't find any user with unattended robot permissions in the current folder.` (`1671`), and a trigger fires without starting a job.

After a deploy to a folder outside a Personal Workspace, when a trigger or `jobs start` will run its processes unattended, check the folder. In a Personal Workspace, jobs can run as the workspace owner although the list is empty.

```bash
uip or users list-in-folder --folder-path '<FOLDER_PATH>' --include-inherited --all-fields --limit 1000 --output-filter "[].{Name: UserEntity.UserName, Type: UserEntity.Type, Unattended: UserEntity.MayHaveUnattended, Active: UserEntity.IsActive}" --output json
```

Always pass `--include-inherited`: a subfolder often gets its robot account from the parent, and the list hides it without the flag.

- **An active row has `Unattended: true`:** an identity is there.
- **No such row, but there is a `DirectoryGroup`:** unknown. A group can show `false` although a member has the rights. Say so, and do not report the folder as broken.
- **No such row and no group:** expect jobs to be refused. Tell the user that the deploy succeeded but its unattended jobs cannot run yet. Offer to assign a robot account the tenant already has, or to create one. Do either only after they agree, because both change who can act in the folder.

To assign an existing one, take its key from `uip or users list --limit 1000 --output json` (`Type: DirectoryRobot`) and the key of the `Automation User` role from `uip or roles list --limit 1000 --output json`:

```bash
uip or users assign --user-key "<ROBOT_USER_KEY>" --folder-path '<FOLDER_PATH>' --role-keys "<ROLE_KEY>" --output json
```

To create and import a robot account, load `uipath-platform`; if it is not available, tell the user to add one in Orchestrator under Tenant > Manage Access. Do not deploy again: the folder is what needs the fix.
>>>>>>> main
