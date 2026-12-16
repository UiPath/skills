# Layout Patterns

Follow these 10 dashboard-layout rules every time.

## The 10 Rules

### Rule 1 — Dashboard header is mandatory

Every dashboard starts with `<Header>` and a nonempty one-sentence `description` answering "what does this dashboard help you do?"

### Rule 2 — KPI tiles come first

Put 1–4 KPI tiles in the first row in a responsive grid; never put a chart there:

```tsx
<div className="mt-6 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
  {/* KPI widgets */}
</div>
```

- 1 KPI → `lg:grid-cols-1`
- 2 KPIs → `lg:grid-cols-2`
- 3 KPIs → `lg:grid-cols-3`
- 4 KPIs → `lg:grid-cols-4`

### Rule 3 — Charts come second, in a 2-up grid

Put area, line, bar, donut, multi-line, and rate charts in:

```tsx
<div className="mt-6 grid grid-cols-1 lg:grid-cols-2 gap-4">
  {/* Chart widgets */}
</div>
```

Use `grid-cols-2` for 3+ charts so they wrap; a single chart uses `grid-cols-1` and full width.

### Rule 4 — Tables come last, full width

Put data-table and ranked-table widgets at the bottom in a full-width row, never a 2-up grid:

```tsx
<div className="mt-6">
  <WidgetBoundary label="Top Agents">
    <TopAgentsRankedTable />
  </WidgetBoundary>
</div>
```

Tables are `col-span-full` by default.

### Rule 5 — Every widget is wrapped in WidgetBoundary

```tsx
<WidgetBoundary label="Active Agents">
  <ActiveAgentsKPI />
</WidgetBoundary>
```

Wrap every widget. Its human-name `label` appears in the error card if the widget throws.

### Rule 6 — Gaps are always gap-4

Use `gap-4` (16px) between all widgets on all rows; no exceptions or per-widget overrides.

### Rule 7 — Page padding is responsive

Use:

```tsx
<div className="min-h-screen bg-background text-foreground p-4 lg:p-8">
```

- Mobile: `p-4` (16px)
- Desktop (lg+): `p-8` (32px)

### Rule 8 — Rows are separated with mt-6

Give every row `mt-6` (24px) top margin; the header has no margin below it.

### Rule 9 — Never more than 4 widgets in the KPI row

For 5+ requested KPIs, split them into two rows; never shrink tiles to fit more than 4.

### Rule 10 — Card-level `cursor-pointer` only when the card navigates

Add `cursor-pointer` to a whole card only when it opens a detail view:

- Chart cards are clickable unless the metric is a registry `noDetail` chart, which is inert.
- KPI cards are clickable only with `detail: true` (a record-grain drill-down); plain KPIs are not.
- Table cards are not `cursor-pointer`; individual rows may use `rowLink`.

The build wires this automatically (empty detail route → non-clickable). Never hand-add `cursor-pointer` to a card without a detail view.

## Dashboard.tsx Skeleton

```tsx
import { Header } from '@/dashboard/chrome/Header'
import { WidgetBoundary } from '@/dashboard/chrome/WidgetBoundary'
// WIDGET_IMPORTS

export function Dashboard() {
  return (
    <div className="min-h-screen bg-background text-foreground p-4 lg:p-8">
      <Header
        title="<Dashboard Title>"
        description="<One sentence describing what this dashboard helps you do.>"
      />

      {/* Row 1: KPIs (1–4 tiles) */}
      <div className="mt-6 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-<N> gap-4">
        <WidgetBoundary label="<KPI 1 label>"><KPI1 /></WidgetBoundary>
        {/* ... */}
      </div>

      {/* Row 2: Charts (2-up grid, wraps automatically) */}
      <div className="mt-6 grid grid-cols-1 lg:grid-cols-2 gap-4">
        <WidgetBoundary label="<Chart 1 label>"><Chart1 /></WidgetBoundary>
        <WidgetBoundary label="<Chart 2 label>"><Chart2 /></WidgetBoundary>
      </div>

      {/* Row 3: Tables (full width) */}
      <div className="mt-6">
        <WidgetBoundary label="<Table label>"><Table1 /></WidgetBoundary>
      </div>
    </div>
  )
}
```

## Anti-patterns

- Chart in KPI row
- Table in 2-up grid
- Widget without WidgetBoundary
- `gap-6` or any gap other than `gap-4`
- More than 4 KPIs in one row
- Header with empty description
- `cursor-pointer` on table card wrapper
