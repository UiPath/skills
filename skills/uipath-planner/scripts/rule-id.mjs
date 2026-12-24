// The shape of a business rule's ID (references/shared/genome-format-guide.md § Business Rules,
// references/design/business-rules-guide.md § 4): the planner's own BR-07, or a source's BR-001, BR-F01, FBR-001.
// br-coverage.mjs and check-genome.mjs import it.
export const RULE_ID_SHAPE = /[A-Z]{0,3}BR-[A-Z]?\d+[a-z]?/;
