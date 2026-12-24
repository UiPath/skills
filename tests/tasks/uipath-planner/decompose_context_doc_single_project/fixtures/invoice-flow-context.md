# Invoice Flow — Partner Notes

Received from our implementation partner.

## Scope

- One Maestro Flow receives supplier invoices from the shared mailbox, reads the amount and supplier, and routes invoices over 10,000 to an approver.

## Delivery

Execution autonomy: autonomous

## Integrations

| Step | Integration | Detail | Target |
|---|---|---|---|
| Sync | HTTP connector | POST each invoice's header to https://hooks.invoice-sync.example/v1/push | Deploy to the Shared folder, publish to the tenant feed |
