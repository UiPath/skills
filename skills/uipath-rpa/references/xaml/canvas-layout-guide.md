# Canvas Layout Guide

How to generate ViewState for Flowchart, State Machine, and Long Running Workflow (ProcessDiagram) canvases so nodes render with a usable layout in UiPath Studio.

**When to generate ViewState:**
- **Sequences**: ViewState is optional — Studio auto-stacks children vertically. Only `IsExpanded=True` matters.
- **Flowcharts, State Machines, ProcessDiagrams**: ViewState is **mandatory** for usable layout. Without it, Studio stacks all nodes at (0,0).

## Flowchart Structure & Wiring

### When to Use a Flowchart

Branching logic with multiple decision points, loops, and back-edges. Best when the flow is a graph rather than a straight sequence. For straight-line steps use a `Sequence`; for state-driven processes use a State Machine; for BPMN-style event-driven long waits use a Long Running Workflow (ProcessDiagram).

### Node Vocabulary

| Node | Purpose | Successor wiring |
|------|---------|------------------|
| `FlowStep` | Wraps **exactly one** activity (which may be a container). The unit of work. | `FlowStep.Next` → one node |
| `FlowDecision` | Boolean branch. `Condition` plus `True`/`False` targets. | `FlowDecision.True` / `.False` → one node each |
| `FlowSwitch<T>` | Multi-way branch keyed by an expression: one key against literal cases. Conditions tried in order (the first true one wins) are a chain of `FlowDecision`s, one per condition, the default the last False; a key computed from them hides each case's condition in one expression. | `Default` plus one target per case |

