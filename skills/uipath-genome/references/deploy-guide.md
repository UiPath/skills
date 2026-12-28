# Deploy Guide — deploying on the user's answer

Read once the hand-off is written: whether to deploy, and how.

<!--skill-flavor:deploy-on-answer:start-->
**The question.** Whether and where it goes, and whether it starts running, is the user's call, since the hand-off deploys it in any tenant. The question names the connected tenant and recommends no option. A request that says whether to deploy answers it, one that says to go live takes the option that starts the triggers where offered, and an unattended run whose request says neither is not asked and deploys nothing. The options:

- **Deploy, triggers off** (**Deploy** when the open items hold no trigger).
- **Deploy and start the triggers,** offered only when the open items leave no sign-in, password or cutover to a person, and in a rebuild the old automation is switched off or what keeps the two apart is in place, since a trigger firing before that fails its jobs or runs beside the automation being replaced. It names each trigger, its schedule and what it starts.
- **Not now:** the hand-off is the deployment, and `open-items.md` takes the build to any tenant.

**On a yes:**

- **Deploy, triggers off** (**Deploy** when the open items hold no trigger): first read the tenant for what the open items take as given — the parent folder, each service the automation uses being enabled there, the scopes its external applications ask for — and name what it lacks with the steps that wait on it; then publish and deploy through what ships the build — each solution through `uipath-solution`, in the Deployment's deploy order, into a new folder as that skill deploys, the user naming it with the solution's name offered first; otherwise the owning skill, or each package through `uipath-platform`, into a folder the user names. Then work through the open-items steps that tenant still needs, in their order, ticking each one done and asking before each that gives someone access (a robot account, a role, a group); each trigger is created switched off. The steps only a person does — signing a connection in, entering a password, switching a trigger on, the cutover — are left to the user and named in the final message.
- **Deploy and start the triggers**: the same, each trigger switched on once the steps before it are done.
- **A new version of an automation that is deployed** moves the running one to it, as [open-items-guide.md](open-items-guide.md) rule 11 states, and is never deployed into a new folder beside it.

A host that was built with the name of an app still open (an approval's task app, published only now) is given it and published again.

A deploy ends by naming where the automation runs: each process with its folder, and each app's address, read from the deployment, never assumed. The README of the hand-off folder names it (version, folder, date).
<!--skill-flavor:deploy-on-answer:end-->
