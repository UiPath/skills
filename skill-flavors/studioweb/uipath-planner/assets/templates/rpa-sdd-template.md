<!--skill-flavor:packaging-solution:start-->
**Packaging = the open Studio Web solution.** Each project is created inside it with `uip <family> init <PROJECT_NAME>`; there is no solution to initialize, add projects to, pack, or refresh — the host keeps solution resources in sync. After the implementation specialist reports its tasks complete, the open solution is the deliverable.
<!--skill-flavor:packaging-solution:end-->

<!--skill-flavor:packaging-solution-promote:start-->
It promotes via `uip solution publish` (run from `/solution`; Studio Web packages the open solution — `pack`/`upload` are Node-CLI-only; a personal-workspace publish auto-deploys, a shared-location publish needs `uip solution deploy run`). Full lifecycle: `uipath-solution` skill.
<!--skill-flavor:packaging-solution-promote:end-->