A `FlowStep` wraps one activity. If that activity is a container (`Sequence`, `NApplicationCard`, `TryCatch`), its children stay nested and are NOT separate nodes. See [§ What Counts as a Node](#what-counts-as-a-node).

### Wiring

**Rule:** every `FlowStep`/`FlowDecision`/`FlowSwitch` is a **direct child of `<Flowchart>`** with an `x:Name`. Links between nodes are made with `<x:Reference>__ReferenceIDn</x:Reference>` inside property elements — never by physically nesting one node inside another.

```xml
<Flowchart DisplayName="My Flowchart" sap2010:WorkflowViewState.IdRef="Flowchart_1">
  <Flowchart.StartNode>
    <x:Reference>__ReferenceID0</x:Reference>
  </Flowchart.StartNode>
  <FlowStep x:Name="__ReferenceID0">
    <ui:LogMessage DisplayName="Step 1" />
    <FlowStep.Next>
      <x:Reference>__ReferenceID1</x:Reference>
    </FlowStep.Next>
  </FlowStep>
  <FlowDecision x:Name="__ReferenceID1">
    <FlowDecision.Condition>
      <CSharpValue x:TypeArguments="x:Boolean">condition</CSharpValue>
    </FlowDecision.Condition>
    <FlowDecision.True>
      <x:Reference>__ReferenceID0</x:Reference>
    </FlowDecision.True>
    <!-- FlowDecision.False omitted = end of flow -->
  </FlowDecision>
</Flowchart>
```

### Where `<x:Reference>` Goes

`<x:Reference>` is used ONLY inside property elements to create cross-references between nodes:

| Property Element | Container | Purpose |
|-----------------|-----------|---------|
| `Flowchart.StartNode` | Flowchart | Points to the first node |
| `FlowStep.Next` | Flowchart | Links to the next node |
| `FlowDecision.True` / `.False` | Flowchart | Branch targets |
| `Transition.To` | State Machine | Transition destination state |
| `StateMachine.InitialState` | State Machine | Starting state (attribute form: `{x:Reference ...}`) |
| `ProcessDiagram.StartNode` | ProcessDiagram | Points to start event |
| `EventNode.Next` / `TaskNode.Next` | ProcessDiagram | Links to next node |
| `DecisionNode.True` / `.False` | ProcessDiagram | Branch targets |

### Node Registration

Only nodes in the `Flowchart.Nodes` collection render — and that collection is built from the **direct children** of `<Flowchart>`. A node that is not a direct child is never registered, so the designer does not draw it, regardless of ViewState. The same registration rules apply to `<StateMachine>` (States) and `<upa:ProcessDiagram>` and its node types (`EventNode`, `TaskNode`, `DecisionNode`, `SwitchNode<T>`, `SplitNode`, `MergeNode`, `SubProcessNode`, `EndNode`, `BoundaryNode`).

Two cases:

1. **Direct children** of the container — already registered. Do NOT also add a trailing `<x:Reference>`.
2. **Inline definitions** inside a property element (e.g., a `FlowStep` written inside `<FlowDecision.True>`) — MUST add a trailing `<x:Reference>` entry as a direct child of the container to register them.

**Correct — inline node registered with trailing `<x:Reference>`:**
```xml
<Flowchart>
  <Flowchart.StartNode>
    <x:Reference>__ReferenceID0</x:Reference>
  </Flowchart.StartNode>
  <FlowDecision x:Name="__ReferenceID0">        <!-- direct child — no trailing ref -->
    <FlowDecision.True>
      <FlowStep x:Name="__ReferenceID1">         <!-- inline definition -->
        ...
      </FlowStep>
    </FlowDecision.True>
  </FlowDecision>
  <x:Reference>__ReferenceID1</x:Reference>      <!-- register inline node -->
</Flowchart>
```

**Wrong — re-listing a direct child:**
```xml
<Flowchart>
  <FlowStep x:Name="__ReferenceID0">             <!-- direct child -->
    ...
  </FlowStep>
  <x:Reference>__ReferenceID0</x:Reference>      <!-- WRONG — already a direct child -->
</Flowchart>
```

#### Forbidden — nested FlowStep chains

Do NOT build the flow by physically nesting each `FlowStep` inside the previous one's `<FlowStep.Next>` (a deep chain with only the first node under `<Flowchart.StartNode>`). Nested-only steps never enter `Flowchart.Nodes`, so the designer renders almost nothing — invisible regardless of ViewState. Wire successors by reference (as in [§ Wiring](#wiring)) and keep every step a direct child.

**Wrong** — Step 2 nested inside Step 1's `.Next`; `Flowchart.Nodes` holds only Step 1, so Step 2 never renders:
```xml
<Flowchart sap2010:WorkflowViewState.IdRef="Flowchart_1">
  <Flowchart.StartNode>
    <x:Reference>__ReferenceID0</x:Reference>
  </Flowchart.StartNode>
  <FlowStep x:Name="__ReferenceID0">
    <ui:LogMessage DisplayName="Step 1" />
    <FlowStep.Next>
      <FlowStep>                              <!-- WRONG — nested, not registered -->
        <ui:LogMessage DisplayName="Step 2" />
      </FlowStep>
    </FlowStep.Next>
  </FlowStep>
</Flowchart>
```

#### `__ReferenceID` Gotchas

- `__ReferenceID` values must be unique within the entire XAML file — duplicate IDs cause deserialization errors. When adding nodes manually, use a number higher than any existing one (Studio auto-renumbers on copy-paste; manual XAML editing doesn't).
- When copying from flowchart to sequence, elements may be ordered backwards due to node ordering in XAML.
- `x:Reference` can only refer to elements with `x:Name` in the same XAML file — cross-file references are not supported.

### No Orphan Nodes

Every node except the start must be reachable: referenced by `Flowchart.StartNode`, a `FlowStep.Next`, or a decision/switch branch. A `FlowStep` with no incoming reference and no `FlowStep.Next` is an orphan — it renders as a disconnected box and is almost always a leftover. Do not generate them.

### Condition Expressions

`FlowDecision.Condition` and `FlowSwitch` expressions follow the project's expression language:

- **C# projects:** `<CSharpValue x:TypeArguments="x:Boolean">condition</CSharpValue>`
- **VB projects:** `<mva:VisualBasicValue x:TypeArguments="x:Boolean" ExpressionText="condition" />`, or the attribute form `Condition="[condition]"` on the `FlowDecision` (brackets, XML-escaped), as the § 3 FlowDecision example uses

Structure first, then coordinates: ViewState positions a node **only after** it is registered — see [§ 3. Flowchart Layout](#3-flowchart-layout) below and SKILL.md Rule 20.

### Annotations

`sap2010:Annotation.AnnotationText="…"` on a `FlowDecision`, on a node's activity and on the `<Flowchart>` itself validates and shows in Studio. Annotate where node names repeat by design (names dictated by a source or by the user): say what the name stands for at that node, and on the Flowchart how the canvas is laid out.

### Exception Handling Across Nodes

A `TryCatch` is a tree container: it cannot span nodes, and its Catch cannot continue at a node. Keep the handler inside the Catch when it ends (rethrows, logs and ends) or rejoins at the TryCatch's next node. Put it on the canvas when it rejoins the flow at another node, or when several protected regions share one handler or one retry tail:

1. The protected steps are one `FlowStep` holding a `TryCatch`; its Catch of `s:Exception` only assigns the exception to a workflow variable (body in a `Sequence`, Rule 24).
2. A `FlowDecision` `storedException IsNot Nothing` follows: True leads into the handler's first node, False to the protected steps' next node.
3. The handler's nodes sit on the canvas; a retry is a link back.
4. A node assigns `Nothing` to the variable once the exception is handled, before any link back to a protected node.
5. The final failure throws the stored variable ([error-handling-guide.md § 4](../error-handling-guide.md#4-throw--rethrow)).

```xml
<!-- standard xmlns omitted; xmlns:s="clr-namespace:System;assembly=System.Private.CoreLib"; Flowchart.Variables declares storedException as s:Exception -->
<FlowStep x:Name="__ReferenceID2" sap2010:WorkflowViewState.IdRef="FlowStep_2">
  <sap:WorkflowViewStateService.ViewState>
    <scg:Dictionary x:TypeArguments="x:String, x:Object">
      <av:Point x:Key="ShapeLocation">240,230</av:Point>
      <av:Size x:Key="ShapeSize">110,70</av:Size>
    </scg:Dictionary>
  </sap:WorkflowViewStateService.ViewState>
  <TryCatch DisplayName="Search: Find Record, Check Folder" sap2010:WorkflowViewState.IdRef="TryCatch_1">
    <TryCatch.Try>
      <Sequence DisplayName="Search" sap2010:WorkflowViewState.IdRef="Sequence_2"><!-- the protected steps --></Sequence>
    </TryCatch.Try>
    <TryCatch.Catches>
      <Catch x:TypeArguments="s:Exception" sap2010:WorkflowViewState.IdRef="Catch`1_1">
        <ActivityAction x:TypeArguments="s:Exception">
          <ActivityAction.Argument>
            <DelegateInArgument x:TypeArguments="s:Exception" Name="caught" />
          </ActivityAction.Argument>
          <Sequence DisplayName="Store the exception" sap2010:WorkflowViewState.IdRef="Sequence_3">
            <Assign DisplayName="Store the exception" sap2010:WorkflowViewState.IdRef="Assign_1">
              <Assign.To><OutArgument x:TypeArguments="s:Exception">[storedException]</OutArgument></Assign.To>
              <Assign.Value><InArgument x:TypeArguments="s:Exception">[caught]</InArgument></Assign.Value>
            </Assign>
          </Sequence>
        </ActivityAction>
      </Catch>
    </TryCatch.Catches>
  </TryCatch>
  <FlowStep.Next><x:Reference>__ReferenceID3</x:Reference></FlowStep.Next>
</FlowStep>
<FlowDecision x:Name="__ReferenceID3" Condition="[storedException IsNot Nothing]" DisplayName="Search failed?"
              sap2010:Annotation.AnnotationText="True when a protected step failed." sap2010:WorkflowViewState.IdRef="FlowDecision_1">
  <sap:WorkflowViewStateService.ViewState>
    <scg:Dictionary x:TypeArguments="x:String, x:Object">
      <x:Boolean x:Key="IsExpanded">True</x:Boolean>
      <av:Point x:Key="ShapeLocation">265,350</av:Point>
      <av:Size x:Key="ShapeSize">60,60</av:Size>
    </scg:Dictionary>
  </sap:WorkflowViewStateService.ViewState>
  <FlowDecision.True><x:Reference>__ReferenceID4</x:Reference></FlowDecision.True>   <!-- the handler's first node -->
  <FlowDecision.False><x:Reference>__ReferenceID9</x:Reference></FlowDecision.False> <!-- the protected steps' next node -->
</FlowDecision>
```

### Converting a Sequence to a Flowchart

Variables that exist only to steer control flow — set in branches, read by a `While` condition or an `If` at the top of a loop (`done`, `needReconnect`, `searchOk`) — are links in disguise; a conversion that keeps them draws the structured program, not the flow. To convert:

1. Find each such flag's writers and readers.
2. Replace "set the flag, fall through to the reader" with a link from the writer to the node the reader would branch to.
3. Delete the flag and the `While` or `If` that read it.
4. Keep exception scopes per [§ Exception Handling Across Nodes](#exception-handling-across-nodes).

### Editing a File Studio Saved

Studio rewrites a Flowchart authored as direct-child nodes linked by `x:Reference` into inline nodes nested in `.Next` / `.True` / `.False` with trailing `x:Reference` registrations ([§ Node Registration](#node-registration)), and adds `HintSize` and `ConnectorLocation`. Both forms are valid, so a diff after the user opens the file in Studio is expected, not a defect — and an Edit against the text as authored then fails. Re-read the file before editing it.

---

---

## 1. Required XAML Namespaces

Add these to the root `<Activity>` element when generating ViewState:

```xml
xmlns:av="http://schemas.microsoft.com/winfx/2006/xaml/presentation"
xmlns:sap="http://schemas.microsoft.com/netfx/2009/xaml/activities/presentation"
xmlns:sap2010="http://schemas.microsoft.com/netfx/2010/xaml/activities/presentation"
xmlns:scg="clr-namespace:System.Collections.Generic;assembly=System.Private.CoreLib"
```

| Prefix | Purpose |
|--------|---------|
| `av` | WPF types: `Point`, `Size`, `PointCollection` for coordinates |
| `sap` | `VirtualizedContainerService.HintSize`, `WorkflowViewStateService.ViewState` |
| `sap2010` | `WorkflowViewState.IdRef`, `ExpressionActivityEditor`, annotations |
| `scg` | `Dictionary` for ViewState storage |

For Long Running Workflows, also add:
```xml
xmlns:upa="clr-namespace:UiPath.Process.Activities;assembly=UiPath.Process.Activities"
xmlns:upas="clr-namespace:UiPath.Process.Activities.Shared;assembly=UiPath.Process.Activities"
```

---

## 2. ViewState System

Every activity gets an inline ViewState dictionary and a unique IdRef:

```xml
<FlowStep x:Name="__ReferenceID0" sap2010:WorkflowViewState.IdRef="FlowStep_1">
  <sap:WorkflowViewStateService.ViewState>
    <scg:Dictionary x:TypeArguments="x:String, x:Object">
      <av:Point x:Key="ShapeLocation">170,110</av:Point>
      <av:Size x:Key="ShapeSize">110,70</av:Size>
      <av:PointCollection x:Key="ConnectorLocation">225,180 225,230</av:PointCollection>
    </scg:Dictionary>
  </sap:WorkflowViewStateService.ViewState>
  <!-- activity content -->
</FlowStep>
```

### IdRef Naming

Generation, stability, and scope rules: [xaml-basics-and-rules.md Rule 25](xaml-basics-and-rules.md#critical-rules--xaml-rules-1621a-24-25-25a-25b). Canvas examples: `Flowchart_1`, `FlowStep_1`, `FlowDecision_1`, `FlowSwitch`1_1`, `StateMachine_1`, `State_1`, `Transition_1`, `ProcessDiagram_1`, `EventNode_1`, `TaskNode_1`.

### HintSize

Every activity should have `sap:VirtualizedContainerService.HintSize` as an attribute (not in the ViewState dict):
```xml
<Assign sap:VirtualizedContainerService.HintSize="110,70" sap2010:WorkflowViewState.IdRef="Assign_1">
```

---

## 3. Flowchart Layout

Node vocabulary, structure & wiring, and node registration: [§ Flowchart Structure & Wiring](#flowchart-structure--wiring) above. This section covers layout coordinates and ViewState only.

### What Counts as a Node

A node is one `FlowStep` / `FlowDecision` / `FlowSwitch` on the canvas. A `FlowStep` wraps **exactly one** activity — which may be a container (`Sequence`, `NApplicationCard`, `NCheckState`, `TryCatch`). Activities **inside** a container are NOT separate nodes; they stay nested in their parent and never get their own `ShapeLocation`. Promote a step to its own node only when it is a top-level step in the process flow. Example: an `NCheckState`'s `Throw` belongs inside the `IfNotExists` branch — making it a sibling node would change when it runs.

One node per top-level step → separate boxes. One step's children nested → stay inside that box. Do not invert this into "every activity is a node."

### Required vs. Optional ViewState Keys

`ShapeLocation` + `ShapeSize` are the **required** pair on every node — they are what makes nodes render as separate boxes. `ConnectorLocation` (and `TrueConnector`/`FalseConnector`) is **optional**: Studio auto-routes connectors from the source and target node positions. The recipes below include connectors for precise routing, but omitting them is valid — Studio's own saved output omits them entirely.
### Coordinate System

- **Origin**: Top-left corner (0, 0)
- **X increases rightward**, **Y increases downward**
- `ShapeLocation` = top-left corner of the node's bounding box
- Units: WPF device-independent pixels (1/96 inch)

### Node Types and Default Sizes

| Node Type | Typical Size (W x H) | Shape |
|-----------|----------------------|-------|
| Start Node (Flowchart's own ViewState) | 50x50 | Circle at top |
| FlowStep (wraps any activity) | 110x70 | Rectangle |
| FlowDecision | 60x60 | Diamond |
| FlowSwitch | 60x60 | Diamond |

Studio's designer normalises every FlowStep to `110,70` on save, whatever was authored, and keeps a FlowDecision at `60,60` and the Start at `50,50`; author these sizes so a saved file keeps the layout.

### ViewState Per Node Type

#### Start Node (Flowchart container)

The Flowchart element itself has ViewState for the start circle and canvas dimensions:

```xml
<Flowchart sap:VirtualizedContainerService.HintSize="884,809"
           sap2010:WorkflowViewState.IdRef="Flowchart_1">
  <sap:WorkflowViewStateService.ViewState>
    <scg:Dictionary x:TypeArguments="x:String, x:Object">
      <x:Boolean x:Key="IsExpanded">True</x:Boolean>
      <av:Point x:Key="ShapeLocation">425,35</av:Point>
      <av:Size x:Key="ShapeSize">50,50</av:Size>
      <av:PointCollection x:Key="ConnectorLocation">450,85 450,130</av:PointCollection>
      <x:Double x:Key="Width">831</x:Double>
      <x:Double x:Key="Height">668</x:Double>
    </scg:Dictionary>
  </sap:WorkflowViewStateService.ViewState>
  <Flowchart.StartNode>
    <x:Reference>__ReferenceID0</x:Reference>
  </Flowchart.StartNode>
  ...
</Flowchart>
```

| Property | Description |
|----------|-------------|
| `IsExpanded` | Must be `True` for flowchart to show content |
| `ShapeLocation` | Position of the Start circle |
| `ShapeSize` | Size of the Start circle (typically `50,50` or `60,75`) |
| `ConnectorLocation` | Line from Start to the first node |
| `Width` / `Height` | Total canvas dimensions (optional — auto-calculated by auto-arrange) |

#### FlowStep

```xml
<FlowStep x:Name="__ReferenceID0" sap2010:WorkflowViewState.IdRef="FlowStep_1">
  <sap:WorkflowViewStateService.ViewState>
    <scg:Dictionary x:TypeArguments="x:String, x:Object">
      <av:Point x:Key="ShapeLocation">105,365</av:Point>
      <av:Size x:Key="ShapeSize">110,70</av:Size>
      <av:PointCollection x:Key="ConnectorLocation">160,435 160,485</av:PointCollection>
    </scg:Dictionary>
  </sap:WorkflowViewStateService.ViewState>
  <ui:LogMessage DisplayName="Log message"
                 sap:VirtualizedContainerService.HintSize="110,70"
                 sap2010:WorkflowViewState.IdRef="LogMessage_1" />
  <FlowStep.Next>
    <x:Reference>__ReferenceID1</x:Reference>
  </FlowStep.Next>
</FlowStep>
```

| Property | Description |
|----------|-------------|
| `ShapeLocation` | Top-left of the step rectangle |
| `ShapeSize` | Width/height of the step rectangle |
| `ConnectorLocation` | Waypoints from this node to `FlowStep.Next` target |

#### FlowDecision

```xml
<FlowDecision x:Name="__ReferenceID1" Condition="[retryCount &gt; maxRetries]"
              DisplayName="Max retries reached?"
              sap:VirtualizedContainerService.HintSize="60,60"
              sap2010:WorkflowViewState.IdRef="FlowDecision_1">
  <sap:WorkflowViewStateService.ViewState>
    <scg:Dictionary x:TypeArguments="x:String, x:Object">
      <x:Boolean x:Key="IsExpanded">True</x:Boolean>
      <av:Point x:Key="ShapeLocation">420,130</av:Point>
      <av:Size x:Key="ShapeSize">60,60</av:Size>
      <x:String x:Key="TrueLabel">Yes</x:String>
      <x:String x:Key="FalseLabel">No</x:String>
      <av:PointCollection x:Key="TrueConnector">420,160 290,160 290,250</av:PointCollection>
      <av:PointCollection x:Key="FalseConnector">480,160 590,160 590,245</av:PointCollection>
    </scg:Dictionary>
  </sap:WorkflowViewStateService.ViewState>
  <FlowDecision.True>
    <x:Reference>__ReferenceID2</x:Reference>
  </FlowDecision.True>
  <FlowDecision.False>
    <x:Reference>__ReferenceID3</x:Reference>
  </FlowDecision.False>
</FlowDecision>
```

| Property | Description |
|----------|-------------|
| `ShapeLocation` / `ShapeSize` | Diamond position and size |
| `TrueConnector` | Waypoints for the True branch connector |
| `FalseConnector` | Waypoints for the False branch connector |
| `TrueLabel` / `FalseLabel` | Custom labels (default: "True"/"False") |

#### FlowSwitch

```xml
<FlowSwitch x:TypeArguments="x:Int32" x:Name="__ReferenceID4"
            sap:VirtualizedContainerService.HintSize="60,60"
            sap2010:WorkflowViewState.IdRef="FlowSwitch`1_1">
  <sap:WorkflowViewStateService.ViewState>
    <scg:Dictionary x:TypeArguments="x:String, x:Object">
      <av:Point x:Key="ShapeLocation">580,160</av:Point>
      <av:Size x:Key="ShapeSize">60,60</av:Size>
      <av:PointCollection x:Key="Default">580,190 270,190 270,265</av:PointCollection>
      <av:PointCollection x:Key="1Connector">610,220 610,280</av:PointCollection>
    </scg:Dictionary>
  </sap:WorkflowViewStateService.ViewState>
</FlowSwitch>
```

| Property | Description |
|----------|-------------|
| `Default` | Connector for the default branch |
| `{CaseValue}Connector` | Connector for each case (e.g., `"1Connector"`, `"2Connector"`) |

### Connector Routing Rules

Connectors are `av:PointCollection` — a sequence of (X,Y) waypoints forming an **orthogonal/rectilinear path** (axis-aligned segments with right-angle bends).

**Straight vertical drop** (most common — sequential flow):
```xml
<av:PointCollection x:Key="ConnectorLocation">160,435 160,485</av:PointCollection>
```
Start at center-bottom of source → end at center-top of target.

**L-shaped connector** (branching left/right from a decision):
```xml
<av:PointCollection x:Key="TrueConnector">420,160 290,160 290,250</av:PointCollection>
```
Exit left side of diamond → horizontal → down to target.

**Multi-segment connector** (loop back-edge):
```xml
<av:PointCollection x:Key="TrueConnector">261,602 141,602 141,364 200,364</av:PointCollection>
```
Left → up → right — routes around other nodes for loops.

**How to calculate connector points:**
1. **Source point**: Edge of source shape (center-bottom for downward, left/right center for branches)
2. **Target point**: Edge of target shape (center-top for entering from above)
3. **Intermediate points**: Add waypoints for right-angle bends. Keep segments axis-aligned.

### Layout Algorithm

Based on Studio's auto-arrange (Sugiyama layered layout):

- **Layer separation** (vertical gap between rows): **50px**
- **Node separation** (horizontal gap between siblings): **100px**
- **Default new node position**: **(30, 100)**
- **Adding below existing**: **Y + 100** from lowest node

**Recommended layout for generation:**

1. Start node: `ShapeLocation="270,10"` with `ShapeSize="50,50"` — centered horizontally (centre x 295)
2. Nodes in rows, each row node height + 40–50px apart (120px for 110x70 steps)
3. Linear flows: keep the centres on one column (X=240 for 110px-wide steps under the Start)
4. Decision branches: True ~150px left, False ~150px right of the decision's centre
5. Use `__ReferenceID{N}` starting from 0

**Simple linear flowchart (3 steps):**
```text
Start:      (270, 10)     50x50
FlowStep 1: (240, 110)    110x70
FlowStep 2: (240, 230)    110x70
FlowStep 3: (240, 350)    110x70
```

**Flowchart with decision:**
```text
Start:          (270, 10)      50x50
FlowStep 1:     (240, 110)     110x70
FlowDecision:   (265, 230)     60x60
  True branch:  (90, 340)      110x70     (left)
  False branch: (390, 340)     110x70     (right)
```

### Placing Nodes from Given Coordinates

When the layout is given — another tool's canvas, a hand sketch — keep its relative positions:

1. Scale each axis so the smallest gap between neighbouring node centres becomes at least the node size plus 40px (110 + 40 across, 70 + 40 down for steps). The factor is per axis and per source: rows 45px apart scale by (70 + 40) / 45 ≈ 2.5 down, columns 60px apart by (110 + 40) / 60 = 2.5 across.
2. Shift so the smallest coordinate lands on the margin; a source's coordinates may be negative.
3. Convert each centre to the `ShapeLocation` corner: centre minus half the `ShapeSize`.
4. Leave connectors out; Studio routes them.
### Node Registration

See [§ Node Registration](#node-registration) at the top of this file — structure and registration come before coordinates.

---

## 4. State Machine Layout

### Container ViewState

```xml
<StateMachine InitialState="{x:Reference __ReferenceID0}"
              DisplayName="Process"
              sap:VirtualizedContainerService.HintSize="1562,744"
              sap2010:WorkflowViewState.IdRef="StateMachine_1">
  <sap:WorkflowViewStateService.ViewState>
    <scg:Dictionary x:TypeArguments="x:String, x:Object">
      <x:Boolean x:Key="IsExpanded">True</x:Boolean>
      <av:Point x:Key="ShapeLocation">45,135</av:Point>
      <x:Double x:Key="StateContainerWidth">974</x:Double>
      <x:Double x:Key="StateContainerHeight">722</x:Double>
      <av:PointCollection x:Key="ConnectorLocation">95,160 125,160 125,158 164,158</av:PointCollection>
    </scg:Dictionary>
  </sap:WorkflowViewStateService.ViewState>
  ...
</StateMachine>
```

| Property | Description |
|----------|-------------|
| `ShapeLocation` | Position of the initial state indicator (circle/arrow) |
| `StateContainerWidth` / `StateContainerHeight` | Canvas size (default ~600x600, REFramework uses ~974x722) |
| `ConnectorLocation` | Connector from initial indicator to the `InitialState` |
| `InitialState` | Attribute reference to the starting State |

### State Nodes

```xml
<State x:Name="__ReferenceID0" DisplayName="Get Transaction Data"
       sap:VirtualizedContainerService.HintSize="229,110"
       sap2010:WorkflowViewState.IdRef="State_1">
  <sap:WorkflowViewStateService.ViewState>
    <scg:Dictionary x:TypeArguments="x:String, x:Object">
      <av:Point x:Key="ShapeLocation">545,215</av:Point>
      <av:Size x:Key="ShapeSize">229,110</av:Size>
      <x:Boolean x:Key="IsPinned">False</x:Boolean>
      <x:Double x:Key="StateContainerWidth">217</x:Double>
      <x:Double x:Key="StateContainerHeight">34</x:Double>
    </scg:Dictionary>
  </sap:WorkflowViewStateService.ViewState>
  <State.Entry>
    <Sequence DisplayName="Retrieve Data">
      <!-- Activities -->
    </Sequence>
  </State.Entry>
  <State.Transitions>
    <!-- Transition elements -->
  </State.Transitions>
</State>
```

| Property | Description |
|----------|-------------|
| `ShapeLocation` | Top-left position on canvas |
| `ShapeSize` | State rectangle size (typical: 134x62 to 229x110) |
| `IsPinned` | Whether state details are pinned open |
| `StateContainerWidth` / `StateContainerHeight` | Internal container size for the state's activities |

**Final State:** Same as State but with `IsFinal="True"`.

### Transitions

Transitions connect states and have explicit **connection point indices**:

```xml
<Transition DisplayName="New Transaction" sap2010:WorkflowViewState.IdRef="Transition_1">
  <sap:WorkflowViewStateService.ViewState>
    <scg:Dictionary x:TypeArguments="x:String, x:Object">
      <av:PointCollection x:Key="ConnectorLocation">659,325 659,355 660,355 660,385</av:PointCollection>
      <x:Int32 x:Key="SrcConnectionPointIndex">39</x:Int32>
      <x:Int32 x:Key="DestConnectionPointIndex">38</x:Int32>
      <x:Boolean x:Key="IsExpanded">True</x:Boolean>
    </scg:Dictionary>
  </sap:WorkflowViewStateService.ViewState>
  <Transition.To>
    <x:Reference>__ReferenceID1</x:Reference>
  </Transition.To>
  <Transition.Condition>[condition]</Transition.Condition>
</Transition>
```

| Property | Description |
|----------|-------------|
| `SrcConnectionPointIndex` | Connection point on the source state where connector leaves |
| `DestConnectionPointIndex` | Connection point on the destination state where connector arrives |
| `ConnectorLocation` | Waypoints for the connector path |

**Connection Point System:** States have numbered connection points around their border, increasing clockwise from top-left. The exact numbering depends on state size.

**Practical guidance:**
- **Downward transitions**: bottom-edge source points, top-edge destination points
- **Self-transitions** (loop to same state): right-edge points with a small routing loop
- **Upward transitions**: top-edge source, bottom-edge destination, route around

### Recommended Layout

```text
Initial indicator:  (45, 135)
Init State:         (164, 100)      229x110
Get Data State:     (545, 215)      229x110
Process State:      (545, 385)      240x192
End State:          (164, 385)      229x110 (IsFinal=True)
```

**Rules of thumb:**
- `StateContainerWidth="974"`, `StateContainerHeight="722"` for complex state machines
- Space states ~120-170px apart vertically
- Place Final State at the bottom or left
- Place Initial State near the top, to the right of the start indicator

### Node Registration

States defined inline inside `Transition.To` need `<x:Reference>` registration as direct children of `<StateMachine>`. See [§ Node Registration](#node-registration).

---

## 5. Long Running Workflow (ProcessDiagram) Layout

ProcessDiagrams use a **BPMN-style horizontal left-to-right** flow, distinct from Flowchart's vertical top-to-bottom. Package dependency, full node vocabulary, gateway patterns, suspend/resume: [long-running-workflow-guide.md](long-running-workflow-guide.md) — this section covers layout and ViewState only.

### Key Differences from Flowchart

| Aspect | Flowchart | ProcessDiagram |
|--------|-----------|----------------|
| Root activity | `Flowchart` | `upa:ProcessDiagram` |
| Flow direction | Top-to-bottom (vertical) | **Left-to-right (horizontal)** |
| Node types | FlowStep, FlowDecision, FlowSwitch | EventNode, TaskNode, DecisionNode, EndNode, BoundaryNode |
| Start node | `Flowchart.StartNode` | `upa:ProcessDiagram.StartNode` |
| Decision node | `FlowDecision` | `upa:DecisionNode` (True/False branches) |
| File extension | `.xaml` | `.xaml` |

### Node Types and Sizes

| Node Type | Typical Size | Shape | Purpose |
|-----------|-------------|-------|---------|
| `upa:EventNode` | 40x40 | Circle | Start event (with `StartBehavior`) |
| `upa:TaskNode` | 120x80 | Rectangle | Activity container (wraps Sequence) |
| `upa:DecisionNode` | 60x60 | Diamond | True/False branching |
| `upa:SwitchNode` | 60x60 | Diamond | Multi-way routing (`x:TypeArguments`) |
| `upa:SplitNode` | 60x60 | Diamond | Parallel branch fan-out |
| `upa:MergeNode` | 60x60 | Diamond | Parallel branch convergence |
| `upa:EndNode` | 40x40 | Circle | End event (with `EndBehavior`) |
| `upa:BoundaryNode` | 40x40 | Circle | Error handler attached to TaskNode |

### Container ViewState

```xml
<upa:ProcessDiagram DisplayName="Long Running Workflow"
                    sap:VirtualizedContainerService.HintSize="1163,850"
                    sap2010:WorkflowViewState.IdRef="ProcessDiagram_1">
  <sap:WorkflowViewStateService.ViewState>
    <scg:Dictionary x:TypeArguments="x:String, x:Object">
      <x:Boolean x:Key="IsExpanded">True</x:Boolean>
    </scg:Dictionary>
  </sap:WorkflowViewStateService.ViewState>
  <upa:ProcessDiagram.StartNode>
    <x:Reference>__ReferenceID0</x:Reference>
  </upa:ProcessDiagram.StartNode>
  ...
</upa:ProcessDiagram>
```

### EventNode (Start)

```xml
<upa:EventNode x:Name="__ReferenceID0" DisplayName="Manual Trigger"
               sap:VirtualizedContainerService.HintSize="40,40"
               sap2010:WorkflowViewState.IdRef="EventNode_1">
  <upa:EventNode.Behavior>
    <upa:StartBehavior>
      <upa:StartBehavior.DesignerMetadata>
        <upas:DesignerMetadata NodeType="StartEvent.Interrupting.None" />
      </upa:StartBehavior.DesignerMetadata>
    </upa:StartBehavior>
  </upa:EventNode.Behavior>
  <sap:WorkflowViewStateService.ViewState>
    <scg:Dictionary x:TypeArguments="x:String, x:Object">
      <av:Point x:Key="ShapeLocation">130,140</av:Point>
      <av:Size x:Key="ShapeSize">40,40</av:Size>
      <av:PointCollection x:Key="ConnectorLocation">170,160 260,160</av:PointCollection>
    </scg:Dictionary>
  </sap:WorkflowViewStateService.ViewState>
  <upa:EventNode.Next>
    <!-- Next node (inline or x:Reference) -->
  </upa:EventNode.Next>
</upa:EventNode>
```

### TaskNode

```xml
<upa:TaskNode x:Name="__ReferenceID1" DisplayName="Process Step">
  <upa:TaskNode.Behavior>
    <upa:NodeBehavior>
      <upa:NodeBehavior.DesignerMetadata>
        <upas:DesignerMetadata NodeType="Task.None" />
      </upa:NodeBehavior.DesignerMetadata>
    </upa:NodeBehavior>
  </upa:TaskNode.Behavior>
  <sap:WorkflowViewStateService.ViewState>
    <scg:Dictionary x:TypeArguments="x:String, x:Object">
      <av:Point x:Key="ShapeLocation">260,120</av:Point>
      <av:Size x:Key="ShapeSize">120,80</av:Size>
      <av:PointCollection x:Key="ConnectorLocation">380,160 470,160</av:PointCollection>
    </scg:Dictionary>
  </sap:WorkflowViewStateService.ViewState>
  <Sequence DisplayName="Process Steps" sap:VirtualizedContainerService.HintSize="120,80"
            sap2010:WorkflowViewState.IdRef="Sequence_1">
    <sap:WorkflowViewStateService.ViewState>
      <scg:Dictionary x:TypeArguments="x:String, x:Object">
        <x:Boolean x:Key="IsExpanded">True</x:Boolean>
      </scg:Dictionary>
    </sap:WorkflowViewStateService.ViewState>
    <!-- Activities here -->
  </Sequence>
  <upa:TaskNode.Next>
    <!-- Next node -->
  </upa:TaskNode.Next>
</upa:TaskNode>
```

### DecisionNode

```xml
<upa:DecisionNode x:Name="__ReferenceID2" DisplayName="Decision"
                  sap:VirtualizedContainerService.HintSize="60,60"
                  sap2010:WorkflowViewState.IdRef="DecisionNode_1">
  <upa:DecisionNode.Condition>
    <Literal x:TypeArguments="x:Boolean" DisplayName="Literal" Value="True" />
  </upa:DecisionNode.Condition>
  <sap:WorkflowViewStateService.ViewState>
    <scg:Dictionary x:TypeArguments="x:String, x:Object">
      <x:Boolean x:Key="IsExpanded">True</x:Boolean>
      <av:Point x:Key="ShapeLocation">470,130</av:Point>
      <av:Size x:Key="ShapeSize">60,60</av:Size>
      <av:PointCollection x:Key="TrueConnector">500,130 500,70 620,70</av:PointCollection>
      <av:PointCollection x:Key="FalseConnector">500,190 500,220 620,220</av:PointCollection>
    </scg:Dictionary>
  </sap:WorkflowViewStateService.ViewState>
  <upa:DecisionNode.True>
    <!-- True branch node -->
  </upa:DecisionNode.True>
  <upa:DecisionNode.False>
    <!-- False branch node -->
  </upa:DecisionNode.False>
</upa:DecisionNode>
```

### EndNode

```xml
<upa:EndNode x:Name="__ReferenceID3" DisplayName="End"
             sap:VirtualizedContainerService.HintSize="40,40"
             sap2010:WorkflowViewState.IdRef="EndNode_1">
  <upa:EndNode.Behavior>
    <upa:EndBehavior>
      <upa:EndBehavior.DesignerMetadata>
        <upas:DesignerMetadata NodeType="EndEvent.None" />
      </upa:EndBehavior.DesignerMetadata>
    </upa:EndBehavior>
  </upa:EndNode.Behavior>
  <sap:WorkflowViewStateService.ViewState>
    <scg:Dictionary x:TypeArguments="x:String, x:Object">
      <av:Point x:Key="ShapeLocation">830,50</av:Point>
      <av:Size x:Key="ShapeSize">40,40</av:Size>
    </scg:Dictionary>
  </sap:WorkflowViewStateService.ViewState>
</upa:EndNode>
```

### BoundaryNode (Error Handler)

Attaches to a TaskNode for error handling:

```xml
<upa:TaskNode x:Name="__ReferenceID4" DisplayName="Risky Step">
  <upa:TaskNode.BoundaryNodes>
    <upa:BoundaryNode x:Name="__ReferenceID5" DisplayName="Error Handler"
                      sap:VirtualizedContainerService.HintSize="40,40"
                      sap2010:WorkflowViewState.IdRef="BoundaryNode_1">
      <upa:BoundaryNode.Behavior>
        <upa:CatchMostSpecificErrorBehavior>
          <upa:CatchMostSpecificErrorBehavior.DesignerMetadata>
            <upas:DesignerMetadata NodeType="BoundaryEvent.Interrupting.Error" />
          </upa:CatchMostSpecificErrorBehavior.DesignerMetadata>
        </upa:CatchMostSpecificErrorBehavior>
      </upa:BoundaryNode.Behavior>
      <sap:WorkflowViewStateService.ViewState>
        <scg:Dictionary x:TypeArguments="x:String, x:Object">
          <av:Point x:Key="ShapeLocation">720,240</av:Point>
          <av:Size x:Key="ShapeSize">40,40</av:Size>
          <av:PointCollection x:Key="ConnectorLocation">760,260 900,260</av:PointCollection>
        </scg:Dictionary>
      </sap:WorkflowViewStateService.ViewState>
      <upa:BoundaryNode.Next>
        <!-- Error handling task node -->
      </upa:BoundaryNode.Next>
    </upa:BoundaryNode>
  </upa:TaskNode.BoundaryNodes>
  <!-- TaskNode content -->
</upa:TaskNode>
```

### Horizontal Layout

ProcessDiagram flows **left-to-right** (unlike Flowcharts' top-to-bottom):

```text
EventNode (start)  →  TaskNode 1  →  DecisionNode  →  TaskNode 2  →  EndNode
(130, 140)            (260, 120)      (470, 130)       (620, 30)      (830, 50)
 40x40                 120x80          60x60            120x80          40x40
```

**Horizontal connector routing:**
```xml
<!-- From EventNode to TaskNode — exit right, enter left -->
<av:PointCollection x:Key="ConnectorLocation">170,160 260,160</av:PointCollection>

<!-- DecisionNode True (upward branch) -->
<av:PointCollection x:Key="TrueConnector">500,130 500,70 620,70</av:PointCollection>

<!-- DecisionNode False (downward branch) -->
<av:PointCollection x:Key="FalseConnector">500,190 500,220 620,220</av:PointCollection>
```

**Spacing guidelines:**
- Horizontal gap between nodes: ~50-90px
- Vertical centering: align node centers on Y ~140-160
- Start event at left edge (~X=130)
- Tasks proceed rightward with gaps
- Decision branches split vertically (True up, False down)

### Node Registration

Same rules as Flowchart — inline nodes need trailing `<x:Reference>` entries as direct children of `<upa:ProcessDiagram>`. See [§ Node Registration](#node-registration).

---

## 6. ViewState Properties Reference

| Property | Type | Used On | Description |
|----------|------|---------|-------------|
| `ShapeLocation` | `av:Point` | FlowStep, FlowDecision, FlowSwitch, State, Flowchart start, StateMachine start, EventNode, TaskNode, DecisionNode, EndNode, BoundaryNode | X,Y position of top-left corner |
| `ShapeSize` | `av:Size` | Same as above | Width,Height of the shape |
| `ConnectorLocation` | `av:PointCollection` | FlowStep, StateMachine start, Transition, EventNode, TaskNode, BoundaryNode | Waypoints for outgoing connector |
| `TrueConnector` | `av:PointCollection` | FlowDecision, DecisionNode | Waypoints for True branch |
| `FalseConnector` | `av:PointCollection` | FlowDecision, DecisionNode | Waypoints for False branch |
| `TrueLabel` | `x:String` | FlowDecision | Custom label for True branch |
| `FalseLabel` | `x:String` | FlowDecision | Custom label for False branch |
| `Default` | `av:PointCollection` | FlowSwitch | Connector for default case |
| `{Value}Connector` | `av:PointCollection` | FlowSwitch | Connector for case `{Value}` |
| `IsExpanded` | `x:Boolean` | Any container | Whether activity is expanded in designer |
| `IsPinned` | `x:Boolean` | State, FlowDecision | Whether details panel is pinned |
| `Width` | `x:Double` | Flowchart | Total canvas width |
| `Height` | `x:Double` | Flowchart | Total canvas height |
| `StateContainerWidth` | `x:Double` | StateMachine, State | Canvas/internal container width |
| `StateContainerHeight` | `x:Double` | StateMachine, State | Canvas/internal container height |
| `SrcConnectionPointIndex` | `x:Int32` | Transition | Source connection point index |
| `DestConnectionPointIndex` | `x:Int32` | Transition | Destination connection point index |
| `sap:VirtualizedContainerService.HintSize` | string `"W,H"` | Any activity | Rendering hint — set as attribute, not in ViewState dict |
| `sap2010:WorkflowViewState.IdRef` | string | Any activity | Unique ID for ViewState correlation |

---

## 7. ViewState Is Mandatory for These Canvases

Always generate ViewState for **every** node in a Flowchart, State Machine, or ProcessDiagram. Do **not** skip it, even for "execution-only" workflows.

Omitting ViewState does not break execution, but Studio places every node at (0,0). They overlap into what looks like **a single node** — and Studio does **not** auto-arrange on open. The stacked layout persists until a user manually right-clicks → Auto Arrange. A generated workflow that opens as one overlapping node reads as broken.

The only ViewState you skip: **Sequences** (Studio stacks their children vertically without coordinates) and **nodes you are not editing** in an existing file (leave their ViewState untouched).
