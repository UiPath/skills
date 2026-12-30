# XAML Editing Catalog

Per-operation and per-activity catalogs for XAML authoring: editing operations (arguments, variables, imports, assembly references, global variables, expressions, resource types, property binding) and complete reference workflows.

**Read contract — per entry, never end-to-end:** Grep `^###` on this file to list entries with line numbers, then Read ONLY entries matching the operation or activity at hand. If unsure whether an entry applies, read it. Do not read this file top to bottom.

## Common Editing Operations

### Adding Arguments (In/Out/InOut)

Add `x:Property` elements inside `<x:Members>` with `InArgument`, `OutArgument`, or `InOutArgument`, named per Rule 4c ([xaml-basics-and-rules.md](xaml-basics-and-rules.md#critical-rules--xaml-rules-4c4d-1621a-2425b)):

```xml
<x:Members>
  <x:Property Name="in_CustomerName" Type="InArgument(x:String)" />
  <x:Property Name="out_ProcessedCount" Type="OutArgument(x:Int32)" />
  <x:Property Name="io_Names" Type="InOutArgument(scg:List(x:String))" />
</x:Members>
```

### Setting Default Values for Arguments

Put defaults on the root `<Activity>` using both canonical self-namespace parts:

```xml
<Activity x:Class="TestCase" xmlns:this="clr-namespace:" this:TestCase.in_FileName="report.pdf" xmlns="http://schemas.microsoft.com/netfx/2009/xaml/activities" xmlns:x="http://schemas.microsoft.com/winfx/2006/xaml">
  <x:Members><x:Property Name="in_FileName" Type="InArgument(x:String)" /></x:Members>
</Activity>
```

`xmlns:this="clr-namespace:"` resolves `this:` to `x:Class`; `this:<ClassName>.<argName>="<value>"` is required. A bare `<argName>="<value>"` is rejected. The default compiles as a `Literal<T>` in the generated constructor and is used when invocation supplies no value (for example, `uip rpa run` without `--input-arguments`).

**Three default-value forms that DO NOT work** — every one of them is rejected by the XAML loader. Authoring agents have repeatedly tried these and lost time to confusing errors — don't:

| Bad form | Error |
|---|---|
| `<Activity in_FileName="...">` (no `xmlns:this` or class qualifier) | `member (in_FileName) is not supported by DynamicActivity` |
| `<x:Property Name="in_FileName" ...><InArgument>...</InArgument></x:Property>` | `DynamicActivityProperty does not have a content property` |
| `<x:Property.Value>...</x:Property.Value>` | `x:Property member (Value) is not supported by DynamicActivityProperty` |

If an empty string is a replacement sentinel, put a ternary in each `CSharpValue`/`VisualBasicValue`, e.g.:

```xml
<CSharpValue x:TypeArguments="x:String">string.IsNullOrEmpty(in_FileName) ? "report.pdf" : in_FileName</CSharpValue>
```

Prefer the root-attribute default first.

### Adding Variables

Put `Variable` elements in the containing activity's `.Variables` block; scope is that activity (Sequence, Flowchart, etc.):

```xml
<Sequence.Variables>
  <Variable x:TypeArguments="x:String" Name="filePath" />
  <Variable x:TypeArguments="x:Int32" Name="counter" Default="0" />
  <Variable x:TypeArguments="x:Boolean" Name="isValid" Default="True" />
</Sequence.Variables>
```

`x:` and `s:` are aliases, not separate type systems: `x:String` and `s:String` both mean `System.String`. The `x:` schema registers only `x:String`, `x:Int32`, `x:Int64`, `x:Double`, `x:Boolean`, `x:Byte`, `x:Single`, `x:Decimal`, `x:Char`, `x:Object`, and `x:TimeSpan`. Other CLR types, including `DateTime`, `DateTimeOffset`, and `Guid`, require `s:` with `xmlns:s="clr-namespace:System;assembly=System.Private.CoreLib"`; `x:DateTime` and `x:DateTimeOffset` produce `Cannot create unknown type`. See `common-pitfalls.md` → *"Invalid Use of `x:` Prefix for Non-Builtin CLR Types"*.

### Adding Namespace Imports

Add `<x:String>` entries:

```xml
<x:String>System.Data</x:String>
<x:String>System.IO</x:String>
<x:String>UiPath.Excel</x:String>
```

### Adding Assembly References

Add `<AssemblyReference>` entries:

```xml
<AssemblyReference>System.Data</AssemblyReference>
<AssemblyReference>UiPath.Excel.Activities</AssemblyReference>
```

### Global Variables

Project-wide variables and constants live in `.project/globalVariables.json`, one entry each. A workflow reads them without declaring them, which makes them the channel for state no argument carries, such as the configuration an execution template loads ([testing-guide.md § Execution Templates](../testing-guide.md#execution-templates)).

```json
[
  {
    "Constant": false,
    "Name": "<NAME>",
    "TypeFullyQualifiedName": "<ASSEMBLY_QUALIFIED_TYPE>",
    "UnresolvedTypeFullyQualifiedName": null,
    "Expression": null,
    "IsLiteral": false
  },
  {
    "Constant": true,
    "Name": "StatusFailed",
    "TypeFullyQualifiedName": "System.String, System.Private.CoreLib, Version=8.0.0.0, Culture=neutral, PublicKeyToken=7cec85d7bea7798e",
    "UnresolvedTypeFullyQualifiedName": null,
    "Expression": "\"FAILED\"",
    "IsLiteral": false
  }
]
```

`TypeFullyQualifiedName` is the assembly-qualified type name, as Studio writes it for a variable of that type. A constant holds its value as an expression: a text keeps its quotes, a number stands bare (`"3"`).

Each workflow that reads one imports its namespace ([§ Adding Namespace Imports](#adding-namespace-imports)): `GlobalConstantsNamespace` for a constant, `GlobalVariablesNamespace` for a variable. Without the import `build` fails with `BC30451: '<NAME>' is not declared`.

- **VB expressions** read both by name: `<NAME>("Key")`, `TimeSpan.Parse(<CONSTANT>)`.
- **C# expressions** qualify them: `GlobalVariables.<NAME>["Key"]`, `GlobalConstants.<CONSTANT>`.

### Expressions

#### C# Expressions (`expressionLanguage: CSharp`)

These rules apply to XAML projects whose `project.json` has `expressionLanguage: CSharp`, not coded workflows (`.cs`), which use plain C# and not `CSharpValue`/`CSharpReference`.

Use explicit `<CSharpValue>` for reads/evaluation and `<CSharpReference>` for writes/lvalues inside `<InArgument>`/`<OutArgument>`:

```xml
<Assign DisplayName="Set Name">
  <Assign.To><OutArgument x:TypeArguments="x:String"><CSharpReference x:TypeArguments="x:String">fullName</CSharpReference></OutArgument></Assign.To>
  <Assign.Value><InArgument x:TypeArguments="x:String"><CSharpValue x:TypeArguments="x:String">firstName + " " + lastName</CSharpValue></InArgument></Assign.Value>
</Assign>
```

Do not use `[bracket]` shorthand: it creates `VisualBasicValue` nodes during deserialization and causes validation failures for C#-only syntax (`null`, `?.`, `??`, `typeof()`, etc.). Each C# expression is a lambda expression tree and supports no statements, `out var` (`TryParse`), optional-argument overloads (`CS0854`), or calls into coded source-file types ([common-pitfalls.md § C# XAML Expressions Compile as Expression Trees](common-pitfalls.md)). If a transform outgrows one expression, escalate per [data-manipulation-guide.md § Exception](../data-manipulation-guide.md): Invoke Code, or a coded workflow via Invoke Workflow File.

For `InArgument<T>`/`OutArgument<T>` attribute bindings in C# XAML, non-literal attributes (for example `Message="variableName"` or `Text="&quot;Hello &quot; + name"`) are not evaluated as expressions. They may remain literal and validate, build, and run with the wrong value, or fail deserialization if the type rejects them. Use `<CSharpValue>`/`<CSharpReference>` for anything other than a plain literal. See [csharp-activity-binding-guide.md](csharp-activity-binding-guide.md), including § C# Expression Pitfalls.

Safe attribute values use no expression evaluator: literal strings on `InArgument<String>` (`Text="Book trip"`, `DisplayName="Open file"`), enums (`Level="Info"`, `ClickType="Single"`, `MouseButton="Left"`), numbers, booleans, `{x:Null}`, and `TimeSpan` literals (`Duration="00:00:02"`). For activity-specific recipes (`LogMessage.Message` as `InArgument<Object>`, `NGetText.TextString` as `OutArgument<String>`, `StartProcess.FileName` with composed paths, `Assign`, `If.Condition`, etc.), use [csharp-activity-binding-guide.md](csharp-activity-binding-guide.md), the canonical lookup for each property.

#### VB Expressions (`expressionLanguage: VisualBasic`)

Use VB syntax and `[bracket]` shorthand, the default deserialization target:

```xml
<InArgument x:TypeArguments="x:String">[firstName & " " & lastName]</InArgument>
```

Check `project.json`'s `expressionLanguage` before choosing syntax.

### Resource Types (IResource / ILocalResource)

Some file inputs require resource abstractions rather than strings:

| Type | Description | When Used |
|---|---|---|
| `IResource` | Generic resource (local file, remote file, cloud attachment) | Activities accepting any file source |
| `ILocalResource` | Local disk file with `LocalPath` | Activities requiring a local filesystem file |
| `IRemoteResource` | Remote resource with a URI and local copy | Cloud/API-sourced files |

Set resource-typed properties with expressions that create the resource—`LocalResource.FromPath(filePath)` or the Path Exists activity. For both XAML forms and the required `UiPath.Platform.ResourceHandling` namespace, see [common-pitfalls.md § IResource / ILocalResource](common-pitfalls.md#iresource--ilocalresource--string-path-conversion).

Some activities use bucket storage (`.storage/`). Design-time resources in `.storage/.runtime/<bucket>/` are packed into the published NuPkg and available at runtime; do not edit storage resources directly in XAML.

### Property Binding: Attributes vs Child Elements

Both forms are valid. Attributes suit strings, enums, booleans and VB bracket expressions:

```xml
<ui:LogMessage Message="[myVar]" Level="Info" />
```

Child elements suit complex objects (`BackupSlot`, `MailboxArgument`, `ActivityAction`, dictionaries) and output properties whose attribute form fails:

```xml
<ui:SomeActivity>
  <ui:SomeActivity.Result>
    <OutArgument x:TypeArguments="x:String">[outputVar]</OutArgument>
  </ui:SomeActivity.Result>
</ui:SomeActivity>
```

## XAML Reference Examples

Complete workflow patterns demonstrating XAML structure and activity configuration.

### Example 1: Basic Activities (LogMessage, If/Else, Assign)

VB project with core workflow activities. Shows If/Then/Else branching and Assign pattern.

```xml
<Activity mc:Ignorable="sap sap2010" x:Class="Main"
  xmlns="http://schemas.microsoft.com/netfx/2009/xaml/activities"
  xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006"
  xmlns:sap="http://schemas.microsoft.com/netfx/2009/xaml/activities/presentation"
  xmlns:sap2010="http://schemas.microsoft.com/netfx/2010/xaml/activities/presentation"
  xmlns:scg="clr-namespace:System.Collections.Generic;assembly=System.Private.CoreLib"
  xmlns:sco="clr-namespace:System.Collections.ObjectModel;assembly=System.Private.CoreLib"
  xmlns:ui="http://schemas.uipath.com/workflow/activities"
  xmlns:x="http://schemas.microsoft.com/winfx/2006/xaml">
  <VisualBasic.Settings>
    <x:Null />
  </VisualBasic.Settings>
  <sap2010:WorkflowViewState.IdRef>ActivityBuilder_1</sap2010:WorkflowViewState.IdRef>
  <TextExpression.NamespacesForImplementation>
    <sco:Collection x:TypeArguments="x:String">
      <!-- Standard system namespaces -->
      <x:String>System</x:String>
      <x:String>System.Collections.Generic</x:String>
      <x:String>System.Linq</x:String>
      <x:String>UiPath.Core</x:String>
      <x:String>UiPath.Core.Activities</x:String>
      <!-- ... other standard imports ... -->
    </sco:Collection>
  </TextExpression.NamespacesForImplementation>
  <TextExpression.ReferencesForImplementation>
    <sco:Collection x:TypeArguments="AssemblyReference">
      <AssemblyReference>System</AssemblyReference>
      <AssemblyReference>System.Activities</AssemblyReference>
      <AssemblyReference>UiPath.System.Activities</AssemblyReference>
      <!-- ... other standard references ... -->
    </sco:Collection>
  </TextExpression.ReferencesForImplementation>
  <Sequence DisplayName="Main Sequence" sap2010:WorkflowViewState.IdRef="Sequence_1">
    <Sequence.Variables>
      <Variable x:TypeArguments="x:Boolean" Name="isWeekend" />
    </Sequence.Variables>
    <!-- LogMessage activity -->
    <ui:LogMessage DisplayName="Log Message" sap2010:WorkflowViewState.IdRef="LogMessage_1"
      Message="[DateTime.Now.ToString() + &quot; - Execution started&quot;]" />
    <!-- If/Then/Else with Assign activities -->
    <If Condition="[DateTime.Now.DayOfWeek = DayOfWeek.Saturday OrElse DateTime.Now.DayOfWeek = DayOfWeek.Sunday]"
      sap2010:WorkflowViewState.IdRef="If_1">
      <If.Then>
        <Sequence DisplayName="Then" sap2010:WorkflowViewState.IdRef="Sequence_2">
          <Assign sap2010:WorkflowViewState.IdRef="Assign_1">
            <Assign.To>
              <OutArgument x:TypeArguments="x:Boolean">[isWeekend]</OutArgument>
            </Assign.To>
            <Assign.Value>
              <InArgument x:TypeArguments="x:Boolean">[True]</InArgument>
            </Assign.Value>
          </Assign>
        </Sequence>
      </If.Then>
      <If.Else>
        <Sequence DisplayName="Else" sap2010:WorkflowViewState.IdRef="Sequence_3">
          <Assign sap2010:WorkflowViewState.IdRef="Assign_2">
            <Assign.To>
              <OutArgument x:TypeArguments="x:Boolean">[isWeekend]</OutArgument>
            </Assign.To>
            <Assign.Value>
              <InArgument x:TypeArguments="x:Boolean">[False]</InArgument>
            </Assign.Value>
          </Assign>
        </Sequence>
      </If.Else>
    </If>
  </Sequence>
</Activity>
```

**Key patterns:**
- `ui:LogMessage` uses `xmlns:ui="http://schemas.uipath.com/workflow/activities"`
- VB expressions: `OrElse` instead of `||`, no brackets on simple values
- `If.Then` and `If.Else` each wrap content in a `Sequence` — required, not optional. See [xaml-basics-and-rules.md § Container Activity Bodies — Wrap in Sequence](xaml-basics-and-rules.md#container-activity-bodies--wrap-in-sequence) for the full slot list
- `Assign` uses `Assign.To` (OutArgument) and `Assign.Value` (InArgument) with explicit `x:TypeArguments`

### Example 2: Package Connector Activity (Office 365 Get Newest Email)

Shows a package-based activity with `ConnectionId` for Integration Service.

```xml
<Activity mc:Ignorable="sap sap2010" x:Class="GetNewestEmail"
  VisualBasic.Settings="{x:Null}"
  sap2010:WorkflowViewState.IdRef="ActivityBuilder_1"
  <!-- standard xmlns omitted — see Example 1 -->
  xmlns:umam="clr-namespace:UiPath.MicrosoftOffice365.Activities.Mail;assembly=UiPath.MicrosoftOffice365.Activities"
  xmlns:umame="clr-namespace:UiPath.MicrosoftOffice365.Activities.Mail.Enums;assembly=UiPath.MicrosoftOffice365.Activities"
  xmlns:umamm="clr-namespace:UiPath.MicrosoftOffice365.Activities.Mail.Models;assembly=UiPath.MicrosoftOffice365.Activities"
  xmlns:usau="clr-namespace:UiPath.Shared.Activities.Utils;assembly=UiPath.MicrosoftOffice365.Activities"
  xmlns:x="http://schemas.microsoft.com/winfx/2006/xaml">
  <!-- Namespaces include package-specific imports -->
  <TextExpression.NamespacesForImplementation>
    <sco:Collection x:TypeArguments="x:String">
      <!-- Standard imports + package-specific -->
      <x:String>UiPath.MicrosoftOffice365.Activities.Mail.Enums</x:String>
      <x:String>UiPath.MicrosoftOffice365.Models</x:String>
      <x:String>UiPath.Shared.Services.Graph.Mail.Models</x:String>
      <x:String>UiPath.MicrosoftOffice365.Activities.Mail.Filters</x:String>
      <x:String>UiPath.MicrosoftOffice365.Activities.Mail.Models</x:String>
      <x:String>UiPath.MicrosoftOffice365.Activities.Mail</x:String>
      <x:String>UiPath.Shared.Activities</x:String>
      <!-- ... -->
    </sco:Collection>
  </TextExpression.NamespacesForImplementation>
  <TextExpression.ReferencesForImplementation>
    <sco:Collection x:TypeArguments="AssemblyReference">
      <!-- Standard refs + package-specific -->
      <AssemblyReference>UiPath.MicrosoftOffice365.Activities</AssemblyReference>
      <AssemblyReference>UiPath.MicrosoftOffice365</AssemblyReference>
      <!-- ... -->
    </sco:Collection>
  </TextExpression.ReferencesForImplementation>
  <Sequence DisplayName="GetNewestEmail" sap2010:WorkflowViewState.IdRef="Sequence_1">
    <!-- Activity with ConnectionId for Integration Service -->
    <umam:GetNewestEmail
      ConnectionAccountName="{x:Null}" ContinueOnError="{x:Null}" Filter="{x:Null}"
      FolderIdBackup="{x:Reference __ReferenceID0}" FreeTextFilter="{x:Null}"
      Mailbox="{x:Null}" MailboxBackup="{x:Reference __ReferenceID1}"
      ManualEntryFolder="{x:Null}" QueryFilter="{x:Null}" Result="{x:Null}"
      AuthScopesInvalid="False" BodyAsHtml="False"
      BrowserFolder="Inbox" BrowserFolderId="Inbox"
      ConnectionId="6265de1b-4264-ed11-ade6-e42aac668fcd"
      DisplayName="Get Newest Email"
      FilterSelectionMode="ConditionBuilder"
      sap2010:WorkflowViewState.IdRef="GetNewestEmail_1"
      Importance="Any" MarkAsRead="False" SelectionMode="Browse"
      UnreadOnly="False" UseConnectionService="True"
      UseSharedMailbox="False" WithAttachmentsOnly="False">
      <!-- Complex nested configuration objects (BackupSlot, MailFolderArgument, etc.) -->
      <umam:GetNewestEmail.MailFolderArgument>
        <umamm:MailFolderArgument ConnectionDescriptor="{x:Null}" ManualEntryFolder="{x:Null}"
          BrowserFolder="Inbox" BrowserFolderId="Inbox"
          ConnectionKey="d04f100e-8b4e-ec11-981f-e42aac66a34d"
          SelectionMode="Browse">
          <umamm:MailFolderArgument.Backup>
            <usau:BackupSlot x:TypeArguments="umame:ItemSelectionMode"
              x:Name="__ReferenceID0" StoredValue="Browse">
              <usau:BackupSlot.BackupValues>
                <scg:Dictionary x:TypeArguments="umame:ItemSelectionMode, scg:List(x:Object)" />
              </usau:BackupSlot.BackupValues>
            </usau:BackupSlot>
          </umamm:MailFolderArgument.Backup>
        </umamm:MailFolderArgument>
      </umam:GetNewestEmail.MailFolderArgument>
      <!-- GetNewestEmail.MailboxArg: analogous MailboxArgument with its own BackupSlot
           (x:Name="__ReferenceID1", x:TypeArguments="umame:MailboxSelectionMode") -->
    </umam:GetNewestEmail>
  </Sequence>
</Activity>
```

**Key patterns:**
- `ConnectionId` attribute holds the Integration Service connection GUID
- Nullable properties use `{x:Null}` explicitly
- Complex sub-objects (MailFolderArgument, MailboxArgument) with `BackupSlot` pattern
- `x:Reference` / `x:Name` for cross-referencing objects within the XAML
- Multiple package-specific xmlns prefixes (`umam`, `umame`, `umamm`, `usau`)

### Example 3: Integration Service `ConnectorActivity`

For the generic IS `ConnectorActivity` shape, worked example, editing rules, and JIT-generated assemblies, use [../is-connector-xaml-guide.md](../is-connector-xaml-guide.md).
