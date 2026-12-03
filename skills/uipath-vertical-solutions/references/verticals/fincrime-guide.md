# FinCrime (Financial Crime)

What a first deploy of a FinCrime package needs, the access a **user login** needs to deploy and seed it with `uip vss deploy`, and the setup a deployed copy needs before it runs.

Source for everything marked *FinCrime docs*: the FinCrime team's install guide and each package's own install notes. Ask the FinCrime team for anything this guide does not cover, and for the files a package does not carry.

## Packages

| Package | `--package-name` | What it is | Steps seen |
|---------|------------------|------------|------------|
| Open Web Search (OWS) | `fincrime.ows` | Web search and screenshots of a counterparty | PRE_VERIFY, SOLUTION, BUCKET_FILES, ASSETS, HOOKS_POST, FINALIZE |
| Organisation Classification (OrgClas) | `fincrime.orgclas` | Industry classification of a counterparty (Vertex AI) | PRE_VERIFY, SOLUTION, ASSETS, HOOKS_POST, FINALIZE |
| Evan | `fincrime.evan` | Adverse-media monitoring, with two coded apps | PRE_VERIFY, SOLUTION, ASSETS, HOOKS_POST, FINALIZE, then the seed offer |
| Isaac | `fincrime.isaac` | Transaction-monitoring alert investigation, with two coded apps. Calls OWS, OrgClas and Evan in their own folders | PRE_VERIFY, SOLUTION, CONNECTIONS (pauses at `activation_setup`), HOOKS_POST, FINALIZE |
| EDE | `fincrime.ede` | Entity data enrichment (FinCEN and Secretary of State registries) | Not recorded |
| IDP | `fincrime.idp` | Document classification and extraction (Document Understanding) | Not recorded |
| TR Clear | `fincrime.trclear` | Thomson Reuters CLEAR search, on a mock unless switched on | Not recorded |
| Edward | `fincrime.edward` | Enhanced due diligence. Calls Isaac, OWS, Evan, EDE, IDP and TR Clear in their own folders | Not recorded |

The picker in `uip vss deploy` shows which are published.

## Versions

| Alias | Version | What it is |
|-------|---------|------------|
| `stable` | `1.Y.Z`, for example `1.0.0` | A release. Install this for a customer |
| `dev` | `1.Y.Z-rc.<n>` | A release candidate. Install it only when the FinCrime team asks for a test before a release |

**A lower version over a higher one is a downgrade.** The deploy refuses it unless you ask for it: `--action downgrade --package-version <version>`. If a deployment on the tenant already runs a higher version, for example a test build, install the release into a new deployment instead. Seen.

**Install order matters.** Isaac links to the OWS, OrgClas and Evan folders, and Edward to all six others: install the providers first, and note each one's full folder path (`<TARGET_FOLDER>/<DEPLOYMENT_NAME>`). The deploy asks for those paths. Each package goes into its own child folder of the target folder.

**Data Fabric.** Evan's nine reference entities (`AmmCountries`, `AmmIgnoreList` and others) are **tenant-level**. The other packages ship no entities.

## Values you will be asked for

From the package manifests and test deploys. None has a default unless stated.

