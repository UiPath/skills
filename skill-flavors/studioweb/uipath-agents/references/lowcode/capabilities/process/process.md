<!--skill-flavor:process-refresh-step:start-->
3. Studio Web has no solution resource refresh: declare the process with `uip solution resources add` ([Critical Rules](../../critical-rules/critical-rules.md), rule 7). On the Node CLI, the refresh looks up the matching resource for each Process binding (in RCS for remote, in the solution for local) and writes:
<!--skill-flavor:process-refresh-step:end-->

<!--skill-flavor:process-refresh-command:start-->
# Studio Web: no solution resource refresh; declare each tenant resource with
# `uip solution resources add` (Critical Rules, rule 7).
<!--skill-flavor:process-refresh-command:end-->

<!--skill-flavor:process-register-tool-agent:start-->
#    In Studio Web the host registers the project in the open solution;
#    there is nothing to register.
uip agent init "ToolAgent" --output json
<!--skill-flavor:process-register-tool-agent:end-->
