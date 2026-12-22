# Excel Activities API Reference

Reference for the `excel` service from `UiPath.Excel.Activities` package.

**Required package:** `"UiPath.Excel.Activities": "[3.3.1]"`

**Required namespaces:** each `.cs` file needs `using` directives for the namespaces it uses, including files whose class derives from `CodedWorkflow`. Add the ones you need from this list:

```csharp
using System;
using System.Collections.Generic;
using System.Data;                         // DataTable
using UiPath.CodedWorkflows;               // CodedWorkflow, [Workflow]
using UiPath.Excel;                        // core types: ExcelValue, WorksheetQuickHandle, ConflictBehavior, etc.
using UiPath.Excel.Activities;             // activity-level types
using UiPath.Excel.Activities.API;         // IWorkHandle and IWorkbookQuickHandle extension methods, ExcelOperations static methods
using UiPath.Excel.Activities.API.Models;  // WorkbookOptions, UseOptions, etc. (ConflictBehavior is in UiPath.Excel)
```

> **Note:** An ordinary `using` directive applies only to the file that contains it. Only a `global using` covers the whole project, and coded projects have no implicit ones. Studio adds these namespaces only to a new coded file that it creates while this package is installed. In a file created any other way (by hand, by a coding agent, or before the package was installed), add them yourself.
>
> Without `using UiPath.Excel.Activities.API;`, calls such as `wb.ReadRange(...)` fail with `CS1061`.

**Service accessor:** `excel` (type `IExcelService`)

---

## Two API Layers

The Excel API has two layers:

1. **Windows (Interop) API** — uses `excel.UseExcelFile(...)` returning `IWorkbookQuickHandle`. This is the modern, full-featured API that opens Excel via COM interop. Supports sheets, ranges, cells, tables, charts, pivot tables, filtering, sorting, macros, etc. See [windows-api.md](windows-api.md).

2. **Portable API** — uses `excel.UseWorkBook(...)` returning `IWorkHandle`. This is a lightweight API that works cross-platform using a non-interop engine. Supports basic read/write/append operations and CSV operations. See [portable-api.md](portable-api.md).

**Always prefer the Windows API (`UseExcelFile`) unless cross-platform compatibility is required.**

For full coded workflow examples, see [examples.md](examples.md).

---

## Key Enum Reference Summary

| Enum | Values |
|---|---|
| `ReadFormattingOptions` | `Default`, `RawValue`, `DisplayValue` |
| `ResizeWindowOptions` | `None`, `Minimize`, `Maximize` |
| `EmptyRowBehavior` | `Stop`, `StopAfterThreeConsecutiveEmptyRows`, `Skip`, `Process` |
| `CopyPasteRangeOptions` | `All`, `Values`, `Formulas`, `Formats` |
| `FindReplaceOptions` | `Find`, `Replace`, `ReplaceAll` |
| `LookInOptions` | `Values`, `Formulas` |
| `InsertRowPosition` | `Start`, `End`, `Specific` |
| `DeleteRowsOption` | `Specific`, `Visible`, `Hidden`, `Duplicates` |
| `ColumnRelativePosition` | `Before`, `After` |
| `ColumnsCompare` | `IndividualColumns`, `AllColumns` |
| `MatchType` | `LargestValueLessOrEqual`, `ExactlyEqual`, `SmallestValueGreaterOrEqual` |
| `LastRowConfiguration` | `LastPopulatedRow`, `FirstEmptyRow` |
| `LogicalOperator` | `And`, `Or` |
| `PdfSaveQuality` | `StandardQuality`, `MinimumQuality` |
| `ExcelSaveAsType` | `OpenXmlWorkbook`, `BinaryWorkbook`, `MacroEnabledWorkbook`, `OldWorkbook` |
| `ExcelLabelOperation` | `None`, `Add`, `Clear` |
| `DelimitatorOptions` | `Comma`, `Semicolon`, `Pipe`, `Caret`, `Tab` |
| `PivotTableLayoutRowType` | `Compact`, `Tabular`, `Outline` |
| `ExcelChartAction` | `CopyToClipboard`, `SaveAsPicture` |
