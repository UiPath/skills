# Deploy Guide — deploying on the user's answer

Read when the user answers the deploy question with a deploy option ([execution-guide.md § 3.6](execution-guide.md)).

- **Deploy, triggers off** (**Deploy** when the open items hold no trigger): first read the tenant for what the open items take as given — the parent folder, each service the automation uses being enabled there, the scopes its external applications ask for — and name what it lacks with the steps that wait on it; then publish and deploy through what ships the build — each solution through `uipath-solution`, in the Deployment's deploy order, into a new folder as that skill deploys, the user naming it with the solution's name offered first; otherwise the owning skill, or each package through `uipath-platform`, into a folder the user names. Then work through the open-items steps that tenant still needs, in their order, ticking each one done and asking before each that gives someone access (a robot account, a role, a group); each trigger is created switched off. The steps only a person does — signing a connection in, entering a password, switching a trigger on, the cutover — are left to the user and named in the final message.
- **Deploy and start the triggers**: the same, each trigger switched on once the steps before it are done.
- **A new version of an automation that is deployed** moves the running one to it, as [open-items-guide.md](open-items-guide.md) rule 11 states, and is never deployed into a new folder beside it.

A deploy ends by naming where the automation runs: each process with its folder, and each app's address, read from the deployment, never assumed. The genome's Status names it in `Deployed` (version, folder, date), and where the build wrote a README, its Status gains the Deployed line.
