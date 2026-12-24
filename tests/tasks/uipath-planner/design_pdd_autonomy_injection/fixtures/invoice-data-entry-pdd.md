
# Process Definition Document: Invoice Data Entry

## Process Overview
- **Process Name:** Invoice Data Entry
- **Department:** Finance — Accounts Payable
- **Schedule:** Daily, business hours (9 AM – 5 PM)
- **Volume:** 50–75 invoices per day
- **Average handling time (manual):** 4 minutes per invoice
- **Exception rate:** ~8%
- **Execution autonomy:** autonomous (no review checkpoints)
- **Delivery model:** cloud

## In Scope
- Download invoice attachments from Outlook
- Extract invoice data from PDFs
- Enter invoice data into SAP (transaction FB60)
- Mark processed emails

## Out of Scope
- Invoice approval workflow
- Payment processing

## Detailed Process Steps
| Step | Action | Application | Expected Result |
|------|--------|-------------|-----------------|
| 1.1 | Open Outlook, filter unread invoices | Outlook | List of unread invoice emails |
| 1.2 | Download PDF attachment | Outlook | PDF saved to temp folder |
| 1.3 | Open PDF and extract vendor, invoice number, amount, date | Adobe Reader | Data extracted into variables |
| 1.4 | Log into SAP | SAP GUI | SAP main screen visible |
| 1.5 | Navigate to FB60 | SAP GUI | Invoice entry screen |
| 1.6 | Enter header: vendor, date, amount, invoice number | SAP GUI | Fields populated |
| 1.7 | Save the entry | SAP GUI | Document number generated |
| 1.8 | Mark email as processed in Outlook | Outlook | Email flagged |

## Business Exceptions
| ID | Name | Trigger | Action |
|----|------|---------|--------|
| B1 | Duplicate invoice | Invoice number already exists in SAP | Skip, notify supervisor via email |
| B2 | Amount over threshold | Amount > $10,000 | Route to manager for approval |

## System Errors
| ID | Name | Trigger | Action |
|----|------|---------|--------|
| E1 | SAP login failure | Login screen not responding | Retry 3 times, then escalate |
| E2 | PDF unreadable | PDF is scanned image without OCR | Move to exception folder, notify |

## Application Details
| Application | Interface | Access Method |
|-------------|-----------|---------------|
| Outlook | Desktop | Installed locally |
| SAP GUI | Desktop | Transaction FB60 |
| Adobe Reader | Desktop | Installed locally |

