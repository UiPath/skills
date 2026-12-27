# Prior Authorization Review — Process Definition Document

## 1. Process Overview

The utilization management team decides prior authorization requests that providers send for their patients. Requests arrive from the clearinghouse as X12 278 requests; a few arrive through the payer's HL7 FHIR prior-authorization API. The decision goes back the same way it came in: an X12 278 response, or an update of the FHIR ClaimResponse.

## 5. Business Rules

| Rule ID | Rule | Source | Evidence status |
|---|---|---|---|
| BR-001 | A standard request is decided within 7 calendar days of receipt; an expedited request within 72 hours of receipt. | UM policy, p. 3 | source-backed |
| BR-002 | For Medicaid plans a standard request is decided within 14 calendar days of receipt; an expedited one still within 72 hours. | State contract, s. 4 | source-backed |
| BR-003 | When clinical information is missing, the provider is asked for it once and has 10 calendar days from the request to answer; asking does not pause the decision deadline. | UM policy, p. 5 | source-backed |
| BR-004 | A request for a service the plan does not cover is denied with the plan's exclusion cited. | UM policy, p. 7 | source-backed |
| BR-005 | A denial is reviewed by a medical director before it is sent. | UM policy, p. 8 | source-backed |
