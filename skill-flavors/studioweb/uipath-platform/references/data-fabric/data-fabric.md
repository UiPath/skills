<!--skill-flavor:df-one-flag:start-->
**One flag picks the target.** `uip df entities …` operates on live Data
Fabric entities, at tenant level or in a folder, over the API. The same verbs with `--local` author an entity into the
solution open in Studio Web, where it becomes a real entity only at deploy — no
tenant, and `get` / `update` / `delete` take the entity **name** instead of an
id. Everything in this file is the Data Fabric path unless it says otherwise;
the solution-entity path is [`solution-entities.md`](solution-entities.md).
<!--skill-flavor:df-one-flag:end-->
<!--skill-flavor:df-local-default:start-->
**In Studio Web, an Entity project means `--local`.** For entity work in an
open solution that has an Entity project, or one the user is building, go to
[`solution-entities.md`](solution-entities.md), even for a plain "create an
entity", unless the user wants it in Data Fabric or a project only references
it. With no Entity project and nothing saying where the entity lives, ask
which one they want.
<!--skill-flavor:df-local-default:end-->
<!--skill-flavor:df-local-packaging:start-->
If the entity is a **solution entity** — the open solution has an Entity project, or the user is building one — skip the import: author it with `uip df entities <verb> --local` per [`solution-entities.md`](solution-entities.md). It never touches the tenant until the solution deploys.
<!--skill-flavor:df-local-packaging:end-->
<!--skill-flavor:df-tool-install:start-->
1. **The tool comes with the host.** In Studio Web the host bundles the CLI and its tools, so there is nothing to install. If `uip df` returns `unknown command 'df'`, report the error to the user and stop.
<!--skill-flavor:df-tool-install:end-->
<!--skill-flavor:df-cli-install-rows:start-->
| `unknown command 'df'` | The host's CLI has no Data Fabric tool | Report the error to the user and stop |
<!--skill-flavor:df-cli-install-rows:end-->
<!--skill-flavor:df-outdated-tool-row:start-->
| `unknown option '--folder-key'` / `unknown option '--include-folders'` | The host's tool is older than the option | Report the error to the user and stop: the host's CLI does not have that option |
<!--skill-flavor:df-outdated-tool-row:end-->
