<!--skill-flavor:local-intro-target:start-->
`uip df entities <verb> --local` authors an entity **into the
solution open in Studio Web**. Nothing exists on the platform until the
solution deploys, so these commands touch no tenant.
<!--skill-flavor:local-intro-target:end-->
<!--skill-flavor:local-intro-example:start-->
uip df entities create Product --local            → part of the open solution; an entity at deploy
<!--skill-flavor:local-intro-example:end-->
<!--skill-flavor:local-scope-default:start-->
In Studio Web, when the open solution has an Entity project, or the user is
building one, entity schema work for that solution uses `--local`. Do not
create, update or delete Data Fabric entities for it. Data Fabric, at tenant
level or in a folder, stays right for an entity the user explicitly wants
there, or one a project only references.
<!--skill-flavor:local-scope-default:end-->
<!--skill-flavor:local-route-unscoped-row:start-->
| "create an entity", "add a field to X", and the open solution has an Entity project | **`--local`**, this file |
<!--skill-flavor:local-route-unscoped-row:end-->
<!--skill-flavor:local-route-ambiguous-row:start-->
| "create an entity" or "my flow needs a table", and the open solution has no Entity project | ambiguous — ask |
<!--skill-flavor:local-route-ambiguous-row:end-->
<!--skill-flavor:local-route-ask:start-->
Ask only when the solution has no Entity project and nothing says where the
entity lives: a Data Fabric entity the user wanted in the solution is an orphan
the solution will not manage, and a solution entity the user wanted in Data
Fabric does not exist until a deploy.
<!--skill-flavor:local-route-ask:end-->
<!--skill-flavor:local-commands-context:start-->
They run against the solution open in Studio Web — there is no `.uipx` or
solution directory to find. Projects are found by name in that solution.
<!--skill-flavor:local-commands-context:end-->
<!--skill-flavor:local-project-name-scope:start-->
Pass it when you mean something narrower: adding a **second** entity to an
existing project, or scoping `list` / `validate` to one project. An existing
`--project-name` must name a project of type Entity in the open solution —
only those ship entities.
<!--skill-flavor:local-project-name-scope:end-->
<!--skill-flavor:local-body-input:start-->

Pass the body with `--body '<json>'` or `--file <path>` (`-f`). `--file -`
(stdin) is not served in Studio Web. Unknown options, a missing option value
or an extra name return the CLI's usage error — fix the command, do not retry
it unchanged.
<!--skill-flavor:local-body-input:end-->
<!--skill-flavor:local-broken-pair-files:start-->
An authored entity is two halves that have to agree: a `<Name>.entity` stub in
the Entity project and the entity's `entity/native` solution resource. A bad
merge or a half-finished rename can leave them disagreeing. `list` shows a stub
with no resource as a row with a `Problem`; `validate` reports every broken
pair as a `PairProblem`. The ordinary `delete` refuses them. `--force` is the
way out. Entity names are unique across the solution, so a stub for the same
entity in two projects is itself a broken state; name the project to delete
from with `--project-name` then:

```bash
uip df entities delete Product --local --yes --force
```

It removes whichever half exists without reading it, stub first, and reports
`Forced: true`. It keeps the resource, and says so, when another project's stub
still names the entity or the resource is a platform entity the solution only
references. Use it only on an entity `list` or `validate` flagged, then
`create` the entity again. Never edit the resource's contents.
<!--skill-flavor:local-broken-pair-files:end-->
<!--skill-flavor:local-shipping:start-->
The entity ships when the user deploys the solution from Studio Web; there is
no pack step. It becomes a real table at deploy, in the deployment's folder.
Verify with `uip df entities list --folder-key <new-folder> --output json`.
<!--skill-flavor:local-shipping:end-->
<!--skill-flavor:local-validate-loop:start-->
`entities validate --local` runs the stub↔resource pairing and schema checks on
the open solution. Without `--project-name` it checks every entity in the
solution and reports a problem per entity, including one whose definition
cannot be read; it fails when any entity has a problem.

Run it after every edit. It is the only check between an authored entity and a
deploy; `flow validate` does not look at entities.
<!--skill-flavor:local-validate-loop:end-->
<!--skill-flavor:local-explicit-ask-rule:start-->
7. **Solution entities stay local.** When the open solution has, or the user
   is building, an Entity project, author its entities with `--local`. Use
   Data Fabric only for an entity the user explicitly wants there, or one a
   project only references.
<!--skill-flavor:local-explicit-ask-rule:end-->
<!--skill-flavor:flow-sdk-json-entity-node:start-->
<!--skill-flavor:flow-sdk-json-entity-node:end-->
