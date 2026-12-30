<!--skill-flavor:pdd-check:start-->
4. **Check, by reading:** the check script does not run in Studio Web, so never call it. Read the PDD and repair what differs:
   - it has the `<!-- planner-pdd:v1 -->` marker and every section of `pdd-template.md`;
   - its `Genome` row carries the value the genome fingerprint gives, when that can be taken; otherwise say it was not checked;
   - its body, every section but Document Control, Open Points and the appendices, names no genome id (`D12`, `CQ4`) outside backticks, no build identifier in backticks (a camelCase or PascalCase name, a snake_case name with a lowercase letter, a code file) and no bare snake_case name; a code in capitals a rule tests stays, in backticks (`ON_HOLD`); it names no robot, its actor being "the automation"; in the process map, only the node and edge labels count.
<!--skill-flavor:pdd-check:end-->

<!--skill-flavor:pdd-word-copy:start-->
7. **A Word copy** is not available in Studio Web: the markdown PDD is the deliverable.
<!--skill-flavor:pdd-word-copy:end-->
