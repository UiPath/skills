# Open Items Guide — what the target environment needs before the first run

Written last, for the engineer who deploys the build, often on another machine and Orchestrator connection: strictly what the target environment needs before the automation runs there, whenever it needs at least one setup step (a package to deploy, an asset, a queue, a trigger, a connection, a machine prerequisite); with none, no file. Build results, verdicts and review notes stay in the completion report ([completion-report-guide.md](completion-report-guide.md)). Templates are indented here and written without the indent.

## Files and placement — every file

In the hand-off folder ([handoff-guide.md](handoff-guide.md); of a build by [execution-guide.md](execution-guide.md), [completion-report-guide.md](completion-report-guide.md)), never inside a project folder (it would ship in the package) or the solution folder:

| Executed genome | Files |
|---|---|
| A build by [new-automation-build-guide.md](new-automation-build-guide.md) or [rebuild-guide.md](rebuild-guide.md), and a `change` | `open-items.md` alone, whatever the number of projects: every project's steps in the same sections, each step naming its project where only one needs it |
| A build by [execution-guide.md](execution-guide.md) | `open-items.md`, plus `open-items/<project-slug>.md` for every project built — per project, not per component: a split that materialises one component as several projects gives each project its own file |

Slugs follow [genome-reading-guide.md § File Naming and Location](genome-reading-guide.md).

## Content — every file

