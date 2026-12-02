<!--skill-flavor:client-word-read-row:start-->
<!--skill-flavor:client-word-read-row:end-->

<!--skill-flavor:client-word-document:start-->
Not available in Studio Web: the shell has no pandoc, and its `node` is a QuickJS sandbox that cannot run the converter. Say so in one line when the user asks for a Word SDD / ASDD, and point them to the markdown SDD.
<!--skill-flavor:client-word-document:end-->

<!--skill-flavor:case-draft-check:start-->
the draft holds each of these
<!--skill-flavor:case-draft-check:end-->

<!--skill-flavor:case-draft-check-repair:start-->
repair in place each one that is missing or differs.
<!--skill-flavor:case-draft-check-repair:end-->

<!--skill-flavor:scope-check-step:start-->
   Then do the scope check of [SKILL.md](../../SKILL.md) § Check on every SDD file written, and fix the line or table that differs.
<!--skill-flavor:scope-check-step:end-->

<!--skill-flavor:rpa-scope-check-step:start-->
   the scope check of [SKILL.md](../../SKILL.md) § Check fails one whose Project Mode Decision is missing or compressed.
<!--skill-flavor:rpa-scope-check-step:end-->

<!--skill-flavor:case-sdd-check-step:start-->
   **A Case Management SDD** first takes the Case SDD check of [SKILL.md](../../SKILL.md) § Check; each difference is a defect in the file: repair it in place.
<!--skill-flavor:case-sdd-check-step:end-->

<!--skill-flavor:br-coverage-step:start-->
   **Business rules, in the same pass.** Do the business rules coverage check of [SKILL.md](../../SKILL.md) § Check on every SDD file of the design ([business-rules-guide.md](business-rules-guide.md) § 4); each difference is a rule lost, cited by its ID alone or renumbered: repair it in its home. `Template validation: passed` needs it, in every template.
<!--skill-flavor:br-coverage-step:end-->
