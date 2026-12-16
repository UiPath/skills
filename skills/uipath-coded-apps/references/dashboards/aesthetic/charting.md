# Charting Guide

How to select chart types, configure colors, and avoid common mistakes.

---

## Chart Type Selection

Valid `displayAs` values (the build accepts only these): `kpi-card`, `ranked-table`, `data-table`, `area-chart`, `line-chart`, `bar-chart`, `donut-chart`, `multi-line-chart`, `rate-chart`.

| Metric/use case | `displayAs` | Rationale |
|---|---|---|
| Single number at a point in time | `kpi-card` | No trend |
| One metric over time (count, sum) | `area-chart` | Volume and trend |
| One metric over time (already a value series) | `line-chart` | Trend without fill |
| Ratio/percentage over time (numerator ÷ denominator) | `rate-chart` | Per-bucket %, % axis, pp delta |
| Comparing categories | `bar-chart` | Category comparison |
| Ranked list with a score | `ranked-table` | 5+ sortable items |
| Part-of-whole proportions (≤5 categories) | `donut-chart` | Parts sum to 100% |
| Part-of-whole proportions (5+ categories) | `bar-chart` | Donut slices become unreadable |
| Two metrics on one time axis | `multi-line-chart` | Comparison over time |
| Raw records or drill-down detail | `data-table` | Operational view |

## Color Rules

### Always use CSS variable tokens

```tsx
// Correct
fill="hsl(var(--chart-1))"
stroke="hsl(var(--chart-2))"

// Wrong — hardcoded hex
fill="#FA4616"
stroke="#0066CC"
```

### Chart color series meaning

| Token | Color | Semantic use |
|---|---|---|
| `--chart-1` | UiPath orange | Primary data series, main metric |
| `--chart-2` | UiPath blue | Secondary series, such as P95 alongside P50 |
| `--chart-3` | Success green | "Up is good" deltas, completion rates |
| `--chart-4` | Warning amber | Approaching threshold, mid-risk |
| `--chart-5` | Error red | Errors, failures, "down is good" |

For multi-line charts (P50/P95), use `--chart-1` for P50 (orange, primary) and `--chart-2` for P95 (blue, secondary).

## Area vs Line

- **Area chart** (`area-chart`): volume metrics (count, invocations, AGU consumed); always use `fillOpacity={0.2}` with `fill` and `stroke` using `--chart-1`.
- **Line chart** (`line-chart`): rate/percentage metrics (error rate %, P95 latency); use no fill area, `dot={false}`, and `strokeWidth={2}` minimum.

## Delta polarity guide

Deltas are computed at runtime; never hand-write delta text. Set one `deltaPolarity` intent field per chart metric to indicate whether an increase is good:

| Metric | `deltaPolarity` |
|---|---|
| Success rate, health score | `up-good` |
| Error count, failure rate | `up-bad` |
| AGU consumed (cost) | `up-bad` |
| Run volume (activity proxy) | `up-good` |
| Agent count (fleet growing) | `up-good` |
| Incidents, denials | `up-bad` |
| Memory counts (no inherent good direction) | `neutral` |

The build computes the % change (or `pp` for `rate-chart`) between the last two buckets, colors the badge from the polarity, and hides it automatically when data is insufficient.

## Recharts Configuration Standards

```tsx
// XAxis — always small font
<XAxis dataKey="date" tick={{ fontSize: 11 }} />

// YAxis — always small font, no label
<YAxis tick={{ fontSize: 11 }} />

// Tooltip — default, no custom content unless specific need
<Tooltip />

// ResponsiveContainer — standard heights
// KPI sparkline: height={48}
// Chart row widget: height={180}
// Full-width chart: height={240}
```

## Anti-patterns

- Donut chart with >5 slices: use `bar-chart`.
- Line chart with <4 data points: use `bar-chart`.
- Do not use stacked bars unless values are genuinely parts-of-whole.
- Do not use a sparkline without a primary number above it.
- Do not use hardcoded hex colors anywhere in chart config.
- Do not use `fillOpacity={1}` on area charts; it is too heavy.
- Do not use `dot={true}` on line charts with >30 data points; it is too noisy.
- Format long date strings with `tickFormatter`.

## Axis Date Formatting

For date/time x-axes, use these formats:

```tsx
// For hourly data (24h):
<XAxis
  dataKey="timeSlice"
  tick={{ fontSize: 11 }}
  tickFormatter={(v: string) => new Date(v).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
/>

// For daily data (7d, 30d):
<XAxis
  dataKey="date"
  tick={{ fontSize: 11 }}
  tickFormatter={(v: string) => new Date(v).toLocaleDateString([], { month: 'short', day: 'numeric' })}
/>
```
