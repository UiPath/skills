# HITL Business Pattern Recognition Guide

Decide whether a business process needs a Human-in-the-Loop node and where to place it, even when the user has not explicitly asked for one.

---

## When to Recommend HITL

Recommend HITL when the business description or process context contains any signal below:

### Approval gate

Sign-off is required before proceeding: "approve," "sign off," "authorize," "get approval," "four-eyes check," "dual control," "maker-checker," "review before posting," or "validate before sending." Examples: Invoice approval, PO sign-off, budget authorization; Financial transactions, compliance workflows; CRM updates, email campaigns, database writes. **Insertion point:** After generating the artifact to review and before the action requiring approval.

### Exception escalation

Automation cannot resolve a case autonomously: "if uncertain / low confidence, escalate," "edge case," "anomaly," "exception handling," or "escalate to manager / supervisor." Examples: AI agent confidence threshold; Fraud alerts, out-of-policy transactions; Customer service workflows. **Insertion point:** In the conditional branch where it detects that it cannot proceed alone.

### Data enrichment

A human must complete incomplete extracted or generated data: "fill in missing fields," "enrich," "complete the record," "human validates / corrects," or "needs human input before continuing." Examples: Partially extracted invoice data; OCR output verification; Missing vendor code, unknown cost center. **Insertion point:** After extraction/generation and before the downstream step requiring complete data.

### Compliance and audit checkpoint

Regulation or internal policy requires documented human sign-off: "compliance," "audit trail," "regulatory sign-off," "must be reviewed by," or "requires attestation." Examples: SOX controls, GDPR consent flows; Legal review gates, privacy impact assessments. **Insertion point:** At the checkpoint mandated by the regulation or policy.

### Write-back validation

A human must confirm a proposed external-system write: "before writing to," "before posting to," "agent writes to ServiceNow / SAP / CRM," or "human confirms before agent acts." Examples: Any write to a system of record; Autonomous agent guard rails. **Insertion point:** Immediately before the write/post action.

### Agentic output review

An AI-produced document, draft, classification, or recommendation must be verified before use or publication: "review AI-generated content," "human verifies before sending," "check before publishing," "validate AI output," or "human in the loop for AI decisions." Examples: Agent-drafted emails, RCA reports, meeting summaries; AI-written case notes, support ticket responses; Any LLM output going to a system of record or customer. **Insertion point:** After the agent node and before the downstream action consuming the output.

### IT / change management approval

A change or access request needs authorization before execution: "CAB approval," "change request," "change window," "access request," "provision access," "grant permission," "runbook approval," or "deployment sign-off." Examples: IT change management (ServiceNow, Jira Service Management); Identity and access management workflows; DevOps release gates. **Insertion point:** After preparing the change record and before applying the change.

### HR and offer / contract workflows

A legally or HR-significant document or decision must be reviewed before dispatch to a third party: "offer letter," "employment contract," "onboarding approval," "termination review," "performance decision," "contract terms," "counter-sign," or "legal review gate." Examples: HR hiring workflows; HR case management; Procurement, vendor onboarding. **Insertion point:** After document generation and before dispatch.

### Customer communication approval

A message sent on behalf of a person or brand requires review of tone, accuracy, or content: "approve before sending," "review draft email," "check before posting," "agent-written reply," or "draft response." Examples: Customer support responses, marketing emails; Helpdesk, CRM follow-ups. **Insertion point:** After draft generation and before the send/post action.

### Financial transaction approval

A monetary action above a threshold or of a specified type requires sign-off: "above threshold," "over limit," "exceeds budget," "wire transfer," "payment release," "credit note," "price override," or "discount approval." Examples: PO approval, expense reimbursement over limit; AP/AR workflows; Sales quote approval. **Insertion point:** After determining transaction details and before submitting payment or posting the entry.

---

## When NOT to Recommend HITL

- The process is fully automated with no decision point (e.g. "process all invoices automatically").
- Human interaction is asynchronous notification only; use an email/Slack activity instead.
- The user explicitly says no human review is needed.
- A rule or AI model with sufficient confidence can make the decision.
- The user asks about **runtime task management**—reassigning, monitoring, cancelling, or checking existing Action Center tasks. Answer with `uip tasks` commands or the Orchestrator UI, not by adding a HITL node. For example, "how do I reassign a task sitting for 3 days?" is task administration, not automation authoring; do not recommend a HITL checkpoint.

---

## Proactive HITL Recommendation

**Never block on this.** If the business description contains any signal above but the user has not asked for HITL, state it and proceed straight to Step 3 (schema design)—do not wait for a reply:

> "This process includes [signal]. Before the automation [action], a human should review [data]. I'm inserting a HITL node here — remove it if you don't want it."
