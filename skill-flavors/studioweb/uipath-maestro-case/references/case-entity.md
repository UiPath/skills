<!--skill-flavor:case-entity-upgrade:start-->
  Studio Web owns both copies. When either is behind, this Studio Web build
  does not support the case entity yet: tell the user. Do not author a read or
  write of it there, and never write a case variable or a hand-written output
  row in its place. Keep the entity bindings, table variables and write rows
  that the plan already has, and never edit the entity rows in the
  `preserveCaseJson` payload.
<!--skill-flavor:case-entity-upgrade:end-->
