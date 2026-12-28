# Platform Resources Guide — creating the resources, and a coded app's local run

Bare section numbers below are [execution-guide.md](execution-guide.md)'s.

## Creating the resources

Read when the Platform resources answer creates them ([configuration-questions-guide.md](configuration-questions-guide.md)), once the solution or project exists ([execution-guide.md § 1.5](execution-guide.md)). The session first has that answer's folder created through `uipath-platform` when it is missing, before it creates a resource in it or hands it to a skill, and a folder that cannot be created is an open item the resources that go in it wait on. It then creates each resource the question covers that a project still reads under the configuration answers (an asset for a sender the mail answer replaced by a connection is skipped) in that folder, or at tenant level for what lives there, once the solution exists, where there is one, and before the first group that uses it: each under the genome's name, through the skill that owns it, that skill's own questions and confirmations included, which an autonomous run answers with each one's Recommended option. The solution declares each through `uipath-solution`.

A Data Fabric entity is created before the first workflow that uses it is written, since that workflow compiles only once the entity is installed from the tenant. The folder is never the one the automation that runs today uses: a resource already there under its name is used as it stands, so a test run would work real items.

- An asset takes the build's value; one with no value yet stays an open item, since an asset cannot be created empty and a made-up value is read without error, then fails where it is used.
- A Data Fabric entity is loaded with the records the build holds for it (test data seeds). For an entity with no such records that a process of the build fills (a refresh, a sync, an import), the build runs that process once its group is built and validated, through its owning skill's local run, as the Entity fill answer allows ([configuration-questions-guide.md](configuration-questions-guide.md)). If the entity is still empty after that, the README's Not tried says so.
- A connection waits on the user's sign-in in the browser, and a credential or Secret asset on the user creating it in Orchestrator, its secret never passing through the session: the build names each, runs what needs it once the user says it exists, and goes on meanwhile with the groups that need neither. An autonomous run leaves both to the open items.
- A coded app's external application takes the scopes its owning skill derives.

A resource already there under its name is used as it stands, never changed. A resource the owning skill creates somewhere other than the answer's folder stays where it lands. The README's In the tenant line lists every resource created and where it is.

## A coded app's local run

Read when the build creates a coded app, before its group is planned.

A coded app's group, on a host that can run the app, also runs it locally, on its sample data where it has that preview, captures each top-level screen in each theme the app offers, and reads the captures before the group is complete ([execution-guide.md § 2.4](execution-guide.md)), since tests pass on screens a look rejects: a list that draws none of the rows its count shows, or screens left in the browser's default style, either of which sends the group back.

<!--skill-flavor:coded-app-local-run:start-->
**A coded app the build creates runs locally when the build ends.** It signs in through the external application created here and shows the entities' records. Where it cannot, the build has the owning skill add its sample-data preview. When the build already knows the app cannot sign in (the Platform resources answer is None, or the external application could not be created because the signed-in user has no admin rights), the preview is added with the app's group, so that its screens are looked at on sample data. After that, it is added only for an entity the app reads that is still empty. The sample rows are test data seeds the build wrote, never seeds taken from a source's rows (a migration's test data), since the sample files ship in the app's source; otherwise, rows written from the entity's fields in the genome. The README's Started by says which data each coded app shows and what real data still needs.
<!--skill-flavor:coded-app-local-run:end-->
