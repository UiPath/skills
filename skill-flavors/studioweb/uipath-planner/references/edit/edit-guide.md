<!--skill-flavor:sdd-revised-row:start-->
| "The SDD was revised: update the genome" (after a `design` revise, or from the user) | Read the SDD the `Designed in:` line links whole and redo [genome-from-sdd-guide.md](../author/genome-from-sdd-guide.md) items 3–6 against it: every section whose SDD content changed is rewritten, nothing else is. Then take the fingerprint again with `node "<SKILL_DIR>/scripts/sdd-fingerprint.mjs" "<SDD_PATH>"` (never `sha256sum`: the fingerprint leaves out the `Genome` row and covers every child SDD a solution lists), rewrite the `Designed in:` line ([genome-format-guide.md § Design Links](../shared/genome-format-guide.md)), and do the genome check as [SKILL.md](../../SKILL.md) § Check gives it for Studio Web — the edit is not done before. A run that follows a `design` revise, or an unattended request, applies the edit without offering it; the closing summary names the sections changed |
<!--skill-flavor:sdd-revised-row:end-->

<!--skill-flavor:genome-strict-check:start-->
Then do the genome check on the edited genome as [SKILL.md](../../SKILL.md) § Check gives it for Studio Web; a fix to the genome writes again the SDD sections it changes, then the fingerprint.
<!--skill-flavor:genome-strict-check:end-->
