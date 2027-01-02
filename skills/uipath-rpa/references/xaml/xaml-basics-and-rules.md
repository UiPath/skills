# XAML Basics and Rules

XAML critical rules, the reference each XAML task needs, the activity-sourcing procedure and the file anatomy.

<!--skill-flavor:host-scope:start-->
<!--skill-flavor:host-scope:end-->

## Critical Rules — XAML (Rules 4c–4d, 16–21a, 24–25b)

Every XAML create or edit follows these, with SKILL.md § Common Rules and § XAML Rules 22–23.

4c. **[XAML] Name arguments and variables by the Workflow Analyzer naming rules in force**, entry points and library public workflows included, and clear every naming warning `build` reports (`validate` runs no analyzer). Defaults: a direction prefix on arguments (`in_InvoiceId`, `out_Result`, `io_Browser`; ST-NMG-002); `dt_` after it on a DataTable argument (`in_dt_Rows`; ST-NMG-011) and first on a DataTable variable (`dt_Rows`; ST-NMG-009); then letters, digits only at the end (`in_dt_InvoiceRows`, not `in_dt_Invoice_Rows`). An organization can change the rules; a warning's pattern overrides these defaults. No prefix on coded workflow arguments ([../coded/operations-guide.md § Add a Workflow File to Existing Project](../coded/operations-guide.md#add-a-workflow-file-to-existing-project), step 3), the Global Exception Handler's `errorInfo` and `result` ([../error-handling-guide.md § Global Exception Handler](../error-handling-guide.md#8-global-exception-handler-geh)), or test-data arguments ([../testing-guide.md § Data-Driven Testing](../testing-guide.md#data-driven-testing)). Library public arguments: [library-authoring-guide.md § The Public-Workflow Contract](../library-authoring-guide.md#the-public-workflow-contract--mandatory).
4d. **[XAML] Clear the nesting warnings `build` reports** on what the task writes, at the thresholds in force (defaults: an `If` inside three others, whatever sits between them, ST-MRD-007; more than seven nested activities, Sequences not counted, ST-MRD-009). `If`s chained through `Else` are one Else If; branches on one value are a Switch; a branch that ends its item or workflow (Continue, Break, Return, a raised exception) leaves the rest after the `If`, not in its `Else`; what stays too deep is extracted, since an invoked workflow starts its own count.
16. **[XAML] Activity docs are the source of truth:** always check `{PROJECT_DIR}/.local/docs/packages/{PackageId}/` first.
17. **[XAML] Know the project before writing:** read `project.json` (expression language, packages) and the conventions of existing workflows; never write XAML blind.
18. **[XAML] Batch-author, single gate.** Author each workflow complete in one `Write`, every activity sourced card → memory → Rule 21 triple ([execution-maps-guide.md § Source precedence](../execution-maps-guide.md#source-precedence--every-activity-you-author)), then gate per Rule 3 and Rule 4. A gate failure on a card-covered activity does not reopen `activities find`/`get-default-xaml`. When more than 2 errors have an unclear origin, stub out half the new activities and re-validate. In a project just created from `BlankTemplate`, the first workflow's `Write` replaces the scaffolded `Main.xaml`, so do not Read it first; a template project's `Main.xaml` (REFramework and others) is the template's workflow: read it before changing it.
19. **[XAML] Fix errors in order:** Package (install or update, which brings its docs) → Structure (§ XAML File Anatomy, § Editing Existing Files) → Type (docs, enum values, [jit-custom-types-schema.md](jit-custom-types-schema.md)) → Activity Properties (docs, conditional groups, OverloadGroup conflicts) → Logic (expression language; UIA runtime failures: [uia-policies-catalog.md § Running UI Automation Workflows](../uia-policies-catalog.md#running-ui-automation-workflows)). Leave minor configuration you cannot settle to the user; InvokeCode only as a last resort.
20. **[XAML] Flowchart structure and ViewState both control rendering.** Every `FlowStep`/`FlowDecision`/`FlowSwitch` is a direct child of `<Flowchart>`, wired through `Flowchart.StartNode`, `FlowStep.Next` and branches with `<x:Reference>` + `x:Name`; never put a `FlowStep` inside the preceding `<FlowStep.Next>`, since only direct children enter `Flowchart.Nodes` and nested-only steps render almost nothing. In new Flowchart, StateMachine and ProcessDiagram workflows every node needs `ShapeLocation` + `ShapeSize` (`ConnectorLocation` optional): without them Studio stacks nodes at (0,0) and does not auto-arrange ([canvas-layout-guide.md](canvas-layout-guide.md)). Sequences need no ViewState.
21. **[XAML] Read `<Activity>.md` before `activities get-default-xaml` for every activity not on the common-activity card.**
    - **Cards first.** [common-activity-card.md](../common-activity-card.md) and [common-pattern-card.md](../common-pattern-card.md) are lookups: Grep `^### ` for their entries, then Read the matching ones (each ends at the next `###`); read a card whole only when the plan needs more than 5 of its entries. On a hit, author from that entry alone, skipping `activities find`, `get-default-xaml` and the activity MD. The precedence is card → agent memory ([§ Cross-session memory](../execution-maps-guide.md#cross-session-memory)) → full triple; memory replaces only the triple, and `validate`/`build` still gate. The card is the only allowlist: never extend it by your own judgement.
    - **Other activities:** follow § Activity Property Surface and Starter XAML, fanned out across activities: all `find` calls in parallel, then all doc Reads, then all `get-default-xaml` calls, never one activity at a time.
    - **Triggers:** when the class ends in `Trigger`, the namespace contains `.Triggers`, or the description mentions “starts a job”, “Monitor Events” or “Trigger Scope”, also read the bundled `../activity-docs/<PackageId>/<closest-version>/activities/<Activity>.md` and the package's bundled `overview.md`, because the generated docs omit placement and deployment context. Placement follows [trigger-pattern-guide.md](../trigger-pattern-guide.md).
21a. **[XAML] Built-in workflow activities use the card only for this allowlist:** `Sequence`, `If`, `Switch<T>`, `TryCatch`, `While`, `DoWhile`, `ForEach<T>`, `Assign`, `MultipleAssign`, `LogMessage`, `WriteLine`, `Delay`, `Throw`, `Rethrow`. For anything else, check [common-pattern-card.md](../common-pattern-card.md) the same way (text-file read/append/write, file copy, CSV, DataTable→CSV, queue publish, retry wrap, `InvokeWorkflowFile`, InvokeCode rows, HTTP→JSON); use the full Rule 21 only when both cards miss. `Pick`, `Parallel` and `ParallelForEach<T>` are on neither card. Studio's While, Do While and For Each are `UiPath.Core.Activities.InterruptibleWhile`, `InterruptibleDoWhile` and `ForEach<T>`, not the `System.Activities.Statements` classes.
24. **[XAML] Wrap every container body and branch in `<Sequence>`, a single activity included**, when creating and when editing: Studio's designer expects the wrap as a drop zone, and `validate` and `build` accept the bare form, so neither catches a missing wrapper. Slots and wrapper names are in § Container Activity Bodies — Wrap in Sequence.
25. **[XAML] Every activity element has a unique, permanent `sap2010:WorkflowViewState.IdRef`**: breakpoints (`debug start --breakpoints 'activityIdRef=...'`), `focus-activity` and `validate` locations use it.
    - A new activity gets `<TypeName>_<N>`, where `<TypeName>` is the local name without prefix, keeping generic backtick-arity (`ForEach`1`, `Catch`1`, `Switch`1`), and `<N>` is the highest existing N for that type in the file + 1; Grep `IdRef="<TypeName>_` first. Never fill gaps or reuse deleted numbers; new files start each type at `_1`. The format is only `<TypeName>_<N>`: descriptive suffixes such as `Assign_OutputDir` are wrong, since `DisplayName` describes.
    - Never change an existing activity's IdRef for a property, `DisplayName`, expression, move or wrapping edit, and never renumber after a deletion. A wrapper gets a new IdRef while the inner keeps its own; a replacement of a different type, or a copy, gets a new one by the rule above.
    - IdRefs go on the root `<Activity>` (`ActivityBuilder_1`) and on every activity, including `Sequence`, `FlowStep`/`FlowDecision`/`FlowSwitch`, `State`, `Transition`, `Catch`1`, `AssignOperation`, `CSharpValue`1` and `CSharpReference`1`; never on `Variable`, `InArgument`/`OutArgument`/`InOutArgument`, `ActivityAction`, `DelegateInArgument` or `x:Reference`. Card snippets and `get-default-xaml` output carry none: add them when inserting.
25a. **[XAML] Name every activity by what it does, uniquely inside its workflow** — `Set invoice total`, not `Assign`. The analyzer warns on a repeated display name (ST-NMG-004: `X display name is defined many times`) and a default one (ST-MRD-002: `Activity X has a default name`); the body Sequences of § Container Activity Bodies keep their names. Names the user dictates, or a source's names kept by request, stay as given, and both warnings are expected there.
25b. **[XAML] In a Windows project, put two or more consecutive assignments in one `Multiple Assign`**, named for what the values set together (`Set invoice totals`), so a run of assignments reads as one step. Its assignments carry no display names: Rule 25a names the `Multiple Assign`, never each value. Portable projects have no `Multiple Assign` ([common-activity-card.md § Multiple Assign](../common-activity-card.md#multiple-assign)).

## Task Navigation — XAML

| When the task… | Read |
|---|---|
| writes test cases, test activities, execution templates or mocks | [testing-guide.md](../testing-guide.md), by section; Rule 10 |
| adds arguments, variables, imports, assembly references, expressions, resource types; needs a full example | [xaml-editing-catalog.md](xaml-editing-catalog.md): Grep `^###`, read matching entries |
| binds an output or complex-object property whose attribute form fails | [xaml-editing-catalog.md § Property Binding](xaml-editing-catalog.md#property-binding-attributes-vs-child-elements) |
| writes C# expressions | [csharp-activity-binding-guide.md](csharp-activity-binding-guide.md) |
| builds a Flowchart or State Machine | [canvas-layout-guide.md](canvas-layout-guide.md): § Flowchart Structure & Wiring and § Flowchart Layout, or § State Machine Layout |
| builds a Long Running Workflow (`upa:ProcessDiagram`) | [long-running-workflow-guide.md](long-running-workflow-guide.md), then canvas-layout-guide.md |
| uses Data Fabric entities or filters | [DataService overview](../activity-docs/UiPath.DataService.Activities/overview.md), [filter builder guide](../activity-docs/UiPath.DataService.Activities/guides/data-service-filter-builder-guide.md) |
| calls an Integration Service connector | [is-connector-xaml-guide.md](../is-connector-xaml-guide.md), after checking the connection exists |
| starts on an event (mail, time, queue, file, UI click, connector) or edits a `ui:TriggerScope` | [trigger-pattern-guide.md](../trigger-pattern-guide.md) |

## Activity Property Surface and Starter XAML

Never write activity XAML from memory: the doc gives properties, types, defaults, required scopes, conditional groups and valid configurations; `uip rpa activities get-default-xaml` gives namespaces, references and non-default properties. For every activity off the cards:

1. `uip rpa activities find --query "<keyword>" --output json` → class name, type ID, `isDynamicActivity`. Results cover all packages, installed or not, and nothing marks the right one: when several do the same action, take the one the package's `overview.md` names (Office 365 mail: the `*Connections` activities; classic `SendMail`/`GetMail` need `Office365ApplicationScope`).
2. Read the doc per SKILL.md § Resolving Packages & Activity Docs, Step 2: `{PROJECT_DIR}/.local/docs/packages/<PackageId>/activities/<Activity>.md`, else `../activity-docs/<PackageId>/<closest-version>/activities/<Activity>.md`; package unknown: `ls` `.local/docs/packages/` and its `activities/`. Docs and starters exist only for installed packages, and older versions often ship no docs: update first (SKILL.md § Resolving Packages & Activity Docs). `UiPath.UIAutomation.Activities` has no bundled fallback (Rule 7a). No doc anywhere: record the package as third-party and warn the surface may be incomplete. Write a checklist of required and use-case-relevant properties; if you cannot name the required ones, you read the wrong file.
3. Get the starter:
   ```bash
   uip rpa activities get-default-xaml --activity-class-name "<FULLY_QUALIFIED_CLASS>" --output json
   uip rpa activities get-default-xaml --activity-type-id "<TYPE_ID>" --connection-id "<CONN_ID>" --output json   # dynamic (connector-backed)
   ```
4. Add the checklist properties the starter lacks. An empty checklist without a third-party flag means step 2 was skipped: go back.

**Skip-tax:** starters omit type-default properties (`null`, `0`, `false`, unset), such as `ClickType`, `KeyModifiers`, `WaitForReady`, `EmptyFieldMode`. `NGetText`'s starter is `<uix:NGetText HealingAgentBehavior="SameAsCard" />`: bind a new Get Text's output to `TextString` (`OutArgument<string>`). `NGetText.Value` is unknown (`Cannot set unknown member`) and breaks the activity tree and Object Repository linking; an existing `Text="..."` binding (legacy output, still written) is valid and stays.

On `Cannot set unknown member '<Class>.<Prop>'` or `Could not find member`, check the installed version's doc and starter: names drift between versions (`InputMode` became `InteractionMode`, `EmptyField` became `EmptyFieldMode`). JIT custom types of dynamic activities: [jit-custom-types-schema.md](jit-custom-types-schema.md). Still unclear after doc, `find` and starter: [cli-reference.md § workflow-examples](../cli-reference.md#workflow-examples).

**Approach and provider.** API, UI automation or connector: decide when the request states it or one alone is viable, otherwise ask, and install nothing until it is settled. Provider: the one named, the only match, an installed package, a project connection or what the project uses; ask only as a last resort, offering the top 2–4 with a recommendation.

## Container Activity Bodies — Wrap in Sequence

| Activity | Slot → wrapper |
|---|---|
| `If` | `If.Then`, `If.Else` → `<Sequence DisplayName="Then">`/`"Else"` |
| `While`, `DoWhile`, `ForEach<T>` (`ForEach.Body` → `ActivityAction<T>`) | body → `<Sequence DisplayName="Body">` |
| `TryCatch` | `Try`, each `Catch` → `ActivityAction<T>` body, `Finally` → `"Try"`/`"Catch"`/`"Finally"` |
| `Switch<T>` | `Default`, each case → `<Sequence>`; a case's carries `x:Key="..."` |
| `Pick` | each `PickBranch.Trigger`, `.Action` → `<Sequence>` |
| `NApplicationCard` | `Body` → `ActivityAction<...>` → `<Sequence DisplayName="Do">` |
| any `Body` typed `Activity` | `<Sequence>` |

Copy card containers from [common-activity-card.md](../common-activity-card.md); off-card bodies (`Pick`, `Parallel`, `ParallelForEach<T>`, package activities) from the wrapped shape `get-default-xaml` returns. Editing a bare slot adds the wrapper in the same edit.

## XAML File Anatomy

`x:Class` is the file's project-relative path without `.xaml`, separators, spaces and hyphens as underscores: `Workflows/Send - Email.xaml` → `Workflows_Send___Email`. Dots fail with *"Invalid ActivityBuilder name … Suggested name …"*, and a hyphen fails once an argument has a default (*"is not a valid XAML member name"*). `<x:Members>` is the root's first child: placed after the `TextExpression` blocks, it makes `pack` write an entry point without arguments, which neither `validate` nor `pack` reports. In a C# project the root also carries `sap2010:ExpressionActivityEditor.ExpressionActivityEditor="C#"`, as `init` writes it in `Main.xaml`: without it Studio opens the file as VisualBasic and refuses it, while `validate` and `build` pass.

```xml
<Activity mc:Ignorable="sap sap2010 sads" x:Class="FolderName_FileName"
  sap2010:WorkflowViewState.IdRef="ActivityBuilder_1"
  xmlns="http://schemas.microsoft.com/netfx/2009/xaml/activities"
  xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006"
  xmlns:sap="http://schemas.microsoft.com/netfx/2009/xaml/activities/presentation"
  xmlns:sap2010="http://schemas.microsoft.com/netfx/2010/xaml/activities/presentation"
  xmlns:sads="http://schemas.microsoft.com/netfx/2010/xaml/activities/debugger"
  xmlns:x="http://schemas.microsoft.com/winfx/2006/xaml"
  <!-- package xmlns -->
  >
  <x:Members>
    <x:Property Name="in_Name" Type="InArgument(x:String)" />
    <x:Property Name="out_Result" Type="OutArgument(x:Int32)" />
  </x:Members>
  <TextExpression.NamespacesForImplementation>
    <sco:Collection x:TypeArguments="x:String" xmlns:sco="clr-namespace:System.Collections.ObjectModel;assembly=System.Private.CoreLib">
      <x:String>System</x:String><x:String>System.Collections.Generic</x:String><x:String>System.Linq</x:String>
    </sco:Collection>
  </TextExpression.NamespacesForImplementation>
  <TextExpression.ReferencesForImplementation>
    <sco:Collection x:TypeArguments="AssemblyReference" xmlns:sco="clr-namespace:System.Collections.ObjectModel;assembly=System.Private.CoreLib">
      <AssemblyReference>System</AssemblyReference>
    </sco:Collection>
  </TextExpression.ReferencesForImplementation>
  <Sequence DisplayName="Main Sequence" sap2010:WorkflowViewState.IdRef="Sequence_1">
    <Sequence.Variables><Variable x:TypeArguments="x:String" Name="tempVar" Default="hello" /></Sequence.Variables>
  </Sequence>
</Activity>
```

The root declares `xmlns:sap2010` and lists `sap2010` in `mc:Ignorable`. Fill `ReferencesForImplementation` per [common-pitfalls.md § Assembly References Studio Requires and the CLI Does Not Check](common-pitfalls.md#assembly-references-studio-requires-and-the-cli-does-not-check). Never add `<sap2010:WorkflowViewState.ViewStateManager>` to a new file.

## Respect Expression Language

Read `expressionLanguage` in `project.json`; new projects default to `VisualBasic`. **VB:** `&`, `=` and `[bracket]` expressions. **C#:** `+`, `==`, `<CSharpValue>` for inputs and `<CSharpReference>` for outputs without a namespace prefix ([csharp-activity-binding-guide.md](csharp-activity-binding-guide.md)); never `[bracket]` shorthand, which creates `VisualBasicValue` and a multiple-language error.

A variable that a call fills by reference (`TryParse`, `TryCreate`, `TryGetValue`) is set inside that expression only, in VB and C#: after an Assign, or in the `Then` of an If whose condition holds the call, it has its old value although the call returned `True`. Use it in the same expression, with the variable declared: `If(Integer.TryParse(text, n), n, 0)`, C# `int.TryParse(text, out n) ? n : 0` (`out var` does not compile). This works for value types only (`Integer`, `Decimal`, `DateTime`): a `String`, `Object`, `Version` or `MailAddress` variable stays empty in VB and fails the C# build (`CS0206`), which `validate` does not catch. Read a dictionary with `If(d.ContainsKey(key), d(key), other)`, C# `d.ContainsKey(key) ? d[key] : other`; get any other reference type from a method in a coded source file that returns it, or from Invoke Code.

## Editing Existing Files

Change only the needed section; never reformat or re-indent the file. Keep every root `xmlns` (removing a referenced one breaks validation), every IdRef (Rule 25) and the ViewState of unchanged nodes; never edit an existing `<sap2010:WorkflowViewState.ViewStateManager>`, which can corrupt the designer layout. Read existing node positions before adding canvas nodes.
