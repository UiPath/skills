# SDD — ClaimHoldCase

**Case Definition Blueprint** · A claim case that case workers handle in Action Center only: no Case App.

## Section 1: Case Definition

### Case Metadata

| Property | Value |
|----------|-------|
| Case Name | ClaimHoldCase |
| Case Description | Holds a claim briefly before review. Case workers use Action Center; the Case App stays off. |
| Case Identifier | Type: constant. Prefix: CHC |
| Case-Level SLA | — |
| SLA Type | — |
| Case App | Disabled |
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

### Process App Views

> None.

---

## Section 4: Integrations

> None. The case uses no published resources.
