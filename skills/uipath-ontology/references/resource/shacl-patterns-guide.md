# SHACL Patterns Reference — Constraints Artifact

Artifact type: `constraints` | Media type: `text/turtle` | Files: `{name}-shapes.ttl` (the shapes file, for operations) and `{name}-constraints.ttl` (or `{name}-constraints-{area}.ttl` when split by area)

**The shapes file is for operations; a constraints file is optional.** `uip ont files add` reads `{name}-shapes.ttl`, at most one per ontology, for what each field holds and allows, and generates the operations' types from it, the schema and the mapping. Write it when the user asks for operations ([The shapes file](#the-shapes-file)). The ontology service stores every `.ttl` without using it, and the type generator reads no other. Write a constraints file only when the user supplies one or asks for it; otherwise record data rules in the schema's `rdfs:comment` text. The sections after the shapes file apply to constraints files.

Check each file with `uip ont artifacts check`, attach it with `uip ont files add`, and let `uip ont validate --local` confirm it against the schema and mapping. Every `sh:targetClass`, `sh:path` and `sh:class` must name a term declared in `{name}.ofn`, and every class needs a shape. A `.ttl` that declares no SHACL shape gets `SHC-011` (WARNING): it is probably another artifact type saved under the wrong extension.

---

## The shapes file

`{name}-shapes.ttl` holds one node shape per class, and in it one property block per field an operation uses. Its `ont:` prefix is the platform's namespace `https://ontology.uipath.com/ont#`, which names the operation terms, and `:` is the ontology's own namespace. A worked example for the Orders ontology, whose `closeOrder` sets a sales order's status and whose `ordersByStatus` filters by it:

```turtle
@prefix rdfs:  <http://www.w3.org/2000/01/rdf-schema#> .
@prefix sh:    <http://www.w3.org/ns/shacl#> .
@prefix shape: <https://ontology.uipath.com/shapes#> .
@prefix xsd:   <http://www.w3.org/2001/XMLSchema#> .
@prefix ont:   <https://ontology.uipath.com/ont#> .
@prefix :      <https://ontology.uipath.com/orders#> .

shape:SalesOrderShape
    a               sh:NodeShape ;
    rdfs:label      "Sales order fields" ;
    sh:targetClass  :SalesOrder ;
    sh:property     [ sh:path     :SalesOrder.salesOrderId ;
                      sh:name     "sales order id" ;
                      sh:datatype xsd:string ;
                      sh:minCount 1 ;
                      sh:maxCount 1 ;
                      ont:filter  ( "=" )
                    ] ;
    sh:property     [ sh:path     :SalesOrder.orderNumber ;
                      sh:name     "order number" ;
                      sh:datatype xsd:string ;
                      sh:minCount 1 ;
                      sh:maxCount 1 ;
                      ont:filter  ( "=" )
                    ] ;
    sh:property     [ sh:path      :SalesOrder.status ;
                      sh:name      "status" ;
                      sh:datatype  xsd:string ;
                      sh:maxCount  1 ;
                      sh:in        ( "Open" "Shipped" "Cancelled" ) ;
                      ont:filter   ( "=" "IN" ) ;
                      ont:writable ( "update" )
                    ] .

shape:CustomerShape
    a               sh:NodeShape ;
    rdfs:label      "Customer fields" ;
    sh:targetClass  :Customer ;
    sh:property     [ sh:path     :Customer.customerName ;
                      sh:name     "customer name" ;
                      sh:datatype xsd:string ;
                      sh:minCount 1 ;
                      sh:maxCount 1
                    ] .
```

