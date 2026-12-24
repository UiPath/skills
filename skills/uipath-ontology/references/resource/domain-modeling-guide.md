# Domain Modeling Guide

How a plain-language domain description, or a PDD or SDD read by the `derive` verb ([document-guide.md](document-guide.md)), becomes the model Stage 2 shows for confirmation ([resource-mode-guide.md](resource-mode-guide.md)): which phrase becomes which construct, and how each fact is worded in an `rdfs:comment`. Types and names follow [entity-guide.md](entity-guide.md); relationship rules follow [relationships-guide.md](relationships-guide.md). The description may sit in the conversation or in a document the user points to.

## Classes

| Phrase in the description | Model construct |
|---|---|
| "a/an X", "each X", "X is a" | New class |
| "also known as / aka / alias" | `skos:altLabel` on the class |
| "Y is a type of / subtype of Z", and Y has fields of its own | `SubClassOf(:Y :Z)`; Y gets its own entity |
| "Y is a type of Z", and Y has no fields of its own | Not a class: a choice-set value on Z (`Customer.tier` = `Premium`) |

1. **A subclass needs its own entity** (`XF-009`: every class is a property domain mapped over its own entity). A subtype with no fields of its own becomes a choice-set value on its parent.
2. **Not every noun is a class.** An actor, role or system named only in the narrative ("the AP Clerk captures the invoice"), with no fields and no entity, fails `XF-009`. Fold it into the relevant property's `rdfs:comment` instead (`Payment.approvedBy`: "The Accounts Payable Manager who approved this payment.").
3. **A refused entity name gets a domain name.** A concept called "Order" or "Group", or a C# or VB keyword (`Case`, `Class`, `New`), becomes `SalesOrder` or `MaintenanceCrew`; the class label may still say "Order" ([entity-guide.md](entity-guide.md#xsd-to-data-fabric-type)).

## Properties and relationships

| Phrase in the description | Model construct |
|---|---|
| "X has a/an Y" | Data property `{X}.{propName}` |
| "X is linked to / belongs to Y" | Object property from X to Y, one relationship field on X |
| "X must have a Y" | Object property, required |
| "each X has exactly one Y" | Object property, exactly one |
| "X can have many Y AND Y can be shared across many X" | Junction class with its own entity ([relationships-guide.md](relationships-guide.md#many-to-many)); flag it to the user |
| "X can have many Y" (Y owned by one X) | Object property on Y pointing at X, no cardinality |
| "X is one of / has a status of A, B, C" | Choice set with those value names |
| "inverse of" | `InverseObjectProperties`, plus `SubObjectPropertyOf` for a subproperty |

Property names are `{ClassName}.{propName}` in camelCase, never `has{Prop}`. Required and cardinality rules go into the schema's `rdfs:comment` text (modes guide Critical Rule 16), not a constraints file.

## Comment forms

One fact per sentence, in the form its type takes:

| Fact type | `rdfs:comment` form |
|---|---|
| Grain (class) | `"ONE row per doctor, keyed by Id."` |
| Plain meaning | `"{What this field stores.}"` |
| Value domain (choice set) | `"Values: 'A' \| 'B' \| 'C' (case-sensitive; copy exactly)."` |
| Code list | `"'A' = meaning \| 'B' = meaning. '{Phrase}' means code IN ('A','B')."` |
| Format / scale | `"Stored 0–1 fraction; multiply by 100 for a percent answer."` |
| NULL with condition | `"NULL for ~N rows. NULLs sort last in DESC."` |
| Boolean | `"Compare true/false, never 1/0."` |
| Relationship | `"Each Prescription is prescribed by one Doctor. Join: Prescription.doctor = Doctor.Id."` |

Keep domain facts (meaning, grain, value domains) in class and property comments, required and range rules in the property comments, and query or join guidance as its own sentence.

## What a description may ask for that this skill does not build

| The description asks for | Do |
|---|---|
| Query functions, write actions or business rules | Say they are not produced; record business constraints as schema comments |
| An external system with no connection named | Ask for the connection name and the folder that holds it |
| A class, field, join column, choice-set value or identifier with no unique answer | Stop and ask (`BLOCKED_AMBIGUITY`) |
