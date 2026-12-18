# SDD — ClaimSummaryCase

**Case Definition Blueprint** · A claim case whose Case App shows a title, two detail sections and the AI summary.

## Section 1: Case Definition

### Case Metadata

| Property | Value |
|----------|-------|
| Case Name | ClaimSummaryCase |
| Case Description | Holds a claim briefly so a case worker can review its summary in the Case App. |
| Case Identifier | Type: constant. Prefix: CSC |
| Case-Level SLA | — |
| SLA Type | — |
| Case App | Enabled |
| Task-output passing | Direct |
| Case Identifier source | `=metadata.ExternalId` |

### Case-Level SLA Escalation Rules

> None.

### Case Triggers

| T# | Trigger Type | Source | Configuration |
|----|--------------|--------|---------------|
| T01 | Manual | User-initiated | N/A |

### Case Exit Conditions

| WHEN | IF | THEN | Marks Case Complete | Display Name |
|------|-----|------|---------------------|--------------|
| required-stages-completed | — | Case exited | Yes | Complete Rule 1 |

### Case Variables

| Name | Category | Type | sourceTriggers | sourceFields | Default | Description |
|------|----------|------|----------------|--------------|---------|-------------|
| claimRef | Variable | string | | | "CLM-1001" | Claim reference shown to the case worker. |
| amount | Variable | integer | | | 1250 | Claimed amount. |

---

## Section 2: Stages & Tasks

### Stage 1: Review

**Type:** Stage
**Description:** Holds the claim for a short review window.
**Required for Case Completion:** Yes

#### Stage Entry Conditions

| WHEN | IF | Interrupting | Display Name |
|------|-----|-------------|--------------|
| case-entered | — | No | Entry Rule 1 |

#### Stage Exit Conditions

| WHEN | IF | Exit Type | Marks Stage Complete | Display Name |
|------|-----|-----------|----------------------|--------------|
| required-tasks-completed | — | exit-only | Yes | Complete Rule 1 |

#### Stage SLA

> None.

#### Tasks

| # | Task Name | Type | Required | Run Only Once | Persona | SLA |
|---|-----------|------|----------|---------------|---------|-----|
| 1 | Hold | wait-for-timer | Yes | No | system | — |

##### Task 1.1: Hold

**Type:** wait-for-timer
**Description:** Waits five seconds before the stage completes.

**Entry Condition:**

| WHEN | IF | Display Name |
|------|-----|--------------|
| current-stage-entered | — | Entry Rule 1 |

| Required | Run Only Once | Skip Condition |
|----------|---------------|----------------|
| Yes | No | — |

###### Timer Task Detail

**Timer:** Review window
**Timer Configuration:** duration
**Duration:** 5 s

---

## Section 3: Personas & App Views

### Personas

> None. The task is automated.

### Case App

| Property | Value |
|----------|-------|
| Summary | `=js:vars.claimRef` |
| AI Summary | On |

| Section | Label | Value |
|---------|-------|-------|
| Overview | Claim | `=js:vars.claimRef` |
| Overview | Amount | `=js:vars.amount` |
| Overview | Urgent | true |
| Handling | Queue | Claims |
| Handling | Open items | 3 |

### Process App Views

> None.

---

## Section 4: Integrations

> None. The case uses no published resources.
