# SDD — Prior Authorization Review

## 1. Solution Overview

A Maestro BPMN process receives each prior authorization request, gathers what is missing, routes it to review and returns the decision to the provider.

### Out of Scope

- Appeals of a decision.

## 4. Business Rules

### Decisions

#### DT1 — Decision deadline
**Hit policy:** UNIQUE
**Inputs:** `planType` (string: "Medicaid", "Commercial"), `urgency` (string: "standard", "expedited")
**Output:** `decisionDeadline` (string)
**Runs in:** `Rule_DecisionDeadline`

| # | planType | urgency | → decisionDeadline | Rule |
|---|---|---|---|---|
| 1 | "Commercial" | "standard" | standardDeadline | BR-001: a standard request is decided within the payer-configured standard window |
| 2 | - | "expedited" | expeditedDeadline | BR-001, BR-002: an expedited request is decided within the payer-configured expedited window |
| 3 | "Medicaid" | "standard" | medicaidDeadline | BR-002: a Medicaid standard request is decided within the window set by payer configuration |

Settings: `standardDeadline`, `expeditedDeadline`, `medicaidDeadline` — per payer configuration, to be bound at build.

#### DT2 — Coverage
**Hit policy:** UNIQUE
**Inputs:** `serviceCovered` (boolean)
**Output:** `coverageOutcome` (string: "deny", "review")
**Runs in:** `Rule_Coverage`

| # | serviceCovered | → coverageOutcome | Rule |
|---|---|---|---|
| 1 | false | "deny" | BR-004: a service the plan does not cover is denied with the plan's exclusion cited |
| 2 | true | "review" | BR-004: a covered service goes on to clinical review |

### Rules That Need Reasoning

None. Every rule is deterministic.

### Rules Applied in the Process

| ID | Rule | Applied by |
|---|---|---|
| BR-003 | When clinical information is missing, the provider is asked once and answers within the payer-configured response window; asking does not pause the decision deadline. | `Task_RequestInfo`, `Timer_InfoWindow` |
| BR-005 | A denial is reviewed by a medical director before it is sent. | `Task_MedicalDirectorReview` |

## 7. Systems and Integrations

### Integration Service Connectors

| Connector | Used for | Direction | Binding |
|---|---|---|---|
| Clearinghouse connector | Receive requests and send decisions | both | to be bound |

## 11. Build Specification

### Events

| Event Key | Event Kind | Definition | Attached To (boundary) | Interrupting? | Timer / Message / Error detail |
|---|---|---|---|---|---|
| `Start_Request` | start | message | — | — | A request arrives from the clearinghouse connector |
| `Timer_Decision` | boundary | timer | `Task_Review` | yes | fires at `decisionDeadline` (DT1), counted from receipt |
| `Timer_InfoWindow` | boundary | timer | `Task_WaitInfo` | yes | the provider's response window, per payer configuration |

## Action Required — SME Review Items

D1. Confirm the clearinghouse connector's connection name.
