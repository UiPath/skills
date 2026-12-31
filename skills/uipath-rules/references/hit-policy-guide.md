# Hit Policies, Totals and Allowed Values

`UNIQUE` and `FIRST` need nothing here. Read this when the answer is a list, the most serious match, or a total of the matching rows, or when a column has allowed values.

## Pick the policy

| The caller reads | `hitPolicy` | The table needs |
|---|---|---|
| One answer, the most serious of the rows that match | `PRIORITY` | `<outputValues>` listing the answers in rank order, highest first |
| Every matching answer, ranked | `OUTPUT ORDER` | The same `<outputValues>`, and a list result type |
| Every matching answer, in any order | `COLLECT` | A list result type ([Shape](#shape)) |
| Every matching answer, in row order | `RULE ORDER` | A list result type |
| The total, lowest or highest of the matching rows | `COLLECT` with `aggregation="SUM"`, `"MIN"` or `"MAX"` | A `number` output and a `number` result type |
| How many rows match | `COLLECT` with `aggregation="SUM"`, every row answering `1` | The same, and always a last row of `-` cells answering `0`: without it, no match gives `null`. `COUNT` counts different answers: three matching rows that all answer `1` count as 1 |

The rank comes from `<outputValues>`, not from the rows, so the rows stay in the policy's order. Never sort the rows, or add a second decision that sorts, to get a rank. Two matches of the same rank: the earlier row comes first.

## Shape

`COLLECT`, `RULE ORDER` and `OUTPUT ORDER` answer with a list, so they need a list type, declared before the first `<decision>`:

```xml
<itemDefinition id="itemDefinition_tTextList" name="tTextList" isCollection="true">
  <typeRef>string</typeRef>
</itemDefinition>
```

The decision's result takes that type; the output column keeps the type of one answer. Only `OUTPUT ORDER` needs the `<outputValues>`:

```xml
<variable id="variable_repairs" name="repairs" typeRef="tTextList" />
<decisionTable id="decisionTable_repairs" hitPolicy="OUTPUT ORDER">
  …
  <output id="output_repairs" label="Repairs" name="repairs" typeRef="string">
    <outputValues id="outputValues_repairs">
      <text>"Brakes","Tyres","Paint"</text>
    </outputValues>
  </output>
  …
</decisionTable>
```

`PRIORITY` is the same table with no `itemDefinition`: the `variable` takes the type of one answer, `string` here and `number` for ranked numbers.

A list result type is always an `itemDefinition` with `isCollection="true"`. `string list` and `list<string>` are not types: `validate` accepts them and the engine then refuses the rule.

## When no row matches

A total, and `PRIORITY`, answer `null`. A list comes back to the caller as `[]`, but a decision that reads a `RULE ORDER` or `OUTPUT ORDER` list gets `null`, and `count()` on it fails: read it as `if repairs = null then [] else repairs`. When the request names another answer for "none of these", give it a row:

- `SUM`, `MAX` or a count, with 0 for "none": a last row of `-` cells answering `0`.
- `PRIORITY`: a last row of `-` cells answering the lowest rank.
- A default that could beat a real match, such as 40 beside a limit of 60 under `MIN`: a row of `-` cells joins every total, so it would turn 60 into 40. Use `PRIORITY` instead: list the numbers in `<outputValues>` in the order they win, the default last, and end with a row of `-` cells answering the default. Keep `MIN` or `MAX` only when every row tests a single column: the last row then writes each column's leftover cases, such as `not("Suite")` and `<= 14`. One row cannot say "not A or not B", so it misses cases once a row tests two columns.

**Never write `<defaultOutputEntry>`.** `validate` and the engine accept it, but the designer cannot open a table that has one.

## Allowed values

`<inputValues>`, after the column's `<inputExpression>`, and `<outputValues>` each hold their list in a `<text>` child, every value quoted on its own, or a range such as `[0..100]`:

```xml
<inputValues id="inputValues_plan">
  <text>"Free","Team","Business"</text>
</inputValues>
```

Never write the list as an attribute (`<inputValues text="…" />`): `validate` passes and the column has no allowed values.

An input outside the list does not fail the run. The engine reads it as `null`, which a `-` cell and a `not(…)` cell still match. When such a value must get no answer, write the allowed values in the row that means "everyone else", never `-`.