`salesOrderId` is the key: the mapping reads it from `$(Id)` ([mapping-yarrrml-guide.md](mapping-yarrrml-guide.md#keys-and-writes)), so it is required and filters with `"="`, and no shape makes it writable.

What a field holds:

| Term | Value | Says |
|---|---|---|
| `sh:datatype` | `xsd:string`, `integer`, `decimal`, `boolean`, `date`, `dateTime` | the field's type; without it, the schema's range |
| `sh:minCount` | `1` | every record has a value, so an insert that may set the field gives it one |
| `sh:in` | `( "Open" "Closed" )` | the only values the field takes; for a choice set, its value names |
| `sh:minLength`, `sh:maxLength` | a whole number | how long a text may be |
| `sh:minInclusive`, `sh:maxInclusive` | a number or a date | the range of a number or a date |
| `sh:defaultValue` | a value | what a form shows for a new record; an insert that leaves the field out stores no default |

What an operation may do with it. A term left out, or an empty list, allows nothing:

| Term | Value | Allows |
|---|---|---|
| `ont:writable` | `( "insert" "update" )` | the writes that set the field |
| `ont:filter` | `( "=" "<>" ">" ">=" "<" "<=" "IN" "NOT IN" "LIKE" "NOT LIKE" "IS NULL" "IS NOT NULL" )` | filtering by those SQL operators: `LIKE` is `contains()`, `startsWith()` and `endsWith()`, `NOT LIKE` is `notContains()` |
| `ont:required` | `true` | every read of the object gives the field a value with `eq()` or `in()`; needs `ont:filter` with `"="` |
| `ont:sort`, `ont:group` | `true` | sorting by the field, grouping by it |
| `ont:aggregate` | `( "count" "sum" "avg" "min" "max" )` | those totals |

Rules:

- One node shape per class, every class included: with a shapes file, each class needs an `sh:targetClass` (`XF-010`). A class no operation uses gets a shape with its fields and no `ont:` terms.
- A field states each term once. A second `ont:filter` for the same field, in another block or another shape, is refused.
- The object's key and its writes are the mapping's to say. Never write `ont:writable` on a node shape, nor `ont:key` or `ont:source` anywhere: the type generator reads past the first with a note, and the others are not terms.
- Each property block carries `sh:name` and, except on a `CHOICE_SET_MULTIPLE` field, `sh:maxCount 1`; each shape carries `rdfs:label` (`SHC-004`, `SHC-006`, `SHC-007`).
- `sh:pattern`, `sh:message` and `sh:class` have no effect on the types; the generator notes the terms it does not use.
- Write only the terms the requested operations use and the data rules the user gave ([operations-guide.md](operations-guide.md#what-the-types-come-from)).

---

## Constraints file header

```turtle
@prefix ont:   <https://ontology.uipath.com/{name}#> .
@prefix rdfs:  <http://www.w3.org/2000/01/rdf-schema#> .
@prefix sh:    <http://www.w3.org/ns/shacl#> .
@prefix shape: <https://ontology.uipath.com/shapes#> .
@prefix xsd:   <http://www.w3.org/2001/XMLSchema#> .
```

---

## Shape convention — one NodeShape per rule

Each constraint is its own named `NodeShape`. This matches the real artifact format and produces specific, readable violation messages.

```turtle
shape:{ClassMustHaveRule}
    a               sh:NodeShape ;
    rdfs:label      "{Human description of this rule}" ;
    sh:message      "{Violation message shown when this rule fails}" ;
    sh:targetClass  ont:{ClassName} ;
    sh:property     [ sh:path     ont:{ClassName}.{propName} ;
                      sh:name     "{property label}" ;
                      sh:datatype xsd:{type} ;
                      sh:minCount 1 ;
                      sh:maxCount 1
                    ] .
```

- Shape name: `shape:{ClassName}Must{BehaviorName}` in PascalCase — the rule as a phrase (for example `shape:SalesOrderMustHaveCustomer`)
- `rdfs:label`: human-readable description of the rule
- `sh:message`: the violation message displayed to users — write it as a complete sentence
- Property path uses `{ClassName}.{propName}` — **never** just the prop name
- Constraints cover rules about data: required, range, pattern, value list, relationship class.

### Every property block carries `sh:name` and `sh:maxCount`

`uip ont artifacts check` warns on each `sh:property` block without `sh:name` (`SHC-007`) or `sh:maxCount` (`SHC-006`).

1. `sh:name` is the property's `rdfs:label`. Add it to every block.
2. `sh:maxCount 1` goes on every block except a `CHOICE_SET_MULTIPLE` property. Each data property is one entity column, and each relationship is one `RELATIONSHIP` field on the referencing entity, so both hold at most one value per row. The inverse side gets no shape.
3. A `CHOICE_SET_MULTIPLE` property holds several values per row: never give it `sh:maxCount 1`. The `SHC-006` WARNING on that block is expected. Leave it, and do not count it as a fix to make.

---

## Property Constraint Patterns

### Required data property
```turtle
sh:property [
    sh:path     ont:{ClassName}.{propName} ;
    sh:name     "{property label}" ;
    sh:datatype xsd:{type} ;
    sh:minCount 1 ;
    sh:maxCount 1
] ;
```

### Optional data property
```turtle
sh:property [
    sh:path     ont:{ClassName}.{propName} ;
    sh:name     "{property label}" ;
    sh:datatype xsd:{type} ;
    sh:maxCount 1
] ;
```

### Required relationship (exactly one)
```turtle
sh:property [
    sh:path     ont:{verbPhrase} ;
    sh:name     "{verb phrase label}" ;
    sh:class    ont:{TargetClass} ;
    sh:minCount 1 ;
    sh:maxCount 1
] ;
```

An optional relationship drops `sh:minCount 1`.

### Numeric range constraint
```turtle
sh:property [
    sh:path         ont:{ClassName}.{amountProp} ;
    sh:name         "{property label}" ;
    sh:datatype     xsd:decimal ;
    sh:minCount     1 ;
    sh:maxCount     1 ;
    sh:minInclusive 0
] ;
```

### String pattern constraint
```turtle
sh:property [
    sh:path     ont:{ClassName}.{emailProp} ;
    sh:name     "{property label}" ;
    sh:datatype xsd:string ;
    sh:minCount 1 ;
    sh:maxCount 1 ;
    sh:pattern  "^[^@]+@[^@]+\\.[^@]+$"
] ;
```

---

## Value list from a choice set

A `CHOICE_SET_SINGLE` field holds one of the values of its choice set (`sh:maxCount 1`). The constraint lists those values by name, exactly as the choice set spells them (case-sensitive), with the choice set's value names in the same order.

```turtle
shape:SalesOrderStatusMustBeListed
    a               sh:NodeShape ;
    rdfs:label      "Sales order status must be an OrderStatus value" ;
    sh:message      "A sales order status must be Open, Shipped or Cancelled" ;
    sh:targetClass  ont:SalesOrder ;
    sh:property     [ sh:path     ont:SalesOrder.status ;
                      sh:name     "status" ;
                      sh:datatype xsd:string ;
                      sh:minCount 1 ;
                      sh:maxCount 1 ;
                      sh:in       ( "Open" "Shipped" "Cancelled" )
                    ] .
```

- Read the names with `uip df choice-sets list-values <CHOICE_SET> --local --output json`. Never type them from memory.
- Use `sh:datatype xsd:string`. The value name is the literal, not an identifier.
- A `CHOICE_SET_MULTIPLE` field is the same shape without `sh:maxCount 1`: each selected value is one triple, and each must be in the list. Its `SHC-006` WARNING is expected ([rule 3 above](#every-property-block-carries-shname-and-shmaxcount)).
- When the choice set gains or loses a value, update the `sh:in` list in the same change.

---

## Junction class shapes (many-to-many)

A junction class has two required object properties — one to each side of the relationship. Write one shape that enforces both.

```turtle
shape:{JunctionClass}MustLinkBothSides
    a               sh:NodeShape ;
    rdfs:label      "{JunctionClass} must link both sides" ;
    sh:message      "Each {JunctionClass} record must reference exactly one {SideA} and one {SideB}" ;
    sh:targetClass  ont:{JunctionClass} ;
    sh:property     [ sh:path     ont:{propToSideA} ;
                      sh:name     "{side A label}" ;
                      sh:class    ont:{SideA} ;
                      sh:minCount 1 ;
                      sh:maxCount 1
                    ] ;
    sh:property     [ sh:path     ont:{propToSideB} ;
                      sh:name     "{side B label}" ;
                      sh:class    ont:{SideB} ;
                      sh:minCount 1 ;
                      sh:maxCount 1
                    ] .
```

Use `sh:minCount 1 ; sh:maxCount 1` on both sides — a junction record that is missing either FK is malformed. Add extra `sh:property` blocks for any additional fields on the junction class (e.g. enrolment date, coverage tier) following the standard required/optional patterns above.

---

## Full worked example

A complete `SalesOps-constraints.ttl` for the Orders domain: `Customer`, `SalesOrder.customer` (a `RELATIONSHIP`) and `SalesOrder.status` (choice set `OrderStatus`). It is a model to adapt, not a file to copy verbatim.

```turtle
@prefix ont:   <https://ontology.uipath.com/SalesOps#> .
@prefix rdfs:  <http://www.w3.org/2000/01/rdf-schema#> .
@prefix sh:    <http://www.w3.org/ns/shacl#> .
@prefix shape: <https://ontology.uipath.com/shapes#> .
@prefix xsd:   <http://www.w3.org/2001/XMLSchema#> .

shape:CustomerMustHaveName
    a               sh:NodeShape ;
    rdfs:label      "Customer must have a name" ;
    sh:message      "A customer must declare a name" ;
    sh:targetClass  ont:Customer ;
    sh:property     [ sh:path     ont:Customer.customerName ;
                      sh:name     "customer name" ;
                      sh:datatype xsd:string ;
                      sh:minCount 1 ;
                      sh:maxCount 1
                    ] .

shape:SalesOrderMustHaveCustomer
    a               sh:NodeShape ;
    rdfs:label      "Sales order must have a customer" ;
    sh:message      "A sales order must be placed by exactly one customer" ;
    sh:targetClass  ont:SalesOrder ;
    sh:property     [ sh:path     ont:placedBy ;
                      sh:name     "placed by" ;
                      sh:class    ont:Customer ;
                      sh:minCount 1 ;
                      sh:maxCount 1
                    ] .

shape:SalesOrderStatusMustBeListed
    a               sh:NodeShape ;
    rdfs:label      "Sales order status must be an OrderStatus value" ;
    sh:message      "A sales order status must be Open, Shipped or Cancelled" ;
    sh:targetClass  ont:SalesOrder ;
    sh:property     [ sh:path     ont:SalesOrder.status ;
                      sh:name     "status" ;
                      sh:datatype xsd:string ;
                      sh:minCount 1 ;
                      sh:maxCount 1 ;
                      sh:in       ( "Open" "Shipped" "Cancelled" )
                    ] .
```
