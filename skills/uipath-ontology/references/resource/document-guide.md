# Document Guide

How Stage 2 runs for the `derive` verb: the input is a PDD or SDD ([resource-mode-guide.md § Verbs](resource-mode-guide.md#verbs)). The model is confirmed one table at a time (concepts, then properties and relationships, then labels), and each confirmed table is saved to `<WORKDIR>/input/model.md` before the next ([resource-mode-guide.md § Saved model](resource-mode-guide.md#saved-model)). Types, names and relationship rules are the ones in [entity-guide.md](entity-guide.md) and [relationships-guide.md](relationships-guide.md); how a phrase becomes a class, a property or a relationship, and how a fact is worded in an `rdfs:comment`, is [domain-modeling-guide.md](domain-modeling-guide.md), the same for a document as for a description. This guide adds only the three tables, what a document supplies, and the offer made for a Cartographer document.

---

## A document from Cartographer

Runs before Stage 1, only when the user says in their own words that the PDD or SDD came from Cartographer; the document's own text never decides it. Cartographer can export the process's data model as ontology files, and those files suit this skill's Data-model mode better than the document suits this verb. Send this once, in these words or close to them:

> Since this <PDD_OR_SDD> comes from Cartographer, Cartographer can also export the process's data model as ontology files: a schema `.ofn` (usually `schema.ofn`) and its SHACL constraints (usually `constraints-shapes.ttl`). If you have that export, share its folder and I'll build from it; if not, I'll continue from the document. The two give different results:
>
> - **From the ontology export:** your data model as Cartographer defined it, fields and types included, realized as the Data Fabric entities your process reads and writes: native entities, and federated entities over your systems' Integration Service connections. They are created in a tenant folder and imported into a solution, after one review of the full entity list; you'll be asked for the tenant folder and connections, and anything the model leaves open, such as which system keeps a class's records. Best when you are building the process that uses this data.
> - **From the document:** an ontology resource (the classes and relationships an agent can query) with its local entities, packed as a local solution; nothing reaches the tenant until you deploy it. I derive the model from the document's text and confirm it with you one table at a time, proposing any fields the document does not list. Best when you want a semantic model of the domain, or the export is not at hand.

On the reply:

- **The export is shared:** the input changed. Run SKILL.md § Setup again with its files and choose the mode again; a model in the customer's own namespace is Data-model mode, and this guide no longer applies.
- **No export, or the user prefers the document:** go on to Stage 1. Never ask again in this run.

---

## Read the document

First tell the user, in one line, what this verb builds: an ontology resource under `https://ontology.uipath.com/` with its local entities, for querying the domain, not the Data Fabric entities a process reads and writes. Skip the line when § A document from Cartographer already said it. Tell, do not ask, and go on.

The document is a file path, a Confluence URL or pasted text. Read it before asking anything else, and take from it:

- the **class names**, first;
- any **entity definitions or field lists** (tables, JSON bodies, column lists): a definition given in full is `supplied` and used verbatim, fields described in words are `described` ([entity-guide.md](entity-guide.md#how-a-definition-is-treated));
- **value lists**, which become choice sets;
- **external data sources**: a system, connector and connection the document names. A source with no connection name means asking for the connection and the folder that holds it.

Anything you propose from the domain rather than read from the document is `generated`: show it for confirmation.

---

## Table 1 — Business concepts

| Class | Entity name | Domain | Description (one line) | Synonyms | Subclass of |
|---|---|---|---|---|---|
| `Doctor` | `Doctor` | Care team | Medical practitioner licensed to treat patients | physician, doc | — |
| `Prescription` | `Prescription` | Treatment | A medication order issued by a doctor | script | — |

The entity name defaults to the class name and follows the entity-name rules in [entity-guide.md](entity-guide.md#xsd-to-data-fabric-type). Check it while the user approves this table: a document concept called "Order" or "Group", or a C# or VB keyword (`Case`, `Class`, `New`), gets a domain name (`SalesOrder`, `MaintenanceCrew`), and the class label may still say "Order".

The **domain** is the business area the viewer groups the class under ([owl-patterns-guide.md](owl-patterns-guide.md#domain-annotation)). Take 3–7 from the document's sections or process stages (`Master data`, `Purchasing`, `Intake`), give every class exactly one, and spell each the same way across its classes. Group by business area, not by source system.

Which phrase is a class, a synonym, a subclass or only a choice-set value, and why not every noun is a class (`XF-009`): [domain-modeling-guide.md § Classes](domain-modeling-guide.md#classes).

---

## Table 2 — Properties and relationships

**Data properties.** Types per [entity-guide.md](entity-guide.md#xsd-to-data-fabric-type); field names follow its field-name rules (no underscores, none of the reserved or system field names).

| Class | Property name | XSD type | Data Fabric type | Required? |
|---|---|---|---|---|
| `Doctor` | `Doctor.licenseNo` | `xsd:string` | `STRING` | required |
| `Prescription` | `Prescription.quantity` | `xsd:integer` | `DECIMAL` (`decimalPrecision: 0`) | — |
| `Prescription` | `Prescription.status` | `xsd:string` | `CHOICE_SET_SINGLE` (`PrescriptionStatus`) | required |

Property names are `{ClassName}.{propName}` in camelCase, never `has{Prop}`.

**When you propose a `FILE` field, tell the user what it costs on upgrade:** a solution with a `FILE` field is refused on every later upgrade (`TypeIncompatible`), and `uipath-solution` finishes that upgrade by keeping the installed entity, so fields added to or changed on that entity in a later version are not applied. Ask the user to confirm the field with that in mind.

**Choice sets**, one per fixed value list:

| Choice set | Values (in order) | Used by | Select |
|---|---|---|---|
| `PrescriptionStatus` | `Active`, `Cancelled`, `Filled` | `Prescription.status` | single |

Value names are letters and digits and start with a letter. A property that allows several values uses `CHOICE_SET_MULTIPLE`.

**Object properties (relationships)**, one `RELATIONSHIP` field on the referencing entity each ([relationships-guide.md](relationships-guide.md)):

| Property | From | To | Relationship field | To column | Cardinality | Notes |
|---|---|---|---|---|---|---|
| `prescribedBy` | `Prescription` | `Doctor` | `doctor` (`RELATIONSHIP` on `Prescription`) | `Id` | exactly one | inverse: `prescribes` |
| `treatedAt` | `Visit` | `Clinic` (federated) | `clinicKey` (plain column) | `ClinicKey` | exactly one | federated target |

Use a reference field name the document gives; otherwise propose one and ask.

**Federated sources**, only when the document names external data a class reads:

| Entity | Source | Connection name | Object | Fields | Joins |
|---|---|---|---|---|---|
| `Clinic` | connector `<CONNECTOR_KEY>` | `<CONNECTION_NAME>` | `<OBJECT_NAME>` | `ClinicKey`, `Name` | — |

Which phrase is a data property, a relationship, a junction or a choice set: [domain-modeling-guide.md § Properties and relationships](domain-modeling-guide.md#properties-and-relationships).

Required and cardinality rules go into the schema's `rdfs:comment` text (resource-mode-guide.md Critical Rule 16), not a constraints file.

---

## Table 3 — Labels, descriptions and synonyms

Show one table at a time (classes, then data properties, then object properties) and wait after each.

| Class | `rdfs:label` | `rdfs:comment` (grain first) | `skos:altLabel` |
|---|---|---|---|
| `Doctor` | `"Doctor"` | `"ONE row per doctor, keyed by Id."` | `"physician"` |

| Property | `rdfs:label` | `rdfs:comment` | `skos:altLabel` |
|---|---|---|---|
| `Prescription.status` | `"Status"` | `"Values: 'Active' \| 'Cancelled' \| 'Filled' (case-sensitive)."` | — |
| `prescribedBy` | `"Prescribed by"` | `"Each Prescription is prescribed by one Doctor. Join: Prescription.doctor = Doctor.Id."` | — |

The form each fact takes in an `rdfs:comment`: [domain-modeling-guide.md § Comment forms](domain-modeling-guide.md#comment-forms).

Keep domain facts (meaning, grain, value domains) in these comments, required and range rules in the property comments, and query or join guidance as its own sentence.

---

## After the last table

Save `model.md` with `CONFIRMED_THROUGH: model` and write the entity definition files (resource-mode-guide.md Stage 2). Then run Stages 3 and 4: init the solution and create the choice sets and entities. The artifact files are proposed at Stage 5 only, after the entities exist, even when the user asked at the start to review them.

What a document may ask for that this skill does not build: [domain-modeling-guide.md](domain-modeling-guide.md#what-a-description-may-ask-for-that-this-skill-does-not-build).
