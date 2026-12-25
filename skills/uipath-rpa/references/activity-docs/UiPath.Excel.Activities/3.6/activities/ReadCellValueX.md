# Read Cell Value

`UiPath.Excel.Activities.Business.ReadCellValueX`

Reads the value from a specified Excel cell. Can return either the formatted display value or the raw underlying value.

**Package:** `UiPath.Excel.Activities`
**Platform:** Windows only
**Required Scope:** `ExcelApplicationCard`. How to nest the activity in it and write ranges, cells, and sheets: [Scope and references in XAML](../overview.md#scope-and-references-in-xaml)

## Properties

### Input
| Name | Display Name | Kind | Type | Required | Default | Description |
|------|-------------|------|------|----------|---------|-------------|
| `Cell` | Cell | InArgument | `IReadCellRef` | Yes | | The address of the cell from which to read the value. |

### Options
| Name | Display Name | Kind | Type | Required | Default | Description |
|------|-------------|------|------|----------|---------|-------------|
| `GetFormattedText` | Get formatted text | Property | `bool` | No | `True` | Retrieves value including any formatting applied in Excel. If false, the raw value is retrieved. |

### Output
| Name | Display Name | Kind | Type | Description |
|------|-------------|------|------|-------------|
| `SaveTo` | Save to | OutArgument | `object` | Where to save the value read from the cell. |

## XAML Example
```xml
<excel:ExcelApplicationCard DisplayName="Use Excel File">
  <excel:ReadCellValueX
    Cell="[Excel.Sheet(&quot;Sheet1&quot;).Cell(&quot;B5&quot;)]"
    GetFormattedText="True"
    DisplayName="Read Cell Value">
    <excel:ReadCellValueX.SaveTo>
      <OutArgument x:TypeArguments="x:String">[cellValue]</OutArgument>
    </excel:ReadCellValueX.SaveTo>
  </excel:ReadCellValueX>
</excel:ExcelApplicationCard>
```

## Notes
- The `SaveTo` output is a non-generic `OutArgument` and can hold any type (string, number, date, etc.). Write it as a child element with the type of the variable; the attribute form `SaveTo="[cellValue]"` does not load.
- When `GetFormattedText` is `True`, the value as displayed in Excel (e.g., "$1,234.56") is returned.
- When `GetFormattedText` is `False`, the raw underlying value (e.g., `1234.56`) is returned.
- The `Cell` must be a valid single-cell reference; otherwise a runtime error is thrown.