| Package | Value | How to pass it | What it is |
|---------|-------|----------------|------------|
| OWS, Evan | `GOOGLE_SEARCH_API_KEY`, `GOOGLE_SEARCH_ENGINE_ID` | `--config` | Google Custom Search key and engine id (cx). Real values: searches use them. See the quota note below the table |
| OWS | `BRAVE_SEARCH_API_KEY`, `OPENFIGI_API_KEY` | `--config` | Placeholders are fine: Brave is off by default, and OpenFIGI works without a key |
| Evan | `BRAVE_SEARCH_API_KEY`, `GOOGLE_TRANSLATE_API_KEY`, `SERPER_DEV_API_KEY`, `SEARCHAPI_IO_API_KEY`, `SCRAPE_DO_API_KEY`, `BROWSER_USE_API_KEY` | `--config` | Required Secrets, but the default configuration uses none of them: a placeholder such as `not-used` is fine. A Secret cannot be empty |
| OrgClas | `VERTEXAI_SERVICE_ACCOUNT_JSON` | `--config` | Google Cloud service-account JSON with Vertex AI access |
| OrgClas | `VERTEXAI_GCP_LOCATION` | `--config` | Vertex AI region. Default `us-central1` |
| Evan | `EvanConfigurationApp.routingName` | `deploy-config.json` | The configuration app's URL slug: lowercase letters, digits and hyphens, at most 32 characters, unique on the tenant. Not a client id |
| Isaac | `IsaacConfigurationApp.routingName` | `deploy-config.json` | The same rules, for Isaac's configuration app |
| Evan, Isaac | `<App>.externalClientId` for `EvanConfigurationApp`, `EvanReviewApp`, `IsaacConfigurationApp`, `ActionTaskApp` | `deploy-config.json` | Client id of the external application (see [Before the first deploy](#before-the-first-deploy)). One id can serve all four apps, or each app can have its own. `EvanReviewApp` and `ActionTaskApp` are Action Center task apps, so they have no routing name |
| Isaac | `OpenWebSearchFlow.linkFolder`, `EvanAmmBatchFlow.linkFolder`, `OrganisationIndustryClassificationFlow.linkFolder` | `deploy-config.json` | Full folder path of the OWS, Evan and OrgClas deployments |
| IDP | `DU_PROJECT` | `--config` | The Document Understanding project, as JSON. Change its `name` to the tenant's project |
| IDP | `DU_QUALITY_GATES`, `DU_SOURCE` | `--config` | Keep the defaults |
| TR Clear | `TR_CLEAR_API_USER`, `TR_CLEAR_API_PASSWORD`, `TR_CLEAR_KEYSTORE_PASSWORD` | `--config` | Placeholders while it runs on the mock |
| TR Clear | `TR_CLEAR_CONFIGURATION` | `--config` | `{}` (the mock) |
| TR Clear | `TR_CLEAR_CALL_TR_CLEAR` | `--config` | `false`. `true` turns on paid searches: ask the user, never choose it for them |
| Edward | `ISAAC_FOLDER`, `OWS_FOLDER`, `EVAN_FOLDER`, `EDE_FOLDER`, `IDP_FOLDER`, `TRCLEAR_FOLDER` | `--config` | Full folder path of each provider's deployment |
| Edward | `NAME_MATCHER_URL`, `ADDRESS_VERIFICATION_URL` | `--config` | Defaults are offered: keep them unless the tenant has its own services |

**The Google quota.** When OWS and Evan get the same Google key, they share its daily query quota, which is set in the customer's Google Cloud project. When the quota is used up, the searches fail with `429` until Google resets it the next day. One Isaac run of a large workbook makes many searches. Ask the customer for a quota that fits their volume. Seen.

**Every Secret is asked for again on every upgrade.** The deploy sets each Secret asset to the value given (its log prints `Asset '…' (Secret) value re-applied`). A placeholder given on upgrade replaces the real key, and the package then stops working. Give the real value of every Secret the deployment uses. Seen.

The provider links (`linkFolder`) are kept on upgrade, so an upgrade asks for them only once. This needs a CLI with VSS's `linkFolder` support (S206, 1.206); an older CLI does not know the key.

### Pass the values in files

The FinCrime packages ask for many values. Put them in two files instead of on the command line, so the user can check them before the deploy and use them again for an upgrade. The FinCrime team's own deploys work this way. Seen.

- **`--config-file <path>`**: a flat JSON object of the `--config` values. Keep the real Secrets out of it. Pass each of them as `--config <KEY>=env.<ENV_VAR>`: a `--config` value wins over the file. Placeholders, such as `not-used` for a Secret the package does not use, can go in the file. For Evan, `evan-config.json`:

  ```json
  {
    "GOOGLE_SEARCH_ENGINE_ID": "<CX>",
    "BRAVE_SEARCH_API_KEY": "not-used",
    "GOOGLE_TRANSLATE_API_KEY": "not-used",
    "SERPER_DEV_API_KEY": "not-used",
    "SEARCHAPI_IO_API_KEY": "not-used",
    "SCRAPE_DO_API_KEY": "not-used",
    "BROWSER_USE_API_KEY": "not-used"
  }
  ```

- **`--resource-config <path>`**: the per-resource values (`deploy-config.json`). For Isaac, `isaac-deploy-config.json`:

  ```json
  { "version": 1, "resources": [
      { "name": "IsaacConfigurationApp", "configuration": { "routingName": "<ROUTING_NAME>", "externalClientId": "<CLIENT_ID>" } },
      { "name": "ActionTaskApp", "configuration": { "externalClientId": "<CLIENT_ID>" } },
      { "name": "OpenWebSearchFlow", "configuration": { "linkFolder": "<TARGET_FOLDER>/<OWS_DEPLOYMENT>" } },
      { "name": "EvanAmmBatchFlow", "configuration": { "linkFolder": "<TARGET_FOLDER>/<EVAN_DEPLOYMENT>" } },
      { "name": "OrganisationIndustryClassificationFlow", "configuration": { "linkFolder": "<TARGET_FOLDER>/<ORGCLAS_DEPLOYMENT>" } } ] }
  ```

The dry run, then the same command with `--yes`:

```bash
uip vss deploy --package-name fincrime.evan --package-version <VERSION> --folder-path "<TARGET_FOLDER>" \
  --config-file evan-config.json --config GOOGLE_SEARCH_API_KEY=env.GOOGLE_SEARCH_API_KEY \
  --no-seed --no-interactive --output json
```

**On upgrade**, pass the same `--config-file` and the real Secrets again: every Secret is set again. Do not send the per-resource values again. The deployment keeps them from its install, and an Isaac upgrade that sent them again was refused with `400`. Pass a file with no resources: `{ "version": 1, "resources": [] }`. Without `--resource-config`, the deploy reads `./deploy-config.json` if it exists, so do not leave the install's file there. Seen.

## Before the first deploy

An administrator does these once. The deploy does not:

- **The external application for the coded apps**: non-confidential (**Admin** → **External Applications**). Its client id goes in each `externalClientId` above. One application is enough for all the apps; the FinCrime team's own deploys use one for each app on some tenants. Do not add the apps' redirect URLs to it by hand: the deploy adds them, and a duplicate fails the deploy with `409`. A client id from another organization is refused ("External application '…' is not accessible in this tenant").
- **The target folder**, which must already exist. `--folder-path` takes an existing folder only. Use a standard folder, not a Personal Workspace: a Personal Workspace refuses more than one published process ("Limit of 1 published process(es) in personal workspace reached"), and every FinCrime package has several. Seen with Isaac.
- **IDP only:** a Document Understanding project on the tenant, with its classifier and extractors. Its name goes in `DU_PROJECT`.
- **The access** in the tables below, for the person who deploys.

## Set up a deployed solution

After each deploy, by hand. Until each step is done, that package does not run. Source: FinCrime docs, section "After each install".

**1. Find the deployment and its folder.**

```bash
uip solution deploy list --output json --output-filter "[].{Name:Name,PackageName:PackageName,Version:PackageVersion,FolderPath:FolderPath,FolderKey:FolderKey,Operation:Operation,OperationStatus:OperationStatus}"
```

**2. Per package:**

| Package | Step | How | Without it |
|---------|------|-----|------------|
| All | Give the deployment folder the robot account that runs its jobs | Orchestrator, the folder, **Manage access**. Needs folder administration | Jobs do not start |
| Isaac | Sign in the `Email connection` (Outlook 365). The deploy pauses at `activation_setup` until it is done | On the deployment's setup page: the link the deploy prints, or **Orchestrator** → **Tenant** → **Solutions** → **Deployments** → the Isaac deployment. Sign in `Email connection` there and finish the step. Then resume: press Enter in the CLI, or `uip vss deploy resume <JOB_ID>`. A sign-in only on the **Integration Service** connections page is not enough: the deployment keeps reporting `CNS1072`, and its activation is refused (`4007`) | The deploy stays paused. A connection needs a person to sign in, so the deploy cannot do it |
| Evan | Upload the model files and the Defuddle runtime to the deployment's `EvanInputBucket` | The package does not carry them: get them from the FinCrime team. Bucket upload. One file is over the CLI's 2 GiB limit, so it goes through a presigned URL | Scoring fails |
| Evan | Seed the reference entities | The deploy does not seed. At its end it writes 9 seed templates and prints the `uip vss deploy seed` command: fill in the templates, then run it. See the known issue in [Not yet known](#not-yet-known). Seen | Evan reads a copy of the same data bundled in its Function, so runs still work |
| OrgClas | Upload the four NER model files (about 1.16 GB) to the deployment's `OrganisationClassificationModels` | The package does not carry them: get them from the FinCrime team. Bucket upload | No error: every name is classified as an organisation (`ORG`), also the names of persons. Check the result of a test run with a person's name |
| Isaac | Check that the provider links work | Run Isaac, then look for jobs in the OWS, Evan and OrgClas deployment folders: they show that Isaac called them. Isaac's own folder also lists `OpenWebSearchFlow`, `EvanAmmBatchFlow` and `OrganisationIndustryClassificationFlow` from Isaac's own package, whether or not the links are set, so that list proves nothing. Seen | Isaac calls placeholders, and the counterparty screening does not run |
| EDE | The folder's robot account (step "All") matters here too: one process drives Chrome on the folder's robot | As "All" | Six states' registry searches fail |
| TR Clear | Only for live searches: upload the keystore to `TrClearConfig`, give the real Secrets, and switch on the paid calls | Ask the user first: every search costs money | Stays on the mock |
| Edward | Upload the case's transaction files and documents to the deployment's `EdwardTransactionSource` | Bucket upload. An uninstall deletes the bucket and its files | Edward has no case data |

**Done by the deploy, nothing to do:**

- It activates the deployment and its coded apps. Its log prints `Deployment is active.` in the SOLUTION step. Seen.
- Each package's post-deployment hook sets the robot sizes.
- Isaac's post-deployment hook links Evan's `EvanOutputBucket` and OWS's `OpenWebSearchReports` into Isaac's folder, from the folders given for its `linkFolder` values. When it cannot, the deploy still succeeds and its log prints `WARNING: bucket … was not linked`. Then link the bucket by hand: the provider's folder, **Storage buckets**, the bucket, **Share to folders**, Isaac's folder. Or run `uip or buckets share <BUCKET_KEY> --folder-path "<ISAAC_FOLDER>"`. Without the links, Isaac's output package has no research files from Evan and OWS.

## Access

Permission names are the ones `uip or roles user-permissions list` prints. **Source** marks where each line comes from:

- *FinCrime docs*: the FinCrime team's install guide.
- *Seen*: a refusal seen on a real deploy.
- *Inferred*: worked out from what the package installs. Not yet confirmed by a deploy as a user holding only these.

The FinCrime packages were deployed by a user with tenant and folder administration, so no line below has been seen refused yet. They install the same kinds of resources as the FINS packages, so the FINS lists ([fins-guide.md](fins-guide.md#access)) are a fair guide for the shared kinds.

### Tenant level

| Permission | Why | Source |
|------------|-----|--------|
| `SolutionDeployments.View`, `SolutionDeployments.Create`, `SolutionDeployments.Edit` | Find, install, upgrade and activate the deployment | Inferred |
| `SolutionPackages.View` | Read the solution package | Inferred |
| `Units.View` | Read the target folder and, for Isaac and Edward, the providers' folders | Inferred |
| `AppVersions.View` | Evan and Isaac ship coded apps | Inferred |

Data Fabric (tenant roles, not in the output above), **Evan only**: its entities are tenant-level, so the first Evan deploy on a tenant creates them, and the deployer needs a Data Fabric role that may create entities (**Designer**). Seeding them needs **Data Reader** and **Data Writer**. Inferred.

### Folder level, on the target folder

The solution folder inherits the roles on the target folder. Grant these in a folder role on the target folder, or assign **Folder Administrator** there.

| Permission | Why | Source |
|------------|-----|--------|
| `SubFolders.View`, `SubFolders.Create`, `SubFolders.Edit` | Create the solution folder | Inferred |
| `Processes.View`, `Processes.Create`, `Processes.Edit` | Install the Maestro flows, Functions and RPA processes. The hooks set robot sizes | Inferred |
| `FolderPackages.View`, `FolderPackages.Create`, `FolderPackages.Edit` | Install the packages into the folder | Inferred |
| `Buckets.View`, `Buckets.Create`, `Buckets.Edit` | Every package creates storage buckets | Inferred |
| `Assets.View`, `Assets.Create`, `Assets.Edit` | OWS, OrgClas, Evan, IDP, TR Clear and Edward: the assets from their prompts (ASSETS) | Inferred |
| `Apps.View`, `Apps.Create`, `Apps.Edit` | Evan and Isaac: the coded apps | Inferred |

Integration Service, **Isaac only**: create the `Email connection` in the solution folder (CONNECTIONS). Inferred.

### Folder level, on the providers' folders (Isaac, Edward)

| Permission | Why | Source |
|------------|-----|--------|
| `Processes.View` | Link to the provider's processes (`linkFolder`) | Inferred |
| `Buckets.View`, `Buckets.Edit` | Isaac's hook shares Evan's and OWS's buckets into Isaac's folder. Edward links six provider buckets | Inferred |

### Seed (`uip vss deploy seed`), Evan

| Permission | Why | Source |
|------------|-----|--------|
| Data Fabric **Data Reader**, **Data Writer** (tenant) | Evan's entities are tenant-level | Inferred |

## Not yet known

- **Seeding Evan fails.** Its entities are tenant-level, while `uip vss deploy seed` looks for them in the solution folder, so it reports "Seeding did not complete … shows none of these entities". A CLI with the fix UiPath/cli#5804 seeds the tenant-level entities: run `uip vss deploy seed --package-name fincrime.evan --package-version <VERSION>` with no folder option (*FinCrime docs*). An older CLI prints a seed command with `--folder-key`: update the CLI first. The seed adds rows only (`insert`). On a tenant where the `Amm*` entities already exist, the deploy binds to them and there is nothing to seed.
- No deploy has run yet as a user holding only the access above: every line is inferred.
- EDE, IDP, TR Clear and Edward have no release yet. No case has run through an Edward installed with `uip vss deploy`, so Edward's bucket links are unproven.
