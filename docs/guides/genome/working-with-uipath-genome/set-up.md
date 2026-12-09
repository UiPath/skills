# Set up

[Working with UiPath genomes](../working-with-uipath-genome.md) › Before the first genome

**Goal:** a machine that can write and build genomes, and the clearance to use what you give the agent.

## The tools

- **Claude Code with the [UiPath skills](https://github.com/UiPath/skills).** Run `/uipath:install-permissions` once, so routine `uip` commands stop asking for approval.
- **A UiPath sign-in through `uip`**, to the tenant you build for. Without one, the build still validates and packs the projects on this machine, but it cannot create the automation's resources in the tenant, publish or deploy.
- **For runs on the real application:** the application installed and signed in on the machine the agent drives, the UiPath browser extension for a web application, and the Windows session unlocked. [Check and run on the real application](live-healing-pass.md) has the rest.
- **A test environment.** Runs on the real application create real records. Everything else stays on this machine, apart from what you allow the build to create in the tenant ([Build](build-the-genome.md#what-reaches-your-tenant)).

## Your rights and your setup

Check that you have the rights to use with LLMs, including any third-party content they may contain:

- the files or exports of an automation you extract, for the purpose of the extraction;
- the genome, and the source of a genome extracted from an existing automation, for the purpose of building the automation in UiPath. The build reads that source again for its UI targets and test data.

Confirm that model hosting, data handling and the coding agent's configuration meet your organisation's requirements, and those of the organisation that owns the automation, and respect rights reservations. When the automation belongs to a customer, get the customer's agreement before its source leaves its environment.

## Where the automation will run

Say it in your first request when you know it: Automation Cloud, Automation Suite and its version, or a standalone Orchestrator. The product choice depends on it, and the agent asks when neither your request nor its documents say.

Say also which Studio and Robot versions the robot machines run. The build then recommends the newest .NET version every one of those Robots supports, and it asks which activity packages are installed there, so the projects open and run where they will be used. A project built for a newer Robot does not run on an older one. When an older version limits what can be built, say so in your [preferences file](preferences-and-standards.md), so every build stays within it.

## Where the work happens

The best setup is one machine that has the skills and reaches the applications: the build then checks every target on the real screens and, on your yes, runs the workflows there.

Often the applications are only in an environment the agent may not enter, such as a customer's network. Then split the work:

1. **Build where the agent runs.** Extraction, the genome, the answers and the build need only the files, never the applications. The build ends with every UI target marked as not yet checked on a screen, and a list of the checks still to do, screen by screen.
2. **Finish where the applications are.** Copy the projects there and work through the checks: with a coding agent the environment's owner allows (some organisations give their own), by hand, or through a remote session. A remote session lets the agent on your machine drive an unattended robot's machine through Orchestrator. It needs Robot 26.10 or later on that machine, connected as an unattended robot with its Windows credentials set, in an Orchestrator folder with an unattended licence; driving the screens there also needs a robot that is not serverless. The environment's owner must allow it. [Check and run on the real application](live-healing-pass.md#no-application-within-reach) covers what to do with the list.

Next: [Gather what you know about the automation](gather-your-inputs.md).
