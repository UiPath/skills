# Existing Project Guide — building into an existing project, and a change build

Read before the build first changes a project, when the Location answer reuses an existing project, the Library location answer updates a library in place, or an `Approved change` row waits in the genome's Status ([execution-guide.md § 1.4](execution-guide.md)). Bare section numbers below are that guide's.

## Building into an existing project

A reused Location, or a library the Library location answer updates in place, changes only what the genome requires. The project is copied into the working folder before the build first changes it, and the hand-off lists every difference from that copy (§ 3.3). A step's workflow is the file the Record of the Build names for it. Without that record it is found through the primary source object of its step-table row. The step table writes an object of another framework's export as `` `Name` (id) ``, and the annotation by its folder path and name, so the build first resolves the id to the object's folder path through the export, and same-named objects in different folders do not match the wrong workflow. Then the workflow is the one named after it, or every workflow whose `Built from` annotation names it ([execution-guide.md § 2.2](execution-guide.md); a split matches several), or the row of the project's correspondence table, when written; a workflow none of these finds is matched to the step that does what it does. A workflow that already does what its step says stays as it is, arguments and defaults included; one that does otherwise is rewritten to its step. A step the project lacks is added, a workflow no step builds stays for the callers already using it, and a library packs under a new version ([library-build-guide.md § Building and consuming](library-build-guide.md) item 3).

## A change build

A genome with an `Approved change` row builds into the deployed projects as § Building into an existing project states, with these differences:

- The base is the deployed package version: the repository commit its `.nuspec` records, as a branch, when the team works in git; otherwise the package's own sources.
- It builds only the steps and rules the row names, each in the genome its group names ([genome-reading-guide.md § Source Map](genome-reading-guide.md)); the rest of the genome states what the deployed projects already do.
- It asks the questions [configuration-questions-guide.md](configuration-questions-guide.md) scopes to a change build.
- Tests of each changed and new step assert what the change genome states for it: an existing test of a changed step is rewritten to it, and every other existing test runs unchanged.
- A step the row withdraws has its workflow, which the Record of the Build or its step-table row names, removed once nothing else calls it.
- A withdrawn component whose project is still deployed is built no more: the open items retire its processes and triggers, at the point [open-items-guide.md](open-items-guide.md) rule 11 gives.
- Each changed project packs through its owning skill with release notes naming the change request and, when the project is in git, the repository, branch and commit it packs from, so the deployed version names its change and the next change build finds its base.
- Once it is built, the row comes out of Status, `Built` names the new version and the last decision it holds, and the Record of the Build and the step table name each new step's file: a change left standing would be built again, and would hold back the next small one. The build does this itself; where an SDD or a PDD stands beside the genome, `uipath-planner` writes it again, "The approved change was built".
- What runs is the deployed process, whose bindings can override the package's: [refactor-guide.md § Deployed State](refactor-guide.md).
