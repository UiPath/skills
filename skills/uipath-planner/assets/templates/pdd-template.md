# Process Definition Document — <PROCESS_NAME>

<!-- Template: the PDD written from a genome (pdd-from-genome-guide.md). -->

<!-- planner-pdd:v1 -->
## 1. Document Control

| Field | Value |
|---|---|
| **Process** | <PROCESS_NAME> |
| **Business area** | <DEPARTMENT_AND_FUNCTION> |
| **Status** | <Draft for review \| Signed off> |
| **Genome** | <RELATIVE_PATH_TO_GENOME> · genome-sha256 <FINGERPRINT> |

### Version History

| Date | Version | Author | Comments |
|---|---|---|---|
| <DATE> | 1.0 | <AUTHOR> | <WHAT_CHANGED> |

### Reviewers and Approvers

<!-- Roles only, unless the genome names people. -->

| Role | Name | Review or approval |
|---|---|---|
| Process owner | | Approval |

---

## 2. Introduction

### Purpose of This Document

<!-- Two or three sentences: what the reviewer confirms, and that the SDD covers how it is built. -->

### Process Objective

<OBJECTIVE>

### Scope

**In scope:**
- <WORK_THE_AUTOMATION_DOES>

**Out of scope:**
- <WORK_IT_DOES_NOT_DO>

### Key Contacts

| Role | Name | Contact |
|---|---|---|
| Process owner | <Not recorded> | |

---

## 3. Process Overview

| Item | Description |
|---|---|
| Process name | <PROCESS_NAME> |
| Process owner | <ROLE_OR_Not recorded> |
| Short description | <THREE_SENTENCES_AT_MOST> |
| What starts it | <SCHEDULE_EVENT_OR_PERSON> |
| Volume | <AS_STATED_OR_Not recorded> |
| Manual handling time | <AS_STATED_OR_Not recorded> |
| What goes in | <BUSINESS_INPUTS> |
| What comes out | <BUSINESS_OUTPUTS> |
| What counts as done | <OUTCOME_PER_ITEM> |

### Roles

| Role | Part in the process |
|---|---|
| <ROLE> | <WHAT_THEY_DO_AND_RECEIVE> |
| The automation | <THE_STEPS_IT_RUNS> |

### Systems

| System | What the process uses it for |
|---|---|
| <SYSTEM_AS_PEOPLE_NAME_IT> | <PURPOSE> |

---

## 4. Process Map

```mermaid
flowchart TD
    Start([<WHAT_STARTS_IT>]) --> S1[1. <STEP>]
    S1 --> End([<END>])
```

---

## 5. Process Steps

### Step 1 — <STEP_NAME>

| Item | Description |
|---|---|
| Actor | <ROLE_OR_The automation> |
| Systems | <SYSTEMS> |
| What happens | <A_FEW_SENTENCES> |
| Decisions | <CONDITION → OUTCOME; …, or none> |
| Rules | <R<n> NAME, …> |
| Messages sent | <MESSAGE_NAME → RECIPIENTS, or none> |
| Exceptions | <X<n>, or none> |

---

## 6. Business Rules

| Rule | Name | Steps |
|---|---|---|
| R1 | <NAME> | <STEPS> |

### R1 <NAME>

**Rule:** <EVERY_CONDITION_IN_ORDER, BOUNDARIES, EXEMPTIONS, EACH_OUTCOME, EVERY_VALUE; SETTINGS AS "configurable; today <value>">

---

## 7. Exceptions

### Business Exceptions

| # | Step | When | What happens to the item | Who is told | What they do |
|---|---|---|---|---|---|
| X1 | <STEP> | <TRIGGER> | <OUTCOME> | <ROLE_AND_MESSAGE> | <ACTION> |

### System Failures

| # | Failure | What happens to the item | Who is told | How the work goes on |
|---|---|---|---|---|
| X<n> | <FAILURE_IN_BUSINESS_WORDS> | <OUTCOME> | <ROLE_AND_MESSAGE> | <NEXT> |

---

## 8. Messages and Reports

<!-- One row per message; its full text is in Appendix A. -->

| Message | When | To | Attachments |
|---|---|---|---|
| <MESSAGE_NAME> | <EVENT> | <ROLES> | <ATTACHMENTS_OR_none> |

---

## 9. Changes From Today's Process

<!-- Extracted genome: one row per decided change. Authored genome: today's work as the genome's Overview describes it, one short paragraph, then one row per change a person notices, Decided "—". -->

| # | Today | After the change | Decided |
|---|---|---|---|
| C1 | <TODAY> | <CHANGE> | <DATE_AND_WHO> |

---

## 10. Known Limitations

- <LIMITATION_THE_MOST_SERIOUS_FIRST; A_KEPT_BEHAVIOUR_WITH_DATE_AND_WHO_DECIDED>

---

## 11. Open Points

<!-- Business questions only; ids are the genome's, so answers reach it. -->

<n> points are open for the business. <m> further questions about the build and its environments are in <the SDD's Action Required | the genome's Open Decisions>.

How to answer: by reply to the delivery team, or in the review meeting. The PDD is then written again.

| Id | Question | Until it is answered | Answered by |
|---|---|---|---|
| <D<n> \| CQ<n> \| — for a fact only this document asks> | <QUESTION; FOR A CHOICE, (a) … (built now) (b) … (recommended)> | <WHAT_HAPPENS_MEANWHILE> | <ROLE> |

---

## 12. Sign-off

Signing confirms the process as this document describes it, the changes in § 9 and the behaviours kept as today in § 10.

| Role | Name | Signature | Date |
|---|---|---|---|
| Process owner | | | |

---

## Appendix A — Message Texts

### <MESSAGE_NAME>

- **Subject:** `<SUBJECT_WITH_{VALUES}>`
- **Body:**

  > <BODY_WITH_{VALUES}>

- **Values:** `{<VALUE>}` <WHAT_IT_IS>

---

## Appendix B — Names People See

### <SYSTEM>

| Thing | Name as people see it |
|---|---|
| <WORKBOOK_SHEET_FOLDER_OR_FILE_RULE> | `<NAME>` |

---

## Appendix C — Traceability

<!-- For the delivery team: where each step and rule comes from in the genome. -->

### Steps

| PDD step | Genome steps |
|---|---|
| 1 | <GENOME_FILE> § Workflow, steps <N–M> |

### Rules

| PDD rule | Genome source |
|---|---|
| R1 | <GENOME_FILE> § Business Rules, Step <N>: <STEP_NAME>, item <K> |

### Genome Items Not in the Body

| Genome items | Reason |
|---|---|
| <ITEMS> | <how the build does it \| test data \| environment> |
