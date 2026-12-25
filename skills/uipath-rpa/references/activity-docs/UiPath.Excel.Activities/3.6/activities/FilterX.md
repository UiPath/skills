# Filter

`UiPath.Excel.Activities.Business.FilterX`

Creates a filter in a range, table, or sheet based on the values in a single column. Can also be used to clear existing filters.

**Package:** `UiPath.Excel.Activities`
**Platform:** Windows only
**Required Scope:** `ExcelApplicationCard`. How to nest the activity in it and write ranges, cells, and sheets: [Scope and references in XAML](../overview.md#scope-and-references-in-xaml)

## Properties

### Input
| Name | Display Name | Kind | Type | Required | Default | Description |
|------|-------------|------|------|----------|---------|-------------|
| `Range` | Source range | InArgument | `IReadWriteRangeRef` | Yes | | The sheet, range, or table to filter. |
| `ColumnName` | Column name | InArgument | `string` | Yes (when not clearing) | | The column containing the values to filter. Required when `ClearFilter` is `False`. When `ClearFilter` is `True`, if provided, only the specified column's filter is cleared; otherwise all filters are cleared. |

### Configuration
| Name | Display Name | Type | Default | Description |
|------|-------------|------|---------|-------------|
| `ClearFilter` | Clear any existing filter | `bool` | `False` | Clear any existing filters already applied to the target range. |
| `UseAdvancedFilter` | Use advanced filter | `bool` | `False` | Switch between basic and advanced filter modes. Hidden when `ClearFilter` is `True`. |
| `BasicFilter` | Basic filter | `ExcelFilterSettings` | | A list of values to match against. Rows matching any of the listed values are shown. Visible when `ClearFilter` is `False` and `UseAdvancedFilter` is `False`. |
| `AdvancedFilter` | Advanced filter | `ExcelFilterSettings` | | One or two conditions using operators (e.g., equals, greater than, starts with) combined with a logical operator (And/Or). Visible when `ClearFilter` is `False` and `UseAdvancedFilter` is `True`. |

## Valid Configurations

- **Clear all filters:** Set `ClearFilter` to `True` and leave `ColumnName` empty.
- **Clear a specific column filter:** Set `ClearFilter` to `True` and specify `ColumnName`.
- **Basic filter:** Set `ClearFilter` to `False`, `UseAdvancedFilter` to `False`, and configure `BasicFilter` with a list of values.
- **Advanced filter:** Set `ClearFilter` to `False`, `UseAdvancedFilter` to `True`, and configure `AdvancedFilter` with one or two conditions.

### Enum Reference

#### `FilterMode`
| Value | Display Name |
|-------|-------------|
| `Basic` | Basic |
| `Advanced` | Advanced |

#### `LogicalOperator`
| Value | Display Name |
|-------|-------------|
| `And` | And |
| `Or` | Or |

#### `ExcelFilterOperator`
| Value | Display Name |
|-------|-------------|
| `NONE` | None |
| `LT` | < |
| `GT` | > |
| `LTE` | <= |
| `GTE` | >= |
| `EQ` | = |
| `NOTEQ` | != |
| `EMPTY` | Is Empty |
| `NOTEMPTY` | Is Not Empty |
| `STARTSWITH` | Starts With |
| `ENDSWITH` | Ends With |
| `CONTAINS` | Contains |
| `NOTSTARTSWITH` | Does Not Start With |
| `NOTENDSWITH` | Does Not End With |
| `NOTCONTAINS` | Does Not Contain |

## XAML Example
```xml
<excel:ExcelApplicationCard DisplayName="Excel Application Scope">
  <!-- Basic filter example -->
  <excel:FilterX
    Range="[Excel.Sheet(&quot;Sheet1&quot;)]"
    ColumnName="Status"
    ClearFilter="False"
    DisplayName="Filter">
    <excel:FilterX.FilterArgument>
      <filter:FilterArgument Mode="Basic">
        <filter:FilterArgument.BasicFiltersArgument>
          <filter:BasicFilterArgument>
            <filter:BasicFilterArgument.BasicFilters>
              <scg:List x:TypeArguments="InArgument(x:String)" Capacity="4">
                <InArgument x:TypeArguments="x:String">Active</InArgument>
                <InArgument x:TypeArguments="x:String">Pending</InArgument>
              </scg:List>
            </filter:BasicFilterArgument.BasicFilters>
          </filter:BasicFilterArgument>
        </filter:FilterArgument.BasicFiltersArgument>
      </filter:FilterArgument>
    </excel:FilterX.FilterArgument>
  </excel:FilterX>
</excel:ExcelApplicationCard>
```

`filter` is `xmlns:filter="clr-namespace:UiPath.Excel.Activities.Business.Filter;assembly=UiPath.Excel.Activities"` and `scg` is `xmlns:scg="clr-namespace:System.Collections.Generic;assembly=System.Private.CoreLib"`. `BasicFilters` needs the explicit list: without it the file does not load (`Collection property ... is null`).

## Notes
- The `FilterArgument` property is not directly visible in the designer; instead, the designer exposes `BasicFilter` and `AdvancedFilter` views.
- The `HasHeaders` property is always `True` and not exposed in the designer.
- When clearing filters, if `ColumnName` is omitted, all column filters on the range are cleared.
- The filter range cannot overlap any existing Excel tables.
- Advanced filter supports up to two conditions linked by an `And`/`Or` logical operator.