Every step the target environment needs, whether or not this run did it in its own tenant, where a resource it created does not exist. The steps come from Platform Dependencies (each resource a project reads under the configuration answers, with its row's settings), the Deployment's packaging and route, Target Applications, the configuration answers and the projects built; each environment's folders, robot accounts and machines are the engineer's to complete, since the genome names none. One section per kind of setup, in the order below, so nothing a trigger starts runs before its setup: **Access, Package and deployment, Assets, Others and Triggers always**, "None." when empty; **each other UiPath service the automation uses its own section, named after it** (Queues, Storage Buckets, Integration Service, Data Fabric, Action Center, Document Understanding, Test Manager, Context Grounding, …), after Package and deployment and before Others. A build that replaces an automation still in use ends its file, or its solution file, with a Cutover section: a refactor's as [refactor-guide.md § Cutover](refactor-guide.md) states, a migration's as § Cutover below.

Rules:

1. **Write for the person who sets up the environment**, whom an agent with the tooling can stand in for: full sentences, one step per checkbox, each detail on its own line, names in backticks, each section opening with what to do; no shorthand, symbols for words or internal vocabulary (genome section names, split options, step numbers); of the template's alternatives in angle brackets, only the one that applies.
2. **Assets are one block per asset, credentials included.** Its type is the Orchestrator asset type; a setting gives this build's value, to set per environment. A credential gives its username exactly as the source or the configuration answers spell it, never built from the asset's name or from a domain other accounts share; an account the source does not spell out in full is written as far as it is known and listed as a question. Under a solution deployment a value is set, and later changed, only through the deploy configuration (`uipath-solution`): the deploy refuses an asset it gets no value for, and the next upgrade puts back a value changed on the asset itself. A Secret asset gives no value: the engineer enters it in Orchestrator. In a migration, a credential and a Secret asset name where the source holds the value — the settings file and key, or the data file, row and column — so the engineer finds it without searching the export. The password and the secret never appear in an open-items file. Description is the asset's Orchestrator description, from the Configuration Question or Platform Dependencies row it came from.
5. **Triggers come from the split and trigger answers:** type, schedule or queue, and runner count per process. A time trigger also gives its cron expression and time zone in the form the trigger takes them, and every trigger the values it passes to the process's arguments, so the engineer types them as written.
6. **The solution file holds the steps several projects share** — the folder, packages and deployment (with several solutions, each solution's folder and deploy step, in the deploy order the genome's Deployment gives), a queue between projects, a shared connection or asset — in the same sections, and ends with one line per project linking its file, with that project's step count. A step that spans projects is written once, in the solution file; a project file links to it instead of repeating it.
7. **A project file holds that project's own steps** in the same sections: its assets, its process and triggers, its Others items.
8. **Others holds every setup step outside UiPath's services.** Network access is one item listing every host the robot must reach — each target system's hosts, the identity and API endpoints behind it, the hosts a desktop client calls itself, or a line saying the build does not know them (a client can have its hosts built in rather than configured), the mail relay with its port — taken from the build's configuration answers and Target Applications, as values to set per environment. Robot machine setup is Others too: the applications installed and signed in (from Target Applications), the UiPath browser extension and its settings (allowed in incognito mode when the automation runs the browser incognito), accounts and permissions inside a target system, certificates.
10. **Behaviour the design rests on that no run against a tenant showed and no owning skill states is a Verify first step**, in the section of its service: a queue transaction held open, a reference filter, a listing by item state, a call to an entity that does not exist yet. The step says what to run on a test robot and what to expect; a failure there changes the design, not a setting. Behaviour an owning skill states is built as it states, never left to the tenant.
11. **A change build's open items upgrade the deployed automation, never deploy it again.** A deployed solution moves to the new version through `uipath-solution`'s upgrade of a deployed solution, which keeps its configuration; a package deployed without a solution has its process moved to the new package version through `uipath-platform`, its settings left as they are. Every configured value and binding override the deployed process holds stays, since the next run reads them. A component the change withdraws is retired, with its processes and triggers, once the upgraded automation runs ([existing-project-guide.md § A change build](existing-project-guide.md)); Access names the folder the automation already runs in; and Triggers neither creates nor switches on a trigger that exists, changing only the triggers the change names.

## Always-present sections — every file

    # Open items: <project or solution> in <target environment>

    Complete these steps in order in the target Orchestrator before the automation's first run. Tick each box when the step is done.

    ## Access
    Give the automation a folder and the robots that run it.

    - [ ] <Create or choose the folder **`<folder>`** | Name the new folder the solution's deployment creates, **`<folder>`**, and the folder it goes under, `<parent folder>`; once the deployment has created it, give it these | Use the folder **`<folder>`** the deployed automation runs in; it exists, so nothing is created>.
      - Robot accounts: `<accounts>` (unattended)
      - Machines: `<machine or machine template>`
      - Roles: `<roles>` for the people who operate the automation

    ## Package and deployment
    Publish the packages first, then deploy them to the folder.

    - [ ] Publish the library **`<Library>`** version `<version>` to the `<feed>` feed. Do this before the projects that use it.
    - [ ] Deploy **`<package or solution>`** version `<version>` to the folder `<folder>`.
      - A solution deployment also creates the queues and assets the solution declares, the assets with the values its deploy configuration gives. The sections below then check their settings.
    - [ ] Upgrade the deployed **`<solution or process>`** in the folder `<folder>` to version `<version>`, keeping its configured values and binding overrides. <A change build, in place of the Deploy step.>
    - [ ] Retire **`<process>`** and its triggers <at the point rule 11 gives>. <A change build that withdraws a component.>
    - [ ] Pack **`<project>`** with the analyzer rule `<rule>` ignored, as the build did: <why the project breaches it>. A governance policy that disables the rule replaces this step. <Only when the build accepted an analyzer error.>
    - [ ] Mark the test cases of **`<project>`** Publishable in Studio, then pack it: a test package carries only Publishable test cases. <Only when the build left them in progress.>

    ## Assets
    <Create each asset in the folder `<folder>` unless the asset says otherwise | Set each asset's value in the solution's deploy configuration before the deploy, and change it later only through that configuration>. The values are the ones the build used; replace them with this environment's values.

    - [ ] **`<AssetName>`**
      - Type: <Text | Integer | Bool>
      - Value: `<the build's value>` (replace it with this environment's value)
      - Description: <what the automation uses it for>
    - [ ] **`<CredentialAssetName>`**
      - Type: Credential
      - Value: the username is `<account>`; enter the password in Orchestrator. It is not written in this file.
      - Where the source holds the password: <the settings file and key, or the data file, row and column>. <Only in a migration.>
      - Description: <which system it signs in to, and as whom>

    ## Others
    Setup outside UiPath that the robot machines and the network need.

    - [ ] Allow outbound network access from the robot machines to these hosts. They are the endpoints the build used; use this environment's equivalents.
      - `<host>`: <what the automation uses it for>
      - `<host>:<port>`: <what the automation uses it for>
    - [ ] Install `<application>` on the robot machines and sign it in with `<account>`.
    - [ ] Use robots that can run this project: <Windows unattended or testing robots on a machine template in the folder; a Windows project does not run on serverless robots>, with a Robot that supports `dotNetVersion` `<version>`. <Only for a Windows project, or a target whose robots are older than the build's Studio.>
    - [ ] Make sure the package feeds of this tenant carry the project's dependencies: `<package>` `<version>`, …. <Only for a dependency outside the official feed, or newer than the target's feeds carry.>
    - [ ] Install the UiPath extension in `<browser>` on the robot machines and allow it to run in incognito mode. <Only when the automation opens the browser in incognito.>

    ## Triggers
    Create the triggers last, switched off. <Switch each on once every step above is done | The Cutover section <below | of `open-items.md`> says when each is switched on>: once a trigger is on, the automation starts running. <A change build: only the triggers the change names, as rule 11 states.>

    - [ ] Create **`<TriggerName>`**, switched off.
      - Process: `<process>`
      - Type: <Time | Queue>
      - When it starts: <the schedule in words — the days and the time | when new items arrive in the queue `<QueueName>`>
      - Cron: `<the six-field expression the trigger takes>`; time zone: `<the time zone's ID as Orchestrator lists it>` <Time only>
      - Start arguments: <each argument and the value it is given | none>
      - Runtime: <the runtime type its robots use>; at most <n> at a time
    - [ ] Check that **`<TriggerName>`** exists after the deploy and is switched off. <Instead of Create, for an event trigger the deploy creates with its flow or process; where it is listed: the owning skill's trigger lifecycle.>
    - [ ] Switch **`<TriggerName>`** on. <Not where the build's open items have a Cutover section, in this file or the solution's: it switches the triggers on.>

## Queues — the automation uses an Orchestrator queue

    ## Queues
    Create each queue in the folder. After a solution deployment, check that the queue the deployment created has these settings.

    - [ ] **`<QueueName>`**
      - Folder: `<folder>`
      - Unique reference: <on, so an item whose reference is already in the queue is refused | off>
      - Auto retry: <n> times
      - Retention of completed items: <deleted after <n> days | archived to the storage bucket `<bucket>` after <n> days | kept>
      - Retention of uncompleted items: <deleted after <n> days | archived to the storage bucket `<bucket>` after <n> days | kept>
      - Description: <what one item is, which process adds the items and which process works them>

3. **Queues carry the settings the genome implies:** the unique-reference rule and retry count from the Transactional Shape's outcomes and the split answer, and the retention of completed and uncompleted items from the genome's Queues row or the configuration answers. Where neither states a retention, the step gives the defaults of queue creation, read from `uip or queues create --help`. An archive names a storage bucket in the queue's folder or shared to it, and that bucket is a step of Storage Buckets. A queue the build creates ([platform-resources-guide.md § Creating the resources](platform-resources-guide.md)) takes the same settings. Under a solution deployment the deploy creates the declared queue, and the step checks its settings.

## Storage Buckets — the automation uses a storage bucket

    ## Storage Buckets
    - [ ] **`<Bucket>`**
      - Folder: `<folder>`
      - Description: <what the automation stores there>

## Integration Service — the automation uses a connection

    ## Integration Service
    - [ ] Create the **`<Connector>`** connection in the folder `<folder>` and sign it in with the account `<account>`.

## Data Fabric — the automation uses a Data Fabric entity

    ## Data Fabric
    Create each entity from its JSON definition below: save it as a file and run `uip df entities create "<Entity>" --file <file>`, or enter the same definition in Data Fabric by hand. Then give the robot accounts access to the entity and load its records.

    - [ ] Create the entity **`<Entity>`** in <the folder `<folder>` | the tenant> and give `<accounts>` <read | read and write> access to it.

      ```json
      <ENTITY_DEFINITION_JSON>
      ```
    - [ ] Load the records into **`<Entity>`** from the files in the folder `<records folder>` next to this file, one command per file: `uip df records insert <entity-id> --file <file>`. Then check each data set's record count against `<counts file>` in the same folder.
      - Data sets with no records yet: `<names>`. Their test cases show as failed in Test Manager until a record is added.
      - Values the build masked: `<data set>`, row `<row>`, field `<field>`. Enter this environment's value in that record before running the test cases that use it.
    - [ ] Create every entity with exactly the name and fields of its definition above: the package reaches its entities by name in the tenant it runs in, so it needs no change. To edit the project in Studio against this tenant, first update its Data Fabric entities from this tenant, keeping the namespace **`<namespace>`**. <Only when this tenant is not the build tenant `<build tenant>`.>

4. **A Data Fabric entity is one JSON definition, in the file format `uip df entities create --file` accepts.** Take that format from the CLI (`uip df entities create --help`), never from memory, and build the definition from the entity's fields in Platform Dependencies. The engineer can then create the entity from the file as it is. Robot access is read, or read and write where a process writes the entity's records. The test-data entity ([test-execution-guide.md § Data kept in a store](test-execution-guide.md)) gets the load of its records, handed over in a folder next to the open-items file — never in a project — as files of at most the batch the insert accepts, with the record count per data set. The data sets with no records name the test cases that fail until testers add them, and a value the masking of secrets replaced ([source-migration-guide.md § Migration preflight](source-migration-guide.md)) is named with the record that holds it.

## Test Manager — the build has test components

    ## Test Manager
    Create the Test Manager project and its test cases, then link each test case to its automation in the published package.

    - [ ] Create or choose the Test Manager project **`<project>`**.
    - [ ] Link the test project to it: in `<test project folder>` connect to Test Manager and set **`<project>`** as the default project.
    - [ ] Create each test case and link it to its automation in **`<package>`** version `<version>`:
      - **`<test case>`**
        - Description: <what the case proves, from the source's description>
        - Steps: <one manual step per source step: what it does and what it expects>
        - Labels: `<labels>`
        - `<custom field>`: `<value>`
    - [ ] Create the requirement **`<requirement>`** and add its test cases: `<names>`.
    - [ ] Create the test set **`<test set>`** in the folder `<folder>` with its test cases, in this order: `<names>`, with `<the values the source's suite passes them>` (source: `<the suite and its name>`). The source ran them `<one at a time | N at once>`.

9. **Test Manager organises the test project as the source organised its suite.** One Test Manager test case per test case built, linked to its automation one by one ([package-doc-errata-guide.md](package-doc-errata-guide.md), Tools): its description from the source object's, its manual steps from the source's steps, its labels from the data set and the folder it ran with, the source object's id as a custom field, a requirement per source folder or business area, and one test set per test component (genome Deployment). A test set the build does not create is an open item that carries what the source's suite states about it, the suite's name, its members' order and the values it passes them, so whoever creates it rebuilds the source's suite; how many the source ran at once is stated as the source's fact, since a test set has no setting for it. Take each command from the CLIs (`uip tm --help`, the project-link commands of `uipath-rpa`), never from memory; the build writes to Test Manager only when the deploy answer works through these steps ([deploy-guide.md](deploy-guide.md)).

## Cutover — a migration of an automation that is still in use

    ## Cutover
    <The old automation stops first:>
    - [ ] Stop the old automation: switch its schedules off and let its running jobs finish.
    - [ ] Switch the triggers above on.
    <Both run side by side for a while:>
    - [ ] Keep the two apart: set `<setting>` to `<value>`. <One line per input, mailbox, queue, account or recipient the new one has of its own in this time.>
    - [ ] Switch the triggers above on, and compare both after each run for `<how long>`: <the outputs to hold side by side, and the differences that are meant>.
    - [ ] Stop the old automation: switch its schedules off and let its running jobs finish. Then set `<setting>` back to `<value>`.
    <In both cases:>
    - [ ] If a run fails, go back: switch the new triggers off, let the running jobs finish, and switch the old schedules on again.

## Any other service

    ## <Service>
    - [ ] <What to create or configure in that service: its name, where it goes, and who uses it.>
