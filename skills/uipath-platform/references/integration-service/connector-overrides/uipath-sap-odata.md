# SAP OData — Connector Overrides

**Connector key:** `uipath-sap-odata`

## Object Discovery Override

### When this override applies

**SAP S/4HANA only.** Object discovery (`resources list`, `resources describe`) through a `uipath-sap-odata` connection whose `BaseUrl` ends in `/sap/opu/odata/sap/<SERVICE>/`. Behavior step 1 reads it.

Nothing else is affected:

- **Other SAP products on this connector** (for example SAP Cloud for Customer): a connection whose base URL does not match follows the default flow unchanged — no service lookup, no service question.
- **Other SAP connectors** (including `uipath-sap-s4hanacloud`): this file does not apply to them.
- **Mixed tenant:** decide per connection. Apply the steps below only to the matching connections.

### Why

S/4HANA publishes its data as separate OData services (`API_BUSINESS_PARTNER`, `API_BILLING_DOCUMENT_SRV`, …), and a connection is bound to **one** service when it is created. `resources list`, `resources describe` and every read return only that service's objects. An object of another service is absent from the list, and requesting it returns a vendor 404. Connection names do not reliably name the service. An object missing from one connection is therefore not missing from SAP: the default flow would report "does not exist" for data that needs a different connection.

### Behavior

1. **Read each connection's service — never infer it from `Name`.** List every connection, then read the base URL of each `Enabled` one:

   ```bash
   uip is connections list "uipath-sap-odata" --all-folders --output json
   uip is connections base-url "<connection-id>" --output json
   ```

   `Data.BaseUrl` ends in `/sap/opu/odata/sap/<SERVICE>/`. `<SERVICE>` is the one service that connection reaches. If `base-url` fails on a connection, treat its service as unknown (step 4). A base URL without that path is not S/4HANA: stop here for that connection and use the default flow.

2. **Name the service that holds the wanted object — the user may already know it.** Recommend one from [Service hints](#service-hints) and invite the user to confirm it or name another; with no hint, ask whether they know the service. Ask in the same message as step 3's confirmation or step 5's request, never as a separate round. Treat a recommendation as a guess until a connection confirms it; a service the user names stands.

3. **Recommend the `Enabled` connection on that service, not the default.** Present it — or each of several on that service — as Step 2 does, with its service, and let the user confirm. Ping it, then run `resources list` and `resources describe` through it. Object names carry the service: `<EntitySet>-<SERVICE>.<EntityType>`, for example `A_BillingDocument-API_BILLING_DOCUMENT_SRV.A_BillingDocumentType`. Every connection also lists generic `sample` and `entity`; neither is a business object.

4. **Service unknown, or a survey of what the system offers → search every connection.** Run `resources list` through one `Enabled` connection per distinct service and search the combined results before concluding anything.

5. **No connection on the needed service → ask; do not conclude.** Tell the user which service is needed and that no connection reaches it; when step 4 found the object nowhere and the service is unknown, ask which service holds it (the [SAP Business Accelerator Hub](https://api.sap.com/content-type/API/apis/ODATA) lists them). Ask the user to point to an existing connection on that service, or to create one with its service set to `<SERVICE>`, in the folder the other SAP connections are in, and then point to it (creation: [../connections.md — Selecting a Connection](../connections.md#selecting-a-connection)). Then repeat from step 1 and run the discovery through that connection.

6. **Never report an object as missing from SAP, and never generate an activity for it,** because one connection does not list it. Report it missing only when a connection on the service that should hold it does not list it and step 4 found it on no other connection.

### Service hints

Starting points, not a catalog: each SAP system activates its own set of services and can add custom ones. Confirm against the tenant's connections (step 1).

| Business data | Service | Entity sets |
|---|---|---|
| Customer, supplier and business partner master data: addresses, e-mail, company-code data, dunning | `API_BUSINESS_PARTNER` | `A_Customer`, `A_CustomerCompany`, `A_CustomerDunning`, `A_BusinessPartnerAddress`, `A_AddressEmailAddress` |
| Accounting line items: customer and supplier open items | `API_OPLACCTGDOCITEMCUBE_SRV` | `A_OperationalAcctgDocItemCube` |
| Billing documents (customer invoices as billed) | `API_BILLING_DOCUMENT_SRV` | `A_BillingDocument` |
| Payment advices | `API_PAYMENT_ADVICE_SRV` | `A_PaymentAdvice` |
| Purchase orders | `API_PURCHASEORDER_PROCESS_SRV` | `A_PurchaseOrder`, `A_PurchaseOrderItem` |
| Supplier invoices | `API_SUPPLIERINVOICE_PROCESS_SRV` | `A_SupplierInvoice` |
| Material documents (goods movements) | `API_MATERIAL_DOCUMENT_SRV` | `A_MaterialDocumentHeader`, `A_MaterialDocumentItem` |
| G/L accounts | `API_GLACCOUNTINCHARTOFACCOUNTS_SRV` | `A_GLAccountInChartOfAccounts` |
| Company codes | `API_COMPANYCODE_SRV` | `A_CompanyCode` |
| Document attachments | `API_CV_ATTACHMENT_SRV` | `A_DocumentInfoRecordAttch` |

One business object can span several entity sets, in one service or across services: a customer's account manager sits on `A_CustomerCompany` and its dunning settings on `A_CustomerDunning`, not on `A_Customer`. Describe the neighbouring entity sets before reporting a field as missing.

### User-facing presentation

- **A connection reaches the recommended service:** "I expect **<OBJECT>** in the SAP service **<SERVICE>**, which connection **<Name>** reaches. Should I use it? If you know it lives in a different service, tell me which."
- **No connection reaches it:** "SAP S/4HANA connections each reach one OData service. I expect **<OBJECT>** in **<SERVICE>**, and no connection here reaches that service. Point me to a connection on **<SERVICE>**, or create one and tell me its name. If you know it lives in a different service, tell me which."
- **Service unknown:** "Do you know which SAP service holds **<OBJECT>**? If not, I will search every SAP connection here."
