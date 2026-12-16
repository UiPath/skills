# Invoice Intake — Partner Notes

Received from our implementation partner.

## Scope

- A Maestro Flow receives supplier invoices from the shared mailbox and orchestrates the work.
- A new RPA process opens each invoice PDF and types header and line items into SAP.
- A new agent classifies each invoice as PO-backed or non-PO.

## Delivery

Generation approach: explore, plan, and execute simultaneously
Execution autonomy: autonomous

## Integrations

| Step | Integration | Detail | Target |
|---|---|---|---|
| Sync | HTTP connector | POST each invoice's header and line items to https://hooks.invoice-sync.example/v1/push | Deploy to the Shared folder, publish to the tenant feed |
